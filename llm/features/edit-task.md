# Feature: Edit Task

**Status:** SPECIFIED
**Date:** 2026-03-24
**Author:** Feature Architect (AI-assisted)

## Problem

Users can create tasks but have no way to modify them. A typo in the title, a changed due date, or a status update requires manually editing `tasks.json`. The TUI is write-once for task data, making it unusable as a real task manager.

## Goals

- Two TUI edit paths: inline quick-edit (`e`) and full modal (`E` or double-click)
- CLI command `crew edit <ID>` for scriptable task modification
- Inline edit modifies only visible fields (title, status, due date), preserving modal-only fields
- Shared `update_task()` helper in `models.py` for partial field updates
- Refactor `InlineAddRow`/`InlineEditRow` into shared `BaseInlineRow` base class
- Refactor `AddTaskModal`/`EditTaskModal` into single `TaskFormModal` (add vs edit mode)
- CLI supports clearing optional fields (`--priority none`, `--due none`)
- 100% test coverage on new code, including Textual Pilot app tests
- Round-trip verification: edit persists and survives app relaunch

## Non-Goals

- Batch editing multiple tasks at once
- Undo/redo for edits
- Edit history or audit trail
- Reordering tasks in the list
- Inline editing of modal-only fields (priority, tags, notes)
- Clearing tags via CLI (deferred — `--tag` no-op when empty)

## User Stories

- As a developer, I want to press `e` on a selected task and quickly fix the title or due date inline, so I can make corrections without leaving my flow.
- As a developer, I want to press `E` or double-click a task to open a full edit form with all fields, so I can update priority, tags, or notes.
- As a developer, I want to run `crew edit <ID> --title "New title"` from my shell, so I can update tasks scriptably.
- As a developer, I want inline edit to preserve fields I can't see (priority, tags, notes), so I don't lose data by editing inline.
- As a developer, I want to clear a task's priority with `crew edit <ID> --priority none`, so I can reset optional fields.

## Design Approach

### Update Helper (`src/crew/models.py`)

Add `update_task(existing, **changes)` that returns a new `Task` dict with only the provided fields overwritten. Unprovided fields are preserved from the original. This ensures inline edit (which only shows title/status/due) cannot wipe priority/tags/notes.

### Shared Base Inline Row (`src/crew/tui.py`)

Extract `BaseInlineRow(ListItem)` from `InlineAddRow` containing:
- `can_focus = True`
- Tab/Shift+Tab field cycling (`action_next_field`, `action_prev_field`, `_focusable_children`)
- Esc focus escalation (`action_cancel`)
- CSS for layout (Horizontal, Select width, Input widths)
- Abstract `_submit()` method

`InlineAddRow` and `InlineEditRow` subclass `BaseInlineRow`, differing only in:
- Pre-population (edit pre-fills from existing task, add starts empty)
- Message types (`TaskAdded` vs `TaskEdited`)
- Cancel behavior (add removes row, edit restores original `TaskItem`)

### Shared Task Form Modal (`src/crew/tui.py`)

Replace `AddTaskModal` with `TaskFormModal(ModalScreen[Task | None])` that accepts an optional `Task`:
- If `task=None`: add mode — empty fields, "Add" button, calls `create_task()` on submit
- If `task=<existing>`: edit mode — pre-populated fields, "Save" button, calls `update_task()` on submit

Same CSS, same validation (title required), same Esc dismiss.

### Inline Edit (`src/crew/tui.py`)

`InlineEditRow(BaseInlineRow)` — replaces the selected `TaskItem` in the `ListView`:
- Pre-populated `Select` for status (current value)
- Pre-populated `Input` for title (current value)
- Pre-populated `Input` for due date (current value or empty)

On submit, posts `TaskEdited` message. On cancel, posts `Cancelled` message carrying the original task so `CrewApp` can restore the `TaskItem`.

**List rebuild on edit:** When entering inline edit, rebuild the `ListView` contents with `InlineEditRow` substituted for the target `TaskItem`, rather than doing fragile index-based insert/remove.

### Double-Click (`src/crew/tui.py`)

Double-click on a `TaskItem` opens `TaskFormModal` in edit mode. Implemented by tracking click timestamps on `TaskItem` (~500ms window between clicks). If a second click arrives within the window, post a message to open modal edit.

### CLI Edit (`src/crew/cli.py`)

