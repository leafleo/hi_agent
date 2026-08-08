"""Skills — SKILL.md loading and system prompt formatting.

Port of pi/packages/agent/src/harness/skills.ts
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from hi_agent.result import Result, ok, err
from hi_agent.env_types import ExecutionEnv, FileInfo, FileError
from hi_agent.utils.truncate import format_size

MAX_NAME_LENGTH = 64
MAX_DESCRIPTION_LENGTH = 1024
IGNORE_FILE_NAMES = [".gitignore", ".ignore", ".fdignore"]


@dataclass
class SkillDiagnostic:
    """Warning produced while loading skills."""
    type: str  # "warning"
    code: str  # "file_info_failed", "list_failed", "read_failed", "parse_failed", "invalid_metadata"
    message: str
    path: str


@dataclass
class SkillFrontmatter:
    name: str | None = None
    description: str | None = None
    disable_model_invocation: bool = False


@dataclass
class Skill:
    """Loaded skill from SKILL.md file."""
    name: str
    description: str
    content: str
    file_path: str
    disable_model_invocation: bool = False


def format_skills_for_system_prompt(skills: list[Skill]) -> str:
    """Format visible skills into system prompt XML block."""
    visible = [s for s in skills if not s.disable_model_invocation]
    if not visible:
        return ""

    lines = [
        "The following skills provide specialized instructions for specific tasks.",
        "Read the full skill file when the task matches its description.",
        "When a skill file references a relative path, resolve it against the skill directory",
        "(parent of SKILL.md / dirname of the path) and use that absolute path in tool commands.",
        "",
        "<available_skills>",
    ]

    for skill in visible:
        lines.append("  <skill>")
        lines.append(f"    <name>{_escape_xml(skill.name)}</name>")
        lines.append(f"    <description>{_escape_xml(skill.description)}</description>")
        lines.append(f"    <location>{_escape_xml(skill.file_path)}</location>")
        lines.append("  </skill>")

    lines.append("</available_skills>")
    return "\n".join(lines)


def format_skill_invocation(skill: Skill, additional_instructions: str | None = None) -> str:
    """Format skill file content with XML wrapper for explicit invocation."""
    skill_block = (
        f'<skill name="{skill.name}" location="{skill.file_path}">\n'
        f"References are relative to {_dirname_env_path(skill.file_path)}.\n\n"
        f"{skill.content}\n</skill>"
    )
    if additional_instructions:
        return f"{skill_block}\n\n{additional_instructions}"
    return skill_block


async def load_skills(
    env: ExecutionEnv, dirs: str | list[str],
) -> tuple[list[Skill], list[SkillDiagnostic]]:
    """Load skills from one or more directories.

    - Traverses directories recursively
    - Loads SKILL.md files
    - Loads direct root .md files as skills
    - Honors .gitignore, .ignore, .fdignore
    - Returns diagnostics for invalid files
    - Missing directories are silently skipped
    """
    skills: list[Skill] = []
    diagnostics: list[SkillDiagnostic] = []

    dir_list = [dirs] if isinstance(dirs, str) else dirs

    for dir_path in dir_list:
        root_info_result = await env.file_info(dir_path)
        if not root_info_result.ok:
            if root_info_result.error.code != "not_found":
                diagnostics.append(SkillDiagnostic(
                    type="warning", code="file_info_failed",
                    message=root_info_result.error.message, path=dir_path,
                ))
            continue

        root_info = root_info_result.value
        ignore_matcher = await _load_ignore_matcher(env, root_info.path, diagnostics, "", root_info.name)
        result = await _load_skills_from_dir(env, root_info.path, True, ignore_matcher, root_info.path, diagnostics)
        skills.extend(result[0])
        diagnostics.extend(result[1])

    return skills, diagnostics


async def load_sourced_skills(
    env: ExecutionEnv,
    inputs: list[dict[str, Any]],
    map_skill: Any = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load skills from source-tagged directories."""
    skills_result: list[dict[str, Any]] = []
    diagnostics_result: list[dict[str, Any]] = []

    for inp in inputs:
        result = await load_skills(env, inp["path"])
        for skill in result[0]:
            mapped = map_skill(skill, inp["source"]) if map_skill else skill
            skills_result.append({"skill": mapped, "source": inp["source"]})
        for diag in result[1]:
            diagnostics_result.append({**diag.__dict__, "source": inp["source"]})

    return skills_result, diagnostics_result


