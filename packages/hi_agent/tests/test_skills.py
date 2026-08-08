"""Tests for skills."""

import os
import pytest
import tempfile

from hi_agent.skills import (
    Skill, load_skills, format_skills_for_system_prompt,
    format_skill_invocation,
)


@pytest.fixture
def temp_skill_dir():
    d = tempfile.mkdtemp()
    skill_dir = os.path.join(d, "test-skill")
    os.makedirs(skill_dir)
    skill_file = os.path.join(skill_dir, "SKILL.md")
    with open(skill_file, "w") as f:
        f.write("""---
name: test-skill
description: A test skill for validation
---

This is the skill content.
""")
    yield d
    # cleanup
    import shutil
    shutil.rmtree(d, ignore_errors=True)


@pytest.fixture
def env():
    from hi_agent.env import AsyncFileSystem
    return AsyncFileSystem()


class TestSkills:
    @pytest.mark.asyncio
    async def test_load_skills_from_dir(self, env, temp_skill_dir):
        skills, _diagnostics = await load_skills(env, temp_skill_dir)
        assert len(skills) == 1
        assert skills[0].name == "test-skill"
        assert skills[0].description == "A test skill for validation"
        assert skills[0].file_path.endswith("SKILL.md")

    @pytest.mark.asyncio
    async def test_format_skills_for_system_prompt(self, env, temp_skill_dir):
        skills, _ = await load_skills(env, temp_skill_dir)
        result = format_skills_for_system_prompt(skills)
        assert "test-skill" in result
        assert "<available_skills>" in result
        assert "<skill>" in result

    @pytest.mark.asyncio
    async def test_format_skill_invocation(self, env, temp_skill_dir):
        skills, _ = await load_skills(env, temp_skill_dir)
        result = format_skill_invocation(skills[0], "Extra instructions")
        assert "test-skill" in result
        assert "Extra instructions" in result

    @pytest.mark.asyncio
    async def test_load_skills_missing_dir(self, env):
        skills, _diagnostics = await load_skills(env, "/nonexistent/path")
        assert len(skills) == 0
