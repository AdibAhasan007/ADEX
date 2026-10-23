"""ADIX Custom Skills Execution Engine

Executes custom workflows and multi-step tasks across sandboxed tools:
- Live Weather (Open-Meteo)
- Live Foreign Exchange (Open-ER)
- Live Gold / Commodity Spot Price
- Live Web Search (DuckDuckGo)
- System Hardware Telemetry
- Document Summarization
- Safe Mathematical Calculations

Zero arbitrary code/eval execution. Full step tracking, audit logging, and error boundaries.
"""

from __future__ import annotations

import ast
from datetime import datetime, timezone
import logging
import operator as op
import time
from typing import Any

from ..diagnostics import get_realtime_metrics
from ..services.live_data import LiveDataService
from ..specialists import DocumentSpecialist

logger = logging.getLogger("adix.skills.executor")

# Safe math operators for calculator tool
SAFE_OPERATORS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
    ast.USub: op.neg,
    ast.Mod: op.mod,
}


def _safe_eval_math(node: ast.AST) -> float:
    """Safely evaluate arithmetic expressions without using Python eval()."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    elif isinstance(node, ast.BinOp):
        left = _safe_eval_math(node.left)
        right = _safe_eval_math(node.right)
        op_func = SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        return float(op_func(left, right))
    elif isinstance(node, ast.UnaryOp):
        operand = _safe_eval_math(node.operand)
        op_func = SAFE_OPERATORS.get(type(node.op))
        if op_func is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return float(op_func(operand))
    raise ValueError(f"Unsupported expression node: {type(node).__name__}")


def safe_calculate(expression: str) -> float:
    """Parse and calculate arithmetic string securely."""
    tree = ast.parse(expression.strip(), mode="eval")
    return _safe_eval_math(tree.body)


class SkillToolRegistry:
    """Controlled registry of safe executable actions."""

    @staticmethod
    def get_weather(params: dict[str, Any]) -> dict[str, Any]:
        city = params.get("city", "Dhaka")
        return LiveDataService.get_instance().get_weather(city)

    @staticmethod
    def get_forex(params: dict[str, Any]) -> dict[str, Any]:
        base = params.get("base", "USD")
        return LiveDataService.get_instance().get_exchange_rates(base)

    @staticmethod
    def get_gold(params: dict[str, Any]) -> dict[str, Any]:
        return LiveDataService.get_instance().get_gold_price()

    @staticmethod
    def run_search(params: dict[str, Any]) -> dict[str, Any]:
        query = params.get("query") or params.get("q", "")
        max_res = int(params.get("max_results", 3))
        return LiveDataService.get_instance().web_search(query, max_results=max_res)

    @staticmethod
    def get_system_metrics(params: dict[str, Any]) -> dict[str, Any]:
        return get_realtime_metrics()

    @staticmethod
    def summarize_text(params: dict[str, Any]) -> dict[str, Any]:
        text = params.get("text", "")
        return DocumentSpecialist.summarize(text)

    @staticmethod
    def calculate(params: dict[str, Any]) -> dict[str, Any]:
        expr = params.get("expression") or params.get("expr", "")
        try:
            val = safe_calculate(expr)
            return {"success": True, "expression": expr, "result": val}
        except Exception as exc:
            return {"success": False, "expression": expr, "error": str(exc)}


TOOL_MAPPING = {
    "weather": SkillToolRegistry.get_weather,
    "forex": SkillToolRegistry.get_forex,
    "exchange_rate": SkillToolRegistry.get_forex,
    "gold": SkillToolRegistry.get_gold,
    "gold_price": SkillToolRegistry.get_gold,
    "search": SkillToolRegistry.run_search,
    "web_search": SkillToolRegistry.run_search,
    "system_metrics": SkillToolRegistry.get_system_metrics,
    "system_health": SkillToolRegistry.get_system_metrics,
    "summarize": SkillToolRegistry.summarize_text,
    "calculate": SkillToolRegistry.calculate,
}


class SkillExecutor:
    """Engine for executing structured skill workflows with audit history."""

    def __init__(self) -> None:
        self.history: list[dict[str, Any]] = []

    def execute_skill(
        self,
        skill_name: str,
        instructions_or_steps: str | list[dict[str, Any]],
        context: dict[str, Any] | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Execute a custom skill workflow and return structured audit logs."""
        start_time = time.perf_counter()
        context = context or {}
        step_logs: list[dict[str, Any]] = []

        # Parse instructions if passed as string
        steps: list[dict[str, Any]] = []
        if isinstance(instructions_or_steps, list):
            steps = instructions_or_steps
        elif isinstance(instructions_or_steps, str):
            clean_str = instructions_or_steps.strip()
            # Try parsing JSON array
            if clean_str.startswith("[") and clean_str.endswith("]"):
                import json
                try:
                    steps = json.loads(clean_str)
                except Exception:
                    steps = self._infer_steps_from_text(clean_str)
            else:
                steps = self._infer_steps_from_text(clean_str)

        if not steps:
            return {
                "success": False,
                "skill_name": skill_name,
                "error": "No executable steps identified in skill instructions.",
                "steps_executed": [],
                "duration_s": 0.0,
            }

        overall_success = True
        outputs: dict[str, Any] = {}

        for idx, step in enumerate(steps, start=1):
            tool_name = (step.get("tool") or step.get("action") or "").lower().strip()
            params = step.get("params", {})
            out_key = step.get("output_key", f"step_{idx}")

            handler = TOOL_MAPPING.get(tool_name)
            if not handler:
                step_logs.append({
                    "step": idx,
                    "tool": tool_name,
                    "status": "skipped",
                    "error": f"Unknown or unauthorized tool: '{tool_name}'",
                    "duration_s": 0.0,
                })
                overall_success = False
                continue

            if dry_run:
                step_logs.append({
                    "step": idx,
                    "tool": tool_name,
                    "status": "dry_run",
                    "params": params,
                    "duration_s": 0.0,
                })
                continue

            step_start = time.perf_counter()
            try:
                res = handler(params)
                step_dur = round(time.perf_counter() - step_start, 3)
                outputs[out_key] = res
                step_logs.append({
                    "step": idx,
                    "tool": tool_name,
                    "status": "success" if res.get("success", True) else "failed",
                    "duration_s": step_dur,
                    "result_summary": str(res)[:120],
                })
            except Exception as exc:
                step_dur = round(time.perf_counter() - step_start, 3)
                logger.error("Skill step %d (%s) failed: %s", idx, tool_name, exc)
                step_logs.append({
                    "step": idx,
                    "tool": tool_name,
                    "status": "error",
                    "error": str(exc),
                    "duration_s": step_dur,
                })
                overall_success = False

        total_dur = round(time.perf_counter() - start_time, 3)
        execution_record = {
            "success": overall_success,
            "skill_name": skill_name,
            "dry_run": dry_run,
            "steps_count": len(steps),
            "step_logs": step_logs,
            "outputs": outputs,
            "duration_s": total_dur,
            "executed_at": datetime.now(timezone.utc).isoformat(),
        }

        self.history.append(execution_record)
        if len(self.history) > 100:
            self.history = self.history[-100:]

        return execution_record

    def _infer_steps_from_text(self, text: str) -> list[dict[str, Any]]:
        """Infer structured tools from a natural language skill instruction."""
        lower = text.lower()
        steps: list[dict[str, Any]] = []

        if any(w in lower for w in ["weather", "আবহাওয়া", "forecast"]):
            city = "Dhaka"
            for c in ["chittagong", "sylhet", "rajshahi", "london", "new york"]:
                if c in lower:
                    city = c.capitalize()
                    break
            steps.append({"tool": "weather", "params": {"city": city}, "output_key": "weather_data"})

        if any(w in lower for w in ["forex", "exchange rate", "dollar", "ডলার"]):
            steps.append({"tool": "forex", "params": {"base": "USD"}, "output_key": "forex_data"})

        if any(w in lower for w in ["gold", "সোনার দাম", "স্বর্ণ"]):
            steps.append({"tool": "gold", "params": {}, "output_key": "gold_data"})

        if any(w in lower for w in ["system", "ram", "cpu", "মেমোরি", "hardware", "স্বাস্থ্য"]):
            steps.append({"tool": "system_metrics", "params": {}, "output_key": "system_health"})

        if any(w in lower for w in ["search", "খোঁজ", "খুঁজুন", "গুগল"]):
            # Extract query
            clean_q = text.replace("search", "").replace("খুঁজুন", "").strip()
            steps.append({"tool": "search", "params": {"query": clean_q or "Bangladesh tech"}, "output_key": "search_data"})

        return steps
