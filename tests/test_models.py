"""Tests for crew models module."""

from unittest.mock import patch

from crew.models import (
    VALID_PRIORITIES,
    VALID_STATUSES,
    Task,
    create_task,
    status_glyph,
    toggle_status,
    update_task,
)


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


# --- Constants ---


def test_valid_statuses_contains_todo_and_done() -> None:
    """VALID_STATUSES should list the two task states."""
    assert VALID_STATUSES == ["todo", "done"]


def test_valid_priorities_contains_three_levels() -> None:
    """VALID_PRIORITIES should list high, medium, low."""
    assert VALID_PRIORITIES == ["high", "medium", "low"]


# --- create_task ---


def test_create_task_returns_task_with_defaults() -> None:
    """create_task with only title should fill all defaults."""
    task = create_task("My task")
    assert task["title"] == "My task"
    assert task["status"] == "todo"
    assert task["priority"] is None
    assert task["due_date"] is None
    assert task["tags"] == []
    assert task["notes"] == ""
    assert task["agent_output"] is None
    assert len(task["id"]) == 8
    assert task["created_at"]  # non-empty ISO string


def test_create_task_accepts_all_fields() -> None:
    """create_task should accept and store all optional fields."""
    task = create_task(
        title="Full task",
        status="done",
        priority="high",
        due_date="2026-04-01",
        tags=["urgent", "bug"],
        notes="Fix ASAP",
    )
    assert task["title"] == "Full task"
    assert task["status"] == "done"
    assert task["priority"] == "high"
    assert task["due_date"] == "2026-04-01"
    assert task["tags"] == ["urgent", "bug"]
    assert task["notes"] == "Fix ASAP"


def test_create_task_generates_unique_ids() -> None:
    """Two calls to create_task should produce different IDs."""
    t1 = create_task("Task 1")
    t2 = create_task("Task 2")
    assert t1["id"] != t2["id"]


def test_create_task_avoids_id_collision() -> None:
    """create_task should regenerate ID if it collides with existing_ids."""
    colliding_id = "abcd1234"
    safe_id = "efgh5678"

    with patch("crew.models.uuid.uuid4") as mock_uuid:
        # First call returns colliding hex, second returns safe hex
        mock_obj_collide = type("", (), {"hex": colliding_id * 4})()
        mock_obj_safe = type("", (), {"hex": safe_id * 4})()
        mock_uuid.side_effect = [mock_obj_collide, mock_obj_safe]

        task = create_task("Test", existing_ids={colliding_id})
        assert task["id"] == safe_id


def test_create_task_without_existing_ids_skips_check() -> None:
    """create_task with no existing_ids should not error."""
    task = create_task("No check")
    assert len(task["id"]) == 8


def test_create_task_tags_default_to_empty_list() -> None:
    """Passing None for tags should default to empty list."""
    task = create_task("Test", tags=None)
    assert task["tags"] == []


def test_create_task_sets_created_at_timestamp() -> None:
    """created_at should be a valid ISO format timestamp."""
    from datetime import datetime

    task = create_task("Test")
    # Should not raise
    datetime.fromisoformat(task["created_at"])


# --- toggle_status ---


def test_toggle_status_todo_to_done() -> None:
    """toggle_status should change 'todo' to 'done'."""
    task: Task = {"id": "a", "title": "Test", "status": "todo"}
    toggled = toggle_status(task)
    assert toggled["status"] == "done"


def test_toggle_status_done_to_todo() -> None:
    """toggle_status should change 'done' to 'todo'."""
    task: Task = {"id": "a", "title": "Test", "status": "done"}
    toggled = toggle_status(task)
    assert toggled["status"] == "todo"


def test_toggle_status_missing_status_becomes_done() -> None:
    """toggle_status on task with no status should set 'done'."""
    task: Task = {"id": "a", "title": "Test"}
    toggled = toggle_status(task)
    assert toggled["status"] == "done"


def test_toggle_status_preserves_other_fields() -> None:
    """toggle_status should not change any field except status."""
    task: Task = {
        "id": "abc",
        "title": "Full task",
        "status": "todo",
        "priority": "high",
        "tags": ["bug"],
        "notes": "Fix it",
        "due_date": "2026-04-01",
        "created_at": "2026-03-24T10:00:00",
    }
    toggled = toggle_status(task)
    assert toggled["status"] == "done"
    assert toggled["id"] == "abc"
    assert toggled["title"] == "Full task"
    assert toggled["priority"] == "high"
    assert toggled["tags"] == ["bug"]
    assert toggled["notes"] == "Fix it"
    assert toggled["due_date"] == "2026-04-01"
    assert toggled["created_at"] == "2026-03-24T10:00:00"


def test_toggle_status_returns_new_dict() -> None:
    """toggle_status should return a new dict, not mutate the original."""
    task: Task = {"id": "a", "title": "Test", "status": "todo"}
    toggled = toggle_status(task)
    assert task["status"] == "todo"  # original unchanged
    assert toggled is not task


def test_toggle_status_round_trip() -> None:
    """Toggling twice should return to the original status."""
    task: Task = {"id": "a", "title": "Test", "status": "todo"}
    toggled = toggle_status(toggle_status(task))
    assert toggled["status"] == "todo"


# --- update_task ---


def test_update_task_changes_specified_field() -> None:
    """update_task should change only the specified field."""
    task: Task = {
        "id": "abc",
        "title": "Old title",
        "status": "todo",
        "priority": "high",
        "notes": "Some notes",
        "tags": ["bug"],
    }
    updated = update_task(task, title="New title")
    assert updated["title"] == "New title"
    assert updated["priority"] == "high"
    assert updated["notes"] == "Some notes"
    assert updated["tags"] == ["bug"]
    assert updated["status"] == "todo"


def test_update_task_changes_multiple_fields() -> None:
    """update_task should change multiple fields at once."""
    task: Task = {"id": "abc", "title": "Old", "status": "todo", "priority": "low"}
    updated = update_task(task, title="New", status="done", priority="high")
    assert updated["title"] == "New"
    assert updated["status"] == "done"
    assert updated["priority"] == "high"


def test_update_task_can_set_field_to_none() -> None:
    """update_task should be able to clear a field by setting it to None."""
    task: Task = {
        "id": "abc",
        "title": "Test",
        "priority": "high",
        "due_date": "2026-04-01",
    }
    updated = update_task(task, priority=None, due_date=None)
    assert updated["priority"] is None
    assert updated["due_date"] is None
    assert updated["title"] == "Test"


def test_update_task_preserves_id_and_created_at() -> None:
    """update_task should never change id or created_at."""
    task: Task = {"id": "abc", "title": "Test", "created_at": "2026-03-24T10:00:00"}
    updated = update_task(task, title="Changed")
    assert updated["id"] == "abc"
    assert updated["created_at"] == "2026-03-24T10:00:00"


def test_update_task_with_no_changes_returns_copy() -> None:
    """update_task with no changes should return an equivalent copy."""
    task: Task = {"id": "abc", "title": "Test", "status": "todo"}
    updated = update_task(task)
    assert updated == task
    assert updated is not task
