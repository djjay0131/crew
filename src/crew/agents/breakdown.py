"""Breakdown agent — decompose a task into actionable subtasks."""

from crew.models import Task, create_task

AGENT = {
    "scope": "task",
    "description": "Decompose into actionable subtasks",
    "suggests_next": "prioritize",
    "model": None,
    "system": (
        "You are a project planner. Break down the given task into "
        "3-7 concrete, actionable subtasks. Return each subtask as a "
        "single line starting with '- '. Keep titles short and specific."
    ),
}


def apply_breakdown(
    result: str, parent_task: Task, existing_ids: set[str]
) -> list[Task]:
    """Parse breakdown output into proposed subtask Task objects.

    Lines starting with '- ' are treated as subtask titles.
    Non-matching lines are ignored.
    """
    subtasks: list[Task] = []
    for line in result.splitlines():
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        title = stripped[2:].strip()
        if not title:  # pragma: no cover
            continue
        new_task = create_task(
            title=title,
            status="todo",
            tags=list(parent_task.get("tags", [])),
            existing_ids=existing_ids,
        )
        existing_ids.add(new_task["id"])
        subtasks.append(new_task)
    return subtasks
