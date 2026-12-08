"""Check a client email draft against the Acme Bookkeeping voice rules.

Usage: python check_email.py draft.txt

Exit codes:
  0  ready to send (prints OK)
  1  rule errors (one "ERROR <rule>: ..." line each), or the file cannot be read
  2  no rule errors, but [[NEEDED: ...]] markers remain (one "NEEDED: ..." line each)
"""

import re
import sys

MAX_SUBJECT = 70
MIN_WORDS, MAX_WORDS = 20, 180
PRACTICE = "Acme Bookkeeping"
BANNED = [
    "i hope this email finds you well",
    "i hope you are doing well",
    "just checking in",
    "just following up",
    "per my last email",
    "as per",
    "kindly",
    "asap",
    "do not hesitate to",
    "please be advised",
    "at your earliest convenience",
]

NEEDED = re.compile(r"\[\[NEEDED:\s*([^\]]+?)\s*\]\]")
GREETING = re.compile(r"^Hi [^,]+,$")
PLACEHOLDER = re.compile(r"\{[^{}]*\}|(?<!\[)\[(?!\[)[^\[\]]+\](?!\])")
# Double brackets left once the valid markers are gone: a mistyped [[NEEDED: ...]].
MARKER = re.compile(r"\[\[[^\[\]\n]*\]\]|\[\[|\]\]")
# Month/day, as US clients read it; "24/7" and "50/50" cannot be dates and are left alone.
NUMERIC_DATE = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/\d{2,4})?\b")
AMOUNT = re.compile(r"\$\s?\d[\d,]*(?:\.\d+)?")
GOOD_AMOUNT = re.compile(r"\$\d{1,3}(?:,\d{3})*\.\d{2}")


def check(text: str) -> tuple[list[tuple[str, str]], list[str]]:
    errors: list[tuple[str, str]] = []
    needed = NEEDED.findall(text)
    # A marker stands in for a fact; the rules judge the text around it.
    plain = NEEDED.sub("Needed", text)
    lines = [line.strip() for line in plain.splitlines() if line.strip()]

    i = 0
    if lines and lines[0].startswith("Subject:"):
        subject = lines[0][len("Subject:"):].strip()
        if not subject:
            errors.append(("subject", "the subject line is empty"))
        elif len(subject) > MAX_SUBJECT:
            errors.append(("subject", f"subject is {len(subject)} characters; the limit is {MAX_SUBJECT}"))
        i = 1
    else:
        errors.append(("subject", "the first line must be 'Subject: ...'"))

    greeting_ok = i < len(lines) and GREETING.match(lines[i]) is not None
    if not greeting_ok:
        found = lines[i] if i < len(lines) else "nothing"
        errors.append(("greeting", f"expected 'Hi <first name>,' and found '{found}'"))
    body_start = i + 1

    tail = lines[-3:]
    signoff_ok = len(tail) == 3 and tail[0] == "Best regards," and tail[1] and tail[1] != PRACTICE and tail[2] == PRACTICE
    if not signoff_ok:
        errors.append(("signoff", f"the last three lines must be 'Best regards,', the sender's name and '{PRACTICE}'"))

    if "Best regards," in lines[body_start:]:
        body_end = body_start + lines[body_start:].index("Best regards,")
    else:
        body_end = len(lines)
    words = len(" ".join(lines[body_start:body_end]).split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        errors.append(("length", f"the body has {words} words; it must have {MIN_WORDS} to {MAX_WORDS}"))

    lowered = plain.lower()
    for phrase in BANNED:
        if re.search(r"\b" + re.escape(phrase) + r"\b", lowered):
            errors.append(("banned-phrase", f"'{phrase}' is on the list in references/voice.md"))

    if "!" in plain:
        errors.append(("exclamation", "remove the exclamation marks"))

    for match in PLACEHOLDER.findall(plain):
        errors.append(("placeholder", f"unfilled placeholder {match}"))

    for match in MARKER.findall(plain):
        errors.append(("marker", f"malformed marker '{match}'; write [[NEEDED: what is missing]]"))

    for match in NUMERIC_DATE.finditer(plain):
        month, day = int(match.group(1)), int(match.group(2))
        if 1 <= month <= 12 and 1 <= day <= 31:
            errors.append(("numeric-date", f"write the date out instead of '{match.group(0)}'"))

    for match in AMOUNT.findall(plain):
        if not GOOD_AMOUNT.fullmatch(match):
            errors.append(("amount-format", f"write '{match}' as $1,250.00"))

    return errors, needed


def main(argv: list[str]) -> int:
    # A console that cannot show a character prints "?" instead of crashing.
    sys.stdout.reconfigure(errors="replace")
    if len(argv) != 2:
        print("usage: python check_email.py draft.txt")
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
