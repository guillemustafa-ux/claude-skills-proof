"""Live trigger eval: does Claude Code pick the right Skill, and only when it should?

Each case runs headless Claude Code in a throwaway project that holds only this
repo's Skills (with the descriptions of one variant), and records the first
thing the model did: invoke a Skill, call another tool, or just answer.

    python evals/trigger_eval.py run --variant v2 --out evals/results/v2.json
    python evals/trigger_eval.py report evals/results/v1.json evals/results/v2.json

The run needs ANTHROPIC_API_KEY in the environment. Each child process gets an
empty CLAUDE_CONFIG_DIR and receives the key only through an apiKeyHelper, so
the key is its only credential; a run that reports any other auth source is
discarded as an error.
"""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
EVALS = ROOT / "evals"
CHILD_KEY_VAR = "SKILL_EVAL_API_KEY"
POSITIVE_OUTCOMES = ("hit", "miss", "wrong-skill")
NEAR_MISS_OUTCOMES = ("correct-skip", "false-trigger")


# --- pure functions (unit-tested) ------------------------------------------------------


def decide(lines):
    """Read stream-json lines until the model's first action, then stop reading.

    The first tool_use decides: a Skill call names the Skill, any other tool
    means no Skill. A result event with no tool call means the model answered
    directly. Text blocks never decide, because a Skill call can follow them.
    """
    d = {"skill": None, "first_tool": None, "end": "eof", "loaded_skills": None,
         "api_key_source": None, "cost_usd": None}
    for raw in lines:
        try:
            event = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if not isinstance(event, dict):
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            d["loaded_skills"] = event.get("skills")
            d["api_key_source"] = event.get("apiKeySource")
        elif kind == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") != "tool_use":
                    continue
                d["first_tool"] = block.get("name")
                if d["first_tool"] == "Skill":
                    inp = block.get("input", {})
                    d["skill"] = (inp.get("skill") or inp.get("command") or "").lstrip("/") or None
                d["end"] = "tool_use"
                return d
        elif kind == "result":
            d["cost_usd"] = event.get("total_cost_usd")
            d["end"] = "result"
            return d
    return d


def check_run(d: dict, names) -> dict:
    """Mark runs that measure nothing: a Skill missing, or auth not from the API key."""
    if not set(names) <= set(d.get("loaded_skills") or []):
        d["end"] = "skills-not-loaded"
    elif d.get("api_key_source") != "apiKeyHelper":
        d["end"] = "not-api-key"
    return d


def ancestor_instructions(workdir: Path) -> list:
    """Instruction files Claude Code would pick up from workdir or any folder above it."""
    found = []
    for folder in [workdir, *workdir.parents]:
        for rel in ("CLAUDE.md", "CLAUDE.local.md", ".claude/CLAUDE.md"):
            if (folder / rel).is_file():
                found.append(folder / rel)
    return found


def key_helper_settings() -> str:
    """Settings JSON whose apiKeyHelper prints the key from the child's environment.

    Claude Code ignores an unapproved ANTHROPIC_API_KEY outside --bare, and --bare
    hides the Skill tool, so the key reaches it through this helper instead. The
    key itself is never written to disk or put on a command line.
    """
    py = sys.executable.replace("\\", "/")
    code = f"import os; print(os.environ['{CHILD_KEY_VAR}'])"
    return json.dumps({"apiKeyHelper": f'"{py}" -c "{code}"'})


def apply_variant(skill_md: str, description: str) -> str:
    """Swap the frontmatter description of a SKILL.md, leaving everything else."""
    if not skill_md.startswith("---\n"):
        raise ValueError("SKILL.md has no frontmatter")
    header, sep, body = skill_md[4:].partition("\n---\n")
    lines = header.splitlines()
    hits = [i for i, ln in enumerate(lines) if ln.startswith("description:")]
    if len(hits) != 1:
        raise ValueError("frontmatter must have exactly one description line")
    lines[hits[0]] = f"description: {description}"
    return "---\n" + "\n".join(lines) + sep + body


