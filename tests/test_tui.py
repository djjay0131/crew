"""Tests for crew TUI module."""

import json

from click.testing import CliRunner
from textual.widgets import Button, Input, Label, ListView

from crew.cli import main
from crew.tui import (
    CrewApp,
    DeleteTaskModal,
    EmptyTrashModal,
    InlineAddRow,
    InlineEditRow,
    TaskFormModal,
    TaskItem,
    TrashItem,
    TrashScreen,
)

# --- TaskItem ---


async def test_task_item_renders_priority_badge(tmp_path, monkeypatch) -> None:
    """TaskItem with priority should show a colored badge."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        task_list = app.query_one("#task-list")
        task_list.display = True
        item = TaskItem(
            {"id": "t1", "title": "Urgent", "status": "todo", "priority": "high"}
        )
        task_list.append(item)
        await pilot.pause()
        # Verify TaskItem stored the data and composed without error
        assert item.task_data["title"] == "Urgent"
        assert item.task_data["priority"] == "high"
        assert len(item.query(Label)) == 1


# --- Splash & Help ---


async def test_skip_splash_hides_splash() -> None:
    """skip_splash should hide splash when it's displayed."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        assert app.query_one("#splash-container").display is True
        # Call the handler directly since Click event routing varies
        app.skip_splash()
        await pilot.pause()
        assert app.query_one("#splash-container").display is False

async def test_skip_splash_noop_after_dismiss() -> None:
    """skip_splash should do nothing when splash is already hidden."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        # Splash already hidden
        assert app.query_one("#splash-container").display is False
        app.skip_splash()
        await pilot.pause()
        # No crash, splash still hidden
        assert app.query_one("#splash-container").display is False


async def test_action_help_shows_notification() -> None:
    """action_help should show a notification."""
    async with CrewApp().run_test(size=(80, 24), notifications=True) as pilot:
        app = pilot.app
        app.action_help()
        await pilot.pause()
        # If no exception, the notification was posted


# --- InlineAddRow ---


async def test_inline_add_row_submits_task() -> None:
    """Submitting inline add with a title should post TaskAdded message."""
    messages: list[InlineAddRow.TaskAdded] = []

    class TestApp(CrewApp):
        def on_inline_add_row_task_added(
            self, event: InlineAddRow.TaskAdded
        ) -> None:
            messages.append(event)

    async with TestApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        title_input = app.query_one("#inline-title", Input)
        title_input.value = "Test task"
        await pilot.press("enter")
        await pilot.pause()
        assert len(messages) == 1
        assert messages[0].task["title"] == "Test task"
        assert messages[0].task["status"] == "todo"


async def test_inline_add_row_empty_title_does_not_submit() -> None:
    """Submitting inline add with empty title should not post TaskAdded."""
    messages: list[InlineAddRow.TaskAdded] = []

    class TestApp(CrewApp):
        def on_inline_add_row_task_added(
            self, event: InlineAddRow.TaskAdded
        ) -> None:
            messages.append(event)

    async with TestApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        assert len(messages) == 0


async def test_inline_add_row_escape_cancels() -> None:
    """Pressing Esc twice (blur then cancel) should remove inline row."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 1
        # First Esc: blur input to row
        await pilot.press("escape")
        await pilot.pause()
        # Second Esc: cancel the row
        await pilot.press("escape")
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 0


async def test_inline_add_does_not_open_during_splash() -> None:
    """Pressing 'a' during splash should not insert an inline row."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await pilot.press("a")
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 0


async def test_inline_add_only_one_row_at_a_time() -> None:
    """Pressing 'a' twice should not create duplicate inline rows."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        await pilot.press("a")
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 1


