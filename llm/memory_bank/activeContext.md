# Active Context

Last updated: 2026-03-25

## Current Focus

All core features implemented and verified. Agent Crew feature implemented.

## Recent Changes

- All CRUD features complete: add, edit, delete (with trash), mark done
- Agent Crew: 5 AI agents (research, memo, breakdown, prioritize, report)
- `src/crew/agents/` package with per-agent modules, registry, pipeline support
- CLI: `crew agent` command with single/pipeline/list-scoped modes
- TUI: `AgentMenuScreen`, `AgentOutputOverlay`, mutation confirmation modals
- `agent_history` replaces `agent_output` on Task TypedDict
- `toggle_status()` + `refresh_label()` for mark-done feature
- `@` keybinding for agent menu, `x` for toggle done
- 242 tests collected, ruff clean

## Decisions Made

- `agent_output` → `agent_history` data model change (list of {agent, output, timestamp})
- Package structure `src/crew/agents/` with per-agent modules
- Dependency injection via `client` parameter on `run_agent()`/`run_pipeline()`
- `x` key for toggle done (mnemonic, not adjacent to destructive keys)
- Optimistic UI update with async persist + revert on failure for toggle
- `status: "trashed"` for soft-delete (no separate trash.json)

## Open Decisions

- Full streaming output panel in TUI (currently notifications + overlay)
- Distribution: `uv run` only

## Next Steps

1. Run `/constellize:feature:verify` on agent-crew feature
2. Add TUI Pilot tests for agent interaction flows
3. Consider streaming progress panel (RichLog bottom panel)