def shipped_description(name: str) -> str:
    for ln in (SKILLS / name / "SKILL.md").read_text(encoding="utf-8").splitlines():
        if ln.startswith("description:"):
            return ln[len("description:"):].strip()
    raise ValueError(f"{name} has no description")


def load_variant(variant: str) -> dict:
    """v2 is what ships in skills/; older variants live in evals/variants/."""
    names = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())
    if variant == "v2":
        return {n: shipped_description(n) for n in names}
    path = EVALS / "variants" / f"{variant}.json"
    if not path.is_file():
        raise ValueError(f"unknown variant: {variant}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_cases() -> list:
    return json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))


def outcome(expected, run: dict) -> str:
    if run.get("end") not in ("tool_use", "result"):
        return "error"
    skill = run.get("skill")
    if expected is None:
        return "correct-skip" if skill is None else "false-trigger"
    if skill == expected:
        return "hit"
    return "miss" if skill is None else "wrong-skill"


def tally(result: dict) -> dict:
    pos = {"runs": 0, **{k: 0 for k in POSITIVE_OUTCOMES}}
    neg = {"runs": 0, **{k: 0 for k in NEAR_MISS_OUTCOMES}}
    errors = 0
    for case in result["cases"]:
        for run in case["runs"]:
            o = outcome(case["expected"], run)
            if o == "error":
                errors += 1
            elif case["expected"] is None:
                neg["runs"] += 1
                neg[o] += 1
            else:
                pos["runs"] += 1
                pos[o] += 1
    # No cost total: a run reports its cost only in its result event, and most runs
    # are stopped at their first tool call, before that event.
    return {"positives": pos, "near_misses": neg, "errors": errors}


def cell(expected, run: dict) -> str:
    """Outcome of one run; a skip or a miss also names the tool it started with."""
    o = outcome(expected, run)
    if o in ("correct-skip", "miss") and run.get("first_tool"):
        return f"{o} ({run['first_tool']})"
    return o