async def test_inline_add_tab_cycles_fields() -> None:
    """Tab should cycle focus between fields within the inline row."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        # Title input should be focused initially
        assert app.focused is app.query_one("#inline-title", Input)
        # Tab to due date
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is app.query_one("#inline-due", Input)
        # Tab wraps to status
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is app.query_one("#inline-status")


async def test_inline_add_shift_tab_cycles_backward() -> None:
    """Shift+Tab should cycle focus backward within the inline row."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        # Title input focused initially
        assert app.focused is app.query_one("#inline-title", Input)
        # Shift+Tab goes backward to status
        await pilot.press("shift+tab")
        await pilot.pause()
        assert app.focused is app.query_one("#inline-status")


async def test_inline_add_tab_fallback_when_row_focused() -> None:
    """Tab when row itself is focused should focus first child."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        # Blur to row level first
        row = app.query_one(InlineAddRow)
        row.focus()
        await pilot.pause()
        # Tab should focus the first child (status)
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is app.query_one("#inline-status")


async def test_inline_add_shift_tab_fallback_when_row_focused() -> None:
    """Shift+Tab when row itself is focused should focus last child."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        row = app.query_one(InlineAddRow)
        row.focus()
        await pilot.pause()
        # Shift+Tab should focus the last child (due date)
        await pilot.press("shift+tab")
        await pilot.pause()
        assert app.focused is app.query_one("#inline-due", Input)


async def test_inline_add_with_due_date() -> None:
    """Inline add should capture due date from the due input."""
    messages: list[InlineAddRow.TaskAdded] = []

    class TestApp(CrewApp):
        def on_inline_add_row_task_added(
            self, event: InlineAddRow.TaskAdded
        ) -> None:
            messages.append(event)

    async with TestApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        app.query_one("#inline-title", Input).value = "Due task"
        app.query_one("#inline-due", Input).value = "2026-04-01"
        await pilot.press("enter")
        await pilot.pause()
        assert len(messages) == 1
        assert messages[0].task["due_date"] == "2026-04-01"


# --- TaskFormModal ---


async def test_modal_add_submits_task_with_all_fields() -> None:
    """Modal add with all fields should dismiss with complete task."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_add_modal_result(self, task):
            results.append(task)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_modal_add()
        await pilot.pause()
        screen = app.screen
        screen.query_one("#title-input", Input).value = "Modal task"
        screen.query_one("#due-input", Input).value = "2026-05-01"
        screen.query_one("#tags-input", Input).value = "bug, urgent"
        screen.query_one("#notes-input", Input).value = "Fix ASAP"
        add_btn = screen.query_one("#btn-submit", Button)
        add_btn.press()
        await pilot.pause()
        assert len(results) == 1
        task = results[0]
        assert task["title"] == "Modal task"
        assert task["due_date"] == "2026-05-01"
        assert task["tags"] == ["bug", "urgent"]
        assert task["notes"] == "Fix ASAP"


async def test_modal_add_empty_title_shows_error() -> None:
    """Modal add with empty title should show error and stay open."""
    async with CrewApp().run_test(size=(100, 40), notifications=True) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_modal_add()
        await pilot.pause()
        screen = app.screen
        add_btn = screen.query_one("#btn-submit", Button)
        add_btn.press()
        await pilot.pause()
        # Modal should still be the active screen
        assert isinstance(app.screen, TaskFormModal)


async def test_modal_cancel_button_dismisses() -> None:
    """Clicking Cancel on modal should dismiss with None."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_add_modal_result(self, task):
            results.append(task)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_modal_add()
        await pilot.pause()
        screen = app.screen
        cancel_btn = screen.query_one("#btn-cancel", Button)
        cancel_btn.press()
        await pilot.pause()
        assert len(results) == 1
        assert results[0] is None


async def test_modal_escape_dismisses() -> None:
    """Pressing Esc on modal should dismiss it."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_add_modal_result(self, task):
            results.append(task)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_modal_add()
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert len(results) == 1
        assert results[0] is None


async def test_modal_does_not_open_during_splash() -> None:
    """Modal should not open during splash."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        # Splash is still showing
        app.action_modal_add()
        await pilot.pause()
        assert not isinstance(app.screen, TaskFormModal)


