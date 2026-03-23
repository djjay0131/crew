"""Tests for crew models module."""

from crew.models import Task, status_glyph


def test_status_glyph_returns_checkmark_for_done() -> None:
    """Done tasks should show a checkmark glyph."""
    task: Task = {"id": "1", "title": "Test", "status": "done"}
    assert status_glyph(task) == "✓"


def test_status_glyph_returns_circle_for_todo() -> None:
    """Todo tasks should show a circle glyph."""
    task: Task = {"id": "1", "title": "Test", "status": "todo"}
    assert status_glyph(task) == "○"


def test_status_glyph_returns_circle_when_status_missing() -> None:
    """Tasks without a status field default to circle (todo) glyph."""
    task: Task = {"id": "1", "title": "Test"}
    assert status_glyph(task) == "○"


def test_task_accepts_minimal_fields() -> None:
    """A Task dict with only id, title, and status is valid."""
    task: Task = {"id": "x", "title": "Minimal task", "status": "todo"}
    assert task["title"] == "Minimal task"
    assert task.get("priority") is None


def test_task_accepts_full_fields() -> None:
    """A Task dict with all fields is valid and values are accessible."""
    task: Task = {
        "id": "abc123",
        "title": "Write release notes",
        "status": "todo",
        "priority": "high",
        "notes": "Focus on breaking changes",
        "due_date": "2026-03-30",
        "tags": ["docs", "release"],
        "agent_output": None,
        "created_at": "2026-03-23T10:00:00",
    }
    assert task["priority"] == "high"
    assert task["tags"] == ["docs", "release"]
    assert task["agent_output"] is None


def test_task_get_missing_priority_returns_none() -> None:
    """Accessing priority via .get() on a task without it returns None."""
    task: Task = {"id": "1", "title": "No priority"}
    assert task.get("priority") is None


def test_task_get_missing_due_date_returns_none() -> None:
    """Accessing due_date via .get() on a task without it returns None."""
    task: Task = {"id": "1", "title": "No due date"}
    assert task.get("due_date") is None


def test_status_glyph_returns_circle_for_unknown_status() -> None:
    """Any status value other than 'done' should return the circle glyph."""
    task: Task = {"id": "1", "title": "Test", "status": "in-progress"}
    assert status_glyph(task) == "○"
