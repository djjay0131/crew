"""Task model for crew."""

import uuid
from datetime import datetime
from typing import Any, TypedDict


class Task(TypedDict, total=False):
    """A crew task."""

    id: str
    title: str
    status: str  # "todo" | "done"
    priority: str | None  # "high" | "medium" | "low" | None
    notes: str
    due_date: str | None
    tags: list[str]
    agent_output: str | None
    created_at: str


VALID_STATUSES = ["todo", "done"]
VALID_PRIORITIES = ["high", "medium", "low"]


def status_glyph(task: Task) -> str:
    """Return the display glyph for a task's status."""
    return "✓" if task.get("status") == "done" else "○"


def create_task(
    title: str,
    status: str = "todo",
    priority: str | None = None,
    due_date: str | None = None,
    tags: list[str] | None = None,
    notes: str = "",
    existing_ids: set[str] | None = None,
) -> Task:
    """Create a new Task with generated id and timestamp."""
    ids = existing_ids or set()
    task_id = uuid.uuid4().hex[:8]
    attempts = 0
    while task_id in ids and attempts < 10:
        task_id = uuid.uuid4().hex[:8]
        attempts += 1
    return Task(
        id=task_id,
        title=title,
        status=status,
        priority=priority,
        due_date=due_date,
        tags=tags or [],
        notes=notes,
        agent_output=None,
        created_at=datetime.now().isoformat(),
    )


def toggle_status(task: Task) -> Task:
    """Return a copy of task with status toggled between todo and done."""
    updated = dict(task)
    updated["status"] = "done" if task.get("status") != "done" else "todo"
    return Task(**updated)


def update_task(existing: Task, **changes: Any) -> Task:
    """Return a copy of existing task with specified fields updated.

    Only keys present in changes are overwritten. This preserves fields
    not visible in inline edit (e.g. priority, tags, notes).
    """
    updated = dict(existing)
    for key, value in changes.items():
        updated[key] = value
    return Task(**updated)
