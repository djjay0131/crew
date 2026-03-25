# System Patterns

## Architecture

Dual-interface local app: CLI (Click) and TUI (Textual) sharing a common data layer.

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
       │  models.py     │ ← Task TypedDict, create_task(), update_task()
       └───────┬───────┘
               │
       ┌───────▼───────┐
       │  Storage       │
       │  ~/.local/     │ ← XDG data dir: tasks.json
       │  share/crew/   │
       └───────────────┘
```

## Key Patterns

### TypedDict for data models (`src/crew/models.py`)
Tasks are `TypedDict` with `total=False`. Fields: id, title, status, priority, notes, due_date, tags, agent_output, created_at. `create_task()` generates UUID + timestamp. `update_task()` returns a copy with changed fields merged (preserves unmodified fields).

### Soft-delete with trash (`src/crew/config.py`)
Delete operations use soft-delete: `trash_task()` sets `status="trashed"`, saves `previous_status` and `trashed_at`. `restore_task()` reverses this. `permanently_delete_task()` removes from JSON. `load_tasks(include_trashed=False)` filters trashed by default.

### Async workers for I/O (`src/crew/tui.py`)
Textual `@work` decorator for disk I/O: `_load_tasks()`, `_persist_new_task()`, `_persist_edited_task()`, `_dismiss_splash()`.

### Dual-mode task form (`src/crew/tui.py`)
`TaskFormModal(task=None)` serves both add and edit. `is_edit_mode` property switches label/button text. Add mode calls `create_task()`, edit mode calls `update_task()`.

### Inline row pattern (`src/crew/tui.py`)
`BaseInlineRow` provides shared Tab-trapping, Esc handling, and submit hooks. `InlineAddRow` and `InlineEditRow` inherit it. Inline rows are inserted/swapped in ListView via `_rebuild_list_with_edit()` / `_rebuild_list_restore()`.

### Double-click detection (`src/crew/tui.py`)
`TaskItem` tracks `_last_click` timestamp. Two clicks within `DOUBLE_CLICK_MS` (500ms) post `DoubleClicked` message, opening modal edit.

### CSS-driven layout (`src/crew/tui.py`)
TUI layout via Textual CSS in `CrewApp.CSS`. Visibility toggling (`display: none`/`display: block`) for splash-to-main transition and empty-state.

### XDG-compliant paths (`src/crew/config.py`)
All data under XDG directories via `xdg-base-dirs`. `save_tasks()` uses read-merge-write. `_write_tasks_raw()` for delete/trash ops (no merge needed).

### CLI group with subcommands (`src/crew/cli.py`)
Click `@click.group()` with subcommands: `tui`, `version`, `add`, `edit`, `delete`. Nested group `trash` with `list`, `restore`, `empty`. Deferred imports avoid loading Textual for CLI commands.

## Data Flow

### Task creation (TUI)
1. `a` key → `InlineAddRow` appended to ListView → Enter submits → `InlineAddRow.TaskAdded` message
2. `A` key → `TaskFormModal()` pushed → submit → callback `_on_add_modal_result()`
3. Both paths → `_persist_new_task()` → `load_tasks()` + append + `save_tasks()`

### Task editing (TUI)
1. `e` key → `_rebuild_list_with_edit()` swaps TaskItem for InlineEditRow → Enter submits
2. `E` key or double-click → `TaskFormModal(task=...)` pushed → submit → `_on_edit_modal_result()`
3. Both paths → `_persist_edited_task()` → `load_tasks()` + replace + `save_tasks()`

### Data storage
- Tasks stored as JSON array in `~/.local/share/crew/tasks.json`
- `load_tasks(include_trashed=False)` filters trashed tasks by default
- `save_tasks()` uses read-merge-write; `_write_tasks_raw()` for destructive ops

## Naming Conventions

- Snake case for all Python identifiers
- Private methods prefixed with `_`
- CSS IDs use kebab-case (`#task-list`, `#splash-container`, `#empty-state`)
- Test files mirror source: `test_config.py`, `test_models.py`, `test_cli.py`, `test_tui.py`
