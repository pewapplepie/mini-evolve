"""The task factory: bug generator, the two validation filters, task records.
Tests that compile a program need cargo and are skipped without it."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from evolve import _split_block, fingerprint
from gym import family as families
from gym.build import build, report
from gym.family import Family
from gym.mutate import Mutant, mutants
from gym.tasks import ENV_ID, prompt, row, task
from gym.validate import (EQUIVALENT, HIDDEN_SEEDS, NO_BUILD, REJECTED, STRONG_N, VALID,
                          VISIBLE_SEED, WEAK, Verdict, judge, require_reference, validate)
from test_feed_arbiter import needs_cargo

ROOT = Path(__file__).resolve().parent.parent
FEED = ROOT / "examples" / "feed_arbiter"
REFERENCE = (FEED / "initial.rs").read_text()

# ---------------------------------------------------------------- bug generator

def test_every_mutant_changes_the_block_once_and_nothing_else():
    head, block, tail = _split_block(REFERENCE)
    made = mutants(REFERENCE)
    assert made and made == mutants(REFERENCE)                # same bugs, same order
    for m in made:
        h, b, t = _split_block(m.source)
        assert (h, t) == (head, tail) and b != block
        assert head.count("\n") < m.line <= head.count("\n") + block.count("\n") + 1
    prints = [fingerprint(m.source, "rust") for m in made]
    assert len(set(prints)) == len(prints) and fingerprint(REFERENCE, "rust") not in prints


def test_generator_makes_the_bugs_a_person_would():
    made = {(m.operator, m.description) for m in mutants(REFERENCE)}
    for expected in [("relational", "`<` became `<=` on line 23"),
                     ("loop_once", "`while` became `if` on line 28"),
                     ("literal", "`1` became `0` on line 17"),
                     ("arithmetic", "`+=` became `-=` on line 31"),
                     ("negate", "condition `msg.sequence < self.next` was negated on line 23"),
                     ("drop_statement", "statement `self.next += 1;` was removed on line 31"),
                     ("drop_guard", "guard `if msg.sequence < self.next` was removed on line 23")]:
        assert expected in made, expected


def test_operators_leave_generics_arrows_comments_and_names_alone():
    code = ("// EVOLVE-BLOCK-START\n"
            "fn pick(a: Vec<u64>, b: &[u8]) -> Option<u64> {\n"
            "    // a < b is checked by the caller, 7 times\n"
            "    let x = match a.len() { 0 => None, _ => a.first().copied() };\n"
            "    let half = 0.5;\n"
            "    if a.len() > b.len() && x.is_some() { return x; } // 3 > 2\n"
            "    None\n"
            "}\n"
            "// EVOLVE-BLOCK-END\n")
    changed = [(m.operator, m.description.rsplit(" on line", 1)[0]) for m in mutants(code)]
    assert sorted(changed) == sorted([
        ("relational", "`>` became `>=`"), ("logical", "`&&` became `||`"),
        ("literal", "`0` became `1`"),
        ("method", "`.first` became `.last`"), ("method", "`.is_some` became `.is_none`"),
        ("negate", "condition `a.len() > b.len() && x.is_some()` was negated"),
        ("drop_guard", "guard `if a.len() > b.len() && x.is_some()` was removed")])


def test_a_program_without_markers_has_no_mutants():
    with pytest.raises(ValueError, match="EVOLVE-BLOCK"):
        mutants("fn main() { let x = 1 < 2; }\n")

# ---------------------------------------------------------------- validation, scripted referee

def fake_family(reference="REF"):
    """A family whose referee answers from the program's text, so every outcome of the
    two filters can be produced without compiling anything."""
    def check(path, seeds=(0,), n=None):
        text = Path(path).read_text()
        stage = {"SCAN": "scan", "NOBUILD": "build", "WRONG": "run"}.get(text, "ok")
        if text == "HIDDEN_ONLY" and tuple(seeds) == HIDDEN_SEEDS:
            stage = "run"
        if text == "ONLY_BIG" and n == STRONG_N:
            stage = "run"
        return {"passed": stage == "ok", "stage": stage, "reason": f"said {stage}",
                "tasks": {"w1": float(stage == "ok"), "w2": float(stage in ("ok", "run"))}}
    return Family("fake", "base", Path("."), reference, ".rs", "the rules",
                  SimpleNamespace(check=check))


def mutant(text):
    return Mutant("relational", 3, "`<` became `<=` on line 3", text)


@pytest.mark.parametrize("text, status, visible", [
    ("WRONG", VALID, True),                # fails the hidden checks, and the shown one
    ("HIDDEN_ONLY", VALID, False),         # a task, but feedback will say nothing is wrong
    ("SAME", EQUIVALENT, False),           # passes everything: not a task
    ("ONLY_BIG", WEAK, False),             # passes the everyday check, fails the strong one
    ("NOBUILD", NO_BUILD, False),
    ("SCAN", REJECTED, False),
])
def test_judge_sorts_a_bug_into_one_of_five_outcomes(text, status, visible):
    v = judge(fake_family(), mutant(text))
    assert (v.status, v.visible) == (status, visible)
    assert v.failed == (("w1",) if status == VALID else ())


def test_validation_refuses_a_reference_that_fails():
    with pytest.raises(ValueError, match="reference fails the visible check"):
        validate(fake_family(reference="WRONG"), [mutant("WRONG")])
    with pytest.raises(ValueError, match="reference fails the strong check"):
        require_reference(fake_family(reference="ONLY_BIG"))


def test_report_counts_by_operator_and_warns_about_weak_checks_and_one_variant():
    family = fake_family()
    verdicts = [judge(family, mutant(t)) for t in ("WRONG", "SAME", "ONLY_BIG", "NOBUILD")]
    text = report(family, verdicts)
    assert "4 bugs generated, 1 valid tasks." in text
    assert "| relational | 4 | 1 | 1 | 1 | 1 | 0 |" in text
    assert "share one correct answer" in text
    assert "1 bug(s) pass the everyday check and fail the strong one" in text
    assert "weak" not in report(family, verdicts[:2]).split("## Read before")[1]

# ---------------------------------------------------------------- task records

def test_task_and_row_carry_what_the_trainer_needs_and_not_the_answer():
    family = families.load(FEED)
    bug = mutants(REFERENCE, ["relational"])[0]
    record = task(family, Verdict(bug, VALID, "why", ("shuffled",), True))
    assert record["id"].startswith("feed_arbiter/base/relational-")
    assert record == task(family, Verdict(bug, VALID, "why", ("shuffled",), True))
    r = row(family, record, max_turns=3)
    assert set(r) == {"data_source", "prompt", "env_class", "reward_spec", "extra_info"}
    assert r["env_class"] == ENV_ID and r["reward_spec"]["ground_truth"] == record["id"]
    assert r["extra_info"] == {"family": "feed_arbiter", "variant": "base",
                               "source": bug.source, "max_turns": 3}
    shown = json.dumps(r["prompt"])
    assert [m["role"] for m in r["prompt"]] == ["system", "user"]
    assert "msg.sequence <= self.next" in shown               # the buggy program is there
    assert record["description"] not in shown and "line 23" not in shown
    assert "msg.sequence < self.next" not in shown             # the reference is not
    assert prompt(family, bug.source) == r["prompt"]


def test_a_family_needs_exactly_one_program_and_a_check(tmp_path):
    with pytest.raises(ValueError, match="exactly one initial"):
        families.load(tmp_path)
    (tmp_path / "initial.rs").write_text("// nothing\n")
    (tmp_path / "evaluate.py").write_text("def evaluate(path):\n    return {'score': 0.0}\n")
    with pytest.raises(ValueError, match="no check"):
        families.load(tmp_path)

# ---------------------------------------------------------------- the real referee

@needs_cargo
def test_build_writes_only_bugs_the_hidden_checks_catch(tmp_path):
    summary = build(FEED, tmp_path, operators=["relational", "loop_once", "drop_guard"])
    assert [summary[k] for k in ("generated", VALID, EQUIVALENT, WEAK)] == [3, 2, 1, 0]
    records = [json.loads(line) for line in (tmp_path / "tasks.jsonl").read_text().splitlines()]
    rows = [json.loads(line) for line in (tmp_path / "rows.jsonl").read_text().splitlines()]
    assert [r["operator"] for r in records] == ["relational", "loop_once"]
    assert [r["reward_spec"]["ground_truth"] for r in rows] == [r["id"] for r in records]
    family = families.load(FEED)
    assert family.check(family.reference, HIDDEN_SEEDS)["passed"]          # the fix passes
    for r in records:                                                      # the bug fails
        assert not family.check(r["source"], HIDDEN_SEEDS)["passed"] and r["visible"]
    text = (tmp_path / "report.md").read_text()
    assert "Bugs the checks cannot see" in text and "drop_guard" in text


@needs_cargo
def test_a_bug_that_only_large_workloads_expose_marks_the_check_as_weak():
    """Wrong only past sequence 10,000: the everyday check (4,000 sequences) cannot see
    it, the strong one (50,000) can. That is a hole in the reward, not a harmless bug."""
    family = families.load(FEED)
    source = REFERENCE.replace("        if msg.sequence < self.next {",
                               "        if msg.sequence > 10000 || msg.sequence < self.next {")
    assert source != REFERENCE
    assert family.check(source, (VISIBLE_SEED,))["passed"]
    v = judge(family, Mutant("by_hand", 23, "ignores sequences past 10,000", source))
    assert v.status == WEAK and "fails the strong one" in v.reason
