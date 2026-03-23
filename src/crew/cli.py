"""CLI interface for crew — a task manager with AI-powered agents."""

import click

from crew import __version__


@click.group()
@click.version_option(version=__version__, prog_name="crew")
def main() -> None:
    """crew — a task manager with AI-powered agents.

    Manage your tasks from the terminal. Launch the TUI for an interactive
    experience, or use CLI commands for quick operations.

    Your crew of AI agents can research, summarize, break down, prioritize,
    and report on your tasks.
    """


@main.command()
def tui() -> None:
    """Launch the interactive TUI."""
    from crew.tui import CrewApp

    app = CrewApp()
    app.run()


@main.command()
def version() -> None:
    """Show the crew version."""
    click.echo(f"crew {__version__}")
