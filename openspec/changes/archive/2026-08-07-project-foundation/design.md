## Context

The hi project is a Python port of the TypeScript-based pi terminal AI coding agent. We need to establish a complete monorepo foundation before implementing any business logic. The architecture consists of four core packages with a clear dependency hierarchy: `hi-ai` (LLM interface) → `hi-agent` (runtime) → `hi-tui` (UI) + `hi-coding-agent` (CLI/tools).

## Goals / Non-Goals

**Goals:**
- Create a reproducible, maintainable Python monorepo using uv workspace
- Define clear package boundaries and dependency direction
- Establish shared tooling (lint, typecheck, test) at root level
- Enable independent development and testing of each package
- Support unified versioning with single release workflow
- Provide excellent developer experience (fast sync, clear commands)

**Non-Goals:**
- Implementing any business logic (LLM clients, agent loop, UI components, tools)
- Setting up CI/CD pipelines (separate concern)
- Creating documentation site (mkdocs config only)
- Publishing to PyPI (release automation separate)

## Decisions

### 1. Package Manager: uv workspace
**Rationale**: uv provides 10-100x faster dependency resolution, native workspace support, unified lockfile, Python version management, and single-file script execution. Poetry was considered but uv's speed and modern architecture won.

### 2. Monorepo Structure: Single root pyproject.toml with workspace members
**Rationale**: Four tightly-coupled packages that release together benefit from unified dependency resolution, single lockfile, and atomic commits. Alternative (polyrepo) would create version coordination overhead.

### 3. Package Layout: src-layout (`packages/<name>/src/<name>/`)
**Rationale**: Prevents "import works locally but fails after install" issues. Enforces editable install testing. Modern Python packaging standard (PEP 621 + pyproject.toml).

### 4. Versioning: Unified version (single version across all packages)
**Rationale**: Packages are tightly coupled with linear dependency chain. Users install the full suite. Simplifies compatibility matrix. Independent versioning can be adopted later if `hi-ai` becomes a standalone library.

### 5. Python Version: 3.12+
**Rationale**: Required for pydantic v2 performance, modern async patterns (TaskGroup, exception groups), and type hint improvements (Self, TypeAliasType). 3.11 considered but 3.12 has better pydantic v2 support.

### 6. CLI Framework: typer (with click as fallback)
**Rationale**: Native type hint integration with pydantic models, auto-generated help, async support. click is more mature but requires decorators; typer's FastAPI-like API fits our pydantic-heavy codebase.

### 7. Internal Dependencies: `workspace = true` in uv sources
**Rationale**: Ensures uv resolves internal packages from local workspace, not PyPI. Enables instant iteration without publishing.

### 8. Shared Constraints: Root `[tool.uv.constraints]` for version pinning
**Rationale**: Single source of truth for dependency versions. Prevents drift. Child packages declare loose ranges (`>=2.6,<3`) for PyPI metadata; root constraints enforce exact resolution.

### 9. Build Backend: uv_build
**Rationale**: Native uv integration, fast, supports pyproject.toml natively. hatchling is alternative but uv_build keeps toolchain unified.

## Risks / Trade-offs

| Risk | Mitigation |
|------|------------|
| Unified version forces all packages to bump on any change | Acceptable for MVP; can split later with release automation |
| uv is newer, team may lack familiarity | Document common commands; uv CLI is intuitive |
| src-layout adds nesting depth | IDE support is excellent; worth the correctness guarantee |
| Single lockfile means all packages share transitive deps | Constraints prevent conflicts; packages declare only direct deps |
| No CI/CD defined yet | Separate change; design accommodates standard CI patterns |

## Migration Plan

1. Create directory structure and all pyproject.toml files
2. Run `uv sync` to generate lockfile and create .venv
3. Verify `uv run --package hi_coding_agent hi --help` works
4. Run `uv run mypy packages/*/src` and `uv run ruff check packages/` pass
5. Run `uv run pytest packages/*/tests` (empty tests pass)
6. Commit foundation; subsequent changes implement capabilities

## Open Questions

- Should we add a `py.typed` marker for each package to enable PEP 561?
- Do we need a `justfile` / `Makefile` for common dev commands beyond uv?
- Should we pre-configure dependabot/renovate for dependency updates?