async def test_modal_opens_via_uppercase_a() -> None:
    """Pressing A (shift+a) should open the modal."""
    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("A")
        await pilot.pause()
        assert isinstance(app.screen, TaskFormModal)


# --- Integration: persist and show ---


async def test_inline_add_persists_to_disk(tmp_path, monkeypatch) -> None:
    """Inline add should persist the task to tasks.json."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.press("a")
        await pilot.pause()
        app.query_one("#inline-title", Input).value = "Persisted task"
        await pilot.press("enter")
        await pilot.pause()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Persisted task"


async def test_empty_state_transitions_on_first_add(tmp_path, monkeypatch) -> None:
    """Adding first task should hide empty state and show task list."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        assert app.query_one("#empty-state").display is True
        assert app.query_one("#task-list").display is False
        await pilot.press("a")
        await pilot.pause()
        app.query_one("#inline-title", Input).value = "First task"
        await pilot.press("enter")
        await pilot.pause()
        await pilot.pause()
        await app.workers.wait_for_complete()
        assert app.query_one("#task-list").display is True
        assert app.query_one("#empty-state").display is False


async def test_modal_add_persists_to_disk(tmp_path, monkeypatch) -> None:
    """Modal add should persist the task to tasks.json via real _on_add_modal_result."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_modal_add()
        await pilot.pause()
        screen = app.screen
        screen.query_one("#title-input", Input).value = "Modal persisted"
        add_btn = screen.query_one("#btn-submit", Button)
        add_btn.press()
        await pilot.pause()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 1
    assert tasks[0]["title"] == "Modal persisted"


async def test_cancel_inline_restores_empty_state(tmp_path, monkeypatch) -> None:
    """Cancelling inline add with no tasks should restore empty state."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        # Verify empty state is showing
        assert app.query_one("#empty-state").display is True
        await pilot.press("a")
        await pilot.pause()
        # Empty state hidden while inline row is shown
        assert app.query_one("#empty-state").display is False
        # Cancel: blur input then cancel row
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 0
        assert app.query_one("#empty-state").display is True


async def test_modal_result_none_does_nothing(tmp_path, monkeypatch) -> None:
    """_on_add_modal_result(None) should not persist or add tasks."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        app._on_add_modal_result(None)
        await pilot.pause()
        assert len(app.query(TaskItem)) == 0


async def test_inline_add_guard_prevents_duplicate() -> None:
    """Pressing 'a' when inline row exists should not add another."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        app.action_inline_add()
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 1
        app.action_inline_add()
        await pilot.pause()
        assert len(app.query(InlineAddRow)) == 1


# --- Inline Edit ---


def _make_test_app_with_task(tmp_path, monkeypatch, task=None):
    """Helper: seed tasks.json and return monkeypatched paths."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    import json

    default = {
        "id": "t1",
        "title": "Test task",
        "status": "todo",
        "priority": "high",
        "due_date": "2026-04-01",
        "tags": ["bug"],
        "notes": "Fix it",
        "created_at": "2026-03-24T10:00:00",
    }
    t = task or default
    (tmp_path / "tasks.json").write_text(json.dumps([t]))
    return t


async def _setup_edit(pilot):
    """Helper: reveal main, wait for tasks, highlight first item."""
    app = pilot.app
    app._reveal_main()
    await pilot.pause()
    await app.workers.wait_for_complete()
    task_list = app.query_one("#task-list", ListView)
    task_list.index = 0
    await pilot.pause()


async def test_inline_edit_submits_changed_title(tmp_path, monkeypatch) -> None:
    """Inline edit should post TaskEdited with updated title."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_inline_edit()
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 1
        app.query_one("#edit-title", Input).value = "Edited title"
        await pilot.press("enter")
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Edited title"
    assert tasks[0]["priority"] == "high"
    assert tasks[0]["tags"] == ["bug"]


