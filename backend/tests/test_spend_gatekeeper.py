from datetime import datetime, timezone
from pathlib import Path

from adix.ai.usage_tracker import UsageTracker, estimate_cost


def test_unknown_cloud_model_is_not_free():
    # Unknown cloud models must not return 0.0
    cost_unknown = estimate_cost("gemini-3.0-ultra-enterprise", 10_000, 5_000)
    assert cost_unknown > 0.0, "Unknown cloud model should not default to $0.00"

    cost_claude_unknown = estimate_cost("claude-4-sonnet-2027", 10_000, 5_000)
    assert cost_claude_unknown > 0.0, "Unknown cloud model should not default to $0.00"


def test_local_model_remains_free():
    assert estimate_cost("qwen3.5:4b", 50_000, 20_000) == 0.0
    assert estimate_cost("llama3.2:latest", 50_000, 20_000) == 0.0
    assert estimate_cost("ollama/mistral:7b", 50_000, 20_000) == 0.0
    assert estimate_cost("mock-local-model", 50_000, 20_000) == 0.0


def test_spend_reservation_lifecycle(tmp_path: Path):
    tracker = UsageTracker(tmp_path / "usage.json")
    tracker.set_budget_limits(daily_budget_usd=1.0)

    # 1. Reserve $0.20
    ok, res_id, msg = tracker.reserve_spend(estimated_usd=0.20)
    assert ok is True
    assert res_id.startswith("res_")

    # 2. Releasing reservation restores allowance
    tracker.release_spend(res_id)
    assert tracker._get_active_reserved_spend(datetime.now(timezone.utc).strftime("%Y-%m-%d")) == 0.0

    # 3. Reserve and commit actual spend
    ok2, res_id2, _ = tracker.reserve_spend(estimated_usd=0.10)
    assert ok2 is True
    actual_cost = tracker.commit_spend(
        res_id2,
        provider="openai",
        model="gpt-4o",
        input_tokens=10_000,
        output_tokens=5_000,
    )
    assert actual_cost > 0.0
    summary = tracker.get_summary()
    assert summary["daily_cost_usd"] > 0.0
    # Reservation was cleaned up on commit
    assert tracker._get_active_reserved_spend(datetime.now(timezone.utc).strftime("%Y-%m-%d")) == 0.0


def test_spend_reservation_blocks_over_budget(tmp_path: Path):
    tracker = UsageTracker(tmp_path / "usage.json")
    # Low budget of $0.05
    tracker.set_budget_limits(daily_budget_usd=0.05)

    # First reservation takes $0.04 -> succeeds
    ok1, res1, _ = tracker.reserve_spend(0.04)
    assert ok1 is True

    # Second concurrent reservation of $0.02 would total $0.06 > $0.05 -> fails closed
    ok2, res2, err_msg = tracker.reserve_spend(0.02)
    assert ok2 is False
    assert res2 == ""
    assert "Daily AI budget limit exceeded" in err_msg

