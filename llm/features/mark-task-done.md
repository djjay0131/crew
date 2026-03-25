# Feature: Mark Task Done

**Status:** SPECIFIED
**Date:** 2026-03-25
**Author:** Feature Architect (AI-assisted)

## Problem

Users can create tasks but have no quick way to mark them complete. The most frequent action in any task manager — finishing a task — requires either manual JSON editing or waiting for the full edit feature. A single-keypress toggle is needed for the TUI, plus a CLI command for scriptable workflows.

## Goals

- Single keypress (`x`) toggles a task between "todo" and "done" in the TUI
- Glyph and color update instantly without rebuilding the list
- CLI command `crew done <ID>` toggles status from the shell
- Shared `toggle_status()` pure function in `models.py` used by both paths
- Persistence via existing read-merge-write `save_tasks()`
- 100% test coverage on new code

## Non-Goals

- Confirmation dialog before toggling (reversible action, low risk)
- Bulk toggle (mark multiple tasks done at once)
- Archiving or hiding completed tasks
- Sorting done tasks to the bottom
- Undo beyond re-toggling

## User Stories

- As a developer, I want to press `x` on a highlighted task to mark it done, so I can track progress without leaving my flow.
- As a developer, I want to press `x` on a completed task to reopen it, so I can correct mistakes.
- As a developer, I want to run `crew done <ID>` from my shell, so I can mark tasks complete in scripts or aliases.

## Design Approach

### Toggle Helper (`src/crew/models.py`)

Add `toggle_status(task)` — a pure function that returns a new `Task` dict with the status flipped. If current status is `"done"`, it becomes `"todo"`; otherwise it becomes `"done"`. All other fields are preserved.

### TUI Toggle (`src/crew/tui.py`)

Keybinding `x` → `action_toggle_done()`:
1. Get the highlighted `TaskItem` via `_get_selected_task_item()` (reuse helper from edit-task spec, or implement here)
2. Call `toggle_status(task_item.task_data)` to get the toggled task
3. Update `task_item.task_data` with the toggled task
4. Re-render the `Label` inside the `TaskItem` to reflect new glyph and color
5. Fire a `@work` async worker to persist to disk via `save_tasks()`

The glyph changes immediately (optimistic update). Disk write happens asynchronously. If the disk write fails, the UI reverts to the original state and shows an error notification.

### Error Handling: Revert on Save Failure

The `_persist_toggle()` worker wraps the save in a try/except. On failure:
1. Revert `task_item.task_data` to the pre-toggle state
2. Call `task_item.refresh_label()` to re-render the original glyph
3. Show `self.notify("Failed to save", severity="error")`

This ensures the UI never lies about the persisted state.

### `TaskItem.refresh_label()` (`src/crew/tui.py`)

Add a `refresh_label()` method to `TaskItem` that re-renders the `Label` based on `self.task_data`. This encapsulates the glyph/color/badge rendering logic in one place, used by both `compose()` (initial render) and `action_toggle_done()` (update after toggle). Eliminates duplication between compose and toggle code paths.

### Helper: `_get_selected_task_item()` (`src/crew/tui.py`)

Returns the currently highlighted `TaskItem`, or `None` if nothing is selected or the highlighted item is not a `TaskItem` (e.g., an `InlineAddRow`). Guards against toggling during splash or on non-task rows.

### CLI Toggle (`src/crew/cli.py`)

```
crew done TASK_ID
```

Loads tasks, finds by ID, calls `toggle_status()`, saves, echoes confirmation with the new status. Exit code 1 if ID not found.

### Keybinding Choice

`x` was chosen because:
- Mnemonic: "x marks the spot" / checkbox
- Not adjacent to `q` (quit) or `d` (future delete candidate)
- Consistent with other TUI tools (e.g., taskwarrior uses `done`, but `x` is faster)
- User testing checklist item: verify no accidental triggers from similar keystrokes

### Data Flow

```
TUI path:
  User highlights task, presses `x`
  → action_toggle_done()
  → toggle_status(task_data) → new Task dict
  → update TaskItem.task_data and Label (immediate)
  → @work _persist_toggle(task) → save_tasks() (async)

CLI path:
  crew done abc123
  → load_tasks() → find by ID
  → toggle_status(target)
  → replace in list → save_tasks()
  → echo "Marked done: Fix the bug [abc123]"
```

## Sample Implementation

