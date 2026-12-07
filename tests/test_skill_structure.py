"""Structure rules every Skill in skills/ must follow.

The frontmatter limits come from the Agent Skills format; the "Use when" and
"Do not use" rule is this repo's own convention (see README, "What changed
between v1 and v2").
"""

import re
import subprocess
import sys

import pytest

from conftest import SKILLS

SKILL_DIRS = sorted(p for p in SKILLS.iterdir() if p.is_dir())
NAMES = {p.name for p in SKILL_DIRS}
NAME_RE = re.compile(r"^[a-z0-9-]{1,64}$")
PATH_RE = re.compile(r"\b(?:templates|references|scripts)/[\w.-]+")


def parse(skill_dir):
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n"), "SKILL.md must start with a frontmatter block"
    header, _, body = text[4:].partition("\n---\n")
    fields = {}
    for line in header.splitlines():
        key, sep, value = line.partition(":")
        assert sep, f"frontmatter line without a key: {line!r}"
        fields[key.strip()] = value.strip()
    return fields, body


def test_there_are_skills():
    assert len(SKILL_DIRS) == 3


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda p: p.name)
def test_frontmatter(skill_dir):
    fields, _ = parse(skill_dir)
    assert set(fields) == {"name", "description"}
    name, description = fields["name"], fields["description"]
    assert name == skill_dir.name
    assert NAME_RE.match(name)
    assert "anthropic" not in name and "claude" not in name
    assert 1 <= len(description) <= 1024
    assert "<" not in description and ">" not in description


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda p: p.name)
def test_description_says_when_and_when_not(skill_dir):
    description = parse(skill_dir)[0]["description"]
    assert re.search(r"\bUse (when|whenever)\b", description)
    assert "Do not use" in description
    for mentioned in re.findall(r"\(([a-z0-9-]+)(?: covers those)?\)", description):
        assert mentioned in NAMES, f"{mentioned} is not a Skill in this repo"


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda p: p.name)
def test_body_is_short(skill_dir):
    _, body = parse(skill_dir)
    assert len(body.splitlines()) <= 500


@pytest.mark.parametrize("skill_dir", SKILL_DIRS, ids=lambda p: p.name)
def test_every_named_file_exists_and_every_file_is_named(skill_dir):
    _, body = parse(skill_dir)
    named = set(PATH_RE.findall(body))
    on_disk = {
        p.relative_to(skill_dir).as_posix()
        for p in skill_dir.rglob("*")
        if p.is_file() and p.name != "SKILL.md" and "__pycache__" not in p.parts
    }
    assert named, "SKILL.md names no supporting files"
    assert named - on_disk == set(), "named in SKILL.md but missing"
    assert on_disk - named == set(), "on disk but never named in SKILL.md"


@pytest.mark.parametrize(
    "script", sorted(p for d in SKILL_DIRS for p in (d / "scripts").glob("*.py")), ids=lambda p: p.name
)
def test_scripts_explain_usage_when_called_wrong(script):
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert result.returncode == 1
    assert "usage" in result.stdout.lower()
