---
name: client-email
description: Drafts emails from Acme Bookkeeping to its clients in the practice's voice - requests for missing documents, deadline reminders, overdue invoice follow-ups and replies to client questions. Use whenever the user wants to write, draft, answer or rewrite a message to one of the practice's clients, even if they do not say "email". Do not use for internal team messages, newsletters or announcements sent to many clients, or monthly reports (monthly-client-report covers those).
---

# Client email

Acme Bookkeeping is a fictional practice used for this demo. Paths below are relative to this Skill's folder.

## Steps

1. Pick the email type and open its template:
   - missing documents: `templates/document-request.md`
   - deadline reminder: `templates/deadline-reminder.md`
   - overdue invoice: `templates/overdue-invoice.md`
   - anything else, such as a reply to a client's question: `templates/general-reply.md`
2. Follow the voice rules in `references/voice.md`.
3. Use only facts the user gave you: names, amounts, dates, document names. Never invent one. Where a fact is missing, write `[[NEEDED: what is missing]]` in its place and keep going.
4. Save the draft to a text file and run the checker on it:

   ```
   python scripts/check_email.py draft.txt
   ```

   - exit 0: the draft is ready;
   - exit 1: fix every error it lists, then run it again;
   - exit 2: only missing facts remain.

   If you cannot run code, check the draft against the checklist at the end of `references/voice.md` yourself.
5. Reply with the draft, then one line per missing fact. Never delete a `[[NEEDED: ...]]` marker or make up a value to get a clean check.
