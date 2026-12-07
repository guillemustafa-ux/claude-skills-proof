import pytest

from conftest import fired_rules, run_checker

GOOD = """# Monthly report: Harbor Cafe LLC, March 2026

## Summary
March closed with revenue of $48,210.00, up 6% on February. Cash is healthy at month end. One payroll tax notice needs your signature.

## Cash position
| Account | Balance at month end |
|---|---|
| Operating checking | $21,430.55 |
| Savings | $40,000.00 |
| Credit card | -$3,212.40 |

## Needs your attention
- Sign the Q1 payroll tax notice in the portal, by April 15.

## What we did this month
- Reconciled both bank accounts and the credit card.
- Recorded the new espresso machine as equipment, not an expense.

## Next steps
- Close the April books by May 8.
"""


def run(write_file, text):
    return run_checker("monthly-client-report", "check_report.py", write_file("report.md", text))


def test_good_report_passes(write_file):
    result = run(write_file, GOOD)
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip() == "OK"


def test_nothing_this_month_is_accepted(write_file):
    text = GOOD.replace("- Sign the Q1 payroll tax notice in the portal, by April 15.", "Nothing this month.")
    result = run(write_file, text)
    assert result.returncode == 0, result.stdout


BAD_CASES = [
    ("title", lambda t: t.replace("# Monthly report: Harbor Cafe LLC, March 2026", "# Report for Harbor Cafe")),
    ("title", lambda t: t.replace("March 2026", "Marchh 2026")),
    ("sections", lambda t: t.replace("## Next steps\n- Close the April books by May 8.\n", "")),
    ("sections", lambda t: t.replace("## Summary", "## Overview")),
    ("sections", lambda t: t + "\n## Fun facts\n- We like coffee.\n"),
    ("sections", lambda t: t.replace(
        "## What we did this month\n- Reconciled both bank accounts and the credit card.\n- Recorded the new espresso machine as equipment, not an expense.\n\n## Next steps\n- Close the April books by May 8.\n",
        "## Next steps\n- Close the April books by May 8.\n\n## What we did this month\n- Reconciled both bank accounts and the credit card.\n- Recorded the new espresso machine as equipment, not an expense.\n",
    )),
    ("summary-length", lambda t: t.replace("One payroll tax notice needs your signature.", "One payroll tax notice needs your signature. Sales tax was filed. Payroll ran twice.")),
    ("summary-length", lambda t: t.replace(
        "March closed with revenue of $48,210.00, up 6% on February. Cash is healthy at month end. One payroll tax notice needs your signature.", "")),
    ("cash-table", lambda t: t.replace("| Account | Balance at month end |", "| Account | Balance |")),
    ("cash-table", lambda t: t.replace("$21,430.55", "21430.55")),
    ("cash-table", lambda t: t.replace("-$3,212.40", "($3,212.40)")),
    ("cash-table", lambda t: t.replace("| Operating checking | $21,430.55 |\n| Savings | $40,000.00 |\n| Credit card | -$3,212.40 |\n", "")),
    ("attention", lambda t: t.replace(", by April 15.", " soon.")),
    ("attention", lambda t: t.replace("- Sign the Q1 payroll tax notice in the portal, by April 15.", "")),
    ("bullets", lambda t: t.replace("- Close the April books by May 8.", "We will close April.")),
    ("bullets", lambda t: t.replace(
        "- Reconciled both bank accounts and the credit card.\n- Recorded the new espresso machine as equipment, not an expense.\n", "")),
    ("placeholder", lambda t: t.replace("Savings", "{account name}")),
    ("exclamation", lambda t: t.replace("Cash is healthy at month end.", "Cash is healthy at month end!")),
]


@pytest.mark.parametrize("rule,breaker", BAD_CASES, ids=[f"{r}-{i}" for i, (r, _) in enumerate(BAD_CASES)])
def test_each_rule_fails_on_its_own(write_file, rule, breaker):
    broken = breaker(GOOD)
    assert broken != GOOD, "the case did not change the report"
    result = run(write_file, broken)
    assert result.returncode == 1, result.stdout
    assert fired_rules(result.stdout) == {rule}, result.stdout


def test_missing_figure_marker_exits_2(write_file):
    result = run(write_file, GOOD.replace("$40,000.00", "[[NEEDED: savings balance]]"))
    assert result.returncode == 2, result.stdout
    assert "NEEDED: savings balance" in result.stdout
    assert "ERROR" not in result.stdout


def test_missing_file_is_a_usage_error(tmp_path):
    result = run_checker("monthly-client-report", "check_report.py", str(tmp_path / "nope.md"))
    assert result.returncode == 1
    assert "cannot read" in result.stdout.lower()
