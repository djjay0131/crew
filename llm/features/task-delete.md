# Feature: Task Delete

**Status:** VERIFIED
**Date:** 2026-03-25
**Author:** Feature Architect (AI-assisted)

## Problem

Users can create and view tasks but cannot remove them. The only way to delete a task is to manually edit `tasks.json`. Users need to delete tasks for privacy reasons (permanent delete) or to declutter their list without losing data (trash). There is no trash or delete mechanism in the TUI, CLI, or data layer.

## Goals

- Two deletion paths: move to trash (soft, recoverable) and permanently delete (hard, irreversible)
- Trash implemented as `status: "trashed"` in `tasks.json` — no separate file
- `previous_status` field preserved on trash so restore is lossless
- Permanent delete requires typing the task title to confirm
- Separate `TrashScreen` to view, restore, and empty trashed tasks
- `load_tasks()` filters out trashed tasks by default; `load_tasks(include_trashed=True)` returns all
- Full CLI parity with TUI for all delete operations
- 100% test coverage on new code

## Non-Goals

- Bulk delete / bulk trash (multi-select is a future feature)
- Scheduled auto-empty of trash (e.g., "empty after 30 days")
- Archive/hide status (noted as future idea, not this feature)
- Undo via toast/snackbar (trash IS the undo mechanism)
- File locking (single-user app; read-fresh-before-write is sufficient)
- Separate `trash.json` file (rejected — `status: "trashed"` is simpler)

## User Stories

- As a developer, I want to press `d` on a selected task to open a delete modal, so I can choose to trash or permanently delete.
- As a developer, I want to press `D` to go straight to permanent delete confirmation, so I can quickly remove sensitive tasks.
- As a developer, I want to view trashed tasks in a separate screen and restore them, so I can recover tasks I trashed by mistake.
- As a developer, I want to empty the trash to permanently remove all trashed tasks at once, with "EMPTY" confirmation.
- As a developer, I want to run `crew delete <ID>` from the CLI to trash or permanently delete tasks without entering the TUI.

## Design Approach

### Data Layer (`src/crew/config.py`)

Update `load_tasks()` and add trash operations:

- `load_tasks(include_trashed=False)` → default filters out `status: "trashed"`, pass `True` to get everything
- `trash_task(task_id)` → reads tasks, finds by ID, sets `previous_status = task["status"]`, sets `status = "trashed"`, adds `trashed_at` ISO timestamp, writes back. Returns the task or `None`.
- `restore_task(task_id)` → reads tasks, finds trashed task by ID, sets `status = task.pop("previous_status", "todo")`, removes `trashed_at`, writes back. Returns the task or `None`.
- `permanently_delete_task(task_id)` → reads tasks, removes the task entirely, writes back. Returns the task or `None`.
- `empty_trash()` → reads tasks, filters out all trashed, writes back. Returns count removed.

All operations follow the existing read-fresh-before-write pattern. No new files created. No `_write_tasks_raw` needed — all writes go through the same path since we're just updating status fields or filtering.

**Note on `save_tasks()` and deletes:** The existing `save_tasks()` does read-merge-write by ID, which would re-merge a deleted task back in. Delete operations must use a direct write (read, filter, write the full list) rather than `save_tasks()`. Add `_write_tasks_raw(tasks)` as an internal helper for this purpose.

### TUI Delete Flow (`src/crew/tui.py`)

**Keybindings on `CrewApp`:**

| Key | Action |
|-----|--------|
| `d` / `delete` | Open delete modal for selected task (choose trash or permanent) |
| `D` | Open delete modal with permanent delete pre-selected |
| `t` | Open trash screen |

Follows the `a`/`A` pattern from Add Task — lowercase for the default action, uppercase for the more deliberate variant.

**`DeleteTaskModal(ModalScreen[str | None])`** — modal with options:

1. "Move to Trash" button (variant: warning) → dismisses with `"trash"`
2. "Permanently Delete" button (variant: error) → reveals title confirmation input; user must type exact title → "Confirm Permanent Delete" button enables → dismisses with `"permanent"`
3. "Cancel" button / `Esc` → dismisses with `None`