def _escape_xml(value: str) -> str:
    """Escape XML special characters."""
    return (value
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&apos;"))


def _dirname_env_path(path: str) -> str:
    """Get dirname of env path, handling Windows drives."""
    normalized = path.rstrip("/\\")
    sep_idx = max(normalized.rfind("/"), normalized.rfind("\\"))
    if sep_idx == 2 and normalized[1] == ":":
        return normalized[:3]
    return normalized[:sep_idx] if sep_idx > 0 else "/"


async def _load_ignore_matcher(
    env: ExecutionEnv, dir_path: str, diagnostics: list,
    prefix: str, dir_name: str,
) -> set:
    """Load ignore rules from .gitignore/.ignore/.fdignore files.

    Returns a set of patterns (simplified — full implementation would use pathspec).
    """
    patterns: set[str] = set()

    for filename in IGNORE_FILE_NAMES:
        ignore_path_result = await env.join_path([dir_path, filename])
        if not ignore_path_result.ok:
            diagnostics.append(SkillDiagnostic(
                type="warning", code="file_info_failed",
                message=ignore_path_result.error.message, path=dir_path,
            ))
            continue

        ignore_path = ignore_path_result.value
        info_result = await env.file_info(ignore_path)
        if not info_result.ok:
            if info_result.error.code != "not_found":
                diagnostics.append(SkillDiagnostic(
                    type="warning", code="file_info_failed",
                    message=info_result.error.message, path=ignore_path,
                ))
            continue

        if info_result.value.kind != "file":
            continue

        content_result = await env.read_text_file(ignore_path)
        if not content_result.ok:
            diagnostics.append(SkillDiagnostic(
                type="warning", code="read_failed",
                message=content_result.error.message, path=ignore_path,
            ))
            continue

        for line in content_result.value.split("\n"):
            trimmed = line.strip()
            if not trimmed or trimmed.startswith("#"):
                continue
            if not trimmed.startswith("!"):
                prefixed = f"{prefix}{trimmed}" if prefix else trimmed
                patterns.add(prefixed)

    return patterns


def _matches_ignore(path: str, patterns: set) -> bool:
    """Check if a path matches any ignore pattern."""
    # Simplified glob matching
    from pathlib import PurePath
    for pattern in patterns:
        if PurePath(path).match(pattern):
            return True
    return False


async def _load_skills_from_dir(
    env: ExecutionEnv, dir_path: str, include_root: bool,
    ignore_patterns: set, root_dir: str,
    diagnostics: list[SkillDiagnostic],
) -> tuple[list[Skill], list[SkillDiagnostic]]:
    """Recursively load skills from a directory."""
    skills: list[Skill] = []

    # Check for SKILL.md in this directory
    entries_result = await env.list_dir(dir_path)
    if not entries_result.ok:
        diagnostics.append(SkillDiagnostic(
            type="warning", code="list_failed",
            message=entries_result.error.message, path=dir_path,
        ))
        return skills, diagnostics

    entries = entries_result.value

    # First pass: look for SKILL.md
    for entry in entries:
        if entry.name == "SKILL.md":
            skill_result = await _load_skill_from_file(env, entry.path, os.path.basename(dir_path), diagnostics)
            if skill_result:
                skills.append(skill_result)
            return skills, diagnostics  # Only load the first SKILL.md in a directory

    # Second pass: process subdirectories and root .md files
    for entry in sorted(entries, key=lambda e: e.name):
        if entry.name.startswith(".") or entry.name == "node_modules":
            continue

        rel_path = _relative_env_path(root_dir, entry.path)
        ignore_path = f"{rel_path}/" if entry.kind == "directory" else rel_path
        if _matches_ignore(ignore_path, ignore_patterns):
            continue

        if entry.kind == "directory":
            result = await _load_skills_from_dir(
                env, entry.path, False, ignore_patterns, root_dir, diagnostics
            )
            skills.extend(result[0])
            diagnostics.extend(result[1])
        elif entry.kind == "file" and include_root and entry.name.endswith(".md"):
            skill_result = await _load_skill_from_file(env, entry.path, os.path.basename(dir_path), diagnostics)
            if skill_result:
                skills.append(skill_result)

    return skills, diagnostics


async def _load_skill_from_file(
    env: ExecutionEnv, file_path: str, parent_dir_name: str,
    diagnostics: list[SkillDiagnostic],
) -> Skill | None:
    """Load a single skill from a file."""
    raw_result = await env.read_text_file(file_path)
    if not raw_result.ok:
        diagnostics.append(SkillDiagnostic(
            type="warning", code="read_failed",
            message=raw_result.error.message, path=file_path,
        ))
        return None

    parsed = _parse_frontmatter(raw_result.value)
    if parsed is None:
        diagnostics.append(SkillDiagnostic(
            type="warning", code="parse_failed",
            message="Failed to parse frontmatter", path=file_path,
        ))
        return None

    frontmatter = parsed["frontmatter"]
    body = parsed["body"]

    description = frontmatter.get("description")
    for error in _validate_description(description):
        diagnostics.append(SkillDiagnostic(
            type="warning", code="invalid_metadata", message=error, path=file_path,
        ))

    name = frontmatter.get("name", parent_dir_name)
    for error in _validate_name(name, parent_dir_name):
        diagnostics.append(SkillDiagnostic(
            type="warning", code="invalid_metadata", message=error, path=file_path,
        ))

    if not description or not description.strip():
        return None

    return Skill(
        name=name,
        description=description,
        content=body,
        file_path=file_path,
        disable_model_invocation=frontmatter.get("disable-model-invocation", False),
    )


def _parse_frontmatter(content: str) -> dict | None:
    """Parse YAML frontmatter from markdown content."""
    import re
    try:
        import yaml
    except ImportError:
        return None

    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.startswith("---"):
        return {"frontmatter": {}, "body": normalized}

    end_idx = normalized.find("\n---", 3)
    if end_idx == -1:
        return {"frontmatter": {}, "body": normalized}

    yaml_str = normalized[3:end_idx]
    body = normalized[end_idx + 4:].strip()
    frontmatter = yaml.safe_load(yaml_str) or {}

    return {"frontmatter": frontmatter, "body": body}


def _validate_name(name: str, parent_dir_name: str) -> list[str]:
    errors: list[str] = []
    if name != parent_dir_name:
        errors.append(f'name "{name}" does not match parent directory "{parent_dir_name}"')
    if len(name) > MAX_NAME_LENGTH:
        errors.append(f"name exceeds {MAX_NAME_LENGTH} characters ({len(name)})")
    if not re.match(r"^[a-z0-9-]+$", name):
        errors.append("name contains invalid characters (must be lowercase a-z, 0-9, hyphens only)")
    if name.startswith("-") or name.endswith("-"):
        errors.append("name must not start or end with a hyphen")
    if "--" in name:
        errors.append("name must not contain consecutive hyphens")
    return errors


def _validate_description(description: str | None) -> list[str]:
    errors: list[str] = []
    if not description or not description.strip():
        errors.append("description is required")
    elif len(description) > MAX_DESCRIPTION_LENGTH:
        errors.append(f"description exceeds {MAX_DESCRIPTION_LENGTH} characters ({len(description)})")
    return errors


def _relative_env_path(root: str, path: str) -> str:
    """Compute relative path from root to path."""
    normalized_root = root.replace("\\", "/").rstrip("/")
    normalized_path = path.replace("\\", "/").rstrip("/")
    if normalized_path == normalized_root:
        return ""
    if normalized_path.startswith(f"{normalized_root}/"):
        return normalized_path[len(normalized_root) + 1:]
    return normalized_path.lstrip("/")
