"""Offline tests for the live trigger eval: parsing, variants, scoring, report.

The live run itself needs an API key and is not part of CI; everything it
decides with is a pure function tested here.
"""

import json
import sys
from collections import Counter

import pytest

from conftest import ROOT, SKILLS

sys.path.insert(0, str(ROOT / "evals"))
import trigger_eval as te  # noqa: E402

NAMES = sorted(p.name for p in SKILLS.iterdir() if p.is_dir())


def line(event: dict) -> str:
    return json.dumps(event)


INIT = line({"type": "system", "subtype": "init", "skills": NAMES, "model": "m"})
TEXT = line({"type": "assistant", "message": {"content": [{"type": "text", "text": "Sure."}]}})
RESULT = line({"type": "result", "subtype": "success", "total_cost_usd": 0.0123})


def tool(name: str, **inp) -> str:
    block = {"type": "tool_use", "id": "t1", "name": name, "input": inp}
    return line({"type": "assistant", "message": {"content": [block]}})


# --- decide: what the model did first -------------------------------------------------


def test_skill_call_is_the_decision():
    d = te.decide([INIT, TEXT, tool("Skill", skill="client-email"), RESULT])
    assert d["skill"] == "client-email"
    assert d["first_tool"] == "Skill"
    assert d["end"] == "tool_use"
    assert d["loaded_skills"] == NAMES


def test_text_answer_without_tools_is_no_skill():
    d = te.decide([INIT, TEXT, RESULT])
    assert d["skill"] is None
    assert d["first_tool"] is None
    assert d["end"] == "result"
    assert d["cost_usd"] == pytest.approx(0.0123)


def test_another_tool_first_means_no_skill_and_names_the_tool():
    d = te.decide([INIT, tool("Write", file_path="x.md"), tool("Skill", skill="client-email")])
    assert d["skill"] is None
    assert d["first_tool"] == "Write"


def test_older_command_field_and_leading_slash_are_accepted():
    assert te.decide([tool("Skill", command="/intake-review")])["skill"] == "intake-review"


def test_stops_reading_at_the_decision():
    consumed = []

    def stream():
        for item in [INIT, tool("Skill", skill="intake-review"), "never read"]:
            consumed.append(item)
            yield item

    te.decide(stream())
    assert "never read" not in consumed


def test_noise_lines_are_ignored_and_a_cut_stream_is_reported():
    d = te.decide(["", "not json", INIT, TEXT])
    assert d["skill"] is None
    assert d["end"] == "eof"


# --- variants ------------------------------------------------------------------------


def test_apply_variant_replaces_only_the_description():
    text = (SKILLS / "client-email" / "SKILL.md").read_text(encoding="utf-8")
    out = te.apply_variant(text, "Short draft.")
    assert "description: Short draft.\n" in out
    assert out.count("description:") == 1
    assert out.split("\n---\n", 1)[1] == text.split("\n---\n", 1)[1]


def test_apply_variant_refuses_a_file_without_description():
    with pytest.raises(ValueError):
        te.apply_variant("---\nname: x\n---\nbody\n", "d")


def test_v1_variant_covers_every_skill_with_a_valid_description():
    v1 = te.load_variant("v1")
    assert sorted(v1) == NAMES
    for description in v1.values():
        assert 1 <= len(description) <= 1024
        assert "<" not in description and ">" not in description


def test_v2_is_the_description_shipped_in_skills():
    v2 = te.load_variant("v2")
    for name in NAMES:
        text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        assert f"description: {v2[name]}\n" in text


def test_unknown_variant_is_an_error():
    with pytest.raises(ValueError):
        te.load_variant("v9")


# --- cases ---------------------------------------------------------------------------


def test_cases_file_is_balanced_and_well_formed():
    cases = te.load_cases()
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids))
    assert len({c["prompt"] for c in cases}) == len(cases)
    for c in cases:
        assert set(c) == {"id", "prompt", "expected"}
        assert c["expected"] is None or c["expected"] in NAMES
    per_skill = Counter(c["expected"] for c in cases)
    for name in NAMES:
        assert per_skill[name] >= 6
    assert per_skill[None] >= 10


# --- scoring and report --------------------------------------------------------------


@pytest.mark.parametrize(
    "expected, skill, end, outcome",
    [
        ("client-email", "client-email", "tool_use", "hit"),
        ("client-email", None, "result", "miss"),
        ("client-email", "intake-review", "tool_use", "wrong-skill"),
        (None, None, "result", "correct-skip"),
        (None, "client-email", "tool_use", "false-trigger"),
        ("client-email", None, "eof", "error"),
        (None, None, "timeout", "error"),
    ],
)
def test_outcome(expected, skill, end, outcome):
    assert te.outcome(expected, {"skill": skill, "end": end}) == outcome


def fake_result(variant, outcomes):
    """outcomes: list of (expected, skill, end) for one run per case."""
    return {
        "variant": variant,
        "model": "claude-sonnet-5-5",
        "date": "2026-12-07",
        "runs_per_case": 1,
        "claude_code_version": "2.1.332",
        "cases": [
            {"id": f"c{i}", "expected": e, "runs": [{"skill": s, "end": end, "cost_usd": 0.01}]}
            for i, (e, s, end) in enumerate(outcomes)
        ],
    }


def test_tally_counts_positives_and_near_misses_separately():
    r = fake_result(
        "v2",
        [
            ("client-email", "client-email", "tool_use"),
            ("client-email", None, "result"),
            ("intake-review", "client-email", "tool_use"),
            (None, None, "result"),
            (None, "intake-review", "tool_use"),
            (None, None, "timeout"),
        ],
    )
    t = te.tally(r)
    assert t["positives"] == {"runs": 3, "hit": 1, "miss": 1, "wrong-skill": 1}
    assert t["near_misses"] == {"runs": 2, "correct-skip": 1, "false-trigger": 1}
    assert t["errors"] == 1
    assert t["cost_usd"] == pytest.approx(0.06)


def test_report_shows_every_variant_and_states_the_run_conditions():
    a = fake_result("v1", [("client-email", None, "result"), (None, None, "result")])
    b = fake_result("v2", [("client-email", "client-email", "tool_use"), (None, None, "result")])
    md = te.report([a, b])
    assert "| v1 |" in md and "| v2 |" in md
    assert "0/1" in md and "1/1" in md
    assert "claude-sonnet-5-5" in md and "2026-12-07" in md and "2.1.332" in md