The modal displays the task title prominently. The confirm input and confirm button are hidden until "Permanently Delete" is clicked. The confirm button stays disabled until typed text matches the task title exactly.

**`CrewApp` handlers:**

- On `"trash"` result: call `trash_task()` via `@work`, remove `TaskItem` from `ListView`, show empty state if last task.
- On `"permanent"` result: call `permanently_delete_task()` via `@work`, remove `TaskItem` from `ListView`, show empty state if last task.

### TUI Trash View (`src/crew/tui.py`)

**`TrashScreen(Screen)`** — a separate screen (not modal) pushed via `t` keybinding:

- Loads trashed tasks via `load_tasks(include_trashed=True)` filtered to `status == "trashed"`
- Each row shows: task title, `trashed_at` date
- `r` on a selected item → `restore_task(id)` → remove from trash list, notify success
- `e` → empty all trash: confirmation modal requiring user to type "EMPTY"
- `Esc` / `q` → pop screen, refresh main task list (to pick up any restored tasks)

### CLI Commands (`src/crew/cli.py`)

```
crew delete ID [--permanent] [--confirm-title TITLE]
```
- Default: moves task to trash
- `--permanent`: requires `--confirm-title TITLE` flag matching the task's title

```
crew trash list
```
- Lists all trashed tasks with ID, title, and trashed_at date

```
crew trash restore ID
```
- Restores a task from trash to active status

```
crew trash empty --confirm
```
- Removes all trashed tasks permanently
- Requires `--confirm` flag (safety gate)

### Data Flow

```
Trash operation (status change):
  task["previous_status"] = task["status"]  # preserve "todo" or "done"
  task["status"] = "trashed"
  task["trashed_at"] = datetime.now().isoformat()

Restore operation (status recovery):
  task["status"] = task.pop("previous_status", "todo")
  task.pop("trashed_at", None)

TUI trash path:
  User selects task → presses `d`
  → DeleteTaskModal opens showing task title
  → User clicks "Move to Trash"
  → dismiss("trash")
  → CrewApp handler:
      @work trash_task(task_id)
      → remove TaskItem from ListView
      → show empty state if no tasks remain

TUI permanent delete path:
  User selects task → presses `d` (or `D` to skip to confirm)
  → DeleteTaskModal opens
  → User clicks "Permanently Delete"
  → Confirm input revealed, user types exact title
  → dismiss("permanent")
  → CrewApp handler:
      @work permanently_delete_task(task_id)
      → remove TaskItem from ListView
      → show empty state if no tasks remain

TUI trash view path:
  User presses `t`
  → push_screen(TrashScreen)
  → load trashed tasks, populate ListView
  → User presses `r` on a task → restore_task(id) → remove from trash list
  → User presses `e` → type "EMPTY" to confirm → empty_trash()
  → Esc → pop screen, refresh main task list

CLI trash path:
  crew delete abc123
  → trash_task("abc123")
  → echo "Trashed: Fix the bug [abc123]"

CLI permanent path:
  crew delete abc123 --permanent --confirm-title "Fix the bug"
  → permanently_delete_task("abc123")
  → echo "Permanently deleted: Fix the bug [abc123]"

CLI trash management:
  crew trash list → tabular output of trashed tasks
  crew trash restore abc123 → restore_task("abc123")
  crew trash empty --confirm → empty_trash()
```

## Sample Implementation