```python
# --- models.py addition ---
def toggle_status(task: Task) -> Task:
    """Return a copy of task with status toggled between todo and done."""
    updated = dict(task)
    updated["status"] = "done" if task.get("status") != "done" else "todo"
    return Task(**updated)


# --- tui.py: TaskItem addition ---
class TaskItem(ListItem):
    # ... existing code ...

    def refresh_label(self) -> None:
        """Re-render the label from current task_data."""
        glyph = status_glyph(self.task_data)
        glyph_color = "#888888" if self.task_data.get("status") == "done" else "#e8a838"
        badge = ""
        if p := self.task_data.get("priority"):
            color = self.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = self.task_data.get("title", "")
        self.query_one(Label).update(
            f"  [{glyph_color}]{glyph}[/]  {title}{badge}"
        )


# --- tui.py: CrewApp additions ---
# BINDINGS += [("x", "toggle_done", "Done")]

def _get_selected_task_item(self) -> TaskItem | None:
    """Return the currently highlighted TaskItem, or None."""
    if self.query_one("#splash-container").display:
        return None
    task_list = self.query_one("#task-list", ListView)
    if task_list.index is None:
        return None
    highlighted = task_list.highlighted_child
    if isinstance(highlighted, TaskItem):
        return highlighted
    return None

def action_toggle_done(self) -> None:
    """Toggle the selected task's status between todo and done."""
    task_item = self._get_selected_task_item()
    if task_item is None:
        return
    original = task_item.task_data
    toggled = toggle_status(original)
    task_item.task_data = toggled
    task_item.refresh_label()
    self._persist_toggle(task_item, original)

@work
async def _persist_toggle(self, task_item: TaskItem, original: Task) -> None:
    """Save the toggled task to disk. Revert UI on failure."""
    from crew.config import load_tasks, save_tasks
    try:
        task = task_item.task_data
        tasks = load_tasks()
        tasks = [task if t["id"] == task["id"] else t for t in tasks]
        save_tasks(tasks)
    except Exception:
        # Revert optimistic update
        task_item.task_data = original
        task_item.refresh_label()
        self.notify("Failed to save", severity="error")


# --- cli.py addition ---
@main.command()
@click.argument("task_id")
def done(task_id: str) -> None:
    """Toggle a task's status between todo and done."""
    from crew.config import load_tasks, save_tasks
    from crew.models import toggle_status

    tasks = load_tasks()
    target = next((t for t in tasks if t["id"] == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'", err=True)
        raise SystemExit(1)
    toggled = toggle_status(target)
    tasks = [toggled if t["id"] == task_id else t for t in tasks]
    save_tasks(tasks)
    label = "done" if toggled["status"] == "done" else "todo"
    click.echo(f"Marked {label}: {toggled['title']} [{task_id}]")
```

## Edge Cases & Error Handling

### Toggle during splash
- **Scenario**: User presses `x` while splash is visible
- **Behavior**: Ignored — `_get_selected_task_item()` returns None when splash is displayed
- **Test**: Press `x` during splash, assert no state change

### Toggle with no tasks
- **Scenario**: User presses `x` when task list is empty
- **Behavior**: Ignored — no highlighted item, `_get_selected_task_item()` returns None
- **Test**: Press `x` with empty list, assert no error

### Toggle on InlineAddRow
- **Scenario**: User presses `x` while an InlineAddRow is highlighted
- **Behavior**: Ignored — highlighted child is not a `TaskItem`
- **Test**: Open inline add, press `x`, assert no toggle

### CLI with nonexistent ID
- **Scenario**: `crew done nonexistent`
- **Behavior**: Error message to stderr, exit code 1
- **Test**: Invoke CLI with bad ID, assert exit code 1 and error message

### Double toggle (round-trip)
- **Scenario**: User presses `x` twice on the same task
- **Behavior**: Status goes todo → done → todo. Glyph updates each time. Both states persist.
- **Test**: Toggle twice, assert final status matches original

### Task with no status field
- **Scenario**: Legacy task dict missing `status` key
- **Behavior**: `toggle_status()` treats missing/non-"done" as "todo", toggles to "done"
- **Test**: Pass task without status, assert result has `status: "done"`

### Disk write failure
- **Scenario**: `save_tasks()` raises an exception (permission error, disk full)
- **Behavior**: UI reverts to the pre-toggle state (original glyph/color), error notification shown
- **Test**: Mock `save_tasks` to raise `OSError`, toggle, assert task_data reverted and notification shown

