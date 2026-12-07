import json

import pytest

from conftest import run_checker

GOOD = {
    "legal_name": "Harbor Cafe LLC",
    "contact_name": "Maria Lopez",
    "contact_email": "maria@harborcafe.example",
    "entity_type": "llc",
    "ein": "12-3456789",
    "fiscal_year_end": "12-31",
    "accounting_software": "quickbooks_online",
    "bank_accounts": 2,
    "payroll": True,
    "last_return_filed_year": 2025,
}


def check(write_file, form, year="2026"):
    path = write_file("intake.json", json.dumps(form))
    result = run_checker("intake-review", "check_intake.py", path, "--year", year)
    return result, (json.loads(result.stdout) if result.returncode == 0 else None)


def without(field):
    form = dict(GOOD)
    del form[field]
    return form


def with_(**changes):
    form = dict(GOOD)
    form.update(changes)
    return form


def test_complete_form_is_ready(write_file):
    result, out = check(write_file, GOOD)
    assert result.returncode == 0, result.stdout
    assert out == {"decision": "ready", "missing": [], "invalid": [], "red_flags": []}


@pytest.mark.parametrize("field", [
    "legal_name", "contact_name", "contact_email", "entity_type", "ein", "fiscal_year_end",
    "accounting_software", "bank_accounts", "payroll", "last_return_filed_year",
])
def test_each_required_field_missing_means_needs_info(write_file, field):
    _, out = check(write_file, without(field))
    assert out["decision"] == "needs-info"
    assert out["missing"] == [field]
    assert out["invalid"] == [] and out["red_flags"] == []


@pytest.mark.parametrize("value", ["", None, "   "])
def test_empty_values_count_as_missing(write_file, value):
    _, out = check(write_file, with_(legal_name=value))
    assert out["missing"] == ["legal_name"]


def test_sole_prop_does_not_need_an_ein(write_file):
    form = without("ein")
    form["entity_type"] = "sole_prop"
    _, out = check(write_file, form)
    assert out["decision"] == "ready"


@pytest.mark.parametrize("field,value", [
    ("contact_email", "maria.harborcafe.example"),
    ("entity_type", "corporation"),
    ("ein", "123456789"),
    ("ein", "12-345678"),
    ("fiscal_year_end", "13-01"),
    ("fiscal_year_end", "02-30"),
    ("fiscal_year_end", "12/31"),
    ("accounting_software", "excel"),
    ("bank_accounts", 0),
    ("bank_accounts", "2"),
    ("bank_accounts", True),
    ("payroll", "yes"),
    ("last_return_filed_year", 2027),
    ("last_return_filed_year", "2025"),
    ("cash_heavy", "no"),
    ("related_entities", -1),
    ("legal_name", 42),
    ("ein", "12-3456789\n"),
    ("entity_type", ["llc"]),
    ("entity_type", {"type": "llc"}),
    ("accounting_software", ["quickbooks_online", "xero"]),
])
def test_each_invalid_value_means_needs_info(write_file, field, value):
    _, out = check(write_file, with_(**{field: value}))
    assert out["decision"] == "needs-info"
    assert [item["field"] for item in out["invalid"]] == [field]
    assert out["missing"] == [] and out["red_flags"] == []


@pytest.mark.parametrize("changes,flag", [
    ({"last_return_filed_year": 2023}, "behind on filings"),
    ({"cash_heavy": True}, "cash-heavy business"),
    ({"related_entities": 2}, "related entities"),
])
def test_each_red_flag_escalates(write_file, changes, flag):
    _, out = check(write_file, with_(**changes))
    assert out["decision"] == "escalate"
    assert out["red_flags"] == [flag]


def test_two_years_back_is_not_behind(write_file):
    _, out = check(write_file, with_(last_return_filed_year=2024))
    assert out["decision"] == "ready"


def test_red_flag_wins_over_missing_fields(write_file):
    form = without("ein")
    form["cash_heavy"] = True
    _, out = check(write_file, form)
    assert out["decision"] == "escalate"
    assert out["missing"] == ["ein"]


def test_a_year_that_is_not_a_number_is_a_usage_error(write_file):
    path = write_file("intake.json", json.dumps(GOOD))
    result = run_checker("intake-review", "check_intake.py", path, "--year", "abc")
    assert result.returncode == 1
    assert result.stdout.startswith("ERROR usage")


@pytest.mark.parametrize("content", ["not json", "[1, 2]", ""])
def test_unreadable_input_exits_1(write_file, content):
    path = write_file("intake.json", content)
    result = run_checker("intake-review", "check_intake.py", path, "--year", "2026")
    assert result.returncode == 1
    assert result.stdout.startswith("ERROR")
