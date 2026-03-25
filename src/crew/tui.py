"""Textual TUI for crew — interactive task management."""

import time

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Center, Horizontal, Middle, Vertical
from textual.events import Click
from textual.message import Message
from textual.screen import ModalScreen, Screen
from textual.widgets import (
    Button,
    Footer,
    Header,
    Input,
    Label,
    ListItem,
    ListView,
    Select,
    Static,
)

from crew.models import (
    VALID_PRIORITIES,
    VALID_STATUSES,
    Task,
    create_task,
    status_glyph,
    toggle_status,
    update_task,
)

SPLASH = """
[bold #e8a838]     ██████╗ ██████╗  ███████╗ ██╗    ██╗[/]
[bold #e8a838]    ██╔════╝ ██╔══██╗ ██╔════╝ ██║    ██║[/]
[bold #e8a838]    ██║      ██████╔╝ █████╗   ██║ █╗ ██║[/]
[bold #e8a838]    ██║      ██╔══██╗ ██╔══╝   ██║███╗██║[/]
[bold #e8a838]    ╚██████╗ ██║  ██║ ███████╗ ╚███╔███╔╝[/]
[bold #e8a838]     ╚═════╝ ╚═╝  ╚═╝ ╚══════╝  ╚══╝╚══╝[/]
[#aaaaaa]              ⚓  ⚓  ⚓[/]

[dim #888888]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/]
[#aaaaaa]      task management · ai-powered agents[/]
"""

DOUBLE_CLICK_MS = 500


class SplashScreen(Static):
    """Animated splash screen shown on startup."""

    DEFAULT_CSS = """
    SplashScreen {
        width: auto;
        height: auto;
        text-align: center;
    }
    """


class TaskItem(ListItem):
    """A single row in the task list."""

    PRIORITY_COLORS = {"high": "red", "medium": "yellow", "low": "dim"}

    class DoubleClicked(Message):
        """Posted when a task item is double-clicked."""

        def __init__(self, task: Task) -> None:
            super().__init__()
            self.task = task

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task_data = task
        self._last_click: float = 0.0

    def compose(self) -> ComposeResult:
        """Render the task row with glyph, title, and optional priority badge."""
        glyph = status_glyph(self.task_data)
        glyph_color = (
            "#888888" if self.task_data.get("status") == "done" else "#e8a838"
        )
        badge = ""
        if p := self.task_data.get("priority"):
            color = self.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = self.task_data.get("title", "")
        yield Label(f"  [{glyph_color}]{glyph}[/]  {title}{badge}")

    def refresh_label(self) -> None:
        """Re-render the label from current task_data."""
        glyph = status_glyph(self.task_data)
        glyph_color = (
            "#888888" if self.task_data.get("status") == "done" else "#e8a838"
        )
        badge = ""
        if p := self.task_data.get("priority"):
            color = self.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        title = self.task_data.get("title", "")
        self.query_one(Label).update(
            f"  [{glyph_color}]{glyph}[/]  {title}{badge}"
        )

    @on(Click)
    def on_click(self) -> None:
        """Track clicks for double-click detection."""
        now = time.monotonic()
        if (now - self._last_click) * 1000 < DOUBLE_CLICK_MS:
            self.post_message(self.DoubleClicked(self.task_data))
            self._last_click = 0.0
        else:
            self._last_click = now


# --- Base inline row ---