```python
# --- config.py changes ---
from datetime import datetime


def load_tasks(include_trashed: bool = False) -> list[dict[str, Any]]:
    """Load tasks from the JSON data file.

    By default, excludes trashed tasks. Pass include_trashed=True to get all.
    """
    tasks_path = get_tasks_path()
    if tasks_path.exists():
        with open(tasks_path) as f:
            tasks = json.load(f)
        if not include_trashed:
            tasks = [t for t in tasks if t.get("status") != "trashed"]
        return tasks
    return []


def _write_tasks_raw(tasks: list[dict[str, Any]]) -> None:
    """Write tasks list directly (no merge). Used by delete/trash operations."""
    ensure_dirs()
    with open(get_tasks_path(), "w") as f:
        json.dump(tasks, f, indent=2)


def trash_task(task_id: str) -> dict[str, Any] | None:
    """Move a task to trash by setting status to 'trashed'."""
    tasks = load_tasks(include_trashed=True)
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None or task.get("status") == "trashed":
        return None
    task["previous_status"] = task["status"]
    task["status"] = "trashed"
    task["trashed_at"] = datetime.now().isoformat()
    _write_tasks_raw(tasks)
    return task


def restore_task(task_id: str) -> dict[str, Any] | None:
    """Restore a trashed task to its previous status."""
    tasks = load_tasks(include_trashed=True)
    task = next(
        (t for t in tasks if t["id"] == task_id and t.get("status") == "trashed"),
        None,
    )
    if task is None:
        return None
    task["status"] = task.pop("previous_status", "todo")
    task.pop("trashed_at", None)
    _write_tasks_raw(tasks)
    return task


def permanently_delete_task(task_id: str) -> dict[str, Any] | None:
    """Remove a task from tasks.json entirely."""
    tasks = load_tasks(include_trashed=True)
    task = next((t for t in tasks if t["id"] == task_id), None)
    if task is None:
        return None
    remaining = [t for t in tasks if t["id"] != task_id]
    _write_tasks_raw(remaining)
    return task


def empty_trash() -> int:
    """Remove all trashed tasks permanently. Returns count removed."""
    tasks = load_tasks(include_trashed=True)
    trashed = [t for t in tasks if t.get("status") == "trashed"]
    remaining = [t for t in tasks if t.get("status") != "trashed"]
    _write_tasks_raw(remaining)
    return len(trashed)


# --- tui.py: DeleteTaskModal ---
class DeleteTaskModal(ModalScreen[str | None]):
    """Choose trash or permanent delete for a task."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    DeleteTaskModal {
        align: center middle;
    }
    #delete-dialog {
        width: 60;
        max-width: 80%;
        height: auto;
        padding: 1 2;
        border: thick $error;
        background: $surface;
    }
    #delete-dialog Label {
        width: 100%;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    #delete-dialog Button {
        margin: 0 1;
    }
    #delete-dialog Input {
        margin-bottom: 1;
    }
    """

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task_data = task

    def compose(self) -> ComposeResult:
        with Vertical(id="delete-dialog"):
            yield Label(f"Delete: {self.task_data.get('title', '')}")
            with Horizontal():
                yield Button("Move to Trash", variant="warning", id="btn-trash")
                yield Button("Permanently Delete", variant="error", id="btn-perm")
            yield Input(
                placeholder="Type task title to confirm",
                id="confirm-title",
            )
            yield Button(
                "Confirm Permanent Delete",
                variant="error",
                id="btn-confirm-perm",
                disabled=True,
            )
            with Horizontal():
                yield Button("Cancel", variant="default", id="btn-cancel")

    def on_mount(self) -> None:
        self.query_one("#confirm-title").display = False
        self.query_one("#btn-confirm-perm").display = False

    @on(Button.Pressed, "#btn-trash")
    def on_trash(self) -> None:
        self.dismiss("trash")

    @on(Button.Pressed, "#btn-perm")
    def on_perm(self) -> None:
        self.query_one("#confirm-title").display = True
        self.query_one("#btn-confirm-perm").display = True
        self.query_one("#confirm-title").focus()

    @on(Input.Changed, "#confirm-title")
    def on_confirm_changed(self, event: Input.Changed) -> None:
        matches = event.value.strip() == self.task_data.get("title", "")
        self.query_one("#btn-confirm-perm").disabled = not matches

    @on(Button.Pressed, "#btn-confirm-perm")
    def on_confirm_perm(self) -> None:
        self.dismiss("permanent")

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel_pressed(self) -> None:
        self.dismiss(None)

    def action_cancel(self) -> None:
        self.dismiss(None)


# --- tui.py: TrashScreen ---
class TrashItem(ListItem):
    """A row in the trash list showing title and trashed date."""

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task_data = task

    def compose(self) -> ComposeResult:
        title = self.task_data.get("title", "")
        trashed_at = self.task_data.get("trashed_at", "")
        yield Label(f"  {title}  [dim](trashed {trashed_at})[/]")


class EmptyTrashModal(ModalScreen[bool]):
    """Confirmation modal for emptying trash. Type EMPTY to confirm."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Vertical(id="empty-trash-dialog"):
            yield Label("Empty Trash — this cannot be undone")
            yield Input(placeholder='Type "EMPTY" to confirm', id="confirm-empty")
            yield Button("Confirm", variant="error", id="btn-confirm", disabled=True)
            yield Button("Cancel", variant="default", id="btn-cancel-empty")

    @on(Input.Changed, "#confirm-empty")
    def on_changed(self, event: Input.Changed) -> None:
        self.query_one("#btn-confirm").disabled = event.value.strip() != "EMPTY"

    @on(Button.Pressed, "#btn-confirm")
    def on_confirm(self) -> None:
        self.dismiss(True)

    @on(Button.Pressed, "#btn-cancel-empty")
    def on_cancel_pressed(self) -> None:
        self.dismiss(False)

    def action_cancel(self) -> None:
        self.dismiss(False)


class TrashScreen(Screen):
    """Screen showing trashed tasks with restore and empty options."""

    BINDINGS = [
        ("r", "restore", "Restore"),
        ("e", "empty_trash", "Empty trash"),
        ("escape", "back", "Back"),
        ("q", "back", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        yield ListView(id="trash-list")
        with Middle(id="trash-empty-state"):
            with Center():
                yield Static("[dim]Trash is empty.[/]")
        yield Footer()

    def on_mount(self) -> None:
        self._load_trash()

    @work
    async def _load_trash(self) -> None:
        from crew.config import load_tasks
        all_tasks = load_tasks(include_trashed=True)
        trashed = [t for t in all_tasks if t.get("status") == "trashed"]
        trash_list = self.query_one("#trash-list", ListView)
        if trashed:
            for task in trashed:
                trash_list.append(TrashItem(task))
            self.query_one("#trash-empty-state").display = False
        else:
            self.query_one("#trash-list").display = False

    def action_restore(self) -> None:
        trash_list = self.query_one("#trash-list", ListView)
        if trash_list.highlighted_child and isinstance(
            trash_list.highlighted_child, TrashItem
        ):
            task = trash_list.highlighted_child.task_data
            self._do_restore(task)

    @work
    async def _do_restore(self, task: Task) -> None:
        from crew.config import restore_task
        result = restore_task(task["id"])
        if result:
            # Remove from trash list
            for item in self.query(TrashItem):
                if item.task_data["id"] == task["id"]:
                    item.remove()
                    break
            self.notify(f"Restored: {result['title']}")
            if not self.query(TrashItem):
                self.query_one("#trash-list").display = False
                self.query_one("#trash-empty-state").display = True

    def action_empty_trash(self) -> None:
        self.app.push_screen(EmptyTrashModal(), callback=self._on_empty_result)

    def _on_empty_result(self, confirmed: bool) -> None:
        if confirmed:
            self._do_empty()

    @work
    async def _do_empty(self) -> None:
        from crew.config import empty_trash
        count = empty_trash()
        for item in self.query(TrashItem):
            item.remove()
        self.query_one("#trash-list").display = False
        self.query_one("#trash-empty-state").display = True
        self.notify(f"Emptied trash: {count} task(s) permanently deleted.")

    def action_back(self) -> None:
        self.app.pop_screen()


# --- tui.py: CrewApp additions ---
# Add to BINDINGS:
#   ("d", "delete_task", "Delete"),
#   ("D", "delete_task_permanent", "Delete (permanent)"),
#   ("t", "view_trash", "Trash"),

# def action_delete_task(self) -> None:
#     task_list = self.query_one("#task-list", ListView)
#     if not task_list.highlighted_child or not isinstance(
#         task_list.highlighted_child, TaskItem
#     ):
#         return
#     task = task_list.highlighted_child.task_data
#     self.push_screen(DeleteTaskModal(task), callback=self._on_delete_result)

# def action_delete_task_permanent(self) -> None:
#     """Open delete modal pre-set to permanent (D shortcut)."""
#     # Same as above but could pre-reveal the confirm input
#     self.action_delete_task()  # simplified: same modal, user clicks permanent

# def _on_delete_result(self, result: str | None) -> None:
#     if result is None:
#         return
#     task_list = self.query_one("#task-list", ListView)
#     task_item = task_list.highlighted_child
#     if not isinstance(task_item, TaskItem):
#         return
#     task = task_item.task_data
#     if result == "trash":
#         self._do_trash(task, task_item)
#     elif result == "permanent":
#         self._do_permanent_delete(task, task_item)

# @work
# async def _do_trash(self, task: Task, item: TaskItem) -> None:
#     from crew.config import trash_task
#     trash_task(task["id"])
#     item.remove()
#     if not self.query(TaskItem):
#         self.query_one("#task-list").display = False
#         self.query_one("#empty-state").display = True

# @work
# async def _do_permanent_delete(self, task: Task, item: TaskItem) -> None:
#     from crew.config import permanently_delete_task
#     permanently_delete_task(task["id"])
#     item.remove()
#     if not self.query(TaskItem):
#         self.query_one("#task-list").display = False
#         self.query_one("#empty-state").display = True

# def action_view_trash(self) -> None:
#     self.push_screen(TrashScreen())


# --- cli.py additions ---
@main.command()
@click.argument("task_id")
@click.option("--permanent", is_flag=True, help="Permanently delete.")
@click.option("--confirm-title", default=None, help="Title confirmation for permanent.")
def delete(task_id, permanent, confirm_title):
    """Delete a task (moves to trash by default)."""
    from crew.config import (
        load_tasks,
        permanently_delete_task,
        trash_task,
    )

    if permanent:
        tasks = load_tasks(include_trashed=True)
        task = next((t for t in tasks if t["id"] == task_id), None)
        if task is None:
            click.echo(f"Task {task_id} not found.", err=True)
            raise SystemExit(1)
        if confirm_title != task["title"]:
            click.echo("Title does not match. Use --confirm-title.", err=True)
            raise SystemExit(1)
        permanently_delete_task(task_id)
        click.echo(f"Permanently deleted: {task['title']} [{task_id}]")
    else:
        result = trash_task(task_id)
        if result is None:
            click.echo(f"Task {task_id} not found.", err=True)
            raise SystemExit(1)
        click.echo(f"Trashed: {result['title']} [{task_id}]")


@main.group()
def trash():
    """Manage trashed tasks."""


@trash.command("list")
def trash_list():
    """List trashed tasks."""
    from crew.config import load_tasks

    trashed = [
        t for t in load_tasks(include_trashed=True)
        if t.get("status") == "trashed"
    ]
    if not trashed:
        click.echo("Trash is empty.")
        return
    for t in trashed:
        click.echo(
            f"  {t['id']}  {t.get('title', '')}  "
            f"(trashed {t.get('trashed_at', '')})"
        )


@trash.command()
@click.argument("task_id")
def restore(task_id):
    """Restore a task from trash."""
    from crew.config import restore_task

    result = restore_task(task_id)
    if result is None:
        click.echo(f"Task {task_id} not found in trash.", err=True)
        raise SystemExit(1)
    click.echo(f"Restored: {result['title']} [{task_id}]")


@trash.command()
@click.option("--confirm", is_flag=True, required=True, help="Confirm empty.")
def empty(confirm):
    """Permanently delete all trashed tasks."""
    from crew.config import empty_trash

    count = empty_trash()
    click.echo(f"Emptied trash: {count} task(s) permanently deleted.")
```

