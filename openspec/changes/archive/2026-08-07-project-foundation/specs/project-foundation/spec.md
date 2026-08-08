## ADDED Requirements

### Requirement: Monorepo workspace configuration
The project SHALL use uv workspace to manage four packages under a single root configuration.

#### Scenario: Workspace members defined
- **WHEN** reading the root pyproject.toml
- **THEN** tool.uv.workspace.members includes packages/hi_ai, packages/hi_agent, packages/hi_tui, packages/hi_coding_agent

#### Scenario: Internal packages resolvable
- **WHEN** running uv sync
- **THEN** all four packages are installed in editable mode from local paths

### Requirement: Unified versioning across packages
All packages SHALL share a single version number defined at the root and synchronized on release.

#### Scenario: Version consistency
- **WHEN** inspecting any package pyproject.toml
- **THEN** version matches root pyproject.toml version

### Requirement: src-layout package structure
Each package SHALL use src-layout with source code under packages/<name>/src/<name>/.

#### Scenario: Import works after editable install
- **WHEN** running uv run --package hi_agent python -c "import hi_agent"
- **THEN** import succeeds without errors

### Requirement: Shared development tooling configuration
Root pyproject.toml SHALL define shared configuration for ruff, mypy, pytest, and dev dependencies.

#### Scenario: Lint runs on all packages
- **WHEN** running uv run ruff check packages/
- **THEN** all packages are linted with consistent rules

#### Scenario: Type checking runs on all packages
- **WHEN** running uv run mypy packages/*/src
- **THEN** all packages pass strict type checking

#### Scenario: Tests discoverable across packages
- **WHEN** running uv run pytest packages/*/tests
- **THEN** tests from all packages are discovered and executed

### Requirement: Internal dependency declaration via workspace sources
Packages SHALL declare internal dependencies using uv workspace sources.

#### Scenario: hi-agent depends on hi-ai
- **WHEN** reading packages/hi_agent/pyproject.toml
- **THEN** dependencies includes "hi-ai" and tool.uv.sources has "hi-ai = {workspace = true}"

#### Scenario: hi-coding-agent depends on hi-agent and hi-tui
- **WHEN** reading packages/hi_coding_agent/pyproject.toml
- **THEN** dependencies includes "hi-agent" and "hi-tui" with workspace sources

### Requirement: Python 3.12+ requirement
The project SHALL require Python 3.12 or higher.

#### Scenario: Python version enforced
- **WHEN** reading root pyproject.toml
- **THEN** requires-python = ">=3.12"

### Requirement: CLI executable entrypoint
The hi-coding-agent package SHALL expose a `hi` console script entrypoint.

#### Scenario: CLI command available after install
- **WHEN** running uv run --package hi_coding_agent hi --help
- **THEN** help text displays without errors