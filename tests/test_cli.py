"""Tests for crew CLI module."""

import json
from unittest.mock import patch

from click.testing import CliRunner

from crew.cli import main, parse_tags

# --- version ---


def test_version_command_shows_version() -> None:
    """crew version should print the version string."""
    runner = CliRunner()
    result = runner.invoke(main, ["version"])
    assert result.exit_code == 0
    assert "crew" in result.output


# --- tui ---


def test_tui_command_launches_app() -> None:
    """crew tui should create and run a CrewApp."""
    with patch("crew.tui.CrewApp") as mock_app_cls:
        runner = CliRunner()
        result = runner.invoke(main, ["tui"])
        assert result.exit_code == 0
        mock_app_cls.assert_called_once()
        mock_app_cls().run.assert_called_once()


# --- parse_tags ---


def test_parse_tags_repeated_flags() -> None:
    """Repeated --tag flags produce a flat list."""
    assert parse_tags(("foo", "bar")) == ["foo", "bar"]


def test_parse_tags_comma_separated() -> None:
    """Comma-separated string is split into individual tags."""
    assert parse_tags(("foo,bar",)) == ["foo", "bar"]


def test_parse_tags_mixed_repeated_and_comma() -> None:
    """Both repeated flags and comma-separated values are normalized."""
    assert parse_tags(("foo,bar", "baz")) == ["foo", "bar", "baz"]


def test_parse_tags_strips_whitespace() -> None:
    """Whitespace around tags is stripped."""
    assert parse_tags((" foo , bar ",)) == ["foo", "bar"]


def test_parse_tags_ignores_empty_entries() -> None:
    """Empty strings and blank entries are filtered out."""
    assert parse_tags((",,",)) == []
    assert parse_tags(("",)) == []


# --- crew add ---


def test_add_command_creates_task(tmp_path, monkeypatch) -> None:
    """crew add TITLE should create a task in tasks.json."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    runner = CliRunner()
    result = runner.invoke(main, ["add", "Fix the bug"])
    assert result.exit_code == 0
    assert "Added: Fix the bug" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Fix the bug"
    assert tasks[0]["status"] == "todo"


def test_add_command_with_all_options(tmp_path, monkeypatch) -> None:
    """crew add with all options should store every field."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    runner = CliRunner()
    result = runner.invoke(
        main,
        [
            "add",
            "Release v2",
            "--status",
            "done",
            "--priority",
            "high",
            "--due",
            "2026-04-01",
            "--tag",
            "release",
            "--tag",
            "docs",
            "--notes",
            "Ship it",
        ],
    )
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    task = tasks[0]
    assert task["title"] == "Release v2"
    assert task["status"] == "done"
    assert task["priority"] == "high"
    assert task["due_date"] == "2026-04-01"
    assert task["tags"] == ["release", "docs"]
    assert task["notes"] == "Ship it"


def test_add_command_with_comma_tags(tmp_path, monkeypatch) -> None:
    """crew add --tag 'foo,bar' should split into separate tags."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    runner = CliRunner()
    result = runner.invoke(main, ["add", "Task", "--tag", "foo,bar", "--tag", "baz"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["tags"] == ["foo", "bar", "baz"]


def test_add_command_missing_title_fails() -> None:
    """crew add without a title should fail with a usage error."""
    runner = CliRunner()
    result = runner.invoke(main, ["add"])
    assert result.exit_code != 0
    assert "Missing argument" in result.output


def test_add_command_invalid_status_fails() -> None:
    """crew add with invalid --status should fail."""
    runner = CliRunner()
    result = runner.invoke(main, ["add", "Task", "--status", "invalid"])
    assert result.exit_code != 0


def test_add_command_invalid_priority_fails() -> None:
    """crew add with invalid --priority should fail."""
    runner = CliRunner()
    result = runner.invoke(main, ["add", "Task", "--priority", "critical"])
    assert result.exit_code != 0


def test_add_command_echoes_task_id(tmp_path, monkeypatch) -> None:
    """crew add output should include the generated task ID."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    runner = CliRunner()
    result = runner.invoke(main, ["add", "My task"])
    assert result.exit_code == 0
    # Output format: "Added: My task [<id>]"
    assert "[" in result.output and "]" in result.output


