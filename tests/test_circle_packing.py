"""The evaluator is the durable asset: these tests pin down that it cannot be gamed
by the kinds of programs an LLM will eventually stumble onto."""
import asyncio
import importlib.util
import os
import signal
import time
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


def test_timeout_kills_the_candidate_process(tmp_path):
    """The candidate is a grandchild of evolve.py: killing only the runner would
    leave an infinite loop spinning after the evaluation is reported as failed."""
    pid_file = tmp_path / "pid"
    code = ("import os\n"
            "def construct_packing():\n"
            f"    open({str(pid_file)!r}, 'w').write(str(os.getpid()))\n"
            "    while True:\n"
            "        pass\n")
    assert asyncio.run(evolve.evaluate(EVALUATOR, code, timeout=3)) is None
    pid = int(pid_file.read_text())
    try:
        for _ in range(20):                      # give the kernel a moment to reap it
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        raise AssertionError(f"candidate process {pid} survived the timeout")
    finally:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def load_evaluator():
    spec = importlib.util.spec_from_file_location("circle_packing_evaluate", EVALUATOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_quick_check_never_runs_the_candidate(tmp_path):
    """Stage 1 has a short time limit. Running the candidate there would cap every
    program at that limit and run it twice."""
    marker = tmp_path / "ran"
    cand = tmp_path / "cand.py"
    cand.write_text(f"open({str(marker)!r}, 'w').close()\n"
                    "def construct_packing():\n"
                    "    return [], []\n")
    assert load_evaluator().quick_check(str(cand)) is True
    assert not marker.exists()


def test_quick_check_rejects_program_without_entry_point(tmp_path):
    cand = tmp_path / "cand.py"
    cand.write_text("x = 1\n")
    assert load_evaluator().quick_check(str(cand)) is False


def test_wrong_count_scores_zero():
    code = "def construct_packing():\n    return [(0.5, 0.5)], [0.4]\n"
    m = score(code)
    assert m is None or m["score"] == 0.0
