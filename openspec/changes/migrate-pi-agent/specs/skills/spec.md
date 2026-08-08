# Skills Spec

## Overview

Skills are `SKILL.md` files discovered from directories, loaded with frontmatter
metadata, and injected into the system prompt as XML-formatted blocks.

This is the **agentskills.io** pattern: apps can extend the agent by dropping
SKILL.md files in known directories.

## Public API

```python
@dataclass
class Skill:
    """Loaded skill from a SKILL.md file."""
    name: str          # matches parent directory name (lowercase a-z, 0-9, hyphens)
    description: str   # required, max 1024 chars
    content: str       # full body text (without frontmatter)
    file_path: str     # absolute path to SKILL.md
    disable_model_invocation: bool = False  # excluded from model-visible lists

def format_skills_for_system_prompt(skills: list[Skill]) -> str:
    """Format visible skills into system prompt XML block."""
    # Filters out disable_model_invocation skills
    # Returns empty string if no visible skills

def format_skill_invocation(skill: Skill, additional_instructions: str | None = None) -> str:
    """Format a skill file content with XML wrapper for explicit invocation."""
    # Returns: <skill name="..." location="...">...content...</skill>

async def load_skills(
    env: ExecutionEnv,
    dirs: str | list[str],
) -> tuple[list[Skill], list[SkillDiagnostic]]:
    """Load skills from one or more directories.
    
    - Traverses recursively
    - Loads SKILL.md files
    - Loads direct root .md files as skills
    - Honors .gitignore, .ignore, .fdignore
    - Returns diagnostics for invalid files
    - Missing directories are silently skipped
    """
```

## Loading Rules

```
SKILL.md files:
  1. Must be named exactly "SKILL.md"
  2. Frontmatter (YAML between --- delimiters) parsed for: name, description
  3. name MUST match parent directory name
  4. description REQUIRED (max 1024 chars)
  5. "disable-model-invocation: true" excludes from model-visible lists

Root .md files (when includeRootFiles=true):
  1. Any .md file at the root level
  2. Must have valid frontmatter with name + description
  3. Loaded as skill (same rules as SKILL.md)

Ignore files honoured:
  .gitignore, .ignore, .fdignore
  (parsed line-by-line, comments start with #, ! negates)
```

## Name Validation

```
Valid skill names:
  ✓ lowercase letters, digits, hyphens only
  ✓ must match parent directory name
  ✓ must not start or end with hyphen
  ✓ must not contain consecutive hyphens
  ✓ max 64 characters

Invalid examples:
  "My-Skill" (uppercase)
  "skill--name" (consecutive hyphens)
  "-skill" (starts with hyphen)
  "toolong..." (max 64 chars)
```

## System Prompt Format

```xml
The following skills provide specialized instructions for specific tasks.
Read the full skill file when the task matches its description.
When a skill file references a relative path, resolve it against the skill directory
(parent of SKILL.md / dirname of the path) and use that absolute path in tool commands.

<available_skills>
  <skill>
    <name>arkcli-auth</name>
    <description>arkcli 认证管理：交互式登录、Volc SSO 登录...</description>
    <location>/Users/beibei/.config/opencode/skills/arkcli-auth/SKILL.md</location>
  </skill>
  <skill>
    <name>convert-documents-to-markdown</name>
    <description>Convert Word, PowerPoint, Excel, etc to Markdown...</description>
    <location>/Users/beibei/.agents/skills/convert-documents-to-markdown/SKILL.md</location>
  </skill>
</available_skills>
```

## Prompt Templates

```python
@dataclass
class PromptTemplate:
    """Prompt template for explicit invocation."""
    name: str        # stable ID for lookup
    content: str     # template text with {arg} placeholders
    description: str | None = None  # for command lists/autocomplete
```

## Implementation Notes

- Uses `python-frontmatter` (already a dependency of hi_ai) for YAML frontmatter parsing
- Uses `pathspec` (already a dependency) for .gitignore pattern matching
- Recursive directory traversal with ignore support — similar to `wcmatch` patterns
- The `env.file_info()` resolves symlinks, `env.read_text_file()` reads content

## Diagnostic Codes

```
SkillDiagnosticCode:
  - file_info_failed     (could not stat path)
  - list_failed          (could not list directory)
  - read_failed          (could not read file)
  - parse_failed         (frontmatter parse error)
  - invalid_metadata     (name/description validation)
```
