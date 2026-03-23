# Feature: Task List View

**Status:** VERIFIED
**Date:** 2026-03-23
**Author:** Feature Architect (AI-assisted)

## Problem

After the splash screen dismisses, the TUI always displays "No tasks yet. Your crew is standing by." regardless of what is stored in `tasks.json`. The data layer (`config.load_tasks()`) already exists and works, but the TUI never calls it. Users have no way to see their tasks.

## Goals

- Load and display all tasks from `tasks.json` on TUI startup
- Each row shows: status glyph (○ todo / ✓ done), title, priority badge (if set)
- List is selectable — cursor navigates with `↑/↓` or `j/k`
- Empty state shows "No tasks yet. Your crew is standing by." when no tasks exist
- 100% test coverage on new code; `crew tui` smoke test passes

## Non-Goals

- No add, delete, or edit actions in this feature (cursor only, no keybindings that mutate)
- No sorting or filtering
- No due date, tags, or notes shown in the list row (detail view is a future feature)
- No persistence of cursor position between sessions

## User Stories

- As a developer, I want to launch `crew tui` and immediately see all my tasks, so I know what work is pending.
- As a developer, I want to navigate the list with keyboard, so I can quickly scan tasks without a mouse.
- As a developer, I want a clear empty state, so I understand the app is working even when I have no tasks.

## Design Approach

### Task Model (`src/crew/models.py`)

Define `Task` as a `TypedDict`. This aligns with the existing `list[dict]` storage pattern in `config.py` — tasks loaded from JSON are already dicts, so no conversion step is needed. A standalone `status_glyph(task)` helper function handles rendering logic.

Fields: `id`, `title`, `status` (todo/done), `priority` (high/medium/low/None), `notes`, `due_date`, `tags`, `agent_output`, `created_at`.

### TUI Changes (`src/crew/tui.py`)

Replace the existing `#splash-container` / `#main-content` static layout with:

1. **`TaskItem(ListItem)`** — custom widget that renders one task row with Rich markup (colored glyph, title, optional priority badge).
2. **`ListView`** (`#task-list`) — Textual's built-in selectable list; handles `↑/↓`, `j/k`, focus, highlight.
3. **`Middle`** (`#empty-state`) — centered message shown when no tasks; hidden when tasks are present.
4. **`@work _load_tasks()`** — async worker called from `on_mount()` in parallel with `_dismiss_splash()`.

Both `#task-list` and `#empty-state` start hidden (`display: none`). They are revealed only after the splash dismisses — `_dismiss_splash()` sets the correct display state once it finishes, based on whether tasks have already loaded.

### Data Flow

```
on_mount()
  ├─ @work _dismiss_splash()
  │       asyncio.sleep(1.5)
  │       hide #splash-container
  │       reveal #task-list or #empty-state (based on loaded state)
  │
  └─ @work _load_tasks()
          config.load_tasks()  →  list[Task]  (TypedDict, no conversion needed)
          for each task: ListView.append(TaskItem(task))
          set self._tasks_loaded = True
```

### Priority Badge Colors

| Priority | Color    |
|----------|----------|
| high     | `red`    |
| medium   | `yellow` |
| low      | `dim`    |
| (none)   | no badge |

### Status Glyph Colors

| Status | Glyph | Color     |
|--------|-------|-----------|
| todo   | ○     | `#e8a838` |
| done   | ✓     | `#888888` |

## Sample Implementation

```python
# models.py — Task as TypedDict (aligns with list[dict] in config.py)
from typing import TypedDict

class Task(TypedDict, total=False):
    id: str
    title: str
    status: str           # "todo" | "done"
    priority: str | None  # "high" | "medium" | "low" | None
    notes: str
    due_date: str | None
    tags: list[str]
    agent_output: str | None
    created_at: str

def status_glyph(task: Task) -> str:
    return "✓" if task.get("status") == "done" else "○"


# tui.py — TaskItem widget and updated CrewApp (key changes only)
class TaskItem(ListItem):
    """A single row in the task list."""

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task = task

    def compose(self) -> ComposeResult:
        glyph = status_glyph(self.task)
        glyph_color = "#888888" if self.task.get("status") == "done" else "#e8a838"
        priority_colors = {"high": "red", "medium": "yellow", "low": "dim"}
        badge = ""
        if p := self.task.get("priority"):
            color = priority_colors.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        yield Label(f"  [{glyph_color}]{glyph}[/]  {self.task['title']}{badge}")


class CrewApp(App[None]):
    _tasks_loaded: bool = False

    def compose(self) -> ComposeResult:
        yield Header()
        with Middle(id="splash-container"):
            with Center():
                yield SplashScreen(SPLASH)
        yield ListView(id="task-list")          # starts hidden
        with Middle(id="empty-state"):          # starts hidden
            with Center():
                yield Static("[dim]No tasks yet. Your crew is standing by.[/]")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#task-list").display = False
        self.query_one("#empty-state").display = False
        self._dismiss_splash()
        self._load_tasks()

    @work
    async def _dismiss_splash(self) -> None:
        import asyncio
        await asyncio.sleep(1.5)
        self.query_one("#splash-container").display = False
        # Reveal whichever state is appropriate
        has_tasks = len(self.query("#task-list").first(ListView)) > 0
        self.query_one("#task-list").display = has_tasks
        self.query_one("#empty-state").display = not has_tasks

    @work
    async def _load_tasks(self) -> None:
        from crew.config import load_tasks
        tasks = load_tasks()  # returns list[dict] — compatible with Task TypedDict
        task_list = self.query_one("#task-list", ListView)
        for task in tasks:
            task_list.append(TaskItem(task))
        self._tasks_loaded = True
```

