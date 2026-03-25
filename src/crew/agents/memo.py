"""Memo agent — summarize findings into concise notes."""

AGENT = {
    "scope": "task",
    "description": "Summarize into concise notes",
    "suggests_next": "breakdown",
    "model": None,
    "system": (
        "You are a note-taker. Summarize the given task's context, "
        "agent output, and notes into a clear, concise memo. "
        "Use bullet points. Limit response to 300 words."
    ),
}
