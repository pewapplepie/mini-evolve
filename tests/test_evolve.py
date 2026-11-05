import asyncio
import json
import random
from types import SimpleNamespace

import evolve
from evolve import (Database, Program, apply_diffs, attempt_history, block_size,
                    build_prompt, fingerprint, flips, idea_of, removed_lines)

CODE = """import math
# EVOLVE-BLOCK-START
x = 1.0
y = 2.0
# EVOLVE-BLOCK-END
N = 26
"""


def edit(search, replace):
    return f"idea\n<<<<<<< SEARCH\n{search}\n=======\n{replace}\n>>>>>>> REPLACE"


def test_apply_diff_inside_block():
    assert apply_diffs(CODE, edit("x = 1.0", "x = 3.0")) == CODE.replace("x = 1.0", "x = 3.0")


def test_apply_diff_rejects_missing_search():
    assert apply_diffs(CODE, edit("z = 9", "z = 1")) is None


def test_apply_diff_rejects_no_edits():
    assert apply_diffs(CODE, "no idea") is None


def test_apply_diff_rejects_edit_outside_block():
    assert apply_diffs(CODE, edit("N = 26", "N = 1")) is None


def test_apply_diff_rejects_empty_search():
    assert apply_diffs(CODE, "<<<<<<< SEARCH\n\n=======\nimport os\n>>>>>>> REPLACE") is None


DELETE_Y = "<<<<<<< SEARCH\ny = 2.0\n=======\n>>>>>>> REPLACE"


def test_apply_diff_deletes_lines_with_empty_replacement():
    assert apply_diffs(CODE, "idea\n" + DELETE_Y) == CODE.replace("y = 2.0\n", "")


def test_apply_diff_deletion_followed_by_edit():
    resp = "idea\n" + DELETE_Y + "\n" + edit("x = 1.0", "x = 3.0")
    assert apply_diffs(CODE, resp) == CODE.replace("y = 2.0\n", "").replace("x = 1.0", "x = 3.0")


def test_apply_diff_accepts_crlf_line_endings():
    resp = edit("x = 1.0", "x = 3.0").replace("\n", "\r\n")
    assert apply_diffs(CODE, resp) == CODE.replace("x = 1.0", "x = 3.0")


RUST_CODE = """use std::collections::BTreeMap;
// EVOLVE-BLOCK-START
let x = 1.0;

let y = 2.0;
// EVOLVE-BLOCK-END
fn main() {}
"""


def test_markers_work_with_any_comment_prefix():
    assert apply_diffs(RUST_CODE, edit("let x = 1.0;", "let x = 3.0;")) == \
        RUST_CODE.replace("x = 1.0", "x = 3.0")
    assert apply_diffs(RUST_CODE, edit("fn main() {}", "fn main() { loop {} }")) is None
    assert block_size(RUST_CODE) == 2


def test_apply_diff_rejects_moving_the_end_marker():
    resp = edit("let y = 2.0;", "let y = 2.0;\n// EVOLVE-BLOCK-END\nfn extra() {}")
    assert apply_diffs(RUST_CODE, resp) is None


def test_prompt_fences_code_in_the_problem_language():
    parent = Program(0, RUST_CODE, 1.0, {}, None, 0, 0)
    assert "```rust\n" + RUST_CODE in evolve.build_prompt("", parent, [], "rust")


def prog(i, score, island=0):
    return Program(i, f"code{i}", score, {}, None, island, 0)


def test_island_keeps_only_elites():
    db = Database(n_islands=1, island_size=3)
    for i, s in enumerate([1, 5, 2, 4, 3]):
        db.add(prog(i, s))
    assert [p.score for p in db.islands[0]] == [5, 4, 3]
    assert db.best().score == 5


def test_migrate_copies_best_to_next_island():
    db = Database(n_islands=2, island_size=5)
    db.add(prog(0, 10, island=0))
    db.add(prog(1, 1, island=1))
    db.migrate()
    assert db.islands[1][0].score == 10
    assert db.islands[0][0].score == 10


