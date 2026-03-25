"""Tests for crew config module."""

import json
from pathlib import Path

from crew.config import (
    empty_trash,
    get_config_dir,
    get_config_path,
    get_data_dir,
    load_config,
    load_tasks,
    permanently_delete_task,
    restore_task,
    save_tasks,
    trash_task,
)


def test_config_dir_returns_path() -> None:
    """Config dir should be a Path containing 'crew'."""
    result = get_config_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)


def test_data_dir_returns_path() -> None:
    """Data dir should be a Path containing 'crew'."""
    result = get_data_dir()
    assert isinstance(result, Path)
    assert "crew" in str(result)


def test_config_path_returns_toml_path() -> None:
    """Config path should end in config.toml."""
    result = get_config_path()
    assert result.name == "config.toml"
    assert "crew" in str(result)


# --- load_config ---


def test_load_config_returns_empty_dict_when_no_file(
    tmp_path, monkeypatch
) -> None:
    """load_config should return {} when config.toml doesn't exist."""
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    assert load_config() == {}


def test_load_config_returns_parsed_toml(tmp_path, monkeypatch) -> None:
    """load_config should parse config.toml correctly."""
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    (tmp_path / "config.toml").write_text('[general]\ntheme = "dark"\n')
    result = load_config()
    assert result == {"general": {"theme": "dark"}}


# --- load_tasks ---


def test_load_tasks_returns_empty_list_when_no_file(tmp_path, monkeypatch) -> None:
    """load_tasks should return [] when tasks.json doesn't exist."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    assert load_tasks() == []


def test_load_tasks_returns_tasks_from_file(tmp_path, monkeypatch) -> None:
    """load_tasks should return tasks stored in tasks.json."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    tasks = [{"id": "abc", "title": "Test", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    assert load_tasks() == tasks


# --- save_tasks (read-merge-write) ---


def test_save_tasks_creates_file_when_missing(tmp_path, monkeypatch) -> None:
    """save_tasks should create tasks.json if it doesn't exist."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [{"id": "aaa", "title": "New task", "status": "todo"}]
    save_tasks(tasks)
    result = json.loads((tmp_path / "tasks.json").read_text())
    assert len(result) == 1
    assert result[0]["id"] == "aaa"


def test_save_tasks_merges_new_with_existing(tmp_path, monkeypatch) -> None:
    """save_tasks should merge new tasks with existing ones on disk."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    existing = [
        {"id": "aaa", "title": "Task A", "status": "todo"},
        {"id": "bbb", "title": "Task B", "status": "todo"},
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(existing))
    new_task = [{"id": "ccc", "title": "Task C", "status": "todo"}]
    save_tasks(new_task)
    result = json.loads((tmp_path / "tasks.json").read_text())
    ids = {t["id"] for t in result}
    assert ids == {"aaa", "bbb", "ccc"}


def test_save_tasks_updates_existing_by_id(tmp_path, monkeypatch) -> None:
    """save_tasks should overwrite existing task with same ID."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    existing = [{"id": "aaa", "title": "Old title", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(existing))
    updated = [{"id": "aaa", "title": "New title", "status": "done"}]
    save_tasks(updated)
    result = json.loads((tmp_path / "tasks.json").read_text())
    assert len(result) == 1
    assert result[0]["title"] == "New title"
    assert result[0]["status"] == "done"


# --- load_tasks filtering ---


def _patch_dirs(tmp_path, monkeypatch):
    """Helper: monkeypatch data and config dirs to tmp_path."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)


def test_load_tasks_excludes_trashed_by_default(tmp_path, monkeypatch) -> None:
    """load_tasks() should filter out trashed tasks."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [
        {"id": "a", "title": "Active", "status": "todo"},
        {"id": "b", "title": "Trashed", "status": "trashed"},
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = load_tasks()
    assert len(result) == 1
    assert result[0]["id"] == "a"


def test_load_tasks_includes_trashed_when_requested(tmp_path, monkeypatch) -> None:
    """load_tasks(include_trashed=True) should return all tasks."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [
        {"id": "a", "title": "Active", "status": "todo"},
        {"id": "b", "title": "Trashed", "status": "trashed"},
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = load_tasks(include_trashed=True)
    assert len(result) == 2


# --- trash_task ---


