"""Agent crew — five specialized AI agents for task management."""

from collections.abc import Callable
from datetime import datetime

from crew.agents.base import (
    DEFAULT_MODEL,
    PROMPT_INJECTION_GUARD,
    format_task_context,
    format_task_list_context,
    get_api_key,
)
from crew.agents.breakdown import AGENT as _BREAKDOWN
from crew.agents.memo import AGENT as _MEMO
from crew.agents.prioritize import AGENT as _PRIORITIZE
from crew.agents.report import AGENT as _REPORT
from crew.agents.research import AGENT as _RESEARCH
from crew.models import Task

AGENTS: dict[str, dict] = {
    "research": _RESEARCH,
    "memo": _MEMO,
    "breakdown": _BREAKDOWN,
    "prioritize": _PRIORITIZE,
    "report": _REPORT,
}


def run_agent(
    agent_name: str,
    task: Task | None = None,
    tasks: list[Task] | None = None,
    client: object | None = None,
    on_token: Callable[[str], None] | None = None,
) -> str:
    """Run a named agent with streaming and return the full text result.

    Args:
        agent_name: Key in AGENTS registry.
        task: Task context for task-scoped agents.
        tasks: Task list context for list-scoped agents.
        client: Optional Anthropic client for DI (testing, reuse).
        on_token: Optional callback invoked with each text chunk.
    """
    from anthropic import Anthropic

    agent = AGENTS[agent_name]
    if client is None:
        client = Anthropic(api_key=get_api_key())
    model = agent.get("model") or DEFAULT_MODEL
    system = agent["system"] + PROMPT_INJECTION_GUARD
    if agent["scope"] == "task":
        user_content = format_task_context(task)
    else:
        user_content = format_task_list_context(tasks)

    full_text = ""
    with client.messages.stream(
        model=model,
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": user_content}],
    ) as stream:
        for text in stream.text_stream:
            full_text += text
            if on_token:
                on_token(text)
    return full_text


def run_pipeline(
    agent_names: list[str],
    task: Task | None = None,
    tasks: list[Task] | None = None,
    client: object | None = None,
    on_token: Callable[[str], None] | None = None,
) -> list[str]:
    """Run agents in sequence. agent_history feeds forward between steps.

    Reuses a single client across the pipeline for connection pooling.
    """
    from anthropic import Anthropic

    if client is None:
        client = Anthropic(api_key=get_api_key())
    results: list[str] = []
    working_task = dict(task) if task else None
    for name in agent_names:
        agent = AGENTS[name]
        if agent["scope"] == "task" and working_task is not None:
            result = run_agent(
                name,
                task=Task(**working_task),
                tasks=tasks,
                client=client,
                on_token=on_token,
            )
            working_task.setdefault("agent_history", []).append(
                {
                    "agent": name,
                    "output": result,
                    "timestamp": datetime.now().isoformat(),
                }
            )
        else:
            result = run_agent(
                name, task=None, tasks=tasks, client=client, on_token=on_token
            )
        results.append(result)
    return results
