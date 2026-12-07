"""Check a new client's intake form against the onboarding checklist.

Usage: python check_intake.py intake.json [--year YYYY]

Prints a JSON object: decision (ready, needs-info or escalate), missing fields,
invalid fields and red flags. --year is the current year (default: today's).

Exit codes:
  0  the form was checked (the decision is in the output)
  1  the file cannot be read or is not a JSON object
"""

import calendar
import datetime
import json
import re
import sys

ENTITY_TYPES = {"sole_prop", "llc", "s_corp", "c_corp", "partnership", "nonprofit"}
SOFTWARE = {"quickbooks_online", "xero", "other", "none"}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EIN = re.compile(r"^\d{2}-\d{7}$")
MONTH_DAY = re.compile(r"^(\d{2})-(\d{2})$")
REQUIRED = [
    "legal_name", "contact_name", "contact_email", "entity_type", "ein", "fiscal_year_end",
    "accounting_software", "bank_accounts", "payroll", "last_return_filed_year",
]


def is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_text(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def valid_month_day(value) -> bool:
    match = MONTH_DAY.match(value) if isinstance(value, str) else None
    if not match:
        return False
    month, day = int(match.group(1)), int(match.group(2))
    # 2024 is a leap year, so 02-29 counts as a real calendar day.
    return 1 <= month <= 12 and 1 <= day <= calendar.monthrange(2024, month)[1]


def problem(field: str, value, year: int) -> str | None:
    """Return what is wrong with a present value, or None if it is valid."""
    if field in ("legal_name", "contact_name"):
        return None if is_text(value) else "must be text"
    if field == "contact_email":
        return None if isinstance(value, str) and EMAIL.match(value) else "is not an email address"
    if field == "entity_type":
        return None if isinstance(value, str) and value in ENTITY_TYPES else f"must be one of {sorted(ENTITY_TYPES)}"
    if field == "ein":
        return None if isinstance(value, str) and EIN.fullmatch(value) else "must look like 12-3456789"
    if field == "fiscal_year_end":
        return None if valid_month_day(value) else "must be a real MM-DD date"
    if field == "accounting_software":
        return None if isinstance(value, str) and value in SOFTWARE else f"must be one of {sorted(SOFTWARE)}"
    if field == "bank_accounts":
        return None if is_int(value) and value >= 1 else "must be a whole number, 1 or more"
    if field in ("payroll", "cash_heavy"):
        return None if isinstance(value, bool) else "must be true or false"
    if field == "last_return_filed_year":
        return None if is_int(value) and value <= year else f"must be a year no later than {year}"
    if field == "related_entities":
        return None if is_int(value) and value >= 0 else "must be a whole number, 0 or more"
    return None


def is_missing(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def review(form: dict, year: int) -> dict:
    missing, invalid = [], []
    for field in REQUIRED:
        if field == "ein" and form.get("entity_type") == "sole_prop" and is_missing(form.get("ein")):
            continue
        value = form.get(field)
        if is_missing(value):
            missing.append(field)
        else:
            issue = problem(field, value, year)
            if issue:
                invalid.append({"field": field, "problem": issue})
    for field in ("cash_heavy", "related_entities"):
        if field in form and not is_missing(form[field]):
            issue = problem(field, form[field], year)
            if issue:
                invalid.append({"field": field, "problem": issue})

    flagged = {item["field"] for item in invalid}
    red_flags = []
    last = form.get("last_return_filed_year")
    if is_int(last) and "last_return_filed_year" not in flagged and last < year - 2:
        red_flags.append("behind on filings")
    if form.get("cash_heavy") is True:
        red_flags.append("cash-heavy business")
    related = form.get("related_entities")
    if is_int(related) and related >= 2:
        red_flags.append("related entities")

    if red_flags:
        decision = "escalate"
    elif missing or invalid:
        decision = "needs-info"
    else:
        decision = "ready"
    return {"decision": decision, "missing": missing, "invalid": invalid, "red_flags": red_flags}


def main(argv: list[str]) -> int:
    # A console that cannot show a character prints "?" instead of crashing.
    sys.stdout.reconfigure(errors="replace")
    args = argv[1:]
    year = datetime.date.today().year
    if "--year" in args:
        at = args.index("--year")
        try:
            year = int(args[at + 1])
        except (IndexError, ValueError):
            print("ERROR usage: --year needs a number")
            return 1
        del args[at:at + 2]
    if len(args) != 1:
        print("ERROR usage: python check_intake.py intake.json [--year YYYY]")
        return 1
    try:
        with open(args[0], encoding="utf-8-sig") as handle:
            form = json.load(handle)
    except OSError as exc:
        print(f"ERROR file: cannot read {args[0]}: {exc.strerror}")
        return 1
    except UnicodeDecodeError:
        print(f"ERROR file: {args[0]} is not UTF-8 text; save it as UTF-8 and run the check again")
        return 1
    except json.JSONDecodeError as exc:
        print(f"ERROR file: not valid JSON ({exc.msg}, line {exc.lineno})")
        return 1
    if not isinstance(form, dict):
        print("ERROR file: the intake form must be a JSON object")
        return 1

    print(json.dumps(review(form, year), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
