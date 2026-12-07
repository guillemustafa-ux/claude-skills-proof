import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"


def run_checker(skill: str, script: str, *args: str) -> subprocess.CompletedProcess:
    """Run a Skill's script the way Claude would: as a separate process."""
    return subprocess.run(
        [sys.executable, str(SKILLS / skill / "scripts" / script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def fired_rules(stdout: str) -> set[str]:
    """Rule ids from lines like 'ERROR subject: ...'."""
    rules = set()
    for line in stdout.splitlines():
        if line.startswith("ERROR "):
            rules.add(line[len("ERROR "):].split(":", 1)[0])
    return rules


@pytest.fixture
def write_file(tmp_path):
    def _write(name: str, text: str) -> str:
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    return _write