## Edge Cases & Error Handling

### Delete with no task selected
- **Scenario**: User presses `d` when no task is highlighted in the list
- **Behavior**: No modal opens; action is silently ignored
- **Test**: Press `d` with empty list, assert no modal pushed

### Delete last task (empty state transition)
- **Scenario**: User deletes the only remaining task
- **Behavior**: `TaskItem` removed from `ListView`, `#task-list` hidden, `#empty-state` shown
- **Test**: Start with one task, trash it, assert empty state visible

### Permanent delete with wrong title
- **Scenario**: User types a title that doesn't match in the confirmation input
- **Behavior**: "Confirm Permanent Delete" button stays disabled
- **Test**: Open modal, click permanent, type wrong title, assert button disabled

### Trash a task that was already deleted on disk
- **Scenario**: Task exists in TUI but was removed from `tasks.json` externally
- **Behavior**: `trash_task()` returns `None`; TUI shows notification "Task not found" and still removes the `TaskItem` from the list
- **Test**: Call `trash_task()` with nonexistent ID, assert returns `None`

### Trash an already-trashed task
- **Scenario**: `trash_task()` called on a task with `status: "trashed"`
- **Behavior**: Returns `None` — task is already trashed, no double-trash
- **Test**: Trash a task, call `trash_task()` again with same ID, assert returns `None`

