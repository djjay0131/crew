# Constellize Curriculum — Claude Instructions

This repo contains the Constellize 4-hour live course curriculum. The teaching project is **crew**, a Python TUI/CLI task manager.

## Skills

Skills live in `skills/` with `constellize:` prefix naming. Two categories:

- **Memory**: establish, update, revise, recover — manage `llm/memory_bank/`
- **Feature**: specify, implement, verify — build features via `llm/features/`

Invoke as slash commands: `/constellize:memory:establish`, `/constellize:feature:specify`, etc.

Design skills (`design:tui-designer`, `design:tui-reviewer`) handle TUI interface work.

## Project: crew

- Python TUI/CLI using textual + click
- Package management: **uv**
- Source: `project/crew/`
- Memory bank: `llm/memory_bank/`
- Feature specs: `llm/features/`

## Quality Gates

All generated code must pass four gates:

1. **Test Integrity** — 100% test coverage
2. **Health Check Completeness** — all health checks pass
3. **Deployment Readiness** — installable and runnable
4. **Maintainability** — ruff score 10/10

## Course Structure

- 2 nights x 4 modules x 25 minutes
- Modules in `course/night-1/` and `course/night-2/`
- Reference materials in `references/`
- Instructor reads `INSTRUCTORS-GUIDE.md`

## Key Files

- `llm/memory_bank/activeContext.md` — current state
- `llm/memory_bank/projectbrief.md` — project scope
- `llm/memory_bank/systemPatterns.md` — architecture patterns
- `INSTRUCTORS-GUIDE.md` — teaching narrative and timing

## Conventions

- Keep memory bank files under 200 lines
- Write specs before generating code
- Use existing patterns as stars in star-gap-generate
- Document decisions with dates
