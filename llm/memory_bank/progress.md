# Progress

Last updated: 2026-03-25

## Completed

- [x] Project scaffolding (pyproject.toml, src layout, uv, hatchling)
- [x] CLI skeleton with Click (`crew tui`, `crew version`)
- [x] TUI skeleton with Textual (splash screen, Header, Footer)
- [x] XDG config/data directory management (`config.py`)
- [x] Task model as TypedDict with status_glyph helper (`models.py`)
- [x] Task list view — loads tasks from disk, renders in ListView (VERIFIED)
- [x] Add task — inline (`a`), modal (`A`), CLI (`crew add`) (VERIFIED)
- [x] Edit task — inline (`e`), modal (`E`), double-click, CLI (`crew edit`)
- [x] Delete task — TUI (`d`/`D`), trash screen (`t`), CLI (`crew delete`, `crew trash`) (VERIFIED)
- [x] Mark task done — toggle (`x`), CLI (`crew done`) (VERIFIED)
- [x] Agent Crew — 5 AI agents with CLI and TUI integration (IMPLEMENTED)
- [x] `create_task()`, `update_task()`, `toggle_status()` in models.py
- [x] `save_tasks()` read-merge-write, `_write_tasks_raw()` for destructive ops
- [x] Soft-delete: `trash_task()`, `restore_task()`, `permanently_delete_task()`, `empty_trash()`
- [x] `BaseInlineRow` shared base, `TaskFormModal` dual-mode
- [x] `TaskItem.refresh_label()` for in-place glyph update
- [x] `src/crew/agents/` package: base, research, memo, breakdown, prioritize, report
- [x] `run_agent()`, `run_pipeline()` with streaming and dependency injection
- [x] Config permission checking, API key validation
- [x] Memory bank established and maintained

## In Progress

- [ ] Agent Crew verification (quality gates)
- [ ] TUI Pilot tests for agent interaction flows

## Not Started

- [ ] Task detail view
- [ ] Sorting and filtering
- [ ] Streaming progress panel in TUI (RichLog)

## Known Issues

- Pre-existing flaky TUI tests (splash timing, escape propagation) — intermittent
- No error handling for corrupt `tasks.json`