### Restore preserves previous status
- **Scenario**: A "done" task is trashed then restored
- **Behavior**: Task returns to `status: "done"` (from `previous_status`), not defaulting to "todo"
- **Test**: Create done task, trash it, restore it, assert status is "done"

### Restore task with missing previous_status
- **Scenario**: A trashed task dict lacks `previous_status` (e.g., manually edited)
- **Behavior**: Defaults to `"todo"` via `task.pop("previous_status", "todo")`
- **Test**: Trash a task, remove `previous_status` key, restore, assert status is "todo"

### Empty trash when already empty
- **Scenario**: User empties trash with no trashed tasks
- **Behavior**: Returns count 0, no error
- **Test**: Call `empty_trash()` with no trashed tasks, assert returns 0

### CLI delete with nonexistent ID
- **Scenario**: `crew delete xyz` where xyz doesn't exist
- **Behavior**: Error message "Task xyz not found." with exit code 1
- **Test**: Invoke CLI delete with bad ID, assert error output and exit code

### CLI permanent delete without --confirm-title
- **Scenario**: `crew delete abc --permanent` without providing title
- **Behavior**: Error "Title does not match. Use --confirm-title." with exit code 1
- **Test**: Invoke CLI with --permanent but no --confirm-title, assert error

### Trash view with no trashed tasks
- **Scenario**: User presses `t` to view trash but no tasks are trashed
- **Behavior**: TrashScreen shows "Trash is empty."
- **Test**: Open TrashScreen with no trashed tasks, assert empty message shown