### Concurrent toggle and edit
- **Scenario**: User toggles a task while an inline edit is active on another task
- **Behavior**: Both operations are independent — toggle saves immediately, edit saves on submit. Read-merge-write prevents data loss.
- **Test**: Deferred to integration testing

## Acceptance Criteria

### AC-1: TUI toggle todo → done
- **Given** a task with status "todo" is highlighted
- **When** the user presses `x`
- **Then** the glyph changes from ○ to ✓, color changes to #888888, and the change persists to `tasks.json`

### AC-2: TUI toggle done → todo
- **Given** a task with status "done" is highlighted
- **When** the user presses `x`
- **Then** the glyph changes from ✓ to ○, color changes to #e8a838, and the change persists to `tasks.json`

### AC-3: Immediate visual feedback
- **Given** a task is highlighted
- **When** the user presses `x`
- **Then** the glyph and color update immediately (optimistic update before disk write)

### AC-4: Toggle preserves all other fields
- **Given** a task with priority, tags, notes, and due date
- **When** the user presses `x`
- **Then** only the status field changes; all other fields remain identical in `tasks.json`

### AC-5: CLI toggle
- **Given** a task with ID "abc123" and status "todo"
- **When** the user runs `crew done abc123`
- **Then** the task status becomes "done" in `tasks.json` and the CLI echoes "Marked done: <title> [abc123]"

### AC-6: CLI toggle reverse
- **Given** a task with ID "abc123" and status "done"
- **When** the user runs `crew done abc123`
- **Then** the task status becomes "todo" and the CLI echoes "Marked todo: <title> [abc123]"

### AC-7: CLI nonexistent ID
- **Given** no task with ID "nonexistent" exists
- **When** the user runs `crew done nonexistent`
- **Then** exit code is 1 and an error message is printed to stderr

### AC-8: No toggle during splash
- **Given** the splash screen is visible
- **When** the user presses `x`
- **Then** nothing happens

### AC-9: No toggle on empty list
- **Given** no tasks exist
- **When** the user presses `x`
- **Then** nothing happens

### AC-10: Keybinding safety
- **Given** the keybinding map
- **When** reviewed for adjacency conflicts
- **Then** `x` is not adjacent to destructive keys (verified via user testing checklist)

### AC-12: Revert on save failure
- **Given** a task is highlighted and `save_tasks()` will fail
- **When** the user presses `x`
- **Then** the glyph updates momentarily, then reverts to the original state, and an error notification is shown

### AC-13: Test coverage
- **Given** the feature is implemented
- **When** `uv run pytest --cov` is run
- **Then** coverage on new code in `models.py`, `tui.py`, and `cli.py` is 100%

## User Testing Checklist

- [ ] Press `x` — does the glyph toggle feel instant?
- [ ] Press `x` twice — does it round-trip correctly?
- [ ] Try pressing keys near `x` (`z`, `c`, `s`) — any accidental triggers?
- [ ] Is `x` discoverable in the Footer keybinding hints?
- [ ] Run `crew done <ID>` — is the output clear about what happened?
- [ ] Relaunch `crew tui` after toggling — does the status persist?

## Technical Notes

- **Affected files**: `src/crew/models.py` (add `toggle_status`), `src/crew/tui.py` (add `TaskItem.refresh_label()`, `_get_selected_task_item`, `action_toggle_done`, `_persist_toggle` with revert-on-error, keybinding), `src/crew/cli.py` (add `done` command)
- **New tests**: `tests/test_models.py` (toggle_status unit tests), `tests/test_cli.py` (CLI done command), `tests/test_tui.py` (TUI toggle via Pilot)
- **Pattern to follow**: `@work` for async persistence, optimistic UI update, `_get_selected_task_item()` guard
- **Shared with edit-task**: `_get_selected_task_item()` helper — implement here first, reused by edit-task later
- **No data model changes**: Uses existing `status` field on `Task` TypedDict

## Dependencies

- `src/crew/models.py` — `Task` TypedDict, `status_glyph()` (already implemented)
- `src/crew/config.py` — `load_tasks()`, `save_tasks()` read-merge-write (already implemented)
- `src/crew/tui.py` — `TaskItem`, `CrewApp`, `ListView` (already implemented)

## Open Questions

- **Command name**: `crew done` implies one-way. Since it toggles, should it be `crew toggle <ID>` instead? (Current decision: `crew done` — simpler, and the echo clarifies the new state.)
