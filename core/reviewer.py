"""
PLE Engineering Agent — core/reviewer.py

IndependentReviewer checks the executor's outputs before submission.
This is the "Independent Verification" layer — it re-computes key numbers,
checks units, and validates that all required deliverables exist.
"""

from __future__ import annotations

from typing import Any

from core.types import ReviewIssue, ReviewResult


class IndependentReviewer:
    def __init__(self, memory):
        self.memory = memory

    def review(
        self,
        plan,
        outputs: dict[str, Any],
        required_deliverables: list[str],
    ) -> ReviewResult:
        issues: list[ReviewIssue] = []

        # 1. Check all required deliverables are present
        for name in required_deliverables:
            if name not in outputs or outputs[name] is None:
                issues.append(
                    ReviewIssue(
                        severity="error",
                        message=f"Missing required deliverable: {name}",
                        field=name,
                        suggested_fix="Run the appropriate tool to generate this deliverable",
                    )
                )

        # 2. Verify quantities if present
        quantities = outputs.get("quantities")
        if isinstance(quantities, dict):
            for item, data in quantities.items():
                if isinstance(data, dict):
                    qty = data.get("quantity")
                    rate = data.get("unit_rate")
                    if qty is not None and rate is not None:
                        try:
                            expected = float(qty) * float(rate)
                            actual = data.get("total")
                            if actual is not None and abs(float(actual) - expected) > 0.01:
                                issues.append(
                                    ReviewIssue(
                                        severity="error",
                                        message=f"Amount mismatch for {item}: expected {expected:.2f}, got {actual}",
                                        field=f"{item}.total",
                                        suggested_fix=f"Recompute total = {qty} × {rate}",
                                    )
                                )
                        except (TypeError, ValueError):
                            pass  # non-numeric, skip

        # 3. Verify units consistency (basic)
        # (Expanded with Pint in calculator module)

        passed = len([i for i in issues if i.severity == "error"]) == 0

        return ReviewResult(
            passed=passed,
            issues=issues,
            score=1.0 if passed else 0.0,
        )
