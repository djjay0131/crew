"""Tests for crew.agents.base module."""

import stat

import pytest

from crew.agents.base import (
    check_config_permissions,
    format_task_context,
    format_task_list_context,
    get_api_key,
    secure_config_file,
)

# --- get_api_key ---


def test_get_api_key_from_env_var(monkeypatch) -> None:
    """Should return API key from ANTHROPIC_API_KEY env var."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test123")
    assert get_api_key() == "sk-ant-test123"


def test_get_api_key_from_config_toml(tmp_path, monkeypatch) -> None:
    """Should fall back to config.toml if no env var."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    config_file = tmp_path / "config.toml"
    config_file.write_text('[anthropic]\napi_key = "sk-ant-fromconfig"')
    monkeypatch.setattr(
        "crew.agents.base.get_config_path", lambda: config_file
    )
    monkeypatch.setattr(
        "crew.agents.base.load_config",
        lambda: {"anthropic": {"api_key": "sk-ant-fromconfig"}},
    )
    assert get_api_key() == "sk-ant-fromconfig"


def test_get_api_key_missing_raises_value_error(monkeypatch) -> None:
    """Should raise ValueError with instructions if no key found."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("crew.agents.base.load_config", lambda: {})
    with pytest.raises(ValueError, match="No API key found"):
        get_api_key()


def test_get_api_key_env_takes_precedence(monkeypatch) -> None:
    """Env var should take precedence over config.toml."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-env")
    monkeypatch.setattr(
        "crew.agents.base.load_config",
        lambda: {"anthropic": {"api_key": "sk-ant-config"}},
    )
    assert get_api_key() == "sk-ant-env"


def test_get_api_key_empty_config_section(monkeypatch) -> None:
    """Config with no anthropic section should raise ValueError."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(
        "crew.agents.base.load_config", lambda: {"other": {}}
    )
    with pytest.raises(ValueError, match="No API key found"):
        get_api_key()


# --- check_config_permissions ---


def test_check_config_permissions_returns_none_no_file(
    tmp_path, monkeypatch
) -> None:
    """Should return None if config.toml doesn't exist."""
    monkeypatch.setattr(
        "crew.agents.base.get_config_path",
        lambda: tmp_path / "nonexistent.toml",
    )
    assert check_config_permissions() is None


def test_check_config_permissions_returns_none_600(
    tmp_path, monkeypatch
) -> None:
    """Should return None if permissions are 600."""
    config_file = tmp_path / "config.toml"
    config_file.write_text("[anthropic]")
    config_file.chmod(stat.S_IRUSR | stat.S_IWUSR)
    monkeypatch.setattr(
        "crew.agents.base.get_config_path", lambda: config_file
    )
    assert check_config_permissions() is None


def test_check_config_permissions_warns_group_readable(
    tmp_path, monkeypatch
) -> None:
    """Should warn if group can read config.toml."""
    config_file = tmp_path / "config.toml"
    config_file.write_text("[anthropic]")
    config_file.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP)
    monkeypatch.setattr(
        "crew.agents.base.get_config_path", lambda: config_file
    )
    warning = check_config_permissions()
    assert warning is not None
    assert "open permissions" in warning


def test_check_config_permissions_warns_other_readable(
    tmp_path, monkeypatch
) -> None:
    """Should warn if others can read config.toml."""
    config_file = tmp_path / "config.toml"
    config_file.write_text("[anthropic]")
    config_file.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IROTH)
    monkeypatch.setattr(
        "crew.agents.base.get_config_path", lambda: config_file
    )
    warning = check_config_permissions()
    assert warning is not None
    assert "chmod 600" in warning


# --- secure_config_file ---


def test_secure_config_file_sets_600(tmp_path) -> None:
    """Should set file permissions to 600."""
    config_file = tmp_path / "config.toml"
    config_file.write_text("[anthropic]")
    config_file.chmod(0o644)
    secure_config_file(config_file)
    mode = config_file.stat().st_mode & 0o777
    assert mode == 0o600


def test_secure_config_file_noop_if_missing(tmp_path) -> None:
    """Should not raise if file doesn't exist."""
    config_file = tmp_path / "nonexistent.toml"
    secure_config_file(config_file)  # no error


# --- format_task_context ---


def test_format_task_context_minimal() -> None:
    """Should format a task with only title."""
    task = {"title": "Fix bug"}
    result = format_task_context(task)
    assert "Title: Fix bug" in result


def test_format_task_context_all_fields() -> None:
    """Should include all fields when present."""
    task = {
        "title": "Fix bug",
        "status": "todo",
        "priority": "high",
        "due_date": "2026-04-01",
        "tags": ["backend", "auth"],
        "notes": "Urgent fix",
    }
    result = format_task_context(task)
    assert "Title: Fix bug" in result
    assert "Status: todo" in result
    assert "Priority: high" in result
    assert "Due: 2026-04-01" in result
    assert "Tags: backend, auth" in result
    assert "Notes: Urgent fix" in result


def test_format_task_context_with_agent_history() -> None:
    """Should include latest agent history entry."""
    task = {
        "title": "Fix bug",
        "agent_history": [
            {
                "agent": "research",
                "output": "Found relevant docs",
                "timestamp": "2026-03-25T10:00:00",
            }
        ],
    }
    result = format_task_context(task)
    assert "Previous agent (research):" in result
    assert "Found relevant docs" in result


def test_format_task_context_history_uses_latest() -> None:
    """Should use the last entry from agent_history."""
    task = {
        "title": "Fix bug",
        "agent_history": [
            {"agent": "research", "output": "old", "timestamp": "t1"},
            {"agent": "memo", "output": "latest", "timestamp": "t2"},
        ],
    }
    result = format_task_context(task)
    assert "Previous agent (memo):" in result
    assert "latest" in result


def test_format_task_context_empty_history_excluded() -> None:
    """Empty agent_history should not add a line."""
    task = {"title": "Fix bug", "agent_history": []}
    result = format_task_context(task)
    assert "Previous agent" not in result


# --- format_task_list_context ---


def test_format_task_list_context_basic() -> None:
    """Should format each task on one line."""
    tasks = [
        {"id": "abc123", "title": "Fix bug", "status": "todo"},
        {"id": "def456", "title": "Write docs", "status": "done"},
    ]
    result = format_task_list_context(tasks)
    assert "[abc123] Fix bug (todo)" in result
    assert "[def456] Write docs (done)" in result


def test_format_task_list_context_with_priority_and_due() -> None:
    """Should include priority badge and due date when present."""
    tasks = [
        {
            "id": "abc123",
            "title": "Fix bug",
            "status": "todo",
            "priority": "high",
            "due_date": "2026-04-01",
        }
    ]
    result = format_task_list_context(tasks)
    assert "[high]" in result
    assert "due:2026-04-01" in result


def test_format_task_list_context_empty() -> None:
    """Empty task list should return empty string."""
    assert format_task_list_context([]) == ""
