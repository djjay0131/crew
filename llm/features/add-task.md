# Feature: Add Task

**Status:** VERIFIED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users can view their tasks in the TUI but have no way to create new ones without manually editing `tasks.json`. The TUI is read-only, and there is no CLI command for task creation. This makes the app unusable as an actual task manager.

## Goals

- Two TUI entry paths: inline quick-add (`a`) and full modal (`A`)
- CLI command `crew add` for scriptable task creation
- All new tasks persist to `tasks.json` immediately via read-merge-write
- Shared `create_task()` factory in `models.py` used by all three paths
- Unique ID generation with collision checking
- 100% test coverage on new code

## Non-Goals

- Edit existing tasks (separate feature)
- Delete tasks (separate feature)
- Subtask creation or task relationships
- Drag-and-drop reordering
- Duplicate detection (by title or content)
- Draggable/movable modal

## User Stories

- As a developer, I want to press `a` and quickly add a task with a title, status, and due date inline, so I don't lose my flow.
- As a developer, I want to press `A` and fill out a full form with all task fields, so I can capture complete details when needed.
- As a developer, I want to run `crew add "Fix the bug"` from my shell, so I can add tasks without entering the TUI.
- As a developer, I want to press `Esc` to cancel adding a task at any point, so I'm never trapped in an input mode.

## Design Approach

### Task Factory (`src/crew/models.py`)

Add a `create_task()` function that generates `id` (uuid4 hex, 8 chars, with collision check against existing IDs) and `created_at` (ISO timestamp). Accepts all user-facing fields, applies defaults. Shared by TUI inline, TUI modal, and CLI.

Constants `VALID_STATUSES = ["todo", "done"]` and `VALID_PRIORITIES = ["high", "medium", "low"]` defined here for validation across all interfaces.

### Inline Add (`src/crew/tui.py`)

`InlineAddRow(ListItem)` — a temporary row appended to the `ListView` containing:
- `Select` for status (defaults to "todo")
- `Input` for title (placeholder: "Task title")
- `Input` for due date (placeholder: "YYYY-MM-DD")

Submitted via `Enter` on any input. On submit, posts a custom `TaskAdded` message. `CrewApp` handles the message: calls `create_task()`, persists via `save_tasks()`, replaces `InlineAddRow` with a real `TaskItem`, transitions from empty state if needed.

**Focus escalation with Esc:** When focused inside an `Input` widget, `Esc` blurs the input back to the row level. A second `Esc` at the row level cancels the inline add and removes the row. This prevents `ListView` from stealing keystrokes meant for input fields.

### Modal Add (`src/crew/tui.py`)

`AddTaskModal(ModalScreen[Task | None])` — a modal overlay (not draggable) with semi-transparent backdrop so the list is partially visible behind it:
- `Input` for title (required)
- `Select` for status (defaults to "todo")
- `Select` for priority (optional, defaults to none)
- `Input` for due date (optional, YYYY-MM-DD)
- `Input` for tags (optional, comma-separated)
- `Input` for notes (optional)
- "Add" (primary) and "Cancel" buttons

Dismissible via `Esc`. Returns `Task` on success, `None` on cancel. `CrewApp` handles the result: persists and appends to list.

Title validation: if empty on submit, show inline error notification ("Title is required"), do not dismiss.

### CLI Add (`src/crew/cli.py`)

```
crew add TITLE [--status todo|done] [--priority high|medium|low]
                [--due YYYY-MM-DD] [--tag TAG ...] [--notes TEXT]
```

Tags accept both repeated flags (`--tag foo --tag bar`) and comma-separated values (`--tag "foo,bar"`). The CLI normalizes both into a flat list.

Uses `create_task()`, does read-merge-write via `save_tasks()`. Echoes confirmation with task title and ID.

### Persistence: Read-Merge-Write (`src/crew/config.py`)

`save_tasks()` must be updated to do a read-merge-write instead of a blind overwrite:
1. Read existing tasks from disk
2. Merge by ID (update existing, append new)
3. Write the merged result

This prevents data loss if tasks were modified between load and save.

### Keybindings

| Key | Context          | Action                                  |
|-----|------------------|-----------------------------------------|
| `a` | Task list        | Insert inline add row                   |
| `A` | Task list        | Open full add-task modal                |
| `Esc` | Input field    | Blur input, return focus to row         |
| `Esc` | Inline row     | Cancel and remove the row               |
| `Esc` | Modal          | Dismiss modal, no changes               |
| `Enter` | Inline row   | Submit the inline task                  |

### Data Flow

