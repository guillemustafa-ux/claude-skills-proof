# Three custom Claude Skills for a bookkeeping practice, with a trigger eval

Three custom Claude Skills for a fictional bookkeeping practice, Acme Bookkeeping. They cover the three tasks job posts keep asking for: **client emails, monthly client reports and intake reviews**.

Each Skill packages the practice's process as instructions, templates, reference files and a checker script. A live eval measures whether Claude Code picks the right Skill as its first action, and leaves alone the requests that no Skill covers.

## Results

33 requests, 3 runs each, against two versions of the Skill descriptions. Each run is scored on Claude's **first action** only: invoking a Skill, calling another tool, or answering.

| | v1: one-line baseline | v2: shipped descriptions |
| --- | --- | --- |
| Right Skill as the first action, on the 21 requests that need one (63 runs) | 60/63 | **63/63** |
| Wrong Skill as the first action | 3: a month-end write-up went to `client-email` | **0** |
| A Skill as the first action on the 12 near-misses (36 runs) | 6/36: a newsletter and an office-closure notice to all clients went to `client-email` | **0/36** |

Claude Sonnet 5.5 (`claude-sonnet-5-5`) in Claude Code 2.1.332, run on 7 December 2026. The 9 v1 errors come from 3 requests, each wrong in all 3 runs, and all 9 went to `client-email`, whose v1 description says only that it "writes client emails". The full per-request table is in `evals/results/summary.md`, and the raw runs are next to it.

Three near-misses started with another tool in some runs, so what Claude did next was not observed. In v2, the newsletter request started with a `Glob` file search in all 3 runs. In v1, the year-end checklist request started with `Glob` twice and `Write` once, and the Python function request started with `Write` once. These runs count as a correct skip here, although Claude may have loaded a Skill later in them.

Read these numbers with the limits below.

## Quick path

