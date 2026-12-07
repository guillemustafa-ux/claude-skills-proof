---
name: monthly-client-report
description: Writes the monthly report Acme Bookkeeping sends each client after month-end close - summary, cash position, items needing the client's attention, work done and next steps. Use when the user asks for a client's monthly report, month-end summary or monthly status update, or pastes month-end figures to be written up for a client. Do not use for one-off emails to a client (client-email) or for reviewing a new client's intake form (intake-review).
---

# Monthly client report

Acme Bookkeeping is a fictional practice used for this demo. Paths below are relative to this Skill's folder.

## Steps

1. Copy the structure of `templates/report.md` exactly: the title line and the five sections, in that order, with no extra sections.
2. Fill it only with what the user gave you: figures, account names, dates, what was done. Never invent a figure. Where one is missing, write `[[NEEDED: what is missing]]`.
3. Section rules:
   - **Summary:** one to three sentences. The most important fact first.
   - **Cash position:** one table row per account, balances as `$21,430.55`, negative balances as `-$3,212.40`.
   - **Needs your attention:** each item says what the client must do and by when (`by April 15`). If the user gave no deadline, write `by [[NEEDED: deadline]]`. If there is nothing, write exactly `Nothing this month.`
   - **What we did this month** and **Next steps:** at least one bullet each.
   - No exclamation marks.
4. Save the report to a file and run the checker:

   ```
   python scripts/check_report.py report.md
   ```

   - exit 0: the report is ready;
   - exit 1: fix every error it lists, then run it again;
   - exit 2: only missing figures remain.

   If you cannot run code, check the section rules above by hand.
5. Reply with the report, then one line per missing figure. Never delete a `[[NEEDED: ...]]` marker or make up a number to get a clean check.
