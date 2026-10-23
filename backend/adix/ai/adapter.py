import asyncio
import math
import time

import httpx

from .config import MODEL, OLLAMA_URL


class LocalAIError(Exception):
    pass


class LocalModel:
    def __init__(self, *, transport=None):
        self.transport = transport
        self._generation_lock = asyncio.Lock()

    def client(self, timeout=3):
        return httpx.AsyncClient(
            base_url=OLLAMA_URL,
            transport=self.transport,
            timeout=timeout,
            trust_env=False,
            follow_redirects=False,
        )

    async def inspect(self):
        base = {
            "model": MODEL,
            "local_only": True,
            "context_tokens": 4096,
            "parallel_generations": 1,
        }
        try:
            async with self.client() as client:
                version = await client.get("/api/version")
                version.raise_for_status()
                runtime_version = version.json().get("version")
                if not isinstance(runtime_version, str):
                    raise ValueError("Invalid version")
                response = await client.get("/api/tags")
                response.raise_for_status()
                models = response.json().get("models")
                if not isinstance(models, list):
                    raise ValueError("Invalid models")
                selected = next(
                    (m for m in models if isinstance(m, dict) and m.get("name") == MODEL),
                    None,
                )
                if selected is None:
                    return {
                        **base,
                        "state": "model_missing",
                        "runtime_version": runtime_version,
                        "message": f"Download {MODEL} with the local AI setup script.",
                    }
                response = await client.post("/api/show", json={"model": MODEL})
                response.raise_for_status()
                details = response.json()
                if (
                    selected.get("remote_host")
                    or selected.get("remote_model")
                    or details.get("remote_host")
                    or details.get("remote_model")
                    or not isinstance(details.get("model_info"), dict)
                    or not details["model_info"].get("general.architecture")
                ):
                    return {
                        **base,
                        "state": "unsafe_model",
                        "message": "Selected model must contain local weights; cloud aliases are disabled.",
                    }
                return {
                    **base,
                    "state": "ready",
                    "runtime_version": runtime_version,
                    "digest": selected.get("digest"),
                    "size_bytes": selected.get("size"),
                    "message": "Local weights available. Language quality requires separate evaluation.",
                }
        except httpx.RequestError:
            return {
                **base,
                "state": "runtime_unavailable",
                "message": "Local Ollama is not reachable.",
            }
        except (httpx.HTTPStatusError, ValueError, TypeError, AttributeError):
            return {
                **base,
                "state": "error",
                "message": "Local runtime returned an invalid or unsuccessful response.",
            }

    async def generate(self, messages):
        if (
            not isinstance(messages, list)
            or not messages
            or len(messages) > 12
            or any(
                not isinstance(m, dict)
                or m.get("role") not in ("system", "user", "assistant")
                or not isinstance(m.get("content"), str)
                or (
                    "images" in m
                    and (
                        not isinstance(m["images"], list)
                        or any(not isinstance(img, str) for img in m["images"])
                    )
                )
                for m in messages
            )
            or sum(len(m["content"]) for m in messages) > 16000
        ):
            raise LocalAIError("Request exceeds the local inference limits.")
        if self._generation_lock.locked():
            raise LocalAIError("Local model is busy; only one generation is allowed.")
        async with self._generation_lock:
            status = await self.inspect()
            if status["state"] != "ready":
                raise LocalAIError(status["message"])
            started = time.monotonic()
            try:
                async with self.client(timeout=httpx.Timeout(120, connect=3)) as client:
                    response = await client.post(
                        "/api/chat",
                        json={
                            "model": MODEL,
                            "messages": messages,
                            "stream": False,
                            "think": False,
                            "keep_alive": "2m",
                            "options": {
                                "num_ctx": 4096,
                                "num_predict": 256,
                                "temperature": 0.2,
                            },
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                text = data.get("message", {}).get("content")
                if data.get("done") is not True or not isinstance(text, str) or not text.strip():
                    raise LocalAIError("Model returned empty, malformed or incomplete output.")
                count, duration = data.get("eval_count"), data.get("eval_duration")
                valid = (
                    isinstance(count, int)
                    and not isinstance(count, bool)
                    and count >= 0
                    and isinstance(duration, (int, float))
                    and not isinstance(duration, bool)
                    and math.isfinite(duration)
                    and duration > 0
                )
                return {
                    "text": text.strip(),
                    "elapsed_seconds": round(time.monotonic() - started, 3),
                    "output_tokens": count if valid else None,
                    "tokens_per_second": round(count / (duration / 1e9), 2) if valid else None,
                    "done_reason": data.get("done_reason"),
                    "truncated": data.get("done_reason") == "length",
                    "model": MODEL,
                }
            except httpx.TimeoutException as e:
                raise LocalAIError("Local inference timed out after 120 seconds.") from e
            except (httpx.HTTPError, ValueError, TypeError, AttributeError) as e:
                raise LocalAIError(
                    "Local model request failed. Check runtime and model availability."
                ) from e