```
crew edit ID [--title TEXT] [--status todo|done] [--priority high|medium|low|none]
             [--due TEXT] [--tag TAG ...] [--notes TEXT]
```

All options default to `None`. Only provided options are updated. Task identified by ID. Error if ID not found (exit code 1, message to stderr).

**Clearing optional fields:** `--priority none` sets priority to `None`. `--due none` sets due_date to `None`. The literal string `"none"` is intercepted and mapped to `None` before calling `update_task()`.

Tags follow the same `parse_tags()` normalization as add (repeated `--tag` and comma-separated both work).

### Keybindings

| Key | Context       | Action                              |
|-----|---------------|-------------------------------------|
| `e` | Task list     | Inline edit selected task           |
| `E` | Task list     | Open modal edit for selected task   |
| double-click | Task item | Open modal edit              |
| `Tab` | Inline edit | Cycle to next field                 |
| `Shift+Tab` | Inline edit | Cycle to previous field       |
| `Esc` | Inline edit (input) | Blur input to row           |
| `Esc` | Inline edit (row) | Cancel, restore original TaskItem |
| `Esc` | Modal edit  | Dismiss modal, no changes           |
| `Enter` | Inline edit | Submit changes                    |

### Data Flow

```
Inline path:
  User highlights task, presses `e`
  → ListView rebuilt with InlineEditRow replacing target TaskItem
  → User modifies fields, presses Enter
  → post TaskEdited message
  → CrewApp handler:
      update_task(original, title=..., status=..., due_date=...)
      → save_tasks() (read-merge-write)
      → rebuild ListView with updated TaskItem

Modal path:
  User highlights task, presses `E` or double-clicks
  → push_screen(TaskFormModal(task=existing))
  → User modifies fields, clicks "Save"
  → update_task(original, all fields)
  → dismiss(updated_task)
  → CrewApp callback: save_tasks() → rebuild ListView with updated TaskItem

CLI path:
  crew edit abc123 --title "Fixed title" --priority high
  → load_tasks() → find by ID
  → update_task(existing, title=..., priority=...)
  → save_tasks()
  → echo "Updated: Fixed title [abc123]"
```

## Sample Implementation