async def test_inline_edit_preserves_non_visible_fields(
    tmp_path, monkeypatch
) -> None:
    """Inline edit should not wipe priority, tags, or notes."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        await _setup_edit(pilot)
        pilot.app.action_inline_edit()
        await pilot.pause()
        await pilot.press("enter")
        await pilot.pause()
        await pilot.app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["priority"] == "high"
    assert tasks[0]["tags"] == ["bug"]
    assert tasks[0]["notes"] == "Fix it"


async def test_inline_edit_escape_restores_original(tmp_path, monkeypatch) -> None:
    """Cancelling inline edit should restore the original TaskItem."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_inline_edit()
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 1
        await pilot.press("escape")
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 0
        assert len(app.query(TaskItem)) == 1
        assert app.query(TaskItem)[0].task_data["title"] == "Test task"


async def test_inline_edit_empty_title_does_not_submit(
    tmp_path, monkeypatch
) -> None:
    """Inline edit with empty title should not submit."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_inline_edit()
        await pilot.pause()
        app.query_one("#edit-title", Input).value = ""
        await pilot.press("enter")
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 1


async def test_inline_edit_guard_prevents_duplicate(tmp_path, monkeypatch) -> None:
    """Pressing 'e' when inline edit is active should not open another."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_inline_edit()
        await pilot.pause()
        app.action_inline_edit()
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 1


async def test_inline_edit_no_task_selected_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """Pressing 'e' with no tasks should do nothing."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_inline_edit()
        await pilot.pause()
        assert len(app.query(InlineEditRow)) == 0


async def test_inline_edit_during_splash_ignored() -> None:
    """Pressing 'e' during splash should do nothing."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        pilot.app.action_inline_edit()
        await pilot.pause()
        assert len(pilot.app.query(InlineEditRow)) == 0


# --- Modal Edit ---


async def test_modal_edit_saves_all_fields(tmp_path, monkeypatch) -> None:
    """Modal edit should update all fields and persist."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_modal_edit()
        await pilot.pause()
        screen = app.screen
        screen.query_one("#title-input", Input).value = "Modal edited"
        screen.query_one("#notes-input", Input).value = "Updated notes"
        screen.query_one("#btn-submit", Button).press()
        await pilot.pause()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Modal edited"
    assert tasks[0]["notes"] == "Updated notes"


async def test_modal_edit_escape_cancels(tmp_path, monkeypatch) -> None:
    """Pressing Esc in modal edit should not save changes."""
    task = _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_modal_edit()
        await pilot.pause()
        app.screen.query_one("#title-input", Input).value = "Should not save"
        await pilot.press("escape")
        await pilot.pause()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == task["title"]


async def test_modal_edit_empty_title_rejected(tmp_path, monkeypatch) -> None:
    """Modal edit with empty title should show error."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40), notifications=True) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_modal_edit()
        await pilot.pause()
        app.screen.query_one("#title-input", Input).value = ""
        app.screen.query_one("#btn-submit", Button).press()
        await pilot.pause()
        assert isinstance(app.screen, TaskFormModal)


async def test_modal_edit_during_splash_ignored() -> None:
    """Pressing 'E' during splash should not open modal."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        pilot.app.action_modal_edit()
        await pilot.pause()
        assert not isinstance(pilot.app.screen, TaskFormModal)


async def test_modal_edit_no_task_selected_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """Pressing 'E' with empty list should do nothing."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_modal_edit()
        await pilot.pause()
        assert not isinstance(app.screen, TaskFormModal)


# --- Round-trip persistence ---


def test_edit_round_trip_via_cli(tmp_path, monkeypatch) -> None:
    """Edit via CLI, then read file to verify persistence."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    task = {
        "id": "rt1",
        "title": "Original",
        "status": "todo",
        "created_at": "2026-03-24T10:00:00",
    }
    (tmp_path / "tasks.json").write_text(json.dumps([task]))
    runner = CliRunner()
    result = runner.invoke(main, ["edit", "rt1", "--title", "Round-tripped"])
    assert result.exit_code == 0
    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Round-tripped"


# --- Double-click ---


async def test_double_click_opens_modal_edit(tmp_path, monkeypatch) -> None:
    """Double-clicking a TaskItem should open modal edit."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        # Simulate double-click by posting the message directly
        task_item = app.query(TaskItem)[0]
        task_item.post_message(TaskItem.DoubleClicked(task_item.task_data))
        await pilot.pause()
        assert isinstance(app.screen, TaskFormModal)


