# Project Brief — crew

## Vision

crew is a terminal-native task manager with AI-powered agents. It combines a fast TUI for managing tasks with a crew of specialized AI agents that handle text-heavy work: research, summarization, task breakdown, prioritization, and reporting.

## Purpose

Give developers a task manager that lives where they work — the terminal — and augment it with AI agents that handle the tedious parts of task management.

## Agents

The "crew" consists of five specialized agents:

- **research** — gather context and information for a task
- **memo** — summarize findings or discussions into concise notes
- **breakdown** — decompose large tasks into actionable subtasks
- **prioritize** — rank and order tasks by urgency and impact
- **report** — generate status reports and progress summaries

## In Scope

- Task CRUD (create, read, update, delete)
- Interactive TUI built with Textual
- CLI commands via Click for scriptable usage
- XDG-compliant local configuration and data storage
- AI agents for text-oriented task operations
- Single-user, local-first operation

## Out of Scope

- Cloud sync or remote storage
- Multi-user collaboration
- Web UI or desktop GUI
- Real-time collaboration features
- Mobile clients

## Constraints

- Python 3.12+
- Single-user, local file storage only
- XDG Base Directory Specification for paths
- Textual framework for TUI
- Click framework for CLI
- Anthropic API for AI agents
