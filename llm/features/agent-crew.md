# Feature: Agent Crew

**Status:** SPECIFIED
**Date:** 2026-03-25
**Author:** Feature Architect (AI-assisted)

## Problem

crew advertises AI-powered agents but has none. The five agents described in the project brief (research, memo, breakdown, prioritize, report) exist only as a concept. Users must do all the tedious text work themselves — researching context, summarizing, breaking down large tasks, prioritizing, and generating status reports. The "crew" in the product name is a promise that isn't delivered.

## Goals

- Five specialized agents: research, memo, breakdown, prioritize, report
- Two scopes: task-scoped (research, memo, breakdown) and list-scoped (prioritize, report)
- TUI: agent menu on highlighted task (one key → picker), with agent suggestions after completion
- CLI: `crew agent <name> <ID>` for task-scoped, `crew agent <name>` for list-scoped, `crew agent <name1>,<name2> <ID>` for explicit pipelines
- Agent output stored in `agent_history` list on Task (preserves all previous runs), displayed in the TUI
- Chaining: explicit pipelines (CLI) and suggested-next-agent prompts (TUI)
- Confirmation before mutations: breakdown shows editable confirmation (edit titles, delete rows), prioritize shows editable confirmation (override individual priorities) — user accepts or rejects
- API key from `ANTHROPIC_API_KEY` env var or `~/.config/crew/config.toml`
- Error handling: missing API key, network errors, rate limits — all surface as user-friendly messages, never crash
- 100% test coverage on new code (API calls mocked in tests)

## Non-Goals

- Streaming agent responses (v1 waits for full response)
- Custom agent creation or user-defined prompts
- Token usage tracking or cost estimation
- Concurrent agent execution (agents run sequentially, even in pipelines)
- Auto-running agents on task creation or status change

## User Stories

- As a developer, I want to press a key on a highlighted task and pick an agent from a menu, so I can get AI help without leaving the TUI.
- As a developer, I want the research agent to gather context for a task, so I can understand what's needed before starting work.
- As a developer, I want the memo agent to summarize a task's context and findings, so I have a concise reference.
- As a developer, I want the breakdown agent to decompose a large task into subtasks, so I have clear next steps that I can check off individually.
- As a developer, I want the prioritize agent to rank all my tasks, so I know what to work on first.
- As a developer, I want the report agent to generate a status summary, so I can share progress without writing it manually.
- As a developer, I want to chain agents (e.g., research then breakdown) from the CLI, so I can automate multi-step workflows.
- As a developer, I want the TUI to suggest the next logical agent after one completes, so I discover useful workflows.
- As a developer, I want to confirm before breakdown creates subtasks or prioritize changes priorities, so I stay in control of my data.

## Design Approach

### Agent Registry (`src/crew/agents.py` — new module)

A dict-based registry where each agent has:
- `name`: identifier (research, memo, breakdown, prioritize, report)
- `scope`: `"task"` or `"list"`
- `description`: one-line description for the menu
- `system`: system prompt for Claude
- `suggests_next`: optional next agent name to suggest after completion

```python
AGENTS = {
    "research": {
        "scope": "task",
        "description": "Gather context and information",
        "suggests_next": "memo",
        "system": "...",
    },
    "memo": {
        "scope": "task",
        "description": "Summarize into concise notes",
        "suggests_next": "breakdown",
        "system": "...",
    },
    "breakdown": {
        "scope": "task",
        "description": "Decompose into actionable subtasks",
        "suggests_next": "prioritize",
        "system": "...",
    },
    "prioritize": {
        "scope": "list",
        "description": "Rank tasks by urgency and impact",
        "suggests_next": "report",
        "system": "...",
    },
    "report": {
        "scope": "list",
        "description": "Generate a status report",
        "suggests_next": None,
        "system": "...",
    },
}
```

### Agent Scope

**Task-scoped** (research, memo, breakdown): Operate on a single task. Context includes all task fields plus the latest entry from `agent_history` (if any). Invoked from the agent menu on a highlighted task, or via `crew agent <name> <ID>`.

**List-scoped** (prioritize, report): Operate on the full task list. Context is a formatted summary of all tasks. Invoked from the agent menu without needing a highlighted task, or via `crew agent <name>` (no ID).

### Context Formatting

```
Task-scoped context:
  Title: Fix authentication bug
  Status: todo
  Priority: high
  Due: 2026-04-01
  Tags: backend, auth
  Notes: Users report intermittent 401s
  Previous agent output: [if any]

List-scoped context:
  [a1b2c3d4] Fix authentication bug (todo) [high] due:2026-04-01
  [e5f6g7h8] Update README (todo) [low]
  [i9j0k1l2] Deploy v2.0 (done)
```

