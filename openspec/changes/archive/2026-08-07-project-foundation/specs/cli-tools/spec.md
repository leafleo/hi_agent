## ADDED Requirements

### Requirement: CLI entrypoint with typer
The system SHALL provide a CLI entrypoint using typer with auto-generated help.

#### Scenario: Help displays all commands
- **WHEN** running hi --help
- **THEN** shows chat, config, doctor, init, version commands

#### Scenario: Subcommand help works
- **WHEN** running hi chat --help
- **THEN** shows chat-specific options

### Requirement: Chat command starts interactive session
The system SHALL provide a chat command that launches the TUI and connects to agent runtime.

#### Scenario: Chat starts with default model
- **WHEN** running hi chat
- **THEN** TUI launches with default model from config

#### Scenario: Chat accepts model override
- **WHEN** running hi chat --model gpt-4o
- **THEN** session uses specified model

#### Scenario: Chat resumes session
- **WHEN** running hi chat --resume <session-id>
- **THEN** previous conversation restored

### Requirement: Config command for viewing/editing configuration
The system SHALL provide config command to view, get, set, and edit configuration.

#### Scenario: Config view shows all settings
- **WHEN** running hi config view
- **THEN** displays merged config (defaults + user + project)

#### Scenario: Config get retrieves single value
- **WHEN** running hi config get model.default
- **THEN** prints value for that key

#### Scenario: Config set updates user config
- **WHEN** running hi config set model.default claude-3-5-sonnet
- **THEN** ~/.hi/config.yaml updated

#### Scenario: Config edit opens in editor
- **WHEN** running hi config edit
- **THEN** opens user config in $EDITOR

### Requirement: Doctor command for environment diagnostics
The system SHALL provide a doctor command that checks environment and reports issues.

#### Scenario: Doctor checks Python version
- **WHEN** running hi doctor
- **THEN** verifies Python >= 3.12, reports if not

#### Scenario: Doctor checks API keys
- **WHEN** running hi doctor
- **THEN** checks for OPENAI_API_KEY, ANTHROPIC_API_KEY, etc.

#### Scenario: Doctor checks dependencies
- **WHEN** running hi doctor
- **THEN** verifies uv sync completed, no missing deps

### Requirement: Init command for project initialization
The system SHALL provide an init command to set up a new project for hi.

#### Scenario: Init creates .hi directory
- **WHEN** running hi init
- **THEN** creates .hi/config.yaml with defaults

#### Scenario: Init creates example extensions
- **WHEN** running hi init --with-examples
- **THEN** creates example extensions in .hi/extensions/

### Requirement: Version command
The system SHALL display version information.

#### Scenario: Version shows package versions
- **WHEN** running hi version
- **THEN** shows hi version and all package versions

### Requirement: Built-in file operations tools
The system SHALL provide file read, write, and edit tools for the agent.

#### Scenario: File read returns content
- **WHEN** FileReadTool called with path
- **THEN** returns file content with line numbers

#### Scenario: File write creates or overwrites
- **WHEN** FileWriteTool called with path and content
- **THEN** file created/updated, parent dirs created

#### Scenario: File edit applies unified diff
- **WHEN** FileEditTool called with path and diff
- **THEN** diff applied using diff-match-patch, backup created

### Requirement: Bash command execution tool
The system SHALL provide a bash tool for executing shell commands.

#### Scenario: Bash executes command and returns output
- **WHEN** BashTool called with command
- **THEN** returns stdout, stderr, exit_code

#### Scenario: Bash supports timeout
- **WHEN** BashTool called with timeout=30
- **THEN** command killed after 30s if not complete

#### Scenario: Bash streams output in real-time
- **WHEN** long-running command executed
- **THEN** output streamed to callback as it arrives

### Requirement: Grep/content search tool
The system SHALL provide a grep tool for searching file contents.

#### Scenario: Grep finds matches in files
- **WHEN** GrepTool called with pattern
- **THEN** returns matching files with line numbers and context

#### Scenario: Grep respects .gitignore
- **WHEN** searching with default options
- **THEN** pathspec filters ignored files

#### Scenario: Grep supports regex and fixed strings
- **WHEN** pattern provided with --fixed-strings
- **THEN** literal string search performed

### Requirement: Task/sub-agent tool
The system SHALL provide a task tool for spawning sub-agents.

#### Scenario: Task tool launches sub-agent
- **WHEN** TaskTool called with prompt
- **THEN** new agent loop runs with isolated context, returns result

### Requirement: Configuration management with YAML
The system SHALL load configuration from YAML files with layering.

#### Scenario: Config layers merged correctly
- **WHEN** defaults + ~/.hi/config.yaml + .hi/config.yaml present
- **THEN** project overrides user overrides defaults

#### Scenario: Environment variable override
- **WHEN** HI_MODEL_DEFAULT set
- **THEN** env var takes precedence over config file

### Requirement: Extension loading from ~/.hi/extensions/
The system SHALL load user extensions from YAML files in extensions directory.

#### Scenario: Extension discovered and loaded
- **WHEN** .hi/extensions/my-tool.yaml exists
- **THEN** tool registered in ToolManager on startup

#### Scenario: Extension defines tool with schema
- **WHEN** extension YAML has tool spec
- **THEN** tool available to agent with defined parameters