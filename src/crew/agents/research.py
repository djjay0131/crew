"""Research agent — gather context and information for a task."""

AGENT = {
    "scope": "task",
    "description": "Gather context and information",
    "suggests_next": "memo",
    "model": None,
    "system": (
        "You are a research assistant. Given a task, gather relevant "
        "context, background, and information that would help complete it. "
        "Be concise and actionable. Limit response to 500 words."
    ),
}