def test_llm_reads_text_after_thinking_block():
    """Current models return a (possibly empty) thinking block before the text."""
    llm = evolve.LLM.__new__(evolve.LLM)
    llm.fast = llm.strong = "m"
    llm.p_strong = 0.0

    async def create(**kw):
        return SimpleNamespace(
            stop_reason="end_turn",
            usage=SimpleNamespace(input_tokens=10, output_tokens=3),
            content=[SimpleNamespace(type="thinking", thinking=""),
                     SimpleNamespace(type="text", text="hello")])

    llm.client = SimpleNamespace(messages=SimpleNamespace(create=create))
    text, usage = asyncio.run(llm.propose("p"))
    assert text == "hello"
    assert usage == {"model": "m", "in_tokens": 10, "out_tokens": 3}


# ---------------------------------------------------------------- ledger

def test_flips_reports_fixed_and_broken_tasks():
    before = {"ws_reconnect": 1.0, "fix_logon": 0.0, "fix_gap": 0.5}
    after = {"ws_reconnect": 0.0, "fix_logon": 1.0, "fix_gap": 0.9, "new_task": 1.0}
    assert flips(before, after) == {"gained": ["fix_logon", "new_task"],
                                    "lost": ["ws_reconnect"]}


def test_flips_partial_credit_is_not_a_pass():
    assert flips({"t": 0.2}, {"t": 0.99}) == {"gained": [], "lost": []}


def test_block_size_counts_only_evolve_block():
    assert block_size(CODE) == 2
    assert block_size(CODE.replace("y = 2.0", "y = 2.0\n\nz = 3.0")) == 3


def test_idea_is_text_before_first_edit():
    resp = "Add a  retry\nloop.\n<<<<<<< SEARCH\nx = 1.0\n=======\nx = 2.0\n>>>>>>> REPLACE"
    assert idea_of(resp) == "Add a retry loop."


TOY_INITIAL = """# EVOLVE-BLOCK-START
x = 1.0
# EVOLVE-BLOCK-END
"""

# Reads the candidate as text; never executes it. Two tasks, pass at 1.
TOY_EVALUATE = """import re
def evaluate(path):
    x = float(re.search(r"x = (\\S+)", open(path).read()).group(1))
    return {"score": x, "tasks": {"big": float(x >= 1.05), "small": float(x <= 0.95)}}
"""


def test_mock_run_writes_ledger_and_lineage(tmp_path):
    (tmp_path / "initial.py").write_text(TOY_INITIAL)
    (tmp_path / "evaluate.py").write_text(TOY_EVALUATE)
    args = SimpleNamespace(problem=str(tmp_path), mock=True, iterations=12, workers=4,
                           islands=2, migrate_every=5, timeout=30, confirm=1)
    random.seed(0)
    out = asyncio.run(evolve.main(args))

    recs = [json.loads(line) for line in (out / "ledger.jsonl").read_text().splitlines()]
    ok = [r for r in recs if r["status"] == "ok"]
    assert ok and all(r["idea"] == "nudge a constant" for r in ok)
    assert all(r["size_delta"] == 0 for r in ok)             # nudges never grow the code
    assert any(r["gained"] == ["big"] for r in ok)
    for r in ok:                                             # "big" flips only on crossing 1.05
        parent_x = r["score"] - r["delta"]
        assert ("big" in r["gained"]) == (r["score"] >= 1.05 > parent_x)
    lineage_md = (out / "lineage.md").read_text()
    assert lineage_md.startswith("| id | gen |") and "initial program" in lineage_md