# --- _on_edit_modal_result None ---


async def test_edit_modal_result_none_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """_on_edit_modal_result(None) should not change anything."""
    task = _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app._on_edit_modal_result(None)
        await pilot.pause()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == task["title"]


# --- DeleteTaskModal ---


async def test_delete_modal_trash_dismisses_with_trash() -> None:
    """Clicking 'Move to Trash' should dismiss with 'trash'."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_delete_result(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        task = {"id": "t1", "title": "Test task", "status": "todo"}
        app.push_screen(
            DeleteTaskModal(task), callback=app._on_delete_result
        )
        await pilot.pause()
        screen = app.screen
        screen.query_one("#btn-trash", Button).press()
        await pilot.pause()
        assert len(results) == 1
        assert results[0] == "trash"


async def test_delete_modal_permanent_requires_title_match() -> None:
    """Confirm button should stay disabled until title matches."""
    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        task = {"id": "t1", "title": "Test task", "status": "todo"}
        app.push_screen(DeleteTaskModal(task))
        await pilot.pause()
        screen = app.screen
        # Initially hidden
        assert screen.query_one("#confirm-title").display is False
        assert screen.query_one("#btn-confirm-perm").display is False
        # Click permanent to reveal
        screen.query_one("#btn-perm", Button).press()
        await pilot.pause()
        assert screen.query_one("#confirm-title").display is True
        # Type wrong title
        screen.query_one("#confirm-title", Input).value = "wrong"
        await pilot.pause()
        assert screen.query_one("#btn-confirm-perm", Button).disabled is True
        # Type correct title
        screen.query_one("#confirm-title", Input).value = "Test task"
        await pilot.pause()
        assert screen.query_one("#btn-confirm-perm", Button).disabled is False


async def test_delete_modal_permanent_confirms() -> None:
    """Typing correct title and clicking confirm should dismiss with 'permanent'."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_delete_result(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        task = {"id": "t1", "title": "Test task", "status": "todo"}
        app.push_screen(
            DeleteTaskModal(task), callback=app._on_delete_result
        )
        await pilot.pause()
        screen = app.screen
        screen.query_one("#btn-perm", Button).press()
        await pilot.pause()
        screen.query_one("#confirm-title", Input).value = "Test task"
        await pilot.pause()
        screen.query_one("#btn-confirm-perm", Button).press()
        await pilot.pause()
        assert len(results) == 1
        assert results[0] == "permanent"


async def test_delete_modal_cancel_dismisses_with_none() -> None:
    """Clicking Cancel should dismiss with None."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_delete_result(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        task = {"id": "t1", "title": "Test", "status": "todo"}
        app.push_screen(
            DeleteTaskModal(task), callback=app._on_delete_result
        )
        await pilot.pause()
        app.screen.query_one("#btn-cancel", Button).press()
        await pilot.pause()
        assert results == [None]


async def test_delete_modal_escape_dismisses() -> None:
    """Pressing Esc should dismiss the delete modal."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _on_delete_result(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        task = {"id": "t1", "title": "Test", "status": "todo"}
        app.push_screen(
            DeleteTaskModal(task), callback=app._on_delete_result
        )
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert results == [None]


# --- Delete integration ---


async def test_delete_trash_persists_to_disk(tmp_path, monkeypatch) -> None:
    """Trashing via TUI should set status to 'trashed' on disk."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_delete_task()
        await pilot.pause()
        # Click "Move to Trash"
        app.screen.query_one("#btn-trash", Button).press()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "trashed"
    assert tasks[0]["previous_status"] == "todo"


async def test_delete_permanent_removes_from_disk(
    tmp_path, monkeypatch
) -> None:
    """Permanent delete via TUI should remove the task from disk."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_delete_task()
        await pilot.pause()
        screen = app.screen
        screen.query_one("#btn-perm", Button).press()
        await pilot.pause()
        screen.query_one("#confirm-title", Input).value = "Test task"
        await pilot.pause()
        screen.query_one("#btn-confirm-perm", Button).press()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert len(tasks) == 0