## Edge Cases & Error Handling

### Empty task list
- **Scenario**: `tasks.json` does not exist or contains `[]`
- **Behavior**: `#task-list` hidden, `#empty-state` shown with "No tasks yet. Your crew is standing by."
- **Test**: Verify `status_glyph()` and `Task` construction with minimal dict; TUI display logic verified via unit test on `_load_tasks` behavior

### Task with no priority
- **Scenario**: `priority` key is absent or `None`
- **Behavior**: No badge rendered; row shows only glyph and title
- **Test**: Construct a `Task` dict without `priority`, assert `TaskItem` renders without a bracket badge

### Task with missing optional fields
- **Scenario**: A task dict is missing optional fields (e.g., old format without `tags`)
- **Behavior**: `TypedDict` with `total=False` — accessing missing keys returns `None` via `.get()`; `TaskItem` renders gracefully
- **Test**: Pass `{"id": "x", "title": "y", "status": "todo"}` to `TaskItem`, assert no exception

### Corrupt tasks.json (invalid JSON)
- **Scenario**: `tasks.json` exists but contains malformed JSON
- **Behavior**: `json.load()` raises `JSONDecodeError` inside `_load_tasks()` — surfaces as a Textual worker error overlay. Acceptable for a developer tool.
- **Test**: Not tested (intentional — let it crash)

### Very long title
- **Scenario**: Title exceeds terminal width
- **Behavior**: Textual's layout engine handles truncation; no explicit handling needed
- **Test**: Not tested (framework responsibility)

## Acceptance Criteria

### AC-1: Tasks load on startup
- **Given** `tasks.json` contains one or more tasks
- **When** the user launches `crew tui` and the splash dismisses
- **Then** each task appears as a row in the list with correct glyph, title, and priority badge

### AC-2: Empty state
- **Given** `tasks.json` is empty or absent
- **When** the TUI starts and splash dismisses
- **Then** the list is hidden and "No tasks yet. Your crew is standing by." is displayed

### AC-3: Keyboard navigation
- **Given** two or more tasks are shown
- **When** the user presses `↓` or `j`
- **Then** the cursor moves to the next task row

### AC-4: Status glyph accuracy
- **Given** tasks with `status: "todo"` and `status: "done"`
- **When** `status_glyph()` is called
- **Then** todo returns `○` and done returns `✓`

### AC-5: Priority badge optional
- **Given** a task dict without a `priority` key
- **When** `TaskItem` renders
- **Then** no priority badge appears in the row

### AC-6: Missing optional fields resilience
- **Given** a task dict with only `id`, `title`, and `status`
- **When** passed to `TaskItem`
- **Then** it renders without raising an exception

### AC-7: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on `src/crew/models.py` is 100%

## Technical Notes

- **Affected files**: `src/crew/models.py` (full rewrite of stub), `src/crew/tui.py` (add `TaskItem`, update `CrewApp`)
- **New test file**: `tests/test_models.py` — covers `Task` TypedDict construction, `status_glyph()`, edge cases with missing fields
- **Pattern to follow**: `@work` async loader (already in `tui.py` for splash dismissal)
- **Textual widget**: Use `ListView` + `ListItem` subclass; do NOT use `DataTable` (tabular overkill)
- **CSS**: Add `#task-list` styles to `CrewApp.CSS`; `ListView` focus/highlight handled by Textual defaults
- **TUI widget tests**: `TaskItem.compose()` is not unit-tested — covered by manual smoke test (`crew tui`)

## Dependencies

- `src/crew/config.py` — `load_tasks()` (already implemented)
- Textual `ListView`, `ListItem`, `Label` (already installed)

## Open Questions

- **TUI test automation**: The empty-state toggle (`display = True/False`) cannot be easily asserted without running the full Textual app. Deferred — verify via smoke test only.