def test_trash_task_sets_status_and_preserves_previous(
    tmp_path, monkeypatch
) -> None:
    """trash_task should set status to trashed and save previous_status."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "My task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = trash_task("a1")
    assert result is not None
    assert result["status"] == "trashed"
    assert result["previous_status"] == "todo"
    assert "trashed_at" in result
    # Verify on disk
    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert on_disk[0]["status"] == "trashed"


def test_trash_task_preserves_done_status(tmp_path, monkeypatch) -> None:
    """Trashing a done task should preserve 'done' as previous_status."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Done task", "status": "done"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = trash_task("a1")
    assert result["previous_status"] == "done"


def test_trash_task_nonexistent_returns_none(tmp_path, monkeypatch) -> None:
    """trash_task with nonexistent ID should return None."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = trash_task("nonexistent")
    assert result is None


def test_trash_task_already_trashed_returns_none(tmp_path, monkeypatch) -> None:
    """trash_task on already-trashed task should return None."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "trashed"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = trash_task("a1")
    assert result is None


# --- restore_task ---


def test_restore_task_recovers_previous_status(tmp_path, monkeypatch) -> None:
    """restore_task should restore the task to its previous status."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [
        {
            "id": "a1",
            "title": "Task",
            "status": "trashed",
            "previous_status": "done",
            "trashed_at": "2026-03-25T10:00:00",
        }
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = restore_task("a1")
    assert result is not None
    assert result["status"] == "done"
    assert "previous_status" not in result
    assert "trashed_at" not in result
    # Verify on disk
    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert on_disk[0]["status"] == "done"


def test_restore_task_defaults_to_todo_if_no_previous(
    tmp_path, monkeypatch
) -> None:
    """restore_task without previous_status should default to 'todo'."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "trashed"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = restore_task("a1")
    assert result is not None
    assert result["status"] == "todo"


def test_restore_task_nonexistent_returns_none(tmp_path, monkeypatch) -> None:
    """restore_task with nonexistent ID should return None."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = restore_task("nonexistent")
    assert result is None


def test_restore_task_non_trashed_returns_none(tmp_path, monkeypatch) -> None:
    """restore_task on active task should return None."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = restore_task("a1")
    assert result is None


# --- permanently_delete_task ---


def test_permanently_delete_task_removes_from_disk(
    tmp_path, monkeypatch
) -> None:
    """permanently_delete_task should remove the task entirely."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [
        {"id": "a1", "title": "Keep", "status": "todo"},
        {"id": "a2", "title": "Delete", "status": "todo"},
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = permanently_delete_task("a2")
    assert result is not None
    assert result["id"] == "a2"
    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert len(on_disk) == 1
    assert on_disk[0]["id"] == "a1"


def test_permanently_delete_task_nonexistent_returns_none(
    tmp_path, monkeypatch
) -> None:
    """permanently_delete_task with nonexistent ID should return None."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Task", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    result = permanently_delete_task("nonexistent")
    assert result is None
    # Original should still be on disk
    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert len(on_disk) == 1


# --- empty_trash ---


def test_empty_trash_removes_all_trashed(tmp_path, monkeypatch) -> None:
    """empty_trash should remove all trashed tasks, keep active ones."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [
        {"id": "a1", "title": "Active", "status": "todo"},
        {"id": "a2", "title": "Trashed 1", "status": "trashed"},
        {"id": "a3", "title": "Trashed 2", "status": "trashed"},
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    count = empty_trash()
    assert count == 2
    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert len(on_disk) == 1
    assert on_disk[0]["id"] == "a1"


def test_empty_trash_returns_zero_when_no_trashed(tmp_path, monkeypatch) -> None:
    """empty_trash with no trashed tasks should return 0."""
    _patch_dirs(tmp_path, monkeypatch)
    tasks = [{"id": "a1", "title": "Active", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    count = empty_trash()
    assert count == 0


def test_empty_trash_empty_file(tmp_path, monkeypatch) -> None:
    """empty_trash on empty tasks.json should return 0."""
    _patch_dirs(tmp_path, monkeypatch)
    (tmp_path / "tasks.json").write_text("[]")
    count = empty_trash()
    assert count == 0


def test_load_tasks_include_trashed_no_file(tmp_path, monkeypatch) -> None:
    """load_tasks(include_trashed=True) with no file returns []."""
    _patch_dirs(tmp_path, monkeypatch)
    assert load_tasks(include_trashed=True) == []
