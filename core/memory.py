"""
PLE Engineering Agent — core/memory.py

TaskMemory holds short-term state for a single task run:
task_id, task_dir, instruction, and a log of all steps.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class TaskMemory:
    task_id: str | None = None
    task_dir: str | None = None
    instruction: str | None = None
    entries: list[dict[str, Any]] = field(default_factory=list)

    def reset(self, task_id: str, task_dir: str, instruction: str):
        self.task_id = task_id
        self.task_dir = task_dir
        self.instruction = instruction
        self.entries = []

    def record(self, key: str, value: Any):
        """Add an entry to the memory log."""
        self.entries.append({"key": key, "value": value})

    @property
    def log(self) -> list[dict[str, Any]]:
        """Backward-compatible alias for entries."""
        return self.entries
