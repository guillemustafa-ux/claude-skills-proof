"""Check a monthly client report against the Acme Bookkeeping structure.

Usage: python check_report.py report.md

Exit codes:
  0  ready (prints OK)
  1  rule errors (one "ERROR <rule>: ..." line each), or the file cannot be read
  2  no rule errors, but [[NEEDED: ...]] markers remain (one "NEEDED: ..." line each)
"""

import re
import sys

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
SECTIONS = ["Summary", "Cash position", "Needs your attention", "What we did this month", "Next steps"]
TABLE_HEADER = "| Account | Balance at month end |"
NOTHING = "Nothing this month."

NEEDED = re.compile(r"\[\[NEEDED:\s*([^\]]+?)\s*\]\]")
TITLE = re.compile(r"^# Monthly report: .+, (?:" + MONTHS + r") \d{4}$")
MONEY = re.compile(r"-?\$\d{1,3}(?:,\d{3})*\.\d{2}")
WEEKDAYS = "Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday"
# "by April 15", "By Friday, April 10", or "by [[NEEDED: ...]]" when the deadline is unknown.
BY_DATE = re.compile(r"(?i)\bby (?:(?:" + WEEKDAYS + r"),? )?(?:(?:" + MONTHS + r") \d{1,2}\b|(?-i:\[\[NEEDED:))")
# Abbreviations whose period does not end a sentence ("Dr. Patel", "e.g. payroll", "No. 4").
ABBREVIATION = re.compile(r"\b(?:Dr|Mr|Mrs|Ms|Jr|Sr|St|vs|e\.g|i\.e)\.|\bNo\.(?=\s*\d)")
PLACEHOLDER = re.compile(r"\{[^{}]*\}")
# Double brackets left once the valid markers are gone: a mistyped [[NEEDED: ...]].
MARKER = re.compile(r"\[\[[^\[\]\n]*\]\]|\[\[|\]\]")
SEPARATOR = re.compile(r"^\|\s*-+\s*\|\s*-+\s*\|$")


def split_sections(lines: list[str]) -> tuple[list[str], dict[str, list[str]]]:
    order: list[str] = []
    content: dict[str, list[str]] = {}
    current = None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            order.append(current)
            content[current] = []
        elif current is not None and line.strip():
            content[current].append(line.strip())
    return order, content


def check(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    errors: list[tuple[str, str]] = []
    needed = NEEDED.findall(text)
    lines = text.splitlines()
    first = next((line.strip() for line in lines if line.strip()), "")

    if not TITLE.match(first):
        errors.append(("title", "the first line must be '# Monthly report: <client>, <Month> <YYYY>'"))

    order, content = split_sections(lines)
    if order != SECTIONS:
        errors.append(("sections", f"sections must be exactly {SECTIONS}, in that order; found {order}"))

    if "Summary" in content:
        summary = ABBREVIATION.sub(lambda m: m.group(0).replace(".", ""), " ".join(content["Summary"]))
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", summary) if s.strip()]
        if not 1 <= len(sentences) <= 3:
            errors.append(("summary-length", f"the summary has {len(sentences)} sentences; it must have 1 to 3"))

    if "Cash position" in content:
        rows = content["Cash position"]
        if not rows or rows[0] != TABLE_HEADER:
            errors.append(("cash-table", f"the table must start with '{TABLE_HEADER}'"))
        else:
            data = [row for row in rows[1:] if not SEPARATOR.match(row)]
            if not data:
                errors.append(("cash-table", "the table needs at least one account"))
            for row in data:
                cells = [cell.strip() for cell in row.strip("|").split("|")]
                balance = cells[-1] if len(cells) == 2 else ""
                if not (MONEY.fullmatch(balance) or NEEDED.fullmatch(balance)):
                    errors.append(("cash-table", f"balance '{balance}' must look like $1,234.56 or -$1,234.56"))

    if "Needs your attention" in content:
        items = content["Needs your attention"]
        if items != [NOTHING]:
            if not items or not all(item.startswith("- ") for item in items):
                errors.append(("attention", f"list the items as bullets, or write exactly '{NOTHING}'"))
            else:
                for item in items:
                    if not BY_DATE.search(item):
                        errors.append(("attention", f"'{item}' needs a deadline such as 'by April 15'"))

    for name in ("What we did this month", "Next steps"):
        if name in content and not any(item.startswith("- ") for item in content[name]):
            errors.append(("bullets", f"'{name}' needs at least one bullet"))

    for match in PLACEHOLDER.findall(text):
        errors.append(("placeholder", f"unfilled placeholder {match}"))

    for match in MARKER.findall(NEEDED.sub("", text)):
        errors.append(("marker", f"malformed marker '{match}'; write [[NEEDED: what is missing]]"))

    if "!" in text:
        errors.append(("exclamation", "remove the exclamation marks"))

    return errors, needed


def main(argv: list[str]) -> int:
    # A console that cannot show a character prints "?" instead of crashing.
    sys.stdout.reconfigure(errors="replace")
    if len(argv) != 2:
        print("usage: python check_report.py report.md")
        return 1
    try:
        with open(argv[1], encoding="utf-8-sig") as handle:
            text = handle.read()
    except OSError as exc:
        print(f"ERROR file: cannot read {argv[1]}: {exc.strerror}")
        return 1
    except UnicodeDecodeError:
        print(f"ERROR file: {argv[1]} is not UTF-8 text; save it as UTF-8 and run the check again")
        return 1

    errors, needed = check(text)
    for rule, message in errors:
        print(f"ERROR {rule}: {message}")
    for fact in needed:
        print(f"NEEDED: {fact}")
    if errors:
        return 1
    if needed:
        return 2
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
