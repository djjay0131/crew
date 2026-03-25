# Tech Context

## Stack

| Layer         | Choice           | Version    |
|---------------|------------------|------------|
| Language      | Python           | 3.12+ (running 3.13.12) |
| TUI framework | Textual          | ≥0.80      |
| CLI framework | Click            | ≥8.1       |
| AI            | Anthropic SDK    | ≥0.40      |
| Path mgmt    | xdg-base-dirs    | ≥6.0       |
| Packaging     | uv + hatchling   | uv 0.10.12 |
| Linting       | ruff             | ≥0.8 (running 0.15.7) |
| Testing       | pytest + pytest-cov + pytest-asyncio | ≥8.0 / ≥5.0 / ≥1.3 |

## Development Setup

```bash
# Install dependencies (uv manages the venv automatically)
uv sync

# Run the TUI
uv run crew tui

# Run the CLI
uv run crew version
uv run crew add "My task" --priority high --due 2026-04-01
uv run crew edit <id> --title "New title" --status done
uv run crew delete <id>
uv run crew trash list
uv run crew trash restore <id>

# Run as module
uv run python -m crew

# Run tests
uv run pytest

# Run tests with coverage
uv run pytest --cov=src/crew --cov-report=term-missing

# Lint
uv run ruff check src/ tests/
```

## Project Structure

```
crew/
├── src/crew/          # Source package (hatchling src layout)
│   ├── __init__.py    # Version string ("0.1.0")
│   ├── __main__.py    # python -m crew entrypoint
│   ├── cli.py         # Click CLI: main, tui, version, add, edit, delete, trash
│   ├── config.py      # XDG paths, load/save tasks, trash/restore/delete ops
│   ├── models.py      # Task TypedDict, status_glyph(), create_task(), update_task()
│   └── tui.py         # Textual app: splash, task list, inline add/edit, modal form
├── tests/
│   ├── test_config.py # Config/path/save tests
│   ├── test_models.py # Task model, create, update, glyph tests
│   ├── test_cli.py    # CLI command tests (add, edit)
│   └── test_tui.py    # TUI widget and interaction tests
├── llm/
│   ├── memory_bank/   # Constellize memory bank
│   └── features/      # Feature specs (add-task, edit-task, mark-task-done, task-delete)
├── pyproject.toml     # Project metadata, deps, tool config
└── uv.lock            # Locked dependencies
```

## Dependencies

- **textual**: TUI framework — App, widgets (ListView, Header, Footer, Input, Select, Button, Label, Static), ModalScreen, CSS styling, async workers
- **click**: CLI framework — command groups, subcommands, options, arguments, Choice types
- **xdg-base-dirs**: XDG Base Directory paths for config and data
- **anthropic**: Anthropic API client for future AI agent features
- **pytest-asyncio**: Async test support for Textual widget tests (`asyncio_mode = "auto"`)

## Testing

- Tests in `tests/` directory, discovered by pytest
- Coverage target: 100% on new feature code
- Current coverage: 84% overall — models 100%, tui 96%, cli 61%, config 61%
- 97 passing, 1 failing (inline add shift+tab edge case)
- Ruff lint rules: E, F, I, N, W, UP — line length 88, target Python 3.12
