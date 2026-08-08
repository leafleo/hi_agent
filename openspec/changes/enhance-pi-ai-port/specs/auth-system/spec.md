## ADDED Requirements

### Requirement: Credential store interface
The system SHALL provide an async credential store interface for reading, writing, and deleting provider credentials.

#### Scenario: Read stored credential
- **WHEN** calling `credential_store.read("openai")`
- **THEN** returns the stored Credential (ApiKeyCredential or OAuthCredential) or None if not stored

#### Scenario: Modify credential with serialization
- **WHEN** calling `credential_store.modify("openai", fn)` concurrently from two coroutines
- **THEN** fn executes serially per provider (second call sees the result of the first)

#### Scenario: Delete credential
- **WHEN** calling `credential_store.delete("openai")`
- **THEN** removes the stored credential for that provider

#### Scenario: List credential metadata
- **WHEN** calling `credential_store.list()`
- **THEN** returns list of {providerId, type} without exposing secret key values

### Requirement: File-based credential storage
The system SHALL provide a file-backed CredentialStore using auth.json with filelock for cross-process safety.

#### Scenario: Auth file created with 0600 permissions
- **WHEN** writing the first credential to a non-existent auth.json
- **THEN** file is created with mode 0600 and parent directory with mode 0700

#### Scenario: Concurrent writes are serialized
- **WHEN** two processes write to the same auth.json simultaneously
- **THEN** filelock ensures writes are serialized, no data loss

#### Scenario: Missing auth file returns empty
- **WHEN** reading from a non-existent auth.json
- **THEN** returns None (no error raised)

#### Scenario: Malformed auth.json preserves last valid snapshot
- **WHEN** auth.json becomes corrupted between reads
- **THEN** the store retains the last valid in-memory data and does not crash

### Requirement: Environment variable API key discovery
The system SHALL discover API keys from environment variables for each known provider.

#### Scenario: OpenAI API key from env
- **WHEN** calling `get_env_api_key("openai")` with `OPENAI_API_KEY` set in environment
- **THEN** returns the value of `OPENAI_API_KEY`

#### Scenario: Anthropic API key from multiple env vars
- **WHEN** calling `get_env_api_key("anthropic")` with `ANTHROPIC_API_KEY` set
- **THEN** returns the value, checking ANTHROPIC_AUTH_TOKEN, ANTHROPIC_OAUTH_TOKEN, ANTHROPIC_API_KEY in order (skipping ANTHROPIC_AUTH_TOKEN for request auth)

#### Scenario: Unknown provider returns None
- **WHEN** calling `get_env_api_key("unknown-provider")`
- **THEN** returns None

#### Scenario: Empty env var is ignored
- **WHEN** `OPENAI_API_KEY` is set to empty string
- **THEN** `get_env_api_key("openai")` returns None

### Requirement: Ambient credential detection
The system SHALL detect ambient credentials for AWS Bedrock and Google Vertex without explicit API keys.

#### Scenario: AWS Bedrock via profile
- **WHEN** calling `get_env_api_key("amazon-bedrock")` with `AWS_PROFILE` set
- **THEN** returns "<authenticated>" marker indicating ambient credentials available

#### Scenario: AWS Bedrock via IAM keys
- **WHEN** `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` are both set
- **THEN** `get_env_api_key("amazon-bedrock")` returns "<authenticated>"

#### Scenario: Google Vertex via ADC
- **WHEN** `GOOGLE_APPLICATION_CREDENTIALS` points to an existing file
- **THEN** `get_env_api_key("google-vertex")` returns "<authenticated>"

#### Scenario: Google Vertex via default ADC path
- **WHEN** `~/.config/gcloud/application_default_credentials.json` exists
- **THEN** `get_env_api_key("google-vertex")` returns "<authenticated>"

### Requirement: Command-style API key resolution
The system SHALL support command-style API keys in the format `"cmd:<command>"` that execute a shell command to retrieve the key.

#### Scenario: Execute command to get API key
- **WHEN** credential key is `"cmd:op read anthropic-key"`
- **THEN** system executes `op read anthropic-key` via subprocess and returns stdout as the API key

#### Scenario: Command execution timeout
- **WHEN** command takes longer than 30 seconds
- **THEN** execution is cancelled and raises an error

#### Scenario: Plain string key returned as-is
- **WHEN** credential key is `"sk-abc123"`
- **THEN** returns `"sk-abc123"` directly without command execution

### Requirement: Auth resolution pipeline
The system SHALL resolve provider auth through a priority chain: explicit override > stored credential > environment variable > ambient detection.

#### Scenario: Explicit override takes precedence
- **WHEN** calling `resolve_provider_auth(provider, credentials, context, overrides={"api_key": "sk-override"})`
- **THEN** returns AuthResult with api_key="sk-override" and source="override"

#### Scenario: Stored credential wins over env
- **WHEN** provider has a stored api_key credential AND `OPENAI_API_KEY` is set in env
- **THEN** returns the stored credential's key with source="stored credential"

#### Scenario: Env fallback when no stored credential
- **WHEN** provider has no stored credential AND `OPENAI_API_KEY` is set
- **THEN** returns env value with source="OPENAI_API_KEY"

#### Scenario: Returns None when unconfigured
- **WHEN** provider has no stored credential, no env var, and no ambient credentials
- **THEN** returns None

#### Scenario: Command-style stored key is resolved
- **WHEN** stored credential key is `"cmd:op read key"` and resolve_provider_auth is called
- **THEN** returns AuthResult with the command's output as api_key

### Requirement: Auth context for environment access
The system SHALL provide an injectable AuthContext for environment variable and file existence checks, enabling testability.

#### Scenario: Default auth context reads process.env
- **WHEN** using default AuthContext and calling `ctx.env("OPENAI_API_KEY")`
- **THEN** returns the value from os.environ

#### Scenario: Default auth context checks file existence
- **WHEN** calling `ctx.file_exists("~/.config/gcloud/application_default_credentials.json")`
- **THEN** expands ~ to home directory and returns True if file exists

#### Scenario: Custom auth context for testing
- **WHEN** injecting a mock AuthContext with predefined env values
- **THEN** resolve_provider_auth uses the injected values instead of real environment
