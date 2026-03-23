"""Task model for crew."""

from typing import TypedDict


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


def status_glyph(task: Task) -> str:
    """Return the display glyph for a task's status."""
    return "✓" if task.get("status") == "done" else "○"
