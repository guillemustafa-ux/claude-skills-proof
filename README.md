# Claude Skills that trigger when they should, and check their own work

Three custom Claude Skills for a fictional bookkeeping practice, Acme Bookkeeping. They cover the three tasks job posts keep asking for: **client emails, monthly client reports and intake reviews**.

Each Skill packages the practice's process as instructions, templates, reference files and a checker script. A live eval measures whether Claude Code picks the right Skill for a request, and stays away from the ones it should not touch.

## Results

33 requests, 3 runs each, against two versions of the Skill descriptions:

| | v1: first-draft descriptions | v2: shipped descriptions |
| --- | --- | --- |
| Right Skill on the 21 requests that need one (63 runs) | 60/63 | **63/63** |
| Wrong Skill | 3: a month-end write-up went to `client-email` | **0** |
| Skill fired on the 12 near-misses (36 runs) | 6/36: a newsletter and an office-closure notice to all clients went to `client-email` | **0/36** |

Claude Sonnet 5.5 (`claude-sonnet-5-5`) in Claude Code 2.1.332, run on 7 December 2026, at a total cost of USD 1.09. Every v1 error went to `client-email`, whose v1 description says only that it "writes client emails". The full per-request table is in `evals/results/summary.md`, and the raw runs are next to it.

Read these numbers with the limits below. In particular, the v2 descriptions were written after seeing which kinds of request a vague description catches.

## Quick path

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q          # offline: checkers, Skill structure, eval logic
```

To use the Skills, copy `skills/<name>/` into your project's `.claude/skills/`, or into `~/.claude/skills/` for every project.

## What each Skill does

| Skill | Use it for | Checker it runs | The checker enforces |
| --- | --- | --- | --- |
| `client-email` | Document requests, deadline reminders, overdue invoices, replies to client questions | `scripts/check_email.py` | Subject length, greeting, 40 to 180 words, sign-off, no banned phrases or exclamation marks, written-out dates, `$1,250.00` amounts, no leftover placeholders |
| `monthly-client-report` | The report sent to each client after month-end close | `scripts/check_report.py` | Title format, the five sections in order, a short summary, a well-formed cash table, every attention item has a `by <date>`, no placeholders or exclamation marks |
| `intake-review` | Checking a new client's intake form before onboarding | `scripts/check_intake.py` | Required fields, EIN and date formats, red flags (late filings, cash-heavy, related entities), and the decision: `ready`, `needs-info` or `escalate` |

Two rules hold in all three Skills:

- **Never invent a fact.** A missing name, amount or date becomes a `[[NEEDED: ...]]` marker, and the checker reports it (exit code 2) instead of passing the draft.
- **The script decides, not the model.** For intake reviews, the decision Claude reports is the one `check_intake.py` returns.

## What changed between v1 and v2

The trigger eval compares two sets of `description` lines. That one field is what Claude reads when it decides whether to load a Skill.

| | v1 (first draft) | v2 (shipped) |
| --- | --- | --- |
| Example (`client-email`) | "Writes client emails for Acme Bookkeeping using the practice's templates and voice." | Names the kinds of email, says **"Use whenever"** the user wants to write, answer or rewrite a message to a client, **"even if they do not say 'email'"**, and says **"Do not use"** for internal messages, newsletters, announcements or monthly reports |
| Shape | What the Skill is | What it is, **when to use it**, and **when not to**, naming the sibling Skill that covers the near case |

The v1 lines are in `evals/variants/v1.json`. The v2 lines are the ones in `skills/*/SKILL.md`. `tests/test_skill_structure.py` makes every shipped description keep the "Use when" and "Do not use" parts.

## How the trigger eval works

`evals/cases.json` holds 33 requests:

- **21 positives**, 7 per Skill. Some name the task plainly, others do not (for example "Let Greenleaf Landscaping know we still haven't received their payroll reports").
- **12 near-misses** that sound related but belong to no Skill: an internal team reminder, a newsletter to all clients, a personal budget template, a general question about what an intake form should contain.

For each request, `evals/trigger_eval.py run` starts headless Claude Code (`claude -p`) in a throwaway project that holds only these three Skills. Then it records the model's **first action**: invoke a Skill, call another tool, or answer directly.

Each run is isolated, and runs that break isolation are thrown out:

- An **empty config directory**, so no personal Skills, plugins, memory or login leak in. Claude Code's own bundled Skills stay, as they would for any user.
- The API key reaches Claude Code through an **`apiKeyHelper`** that reads it from the child process's environment. It never touches disk or a command line.
- A run where Claude Code did not load all three Skills, or authenticated some other way, **counts as an error**, never as a miss.
- The runner **refuses to start** if a `CLAUDE.md` sits in any folder above its work directory. On the first attempt, the user profile's `CLAUDE.md` leaked in exactly that way.

Run it yourself (about USD 0.005 per run on Sonnet):

```bash
export ANTHROPIC_API_KEY=...      # PowerShell: $env:ANTHROPIC_API_KEY = "..."
python evals/trigger_eval.py run --variant v1 --runs 3 --out evals/results/v1.json
python evals/trigger_eval.py run --variant v2 --runs 3 --out evals/results/v2.json
python evals/trigger_eval.py report evals/results/v1.json evals/results/v2.json --out evals/results/summary.md
```

Add `--workdir <folder>` if your temp folder sits under a directory with a `CLAUDE.md`.

## Limits

- **The practice is fictional**, and the same person wrote the Skills and the test requests. A real practice's own requests are the better test.
- **v2 was not tested on unseen near-misses.** Its "Do not use" clause names newsletters and announcements, and two near-misses are exactly that. Adding the boundary after a near-miss fires is the method. But a fair score for v2 needs near-misses written after it shipped.
- **One model and three runs per request.** Results are non-deterministic, and another model or Claude Code version can score differently.
- **The eval measures the first action only.** It does not grade the email, report or review Claude writes afterwards; the checker scripts cover that part.
- **This is evidence, not a guarantee.** It shows the method: write the description, measure it against near-misses, and keep the numbers next to the Skills.

## Layout

```text
skills/
  client-email/            SKILL.md, templates/, references/voice.md, scripts/check_email.py
  monthly-client-report/   SKILL.md, templates/report.md, scripts/check_report.py
  intake-review/           SKILL.md, templates/review.md, references/checklist.md, scripts/check_intake.py
evals/
  cases.json               33 requests with the expected Skill (or none)
  variants/v1.json         first-draft descriptions
  trigger_eval.py          live runner and report
  results/                 raw results per variant and summary.md
tests/                     offline tests, run in CI on Ubuntu and Windows
```

## License

MIT. See `LICENSE`.
