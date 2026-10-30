import asyncio
from types import SimpleNamespace

import evolve
from evolve import Database, Program, apply_diffs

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
            content=[SimpleNamespace(type="thinking", thinking=""),
                     SimpleNamespace(type="text", text="hello")])

    llm.client = SimpleNamespace(messages=SimpleNamespace(create=create))
    assert asyncio.run(llm.propose("p")) == "hello"
