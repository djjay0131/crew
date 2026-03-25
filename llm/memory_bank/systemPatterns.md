# System Patterns

## Architecture

Dual-interface local app: CLI (Click) and TUI (Textual) sharing a common data layer, with AI agents via Anthropic API.

```
┌──────────────┐    ┌──────────────┐
│   CLI (Click)│    │  TUI (Textual)│
│   cli.py     │    │  tui.py       │
└──────┬───────┘    └──────┬────────┘
       │                   │
       └───────┬───────────┘
               │
       ┌───────▼───────┐
       │  Data Layer    │
       │  config.py     │ ← load/save/trash/restore/delete tasks
       │  models.py     │ ← Task TypedDict, create/update/toggle
       └───────┬───────┘
               │
       ┌───────▼───────┐    ┌──────────────┐
       │  Storage       │    │  AI Agents    │
       │  ~/.local/     │    │  agents/      │
       │  share/crew/   │    │  Anthropic API│
       └───────────────┘    └──────────────┘
```

## Key Patterns

### TypedDict for data models (`src/crew/models.py`)
Tasks are `TypedDict` with `total=False`. Fields: id, title, status, priority, notes, due_date, tags, agent_history, created_at. `create_task()` generates UUID + timestamp. `update_task()` returns a copy with changed fields. `toggle_status()` flips between todo/done.

### Soft-delete with trash (`src/crew/config.py`)
`trash_task()` sets `status="trashed"`, saves `previous_status` and `trashed_at`. `restore_task()` reverses. `permanently_delete_task()` removes from JSON. `load_tasks(include_trashed=False)` filters trashed by default. `_write_tasks_raw()` for destructive ops (no merge).

### Optimistic UI with revert (`src/crew/tui.py`)
Toggle done uses optimistic update: change UI immediately, persist async via `@work`. On failure, revert `task_data` and call `refresh_label()`. Pattern: update → render → persist → revert on error.

### Async workers for I/O (`src/crew/tui.py`)
Textual `@work` decorator for disk I/O and agent calls. `await item.remove()` required in async context for DOM updates before queries.

### Dual-mode task form (`src/crew/tui.py`)
`TaskFormModal(task=None)` serves both add and edit. `is_edit_mode` property switches labels.

### Inline row pattern (`src/crew/tui.py`)
`BaseInlineRow` provides shared Tab-trapping, Esc handling, submit hooks. `InlineAddRow` and `InlineEditRow` inherit it.

### Agent registry (`src/crew/agents/__init__.py`)
Each agent module exports an `AGENT` dict with name, scope, system_prompt, user_prompt_fn. `AGENTS` registry collects all. `run_agent()` and `run_pipeline()` dispatch by name.

### CSS-driven layout (`src/crew/tui.py`)
TUI layout via Textual CSS. Visibility toggling for splash-to-main transition and empty-state.

### XDG-compliant paths (`src/crew/config.py`)
All data under XDG directories. `save_tasks()` uses read-merge-write.

### CLI group with subcommands (`src/crew/cli.py`)
Click `@click.group()`: `tui`, `version`, `add`, `edit`, `done`, `delete`. Nested groups: `trash` (list/restore/empty). `agent` command with pipeline support. Deferred imports.

## Data Flow

### Task toggle (TUI)
1. `x` key → `action_toggle_done()` → `toggle_status()` → update `task_data` + `refresh_label()`
2. `@work _persist_toggle()` → `load_tasks()` + replace + `save_tasks()`
3. On error: revert `task_data` + `refresh_label()` + notify

### Task deletion (TUI)
1. `d` key → `DeleteTaskModal` → "trash" or "permanent"
2. `@work _do_trash()` or `_do_permanent_delete()` → config function → `await item.remove()`

### Agent execution (CLI)
1. `crew agent <name> [task_id]` → validate → `run_agent()` or `run_pipeline()`
2. Store result in `agent_history` → `save_tasks()`
3. Handle mutations (breakdown subtasks, prioritize changes)

## Naming Conventions

- Snake case for all Python identifiers
- Private methods prefixed with `_`
- CSS IDs use kebab-case (`#task-list`, `#splash-container`, `#empty-state`)
- Test files mirror source: `test_config.py`, `test_models.py`, `test_cli.py`, `test_tui.py`
- Agent test files by concern: `test_agents_base.py`, `test_agents_mutations.py`, `test_agents_orchestration.py`, `test_cli_agent.py`
