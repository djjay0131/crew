# Active Context

Last updated: 2026-03-25

## Current Focus

Task Delete feature verified — all four quality gates pass.

## Recent Changes

- Implemented two-path deletion: trash (soft) and permanent delete (hard)
- Trash uses `status: "trashed"` with `previous_status` for lossless restore
- Added `DeleteTaskModal` with title-match confirmation for permanent delete
- Added `TrashScreen` with restore and empty-all functionality
- Added `EmptyTrashModal` requiring "EMPTY" typed to confirm
- Updated `load_tasks()` with `include_trashed` parameter (filters trashed by default)
- Added `_write_tasks_raw()` for delete operations (bypasses read-merge-write)
- CLI: `crew delete`, `crew trash list/restore/empty` commands
- TUI keybindings: `d`/`delete` (trash), `D` (permanent), `t` (trash screen)
- 152 tests, 100% coverage on cli.py/config.py/models.py, ruff clean

## Decisions Made

- `TaskItem.task` renamed to `TaskItem.task_data` — Textual reserves `task` property
- Modal binding: `"A"` (uppercase char) — matches Textual's `_character_to_key` output
- InlineAddRow/InlineEditRow share `BaseInlineRow` with Tab trapping
- TaskFormModal serves both add and edit via `is_edit_mode` property
- `status: "trashed"` in tasks.json instead of separate trash.json (simpler)
- `previous_status` field preserves original status for restore
- `d`/`D` keybinding pattern mirrors `a`/`A` from Add Task
- No file locking — single-user, read-fresh-before-write sufficient
- Title confirmation for single permanent delete, "EMPTY" for bulk empty
- `TrashScreen` as separate Screen (not inline toggle)
- `await item.remove()` needed in async workers to ensure DOM updated before query

## Open Decisions

- Agent architecture — deferred
- Distribution: `uv run` only

## Next Steps

1. Specify next feature (mark-task-done or other)
2. Continue course curriculum
