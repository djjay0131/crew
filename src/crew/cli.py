"""CLI interface for crew — a task manager with AI-powered agents."""

import click

from crew import __version__
from crew.models import VALID_PRIORITIES, VALID_STATUSES


def parse_tags(tags: tuple[str, ...]) -> list[str]:
    """Normalize tags: support both repeated --tag and comma-separated."""
    result: list[str] = []
    for tag in tags:
        result.extend(t.strip() for t in tag.split(",") if t.strip())
    return result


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


@main.command()
@click.argument("title")
@click.option(
    "--status", type=click.Choice(VALID_STATUSES), default="todo", help="Task status."
)
@click.option(
    "--priority",
    type=click.Choice(VALID_PRIORITIES),
    default=None,
    help="Task priority.",
)
@click.option("--due", "due_date", default=None, help="Due date (YYYY-MM-DD).")
@click.option("--tag", "tags", multiple=True, help="Tag (repeatable or csv).")
@click.option("--notes", default="", help="Task notes.")
def add(
    title: str,
    status: str,
    priority: str | None,
    due_date: str | None,
    tags: tuple[str, ...],
    notes: str,
) -> None:
    """Add a new task."""
    from crew.config import load_tasks, save_tasks
    from crew.models import create_task

    existing_tasks = load_tasks()
    existing_ids = {t["id"] for t in existing_tasks}
    task = create_task(
        title=title,
        status=status,
        priority=priority,
        due_date=due_date,
        tags=parse_tags(tags),
        notes=notes,
        existing_ids=existing_ids,
    )
    existing_tasks.append(task)
    save_tasks(existing_tasks)
    click.echo(f"Added: {task['title']} [{task['id']}]")


CLEAR_SENTINEL = "none"


def _validate_priority(value: str) -> str | None:
    """Validate priority value. 'none' means clear. Returns validated value."""
    if value == CLEAR_SENTINEL:
        return None
    if value not in VALID_PRIORITIES:
        raise click.BadParameter(
            f"Invalid priority '{value}'. "
            f"Choose from: {', '.join(VALID_PRIORITIES)}, {CLEAR_SENTINEL}."
        )
    return value


@main.command()
@click.argument("task_id")
@click.option("--title", default=None, help="New title.")
@click.option(
    "--status", type=click.Choice(VALID_STATUSES), default=None, help="New status."
)
@click.option("--priority", default=None, help="Priority (high/medium/low/none).")
@click.option("--due", "due_date", default=None, help="Due date or 'none' to clear.")
@click.option("--tag", "tags", multiple=True, help="Tag (repeatable or csv).")
@click.option("--notes", default=None, help="New notes.")
def edit(
    task_id: str,
    title: str | None,
    status: str | None,
    priority: str | None,
    due_date: str | None,
    tags: tuple[str, ...],
    notes: str | None,
) -> None:
    """Edit an existing task by ID."""
    from crew.config import load_tasks, save_tasks
    from crew.models import update_task

    tasks = load_tasks()
    target = next((t for t in tasks if t["id"] == task_id), None)
    if target is None:
        click.echo(f"Error: No task with ID '{task_id}'", err=True)
        raise SystemExit(1)

    changes: dict = {}
    if title is not None:
        changes["title"] = title
    if status is not None:
        changes["status"] = status
    if priority is not None:
        changes["priority"] = _validate_priority(priority)
    if due_date is not None:
        changes["due_date"] = None if due_date == CLEAR_SENTINEL else due_date
    if tags:
        changes["tags"] = parse_tags(tags)
    if notes is not None:
        changes["notes"] = notes

    updated = update_task(target, **changes)
    updated_tasks = [updated if t["id"] == task_id else t for t in tasks]
    save_tasks(updated_tasks)
    click.echo(f"Updated: {updated['title']} [{task_id}]")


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


@main.command()
@click.argument("task_id")
@click.option("--permanent", is_flag=True, help="Permanently delete (irreversible).")
@click.option(
    "--confirm-title", default=None, help="Title confirmation for permanent delete."
)
def delete(task_id: str, permanent: bool, confirm_title: str | None) -> None:
    """Delete a task (moves to trash by default)."""
    from crew.config import load_tasks, permanently_delete_task, trash_task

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
def trash() -> None:
    """Manage trashed tasks."""


@trash.command("list")
def trash_list() -> None:
    """List trashed tasks."""
    from crew.config import load_tasks

    trashed = [
        t
        for t in load_tasks(include_trashed=True)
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
def restore(task_id: str) -> None:
    """Restore a task from trash."""
    from crew.config import restore_task

    result = restore_task(task_id)
    if result is None:
        click.echo(f"Task {task_id} not found in trash.", err=True)
        raise SystemExit(1)
    click.echo(f"Restored: {result['title']} [{task_id}]")


@trash.command()
@click.option("--confirm", is_flag=True, required=True, help="Confirm empty.")
def empty(confirm: bool) -> None:
    """Permanently delete all trashed tasks."""
    from crew.config import empty_trash

    count = empty_trash()
    click.echo(f"Emptied trash: {count} task(s) permanently deleted.")
