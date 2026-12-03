"""Autonomous Agent Planner for structured multi-step reasoning."""

from __future__ import annotations

import json
import logging
from typing import Any
import uuid

from .contracts import AgentStep, BlockDecision, FinishDecision, PlannerDecision, ToolCall, ToolDecision

logger = logging.getLogger("adix.agent.planner")

SYSTEM_PROMPT = """You are ADIX, an autonomous personal assistant for Windows.
You achieve the user's goal by choosing available tools step-by-step.

Rules:
1. Always think step-by-step before choosing an action.
2. Only call tools that are listed in the available tools specification.
3. Respond strictly with a single JSON object. Do not output conversational prose outside the JSON.
4. When you need to execute a tool:
   {"thought": "Explain your rationale", "tool": "tool_name", "arguments": { ... }}
5. When the user's goal is fully achieved and you have verified the results:
   {"thought": "Explain verification", "action": "finish", "verdict": "Summary of achievements", "evidence": ["file or result evidence"]}
6. If the goal is blocked or impossible to complete with available tools:
   {"thought": "Explain blocker", "action": "block", "verdict": "Precise reason why work is blocked"}
"""


def extract_json_payload(text: str) -> dict[str, Any]:
    """Parse one bounded JSON object; embedded/quoted instructions are not calls."""
    if not isinstance(text, str) or len(text.encode("utf-8")) > 131_072:
        raise ValueError("Planner returned invalid structured output.")
    clean = text.strip()
    if clean.startswith("```"):
        lines = clean.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        clean = "\n".join(lines).strip()

    def unique_fields(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError
            result[key] = value
        return result

    def reject_constant(_value):
        raise ValueError

    try:
        data = json.loads(clean, object_pairs_hook=unique_fields, parse_constant=reject_constant)
        if isinstance(data, dict):
            return data
    except (ValueError, TypeError, RecursionError):
        pass
    raise ValueError("Planner returned invalid structured output.")


class AgentPlanner:
    """Plans multi-step execution by reasoning over past steps and observations."""

    def __init__(self, model_adapter: Any = None) -> None:
        self.model_adapter = model_adapter

    def build_prompt_messages(
        self,
        goal: str,
        schemas: list[dict[str, Any]],
        history: list[AgentStep],
    ) -> list[dict[str, str]]:
        tool_descriptions = json.dumps(schemas, indent=2)
        system_content = f"{SYSTEM_PROMPT}\n\nAvailable Tools:\n{tool_descriptions}"

        user_content = f"Goal: {goal}\n\nExecution History:"
        if not history:
            user_content += "\nNo steps executed yet. Choose the first tool to begin."
        else:
            for step in history:
                user_content += f"\n--- Step {step.step_index} ---"
                user_content += f"\nThought: {step.thought}"
                if step.tool_call:
                    user_content += f"\nTool Called: {step.tool_call.tool_name} with {json.dumps(step.tool_call.arguments)}"
                if step.tool_result:
                    status_str = "SUCCESS" if step.tool_result.success else "FAILED"
                    user_content += f"\nObservation ({status_str}): {json.dumps(step.tool_result.output or step.tool_result.error)}"
                if step.verdict:
                    user_content += f"\nVerdict: {step.verdict}"

            user_content += "\nBased on the observations above, determine the next action or finish."

        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]

    async def plan_next_step(
        self,
        goal: str,
        schemas: list[dict[str, Any]],
        history: list[AgentStep],
        step_index: int,
    ) -> PlannerDecision:
        """Return an explicit tool, finish or block decision; prose is not proof."""
        allowed_tool_names = {s["name"] for s in schemas}

        if self.model_adapter is not None:
            messages = self.build_prompt_messages(goal, schemas, history)
            res = await self.model_adapter.generate(messages)
            text = res.get("text", "")
            data = extract_json_payload(text)
        else:
            # Deterministic default heuristic planner for environments without LLM active
            data = self._heuristic_plan(goal, history, allowed_tool_names)

        thought = data.get("thought", "Determining next step")
        if not isinstance(thought, str) or len(thought) > 2000:
            raise ValueError("Planner returned invalid structured output.")
        action = data.get("action")

        if action in ("finish", "block"):
            if data.keys() - {"action", "thought", "verdict", "evidence"}:
                raise ValueError("Planner returned ambiguous terminal output.")
            verdict = data.get("verdict")
            if not isinstance(verdict, str) or not 1 <= len(verdict.strip()) <= 2000:
                raise ValueError("Planner returned an invalid terminal reason.")
            # Evidence strings are model claims and intentionally discarded.
            return FinishDecision(verdict.strip(), thought) if action == "finish" else BlockDecision(verdict.strip(), thought)

        if action is not None or data.keys() - {"thought", "tool", "arguments"}:
            raise ValueError("Planner returned an invalid action.")

        tool_name = data.get("tool")
        if not isinstance(tool_name, str) or not tool_name or tool_name not in allowed_tool_names:
            raise ValueError("Planner selected an invalid or unpermitted tool.")

        arguments = data.get("arguments", {})
        if not isinstance(arguments, dict):
            raise ValueError("Planner returned invalid tool arguments.")

        call_id = f"call_{uuid.uuid4().hex[:8]}"
        tool_call = ToolCall(call_id=call_id, tool_name=tool_name, arguments=arguments)
        return ToolDecision(thought, tool_call)

    def _heuristic_plan(
        self, goal: str, history: list[AgentStep], allowed_tools: set[str]
    ) -> dict[str, Any]:
        """Deterministic heuristic for common workflows (web, game, workspace)."""
        goal_lower = goal.lower()

        # Check what has been done in history
        called_tools = [s.tool_call.tool_name for s in history if s.tool_call
                        and s.tool_result and s.tool_result.success]

        if "game" in goal_lower and "create_project" in allowed_tools:
            if "create_project" not in called_tools:
                game_type = "snake"
                if "space" in goal_lower:
                    game_type = "space_shooter"
                elif "breakout" in goal_lower:
                    game_type = "breakout"
                return {
                    "thought": f"Scaffolding {game_type} game project",
                    "tool": "create_project",
                    "arguments": {"target": "game", "title": "Arcade Game", "prompt": goal, "game_type": game_type},
                }
            if "verify_project" not in called_tools and "verify_project" in allowed_tools:
                return {
                    "thought": "Checking the generated canvas and local asset structure",
                    "tool": "verify_project",
                    "arguments": {"target": "game"},
                }
            return {
                "thought": "Game scaffold and structural check produced",
                "action": "finish",
                "verdict": "Game scaffold produced; runtime behavior requires separate acceptance.",
            }

        if any(w in goal_lower for w in ("website", "web", "site", "landing")) and "create_project" in allowed_tools:
            if "create_project" not in called_tools:
                return {
                    "thought": "Scaffolding web project structure",
                    "tool": "create_project",
                    "arguments": {"target": "web", "title": "Web Application", "prompt": goal},
                }
            if "verify_project" not in called_tools and "verify_project" in allowed_tools:
                return {
                    "thought": "Verifying web page structure and assets",
                    "tool": "verify_project",
                    "arguments": {"target": "web"},
                }
            return {
                "thought": "Web scaffold and structural check produced",
                "action": "finish",
                "verdict": "Web scaffold produced; browser behavior requires separate acceptance.",
            }

        if any(w in goal_lower for w in ("organize", "sort", "গোছাও", "সাজাও", "অর্গানাইজ")) and "organize_workspace" in allowed_tools:
            if "organize_workspace" not in called_tools:
                return {
                    "thought": "Organizing workspace files into categorized subfolders",
                    "tool": "organize_workspace",
                    "arguments": {"destination_dir": "organized"},
                }
            return {
                "thought": "Workspace organization completed and manifest generated",
                "action": "finish",
                "verdict": "Files successfully organized into categorized subfolders",
            }

        if any(w in goal_lower for w in ("summarize", "summary", "সারসংক্ষেপ", "রিপোর্ট", "brief", "document")) and "summarize_document" in allowed_tools:
            if "summarize_document" not in called_tools:
                return {
                    "thought": "Generating structured executive summary for document",
                    "tool": "summarize_document",
                    "arguments": {"rel_path": "notes.md"},
                }
            return {
                "thought": "Document summarized and report saved",
                "action": "finish",
                "verdict": "Executive summary report generated",
            }

        # Diagnostics may inspect the workspace; inspection never completes an
        # unsupported goal or attests browser/build/native behavior.
        if "list_files" in allowed_tools and "list_files" not in called_tools:
            return {
                "thought": "Listing workspace files to inspect current state",
                "tool": "list_files",
                "arguments": {},
            }

        return {
            "thought": "No supported diagnostic workflow can establish this goal",
            "action": "block",
            "verdict": "This goal needs a supported workflow and observed acceptance checks.",
        }