### Restore from trash view refreshes main list
- **Scenario**: User restores a task while in TrashScreen
- **Behavior**: Task removed from trash ListView. On returning to main screen, task list is refreshed to include the restored task.
- **Test**: Restore task, pop TrashScreen, assert task appears in main list

### D shortcut (uppercase) for permanent delete
- **Scenario**: User presses `D` (Shift+D) on a selected task
- **Behavior**: Delete modal opens (same as `d`). User still needs to click "Permanently Delete" and confirm. The `D` shortcut is a convenience — the modal is the safety gate.
- **Test**: Press `D`, assert DeleteTaskModal opens

## Acceptance Criteria

### AC-1: Trash a task via TUI
- **Given** a task is selected in the task list
- **When** the user presses `d` and clicks "Move to Trash"
- **Then** the task is removed from the list, its status set to `"trashed"` with `previous_status` and `trashed_at` saved in `tasks.json`

### AC-2: Permanently delete via TUI with confirmation
- **Given** a task is selected in the task list
- **When** the user presses `d`, clicks "Permanently Delete", and types the exact task title
- **Then** the task is removed from the list and deleted from `tasks.json` entirely

### AC-3: Permanent delete button disabled until title matches
- **Given** the delete modal is open with permanent delete selected
- **When** the confirm input text does not match the task title
- **Then** the "Confirm Permanent Delete" button is disabled

### AC-4: Empty state after last task deleted
- **Given** only one task exists
- **When** the user trashes or permanently deletes it
- **Then** the empty state message is shown

### AC-5: View trashed tasks in TUI
- **Given** trashed tasks exist in `tasks.json`
- **When** the user presses `t`
- **Then** a `TrashScreen` shows all trashed tasks with titles and trashed dates

### AC-6: Restore task from trash via TUI
- **Given** the trash screen is open with trashed tasks
- **When** the user selects a task and presses `r`
- **Then** the task's status is restored to `previous_status` (or "todo" if missing), `trashed_at` and `previous_status` are removed