```
Inline path:
  User presses `a`
  → InlineAddRow appended to ListView
  → Focus enters first input field
  → User fills title, status, due date (Tab between fields)
  → Enter → post TaskAdded message
  → CrewApp handler:
      create_task(existing_ids=...) → read-merge-write save_tasks()
      → replace InlineAddRow with TaskItem
      → transition from empty state if first task

Modal path:
  User presses `A`
  → push_screen(AddTaskModal())
  → User fills all fields (Tab between fields)
  → "Add" button → validate title → dismiss(task)
  → CrewApp callback:
      read-merge-write save_tasks() → append TaskItem to ListView
      → transition from empty state if first task

CLI path:
  crew add "Fix bug" --priority high --due 2026-04-01
  → create_task(existing_ids=...) → read-merge-write save_tasks()
  → echo "Added: Fix bug [a1b2c3d4]"
```

## Sample Implementation

```python
# --- models.py additions ---
import uuid
from datetime import datetime

VALID_STATUSES = ["todo", "done"]
VALID_PRIORITIES = ["high", "medium", "low"]


def create_task(
    title: str,
    status: str = "todo",
    priority: str | None = None,
    due_date: str | None = None,
    tags: list[str] | None = None,
    notes: str = "",
    existing_ids: set[str] | None = None,
) -> Task:
    """Create a new Task with generated id and timestamp.

    Checks for ID uniqueness against existing_ids if provided.
    """
    ids = existing_ids or set()
    task_id = uuid.uuid4().hex[:8]
    # Regenerate on collision (exceedingly rare but safe)
    attempts = 0
    while task_id in ids and attempts < 10:
        task_id = uuid.uuid4().hex[:8]
        attempts += 1
    return Task(
        id=task_id,
        title=title,
        status=status,
        priority=priority,
        due_date=due_date,
        tags=tags or [],
        notes=notes,
        agent_output=None,
        created_at=datetime.now().isoformat(),
    )


# --- config.py: read-merge-write save_tasks ---
def save_tasks(tasks: list[dict[str, Any]]) -> None:
    """Save tasks via read-merge-write to prevent data loss."""
    ensure_dirs()
    tasks_path = get_tasks_path()
    # Read existing
    existing = {}
    if tasks_path.exists():
        with open(tasks_path) as f:
            for t in json.load(f):
                existing[t["id"]] = t
    # Merge: incoming tasks overwrite by ID, new tasks appended
    for t in tasks:
        existing[t["id"]] = t
    # Write merged result
    with open(tasks_path, "w") as f:
        json.dump(list(existing.values()), f, indent=2)


# --- tui.py: InlineAddRow ---
class InlineAddRow(ListItem):
    """Temporary row in the ListView with inline inputs for quick entry."""

    class TaskAdded(Message):
        def __init__(self, task: Task) -> None:
            super().__init__()
            self.task = task

    class Cancelled(Message):
        pass

    BINDINGS = [("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Select(
                [(s, s) for s in VALID_STATUSES],
                value="todo", id="inline-status",
            )
            yield Input(placeholder="Task title", id="inline-title")
            yield Input(placeholder="Due (YYYY-MM-DD)", id="inline-due")

    def on_mount(self) -> None:
        self.query_one("#inline-title").focus()

    def action_cancel(self) -> None:
        # Esc escalation: if an input is focused, blur it first
        focused = self.app.focused
        if isinstance(focused, Input):
            self.focus()  # focus the row itself
            return
        # Second Esc at row level: cancel the add
        self.post_message(self.Cancelled())

    def on_input_submitted(self) -> None:
        title = self.query_one("#inline-title", Input).value.strip()
        if not title:
            return
        task = create_task(
            title=title,
            status=self.query_one("#inline-status", Select).value,
            due_date=self.query_one("#inline-due", Input).value or None,
        )
        self.post_message(self.TaskAdded(task))


# --- tui.py: AddTaskModal ---
class AddTaskModal(ModalScreen[Task | None]):
    """Modal dialog for creating a task with all fields."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Vertical(id="add-task-dialog"):
            yield Label("Add Task")
            yield Input(placeholder="Task title (required)", id="title-input")
            yield Select(
                [(s, s) for s in VALID_STATUSES],
                value="todo", id="status-select",
            )
            yield Select(
                [("none", None)] + [(p, p) for p in VALID_PRIORITIES],
                value=None, id="priority-select",
            )
            yield Input(placeholder="Due date (YYYY-MM-DD)", id="due-input")
            yield Input(placeholder="Tags (comma-separated)", id="tags-input")
            yield Input(placeholder="Notes", id="notes-input")
            with Horizontal():
                yield Button("Add", variant="primary", id="btn-add")
                yield Button("Cancel", variant="default", id="btn-cancel")

    def action_cancel(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn-cancel":
            self.dismiss(None)
            return
        title = self.query_one("#title-input", Input).value.strip()
        if not title:
            self.notify("Title is required", severity="error")
            return
        tags_raw = self.query_one("#tags-input", Input).value
        task = create_task(
            title=title,
            status=self.query_one("#status-select", Select).value,
            priority=self.query_one("#priority-select", Select).value,
            due_date=self.query_one("#due-input", Input).value or None,
            tags=[t.strip() for t in tags_raw.split(",") if t.strip()],
            notes=self.query_one("#notes-input", Input).value,
        )
        self.dismiss(task)


# --- cli.py addition ---
def parse_tags(tags: tuple[str, ...]) -> list[str]:
    """Normalize tags: support both repeated --tag and comma-separated."""
    result = []
    for tag in tags:
        result.extend(t.strip() for t in tag.split(",") if t.strip())
    return result


@main.command()
@click.argument("title")
@click.option("--status", type=click.Choice(VALID_STATUSES), default="todo")
@click.option("--priority", type=click.Choice(VALID_PRIORITIES), default=None)
@click.option("--due", "due_date", default=None, help="Due date YYYY-MM-DD")
@click.option("--tag", "tags", multiple=True)
@click.option("--notes", default="")
def add(title, status, priority, due_date, tags, notes):
    """Add a new task."""
    from crew.config import load_tasks, save_tasks
    existing_tasks = load_tasks()
    existing_ids = {t["id"] for t in existing_tasks}
    task = create_task(
        title, status, priority, due_date,
        parse_tags(tags), notes,
        existing_ids=existing_ids,
    )
    existing_tasks.append(task)
    save_tasks(existing_tasks)
    click.echo(f"Added: {task['title']} [{task['id']}]")
```

