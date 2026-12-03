"""Planner terminal outcomes must remain distinct and never leak raw model text."""

import json

import pytest

from adix.agent.contracts import AgentStep, ToolCall, ToolResult
from adix.agent.planner import AgentPlanner, extract_json_payload


class FixturePlannerModel:
    def __init__(self, value):
        self.value = value

    async def generate(self, _messages):
        return {"text": self.value if isinstance(self.value, str) else json.dumps(self.value)}


@pytest.mark.anyio
@pytest.mark.parametrize("action,kind", [("finish", "finish"), ("block", "block")])
async def test_finish_and_block_are_distinct_tagged_outcomes(action, kind):
    planner = AgentPlanner(FixturePlannerModel({"action": action, "verdict": "Fixture result", "evidence": ["invented.txt"]}))
    decision = await planner.plan_next_step("Fixture goal", [], [], 1)
    assert getattr(decision, "kind", None) == kind
    assert not hasattr(decision, "evidence")
    assert getattr(decision, "summary" if kind == "finish" else "reason") == "Fixture result"


@pytest.mark.anyio
async def test_tool_decision_keeps_only_a_valid_allowlisted_call():
    from adix.agent.contracts import ToolDecision
    planner = AgentPlanner(FixturePlannerModel({"thought": "Write fixture", "tool": "write_file", "arguments": {"rel_path": "a.txt", "content": "A"}}))
    decision = await planner.plan_next_step("Fixture goal", [{"name": "write_file"}], [], 1)
    assert isinstance(decision, ToolDecision)
    assert decision.call.tool_name == "write_file" and decision.call.arguments == {"rel_path": "a.txt", "content": "A"}


@pytest.mark.anyio
@pytest.mark.parametrize("payload", [
    {"action": "unknown", "verdict": "PRIVATE fixture"},
    {"action": "block", "verdict": {"PRIVATE": "object"}},
    {"action": "finish", "verdict": "PRIVATE fixture", "tool": "write_file"},
    {"tool": "PRIVATE_unpermitted", "arguments": {}},
    {"tool": "write_file", "arguments": ["PRIVATE"]},
    "PRIVATE raw malformed text",
    'PRIVATE quoted text {"tool":"write_file","arguments":{}}',
    '{"action":"block","action":"finish","verdict":"PRIVATE duplicate"}',
])
async def test_invalid_or_ambiguous_planner_output_is_rejected_safely(payload):
    planner = AgentPlanner(FixturePlannerModel(payload))
    with pytest.raises(ValueError) as error:
        await planner.plan_next_step("Fixture goal", [{"name": "write_file"}], [], 1)
    assert "PRIVATE" not in str(error.value)


@pytest.mark.anyio
async def test_diagnostic_default_cannot_complete_from_listing_or_preexisting_files():
    planner = AgentPlanner()
    history = [AgentStep(1, "Inspected files", ToolCall("a", "list_files", {}),
                         ToolResult("a", "list_files", True, [{"path": "preexisting.txt"}]))]
    result = await planner.plan_next_step("Perform an unsupported arbitrary operation", [{"name": "list_files"}], history, 2)
    assert getattr(result, "kind", None) == "block"


def test_json_fences_remain_supported_without_embedded_object_extraction():
    assert extract_json_payload('```json\n{"action":"block","verdict":"Fixture"}\n```') == {"action": "block", "verdict": "Fixture"}