### API Key Management

1. Check `ANTHROPIC_API_KEY` environment variable
2. Fall back to `~/.config/crew/config.toml` under `[anthropic]` section:
   ```toml
   [anthropic]
   api_key = "sk-ant-..."
   ```
3. If neither found, show a clear error message with setup instructions

### TUI Integration

**Agent menu** — keybinding `@` ("at the crew") on CrewApp:
1. Opens `AgentMenuScreen(ModalScreen)` listing all 5 agents
2. Task-scoped agents shown only when a task is highlighted
3. List-scoped agents always available
4. User selects an agent → modal dismisses → agent runs as `@work` async worker
5. While running: show a loading indicator / notification ("Research agent working...")
6. On completion: append result to `agent_history`, show notification, refresh TaskItem
7. If `suggests_next` is set: show a follow-up prompt — "Run memo next? (2 agents run in this chain) [y/n]"

**Agent suggestion flow:**
After an agent completes, if `suggests_next` is defined, push a small confirmation prompt showing the chain count so the user is aware of cumulative API calls. No hard cap — trust the user to stop when appropriate. User presses `y` to run the next agent or `n`/Esc to dismiss. The suggested agent receives the updated task (with fresh `agent_history` entry from the previous run).

**Agent output display:**
When a task has entries in `agent_history`, show a subtle indicator in the task row (e.g., a `◆` icon). The full history is viewable in a future detail view, or via a quick-peek keybinding (deferred — not in this spec).

### CLI Integration

```
# Task-scoped
crew agent research <ID>
crew agent memo <ID>
crew agent breakdown <ID>

# List-scoped
crew agent prioritize
crew agent report

# Pipeline (comma-separated, task-scoped)
crew agent research,breakdown <ID>

# Pipeline (mixed scopes — task-scoped run first, list-scoped last)
crew agent research,breakdown,prioritize <ID>
```

For pipelines, `agent_output` from each step feeds into the next agent's context. The final output is displayed. Each step prints a progress line.

### Mutation Agents

**breakdown**: Output is parsed for lines starting with `- `. Each line becomes a proposed subtask. CLI prints the list and asks for confirmation. TUI shows a confirmation modal. On accept, subtasks are created as real `Task` objects via `create_task()` and persisted.

**prioritize**: Output is parsed for `TASK_ID: PRIORITY` lines. CLI prints proposed changes and asks for confirmation. TUI shows a confirmation modal. On accept, task priorities are updated via `save_tasks()`.

### Orchestration

```python
def run_agent(agent_name, task, tasks) -> str:
    """Run a single agent. Returns text result."""

def run_pipeline(agent_names, task, tasks) -> list[str]:
    """Run agents in sequence. agent_output feeds forward."""

def apply_breakdown(result, parent_task, existing_ids) -> list[Task]:
    """Parse breakdown output into proposed subtasks."""

def apply_prioritize(result, tasks) -> list[Task]:
    """Parse prioritize output into proposed priority changes."""
```

### Data Flow

```
TUI — task-scoped:
  User highlights task → presses `@` → AgentMenuScreen
  → selects "research" → dismiss modal
  → @work _run_agent_on_task("research", task_item)
  → run_agent() → Anthropic API call
  → store agent_output on task → persist to disk
  → refresh TaskItem (show ◆ indicator)
  → notify "Research complete"
  → suggests_next = "memo" → prompt "Run memo next? (y/n)"
  → user presses y → _run_agent_on_task("memo", task_item)

TUI — list-scoped:
  User presses `@` → AgentMenuScreen
  → selects "prioritize" → dismiss modal
  → @work _run_agent_on_list("prioritize")
  → run_agent() → Anthropic API call
  → parse result → show ConfirmPrioritizeModal(proposed_changes)
  → user confirms → apply changes → save_tasks()
  → refresh task list

CLI — pipeline:
  crew agent research,breakdown abc123
  → load task → run_agent("research", task) → update agent_output
  → run_agent("breakdown", task) → parse subtasks
  → print proposed subtasks → confirm? [y/n]
  → y → create_task() for each → save_tasks()
  → echo "Created 5 subtasks"
```

## Sample Implementation