## Edge Cases & Error Handling

### Empty title on inline submit
- **Scenario**: User presses Enter with blank title in inline row
- **Behavior**: Nothing happens — submit is silently ignored, cursor stays in title input
- **Test**: Submit InlineAddRow with empty title, assert no TaskAdded message posted

### Empty title on modal submit
- **Scenario**: User clicks "Add" with blank title
- **Behavior**: Error notification "Title is required", modal stays open
- **Test**: Click Add with empty title input, assert modal not dismissed, notification shown

### Escape focus escalation (inline)
- **Scenario**: User presses Esc while typing in an inline input field
- **Behavior**: First Esc blurs the input, returning focus to the InlineAddRow. Second Esc cancels the row.
- **Test**: Focus input, press Esc once, assert input blurred. Press Esc again, assert Cancelled message posted.

### Escape from modal
- **Scenario**: User presses Esc while modal is open
- **Behavior**: Modal dismissed, returns None, no task created
- **Test**: Open AddTaskModal, press Esc, assert result is None

### First task added (empty state transition)
- **Scenario**: No tasks exist, user adds the first task
- **Behavior**: `#empty-state` hidden, `#task-list` shown with the new TaskItem
- **Test**: Start with empty task list, add task via inline, assert empty state hidden and list visible

### ID collision
- **Scenario**: Generated uuid4 hex[:8] matches an existing task ID
- **Behavior**: `create_task()` regenerates up to 10 times. Probability of needing this is ~1 in 4 billion per task.
- **Test**: Pass `existing_ids` containing a known ID, mock uuid4 to return that ID first, assert different ID returned

### Invalid due date format
- **Scenario**: User types "next friday" instead of "YYYY-MM-DD"
- **Behavior**: Stored as-is (string field, no validation in v1). Future feature may add date parsing.
- **Test**: Not validated — accepted as free text

### Very long title
- **Scenario**: Title exceeds terminal width
- **Behavior**: Textual handles truncation in the list view; full title visible in future detail view
- **Test**: Framework responsibility, not tested

### Concurrent inline and modal
- **Scenario**: User presses `a` then `A` (or vice versa)
- **Behavior**: If inline row is active, `A` should still open modal. Both can coexist — modal overlays the list. Submitting either path works independently.
- **Test**: Not tested in v1 — edge case deferred

### CLI with missing title argument
- **Scenario**: User runs `crew add` without a title
- **Behavior**: Click shows usage error: "Missing argument 'TITLE'"
- **Test**: Invoke CLI without title, assert exit code != 0 and error message shown

