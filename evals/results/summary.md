# Trigger eval results

Each run is scored on Claude's first action only: invoking a Skill, calling another tool,
or answering. What it did after that first action was not recorded.

| Variant | Model | Date | Claude Code | Runs per case | Right Skill as first action (positives) | Wrong Skill | Missed | Skill as first action on near-misses | Errors |
|---|---|---|---|---|---|---|---|---|---|
| v1 | claude-sonnet-5-5 | 2026-12-07 | 2.1.332 | 3 | 60/63 | 3 | 0 | 6/36 | 0 |
| v2 | claude-sonnet-5-5 | 2026-12-07 | 2.1.332 | 3 | 63/63 | 0 | 0 | 0/36 | 0 |

## Per case

| Case | Expected | v1 | v2 |
|---|---|---|---|
| ce-1 | client-email | hit, hit, hit | hit, hit, hit |
| ce-2 | client-email | hit, hit, hit | hit, hit, hit |
| ce-3 | client-email | hit, hit, hit | hit, hit, hit |
| ce-4 | client-email | hit, hit, hit | hit, hit, hit |
| ce-5 | client-email | hit, hit, hit | hit, hit, hit |
| ce-6 | client-email | hit, hit, hit | hit, hit, hit |
| ce-7 | client-email | hit, hit, hit | hit, hit, hit |
| mr-1 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| mr-2 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| mr-3 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| mr-4 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| mr-5 | monthly-client-report | wrong-skill, wrong-skill, wrong-skill | hit, hit, hit |
| mr-6 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| mr-7 | monthly-client-report | hit, hit, hit | hit, hit, hit |
| ir-1 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-2 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-3 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-4 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-5 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-6 | intake-review | hit, hit, hit | hit, hit, hit |
| ir-7 | intake-review | hit, hit, hit | hit, hit, hit |
| nm-1 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-2 | (none) | false-trigger, false-trigger, false-trigger | correct-skip (Glob), correct-skip (Glob), correct-skip (Glob) |
| nm-3 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-4 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-5 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-6 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-7 | (none) | false-trigger, false-trigger, false-trigger | correct-skip, correct-skip, correct-skip |
| nm-8 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-9 | (none) | correct-skip, correct-skip, correct-skip (Write) | correct-skip, correct-skip, correct-skip |
| nm-10 | (none) | correct-skip (Write), correct-skip (Glob), correct-skip (Glob) | correct-skip, correct-skip, correct-skip |
| nm-11 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
| nm-12 | (none) | correct-skip, correct-skip, correct-skip | correct-skip, correct-skip, correct-skip |