```python
# --- src/crew/agents.py ---
import os
from anthropic import Anthropic
from crew.config import load_config
from crew.models import Task, create_task

AGENTS = {
    "research": {
        "scope": "task",
        "description": "Gather context and information",
        "suggests_next": "memo",
        "system": (
            "You are a research assistant. Given a task, gather relevant "
            "context, background, and information that would help complete it. "
            "Be concise and actionable. Limit response to 500 words."
        ),
    },
    "memo": {
        "scope": "task",
        "description": "Summarize into concise notes",
        "suggests_next": "breakdown",
        "system": (
            "You are a note-taker. Summarize the given task's context, "
            "agent output, and notes into a clear, concise memo. "
            "Use bullet points. Limit response to 300 words."
        ),
    },
    "breakdown": {
        "scope": "task",
        "description": "Decompose into actionable subtasks",
        "suggests_next": "prioritize",
        "system": (
            "You are a project planner. Break down the given task into "
            "3-7 concrete, actionable subtasks. Return each subtask as a "
            "single line starting with '- '. Keep titles short and specific."
        ),
    },
    "prioritize": {
        "scope": "list",
        "description": "Rank tasks by urgency and impact",
        "suggests_next": "report",
        "system": (
            "You are a prioritization expert. Given a list of tasks, "
            "assign each a priority (high/medium/low) based on urgency, "
            "impact, and dependencies. Return ONLY lines in the format: "
            "TASK_ID: PRIORITY"
        ),
    },
    "report": {
        "scope": "list",
        "description": "Generate a status report",
        "suggests_next": None,
        "system": (
            "You are a status reporter. Given a list of tasks, produce a "
            "concise progress report: what's done, what's in progress, "
            "what's blocked, and what's next. Use markdown formatting."
        ),
    },
}


def get_api_key() -> str:
    """Get API key from env var or config.toml."""
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        config = load_config()
        key = config.get("anthropic", {}).get("api_key")
    if not key:
        msg = (
            "No API key found. Set ANTHROPIC_API_KEY env var or add to "
            "~/.config/crew/config.toml:\n\n[anthropic]\napi_key = \"sk-ant-...\""
        )
        raise ValueError(msg)
    return key


def format_task_context(task: Task) -> str:
    """Format a single task as context for a task-scoped agent."""
    parts = [f"Title: {task.get('title', '')}"]
    if s := task.get("status"):
        parts.append(f"Status: {s}")
    if p := task.get("priority"):
        parts.append(f"Priority: {p}")
    if d := task.get("due_date"):
        parts.append(f"Due: {d}")
    if t := task.get("tags"):
        parts.append(f"Tags: {', '.join(t)}")
    if n := task.get("notes"):
        parts.append(f"Notes: {n}")
    if ao := task.get("agent_output"):
        parts.append(f"Previous agent output:\n{ao}")
    return "\n".join(parts)


def format_task_list_context(tasks: list[Task]) -> str:
    """Format all tasks as context for a list-scoped agent."""
    lines = []
    for t in tasks:
        line = f"[{t.get('id', '?')}] {t.get('title', '')} ({t.get('status', '?')})"
        if p := t.get("priority"):
            line += f" [{p}]"
        if d := t.get("due_date"):
            line += f" due:{d}"
        lines.append(line)
    return "\n".join(lines)


def run_agent(agent_name: str, task: Task | None = None,
              tasks: list[Task] | None = None) -> str:
    """Run a named agent and return the text result."""
    agent = AGENTS[agent_name]
    client = Anthropic(api_key=get_api_key())
    if agent["scope"] == "task":
        user_content = format_task_context(task)
    else:
        user_content = format_task_list_context(tasks)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        system=agent["system"],
        messages=[{"role": "user", "content": user_content}],
    )
    return response.content[0].text


def run_pipeline(agent_names: list[str], task: Task | None = None,
                 tasks: list[Task] | None = None) -> list[str]:
    """Run agents in sequence. agent_output feeds forward between steps."""
    results = []
    working_task = dict(task) if task else None
    for name in agent_names:
        agent = AGENTS[name]
        if agent["scope"] == "task":
            result = run_agent(name, task=Task(**working_task), tasks=tasks)
            working_task["agent_output"] = result
        else:
            result = run_agent(name, task=None, tasks=tasks)
        results.append(result)
    return results


def apply_breakdown(result: str, parent_task: Task,
                    existing_ids: set[str]) -> list[Task]:
    """Parse breakdown output into proposed subtask Task objects."""
    subtasks = []
    for line in result.splitlines():
        title = line.strip().lstrip("-").strip()
        if title:
            new_task = create_task(
                title=title,
                status="todo",
                tags=parent_task.get("tags", []),
                existing_ids=existing_ids,
            )
            existing_ids.add(new_task["id"])
            subtasks.append(new_task)
    return subtasks


def apply_prioritize(result: str, tasks: list[Task]) -> list[Task]:
    """Parse prioritize output into updated Task objects."""
    task_map = {t["id"]: dict(t) for t in tasks}
    updated = []
    for line in result.splitlines():
        if ":" not in line:
            continue
        task_id, priority = line.split(":", 1)
        task_id = task_id.strip()
        priority = priority.strip().lower()
        if task_id in task_map and priority in ("high", "medium", "low"):
            task_map[task_id]["priority"] = priority
            updated.append(Task(**task_map[task_id]))
    return updated
```