### AC-7: Empty trash via TUI with confirmation
- **Given** the trash screen is open with trashed tasks
- **When** the user presses `e` and types "EMPTY" to confirm
- **Then** all trashed tasks are permanently removed from `tasks.json`

### AC-8: CLI delete (trash by default)
- **Given** a task exists with a known ID
- **When** the user runs `crew delete <ID>`
- **Then** the task is trashed and a confirmation is echoed

### AC-9: CLI permanent delete with title confirmation
- **Given** a task exists with title "Fix the bug" and ID abc123
- **When** the user runs `crew delete abc123 --permanent --confirm-title "Fix the bug"`
- **Then** the task is permanently removed from `tasks.json`

### AC-10: CLI trash list
- **Given** trashed tasks exist in `tasks.json`
- **When** the user runs `crew trash list`
- **Then** each trashed task is listed with ID, title, and trashed_at date

### AC-11: CLI trash restore
- **Given** a trashed task exists with a known ID
- **When** the user runs `crew trash restore <ID>`
- **Then** the task is restored to its previous status

### AC-12: CLI trash empty
- **Given** trashed tasks exist
- **When** the user runs `crew trash empty --confirm`
- **Then** all trashed tasks are removed and a count is echoed

### AC-13: CLI error handling
- **Given** a nonexistent task ID
- **When** the user runs `crew delete <ID>` or `crew trash restore <ID>`
- **Then** an error message is shown with exit code 1

### AC-14: load_tasks filters trashed by default
- **Given** tasks.json contains both active and trashed tasks
- **When** `load_tasks()` is called without arguments
- **Then** only active tasks are returned (trashed filtered out)

### AC-15: load_tasks include_trashed parameter
- **Given** tasks.json contains both active and trashed tasks
- **When** `load_tasks(include_trashed=True)` is called
- **Then** all tasks are returned including trashed

### AC-16: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code in `config.py`, `tui.py`, and `cli.py` is 100%

## Technical Notes

- **Affected files**: `src/crew/config.py` (update `load_tasks()`, add `_write_tasks_raw`, `trash_task`, `restore_task`, `permanently_delete_task`, `empty_trash`), `src/crew/tui.py` (add `DeleteTaskModal`, `EmptyTrashModal`, `TrashScreen`, `TrashItem`, keybindings, handlers), `src/crew/cli.py` (add `delete` command, `trash` group with `list`/`restore`/`empty` subcommands)
- **No new files on disk**: trash lives in `tasks.json` as `status: "trashed"`
- **New test file**: `tests/test_delete.py` — covers config trash/delete functions, TUI delete modal, TUI trash screen, CLI commands
- **Patterns to follow**: `@work` for persistence, `ModalScreen` for delete/empty confirmation, `Screen` for trash view, `@on(Button.Pressed, "#id")` for button handlers, deferred imports in CLI/workers
- **CSS additions**: Styles for `#delete-dialog`, `EmptyTrashModal`, `TrashScreen`
- **Data model**: No changes to `Task` TypedDict definition. `previous_status`, `trashed_at` are ad-hoc dict keys — consistent with `total=False` pattern.
- **Keybinding note**: `"D"` (uppercase char) for permanent delete shortcut — matches Textual's key mapping convention proven in the Add Task feature (`"A"` for modal add).

## Dependencies

- `src/crew/config.py` — `load_tasks()`, `save_tasks()`, `get_tasks_path()`, `ensure_dirs()` (already implemented)
- `src/crew/tui.py` — `TaskItem`, `CrewApp`, `ListView`, `AddTaskModal` pattern (already implemented)
- `src/crew/models.py` — `Task` TypedDict (already implemented, no changes needed)
- Python stdlib: `datetime` (for `trashed_at` timestamp)

## Open Questions

- **Trash retention policy**: Should trash auto-expire after N days? (Deferred — not in v1)
- **Bulk operations**: Should multi-select delete be supported? (Deferred — separate feature)
- **Archive/hide status**: User expressed interest in a third status beyond trash. (Deferred — separate feature)
- **`D` shortcut behavior**: Current spec opens the same modal as `d`. Could alternatively pre-reveal the permanent confirm input. Deferred to implementation — try the simpler approach first.