async def test_delete_last_task_shows_empty_state(
    tmp_path, monkeypatch
) -> None:
    """Deleting the only task should show empty state."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_delete_task()
        await pilot.pause()
        app.screen.query_one("#btn-trash", Button).press()
        await pilot.pause()
        await app.workers.wait_for_complete()
        assert app.query_one("#empty-state").display is True
        assert app.query_one("#task-list").display is False


async def test_delete_no_task_selected_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """Pressing 'd' with no tasks should do nothing."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_delete_task()
        await pilot.pause()
        assert not isinstance(app.screen, DeleteTaskModal)


async def test_delete_during_splash_ignored() -> None:
    """Pressing 'd' during splash should do nothing."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        pilot.app.action_delete_task()
        await pilot.pause()
        assert not isinstance(pilot.app.screen, DeleteTaskModal)


async def test_delete_result_none_does_nothing(tmp_path, monkeypatch) -> None:
    """_on_delete_result(None) should not change anything."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app._delete_target_item = None
        app._on_delete_result(None)
        await pilot.pause()
        assert len(app.query(TaskItem)) == 1


async def test_uppercase_d_opens_delete_modal(tmp_path, monkeypatch) -> None:
    """Pressing 'D' should open the delete modal."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        await pilot.press("D")
        await pilot.pause()
        assert isinstance(app.screen, DeleteTaskModal)


# --- TrashScreen ---


async def test_trash_screen_shows_trashed_tasks(tmp_path, monkeypatch) -> None:
    """TrashScreen should display trashed tasks."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [
        {
            "id": "t1",
            "title": "Trashed task",
            "status": "trashed",
            "previous_status": "todo",
            "trashed_at": "2026-03-25T10:00:00",
        }
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        assert isinstance(app.screen, TrashScreen)
        await app.workers.wait_for_complete()
        await pilot.pause()
        trash_items = app.screen.query(TrashItem)
        assert len(trash_items) == 1
        assert trash_items[0].task_data["title"] == "Trashed task"


async def test_trash_screen_empty_shows_message(tmp_path, monkeypatch) -> None:
    """TrashScreen with no trashed tasks should show empty state."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [{"id": "t1", "title": "Active", "status": "todo"}]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        screen = app.screen
        assert screen.query_one("#trash-list").display is False
        assert screen.query_one("#trash-empty-state").display is True


async def test_trash_screen_restore_task(tmp_path, monkeypatch) -> None:
    """Pressing 'r' in TrashScreen should restore the selected task."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [
        {
            "id": "t1",
            "title": "Restore me",
            "status": "trashed",
            "previous_status": "done",
            "trashed_at": "2026-03-25T10:00:00",
        }
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        # Select the item
        screen = app.screen
        trash_list = screen.query_one("#trash-list", ListView)
        trash_list.index = 0
        await pilot.pause()
        screen.action_restore()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

    tasks_on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks_on_disk[0]["status"] == "done"
    assert "previous_status" not in tasks_on_disk[0]


async def test_trash_screen_restore_shows_empty_after_last(
    tmp_path, monkeypatch
) -> None:
    """Restoring the last trashed task should show empty state."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [
        {
            "id": "t1",
            "title": "Only one",
            "status": "trashed",
            "previous_status": "todo",
            "trashed_at": "2026-03-25T10:00:00",
        }
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        screen = app.screen
        trash_list = screen.query_one("#trash-list", ListView)
        trash_list.index = 0
        await pilot.pause()
        screen.action_restore()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert screen.query_one("#trash-empty-state").display is True


async def test_trash_screen_restore_no_selection_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """Pressing 'r' with nothing selected should do nothing."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    (tmp_path / "tasks.json").write_text("[]")

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        # No crash
        app.screen.action_restore()
        await pilot.pause()