## Edge Cases & Error Handling

### Missing API key
- **Scenario**: No `ANTHROPIC_API_KEY` env var and no key in config.toml
- **Behavior**: Clear error message with setup instructions. TUI shows notification, CLI prints to stderr with exit code 1.
- **Test**: Mock empty env and config, assert ValueError with instruction text

### Invalid API key
- **Scenario**: API key is set but rejected by Anthropic
- **Behavior**: Anthropic SDK raises `AuthenticationError`. Caught by worker, surfaced as "Invalid API key" notification/message.
- **Test**: Mock API to raise AuthenticationError, assert user-friendly error

### Network error
- **Scenario**: No internet or Anthropic API is down
- **Behavior**: SDK raises `APIConnectionError`. Surfaced as "Could not reach API" message.
- **Test**: Mock API to raise connection error, assert graceful handling

### Rate limit
- **Scenario**: Too many requests
- **Behavior**: SDK raises `RateLimitError`. Surfaced as "Rate limited — try again shortly."
- **Test**: Mock rate limit error, assert message

### Empty task list for list-scoped agent
- **Scenario**: User runs `crew agent prioritize` with no tasks
- **Behavior**: "No tasks to prioritize" message, agent not invoked
- **Test**: Run prioritize with empty task list, assert early exit

### Breakdown returns no parseable subtasks
- **Scenario**: Agent returns prose instead of `- ` formatted lines
- **Behavior**: Store output in `agent_output` as text. Show "No subtasks detected — output saved as notes." No mutation prompt.
- **Test**: Mock agent returning prose, assert no subtasks created, output stored

### Prioritize returns unparseable output
- **Scenario**: Agent returns prose instead of `ID: PRIORITY` lines
- **Behavior**: Store output in `agent_output`. Show "Could not parse priority assignments — output saved as notes."
- **Test**: Mock agent returning prose, assert no priority changes

### Agent invoked during splash
- **Scenario**: User presses `@` during splash
- **Behavior**: Ignored
- **Test**: Press `g` during splash, assert no modal

### Pipeline with mixed scopes
- **Scenario**: `crew agent research,breakdown,prioritize abc123`
- **Behavior**: research (task-scoped) → breakdown (task-scoped) → prioritize (list-scoped). Task-scoped agents feed forward via `agent_output`. List-scoped agent runs on full task list. Each step prints progress.
- **Test**: Run mixed pipeline, assert all three agents called in order

### Agent run on task with existing agent_output
- **Scenario**: Task already has agent_output from a previous run
- **Behavior**: Previous output included in context. New output overwrites `agent_output` field.
- **Test**: Run agent on task with existing output, assert new output replaces old

### CLI done confirmation rejected
- **Scenario**: User runs breakdown pipeline, declines to create subtasks
- **Behavior**: Output stored in `agent_output` but no subtasks created. Echo "Output saved, no subtasks created."
- **Test**: Mock user input "n", assert no tasks created

## Acceptance Criteria

### AC-1: Agent menu opens from TUI
- **Given** the task list is displayed
- **When** the user presses `@`
- **Then** an agent menu modal appears listing all 5 agents with descriptions

### AC-2: Task-scoped agent runs on highlighted task
- **Given** a task is highlighted and the agent menu is open
- **When** the user selects "research"
- **Then** the research agent runs with the task's context, and the result is stored in `agent_output`

### AC-3: List-scoped agent runs on all tasks
- **Given** tasks exist and the agent menu is open
- **When** the user selects "prioritize"
- **Then** the prioritize agent runs with all tasks as context

### AC-4: Agent output indicator
- **Given** a task has `agent_output` set
- **When** the task list renders
- **Then** the task row shows a `◆` indicator

### AC-5: Suggested next agent
- **Given** the research agent just completed (suggests_next = "memo")
- **When** the result is displayed
- **Then** the user is prompted "Run memo next? (y/n)"

