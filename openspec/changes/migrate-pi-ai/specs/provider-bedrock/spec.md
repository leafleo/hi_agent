## ADDED Requirements

### Requirement: AWS Bedrock Converse Stream provider
The system SHALL provide a Bedrock provider implementing Converse Stream API.

#### Scenario: Stream chat with Bedrock
- **WHEN** calling provider.stream(messages, model="anthropic.claude-3-5-sonnet-20240620-v1:0")
- **THEN** returns AsyncGenerator using boto3 bedrock-runtime

#### Scenario: Handle tool use in Bedrock
- **WHEN** model returns toolUse in response
- **THEN** parsed to internal ToolCall format

#### Scenario: Use AWS credentials
- **WHEN** no explicit credentials provided
- **THEN** uses boto3 default credential chain (env, profile, IAM role)

#### Scenario: Support inference parameters
- **WHEN** request includes temperature, top_p, top_k
- **THEN** passed to Bedrock inferenceConfig

### Requirement: Bedrock model catalog
The system SHALL provide a model catalog for Bedrock models.

#### Scenario: Catalog includes Anthropic on Bedrock
- **WHEN** loading Bedrock model catalog
- **THEN** includes claude-3-5-sonnet, claude-3-haiku, claude-3-opus model IDs

#### Scenario: Models include region-aware base URLs
- **WHEN** inspecting model config
- **THEN** base_url includes region, provider=bedrock