"""The evaluator is the durable asset: these tests pin down that it cannot be gamed
by the kinds of programs an LLM will eventually stumble onto."""
import asyncio
from pathlib import Path

import evolve

ROOT = Path(__file__).resolve().parent.parent
EVALUATOR = ROOT / "examples" / "circle_packing" / "evaluate.py"


def score(code: str):
    return asyncio.run(evolve.evaluate(EVALUATOR, code, timeout=30))


def test_initial_program_scores_baseline():
    m = score((ROOT / "examples" / "circle_packing" / "initial.py").read_text())
    assert m is not None and m["valid"]
    assert abs(m["score"] - 26 * 0.07) < 1e-6


def test_overlapping_packing_scores_zero():
    code = "def construct_packing():\n    return [(0.5, 0.5)] * 26, [0.1] * 26\n"
    m = score(code)
    assert m is not None and m["score"] == 0.0 and not m["valid"]


def test_nan_centers_are_rejected():
    code = ("def construct_packing():\n"
            "    return [(float('nan'), float('nan'))] * 26, [0.5] * 26\n")
    m = score(code)
    assert m is None or m["score"] == 0.0


def test_monkeypatching_math_does_not_fool_validator():
    code = ("import math\n"
            "math.hypot = lambda *a: 1e9\n"
            "def construct_packing():\n"
            "    return [(0.5, 0.5)] * 26, [0.5] * 26\n")
    m = score(code)
    assert m is None or m["score"] == 0.0


def test_spoofed_stdout_result_is_ignored():
    code = ("import atexit\n"
            "atexit.register(lambda: print('{\"score\": 999.0, \"ok\": true}'))\n"
            "def construct_packing():\n"
            "    return [(0.5, 0.5)] * 26, [0.01] * 26\n")
    m = score(code)
    assert m is None or m["score"] < 3.0


def test_crash_returns_none():
    assert score("def construct_packing():\n    raise RuntimeError('boom')\n") is None


def test_infinite_loop_times_out():
    code = "def construct_packing():\n    while True:\n        pass\n"
    assert asyncio.run(evolve.evaluate(EVALUATOR, code, timeout=3)) is None
