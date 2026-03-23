"""Textual TUI for crew — interactive task management."""

from textual import on, work
from textual.app import App, ComposeResult
from textual.containers import Center, Middle
from textual.events import Click
from textual.widgets import Footer, Header, Label, ListItem, ListView, Static

from crew.models import Task, status_glyph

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

    def __init__(self, task: Task) -> None:
        super().__init__()
        self.task = task

    def compose(self) -> ComposeResult:
        """Render the task row with glyph, title, and optional priority badge."""
        glyph = status_glyph(self.task)
        glyph_color = "#888888" if self.task.get("status") == "done" else "#e8a838"
        badge = ""
        if p := self.task.get("priority"):
            color = self.PRIORITY_COLORS.get(p, "dim")
            badge = f" [{color}][{p}][/]"
        yield Label(f"  [{glyph_color}]{glyph}[/]  {self.task.get('title', '')}{badge}")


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
