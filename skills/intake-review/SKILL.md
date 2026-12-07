---
name: intake-review
description: Reviews a new client's intake form for Acme Bookkeeping against the onboarding checklist and decides whether onboarding can start, what is missing and what to ask the client. Use when the user shares, pastes or attaches an intake form, onboarding questionnaire or a prospective client's details and wants them checked, reviewed or vetted. Do not use for writing the follow-up email to the client (client-email) or for monthly reports (monthly-client-report).
---

# Intake review

Acme Bookkeeping is a fictional practice used for this demo. Paths below are relative to this Skill's folder.

The decision comes from a script, not from judgment, so that two reviewers never disagree on the same form.

## Steps

1. Save the intake form as JSON, using the field names in `references/checklist.md`. If the user pasted text instead, map it to those fields and leave out anything the text does not state. Never fill a field with a guess.
2. Run the checker:

   ```
   python scripts/check_intake.py intake.json
   ```

   It prints the decision (`ready`, `needs-info` or `escalate`), the missing and invalid fields, and the red flags. Exit 1 means the file is not a JSON object: fix the file, not the result.
3. Write the review with `templates/review.md`. The decision line must be the script's decision. If you think it is wrong, keep it and explain why under "Notes for the team".
4. Write one question to the client for each missing or invalid field, in plain words.
5. If the decision is `escalate`, do not write questions for the red flags: a partner handles those.

If you cannot run code, apply the rules in `references/checklist.md` in the order they are written.