async def test_trash_screen_back_pops_screen(tmp_path, monkeypatch) -> None:
    """Pressing Esc in TrashScreen should return to main."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    (tmp_path / "tasks.json").write_text("[]")

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        assert isinstance(app.screen, TrashScreen)
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, TrashScreen)


async def test_trash_screen_during_splash_ignored() -> None:
    """Pressing 't' during splash should not open TrashScreen."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        pilot.app.action_view_trash()
        await pilot.pause()
        assert not isinstance(pilot.app.screen, TrashScreen)


# --- EmptyTrashModal ---


async def test_empty_trash_modal_confirm_enabled_on_empty_text() -> None:
    """Typing EMPTY should enable confirm button."""
    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.push_screen(EmptyTrashModal())
        await pilot.pause()
        screen = app.screen
        assert screen.query_one("#btn-confirm", Button).disabled is True
        screen.query_one("#confirm-empty", Input).value = "EMPTY"
        await pilot.pause()
        assert screen.query_one("#btn-confirm", Button).disabled is False


async def test_empty_trash_modal_wrong_text_keeps_disabled() -> None:
    """Typing wrong text should keep confirm button disabled."""
    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.push_screen(EmptyTrashModal())
        await pilot.pause()
        screen = app.screen
        screen.query_one("#confirm-empty", Input).value = "wrong"
        await pilot.pause()
        assert screen.query_one("#btn-confirm", Button).disabled is True


async def test_empty_trash_modal_confirm_dismisses_true() -> None:
    """Clicking confirm should dismiss with True."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _handle_empty(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.push_screen(EmptyTrashModal(), callback=app._handle_empty)
        await pilot.pause()
        screen = app.screen
        screen.query_one("#confirm-empty", Input).value = "EMPTY"
        await pilot.pause()
        screen.query_one("#btn-confirm", Button).press()
        await pilot.pause()
        assert results == [True]


async def test_empty_trash_modal_cancel_dismisses_false() -> None:
    """Clicking cancel should dismiss with False."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _handle_empty(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.push_screen(EmptyTrashModal(), callback=app._handle_empty)
        await pilot.pause()
        app.screen.query_one("#btn-cancel-empty", Button).press()
        await pilot.pause()
        assert results == [False]


async def test_empty_trash_modal_escape_dismisses_false() -> None:
    """Pressing Esc should dismiss with False."""
    results: list[object] = []

    class TestApp(CrewApp):
        def _handle_empty(self, result):
            results.append(result)

    async with TestApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.push_screen(EmptyTrashModal(), callback=app._handle_empty)
        await pilot.pause()
        await pilot.press("escape")
        await pilot.pause()
        assert results == [False]


# --- TrashScreen empty integration ---


async def test_trash_screen_empty_all(tmp_path, monkeypatch) -> None:
    """Empty trash via TrashScreen should remove all trashed tasks."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [
        {"id": "a1", "title": "Active", "status": "todo"},
        {
            "id": "t1",
            "title": "Trash 1",
            "status": "trashed",
            "previous_status": "todo",
            "trashed_at": "2026-03-25T10:00:00",
        },
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        screen = app.screen
        # Trigger empty trash
        screen.action_empty_trash()
        await pilot.pause()
        # Now on EmptyTrashModal
        modal = app.screen
        modal.query_one("#confirm-empty", Input).value = "EMPTY"
        await pilot.pause()
        modal.query_one("#btn-confirm", Button).press()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()

    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert len(on_disk) == 1
    assert on_disk[0]["id"] == "a1"


async def test_trash_screen_empty_not_confirmed_does_nothing(
    tmp_path, monkeypatch
) -> None:
    """Cancelling empty trash should not remove tasks."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)
    tasks = [
        {
            "id": "t1",
            "title": "Trash 1",
            "status": "trashed",
            "previous_status": "todo",
            "trashed_at": "2026-03-25T10:00:00",
        },
    ]
    (tmp_path / "tasks.json").write_text(json.dumps(tasks))

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_view_trash()
        await pilot.pause()
        await app.workers.wait_for_complete()
        await pilot.pause()
        screen = app.screen
        screen._on_empty_result(False)
        await pilot.pause()

    on_disk = json.loads((tmp_path / "tasks.json").read_text())
    assert len(on_disk) == 1
    assert on_disk[0]["status"] == "trashed"