def test_mock_run_evolves_a_non_python_program(tmp_path):
    (tmp_path / "initial.rs").write_text(
        "// EVOLVE-BLOCK-START\nlet x = 1.0;\n// EVOLVE-BLOCK-END\n")
    (tmp_path / "evaluate.py").write_text(
        "import re\n"
        "def evaluate(path):\n"
        "    assert path.endswith('.rs')\n"
        "    return {'score': float(re.search(r'x = ([0-9.]+)', open(path).read()).group(1))}\n")
    args = SimpleNamespace(problem=str(tmp_path), mock=True, iterations=12, workers=4,
                           islands=2, migrate_every=5, timeout=30, confirm=1)
    random.seed(0)
    out = asyncio.run(evolve.main(args))

    best = (out / "best.rs").read_text()
    assert best.startswith("// EVOLVE-BLOCK-START\nlet x = ") and "1.0;" not in best


# ---------------------------------------------------------------- noisy evaluators

# Scores x, plus 100 the first time each distinct program is evaluated: a noisy
# evaluator that hands every program one lucky measurement.
LUCKY_EVALUATE = """import hashlib, os, re
def evaluate(path):
    src = open(path).read()
    x = float(re.search(r"x = ([0-9.]+)", src).group(1))
    here = os.path.dirname(os.path.abspath(__file__))
    try:
        os.close(os.open(os.path.join(here, hashlib.sha1(src.encode()).hexdigest()),
                         os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return {"score": x}
    return {"score": x + 100}
"""


def lucky_run(tmp_path, confirm):
    (tmp_path / "initial.py").write_text(TOY_INITIAL)
    (tmp_path / "evaluate.py").write_text(LUCKY_EVALUATE)
    args = SimpleNamespace(problem=str(tmp_path), mock=True, iterations=12, workers=4,
                           islands=2, migrate_every=5, timeout=30, confirm=confirm)
    random.seed(0)
    out = asyncio.run(evolve.main(args))

    def read(name):
        return [json.loads(line) for line in (out / name).read_text().splitlines()]
    return read("programs.jsonl"), read("ledger.jsonl")


def test_one_lucky_measurement_is_crowned_without_confirmation(tmp_path):
    history, _ = lucky_run(tmp_path, confirm=1)
    assert max(p["score"] for p in history) > 100


def test_confirmation_remeasures_a_would_be_best(tmp_path):
    history, ledger = lucky_run(tmp_path, confirm=3)
    assert max(p["score"] for p in history) < 100            # no lucky score was crowned
    confirmed = [r for r in ledger if "scores" in r]
    assert confirmed and all(len(r["scores"]) == 3 for r in confirmed)
    assert all(r["score"] == sorted(r["scores"])[1] for r in confirmed)    # the median


# ---------------------------------------------------------------- memory for the proposer

def mk(pid, code, parent=None, gen=0, score=1.0):
    return Program(pid, code, score, {}, parent, 0, gen)


def test_fingerprint_ignores_formatting_and_comments():
    assert fingerprint("x = 1.0\n# note\ny=2.0\n") == fingerprint("x=1.0\n\ny = 2.0   // c\n"
                                                                    .replace("// c", ""))
    assert fingerprint("x = 1.0") != fingerprint("x = 1.5")
    db = Database(n_islands=1)
    db.add(mk(0, CODE))
    assert fingerprint(CODE.replace("x = 1.0", "x  =  1.0\n# same")) in db.seen_code


def test_removed_lines_lists_what_the_lineage_dropped():
    root = mk(0, CODE)
    child = mk(1, CODE.replace("y = 2.0\n", ""), parent=0, gen=1)
    grandchild = mk(2, child.code.replace("x = 1.0", "x = 3.0"), parent=1, gen=2)
    assert removed_lines([root, child, grandchild]) == ["x = 1.0", "y = 2.0"]
    assert removed_lines([root, child, grandchild], limit=1) == ["x = 1.0"]
    assert removed_lines([root]) == []


