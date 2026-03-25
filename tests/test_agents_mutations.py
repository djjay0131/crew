"""Tests for agent mutation functions (apply_breakdown, apply_prioritize)."""

from crew.agents.breakdown import apply_breakdown
from crew.agents.prioritize import apply_prioritize

# --- apply_breakdown ---


def test_apply_breakdown_parses_bullet_lines() -> None:
    """Lines starting with '- ' should become subtasks."""
    result = "- Set up database\n- Write API endpoint\n- Add tests"
    parent = {"title": "Build feature", "tags": ["backend"]}
    subtasks = apply_breakdown(result, parent, set())
    assert len(subtasks) == 3
    assert subtasks[0]["title"] == "Set up database"
    assert subtasks[1]["title"] == "Write API endpoint"
    assert subtasks[2]["title"] == "Add tests"


def test_apply_breakdown_inherits_parent_tags() -> None:
    """Subtasks should inherit parent task's tags."""
    result = "- Subtask A"
    parent = {"title": "Parent", "tags": ["urgent", "backend"]}
    subtasks = apply_breakdown(result, parent, set())
    assert subtasks[0]["tags"] == ["urgent", "backend"]


def test_apply_breakdown_assigns_unique_ids() -> None:
    """Each subtask should have a unique ID."""
    result = "- Task A\n- Task B\n- Task C"
    parent = {"title": "Parent"}
    subtasks = apply_breakdown(result, parent, set())
    ids = {t["id"] for t in subtasks}
    assert len(ids) == 3


def test_apply_breakdown_avoids_existing_ids() -> None:
    """Subtask IDs should not collide with existing_ids."""
    result = "- Task A"
    parent = {"title": "Parent"}
    existing = {"some_id"}
    subtasks = apply_breakdown(result, parent, existing)
    assert subtasks[0]["id"] not in {"some_id"}
    assert subtasks[0]["id"] in existing  # was added to the set


def test_apply_breakdown_ignores_non_bullet_lines() -> None:
    """Lines not starting with '- ' should be ignored."""
    result = (
        "Here are the subtasks:\n"
        "- Real subtask\n"
        "Some explanation\n"
        "1. Numbered item\n"
        "- Another subtask"
    )
    parent = {"title": "Parent"}
    subtasks = apply_breakdown(result, parent, set())
    assert len(subtasks) == 2
    assert subtasks[0]["title"] == "Real subtask"
    assert subtasks[1]["title"] == "Another subtask"


def test_apply_breakdown_empty_result_returns_empty() -> None:
    """Empty string should return no subtasks."""
    subtasks = apply_breakdown("", {"title": "P"}, set())
    assert subtasks == []


def test_apply_breakdown_prose_only_returns_empty() -> None:
    """Pure prose without bullets should return no subtasks."""
    result = "This task needs to be broken into parts.\nIt has many aspects."
    subtasks = apply_breakdown(result, {"title": "P"}, set())
    assert subtasks == []


def test_apply_breakdown_bare_dash_ignored() -> None:
    """A bare '-' line (no content after) should be ignored."""
    result = "-\n- Real task"
    parent = {"title": "Parent"}
    subtasks = apply_breakdown(result, parent, set())
    assert len(subtasks) == 1
    assert subtasks[0]["title"] == "Real task"


def test_apply_breakdown_subtasks_default_to_todo() -> None:
    """Subtasks should have status 'todo'."""
    result = "- Subtask"
    subtasks = apply_breakdown(result, {"title": "P"}, set())
    assert subtasks[0]["status"] == "todo"


def test_apply_breakdown_parent_without_tags() -> None:
    """Parent without tags should create subtasks with empty tags."""
    result = "- Subtask"
    subtasks = apply_breakdown(result, {"title": "P"}, set())
    assert subtasks[0]["tags"] == []


# --- apply_prioritize ---


def test_apply_prioritize_parses_id_priority_lines() -> None:
    """Lines with 'ID: PRIORITY' should update task priorities."""
    result = "abc123: high\ndef456: low"
    tasks = [
        {"id": "abc123", "title": "Task A", "status": "todo"},
        {"id": "def456", "title": "Task B", "status": "todo"},
    ]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 2
    by_id = {t["id"]: t for t in updated}
    assert by_id["abc123"]["priority"] == "high"
    assert by_id["def456"]["priority"] == "low"


def test_apply_prioritize_ignores_unknown_ids() -> None:
    """Unknown task IDs should be silently skipped."""
    result = "unknown: high"
    tasks = [{"id": "abc123", "title": "Task A", "status": "todo"}]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 0


def test_apply_prioritize_ignores_invalid_priority() -> None:
    """Invalid priority values should be silently skipped."""
    result = "abc123: critical"
    tasks = [{"id": "abc123", "title": "Task A", "status": "todo"}]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 0


def test_apply_prioritize_ignores_lines_without_colon() -> None:
    """Lines without ':' should be ignored."""
    result = "Some intro text\nabc123: medium\nAnother line"
    tasks = [{"id": "abc123", "title": "Task A", "status": "todo"}]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 1
    assert updated[0]["priority"] == "medium"


def test_apply_prioritize_empty_result() -> None:
    """Empty result should return empty list."""
    updated = apply_prioritize("", [])
    assert updated == []


def test_apply_prioritize_preserves_other_fields() -> None:
    """Updated tasks should preserve all non-priority fields."""
    result = "abc123: high"
    tasks = [
        {
            "id": "abc123",
            "title": "Task A",
            "status": "todo",
            "notes": "Important",
            "tags": ["bug"],
        }
    ]
    updated = apply_prioritize(result, tasks)
    assert updated[0]["title"] == "Task A"
    assert updated[0]["notes"] == "Important"
    assert updated[0]["tags"] == ["bug"]


def test_apply_prioritize_case_insensitive_priority() -> None:
    """Priority values should be case-insensitive."""
    result = "abc123: HIGH"
    tasks = [{"id": "abc123", "title": "Task A", "status": "todo"}]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 1
    assert updated[0]["priority"] == "high"


def test_apply_prioritize_strips_whitespace() -> None:
    """Whitespace around ID and priority should be stripped."""
    result = "  abc123  :  medium  "
    tasks = [{"id": "abc123", "title": "Task A", "status": "todo"}]
    updated = apply_prioritize(result, tasks)
    assert len(updated) == 1
    assert updated[0]["priority"] == "medium"
