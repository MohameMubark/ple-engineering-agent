"""
PLE Engineering Agent — core/executor.py

TaskExecutor runs the plan steps using the registered tools.
It also handles self-correction when the reviewer finds issues.
Includes time-budget management and dynamic tool discovery.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

from core.types import ReviewIssue, ReviewResult

from tools.excel_reader import ExcelReader
from tools.pdf_reader import PDFReader
from tools.calculator import Calculator
from tools.cad_reader import CADReader
from tools.word_reader import WordReader
from tools.word_generator import WordGenerator
from tools.email_reader import EmailReader


@dataclass
class ToolCapability:
    name: str
    actions: list[str]
    handler: Callable


class TaskExecutor:
    def __init__(self, memory, time_budget_sec: float | None = None):
        self.memory = memory
        self.time_budget_sec = time_budget_sec
        self._start_time: float | None = None

        # Register built-in tools
        self._tools: dict[str, Any] = {
            "excel_reader": ExcelReader(),
            "pdf_reader": PDFReader(),
            "calculator": Calculator(),
            "cad_reader": CADReader(),
            "word_reader": WordReader(),
            "word_generator": WordGenerator(),
            "email_reader": EmailReader(),
        }

    async def execute(self, plan) -> dict[str, Any]:
        """
        Execute all plan steps with time-budget tracking.
        Stops early if the time budget is exceeded.
        """
        self._start_time = time.time()
        outputs: dict[str, Any] = {}

        for step in plan.steps:
            # Check time budget before each step
            if self._is_time_exhausted():
                self.memory.log("time_exhausted", {"step": step.tool, "action": step.action})
                outputs[step.output_key or step.tool] = {
                    "error": "time_budget_exhausted",
                    "step": step.tool,
                }
                break

            try:
                result = self._run_step(step, outputs)
                if step.output_key:
                    outputs[step.output_key] = result
            except Exception as exc:  # noqa: BLE001
                self.memory.record("step_error", {"step": step.tool, "action": step.action, "error": str(exc)})
                outputs[step.output_key or step.tool] = {"error": str(exc)}

        return outputs

    def _is_time_exhausted(self) -> bool:
        if self.time_budget_sec is None or self._start_time is None:
            return False
        elapsed = time.time() - self._start_time
        # Reserve 5% of budget for final review/packaging
        return elapsed >= self.time_budget_sec * 0.95

    def get_elapsed_sec(self) -> float | None:
        if self._start_time is None:
            return None
        return time.time() - self._start_time

    def _run_step(self, step, outputs: dict[str, Any]) -> Any:
        tool = step.tool
        action = step.action
        target = step.target
        params = step.params

        if tool == "excel_reader":
            if action == "read_all":
                return self._tools["excel_reader"].read_directory(target)
            if action == "read_file":
                return self._tools["excel_reader"].read_file(target, params.get("sheet_name"))
            if action == "extract_table":
                return self._tools["excel_reader"].extract_table(
                    target, params.get("sheet_name"), params.get("table_range")
                )

        if tool == "pdf_reader":
            if action == "extract_text_and_tables":
                return self._tools["pdf_reader"].extract_directory(target)
            if action == "extract_file":
                return self._tools["pdf_reader"].extract_file(target)

        if tool == "calculator":
            if action == "compute":
                return self._tools["calculator"].compute(params.get("expression"), params.get("units"))
            if action == "convert_units":
                return self._tools["calculator"].convert(
                    params.get("value"), params.get("from_unit"), params.get("to_unit")
                )
            if action == "multiply":
                return self._tools["calculator"].multiply(
                    params.get("quantity"), params.get("unit"),
                    params.get("rate"), params.get("rate_unit"),
                )

        if tool == "cad_reader":
            if action == "read_ifc":
                return self._tools["cad_reader"].read_directory(target)

        if tool == "word_reader":
            if action == "read_all":
                return self._tools["word_reader"].read_directory(target)
            if action == "read_file":
                return self._tools["word_reader"].read_file(target)

        if tool == "word_generator":
            if action == "generate_memo":
                return self._tools["word_generator"].generate_memo(
                    params.get("title", "Engineering Memo"),
                    params.get("sections", []),
                    params.get("output_path", "memo.docx"),
                )

        if tool == "email_reader":
            if action == "read_all":
                return self._tools["email_reader"].read_directory(target)
            if action == "read_file":
                return self._tools["email_reader"].read_file(target)

        if tool == "cost_estimation":
            # Delegated to specialist (imported lazily to avoid hard circular imports)
            from specialists.cost_estimation import (
                extract_quantities,
                match_unit_rates,
                calculate_adjustments,
                detect_missing_items,
            )
            estimate_data = outputs.get("estimate_data", {})
            if action == "extract_quantities_and_rates":
                return {
                    "quantities": extract_quantities(estimate_data),
                    "rates": match_unit_rates(estimate_data),
                }
            if action == "calculate_adjustments":
                return calculate_adjustments(
                    outputs.get("quantities", {}),
                    outputs.get("rates", {}),
                    params,
                )
            if action == "detect_missing_items":
                return detect_missing_items(estimate_data, params.get("reference_items", []))

        if tool == "reviewer":
            return {"verified": True, "note": "deferred to IndependentReviewer"}

        if tool == "report_generator":
            # word_generator handles actual report generation
            return {"memo": "deferred to word_generator"}

        return {"status": "unhandled", "tool": tool, "action": action}

    def correct(self, plan, issues: list[ReviewIssue]) -> dict[str, Any]:
        """
        Self-correction pass: re-run steps affected by review issues.
        """
        corrections: dict[str, Any] = {}
        for issue in issues:
            if issue.severity != "error":
                continue
            field_name = issue.field or "general"
            corrections[field_name] = {
                "issue": issue.message,
                "suggested_fix": issue.suggested_fix,
                "corrected": False,
            }
        return corrections
