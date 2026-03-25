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

# Run CLI commands
uv run crew version
uv run crew add "My task" --priority high --due 2026-04-01
uv run crew edit <id> --title "New title" --status done
uv run crew done <id>
uv run crew delete <id>
uv run crew trash list
uv run crew trash restore <id>
uv run crew trash empty --confirm
uv run crew agent research <id>
uv run crew agent prioritize
uv run crew agent research,breakdown <id>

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
│   ├── cli.py         # Click CLI: main, tui, version, add, edit, done, delete, trash, agent
│   ├── config.py      # XDG paths, load/save tasks, trash/restore/delete ops
│   ├── models.py      # Task TypedDict, status_glyph(), create_task(), update_task(), toggle_status()
│   ├── tui.py         # Textual app: splash, task list, inline add/edit, modals, delete, trash, toggle, agents
│   └── agents/        # AI agent package
│       ├── __init__.py    # AGENTS registry, run_agent(), run_pipeline()
│       ├── base.py        # get_api_key(), check_config_permissions(), secure_config_file()
│       ├── research.py    # Research agent (task-scoped)
│       ├── memo.py        # Memo agent (task-scoped)
│       ├── breakdown.py   # Breakdown agent + apply_breakdown() parser (task-scoped)
│       ├── prioritize.py  # Prioritize agent + apply_prioritize() parser (list-scoped)
│       └── report.py      # Report agent (list-scoped)
├── tests/
│   ├── test_config.py          # Config/path/save/trash tests
│   ├── test_models.py          # Task model, create, update, toggle, glyph tests
│   ├── test_cli.py             # CLI command tests (add, edit, done, delete, trash)
│   ├── test_tui.py             # TUI widget and interaction tests
│   ├── test_agents_base.py     # Agent base module tests
│   ├── test_agents_mutations.py # Breakdown/prioritize mutation tests
│   ├── test_agents_orchestration.py # run_agent/run_pipeline tests
│   └── test_cli_agent.py       # CLI agent command tests
├── llm/
│   ├── memory_bank/   # Constellize memory bank
│   └── features/      # Feature specs (6 specs)
├── pyproject.toml     # Project metadata, deps, tool config
└── uv.lock            # Locked dependencies
```

## Dependencies

- **textual**: TUI framework — App, widgets, ModalScreen, Screen, CSS styling, async workers
- **click**: CLI framework — command groups, subcommands, options, arguments, Choice types
- **xdg-base-dirs**: XDG Base Directory paths for config and data
- **anthropic**: Anthropic API client for AI agents (streaming, messages API)
- **pytest-asyncio**: Async test support for Textual widget tests (`asyncio_mode = "auto"`)

## Testing

- Tests in `tests/` directory, discovered by pytest
- Coverage target: 100% on new feature code
- 242 tests collected
- `models.py` 100%, `config.py` 100%, `cli.py` 100% (CRUD commands)
- Ruff lint rules: E, F, I, N, W, UP — line length 88, target Python 3.12
- Pre-existing flaky tests: splash timing and escape propagation (intermittent)
