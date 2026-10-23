"""Tests for Custom Skills Execution Engine and Tool Registry."""

import pytest
from adix.skills.executor import SkillExecutor, SkillToolRegistry, safe_calculate


def test_safe_calculate_math():
    assert safe_calculate("25 * 4 + 10") == 110.0
    assert safe_calculate("(100 - 20) / 4") == 20.0
    assert safe_calculate("2 ** 8") == 256.0


def test_safe_calculate_prevents_code_execution():
    with pytest.raises(ValueError):
        safe_calculate("__import__('os').system('echo pwn')")

    with pytest.raises(ValueError):
        safe_calculate("open('/etc/passwd')")


def test_skill_tool_registry_calculate():
    res = SkillToolRegistry.calculate({"expression": "15 * 6"})
    assert res["success"] is True
    assert res["result"] == 90.0

    bad_res = SkillToolRegistry.calculate({"expression": "import sys"})
    assert bad_res["success"] is False
    assert "error" in bad_res


def test_skill_executor_multi_step():
    executor = SkillExecutor()
    steps = [
        {
            "action": "calculate",
            "params": {"expression": "100 + 50"},
            "output_key": "sum_step",
        },
        {
            "action": "calculate",
            "params": {"expression": "2 * 3"},
            "output_key": "mul_step",
        },
    ]

    result = executor.execute_skill("math_pipeline", steps)
    assert result["success"] is True
    assert result["skill_name"] == "math_pipeline"
    assert result["steps_count"] == 2
    assert len(result["step_logs"]) == 2
    assert result["step_logs"][0]["status"] == "success"
    assert result["outputs"]["sum_step"]["result"] == 150.0
    assert result["outputs"]["mul_step"]["result"] == 6.0

    # Verify history is tracked
    history = executor.history
    assert len(history) >= 1
    assert history[-1]["skill_name"] == "math_pipeline"


def test_skill_executor_dry_run():
    executor = SkillExecutor()
    steps = [
        {"action": "weather", "params": {"city": "Dhaka"}},
    ]
    result = executor.execute_skill("weather_check", steps, dry_run=True)
    assert result["dry_run"] is True
    assert result["step_logs"][0]["status"] == "dry_run"