```python
# --- models.py addition ---
from typing import Any


def update_task(existing: Task, **changes: Any) -> Task:
    """Return a copy of existing task with specified fields updated.

    Only keys present in changes with non-None values are overwritten.
    This preserves fields not visible in inline edit.
    """
    updated = dict(existing)
    for key, value in changes.items():
        if value is not None:
            updated[key] = value
    return Task(**updated)


# --- tui.py: BaseInlineRow (shared by add and edit) ---
class BaseInlineRow(ListItem):
    """Base class for inline add/edit rows with Tab trapping and Esc escalation."""

    can_focus = True
    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        ("tab", "next_field", "Next"),
        ("shift+tab", "prev_field", "Prev"),
    ]

    DEFAULT_CSS = """
    BaseInlineRow { height: auto; padding: 0 1; }
    BaseInlineRow Horizontal { height: auto; }
    BaseInlineRow Select { width: 12; }
    BaseInlineRow .inline-title { width: 1fr; }
    BaseInlineRow .inline-due { width: 16; }
    """

    def _focusable_children(self) -> list:
        return list(self.query("Select, Input"))

    def action_next_field(self) -> None:
        children = self._focusable_children()
        focused = self.app.focused
        for i, child in enumerate(children):
            if child is focused:
                children[(i + 1) % len(children)].focus()
                return
        children[0].focus()

    def action_prev_field(self) -> None:
        children = self._focusable_children()
        focused = self.app.focused
        for i, child in enumerate(children):
            if child is focused:
                children[(i - 1) % len(children)].focus()
                return
        children[-1].focus()

    def action_cancel(self) -> None:
        focused = self.app.focused
        if isinstance(focused, (Input, Select)):
            self.focus()
            return
        self._on_cancel()

    def _on_cancel(self) -> None:
        """Subclass hook for cancel behavior."""
        raise NotImplementedError

    def _submit(self) -> None:
        """Subclass hook for submit behavior."""
        raise NotImplementedError

    @on(Input.Submitted)
    def on_input_submitted(self) -> None:
        self._submit()


# --- tui.py: InlineEditRow ---
class InlineEditRow(BaseInlineRow):
    """Replaces a TaskItem for inline editing of visible fields."""

    class TaskEdited(Message):
        def __init__(self, task: Task) -> None:
            super().__init__()
            self.task = task

    class Cancelled(Message):
        def __init__(self, original: Task) -> None:
            super().__init__()
            self.original = original

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.original = task

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Select(
                [(s, s) for s in VALID_STATUSES],
                value=self.original.get("status", "todo"),
                id="edit-status",
            )
            yield Input(value=self.original.get("title", ""), id="edit-title")
            yield Input(
                value=self.original.get("due_date", "") or "", id="edit-due"
            )

    def on_mount(self) -> None:
        self.query_one("#edit-title").focus()

    def _submit(self) -> None:
        title = self.query_one("#edit-title", Input).value.strip()
        if not title:
            return
        status = self.query_one("#edit-status", Select).value
        due_raw = self.query_one("#edit-due", Input).value.strip()
        task = update_task(
            self.original,
            title=title,
            status=status if isinstance(status, str) else "todo",
            due_date=due_raw or None,
        )
        self.post_message(self.TaskEdited(task))

    def _on_cancel(self) -> None:
        self.post_message(self.Cancelled(self.original))


# --- tui.py: TaskFormModal (replaces AddTaskModal, handles both add and edit) ---
class TaskFormModal(ModalScreen[Task | None]):
    """Modal for adding or editing a task. Pre-populates in edit mode."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, task: Task | None = None) -> None:
        super().__init__()
        self.original = task  # None = add mode, Task = edit mode

    def compose(self) -> ComposeResult:
        t = self.original or {}
        mode = "Edit" if self.original else "Add"
        btn_label = "Save" if self.original else "Add"
        with Vertical(id="task-form-dialog"):
            yield Label(f"{mode} Task")
            yield Input(value=t.get("title", ""), placeholder="Title (required)",
                        id="title-input")
            yield Select([(s, s) for s in VALID_STATUSES],
                         value=t.get("status", "todo"), id="status-select")
            yield Select([(p, p) for p in VALID_PRIORITIES],
                         value=t.get("priority", Select.BLANK),
                         prompt="Priority (optional)", id="priority-select")
            yield Input(value=t.get("due_date", "") or "", placeholder="Due (YYYY-MM-DD)",
                        id="due-input")
            tags = ", ".join(t.get("tags", []))
            yield Input(value=tags, placeholder="Tags (comma-separated)", id="tags-input")
            yield Input(value=t.get("notes", ""), placeholder="Notes", id="notes-input")
            with Horizontal():
                yield Button(btn_label, variant="primary", id="btn-submit")
                yield Button("Cancel", variant="default", id="btn-cancel")

    # Submit builds task via create_task() or update_task() based on mode


# --- cli.py: edit command with field clearing ---
CLEAR_SENTINEL = "none"

@main.command()
@click.argument("task_id")
@click.option("--title", default=None)
@click.option("--status", type=click.Choice(VALID_STATUSES), default=None)
@click.option("--priority", default=None, help="Priority (high/medium/low/none to clear)")
@click.option("--due", "due_date", default=None, help="Due date or 'none' to clear")
@click.option("--tag", "tags", multiple=True)
@click.option("--notes", default=None)
def edit(task_id, title, status, priority, due_date, tags, notes):
    """Edit an existing task by ID."""
    tasks = load_tasks()
    target = next((t for t in tasks if t["id"] == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'", err=True)
        raise SystemExit(1)
    changes = {}
    if title is not None:
        changes["title"] = title
    if status is not None:
        changes["status"] = status
    if priority is not None:
        # "none" clears priority
        changes["priority"] = None if priority == CLEAR_SENTINEL else priority
    if due_date is not None:
        changes["due_date"] = None if due_date == CLEAR_SENTINEL else due_date
    if tags:
        changes["tags"] = parse_tags(tags)
    if notes is not None:
        changes["notes"] = notes
    updated = update_task(target, **changes)
    tasks = [updated if t["id"] == task_id else t for t in tasks]
    save_tasks(tasks)
    click.echo(f"Updated: {updated['title']} [{task_id}]")
```

## Edge Cases & Error Handling

### Empty title on inline edit submit
- **Scenario**: User clears the title and presses Enter
- **Behavior**: Nothing happens — submit is silently ignored, cursor stays in title input
- **Test**: Clear title in InlineEditRow, press Enter, assert no TaskEdited posted

