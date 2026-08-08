## ADDED Requirements

### Requirement: Main TUI application with event loop
The system SHALL provide a main TUI application class running on blessed for keyboard/mouse handling.

#### Scenario: Application starts and renders
- **WHEN** TUIApp.run() called
- **THEN** terminal enters raw mode, renders initial layout, handles events

#### Scenario: Application handles resize
- **WHEN** terminal window resized
- **THEN** layout recalculates and re-renders without crash

#### Scenario: Application exits cleanly
- **WHEN** Ctrl+C or quit command received
- **THEN** terminal restored to normal mode, cleanup performed

### Requirement: Markdown rendering with syntax highlighting
The system SHALL render markdown messages with code block syntax highlighting.

#### Scenario: Markdown parsed and rendered
- **WHEN** message contains markdown
- **THEN** rendered with rich markup: headers, lists, links, tables

#### Scenario: Code blocks highlighted
- **WHEN** code block with language specified
- **THEN** pygments highlights syntax for that language

#### Scenario: Inline code styled
- **WHEN** inline `code` present
- **THEN** rendered with monospace styling distinct from prose

### Requirement: Chat history with virtual scrolling
The system SHALL display conversation history with virtual scrolling for performance.

#### Scenario: Large history renders efficiently
- **WHEN** conversation has 1000+ messages
- **THEN** only visible messages rendered, scrolling smooth

#### Scenario: Auto-scroll to bottom on new message
- **WHEN** new message appended
- **THEN** view scrolls to bottom if user was at bottom

#### Scenario: Manual scroll preserves position
- **WHEN** user scrolls up
- **THEN** new messages don't auto-scroll, indicator shown

### Requirement: Multi-line input area with completions
The system SHALL provide an input area supporting multi-line editing, history, and fuzzy completions.

#### Scenario: Multi-line input with Enter to send
- **WHEN** user types multiple lines
- **THEN** Enter sends, Shift+Enter adds newline

#### Scenario: Command history navigation
- **WHEN** Up/Down pressed in input
- **THEN** cycles through previous commands

#### Scenario: Fuzzy completions for commands
- **WHEN** Tab pressed
- **THEN** rapidfuzz shows matching commands/files

### Requirement: Status bar with model info
The system SHALL display a status bar showing current model, token usage, cost, and connection state.

#### Scenario: Status bar updates in real-time
- **WHEN** token usage changes
- **THEN** status bar reflects new totals without flicker

#### Scenario: Model name displayed
- **WHEN** session starts with model config
- **THEN** status bar shows provider/model

### Requirement: Theme system with multiple themes
The system SHALL support multiple color themes switchable at runtime.

#### Scenario: Default theme applied
- **WHEN** app starts without config
- **THEN** default theme (dark, high contrast) used

#### Scenario: Theme switching
- **WHEN** user selects Dracula theme
- **THEN** all widgets re-render with new colors immediately

#### Scenario: Custom theme definition
- **WHEN** user provides theme config
- **THEN** theme loads from YAML with color palette

### Requirement: Image display support
The system SHALL display images inline in the terminal using term-image.

#### Scenario: Image rendered in chat
- **WHEN** message contains image URL or path
- **THEN** image decoded and displayed in chat history

#### Scenario: Image sizing respects terminal
- **WHEN** image larger than terminal width
- **THEN** scaled down maintaining aspect ratio

### Requirement: Keybinding system with vi/emacs modes
The system SHALL support configurable keybindings with vi and emacs modes.

#### Scenario: Vi mode navigation
- **WHEN** vi mode enabled
- **THEN** j/k navigate, / searches, i enters input

#### Scenario: Emacs mode navigation
- **WHEN** emacs mode enabled
- **THEN** C-n/C-p navigate, C-s searches

#### Scenario: Custom keybinding override
- **WHEN** user defines custom binding in config
- **THEN** custom binding takes precedence