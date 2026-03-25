"""Report agent — generate a status report."""

AGENT = {
    "scope": "list",
    "description": "Generate a status report",
    "suggests_next": None,
    "model": None,
    "system": (
        "You are a status reporter. Given a list of tasks, produce a "
        "concise progress report: what's done, what's in progress, "
        "what's blocked, and what's next. Use markdown formatting."
    ),
}
