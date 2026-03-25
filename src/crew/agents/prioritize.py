"""Prioritize agent — rank tasks by urgency and impact."""

from crew.models import VALID_PRIORITIES, Task

AGENT = {
    "scope": "list",
    "description": "Rank tasks by urgency and impact",
    "suggests_next": "report",
    "model": None,
    "system": (
        "You are a prioritization expert. Given a list of tasks, "
        "assign each a priority (high/medium/low) based on urgency, "
        "impact, and dependencies. Return ONLY lines in the format: "
        "TASK_ID: PRIORITY"
    ),
}


def apply_prioritize(result: str, tasks: list[Task]) -> list[Task]:
    """Parse prioritize output into updated Task objects.

    Lines matching 'TASK_ID: PRIORITY' are parsed. Unknown IDs or
    invalid priorities are silently skipped.
    """
    task_map = {t["id"]: dict(t) for t in tasks}
    updated: list[Task] = []
    for line in result.splitlines():
        if ":" not in line:
            continue
        task_id, priority = line.split(":", 1)
        task_id = task_id.strip()
        priority = priority.strip().lower()
        if task_id in task_map and priority in VALID_PRIORITIES:
            task_map[task_id]["priority"] = priority
            updated.append(Task(**task_map[task_id]))
    return updated
