## 1. Root Workspace Configuration

- [x] 1.1 Create root pyproject.toml with workspace configuration, shared constraints, and tooling
- [x] 1.2 Create .python-version with 3.12
- [x] 1.3 Create .gitignore with Python/uv ignores
- [x] 1.4 Create README.md with project overview

## 2. Package: hi-ai (LLM Interface Layer)

- [x] 2.1 Create packages/hi_ai/pyproject.toml with dependencies and workspace source
- [x] 2.2 Create packages/hi_ai/src/hi_ai/__init__.py
- [x] 2.3 Create packages/hi_ai/tests/__init__.py
- [x] 2.4 Verify package installs: `uv run --package hi_ai python -c "import hi_ai"`

## 3. Package: hi-agent (Core Runtime)

- [x] 3.1 Create packages/hi_agent/pyproject.toml with dependencies and workspace source for hi-ai
- [x] 3.2 Create packages/hi_agent/src/hi_agent/__init__.py
- [x] 3.3 Create packages/hi_agent/tests/__init__.py
- [x] 3.4 Verify package installs: `uv run --package hi_agent python -c "import hi_agent"`

## 4. Package: hi-tui (Terminal UI)

- [x] 4.1 Create packages/hi_tui/pyproject.toml with dependencies
- [x] 4.2 Create packages/hi_tui/src/hi_tui/__init__.py
- [x] 4.3 Create packages/hi_tui/tests/__init__.py
- [x] 4.4 Verify package installs: `uv run --package hi_tui python -c "import hi_tui"`

## 5. Package: hi-coding-agent (CLI & Tools)

- [x] 5.1 Create packages/hi_coding_agent/pyproject.toml with dependencies, workspace sources, and console script entrypoint
- [x] 5.2 Create packages/hi_coding_agent/src/hi_coding_agent/__init__.py
- [x] 5.3 Create packages/hi_coding_agent/tests/__init__.py
- [x] 5.4 Verify package installs: `uv run --package hi_coding_agent python -c "import hi_coding_agent"`

## 6. Workspace Verification

- [x] 6.1 Run `uv sync` to generate lockfile and create virtual environment
- [x] 6.2 Verify all packages import correctly: `uv run python -c "import hi_ai; import hi_agent; import hi_tui; import hi_coding_agent"`
- [x] 6.3 Verify CLI entrypoint: `uv run --package hi_coding_agent hi --help`
- [x] 6.4 Run linting: `uv run ruff check packages/`
- [x] 6.5 Run type checking: `uv run mypy packages/*/src`
- [x] 6.6 Run tests: `uv run pytest packages/*/tests`