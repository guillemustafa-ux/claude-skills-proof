import pytest

from conftest import fired_rules, run_checker

GOOD = """Subject: Two bank statements missing for March

Hi Maria,

We are closing your March books and two statements are still missing: the Chase checking statement and the Amex card statement for March. Could you upload both to the client portal by Friday, April 10? Once they arrive we can finish the reconciliation and send your monthly report the following week.

If either account was closed in March, reply with the closing date and we will note it instead. The March fee of $1,250.00 is unchanged.

Best regards,
Dana Lee
Acme Bookkeeping
"""

LONG_PARAGRAPH = (
    "We reviewed every transaction on the account and matched each one to a receipt or an invoice. "
) * 12


def run(write_file, text):
    return run_checker("client-email", "check_email.py", write_file("draft.txt", text))


def test_good_email_passes(write_file):
    result = run(write_file, GOOD)
    assert result.returncode == 0, result.stdout
    assert result.stdout.strip() == "OK"


# Each case breaks exactly one rule; the checker must report that rule and no other.
BAD_CASES = [
    ("subject", lambda t: t.replace("Subject: Two bank statements missing for March\n", "")),
    ("subject", lambda t: t.replace("Two bank statements missing for March", "Two bank statements missing for March " + "and other things " * 4)),
    ("greeting", lambda t: t.replace("Hi Maria,", "Dear Maria,")),
    ("greeting", lambda t: t.replace("Hi Maria,", "Hello there,")),
    ("signoff", lambda t: t.replace("Best regards,", "Cheers,")),
    ("signoff", lambda t: t.replace("Dana Lee\nAcme Bookkeeping\n", "Dana Lee\n")),
    ("length", lambda t: t.split("Hi Maria,")[0] + "Hi Maria,\n\nPlease send the statements.\n\nBest regards,\nDana Lee\nAcme Bookkeeping\n"),
    ("length", lambda t: t.replace("If either account", LONG_PARAGRAPH + "\n\nIf either account")),
    ("banned-phrase", lambda t: t.replace("We are closing", "I hope this email finds you well. We are closing")),
    ("banned-phrase", lambda t: t.replace("by Friday, April 10?", "ASAP?")),
    ("banned-phrase", lambda t: t.replace("Could you upload", "Could you kindly upload")),
    ("exclamation", lambda t: t.replace("note it instead.", "note it instead!")),
    ("placeholder", lambda t: t.replace("Maria", "{client_first_name}")),
    ("placeholder", lambda t: t.replace("Chase checking statement", "[bank name] statement")),
    ("numeric-date", lambda t: t.replace("Friday, April 10", "04/10")),
    ("numeric-date", lambda t: t.replace("Friday, April 10", "10/4/2026")),
    ("amount-format", lambda t: t.replace("$1,250.00", "$1250")),
    ("amount-format", lambda t: t.replace("$1,250.00", "$1,250")),
]


@pytest.mark.parametrize("rule,breaker", BAD_CASES, ids=[f"{r}-{i}" for i, (r, _) in enumerate(BAD_CASES)])
def test_each_rule_fails_on_its_own(write_file, rule, breaker):
    broken = breaker(GOOD)
    assert broken != GOOD, "the case did not change the draft"
    result = run(write_file, broken)
    assert result.returncode == 1, result.stdout
    assert fired_rules(result.stdout) == {rule}, result.stdout


def test_missing_fact_marker_exits_2_and_lists_it(write_file):
    result = run(write_file, GOOD.replace("Friday, April 10", "[[NEEDED: due date]]"))
    assert result.returncode == 2, result.stdout
    assert "NEEDED: due date" in result.stdout
    assert "ERROR" not in result.stdout


def test_marker_in_greeting_is_not_a_greeting_error(write_file):
    result = run(write_file, GOOD.replace("Hi Maria,", "Hi [[NEEDED: client first name]],"))
    assert result.returncode == 2, result.stdout
    assert "NEEDED: client first name" in result.stdout


def test_rule_errors_win_over_missing_facts(write_file):
    text = GOOD.replace("Friday, April 10", "[[NEEDED: due date]]").replace("note it instead.", "note it instead!")
    result = run(write_file, text)
    assert result.returncode == 1
    assert fired_rules(result.stdout) == {"exclamation"}
    assert "NEEDED: due date" in result.stdout


# Only [[NEEDED: what is missing]] stands in for a fact. Any other form is an
# error, so a mistyped marker cannot pass as a clean draft.
MALFORMED_MARKERS = [
    "[[NEEDED]]",
    "[[needed: due date]]",
    "[[NEEDED:]]",
    "[[ NEEDED: due date ]]",
    "[[NEEDED: due date",
    "[[NEEDED: due date]",
    "NEEDED: due date]]",
]


@pytest.mark.parametrize("marker", MALFORMED_MARKERS)
def test_a_malformed_marker_is_an_error(write_file, marker):
    result = run(write_file, GOOD.replace("Friday, April 10", marker))
    assert result.returncode == 1, result.stdout
    assert fired_rules(result.stdout) == {"marker"}, result.stdout
    assert "write [[NEEDED: what is missing]]" in result.stdout
    assert not any(line.startswith("NEEDED:") for line in result.stdout.splitlines())


def test_large_amount_with_separators_is_fine(write_file):
    result = run(write_file, GOOD.replace("$1,250.00", "$12,345,678.90"))
    assert result.returncode == 0, result.stdout


@pytest.mark.parametrize("phrase", ["open 24/7", "a 50/50 split"])
def test_slashes_that_cannot_be_a_date_are_not_flagged(write_file, phrase):
    result = run(write_file, GOOD.replace("The March fee", f"The portal is {phrase} now. The March fee"))
    assert result.returncode == 0, result.stdout


def test_a_short_request_of_24_words_is_long_enough(write_file):
    body = ("Could you upload the Chase checking statement for March to the client portal by Friday, April 10? "
            "We need it to finish your reconciliation.")
    text = GOOD.split("Hi Maria,")[0] + f"Hi Maria,\n\n{body}\n\nBest regards,\nDana Lee\nAcme Bookkeeping\n"
    result = run(write_file, text)
    assert result.returncode == 0, result.stdout


def test_missing_file_is_a_usage_error(tmp_path):
    result = run_checker("client-email", "check_email.py", str(tmp_path / "nope.txt"))
    assert result.returncode == 1
    assert "cannot read" in result.stdout.lower()