def test_attempt_history_covers_only_the_lineage_most_recent_first():
    db = Database(n_islands=1)
    root, child = mk(0, CODE), mk(1, CODE.replace("y = 2.0\n", ""), parent=0, gen=1)
    other = mk(5, CODE.replace("x = 1.0", "x = 9.0"), parent=0, gen=1)
    for p in (root, child, other):
        db.add(p)
    attempts = {0: [{"step": 1, "parent": 0, "status": "ok", "idea": "drop y", "delta": 0.5,
                     "gained": ["big"], "lost": []}],
                1: [{"step": 2, "parent": 1, "status": "bad_diff", "idea": "try z"},
                    {"step": 3, "parent": 1, "status": "dup", "idea": "set x to 1"}],
                5: [{"step": 4, "parent": 5, "status": "failed", "idea": "unrelated branch"}]}
    text = attempt_history(db, child, attempts)
    assert text.index("set x to 1") < text.index("try z") < text.index("drop y")
    assert "unrelated branch" not in text
    assert "edit did not apply" in text and "+0.5000 (gained big; lost )" in text
    assert "Removed earlier" in text and "- y = 2.0" in text
    assert attempt_history(db, child, attempts, limit=1).count("- on program") == 1
    assert attempt_history(db, root, {}) == ""               # nothing tried, nothing removed


def test_prompt_puts_history_before_the_current_program():
    parent = mk(0, CODE)
    with_history = build_prompt("", parent, [], "python", "## Attempts\n- on program 0: x")
    assert with_history.index("## Attempts") < with_history.index("## Current program")
    assert build_prompt("", parent, [], "python", "") == build_prompt("", parent, [])


def test_mock_run_logs_every_proposal_and_resumes(tmp_path):
    (tmp_path / "initial.py").write_text(TOY_INITIAL)
    (tmp_path / "evaluate.py").write_text(TOY_EVALUATE)
    args = SimpleNamespace(problem=str(tmp_path), mock=True, iterations=8, workers=4,
                           islands=2, migrate_every=5, timeout=30, confirm=1, history=10)
    random.seed(1)
    out = asyncio.run(evolve.main(args))

    def read(name):
        return [json.loads(line) for line in (out / name).read_text().splitlines()]
    ledger, programs = read("ledger.jsonl"), read("programs.jsonl")
    assert len(ledger) == 8                                  # one line per proposal
    assert {r["status"] for r in ledger} <= {"ok", "failed", "bad_diff", "dup"}
    assert all("code" in p for p in programs) and len(programs) >= 2
    assert not (out / "history.jsonl").exists()

    random.seed(2)
    again = asyncio.run(evolve.main(SimpleNamespace(**{**vars(args), "resume": str(out),
                                                       "iterations": 6})))
    assert again == out
    ledger2, programs2 = read("ledger.jsonl"), read("programs.jsonl")
    assert len(ledger2) == 14 and len(programs2) >= len(programs)
    assert sorted(r["step"] for r in ledger2) == list(range(14))      # steps continue
    ids = [p["id"] for p in programs2]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)          # ids keep growing
    assert (out / "best.py").exists() and (out / "lineage.md").exists()


RUST_FN = "// EVOLVE-BLOCK-START\nfn hot(x: u64) -> u64 { x + 1 }\n// EVOLVE-BLOCK-END\n"
LOOP = "for i in range(3):\n    x += i\n    y = x\n"


def test_fingerprint_keeps_rust_attributes():
    inlined = RUST_FN.replace("fn hot", "#[inline(always)]\nfn hot")
    assert fingerprint(inlined, "rust") != fingerprint(RUST_FN, "rust")
    commented = RUST_FN.replace("fn hot", "    // the hot path\n  fn  hot")
    assert fingerprint(commented, "rust") == fingerprint(RUST_FN, "rust")
    db = Database(n_islands=1, lang="rust")
    db.add(mk(0, RUST_FN))
    assert fingerprint(inlined, "rust") not in db.seen_code
    assert fingerprint(commented, "rust") in db.seen_code


def test_fingerprint_keeps_python_indentation():
    assert fingerprint(LOOP) != fingerprint(LOOP.replace("    y = x", "y = x"))
    assert fingerprint(LOOP) == fingerprint(LOOP.replace("x += i", "x  +=  i  ") + "\n# done\n")