Needs Python 3.10 or later (`python3` on macOS and Linux).

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q          # offline: checkers, Skill structure, eval logic
```

To use the Skills, copy `skills/<name>/` into your project's `.claude/skills/`, or into `~/.claude/skills/` for every project.

## What each Skill does

| Skill | Use it for | Checker it runs | The checker enforces |
| --- | --- | --- | --- |
| `client-email` | Document requests, deadline reminders, overdue invoices, replies to client questions | `scripts/check_email.py` | Subject length, greeting, 20 to 180 words, sign-off, no banned phrases or exclamation marks, written-out dates, `$1,250.00` amounts, no leftover placeholders or malformed markers |
| `monthly-client-report` | The report sent to each client after month-end close | `scripts/check_report.py` | Title format, the five sections in order, a short summary, a well-formed cash table, every attention item has a `by <date>` (or `by [[NEEDED: ...]]`), no placeholders, malformed markers or exclamation marks |
| `intake-review` | Checking a new client's intake form before onboarding | `scripts/check_intake.py` | Required fields, EIN and date formats, red flags (late filings, cash-heavy, related entities), and the decision: `ready`, `needs-info` or `escalate` |

Two rules are written into the Skills:

- **Never invent a fact.** In an email or a report, a missing name, amount or date becomes a `[[NEEDED: ...]]` marker, and the checker reports it (exit code 2) instead of passing the draft. A marker in any other form, such as `[[NEEDED]]` or `[[needed: ...]]`, is an error (exit code 1). In an intake review, a missing or invalid field makes the decision `needs-info`.
- **The script decides, not the model.** For intake reviews, `SKILL.md` tells Claude to report the decision that `check_intake.py` returns.

The checkers are tested on their own. Whether Claude follows these rules in a live session was not measured: see the limits.

## What changed between v1 and v2

The trigger eval compares two sets of `description` lines. That one field is what Claude reads when it decides whether to load a Skill.

v2 is the description each Skill ships with, written before the live run and not changed after it. v1 is a minimal one-line baseline, written for this comparison after v2. It is not an earlier draft.

| | v1 (one-line baseline) | v2 (shipped) |
| --- | --- | --- |
| Example (`client-email`) | "Writes client emails for Acme Bookkeeping using the practice's templates and voice." | Names the kinds of email, says **"Use whenever"** the user wants to write, answer or rewrite a message to a client, **"even if they do not say 'email'"**, and says **"Do not use"** for internal messages, newsletters, announcements or monthly reports |
| Shape | What the Skill is | What it is, **when to use it**, and **when not to**, naming the sibling Skill that covers the near case |

The v1 lines are in `evals/variants/v1.json`. The v2 lines are the ones in `skills/*/SKILL.md`. `tests/test_skill_structure.py` makes every shipped description keep the "Use when" and "Do not use" parts.

## How the trigger eval works

`evals/cases.json` holds 33 requests:

- **21 positives**, 7 per Skill. Some name the task plainly, others do not (for example "Let Greenleaf Landscaping know we still haven't received their payroll reports").
- **12 near-misses** that belong to no Skill. Some sound related: an internal team reminder, a newsletter to all clients, a general question about what an intake form should contain. Others are plain off-topic controls: a cover letter, a Python function, a personal budget template.

For each request, `evals/trigger_eval.py run` starts headless Claude Code (`claude -p`) in a throwaway project that holds only these three Skills. It records the model's **first action** (invoke a Skill, call another tool, or answer directly) and stops the run there.

Each run is isolated, and runs that break isolation are thrown out:

- An **empty config directory**, so no personal Skills, plugins, memory or login leak in. Claude Code's own bundled Skills stay, as they would for any user.
- The API key reaches Claude Code through an **`apiKeyHelper`** that reads it from the child process's environment. It never touches disk or a command line.
- A run where Claude Code did not load all three Skills, or authenticated some other way, **counts as an error**, never as a miss.
- The runner **refuses to start** if a `CLAUDE.md` sits in any folder above its work directory. On the first attempt, the user profile's `CLAUDE.md` leaked in exactly that way.

Run it yourself (each run is capped by `--budget`, USD 0.50 by default):

```bash
export ANTHROPIC_API_KEY=...      # PowerShell: $env:ANTHROPIC_API_KEY = "..."
python evals/trigger_eval.py run --variant v1 --runs 3 --out evals/results/v1.json
python evals/trigger_eval.py run --variant v2 --runs 3 --out evals/results/v2.json
python evals/trigger_eval.py report evals/results/v1.json evals/results/v2.json --out evals/results/summary.md
```

- Add `--workdir <folder>` if your temp folder sits under a directory with a `CLAUDE.md`.
- On Windows, add `--claude <path to claude.exe>`, for an npm install `%APPDATA%\npm\node_modules\@anthropic-ai\claude-code\bin\claude.exe`. The `claude.cmd` wrapper leaves the real process running when the runner stops a run.

## Limits

- **The practice is fictional**, and the same person wrote the Skills and the test requests. A real practice's own requests are the better test.
- **The v2 wording mirrors the test requests.** Its "Do not use" clause names newsletters and announcements, which are exactly two of the near-misses, and its "even if they do not say 'email'" matches how several positives are phrased. A fair score for v2 needs requests written by someone else, or after it shipped.
- **First action only.** A near-miss that starts with another tool counts as a skip, even if Claude would have loaded a Skill later (the newsletter request in v2, above). The eval does not grade the email, report or review Claude writes.
- **The self-check was not measured end to end.** The checker scripts pass their own tests, and each `SKILL.md` tells Claude to run its checker and act on the result. No test measured whether Claude runs the checker, fixes what it reports, or reports the decision `check_intake.py` returns.
- **One model and three runs per request.** Results are non-deterministic, and another model or Claude Code version can score differently.
- **No cost figure.** In `evals/results/`, `cost_usd` is filled in only for the 59 runs that ended with a direct answer. A run reports its cost when it finishes, and the other 139 were stopped at their first tool call, so adding up the field does not give the cost of the eval.
- **This is evidence, not a guarantee.** It shows the method: write the description, measure it against near-misses, and keep the numbers next to the Skills.

## Layout

```text
skills/
  client-email/            SKILL.md, templates/, references/voice.md, scripts/check_email.py
  monthly-client-report/   SKILL.md, templates/report.md, scripts/check_report.py
  intake-review/           SKILL.md, templates/review.md, references/checklist.md, scripts/check_intake.py
evals/
  cases.json               33 requests with the expected Skill (or none)
  variants/v1.json         one-line baseline descriptions
  trigger_eval.py          live runner and report
  results/                 raw results per variant and summary.md
tests/                     offline tests, run in CI on Ubuntu and Windows
```

Built with Claude Code, and reviewed by a second Claude model before publishing.

## License

MIT. See `LICENSE`.
