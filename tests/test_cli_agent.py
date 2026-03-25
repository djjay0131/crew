"""Tests for the CLI agent command."""

import json
from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from crew.cli import main


class MockStream:
    """Mock for Anthropic streaming context manager."""

    def __init__(self, text: str) -> None:
        self._text = text

    @property
    def text_stream(self):
        yield self._text

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


def _setup(tmp_path, monkeypatch, tasks=None):
    """Set up test environment with tasks and mock API."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    if tasks is None:
        tasks = [
            {
                "id": "abc123",
                "title": "Fix bug",
                "status": "todo",
                "priority": "low",
                "tags": ["backend"],
                "notes": "",
                "agent_history": [],
                "created_at": "2026-03-25T10:00:00",
            }
        ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))
    return tasks


def _mock_anthropic(response_text="Agent result"):
    """Create a mock for the Anthropic client."""
    mock_client = MagicMock()
    mock_client.messages.stream.return_value = MockStream(response_text)
    return patch("anthropic.Anthropic", return_value=mock_client)


# --- Basic agent invocation ---


def test_agent_research_on_task(tmp_path, monkeypatch) -> None:
    """crew agent research <ID> should run and print result."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("Research findings here"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "research", "abc123"])
    assert result.exit_code == 0
    assert "Research findings here" in result.output


def test_agent_stores_in_history(tmp_path, monkeypatch) -> None:
    """Task-scoped agent should append to agent_history."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("Research output"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "research", "abc123"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    task = next(t for t in tasks if t["id"] == "abc123")
    assert len(task["agent_history"]) == 1
    assert task["agent_history"][0]["agent"] == "research"
    assert task["agent_history"][0]["output"] == "Research output"


def test_agent_report_list_scoped(tmp_path, monkeypatch) -> None:
    """crew agent report (no ID) should run on all tasks."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("Status report"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "report"])
    assert result.exit_code == 0
    assert "Status report" in result.output


# --- Error handling ---


def test_agent_unknown_name_fails(tmp_path, monkeypatch) -> None:
    """Unknown agent name should fail."""
    _setup(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "unknown", "abc123"])
    assert result.exit_code != 0
    assert "Unknown agent" in result.output


def test_agent_task_scoped_without_id_fails(tmp_path, monkeypatch) -> None:
    """Task-scoped agent without ID should fail."""
    _setup(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "research"])
    assert result.exit_code != 0
    assert "Task ID required" in result.output


def test_agent_nonexistent_id_fails(tmp_path, monkeypatch) -> None:
    """Task-scoped agent with bad ID should fail."""
    _setup(tmp_path, monkeypatch)
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "research", "nonexistent"])
    assert result.exit_code != 0
    assert "No task with ID" in result.output


def test_agent_missing_api_key_fails(tmp_path, monkeypatch) -> None:
    """Should fail with clear message if no API key."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    (tmp_path / "tasks.json").write_text(
        json.dumps([{"id": "abc", "title": "T", "status": "todo"}])
    )
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "research", "abc"])
    assert result.exit_code != 0
    assert "No API key found" in result.output


def test_agent_list_scoped_empty_tasks_fails(tmp_path, monkeypatch) -> None:
    """List-scoped agent with no tasks should fail."""
    _setup(tmp_path, monkeypatch, tasks=[])
    runner = CliRunner()
    result = runner.invoke(main, ["agent", "prioritize"])
    assert result.exit_code != 0
    assert "No tasks to process" in result.output


# --- Pipeline ---


def test_agent_pipeline(tmp_path, monkeypatch) -> None:
    """Comma-separated agents should run in pipeline."""
    _setup(tmp_path, monkeypatch)
    call_count = 0

    def mock_stream(**kwargs):
        nonlocal call_count
        call_count += 1
        return MockStream(f"result_{call_count}")

    mock_client = MagicMock()
    mock_client.messages.stream.side_effect = mock_stream

    with patch("anthropic.Anthropic", return_value=mock_client):
        runner = CliRunner()
        result = runner.invoke(
            main, ["agent", "research,memo", "abc123"]
        )
    assert result.exit_code == 0
    assert "research" in result.output
    assert "memo" in result.output


# --- Breakdown mutation ---


def test_agent_breakdown_creates_subtasks(tmp_path, monkeypatch) -> None:
    """Breakdown agent should create subtasks when confirmed."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("- Subtask A\n- Subtask B"):
        runner = CliRunner()
        result = runner.invoke(
            main, ["agent", "breakdown", "abc123", "--yes"]
        )
    assert result.exit_code == 0
    assert "Created 2 subtasks" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    titles = {t["title"] for t in tasks}
    assert "Subtask A" in titles
    assert "Subtask B" in titles