def test_attempt_history_says_why_an_attempt_scored_zero():
    db = Database(n_islands=1)
    db.add(mk(0, CODE))
    attempts = {0: [{"step": 1, "parent": 0, "status": "ok", "idea": "ring buffer",
                     "delta": -22.5, "gained": [], "lost": [],
                     "reason": "compile error: mismatched types"}]}
    assert ("ring buffer -> -22.5000, invalid: compile error: mismatched types"
            in attempt_history(db, db.all[0], attempts))


# Valid up to x = 1; above that the program scores 0 and the evaluator says why.
LIMIT_EVALUATE = """import re
def evaluate(path):
    x = float(re.search(r"x = ([0-9.]+)", open(path).read()).group(1))
    ok = x <= 1.0
    return {"score": x if ok else 0.0, "valid": ok,
            "reason": "ok" if ok else f"x = {x} is over the limit"}
"""


def toy_args(tmp_path, evaluate=TOY_EVALUATE, **changes):
    (tmp_path / "initial.py").write_text(TOY_INITIAL)
    (tmp_path / "evaluate.py").write_text(evaluate)
    return SimpleNamespace(**{**dict(problem=str(tmp_path), mock=True, iterations=12, workers=4,
                                     islands=2, migrate_every=5, timeout=30, confirm=1,
                                     history=10), **changes})


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_ledger_records_the_evaluators_reason_for_an_invalid_program(tmp_path):
    random.seed(0)
    out = asyncio.run(evolve.main(toy_args(tmp_path, LIMIT_EVALUATE)))
    ok = [r for r in read_jsonl(out / "ledger.jsonl") if r["status"] == "ok"]
    invalid = [r for r in ok if r["score"] == 0]
    assert invalid and all("is over the limit" in r["reason"] for r in invalid)
    assert all("reason" not in r for r in ok if r["score"] > 0)


def test_island_seeds_share_attempts_on_the_same_code():
    db = Database(n_islands=2)
    for island in range(2):
        db.add(Program(island, CODE, 1.0, {}, None, island, 0))
    attempts = {0: [{"step": 0, "parent": 0, "status": "failed", "idea": "tried on island 0"}]}
    assert "tried on island 0" in attempt_history(db, db.all[1], attempts)


def test_resume_restores_the_islands_as_they_were(tmp_path, monkeypatch):
    made = []

    class Spy(Database):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)

    monkeypatch.setattr(evolve, "Database", Spy)
    args = toy_args(tmp_path, iterations=20, islands=3, migrate_every=3)
    random.seed(3)
    out = asyncio.run(evolve.main(args))
    before = [[p.id for p in isl] for isl in made[-1].islands]
    assert len({i for isl in before for i in isl}) < sum(map(len, before))   # some migrated

    # other settings on the command line do not change how the run is rebuilt
    asyncio.run(evolve.main(SimpleNamespace(**{**vars(args), "resume": str(out), "iterations": 0,
                                               "islands": 2, "migrate_every": 7})))
    assert [[p.id for p in isl] for isl in made[-1].islands] == before


def test_resume_drops_a_line_cut_off_by_a_crash(tmp_path):
    args = toy_args(tmp_path, iterations=6)
    random.seed(1)
    out = asyncio.run(evolve.main(args))
    with open(out / "ledger.jsonl", "a") as f:
        f.write('{"step": 99, "parent": 0, "sta')
    with open(out / "programs.jsonl", "a") as f:
        f.write('{"id": 99, "code": "x = ')

    asyncio.run(evolve.main(SimpleNamespace(**{**vars(args), "resume": str(out),
                                               "iterations": 4})))
    assert sorted(r["step"] for r in read_jsonl(out / "ledger.jsonl")) == list(range(10))
    assert all("code" in p for p in read_jsonl(out / "programs.jsonl"))