def report(results: list) -> str:
    out = [
        "# Trigger eval results",
        "",
        "Each run is scored on Claude's first action only: invoking a Skill, calling another tool,",
        "or answering. What it did after that first action was not recorded.",
        "",
        "| Variant | Model | Date | Claude Code | Runs per case | Right Skill as first action (positives) "
        "| Wrong Skill | Missed | Skill as first action on near-misses | Errors |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        t = tally(r)
        p, n = t["positives"], t["near_misses"]
        out.append(
            f"| {r['variant']} | {r['model']} | {r['date']} | {r['claude_code_version']} "
            f"| {r['runs_per_case']} | {p['hit']}/{p['runs']} | {p['wrong-skill']} | {p['miss']} "
            f"| {n['false-trigger']}/{n['runs']} | {t['errors']} |"
        )
    variants = [r["variant"] for r in results]
    out += ["", "## Per case", "", "| Case | Expected | " + " | ".join(variants) + " |",
            "|---|---|" + "---|" * len(variants)]
    by_variant = [{c["id"]: c for c in r["cases"]} for r in results]
    for case in results[0]["cases"]:
        cells = []
        for cases in by_variant:
            c = cases.get(case["id"])
            cells.append(", ".join(cell(c["expected"], run) for run in c["runs"]) if c else "-")
        out.append(f"| {case['id']} | {case['expected'] or '(none)'} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


# --- live run --------------------------------------------------------------------------


def build_project(dest: Path, descriptions: dict) -> None:
    target = dest / ".claude" / "skills"
    shutil.copytree(SKILLS, target, ignore=shutil.ignore_patterns("__pycache__"))
    for name, description in descriptions.items():
        md = target / name / "SKILL.md"
        md.write_text(apply_variant(md.read_text(encoding="utf-8"), description), encoding="utf-8")


def run_case(claude: str, model: str, prompt: str, descriptions: dict, timeout: float, budget: float,
             key: str, workdir: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="skill-eval-", dir=workdir) as tmp:
        project, config = Path(tmp) / "project", Path(tmp) / "config"
        project.mkdir()
        config.mkdir()
        build_project(project, descriptions)
        # Not --bare: bare mode gives the model only Bash, Edit and Read, no Skill tool.
        cmd = [
            claude, "-p", "--output-format", "stream-json", "--verbose", "--model", model,
            "--no-session-persistence", "--strict-mcp-config", "--setting-sources", "project",
            "--max-budget-usd", str(budget), "--settings", key_helper_settings(),
        ]
        # An empty config dir keeps the user's own skills, plugins, memory and login out,
        # so the only credential left is the key helper (check_run verifies it).
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        env.update({"CLAUDE_CONFIG_DIR": str(config), CHILD_KEY_VAR: key})
        start = time.monotonic()
        proc = subprocess.Popen(
            cmd, cwd=project, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8",
        )
        timer = threading.Timer(timeout, proc.kill)
        timer.start()
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
            d = decide(proc.stdout)
        finally:
            timed_out = not timer.is_alive()
            timer.cancel()
            proc.kill()
            _, stderr = proc.communicate()
        if timed_out:
            d["end"] = "timeout"
        elif d["end"] in ("tool_use", "result"):
            check_run(d, descriptions)
        if d["end"] == "eof":
            d["stderr_tail"] = stderr.strip()[-300:]
        d["seconds"] = round(time.monotonic() - start, 1)
        return d


def claude_version(claude: str) -> str:
    out = subprocess.run([claude, "--version"], capture_output=True, text=True, encoding="utf-8")
    return out.stdout.split()[0] if out.stdout else "unknown"


def cmd_run(args) -> int:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        print("ERROR ANTHROPIC_API_KEY is not set")
        return 1
    claude = args.claude or shutil.which("claude")
    if not claude:
        print("ERROR claude not found; pass --claude")
        return 1
    workdir = Path(args.workdir).resolve()
    leaks = ancestor_instructions(workdir)
    if leaks:
        print("ERROR instruction files above --workdir would leak into every run; pick another --workdir:")
        for f in leaks:
            print(f"  {f}")
        return 1
    descriptions = load_variant(args.variant)
    cases = load_cases()
    if args.only:
        wanted = set(args.only.split(","))
        cases = [c for c in cases if c["id"] in wanted]
    jobs = [(c, i) for c in cases for i in range(args.runs)]
    runs = {c["id"]: [] for c in cases}

    def work(job):
        case, _ = job
        d = run_case(claude, args.model, case["prompt"], descriptions, args.timeout, args.budget, key, str(workdir))
        print(f"{case['id']}: {outcome(case['expected'], d)} ({d['first_tool'] or 'no tool'}, {d['seconds']}s)",
              flush=True)
        return case["id"], d

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for case_id, d in pool.map(work, jobs):
            runs[case_id].append(d)

    result = {
        "variant": args.variant,
        "model": args.model,
        "date": datetime.date.today().isoformat(),
        "runs_per_case": args.runs,
        "claude_code_version": claude_version(claude),
        "descriptions": descriptions,
        "cases": [{"id": c["id"], "expected": c["expected"], "runs": runs[c["id"]]} for c in cases],
    }
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    t = tally(result)
    print(json.dumps({k: t[k] for k in ("positives", "near_misses", "errors")}))
    return 0


def cmd_report(args) -> int:
    results = [json.loads(Path(p).read_text(encoding="utf-8")) for p in args.results]
    text = report(results)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run the cases live against Claude Code")
    run.add_argument("--variant", default="v2")
    run.add_argument("--model", default="claude-sonnet-5-5")
    run.add_argument("--runs", type=int, default=1, help="runs per case")
    run.add_argument("--workers", type=int, default=4)
    run.add_argument("--timeout", type=float, default=180.0, help="seconds per run")
    run.add_argument("--budget", type=float, default=0.5, help="max USD per run")
    run.add_argument("--only", help="comma-separated case ids")
    run.add_argument("--claude", help="path to the claude executable")
    run.add_argument("--workdir", default=tempfile.gettempdir(),
                     help="where the throwaway projects go; no CLAUDE.md may sit above it")
    run.add_argument("--out", required=True)
    run.set_defaults(func=cmd_run)
    rep = sub.add_parser("report", help="write the summary table from result files")
    rep.add_argument("results", nargs="+")
    rep.add_argument("--out")
    rep.set_defaults(func=cmd_report)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
