"""XDG-compliant configuration and data directory management."""

import json
import tomllib
from datetime import datetime
from pathlib import Path
from typing import Any

from xdg_base_dirs import xdg_config_home, xdg_data_home

APP_NAME = "crew"


def get_config_dir() -> Path:
    """Return the XDG config directory for crew."""
    return xdg_config_home() / APP_NAME


def get_data_dir() -> Path:
    """Return the XDG data directory for crew."""
    return xdg_data_home() / APP_NAME


def ensure_dirs() -> None:
    """Create config and data directories if they don't exist."""
    get_config_dir().mkdir(parents=True, exist_ok=True)
    get_data_dir().mkdir(parents=True, exist_ok=True)


def get_config_path() -> Path:
    """Return the path to the config file."""
    return get_config_dir() / "config.toml"


def get_tasks_path() -> Path:
    """Return the path to the tasks JSON file."""
    return get_data_dir() / "tasks.json"


def load_config() -> dict[str, Any]:
    """Load configuration from config.toml, returning defaults if missing."""
    config_path = get_config_path()
    if config_path.exists():
        with open(config_path, "rb") as f:
            return tomllib.load(f)
    return {}


def load_tasks(*, include_trashed: bool = False) -> list[dict[str, Any]]:
    """Load tasks from the JSON data file.

    By default, excludes trashed tasks. Pass include_trashed=True to get all.
    """
    tasks_path = get_tasks_path()
    if tasks_path.exists():
        with open(tasks_path) as f:
            tasks = json.load(f)
        if not include_trashed:
            tasks = [t for t in tasks if t.get("status") != "trashed"]
        return tasks
    return []


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    """Save tasks via read-merge-write to prevent data loss."""
    ensure_dirs()
    tasks_path = get_tasks_path()
    existing: dict[str, dict[str, Any]] = {}
    if tasks_path.exists():
        with open(tasks_path) as f:
            for t in json.load(f):
                existing[t["id"]] = t
    for t in tasks:
        existing[t["id"]] = t
    with open(tasks_path, "w") as f:
        json.dump(list(existing.values()), f, indent=2)


def _write_tasks_raw(tasks: list[dict[str, Any]]) -> None:
    """Write tasks list directly (no merge). Used by delete/trash operations."""
    ensure_dirs()
    with open(get_tasks_path(), "w") as f:
        json.dump(tasks, f, indent=2)


def trash_task(task_id: str) -> dict[str, Any] | None:
    """Move a task to trash by setting status to 'trashed'.

    Returns the trashed task dict, or None if not found or already trashed.
    """
    tasks = load_tasks(include_trashed=True)
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None or task.get("status") == "trashed":
        return None
    task["previous_status"] = task["status"]
    task["status"] = "trashed"
    task["trashed_at"] = datetime.now().isoformat()
    _write_tasks_raw(tasks)
    return task


def restore_task(task_id: str) -> dict[str, Any] | None:
    """Restore a trashed task to its previous status.

    Returns the restored task dict, or None if not found in trash.
    """
    tasks = load_tasks(include_trashed=True)
    task = next(
        (t for t in tasks if t["id"] == task_id and t.get("status") == "trashed"),
        None,
    )
    if task is None:
        return None
    task["status"] = task.pop("previous_status", "todo")
    task.pop("trashed_at", None)
    _write_tasks_raw(tasks)
    return task


def permanently_delete_task(task_id: str) -> dict[str, Any] | None:
    """Remove a task from tasks.json entirely.

    Returns the deleted task dict, or None if not found.
    """
    tasks = load_tasks(include_trashed=True)
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None:
        return None
    remaining = [t for t in tasks if t["id"] != task_id]
    _write_tasks_raw(remaining)
    return task


def empty_trash() -> int:
    """Remove all trashed tasks permanently. Returns count removed."""
    tasks = load_tasks(include_trashed=True)
    trashed = [t for t in tasks if t.get("status") == "trashed"]
    remaining = [t for t in tasks if t.get("status") != "trashed"]
    _write_tasks_raw(remaining)
    return len(trashed)
