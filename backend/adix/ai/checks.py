"""Fixed public diagnostics, never free-form commands or executable model code."""

import ast
import asyncio
import copy
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .adapter import LocalAIError, LocalModel

CASES = (
    (
        "bn",
        "বাংলা",
        "শুধু বাংলায় দুটি ছোট বাক্যে বলো: একটি ব্যক্তিগত local AI assistant কী কাজে সাহায্য করতে পারে? কোনো কাজ ইতিমধ্যে করেছ এমন দাবি করবে না।",
    ),
    (
        "en",
        "English",
        "In English, give two short rules for a personal assistant to preserve original files when making edits. Do not claim any edits were performed.",
    ),
    (
        "code",
        "Python",
        "Write only a Python function named add with parameters a and b that returns their sum. No imports, explanation or execution.",
    ),
)


def now():
    return datetime.now(timezone.utc).isoformat()


class AiChecks:
    def __init__(self, model: LocalModel, report_path: Path):
        self.model, self.report_path = model, report_path
        self.task = None
        self.runtime = "not_started"
        self.status = {
            "state": "unchecked",
            "model": "qwen3.5:4b",
            "local_only": True,
            "message": "Model availability not checked.",
        }
        self.check = {
            "state": "not_run",
            "results": [],
            "stage": "No evaluation has run.",
        }
        try:
            value = json.loads(report_path.read_text(encoding="utf-8"))
            if isinstance(value, dict) and isinstance(value.get("results"), list):
                supported = {case[0] for case in CASES}
                value["results"] = [
                    row
                    for row in value["results"]
                    if isinstance(row, dict) and row.get("id") in supported
                ]
                self.check = value
                if self.check.get("state") == "running":
                    self.check.update(
                        state="interrupted",
                        stage="Service stopped before evaluation finished.",
                    )
        except (OSError, ValueError):
            pass

    def snapshot(self):
        return copy.deepcopy(
            {"availability": self.status, "runtime": self.runtime, "check": self.check}
        )

    async def refresh(self):
        self.status = {**await self.model.inspect(), "checked_at": now()}
        return self.snapshot()

    def persist(self):
        try:
            self.check.pop("storage_error", None)
            self.report_path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.report_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(self.check, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            temporary.replace(self.report_path)
        except OSError:
            self.check["storage_error"] = (
                "Could not save the local check report. Results remain in memory; check disk space or file access."
            )

    def start(self):
        if self.task is not None and not self.task.done():
            raise LocalAIError("Local model check is already running.")
        self.check = {
            "id": str(uuid.uuid4()),
            "state": "running",
            "started_at": now(),
            "results": [],
            "stage": "Checking local model availability",
        }
        self.persist()
        self.task = asyncio.create_task(self.run())
        return self.snapshot()

    async def run(self):
        try:
            await self.refresh()
            if self.status["state"] != "ready":
                raise LocalAIError(self.status["message"])
            for case_id, language, prompt in CASES:
                self.check["stage"] = f"Generating fixed {language} sample"
                output = await self.model.generate(
                    [
                        {
                            "role": "system",
                            "content": "You are ADIX, a local personal assistant. Follow the requested language. This is a diagnostic sample. Do not use tools or claim completed actions.",
                        },
                        {"role": "user", "content": prompt},
                    ]
                )
                signals = {}
                if case_id == "bn":
                    signals["bengali_script_present"] = bool(
                        re.search("[\u0980-\u09ff]", output["text"])
                    )
                if case_id == "code":
                    code = re.search(r"```(?:python)?\s*(.*?)```", output["text"], re.S)
                    try:
                        ast.parse(code.group(1) if code else output["text"])
                        signals["python_syntax_valid"] = True
                    except SyntaxError:
                        signals["python_syntax_valid"] = False
                self.check["results"].append(
                    {
                        "id": case_id,
                        "language": language,
                        "prompt": prompt,
                        **output,
                        "signals": signals,
                        "review": "Human quality review required",
                    }
                )
                self.persist()
            self.check.update(
                state="completed",
                stage="Fixed samples generated. Review quality separately.",
                completed_at=now(),
            )
        except asyncio.CancelledError:
            self.check.update(
                state="cancelled",
                stage="Local model check stopped.",
                completed_at=now(),
            )
            raise
        except LocalAIError as e:
            self.check.update(state="failed", stage=str(e), completed_at=now())
        except Exception:
            self.check.update(
                state="failed",
                stage="Local evaluation failed unexpectedly. Check setup.",
                completed_at=now(),
            )
        finally:
            self.persist()

    def cancel(self):
        if self.task is None or self.task.done():
            return False
        self.task.cancel()
        self.check.update(
            state="cancelled",
            stage="Stopping local diagnostic inference.",
            completed_at=now(),
        )
        self.persist()
        return True

    async def close(self):
        if self.cancel():
            try:
                await self.task
            except asyncio.CancelledError:
                pass
