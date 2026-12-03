"""AI Usage & Cost Tracker for ADIX.

Tracks tokens, request counts, estimated API costs, error rates, and latencies
with daily/monthly budget enforcement and persistence.
"""

from __future__ import annotations

from datetime import datetime, timezone
from copy import deepcopy
from functools import wraps
import json
import logging
from pathlib import Path
import threading
from typing import Any

from .config import data_root
from .persistence import atomic_write

logger = logging.getLogger("adix.ai.usage_tracker")

USAGE_FILE = "ai_usage.json"

# Reference token pricing per 1M tokens (USD)
# [Input cost per 1M, Output cost per 1M]
MODEL_PRICING: dict[str, tuple[float, float]] = {
    # OpenAI
    "gpt-4o": (2.50, 10.00),
    "gpt-4o-mini": (0.15, 0.60),
    "o1": (15.00, 60.00),
    "o3-mini": (1.10, 4.40),
    "gpt-4-turbo": (10.00, 30.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    # Anthropic
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-3-5-haiku-20241022": (0.80, 4.00),
    "claude-3-opus-20240229": (15.00, 75.00),
    # Gemini
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-1.5-flash": (0.075, 0.30),
    "gemini-1.5-pro": (1.25, 5.00),
    # DeepSeek
    "deepseek-chat": (0.14, 0.28),
    "deepseek-reasoner": (0.55, 2.19),
    # Ollama / Local
    "qwen3.5:4b": (0.0, 0.0),
    "qwen2.5:latest": (0.0, 0.0),
}


DEFAULT_UNKNOWN_CLOUD_RATE = (1.50, 6.00)


def is_local_model(model_name: str) -> bool:
    clean = model_name.lower().strip()
    local_keywords = ("qwen", "llama", "mistral", "phi", "gemma", "deepseek-r1", "ollama", "local", "mock", "test")
    return any(clean.startswith(k) or f":{k}" in clean or clean.endswith(k) for k in local_keywords) or ":" in clean


def estimate_cost(model_name: str, input_tokens: int, output_tokens: int) -> float:
    """Calculate an estimate from the bundled reference rates (not a live quote)."""
    clean_model = model_name.lower().strip()
    rate = MODEL_PRICING.get(clean_model)
    if not rate:
        # Match by prefix (e.g. gpt-4o matches gpt-4o-2024-08-06)
        for key in sorted(MODEL_PRICING, key=len, reverse=True):
            if clean_model.startswith(key + "-") or clean_model.startswith(key + ":"):
                rate = MODEL_PRICING[key]
                break
    if not rate:
        if is_local_model(clean_model):
            return 0.0
        rate = DEFAULT_UNKNOWN_CLOUD_RATE

    in_rate, out_rate = rate
    cost = (input_tokens / 1_000_000.0) * in_rate + (output_tokens / 1_000_000.0) * out_rate
    return round(cost, 6)


def synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped


class UsageTracker:
    """Tracks and enforces AI usage metrics and budget limits."""

    def __init__(self, storage_path: Path | None = None):
        self.storage_path = storage_path or (data_root() / USAGE_FILE)
        self._lock = threading.RLock()
        self._data = self._load()

    def _default_data(self) -> dict[str, Any]:
        return {
            "total_requests": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_cost_usd": 0.0,
            "total_errors": 0,
            "providers": {},
            "models": {},
            "daily_usage": {},
            "daily_budget_usd": 5.0,
            "daily_token_limit": 500000,
        }

    def _load(self) -> dict[str, Any]:
        if not self.storage_path.exists():
            return self._default_data()
        try:
            raw = self.storage_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            default = self._default_data()
            default.update(data)
            return default
        except Exception as e:
            logger.warning("Failed to load usage tracker data: %s", e)
            return self._default_data()

    def _save(self) -> None:
        try:
            atomic_write(self.storage_path, json.dumps(self._data, indent=2).encode("utf-8"))
        except Exception as e:
            logger.error("Failed to save usage data: %s", e)

    @synchronized
    def record_usage(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        latency_seconds: float,
        is_error: bool = False,
        is_local: bool = False,
    ) -> float:
        """Record inference event, calculate cost, update metrics, and return estimated cost."""
        input_tokens = max(0, int(input_tokens))
        output_tokens = max(0, int(output_tokens))
        # Partial output can be billable even when the stream subsequently fails.
        cost = 0.0 if is_local or provider == "ollama" else estimate_cost(model, input_tokens, output_tokens)
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # Global totals
        self._data["total_requests"] += 1
        self._data["total_input_tokens"] += input_tokens
        self._data["total_output_tokens"] += output_tokens
        self._data["total_cost_usd"] = round(self._data["total_cost_usd"] + cost, 6)
        if is_error:
            self._data["total_errors"] += 1

        # Per-provider stats
        prov_dict = self._data["providers"].setdefault(provider, {
            "requests": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
            "errors": 0,
            "total_latency_seconds": 0.0,
        })
        prov_dict["requests"] += 1
        prov_dict["input_tokens"] += input_tokens
        prov_dict["output_tokens"] += output_tokens
        prov_dict["cost_usd"] = round(prov_dict["cost_usd"] + cost, 6)
        prov_dict["total_latency_seconds"] = round(prov_dict["total_latency_seconds"] + latency_seconds, 3)
        if is_error:
            prov_dict["errors"] += 1

        # Per-model stats
        mod_dict = self._data["models"].setdefault(model, {
            "requests": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "cost_usd": 0.0,
            "errors": 0,
        })
        mod_dict["requests"] += 1
        mod_dict["input_tokens"] += input_tokens
        mod_dict["output_tokens"] += output_tokens
        mod_dict["cost_usd"] = round(mod_dict["cost_usd"] + cost, 6)
        if is_error:
            mod_dict["errors"] += 1

        # Daily stats
        day_dict = self._data["daily_usage"].setdefault(today, {
            "requests": 0,
            "tokens": 0,
            "cost_usd": 0.0,
        })
        day_dict["requests"] += 1
        day_dict["tokens"] += (input_tokens + output_tokens)
        day_dict["cost_usd"] = round(day_dict["cost_usd"] + cost, 6)

        self._save()
        return cost

    @synchronized
    def _clean_expired_reservations(self, now: float) -> None:
        """Removes expired spend reservations that were never committed or released."""
        reservations = self._data.setdefault("pending_reservations", {})
        expired = [rid for rid, r in list(reservations.items()) if r.get("expires_at", 0) < now]
        for rid in expired:
            del reservations[rid]

    @synchronized
    def _get_active_reserved_spend(self, today: str) -> float:
        """Calculates total pending spend reserved today."""
        now = datetime.now(timezone.utc).timestamp()
        self._clean_expired_reservations(now)
        reservations = self._data.get("pending_reservations", {})
        total_reserved = sum(
            r.get("amount_usd", 0.0)
            for r in reservations.values()
            if r.get("date") == today
        )
        return round(total_reserved, 6)

    @synchronized
    def reserve_spend(self, estimated_usd: float = 0.01, ttl_seconds: float = 300.0) -> tuple[bool, str, str]:
        """Atomically reserves spend capacity for a pending concurrent request."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        now = datetime.now(timezone.utc).timestamp()
        self._clean_expired_reservations(now)

        day_dict = self._data["daily_usage"].get(today, {})
        current_cost = day_dict.get("cost_usd", 0.0)
        daily_budget = self._data.get("daily_budget_usd", 5.0)
        active_reserved = self._get_active_reserved_spend(today)

        if daily_budget > 0 and (current_cost + active_reserved + estimated_usd) > daily_budget:
            return False, "", f"Daily AI budget limit exceeded by pending concurrent reservation (${current_cost + active_reserved + estimated_usd:.2f} / ${daily_budget:.2f})."

        reservation_id = f"res_{int(now)}_{len(self._data.get('pending_reservations', {})) + 1}"
        self._data.setdefault("pending_reservations", {})[reservation_id] = {
            "amount_usd": estimated_usd,
            "date": today,
            "created_at": now,
            "expires_at": now + ttl_seconds,
        }
        return True, reservation_id, "Reservation active."

    @synchronized
    def release_spend(self, reservation_id: str) -> None:
        """Releases a spend reservation without recording cost."""
        reservations = self._data.setdefault("pending_reservations", {})
        reservations.pop(reservation_id, None)

    @synchronized
    def commit_spend(
        self,
        reservation_id: str,
        provider: str,
        model: str,
        input_tokens: int,
        output_tokens: int,
        latency_seconds: float = 0.0,
        is_error: bool = False,
        is_local: bool = False,
    ) -> float:
        """Commits actual spend, releasing the reservation and recording usage atomically."""
        self.release_spend(reservation_id)
        return self.record_usage(
            provider=provider,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_seconds=latency_seconds,
            is_error=is_error,
            is_local=is_local,
        )

    @synchronized
    def check_budget_limits(self) -> tuple[bool, str]:
        """Check if daily budget or token limit has been exceeded."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        day_dict = self._data["daily_usage"].get(today, {})
        current_cost = day_dict.get("cost_usd", 0.0)
        current_tokens = day_dict.get("tokens", 0)

        daily_budget = self._data.get("daily_budget_usd", 5.0)
        daily_tokens = self._data.get("daily_token_limit", 500000)

        active_reserved_usd = self._get_active_reserved_spend(today)

        if daily_budget > 0 and (current_cost + active_reserved_usd) >= daily_budget:
            return False, f"Daily AI budget limit reached (${current_cost + active_reserved_usd:.2f} / ${daily_budget:.2f})."
        if daily_tokens > 0 and current_tokens >= daily_tokens:
            return False, f"Daily AI token limit reached ({current_tokens:,} / {daily_tokens:,} tokens)."
        return True, "Within budget limits."

    @synchronized
    def reserve_audio_request(self, kind: str, *, limit: int = 50) -> bool:
        """Reserve a bounded daily audio call, including failed/cancelled attempts.

        This counter is not token or dollar metering. Unknown audio prices must
        not be represented as a fabricated zero-cost usage event.
        """
        if kind not in {"tts", "stt"} or type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Invalid bounded audio allowance.")
        if not self.check_budget_limits()[0]:
            return False
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        candidate = deepcopy(self._data)
        daily = candidate.setdefault("audio_requests", {}).setdefault(today, {"tts": 0, "stt": 0})
        count = daily.get(kind, 0)
        if type(count) is not int or count < 0 or count >= limit:
            return False
        daily[kind] = count + 1
        try:
            atomic_write(self.storage_path, json.dumps(candidate, indent=2).encode("utf-8"))
        except OSError:
            return False
        self._data = candidate
        return True

    @synchronized
    def set_budget_limits(self, daily_budget_usd: float | None = None, daily_token_limit: int | None = None) -> None:
        if daily_budget_usd is not None and daily_budget_usd >= 0:
            self._data["daily_budget_usd"] = float(daily_budget_usd)
        if daily_token_limit is not None and daily_token_limit >= 0:
            self._data["daily_token_limit"] = int(daily_token_limit)
        self._save()

    @synchronized
    def get_summary(self) -> dict[str, Any]:
        """Return formatted usage metrics for the UI."""
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        day_dict = self._data["daily_usage"].get(today, {"requests": 0, "tokens": 0, "cost_usd": 0.0})
        return {
            "total_requests": self._data["total_requests"],
            "total_input_tokens": self._data["total_input_tokens"],
            "total_output_tokens": self._data["total_output_tokens"],
            "total_tokens": self._data["total_input_tokens"] + self._data["total_output_tokens"],
            "total_cost_usd": round(self._data["total_cost_usd"], 4),
            "total_errors": self._data["total_errors"],
            "daily_requests": day_dict["requests"],
            "daily_tokens": day_dict["tokens"],
            "daily_cost_usd": round(day_dict["cost_usd"], 4),
            "daily_budget_usd": self._data.get("daily_budget_usd", 5.0),
            "daily_token_limit": self._data.get("daily_token_limit", 500000),
            "providers": deepcopy(self._data["providers"]),
            "models": deepcopy(self._data["models"]),
            "daily_audio_requests": deepcopy(self._data.get("audio_requests", {}).get(today, {"tts": 0, "stt": 0})),
            "daily_audio_request_limit": 50,
            "audio_cost_metering": "unavailable",
        }

    @synchronized
    def reset(self) -> None:
        """Reset usage metrics."""
        budget = self._data.get("daily_budget_usd", 5.0)
        tokens = self._data.get("daily_token_limit", 500000)
        self._data = self._default_data()
        self._data.update(daily_budget_usd=budget, daily_token_limit=tokens)
        self._save()


_usage_instance: UsageTracker | None = None


def get_usage_tracker() -> UsageTracker:
    global _usage_instance
    if _usage_instance is None:
        _usage_instance = UsageTracker()
    return _usage_instance
