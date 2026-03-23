"""XDG-compliant configuration and data directory management."""

import json
import tomllib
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


def load_tasks() -> list[dict[str, Any]]:
    """Load tasks from the JSON data file."""
    tasks_path = get_tasks_path()
    if tasks_path.exists():
        with open(tasks_path) as f:
            return json.load(f)
    return []


def save_tasks(tasks: list[dict[str, Any]]) -> None:
    """Save tasks to the JSON data file."""
    ensure_dirs()
    tasks_path = get_tasks_path()
    with open(tasks_path, "w") as f:
        json.dump(tasks, f, indent=2)
