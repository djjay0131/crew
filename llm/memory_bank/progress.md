# Progress

Last updated: 2026-03-25

## Completed

- [x] Project scaffolding (pyproject.toml, src layout, uv, hatchling)
- [x] CLI skeleton with Click (`crew tui`, `crew version`)
- [x] TUI skeleton with Textual (splash screen, Header, Footer)
- [x] XDG config/data directory management (`config.py`)
- [x] Task model as TypedDict with status_glyph helper (`models.py`)
- [x] Task list view — loads tasks from disk, renders in ListView
- [x] Feature spec: task-list-view (VERIFIED)
- [x] Memory bank established
- [x] Add task — inline (`a`), modal (`A`), CLI (`crew add`)
- [x] `create_task()` factory with UUID collision checking
- [x] `save_tasks()` read-merge-write for data safety
- [x] Feature spec: add-task (VERIFIED)
- [x] Edit task — inline (`e`), modal (`E`), double-click, CLI (`crew edit`)
- [x] `update_task()` for field-level merging
- [x] `BaseInlineRow` shared base class for inline add/edit
- [x] `TaskFormModal` dual-mode (add/edit)
- [x] Delete task — CLI (`crew delete`), trash system (`crew trash list/restore/empty`)
- [x] Soft-delete pattern: trash_task(), restore_task(), permanently_delete_task()
- [x] 97 passing tests across test_config.py, test_models.py, test_cli.py, test_tui.py

## In Progress

- [ ] Delete task TUI integration (CLI + data layer done, TUI keybinding not yet)
- [ ] Feature spec: edit-task (SPECIFIED, not yet IMPLEMENTED/VERIFIED)

## Not Started

- [ ] Mark task done (spec: SPECIFIED)
- [ ] Task detail view
- [ ] Sorting and filtering
- [ ] AI agents (research, memo, breakdown, prioritize, report)

## Known Issues

- All changes uncommitted (single initial commit, everything is working-tree modifications)
- 1 failing test: `test_inline_add_shift_tab_fallback_when_row_focused`
- CLI coverage 61%, config coverage 61% (delete/trash commands untested)
- TUI coverage 96%, models 100%
- Overall coverage 84%
- No error handling for corrupt `tasks.json`
