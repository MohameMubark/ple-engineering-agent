"""
PLE Engineering Agent — core/planner.py

TaskPlanner reads the task instruction and task.toml, then produces an
execution plan: which files to read, which tools to call, what calculations
to run, and what deliverables to produce.

No project-specific data is hardcoded here — everything is driven by the
task's own instruction file.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.types import PlanStep, TaskPlan


class TaskPlanner:
    def __init__(self, memory):
        self.memory = memory

    def plan(
        self,
        instruction: str,
        task_dir: str,
        required_deliverables: list[str],
    ) -> TaskPlan:
        """
        Build an execution plan from the task instruction.

        The LLM would normally do this reasoning. Here we implement a
        deterministic fallback that scans the instruction for keywords and
        maps them to tools.
        """
        task_dir_path = Path(task_dir)
        instruction_lower = instruction.lower()

        plan = TaskPlan(
            task_id=self.memory.task_id,
            required_deliverables=list(required_deliverables),
        )

        # ---- Detect discipline from keywords ----
        if any(k in instruction_lower for k in ["civil", "earthwork", "grading", "drainage", "settlement", "foundation"]):
            plan.discipline = "civil"
        elif any(k in instruction_lower for k in ["structural", "steel", "concrete", "seismic", "wind", "diaphragm"]):
            plan.discipline = "structural"
        elif any(k in instruction_lower for k in ["electrical", "cable", "feeder", "solar", "voltage", "conduit"]):
            plan.discipline = "electrical"
        elif any(k in instruction_lower for k in ["mechanical", "hvac", "fire", "cooling", "mep", "piping"]):
            plan.discipline = "mechanical"

        # ---- Detect grading type ----
        if "rubric" in instruction_lower:
            plan.grading_type = "rubric"
        elif "checks-judge" in instruction_lower or "checks judge" in instruction_lower:
            plan.grading_type = "checks-judge"
        elif "checks" in instruction_lower:
            plan.grading_type = "checks"

        # ---- Read task.toml if present ----
        task_toml_path = task_dir_path / "task.toml"
        if task_toml_path.exists():
            self._read_task_toml(plan, task_toml_path)

        # ---- Discover input files in task directory ----
        if task_dir_path.exists():
            for f in sorted(task_dir_path.rglob("*")):
                if f.is_file():
                    rel = str(f.relative_to(task_dir_path))
                    if rel not in plan.input_files:
                        plan.input_files.append(rel)

        # ---- Build tool steps heuristically ----
        has_excel = any(f.lower().endswith((".xlsx", ".xls")) for f in plan.input_files)
        has_pdf = any(f.lower().endswith(".pdf") for f in plan.input_files)
        has_ifc = any(f.lower().endswith(".ifc") for f in plan.input_files)
        has_docx = any(f.lower().endswith(".docx") for f in plan.input_files)
        has_eml = any(f.lower().endswith((".eml", ".msg")) for f in plan.input_files)

        if has_excel:
            plan.steps.append(
                PlanStep(
                    tool="excel_reader",
                    action="read_all",
                    target=".",
                    params={"sheet_names": None},
                    output_key="estimate_data",
                )
            )
            plan.steps.append(
                PlanStep(
                    tool="cost_estimation",
                    action="extract_quantities_and_rates",
                    target="estimate_data",
                    output_key="quantities",
                )
            )

        if has_pdf:
            plan.steps.append(
                PlanStep(
                    tool="pdf_reader",
                    action="extract_text_and_tables",
                    target=".",
                    output_key="drawing_data",
                )
            )

        if has_ifc:
            plan.steps.append(
                PlanStep(
                    tool="cad_reader",
                    action="read_ifc",
                    target=".",
                    output_key="ifc_model",
                )
            )

        if has_docx:
            plan.steps.append(
                PlanStep(
                    tool="word_reader",
                    action="read_all",
                    target=".",
                    output_key="word_documents",
                )
            )

        if has_eml:
            plan.steps.append(
                PlanStep(
                    tool="email_reader",
                    action="read_all",
                    target=".",
                    output_key="emails",
                )
            )

        # Always add verification step
        plan.steps.append(
            PlanStep(
                tool="reviewer",
                action="verify",
                target="all_outputs",
                output_key="verification",
            )
        )

        # Report generation for rubric / checks-judge tasks
        if plan.grading_type in ("rubric", "checks-judge"):
            plan.steps.append(
                PlanStep(
                    tool="report_generator",
                    action="generate_memo",
                    target="verification",
                    output_key="memo",
                )
            )

        plan.notes = (
            f"Discipline: {plan.discipline}; Grading: {plan.grading_type}; "
            f"Steps: {len(plan.steps)}; Files: {len(plan.input_files)}"
        )
        return plan

    def _read_task_toml(self, plan: TaskPlan, toml_path: Path):
        """Read task.toml to extract grading type, deliverables, and limits."""
        try:
            import tomllib  # Python 3.11+
        except ImportError:
            try:
                import tomli as tomllib  # type: ignore
            except ImportError:
                tomllib = None

        if tomllib is None:
            return

        try:
            with open(toml_path, "rb") as f:
                data = tomllib.load(f)

            agent = data.get("agent", {})
            verifier = data.get("verifier", {})

            # Extract deliverables
            if "deliverables" in data:
                dels = data["deliverables"]
                if isinstance(dels, list):
                    for d in dels:
                        if isinstance(d, str) and d not in plan.required_deliverables:
                            plan.required_deliverables.append(d)
                        elif isinstance(d, dict) and "path" in d:
                            p = d["path"]
                            if isinstance(p, str) and p not in plan.required_deliverables:
                                plan.required_deliverables.append(p)

            # Extract grading type
            if plan.grading_type is None:
                gt = verifier.get("type") or agent.get("grading_type")
                if gt:
                    plan.grading_type = str(gt).lower()

            # Extract time limit
            tl = agent.get("timeout_sec") or agent.get("time_limit_min")
            if tl:
                plan.notes += f"; TimeLimit: {tl}s"

        except Exception:  # noqa: BLE001
            pass  # Non-fatal; planner continues with heuristics