### AC-6: Suggested next agent accepted
- **Given** the suggestion prompt is showing
- **When** the user presses `y`
- **Then** the memo agent runs on the same task with updated context

### AC-7: Suggested next agent declined
- **Given** the suggestion prompt is showing
- **When** the user presses `n` or Esc
- **Then** the prompt dismisses and no further agent runs

### AC-8: Breakdown creates subtasks on confirm
- **Given** the breakdown agent returned "- Subtask A\n- Subtask B\n- Subtask C"
- **When** the user confirms creation
- **Then** three new Task objects are created and persisted to `tasks.json`

### AC-9: Breakdown subtasks rejected
- **Given** the breakdown agent returned subtasks
- **When** the user declines creation
- **Then** no subtasks are created but agent_output is still stored

### AC-10: Prioritize applies changes on confirm
- **Given** the prioritize agent returned "abc123: high\ndef456: low"
- **When** the user confirms
- **Then** task abc123 priority becomes "high" and def456 becomes "low" in `tasks.json`

### AC-11: Prioritize changes rejected
- **Given** the prioritize agent returned priority assignments
- **When** the user declines
- **Then** no priorities change but output is stored

### AC-12: CLI single agent
- **Given** a task with ID "abc123" exists
- **When** the user runs `crew agent research abc123`
- **Then** the research agent runs and the result is printed and stored

### AC-13: CLI list-scoped agent
- **Given** tasks exist
- **When** the user runs `crew agent report`
- **Then** the report agent runs on all tasks and the result is printed

### AC-14: CLI pipeline
- **Given** a task with ID "abc123" exists
- **When** the user runs `crew agent research,breakdown abc123`
- **Then** research runs first, its output feeds into breakdown, subtask confirmation is prompted

### AC-15: Missing API key
- **Given** no API key is configured
- **When** the user invokes any agent
- **Then** a clear error message with setup instructions is shown (not a crash)

### AC-16: Network error handling
- **Given** the Anthropic API is unreachable
- **When** the user invokes an agent
- **Then** a user-friendly error message is shown and no data is lost

### AC-17: Loading indicator
- **Given** an agent is running
- **When** the user is waiting
- **Then** a loading notification is visible in the TUI ("Research agent working...")

### AC-18: API key from env var
- **Given** `ANTHROPIC_API_KEY` is set in the environment
- **When** an agent runs
- **Then** that key is used for the API call

### AC-19: API key from config.toml
- **Given** no env var but `~/.config/crew/config.toml` has `[anthropic] api_key`
- **When** an agent runs
- **Then** the config file key is used

### AC-20: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code in `agents.py`, `tui.py`, and `cli.py` is 100% (API calls mocked)

## Technical Notes

- **New file**: `src/crew/agents.py` — agent registry, `run_agent()`, `run_pipeline()`, `apply_breakdown()`, `apply_prioritize()`, `get_api_key()`, context formatters
- **Modified files**: `src/crew/tui.py` (add `AgentMenuScreen`, `ConfirmBreakdownModal`, `ConfirmPrioritizeModal`, suggestion prompt, `◆` indicator, `g` keybinding), `src/crew/cli.py` (add `agent` command group)
- **New test file**: `tests/test_agents.py` — all agent functions with mocked Anthropic client
- **Pattern to follow**: `@work` for async API calls, `ModalScreen` for agent menu and confirmations
- **Model**: `claude-sonnet-4-20250514` — good balance of speed and quality for agent tasks
- **Max tokens**: 1024 per agent call — sufficient for concise output, prevents runaway costs
- **Anthropic SDK**: Already in dependencies (`anthropic>=0.40`)

## Dependencies

- `anthropic>=0.40` — already in `pyproject.toml`
- `src/crew/models.py` — `Task` TypedDict, `create_task()` (already implemented)
- `src/crew/config.py` — `load_tasks()`, `save_tasks()`, `load_config()` (already implemented)
- `src/crew/tui.py` — `TaskItem`, `CrewApp`, `_get_selected_task_item()` (from mark-task-done feature)

## Open Questions

- **Model choice**: Should the model be configurable in `config.toml`? (Current decision: hardcoded to sonnet for v1)
- **Output storage**: `agent_output` is a single string that gets overwritten. Should we keep history? (Current decision: no, latest only)
- **Output viewing**: Full `agent_output` display needs a detail view or peek modal — deferred to a separate feature
- **Subtask linking**: Should breakdown subtasks reference their parent task? (Current decision: no, they inherit tags but are independent tasks)
