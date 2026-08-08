## ADDED Requirements

### Requirement: Context window overflow detection
The system SHALL detect context window overflow errors from LLM providers and raise ContextWindowExceededError.

#### Scenario: Anthropic token overflow detected
- **WHEN** provider returns error message containing "prompt is too long"
- **THEN** raises ContextWindowExceededError with model context_window info

#### Scenario: OpenAI context window exceeded
- **WHEN** provider returns error containing "exceeds the context window"
- **THEN** raises ContextWindowExceededError

#### Scenario: Google token count overflow
- **WHEN** provider returns error containing "input token count" and "exceeds the maximum"
- **THEN** raises ContextWindowExceededError

#### Scenario: Generic overflow patterns matched
- **WHEN** error message contains "context_length_exceeded" or "too many tokens"
- **THEN** raises ContextWindowExceededError as fallback

#### Scenario: Non-overflow errors not affected
- **WHEN** provider returns a rate limit error (429)
- **THEN** raises RateLimitError, not ContextWindowExceededError

#### Scenario: Overflow error includes model info
- **WHEN** ContextWindowExceededError is raised
- **THEN** error includes context_window and requested_tokens fields when available

### Requirement: Overflow pattern catalog
The system SHALL maintain a catalog of overflow detection patterns covering 20+ provider error formats.

#### Scenario: Pattern covers Anthropic request_too_large
- **WHEN** error contains "request_too_large"
- **THEN** detected as overflow

#### Scenario: Pattern covers Together AI format
- **WHEN** error matches "input (N tokens) is longer than the model's context length (M tokens)"
- **THEN** detected as overflow

#### Scenario: Pattern covers Mistral format
- **WHEN** error contains "too large for model with" and "maximum context length"
- **THEN** detected as overflow

#### Scenario: Pattern covers xAI format
- **WHEN** error matches "maximum prompt length is N"
- **THEN** detected as overflow