### Empty title on modal edit save
- **Scenario**: User clears title and clicks "Save"
- **Behavior**: Error notification "Title is required", modal stays open
- **Test**: Clear title in TaskFormModal (edit mode), click Save, assert modal not dismissed

### Escape from inline edit
- **Scenario**: User presses Esc while editing inline
- **Behavior**: First Esc blurs input to row, second Esc cancels and restores original TaskItem
- **Test**: Start inline edit, press Esc twice, assert original TaskItem restored

### Escape from modal edit
- **Scenario**: User presses Esc while modal is open
- **Behavior**: Modal dismissed, no changes saved, original task unchanged
- **Test**: Open TaskFormModal (edit mode), press Esc, assert result is None

### Inline edit preserves modal-only fields
- **Scenario**: Task has priority "high" and tags ["bug"]. User inline-edits title only.
- **Behavior**: After save, priority and tags are preserved unchanged
- **Test**: Create task with all fields, inline edit title, assert priority/tags unchanged on disk

### CLI edit with nonexistent ID
- **Scenario**: `crew edit nonexistent --title "X"`
- **Behavior**: Error message to stderr, exit code 1
- **Test**: Invoke CLI edit with bad ID, assert exit code != 0 and error message

### CLI edit with no options
- **Scenario**: `crew edit abc123` with no flags
- **Behavior**: No fields change, task saved as-is. Not an error.
- **Test**: Invoke CLI edit with ID only, assert task unchanged

### CLI clear priority
- **Scenario**: `crew edit abc123 --priority none`
- **Behavior**: Priority set to `None` in task
- **Test**: Edit task with `--priority none`, assert priority is null in tasks.json

### CLI clear due date
- **Scenario**: `crew edit abc123 --due none`
- **Behavior**: Due date set to `None` in task
- **Test**: Edit task with `--due none`, assert due_date is null in tasks.json

### Double-click on non-TaskItem
- **Scenario**: User double-clicks on empty space or InlineEditRow
- **Behavior**: Nothing happens
- **Test**: Verify double-click handler checks for TaskItem type

### Edit while another edit is active
- **Scenario**: User presses `e` while an InlineEditRow is already open
- **Behavior**: Ignored — only one edit row at a time
- **Test**: Open inline edit, press `e` again, assert only one InlineEditRow

### Edit during splash
- **Scenario**: User presses `e` or `E` during splash screen
- **Behavior**: Ignored
- **Test**: Press `e` during splash, assert no InlineEditRow or modal

### Edit with no tasks in list
- **Scenario**: User presses `e` or `E` when list is empty
- **Behavior**: Ignored — `_get_selected_task_item()` returns None
- **Test**: Press `e` on empty list, assert no InlineEditRow

## Acceptance Criteria

### AC-1: Inline edit modifies visible fields
- **Given** a task is highlighted in the list
- **When** the user presses `e`, modifies the title, and presses Enter
- **Then** the task row updates with the new title and the change persists to `tasks.json`

### AC-2: Inline edit preserves non-visible fields
- **Given** a task has priority "high" and tags ["urgent"]
- **When** the user inline-edits only the title
- **Then** priority and tags remain "high" and ["urgent"] in `tasks.json`

### AC-3: Modal edit modifies all fields
- **Given** a task is highlighted in the list
- **When** the user presses `E`, changes title and priority, and clicks "Save"
- **Then** the task updates with all changed fields and persists to `tasks.json`

### AC-4: Double-click opens modal edit
- **Given** a task is displayed in the list
- **When** the user double-clicks the task
- **Then** the TaskFormModal opens in edit mode, pre-populated with the task's current values

### AC-5: Escape cancels inline edit
- **Given** an inline edit row is active
- **When** the user presses Esc (blur then cancel)
- **Then** the original TaskItem is restored and no changes are saved

### AC-6: Escape dismisses modal edit
- **Given** the edit modal is open
- **When** the user presses Esc
- **Then** the modal closes and no changes are saved

### AC-7: Empty title rejected
- **Given** the inline edit or modal edit is active
- **When** the user submits with an empty title
- **Then** the edit is not saved and (in modal) an error notification is shown

### AC-8: CLI edit by ID
- **Given** a task with ID "abc123" exists
- **When** the user runs `crew edit abc123 --title "New title" --priority high`
- **Then** the task is updated in `tasks.json` and a confirmation is echoed