# --- Toggle done ---


async def test_toggle_done_todo_to_done(tmp_path, monkeypatch) -> None:
    """Pressing 'x' on a todo task should mark it done."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        item = app.query(TaskItem)[0]
        assert item.task_data["status"] == "todo"
        app.action_toggle_done()
        await pilot.pause()
        assert item.task_data["status"] == "done"
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "done"


async def test_toggle_done_done_to_todo(tmp_path, monkeypatch) -> None:
    """Pressing 'x' on a done task should mark it todo."""
    task = {
        "id": "t1",
        "title": "Done task",
        "status": "done",
        "created_at": "2026-03-24T10:00:00",
    }
    _make_test_app_with_task(tmp_path, monkeypatch, task=task)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        item = app.query(TaskItem)[0]
        assert item.task_data["status"] == "done"
        app.action_toggle_done()
        await pilot.pause()
        assert item.task_data["status"] == "todo"
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "todo"


async def test_toggle_done_preserves_other_fields(tmp_path, monkeypatch) -> None:
    """Toggle should only change status, not other fields."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_toggle_done()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["title"] == "Test task"
    assert tasks[0]["priority"] == "high"
    assert tasks[0]["tags"] == ["bug"]


async def test_toggle_done_during_splash_ignored() -> None:
    """Pressing 'x' during splash should do nothing."""
    async with CrewApp().run_test(size=(80, 24)) as pilot:
        pilot.app.action_toggle_done()
        await pilot.pause()


async def test_toggle_done_no_task_selected(tmp_path, monkeypatch) -> None:
    """Pressing 'x' with no tasks should do nothing."""
    monkeypatch.setattr("crew.config.get_data_dir", lambda: tmp_path)
    monkeypatch.setattr("crew.config.get_config_dir", lambda: tmp_path)

    async with CrewApp().run_test(size=(80, 24)) as pilot:
        app = pilot.app
        app._reveal_main()
        await pilot.pause()
        app.action_toggle_done()
        await pilot.pause()


async def test_toggle_done_via_x_key(tmp_path, monkeypatch) -> None:
    """The 'x' keybinding should trigger toggle."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        await pilot.press("x")
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "done"


async def test_toggle_done_round_trip(tmp_path, monkeypatch) -> None:
    """Toggling twice should return to original status."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(size=(100, 40)) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        app.action_toggle_done()
        await pilot.pause()
        await app.workers.wait_for_complete()
        app.action_toggle_done()
        await pilot.pause()
        await app.workers.wait_for_complete()

    tasks = json.loads((tmp_path / "tasks.json").read_text())
    assert tasks[0]["status"] == "todo"


async def test_toggle_done_revert_on_save_failure(
    tmp_path, monkeypatch
) -> None:
    """Toggle should revert UI if save_tasks raises."""
    _make_test_app_with_task(tmp_path, monkeypatch)

    async with CrewApp().run_test(
        size=(100, 40), notifications=True
    ) as pilot:
        app = pilot.app
        await _setup_edit(pilot)
        item = app.query(TaskItem)[0]
        assert item.task_data["status"] == "todo"
        # Make save_tasks raise
        monkeypatch.setattr(
            "crew.config.save_tasks",
            lambda _: (_ for _ in ()).throw(OSError("disk full")),
        )
        app.action_toggle_done()
        await pilot.pause()
        # Optimistic update happened
        assert item.task_data["status"] == "done"
        await app.workers.wait_for_complete()
        # Reverted after failure
        assert item.task_data["status"] == "todo"
