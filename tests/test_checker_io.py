"""File and console handling shared by the three checker scripts.

Windows editors often save UTF-8 with a byte order mark, PowerShell 5.1 writes
UTF-16 by default, and a Windows console cannot print every character. None of
these may crash a checker or change its verdict.
"""

import json

import pytest

from conftest import fired_rules, run_checker
from test_check_email import GOOD as EMAIL
from test_check_intake import GOOD as INTAKE
from test_check_report import GOOD as REPORT

CHECKERS = [
    ("client-email", "check_email.py", "draft.txt", EMAIL, []),
    ("monthly-client-report", "check_report.py", "report.md", REPORT, []),
    ("intake-review", "check_intake.py", "intake.json", json.dumps(INTAKE), ["--year", "2026"]),
]
IDS = [c[0] for c in CHECKERS]


@pytest.mark.parametrize("skill,script,name,good,extra", CHECKERS, ids=IDS)
def test_utf8_with_a_byte_order_mark_is_read_like_plain_utf8(tmp_path, skill, script, name, good, extra):
    path = tmp_path / name
    path.write_text(good, encoding="utf-8-sig")
    result = run_checker(skill, script, str(path), *extra)
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("skill,script,name,good,extra", CHECKERS, ids=IDS)
def test_a_file_that_is_not_utf8_is_a_clean_file_error(tmp_path, skill, script, name, good, extra):
    path = tmp_path / name
    path.write_text(good, encoding="utf-16")
    result = run_checker(skill, script, str(path), *extra)
    assert result.returncode == 1
    assert result.stdout.startswith("ERROR file:"), result.stdout
    assert "UTF-8" in result.stdout
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("skill,script,name,good", [c[:4] for c in CHECKERS[:2]], ids=IDS[:2])
def test_a_character_the_console_cannot_show_does_not_crash_the_report(write_file, skill, script, name, good):
    text = good.replace("Maria", "{客户}") if skill == "client-email" else good.replace("Savings", "{客户}")
    result = run_checker(skill, script, write_file(name, text))
    assert result.returncode == 1
    assert fired_rules(result.stdout) == {"placeholder"}, result.stdout
    assert "Traceback" not in result.stderr