def test_add_command_appends_to_existing_tasks(tmp_path, monkeypatch) -> None:
    """Adding a task when tasks already exist should append, not overwrite."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    existing = [{"id": "existing1", "title": "Old task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(existing))
    runner = CliRunner()
    result = runner.invoke(main, ["add", "New task"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 2
    titles = {t["title"] for t in tasks}
    assert titles == {"Old task", "New task"}


# --- crew edit ---


def _seed_task(tmp_path, monkeypatch, task=None):
    """Helper: seed a tasks.json with one task and return the task dict."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    default = {
        "id": "abc123",
        "title": "Original",
        "status": "todo",
        "priority": "high",
        "due_date": "2026-04-01",
        "tags": ["bug"],
        "notes": "Fix it",
        "created_at": "2026-03-24T10:00:00",
    }
    t = task or default
    (tmp_path / "tasks.json").write_text(json.dumps([t]))
    return t


def test_edit_command_changes_title(tmp_path, monkeypatch) -> None:
    """crew edit ID --title should update the title."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--title", "New title"])
    assert result.exit_code == 0
    assert "Updated: New title" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "New title"
    assert tasks[0]["priority"] == "high"  # preserved


def test_edit_command_changes_multiple_fields(tmp_path, monkeypatch) -> None:
    """crew edit with multiple options should update all specified fields."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(
        main,
        [
            "edit", "abc123",
            "--title", "Updated",
            "--status", "done",
            "--notes", "Done!",
        ],
    )
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Updated"
    assert tasks[0]["status"] == "done"
    assert tasks[0]["notes"] == "Done!"


def test_edit_command_nonexistent_id_fails(tmp_path, monkeypatch) -> None:
    """crew edit with bad ID should fail with exit code 1."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "nonexistent", "--title", "X"])
    assert result.exit_code != 0
    assert "No task with ID" in result.output


def test_edit_command_no_options_is_noop(tmp_path, monkeypatch) -> None:
    """crew edit with ID only should succeed without changing the task."""
    task = _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == task["title"]
    assert tasks[0]["priority"] == task["priority"]


def test_edit_command_clear_priority(tmp_path, monkeypatch) -> None:
    """crew edit --priority none should clear the priority."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--priority", "none"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["priority"] is None


def test_edit_command_set_valid_priority(tmp_path, monkeypatch) -> None:
    """crew edit --priority medium should set the priority."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--priority", "medium"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["priority"] == "medium"


def test_edit_command_clear_due_date(tmp_path, monkeypatch) -> None:
    """crew edit --due none should clear the due date."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--due", "none"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["due_date"] is None


def test_edit_command_invalid_priority_fails(tmp_path, monkeypatch) -> None:
    """crew edit --priority invalid should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--priority", "critical"])
    assert result.exit_code != 0


def test_edit_command_with_tags(tmp_path, monkeypatch) -> None:
    """crew edit --tag should update tags."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(
        main, ["edit", "abc123", "--tag", "feature,docs"]
    )
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["tags"] == ["feature", "docs"]


def test_edit_command_echoes_id(tmp_path, monkeypatch) -> None:
    """crew edit output should include the task ID."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "abc123", "--title", "X"])
    assert result.exit_code == 0
    assert "[abc123]" in result.output


# --- crew done ---


def test_done_command_toggles_todo_to_done(tmp_path, monkeypatch) -> None:
    """crew done should toggle a todo task to done."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["done", "abc123"])
    assert result.exit_code == 0
    assert "Marked done: Original" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "done"


def test_done_command_toggles_done_to_todo(tmp_path, monkeypatch) -> None:
    """crew done should toggle a done task back to todo."""
    task = {
        "id": "abc123",
        "title": "Done task",
        "status": "done",
        "created_at": "2026-03-24T10:00:00",
    }
    _seed_task(tmp_path, monkeypatch, task=task)
    runner = CliRunner()
    result = runner.invoke(main, ["done", "abc123"])
    assert result.exit_code == 0
    assert "Marked todo: Done task" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "todo"