### CLI tags: both comma-separated and repeated flags
- **Scenario**: User runs `crew add "Task" --tag "foo,bar" --tag baz`
- **Behavior**: `parse_tags()` normalizes to `["foo", "bar", "baz"]`
- **Test**: Assert `parse_tags(("foo,bar", "baz"))` returns `["foo", "bar", "baz"]`

### Read-merge-write data safety
- **Scenario**: Tasks file was modified between load and save
- **Behavior**: `save_tasks()` reads current file, merges by ID, writes result. No tasks lost.
- **Test**: Write tasks A,B to file. Call save_tasks([C]). Assert file contains A, B, and C.

## Acceptance Criteria

### AC-1: Inline add creates task
- **Given** the task list is displayed
- **When** the user presses `a`, types a title, and presses Enter
- **Then** a new task appears in the list with the entered title, default status "todo", and persists to `tasks.json`

### AC-2: Modal add creates task with all fields
- **Given** the task list is displayed
- **When** the user presses `A`, fills in title and optional fields, and clicks "Add"
- **Then** a new task with all provided fields appears in the list and persists to `tasks.json`

### AC-3: Escape cancels inline add (focus escalation)
- **Given** an inline add row is active with focus in an input field
- **When** the user presses Esc once
- **Then** the input is blurred and focus returns to the row
- **When** the user presses Esc again
- **Then** the row is removed and no task is created

### AC-4: Escape dismisses modal
- **Given** the add-task modal is open
- **When** the user presses Esc
- **Then** the modal closes and no task is created

### AC-5: Empty title rejected
- **Given** the inline add row or modal is active
- **When** the user submits with an empty title
- **Then** the task is not created and (in modal) an error notification is shown

### AC-6: Empty state transition
- **Given** no tasks exist and the empty state message is shown
- **When** the user adds the first task
- **Then** the empty state hides and the task list appears with the new task

### AC-7: CLI add command
- **Given** the CLI is available
- **When** the user runs `crew add "My task" --priority high --due 2026-04-01`
- **Then** the task is created in `tasks.json` with the provided fields and a confirmation is echoed

### AC-8: CLI add with defaults
- **Given** the CLI is available
- **When** the user runs `crew add "Quick task"` with no options
- **Then** the task is created with status "todo", no priority, no due date, and empty tags/notes

### AC-9: CLI tags accept both formats
- **Given** the CLI is available
- **When** the user runs `crew add "Task" --tag "foo,bar" --tag baz`
- **Then** the task is created with tags `["foo", "bar", "baz"]`

### AC-10: Shared create_task factory with unique IDs
- **Given** `create_task()` is called with a title and `existing_ids`
- **When** the task is returned
- **Then** it has a valid 8-char hex ID not in `existing_ids`, ISO timestamp in `created_at`, and all defaults applied

### AC-11: Read-merge-write persistence
- **Given** tasks A and B exist in `tasks.json`
- **When** `save_tasks([C])` is called
- **Then** `tasks.json` contains A, B, and C

### AC-12: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code in `models.py`, `tui.py`, and `cli.py` is 100%

## Technical Notes

- **Affected files**: `src/crew/models.py` (add `create_task`, `VALID_STATUSES`, `VALID_PRIORITIES`), `src/crew/tui.py` (add `InlineAddRow`, `AddTaskModal`, keybindings, message handlers), `src/crew/cli.py` (add `add` command, `parse_tags`), `src/crew/config.py` (update `save_tasks` to read-merge-write)
- **New test files**: `tests/test_add_task.py` — covers `create_task()`, `parse_tags()`, inline add, modal add, CLI add, read-merge-write
- **Pattern to follow**: `@work` for persistence, `ModalScreen` for modal, `Message` for inline row communication
- **CSS additions**: Styles for `#add-task-dialog` (modal sizing, backdrop), `InlineAddRow` (inline inputs within list row)
- **Textual modal**: Use `ModalScreen[Task | None]` with `self.dismiss()` to return result; standard centered overlay with semi-transparent backdrop

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()` (already implemented, save_tasks needs update)
- `src/crew/models.py` — `Task` TypedDict (already implemented)
- `src/crew/tui.py` — `TaskItem`, `CrewApp`, `ListView` (already implemented)
- Python stdlib: `uuid`, `datetime`

## Open Questions

- **Date validation**: Should due dates be validated as real dates, or accept free text in v1? (Current decision: free text)
- **Tab order in modal**: What order should fields focus when pressing Tab? (Suggest: title → status → priority → due → tags → notes → Add button)
