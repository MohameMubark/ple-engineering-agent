"""
PLE Engineering Agent — core/types.py

Shared data types used across core modules.
Placed here to avoid circular imports between executor.py and reviewer.py.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PlanStep:
    tool: str
    action: str
    target: str  # file path or data reference
    params: dict[str, Any] = field(default_factory=dict)
    output_key: str | None = None  # where to store result in memory


@dataclass
class TaskPlan:
    task_id: str
    discipline: str | None = None
    grading_type: str | None = None  # checks | rubric | checks-judge
    required_deliverables: list[str] = field(default_factory=list)
    input_files: list[str] = field(default_factory=list)
    steps: list[PlanStep] = field(default_factory=list)
    notes: str = ""


@dataclass
class ReviewIssue:
    severity: str  # "error" | "warning" | "info"
    message: str
    field: str | None = None
    suggested_fix: str | None = None


@dataclass
class ReviewResult:
    passed: bool
    issues: list[ReviewIssue] = field(default_factory=list)
    score: float | None = None


@dataclass
class DeliverableResult:
    path: str
    content: str | bytes | None = None
    notes: str = ""


@dataclass
class TaskResult:
    task_id: str
    status: str  # "ok", "partial", "error"
    deliverables: list[DeliverableResult] = field(default_factory=list)
    verification_passed: bool = False
    notes: str = ""