def test_agent_breakdown_no_subtasks_detected(tmp_path, monkeypatch) -> None:
    """Breakdown with prose output should report no subtasks."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("This task has many parts"):
        runner = CliRunner()
        result = runner.invoke(
            main, ["agent", "breakdown", "abc123", "--yes"]
        )
    assert result.exit_code == 0
    assert "No subtasks detected" in result.output


def test_agent_breakdown_declined(tmp_path, monkeypatch) -> None:
    """Breakdown should not create subtasks when declined."""
    _setup(tmp_path, monkeypatch)
    with _mock_anthropic("- Subtask A"):
        runner = CliRunner()
        result = runner.invoke(
            main, ["agent", "breakdown", "abc123"], input="n\n"
        )
    assert result.exit_code == 0
    assert "No subtasks created" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 1  # no subtasks added


# --- Prioritize mutation ---


def test_agent_prioritize_applies_changes(tmp_path, monkeypatch) -> None:
    """Prioritize should apply priority changes when confirmed."""
    tasks = [
        {"id": "abc123", "title": "Task A", "status": "todo", "priority": "low"},
        {"id": "def456", "title": "Task B", "status": "todo", "priority": "low"},
    ]
    _setup(tmp_path, monkeypatch, tasks=tasks)
    with _mock_anthropic("abc123: high\ndef456: medium"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "prioritize", "--yes"])
    assert result.exit_code == 0
    assert "Applied 2 priority changes" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    by_id = {t["id"]: t for t in tasks}
    assert by_id["abc123"]["priority"] == "high"
    assert by_id["def456"]["priority"] == "medium"


def test_agent_prioritize_declined(tmp_path, monkeypatch) -> None:
    """Prioritize should not change priorities when declined."""
    tasks = [
        {"id": "abc123", "title": "Task A", "status": "todo", "priority": "low"},
    ]
    _setup(tmp_path, monkeypatch, tasks=tasks)
    with _mock_anthropic("abc123: high"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "prioritize"], input="n\n")
    assert result.exit_code == 0
    assert "No priority changes applied" in result.output
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["priority"] == "low"  # unchanged


# --- Config permissions warning ---


def test_agent_prioritize_no_parseable_output(
    tmp_path, monkeypatch
) -> None:
    """Prioritize with prose output should report no assignments."""
    tasks = [
        {"id": "abc123", "title": "Task A", "status": "todo", "priority": "low"},
    ]
    _setup(tmp_path, monkeypatch, tasks=tasks)
    with _mock_anthropic("These tasks look fine"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "prioritize", "--yes"])
    assert result.exit_code == 0
    assert "No priority assignments detected" in result.output


def test_agent_pipeline_error_shows_message(tmp_path, monkeypatch) -> None:
    """Pipeline API errors should be caught."""
    _setup(tmp_path, monkeypatch)
    mock_client = MagicMock()
    mock_client.messages.stream.side_effect = Exception("Network down")
    with patch("anthropic.Anthropic", return_value=mock_client):
        runner = CliRunner()
        result = runner.invoke(
            main, ["agent", "research,memo", "abc123"]
        )
    assert result.exit_code != 0
    assert "Network down" in result.output


def test_agent_api_error_shows_message(tmp_path, monkeypatch) -> None:
    """API errors should be caught and shown as user-friendly messages."""
    _setup(tmp_path, monkeypatch)
    mock_client = MagicMock()
    mock_client.messages.stream.side_effect = Exception("Connection failed")
    with patch("anthropic.Anthropic", return_value=mock_client):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "research", "abc123"])
    assert result.exit_code != 0
    assert "Connection failed" in result.output


def test_agent_warns_on_open_permissions(tmp_path, monkeypatch) -> None:
    """Should show warning if config.toml has open permissions."""
    _setup(tmp_path, monkeypatch)
    config_file = tmp_path / "config.toml"
    config_file.write_text('[anthropic]\napi_key = "sk-test"')
    config_file.chmod(0o644)
    monkeypatch.setattr(
        "crew.agents.base.get_config_path", lambda: config_file
    )
    with _mock_anthropic("result"):
        runner = CliRunner()
        result = runner.invoke(main, ["agent", "research", "abc123"])
    assert "open permissions" in result.output
