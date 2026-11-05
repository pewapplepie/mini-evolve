import asyncio
import json
import random
from types import SimpleNamespace

import evolve
from evolve import Database, Program, apply_diffs, block_size, flips, idea_of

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
    return read("history.jsonl"), read("ledger.jsonl")


def test_one_lucky_measurement_is_crowned_without_confirmation(tmp_path):
    history, _ = lucky_run(tmp_path, confirm=1)
    assert max(p["score"] for p in history) > 100


def test_confirmation_remeasures_a_would_be_best(tmp_path):
    history, ledger = lucky_run(tmp_path, confirm=3)
    assert max(p["score"] for p in history) < 100            # no lucky score was crowned
    confirmed = [r for r in ledger if "scores" in r]
    assert confirmed and all(len(r["scores"]) == 3 for r in confirmed)
    assert all(r["score"] == sorted(r["scores"])[1] for r in confirmed)    # the median