class BaseInlineRow(ListItem):
    """Base class for inline add/edit rows with Tab trapping and Esc."""

    can_focus = True

    BINDINGS = [
        ("escape", "cancel", "Cancel"),
        ("tab", "next_field", "Next field"),
        ("shift+tab", "prev_field", "Prev field"),
    ]

    DEFAULT_CSS = """
    BaseInlineRow, InlineAddRow, InlineEditRow {
        height: auto;
        padding: 0 1;
    }
    BaseInlineRow Horizontal,
    InlineAddRow Horizontal,
    InlineEditRow Horizontal {
        height: auto;
    }
    BaseInlineRow Select,
    InlineAddRow Select,
    InlineEditRow Select {
        width: 12;
    }
    BaseInlineRow .inline-title,
    InlineAddRow .inline-title,
    InlineEditRow .inline-title {
        width: 1fr;
    }
    BaseInlineRow .inline-due,
    InlineAddRow .inline-due,
    InlineEditRow .inline-due {
        width: 16;
    }
    """

    def _focusable_children(self) -> list:
        """Return ordered list of focusable children within this row."""
        return list(self.query("Select, Input"))

    def action_next_field(self) -> None:
        """Cycle focus to the next field within the inline row."""
        children = self._focusable_children()
        focused = self.app.focused
        for i, child in enumerate(children):
            if child is focused:
                children[(i + 1) % len(children)].focus()
                return
        children[0].focus()

    def action_prev_field(self) -> None:
        """Cycle focus to the previous field within the inline row."""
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
        raise NotImplementedError  # pragma: no cover — abstract

    def _submit(self) -> None:
        """Subclass hook for submit behavior."""
        raise NotImplementedError  # pragma: no cover — abstract

    @on(Input.Submitted)
    def on_input_submitted(self) -> None:
        self._submit()


# --- Inline add ---


class InlineAddRow(BaseInlineRow):
    """Temporary row for quick task creation."""

    class TaskAdded(Message):
        """Posted when the user submits a valid inline task."""

        def __init__(self, task: Task) -> None:
            super().__init__()
            self.task = task

    class Cancelled(Message):
        """Posted when the user cancels inline add."""

    def compose(self) -> ComposeResult:
        with Horizontal():
            yield Select(
                [(s, s) for s in VALID_STATUSES],
                value="todo",
                id="inline-status",
            )
            yield Input(
                placeholder="Task title", id="inline-title", classes="inline-title"
            )
            yield Input(
                placeholder="Due (YYYY-MM-DD)",
                id="inline-due",
                classes="inline-due",
            )

    def on_mount(self) -> None:
        self.query_one("#inline-title").focus()

    def _submit(self) -> None:
        title = self.query_one("#inline-title", Input).value.strip()
        if not title:
            return
        status = self.query_one("#inline-status", Select).value
        due_raw = self.query_one("#inline-due", Input).value.strip()
        task = create_task(
            title=title,
            status=status if isinstance(status, str) else "todo",
            due_date=due_raw or None,
        )
        self.post_message(self.TaskAdded(task))

    def _on_cancel(self) -> None:
        self.post_message(self.Cancelled())


# --- Inline edit ---