def test_done_command_nonexistent_id_fails(tmp_path, monkeypatch) -> None:
    """crew done with bad ID should fail with exit code 1."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["done", "nonexistent"])
    assert result.exit_code != 0
    assert "No task with ID" in result.output


def test_done_command_preserves_other_fields(tmp_path, monkeypatch) -> None:
    """crew done should only change the status field."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["done", "abc123"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Original"
    assert tasks[0]["priority"] == "high"
    assert tasks[0]["tags"] == ["bug"]


def test_done_command_round_trip(tmp_path, monkeypatch) -> None:
    """Toggling twice should return to original status."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    runner.invoke(main, ["done", "abc123"])
    result = runner.invoke(main, ["done", "abc123"])
    assert result.exit_code == 0
    assert "Marked todo" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "todo"


# --- crew delete ---


def test_delete_command_trashes_by_default(tmp_path, monkeypatch) -> None:
    """crew delete ID should move task to trash."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["delete", "abc123"])
    assert result.exit_code == 0
    assert "Trashed: Original" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "trashed"
    assert tasks[0]["previous_status"] == "todo"


def test_delete_command_permanent_with_confirm(tmp_path, monkeypatch) -> None:
    """crew delete --permanent --confirm-title should permanently remove."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["delete", "abc123", "--permanent", "--confirm-title", "Original"],
    )
    assert result.exit_code == 0
    assert "Permanently deleted: Original" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 0


def test_delete_command_permanent_wrong_title_fails(
    tmp_path, monkeypatch
) -> None:
    """crew delete --permanent with wrong title should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(
        main,
        ["delete", "abc123", "--permanent", "--confirm-title", "Wrong"],
    )
    assert result.exit_code != 0
    assert "Title does not match" in result.output


def test_delete_command_permanent_no_confirm_title_fails(
    tmp_path, monkeypatch
) -> None:
    """crew delete --permanent without --confirm-title should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["delete", "abc123", "--permanent"])
    assert result.exit_code != 0
    assert "Title does not match" in result.output


def test_delete_command_nonexistent_id_fails(tmp_path, monkeypatch) -> None:
    """crew delete with nonexistent ID should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["delete", "nonexistent"])
    assert result.exit_code != 0
    assert "not found" in result.output


def test_delete_command_permanent_nonexistent_fails(
    tmp_path, monkeypatch
) -> None:
    """crew delete --permanent with nonexistent ID should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(
        main, ["delete", "nonexistent", "--permanent", "--confirm-title", "X"]
    )
    assert result.exit_code != 0
    assert "not found" in result.output


# --- crew trash list ---


def test_trash_list_shows_trashed_tasks(tmp_path, monkeypatch) -> None:
    """crew trash list should show trashed tasks."""
    _seed_task(tmp_path, monkeypatch)
    # Trash the task first
    runner = CliRunner()
    runner.invoke(main, ["delete", "abc123"])
    result = runner.invoke(main, ["trash", "list"])
    assert result.exit_code == 0
    assert "abc123" in result.output
    assert "Original" in result.output


def test_trash_list_empty(tmp_path, monkeypatch) -> None:
    """crew trash list with no trashed tasks should say empty."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["trash", "list"])
    assert result.exit_code == 0
    assert "Trash is empty" in result.output


# --- crew trash restore ---


def test_trash_restore_restores_task(tmp_path, monkeypatch) -> None:
    """crew trash restore should restore a trashed task."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    runner.invoke(main, ["delete", "abc123"])
    result = runner.invoke(main, ["trash", "restore", "abc123"])
    assert result.exit_code == 0
    assert "Restored: Original" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "todo"


def test_trash_restore_nonexistent_fails(tmp_path, monkeypatch) -> None:
    """crew trash restore with bad ID should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["trash", "restore", "nonexistent"])
    assert result.exit_code != 0
    assert "not found in trash" in result.output


# --- crew trash empty ---


def test_trash_empty_removes_all_trashed(tmp_path, monkeypatch) -> None:
    """crew trash empty --confirm should remove all trashed tasks."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    runner.invoke(main, ["delete", "abc123"])
    result = runner.invoke(main, ["trash", "empty", "--confirm"])
    assert result.exit_code == 0
    assert "1 task(s) permanently deleted" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 0


def test_trash_empty_requires_confirm_flag(tmp_path, monkeypatch) -> None:
    """crew trash empty without --confirm should fail."""
    _seed_task(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["trash", "empty"])
    assert result.exit_code != 0
