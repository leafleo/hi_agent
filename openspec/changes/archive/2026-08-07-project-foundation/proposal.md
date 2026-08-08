## Why

The hi project needs a solid Python foundation to port the TypeScript-based pi agent. We need to establish the monorepo structure, package management, versioning strategy, and directory layout before implementing any code. This ensures consistent tooling, dependency management, and developer experience across all four core packages.

## What Changes

- Initialize a Python monorepo using **uv workspace** with four packages: `hi-ai`, `hi-agent`, `hi-tui`, `hi-coding-agent`
- Adopt **unified versioning** (single version across all packages, synced on release)
- Use **src-layout** for each package (`packages/<name>/src/<name>/`)
- Configure shared tooling at root: ruff, mypy, pytest, constraints for dependency versions
- Define internal dependency graph: `hi-coding-agent` → `hi-tui` + `hi-agent` → `hi-ai`
- Establish Python 3.12+ as minimum version (required for pydantic v2, modern async patterns)

## Capabilities

### New Capabilities
- `project-foundation`: Monorepo infrastructure, workspace config, shared tooling, directory structure
- `llm-interface`: Unified LLM API client supporting 30+ providers (OpenAI, Anthropic, Google, Bedrock, Mistral, etc.)
- `agent-runtime`: Core agent loop, tool manager, state management, event system, context window
- `terminal-ui`: Rich TUI components (markdown rendering, code highlighting, chat history, input area, themes)
- `cli-tools`: CLI entrypoint (typer), built-in tools (file ops, bash, grep, task), config & extension loading

### Modified Capabilities
- None (new project)

## Impact

- New repository structure under `packages/` with four independent but related packages
- Single `uv.lock` for reproducible builds across all packages
- Shared dev dependencies and lint/typecheck configuration at root
- Internal packages reference each other via `workspace = true` in uv sources
- CLI executable `hi` exposed via `hi-coding-agent` package scripts