class InlineEditRow(BaseInlineRow):
    """Replaces a TaskItem for inline editing of visible fields."""

    class TaskEdited(Message):
        """Posted when the user submits edited fields."""

        def __init__(self, task: Task) -> None:
            super().__init__()
            self.task = task

    class Cancelled(Message):
        """Posted when the user cancels inline edit."""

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
            yield Input(
                value=self.original.get("title", ""),
                id="edit-title",
                classes="inline-title",
            )
            yield Input(
                value=self.original.get("due_date", "") or "",
                id="edit-due",
                classes="inline-due",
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


# --- Task form modal (add + edit) ---


class TaskFormModal(ModalScreen[Task | None]):
    """Modal dialog for adding or editing a task."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    DEFAULT_CSS = """
    TaskFormModal {
        align: center middle;
    }
    #task-form-dialog {
        width: 60;
        max-width: 80%;
        height: auto;
        padding: 1 2;
        border: thick $accent;
        background: $surface;
    }
    #task-form-dialog Label {
        width: 100%;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    #task-form-dialog Input {
        margin-bottom: 1;
    }
    #task-form-dialog Select {
        margin-bottom: 1;
    }
    #task-form-dialog Horizontal {
        height: auto;
        align: center middle;
    }
    #task-form-dialog Button {
        margin: 0 1;
    }
    """

    def __init__(self, task: Task | None = None) -> None:
        super().__init__()
        self.original = task

    @property
    def is_edit_mode(self) -> bool:
        return self.original is not None

    def compose(self) -> ComposeResult:
        t = self.original or {}
        mode_label = "Edit Task" if self.is_edit_mode else "Add Task"
        btn_label = "Save" if self.is_edit_mode else "Add"
        with Vertical(id="task-form-dialog"):
            yield Label(mode_label)
            yield Input(
                value=t.get("title", ""),
                placeholder="Task title (required)",
                id="title-input",
            )
            yield Select(
                [(s, s) for s in VALID_STATUSES],
                value=t.get("status", "todo"),
                id="status-select",
            )
            yield Select(
                [(p, p) for p in VALID_PRIORITIES],
                prompt="Priority (optional)",
                id="priority-select",
            )
            yield Input(
                value=t.get("due_date", "") or "",
                placeholder="Due date (YYYY-MM-DD)",
                id="due-input",
            )
            tags = ", ".join(t.get("tags", []))
            yield Input(
                value=tags,
                placeholder="Tags (comma-separated)",
                id="tags-input",
            )
            yield Input(
                value=t.get("notes", ""),
                placeholder="Notes",
                id="notes-input",
            )
            with Horizontal():
                yield Button(btn_label, variant="primary", id="btn-submit")
                yield Button("Cancel", variant="default", id="btn-cancel")

    def on_mount(self) -> None:
        if self.original:
            priority = self.original.get("priority")
            if priority and priority in VALID_PRIORITIES:
                self.query_one("#priority-select", Select).value = priority

    def action_cancel(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#btn-cancel")
    def on_cancel_pressed(self) -> None:
        self.dismiss(None)

    @on(Button.Pressed, "#btn-submit")
    def on_submit_pressed(self) -> None:
        title = self.query_one("#title-input", Input).value.strip()
        if not title:
            self.notify("Title is required", severity="error")
            return
        status_val = self.query_one("#status-select", Select).value
        priority_val = self.query_one("#priority-select", Select).value
        tags_raw = self.query_one("#tags-input", Input).value
        parsed_tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
        due = self.query_one("#due-input", Input).value.strip() or None
        notes = self.query_one("#notes-input", Input).value
        status = status_val if isinstance(status_val, str) else "todo"
        priority = priority_val if isinstance(priority_val, str) else None

        if self.is_edit_mode:
            task = update_task(
                self.original,
                title=title,
                status=status,
                priority=priority,
                due_date=due,
                tags=parsed_tags,
                notes=notes,
            )
        else:
            task = create_task(
                title=title,
                status=status,
                priority=priority,
                due_date=due,
                tags=parsed_tags,
                notes=notes,
            )
        self.dismiss(task)


# --- Delete task ---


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
    #delete-dialog Horizontal {
        height: auto;
        align: center middle;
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
                yield Button(
                    "Permanently Delete", variant="error", id="btn-perm"
                )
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


# --- Trash screen ---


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

    DEFAULT_CSS = """
    EmptyTrashModal {
        align: center middle;
    }
    #empty-trash-dialog {
        width: 50;
        max-width: 80%;
        height: auto;
        padding: 1 2;
        border: thick $error;
        background: $surface;
    }
    #empty-trash-dialog Label {
        width: 100%;
        text-align: center;
        text-style: bold;
        margin-bottom: 1;
    }
    #empty-trash-dialog Input {
        margin-bottom: 1;
    }
    #empty-trash-dialog Button {
        margin: 0 1;
    }
    """

    def compose(self) -> ComposeResult:
        with Vertical(id="empty-trash-dialog"):
            yield Label("Empty Trash — this cannot be undone")
            yield Input(
                placeholder='Type "EMPTY" to confirm', id="confirm-empty"
            )
            yield Button(
                "Confirm", variant="error", id="btn-confirm", disabled=True
            )
            yield Button("Cancel", variant="default", id="btn-cancel-empty")

    @on(Input.Changed, "#confirm-empty")
    def on_changed(self, event: Input.Changed) -> None:
        self.query_one("#btn-confirm").disabled = (
            event.value.strip() != "EMPTY"
        )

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

    DEFAULT_CSS = """
    TrashScreen {
        align: center middle;
    }
    #trash-list {
        width: 100%;
        height: 1fr;
    }
    #trash-empty-state {
        width: 100%;
        height: 1fr;
    }
    """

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
            for item in self.query(TrashItem):
                if item.task_data["id"] == task["id"]:
                    await item.remove()
                    break
            self.notify(f"Restored: {result['title']}")
            if not self.query(TrashItem):
                self.query_one("#trash-list").display = False
                self.query_one("#trash-empty-state").display = True

    def action_empty_trash(self) -> None:
        self.app.push_screen(
            EmptyTrashModal(), callback=self._on_empty_result
        )

    def _on_empty_result(self, confirmed: bool) -> None:
        if confirmed:
            self._do_empty()

    @work
    async def _do_empty(self) -> None:
        from crew.config import empty_trash

        count = empty_trash()
        for item in list(self.query(TrashItem)):
            await item.remove()
        self.query_one("#trash-list").display = False
        self.query_one("#trash-empty-state").display = True
        self.notify(f"Emptied trash: {count} task(s) permanently deleted.")

    def action_back(self) -> None:
        self.app.pop_screen()


# --- Main app ---


class CrewApp(App[None]):
    """crew — a TUI task manager with AI-powered agents."""

    TITLE = "crew"
    CSS = """
    Screen {
        align: center middle;
    }

    #splash-container {
        width: 100%;
        height: 100%;
    }

    #task-list {
        display: none;
        width: 100%;
        height: 1fr;
    }

    #empty-state {
        display: none;
        width: 100%;
        height: 1fr;
    }

    #welcome {
        text-align: center;
        color: #888888;
    }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("question_mark", "help", "Help"),
        ("a", "inline_add", "Add"),
        ("A", "modal_add", "Add (full)"),
        ("e", "inline_edit", "Edit"),
        ("E", "modal_edit", "Edit (full)"),
        ("x", "toggle_done", "Done"),
        ("d", "delete_task", "Delete"),
        ("delete", "delete_task", "Delete"),
        ("D", "delete_task_permanent", "Delete (perm)"),
        ("t", "view_trash", "Trash"),
    ]

    def compose(self) -> ComposeResult:
        yield Header()
        with Middle(id="splash-container"):
            with Center():
                yield SplashScreen(SPLASH)
        yield ListView(id="task-list")
        with Middle(id="empty-state"):
            with Center():
                yield Static(
                    "[dim]No tasks yet. Your crew is standing by.[/]",
                    id="welcome",
                )
        yield Footer()

    def on_mount(self) -> None:
        """Load tasks and start the splash timer when the app mounts."""
        self._load_tasks()
        self._dismiss_splash()

    @work
    async def _load_tasks(self) -> None:
        """Load tasks from disk and populate the list."""
        from crew.config import load_tasks

        tasks = load_tasks()
        task_list = self.query_one("#task-list", ListView)
        for task in tasks:
            task_list.append(TaskItem(task))

    @work
    async def _dismiss_splash(self) -> None:
        """Show splash briefly, then transition to task list or empty state."""
        import asyncio

        await asyncio.sleep(1.5)
        self._reveal_main()

    def _reveal_main(self) -> None:
        """Hide the splash and show task list or empty state."""
        self.query_one("#splash-container").display = False
        has_tasks = bool(self.query(TaskItem))
        self.query_one("#task-list").display = has_tasks
        self.query_one("#empty-state").display = not has_tasks

    @on(Click)
    def skip_splash(self) -> None:
        """Allow clicking to skip the splash screen."""
        splash = self.query_one("#splash-container")
        if splash.display:
            self._reveal_main()

    def action_help(self) -> None:
        """Show help (placeholder)."""
        self.notify("Help coming soon — your crew is being assembled.")

    # --- Add task ---

    def action_inline_add(self) -> None:
        """Insert an inline add row into the task list."""
        if self.query_one("#splash-container").display:
            return
        task_list = self.query_one("#task-list", ListView)
        if self.query(InlineAddRow) or self.query(InlineEditRow):
            return
        self.query_one("#task-list").display = True
        self.query_one("#empty-state").display = False
        task_list.append(InlineAddRow())

    def action_modal_add(self) -> None:
        """Open the full add-task modal."""
        if self.query_one("#splash-container").display:
            return
        self.push_screen(TaskFormModal(), callback=self._on_add_modal_result)

    def _on_add_modal_result(self, task: Task | None) -> None:
        """Handle result from TaskFormModal in add mode."""
        if task is None:
            return
        self._persist_new_task(task)

    @on(InlineAddRow.TaskAdded)
    def on_inline_task_added(self, event: InlineAddRow.TaskAdded) -> None:
        """Handle a task submitted from the inline add row."""
        self._remove_inline_rows()
        self._persist_new_task(event.task)

    @on(InlineAddRow.Cancelled)
    def on_inline_add_cancelled(self) -> None:
        """Handle inline add cancellation."""
        self._remove_inline_rows()
        if not self.query(TaskItem):
            self.query_one("#task-list").display = False
            self.query_one("#empty-state").display = True

    @work
    async def _persist_new_task(self, task: Task) -> None:
        """Save a new task to disk and add it to the list."""
        from crew.config import load_tasks, save_tasks

        existing_tasks = load_tasks()
        existing_ids = {t["id"] for t in existing_tasks}
        if task["id"] in existing_ids:  # pragma: no cover — uuid4 collision
            task = create_task(
                title=task["title"],
                status=task.get("status", "todo"),
                priority=task.get("priority"),
                due_date=task.get("due_date"),
                tags=task.get("tags", []),
                notes=task.get("notes", ""),
                existing_ids=existing_ids,
            )
        existing_tasks.append(task)
        save_tasks(existing_tasks)

        task_list = self.query_one("#task-list", ListView)
        task_list.append(TaskItem(task))
        self.query_one("#task-list").display = True
        self.query_one("#empty-state").display = False

    # --- Edit task ---

    def _get_selected_task_item(self) -> TaskItem | None:
        """Return the currently highlighted TaskItem, or None."""
        task_list = self.query_one("#task-list", ListView)
        if task_list.index is None:
            return None
        highlighted = task_list.highlighted_child
        if isinstance(highlighted, TaskItem):
            return highlighted
        return None

    def action_inline_edit(self) -> None:
        """Replace selected TaskItem with InlineEditRow."""
        if self.query_one("#splash-container").display:
            return
        if self.query(InlineAddRow) or self.query(InlineEditRow):
            return
        item = self._get_selected_task_item()
        if item is None:
            return
        self._rebuild_list_with_edit(item.task_data)

    def action_modal_edit(self) -> None:
        """Open modal edit for the selected task."""
        if self.query_one("#splash-container").display:
            return
        item = self._get_selected_task_item()
        if item is None:
            return
        self.push_screen(
            TaskFormModal(task=item.task_data),
            callback=self._on_edit_modal_result,
        )

    def _on_edit_modal_result(self, task: Task | None) -> None:
        """Handle result from TaskFormModal in edit mode."""
        if task is None:
            return
        self._persist_edited_task(task)

    @on(TaskItem.DoubleClicked)
    def on_task_double_clicked(self, event: TaskItem.DoubleClicked) -> None:
        """Open modal edit on double-click."""
        self.push_screen(
            TaskFormModal(task=event.task),
            callback=self._on_edit_modal_result,
        )

    @on(InlineEditRow.TaskEdited)
    def on_inline_task_edited(self, event: InlineEditRow.TaskEdited) -> None:
        """Handle a task edited from the inline edit row."""
        self._remove_inline_rows()
        self._persist_edited_task(event.task)

    @on(InlineEditRow.Cancelled)
    def on_inline_edit_cancelled(
        self, event: InlineEditRow.Cancelled
    ) -> None:
        """Handle inline edit cancellation — restore original TaskItem."""
        self._rebuild_list_restore(event.original)

    def _rebuild_list_with_edit(self, task: Task) -> None:
        """Rebuild ListView replacing the target task with InlineEditRow."""
        task_list = self.query_one("#task-list", ListView)
        items: list[ListItem] = []
        for child in list(task_list.children):
            if isinstance(child, TaskItem) and child.task_data.get("id") == task.get(
                "id"
            ):
                items.append(InlineEditRow(task))
            else:
                items.append(child)
        task_list.clear()
        for item in items:
            if isinstance(item, TaskItem):
                task_list.append(TaskItem(item.task_data))
            else:
                task_list.append(item)

    def _rebuild_list_restore(self, original: Task) -> None:
        """Rebuild ListView replacing InlineEditRow with original TaskItem."""
        task_list = self.query_one("#task-list", ListView)
        items: list[ListItem] = []
        for child in list(task_list.children):
            if isinstance(child, InlineEditRow):
                items.append(TaskItem(original))
            elif isinstance(child, TaskItem):
                items.append(TaskItem(child.task_data))
            else:
                items.append(child)
        task_list.clear()
        for item in items:
            task_list.append(item)

    @work
    async def _persist_edited_task(self, task: Task) -> None:
        """Save an edited task to disk and update the list."""
        from crew.config import load_tasks, save_tasks

        existing_tasks = load_tasks()
        task_id = task["id"]
        updated_tasks = [task if t["id"] == task_id else t for t in existing_tasks]
        save_tasks(updated_tasks)

        # Rebuild list with updated TaskItem
        task_list = self.query_one("#task-list", ListView)
        old_items = [
            child.task_data if isinstance(child, TaskItem) else None
            for child in task_list.children
        ]
        task_list.clear()
        for item_data in old_items:
            if item_data is None:
                continue
            if item_data.get("id") == task_id:
                task_list.append(TaskItem(task))
            else:
                task_list.append(TaskItem(item_data))

    # --- Toggle done ---

    def action_toggle_done(self) -> None:
        """Toggle the selected task's status between todo and done."""
        if self.query_one("#splash-container").display:
            return
        task_item = self._get_selected_task_item()
        if task_item is None:
            return
        original = task_item.task_data
        toggled = toggle_status(original)
        task_item.task_data = toggled
        task_item.refresh_label()
        self._persist_toggle(task_item, original)

    @work
    async def _persist_toggle(
        self, task_item: TaskItem, original: Task
    ) -> None:
        """Save the toggled task to disk. Revert UI on failure."""
        from crew.config import load_tasks, save_tasks

        try:
            task = task_item.task_data
            tasks = load_tasks()
            tasks = [task if t["id"] == task["id"] else t for t in tasks]
            save_tasks(tasks)
        except Exception:
            task_item.task_data = original
            task_item.refresh_label()
            self.notify("Failed to save", severity="error")

    # --- Delete task ---

    def action_delete_task(self) -> None:
        """Open delete modal for the selected task."""
        if self.query_one("#splash-container").display:
            return
        item = self._get_selected_task_item()
        if item is None:
            return
        self._delete_target_item = item
        self.push_screen(
            DeleteTaskModal(item.task_data),
            callback=self._on_delete_result,
        )

    def action_delete_task_permanent(self) -> None:
        """Open delete modal (D shortcut — same modal, user picks permanent)."""
        self.action_delete_task()

    def _on_delete_result(self, result: str | None) -> None:
        """Handle result from DeleteTaskModal."""
        if result is None:
            self._delete_target_item = None
            return
        item = self._delete_target_item
        self._delete_target_item = None
        if item is None:  # pragma: no cover — defensive guard
            return
        task = item.task_data
        if result == "trash":
            self._do_trash(task, item)
        elif result == "permanent":
            self._do_permanent_delete(task, item)

    @work
    async def _do_trash(self, task: Task, item: TaskItem) -> None:
        """Move task to trash and remove from list."""
        from crew.config import trash_task

        trash_task(task["id"])
        await item.remove()
        if not self.query(TaskItem):
            self.query_one("#task-list").display = False
            self.query_one("#empty-state").display = True

    @work
    async def _do_permanent_delete(self, task: Task, item: TaskItem) -> None:
        """Permanently delete task and remove from list."""
        from crew.config import permanently_delete_task

        permanently_delete_task(task["id"])
        await item.remove()
        if not self.query(TaskItem):
            self.query_one("#task-list").display = False
            self.query_one("#empty-state").display = True

    def action_view_trash(self) -> None:
        """Open the trash screen."""
        if self.query_one("#splash-container").display:
            return
        self.push_screen(TrashScreen())

    # --- Shared helpers ---

    def _remove_inline_rows(self) -> None:
        """Remove any inline add/edit rows from the list."""
        for row in self.query(InlineAddRow):
            row.remove()
        for row in self.query(InlineEditRow):
            row.remove()