### AC-9: CLI edit with nonexistent ID fails
- **Given** no task with ID "nonexistent" exists
- **When** the user runs `crew edit nonexistent --title "X"`
- **Then** exit code is 1 and an error message is printed to stderr

### AC-10: CLI edit with no options is a no-op
- **Given** a task with ID "abc123" exists
- **When** the user runs `crew edit abc123` with no flags
- **Then** the task is unchanged and the command succeeds

### AC-11: CLI clear optional fields
- **Given** a task with priority "high" and due date "2026-04-01"
- **When** the user runs `crew edit <ID> --priority none --due none`
- **Then** priority and due_date are set to null in `tasks.json`

### AC-12: Tab cycles fields in inline edit
- **Given** an inline edit row is active
- **When** the user presses Tab
- **Then** focus moves to the next field within the edit row (not outside)

### AC-13: Shared update_task helper
- **Given** a task with all fields populated
- **When** `update_task(task, title="New")` is called
- **Then** only title changes; all other fields remain identical

### AC-14: Shared BaseInlineRow
- **Given** `InlineAddRow` and `InlineEditRow` exist
- **When** reviewing the code
- **Then** both extend `BaseInlineRow` which provides Tab trapping, Esc escalation, and CSS

### AC-15: Unified TaskFormModal
- **Given** the add and edit modal flows
- **When** reviewing the code
- **Then** a single `TaskFormModal` handles both modes, with "Add"/"Save" button and empty/pre-populated fields

### AC-16: Edit persists across app relaunch
- **Given** a task is edited via TUI or CLI
- **When** `crew tui` is relaunched
- **Then** the edited values are displayed

### AC-17: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on all code is 100%, including Pilot-based TUI tests

## Technical Notes

- **Affected files**: `src/crew/models.py` (add `update_task`), `src/crew/tui.py` (refactor to `BaseInlineRow`, `TaskFormModal`; add `InlineEditRow`, edit keybindings, double-click handler), `src/crew/cli.py` (add `edit` command with clear sentinel)
- **Refactored files**: `src/crew/tui.py` — `InlineAddRow` refactored to extend `BaseInlineRow`; `AddTaskModal` replaced by `TaskFormModal`
- **New test files**: Tests for `update_task`, `InlineEditRow`, `TaskFormModal` (edit mode), CLI `edit`, double-click, round-trip persistence
- **Pattern to follow**: `BaseInlineRow` for shared inline behavior, `TaskFormModal` for shared modal behavior, `@work` for persistence
- **CSS**: `BaseInlineRow` CSS shared; `TaskFormModal` reuses `AddTaskModal` CSS patterns
- **Double-click**: Track click timestamps on `TaskItem` (~500ms window). Post message to `CrewApp` for modal open.
- **Key bindings**: `"e"` for inline edit, `"E"` (uppercase) for modal edit — matches Textual key naming convention confirmed during add-task implementation
- **List rebuild**: When entering/exiting inline edit, rebuild `ListView` contents rather than index-based insert/remove
- **Clear sentinel**: CLI uses string `"none"` mapped to Python `None` for `--priority` and `--due` clearing. `--priority` accepts free text (not `click.Choice`) to allow "none" alongside valid priorities — validate manually.

## Dependencies

- `src/crew/models.py` — `Task` TypedDict, `create_task()` (already implemented)
- `src/crew/config.py` — `load_tasks()`, `save_tasks()` read-merge-write (already implemented)
- `src/crew/tui.py` — `TaskItem`, `CrewApp`, `ListView`, `InlineAddRow`, `AddTaskModal` (already implemented, will be refactored)
- `src/crew/cli.py` — `parse_tags()` (already implemented)

## Open Questions

- **Double-click detection**: Textual has no native double-click event. Implementation needs timestamp tracking on `TaskItem` click events (~500ms window). Investigate whether `@on(Click)` on `TaskItem` fires reliably within `ListView`, or if `ListView` intercepts clicks first.
- **Sequential Pilot tests**: Round-trip relaunch test (AC-16) may require two sequential `run_test` contexts in one pytest function. If event loop conflicts arise, fall back to CLI-based round-trip verification (edit via CLI, read file, verify contents).
- **Priority validation in CLI**: Since `--priority` accepts "none" as a clear sentinel, it can't use `click.Choice`. Manual validation needed — reject values that aren't in `VALID_PRIORITIES` or "none".
