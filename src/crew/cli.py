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


VALID_AGENTS = ["research", "memo", "breakdown", "prioritize", "report"]


@main.command("agent")
@click.argument("agent_names")
@click.argument("task_id", required=False, default=None)
@click.option(
    "--yes", "-y", is_flag=True, help="Auto-confirm mutations (breakdown/prioritize)."
)
def agent_cmd(agent_names: str, task_id: str | None, yes: bool) -> None:
    """Run an AI agent on a task or task list.

    AGENT_NAMES is a single agent or comma-separated pipeline.
    TASK_ID is required for task-scoped agents.

    \b
    Examples:
      crew agent research abc123
      crew agent prioritize
      crew agent research,breakdown abc123
    """
    from datetime import datetime

    from crew.agents import AGENTS, run_agent, run_pipeline
    from crew.agents.base import check_config_permissions, get_api_key
    from crew.config import load_tasks, save_tasks

    # Parse agent names
    names = [n.strip() for n in agent_names.split(",") if n.strip()]
    for name in names:
        if name not in AGENTS:
            click.echo(
                f"Error: Unknown agent '{name}'. "
                f"Choose from: {', '.join(VALID_AGENTS)}",
                err=True,
            )
            raise SystemExit(1)

    # Check permissions
    warning = check_config_permissions()
    if warning:
        click.echo(f"Warning: {warning}", err=True)

    # Validate API key early
    try:
        get_api_key()
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        raise SystemExit(1)

    # Load tasks
    all_tasks = load_tasks()

    # Validate task_id for task-scoped agents
    task = None
    has_task_scoped = any(AGENTS[n]["scope"] == "task" for n in names)
    if has_task_scoped:
        if task_id is None:
            click.echo(
                "Error: Task ID required for task-scoped agents "
                f"({', '.join(n for n in names if AGENTS[n]['scope'] == 'task')})",
                err=True,
            )
            raise SystemExit(1)
        task = next((t for t in all_tasks if t["id"] == task_id), None)
        if task is None:
            click.echo(f"Error: No task with ID '{task_id}'", err=True)
            raise SystemExit(1)

    # Validate non-empty task list for list-scoped agents
    has_list_scoped = any(AGENTS[n]["scope"] == "list" for n in names)
    if has_list_scoped and not all_tasks:
        click.echo("Error: No tasks to process.", err=True)
        raise SystemExit(1)

    # Run pipeline or single agent
    if len(names) == 1:
        name = names[0]
        click.echo(f"Running {name} agent...")
        try:
            result = run_agent(
                name,
                task=task,
                tasks=all_tasks,
            )
        except Exception as e:
            click.echo(f"Error: {e}", err=True)
            raise SystemExit(1)

        click.echo(result)

        # Store in agent_history for task-scoped
        if task is not None:
            task.setdefault("agent_history", []).append(
                {
                    "agent": name,
                    "output": result,
                    "timestamp": datetime.now().isoformat(),
                }
            )
            updated_tasks = [
                task if t["id"] == task_id else t for t in all_tasks
            ]
            save_tasks(updated_tasks)

        # Handle mutations
        _handle_mutation(name, result, task, all_tasks, yes)
    else:
        click.echo(f"Running pipeline: {' → '.join(names)}...")
        try:
            results = run_pipeline(
                names, task=task, tasks=all_tasks
            )
        except Exception as e:
            click.echo(f"Error: {e}", err=True)
            raise SystemExit(1)

        for name, result in zip(names, results):
            click.echo(f"\n--- {name} ---")
            click.echo(result)

        # Store final agent_history for task-scoped
        if task is not None:
            save_tasks(
                [task if t["id"] == task_id else t for t in all_tasks]
            )

        # Handle mutation for last agent in pipeline
        last_name = names[-1]
        last_result = results[-1]
        _handle_mutation(last_name, last_result, task, all_tasks, yes)


def _handle_mutation(
    agent_name: str,
    result: str,
    task: dict | None,
    all_tasks: list[dict],
    auto_confirm: bool,
) -> None:
    """Handle post-agent mutations (breakdown subtasks, prioritize changes)."""
    from crew.agents.breakdown import apply_breakdown
    from crew.agents.prioritize import apply_prioritize
    from crew.config import save_tasks

    if agent_name == "breakdown" and task is not None:
        existing_ids = {t["id"] for t in all_tasks}
        subtasks = apply_breakdown(result, task, existing_ids)
        if not subtasks:
            click.echo("No subtasks detected in output.")
            return
        click.echo(f"\nProposed {len(subtasks)} subtasks:")
        for st in subtasks:
            click.echo(f"  - {st['title']}")
        if auto_confirm or click.confirm("Create these subtasks?"):
            all_tasks.extend(subtasks)
            save_tasks(all_tasks)
            click.echo(f"Created {len(subtasks)} subtasks.")
        else:
            click.echo("No subtasks created.")

    elif agent_name == "prioritize":
        updated = apply_prioritize(result, all_tasks)
        if not updated:
            click.echo("No priority assignments detected in output.")
            return
        click.echo(f"\nProposed {len(updated)} priority changes:")
        for u in updated:
            click.echo(f"  {u['id']}: {u.get('priority', '?')}")
        if auto_confirm or click.confirm("Apply these priorities?"):
            updated_map = {u["id"]: u for u in updated}
            final = [updated_map.get(t["id"], t) for t in all_tasks]
            save_tasks(final)
            click.echo(f"Applied {len(updated)} priority changes.")
        else:
            click.echo("No priority changes applied.")
