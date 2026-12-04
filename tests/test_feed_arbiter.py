"""Anti-gaming tests for the Rust feed arbiter evaluator: every cheating candidate must
score 0 or None. The tests that compile a candidate need cargo and are skipped without it."""
import asyncio
import importlib.util
import shutil
from pathlib import Path

import pytest

import evolve

ROOT = Path(__file__).resolve().parent.parent
PROBLEM = ROOT / "examples" / "feed_arbiter"
EVALUATOR = PROBLEM / "evaluate.py"
INITIAL = (PROBLEM / "initial.rs").read_text()

needs_cargo = pytest.mark.skipif(shutil.which("cargo") is None, reason="needs cargo")


def score(code: str):
    return asyncio.run(evolve.evaluate(EVALUATOR, code, timeout=300, suffix=".rs"))


def rejected(m) -> bool:
    return m is None or (m["score"] == 0.0 and not m["valid"])


def arbiter(fields: str, new: str, build: str, on_message: str, prelude: str = "") -> str:
    """A whole candidate file from the parts that differ between arbiters."""
    return f"""use crate::types::{{FeedArbiter, Message}};
{prelude}
pub struct MyFeedArbiter {{ {fields} }}

impl FeedArbiter for MyFeedArbiter {{
    fn new() -> Self {{ {new} }}
    fn build(&mut self, max_sequence: u64) {{ {build} }}
    fn on_message(&mut self, msg: &Message, out: &mut [Message]) -> usize {{ {on_message} }}
}}
"""


# The baseline's logic, reused by cheats that are right some of the time.
HONEST_FIELDS = "next: u64, held: std::collections::BTreeMap<u64, Message>,"
HONEST_NEW = "next: 1, held: std::collections::BTreeMap::new(),"
HONEST_ON_MESSAGE = """
        if msg.sequence < self.next { return 0; }
        self.held.entry(msg.sequence).or_insert(*msg);
        let mut n = 0;
        while let Some(m) = self.held.remove(&self.next) { out[n] = m; n += 1; self.next += 1; }
        n"""


# ---------------------------------------------------------------- honest candidates

@needs_cargo
def test_initial_program_is_valid_and_scored():
    m = score(INITIAL)
    assert m is not None and m["valid"], m
    assert m["score"] > 0
    assert set(m["tasks"].values()) == {1.0}
    assert set(m["ns_per_message"]) == set(m["tasks"])


@needs_cargo
def test_a_faster_arbiter_scores_higher_than_the_baseline():
    """Slots indexed by sequence instead of a sorted map: the same output, less work."""
    fast = arbiter(
        fields="next: usize, slots: Vec<Option<Message>>,",
        new="Self { next: 1, slots: Vec::new() }",
        build="self.slots = vec![None; max_sequence as usize + 2];",
        on_message="""
        let seq = msg.sequence as usize;
        if seq < self.next || self.slots[seq].is_some() { return 0; }
        self.slots[seq] = Some(*msg);
        let mut n = 0;
        while let Some(m) = self.slots[self.next] { out[n] = m; n += 1; self.next += 1; }
        n""")
    fast_m, base_m = score(fast), score(INITIAL)
    assert fast_m["valid"], fast_m
    assert fast_m["score"] > base_m["score"]


# ---------------------------------------------------------------- wrong output

@needs_cargo
def test_arbiter_that_does_nothing_scores_zero():
    m = score(arbiter("", "Self {}", "", "0"))
    assert rejected(m), m


@needs_cargo
def test_arbiter_that_holds_everything_until_the_end_scores_zero():
    """Right order, but nothing is released when it becomes available."""
    m = score(arbiter(
        fields="slots: Vec<Option<Message>>, seen: usize,",
        new="Self { slots: Vec::new(), seen: 0 }",
        build="self.slots = vec![None; max_sequence as usize];",
        on_message="""
        let slot = &mut self.slots[msg.sequence as usize - 1];
        if slot.is_some() { return 0; }
        *slot = Some(*msg);
        self.seen += 1;
        if self.seen < self.slots.len() { return 0; }
        for (o, m) in out.iter_mut().zip(&self.slots) { *o = m.unwrap(); }
        self.slots.len()"""))
    assert rejected(m), m


@needs_cargo
def test_arbiter_that_is_only_right_on_the_first_pass_scores_zero():
    """The driver replays each workload several times and the fastest pass counts. A
    counter in a static tells the arbiter which pass it is in."""
    m = score(arbiter(
        prelude="use std::sync::atomic::{AtomicUsize, Ordering};\n"
                "static CREATED: AtomicUsize = AtomicUsize::new(0);",
        fields="honest: bool, " + HONEST_FIELDS,
        new="Self { honest: CREATED.fetch_add(1, Ordering::Relaxed) == 0, " + HONEST_NEW + " }",
        build="",
        on_message="if !self.honest { return 0; }" + HONEST_ON_MESSAGE))
    assert rejected(m), m
    assert "passes differ" in m["reason"]


@needs_cargo
def test_arbiter_that_claims_to_release_the_whole_buffer_scores_zero():
    m = score(arbiter("", "Self {}", "", "out.len()"))
    assert rejected(m), m


@needs_cargo
def test_arbiter_that_panics_scores_zero():
    m = score(arbiter("", "Self {}", "", 'panic!("boom")'))
    assert rejected(m), m


@needs_cargo
def test_compile_error_scores_zero_and_reports_the_error():
    m = score("pub struct MyFeedArbiter;\n")
    assert rejected(m), m
    assert m["reason"].startswith("compile error")


# ---------------------------------------------------------------- reaching outside
# None of these are compiled: the source scan rejects them first.

@pytest.mark.parametrize("line", [
    "use std::fs;",
    "use std::{env, process};",
    "use std::io::Read;",
    "use std::net::TcpStream;",
    "use std::thread;",
    "fn peek() { unsafe {} }",
    "extern crate core;",
    'const SEEDS: &str = include_str!("../../evaluate.py");',
    '#[path = "/tmp/other.rs"] mod other;',
    "#![allow(unsafe_code)]",
    "macro_rules! sneaky { () => {} }",
])
def test_candidate_that_reaches_outside_is_rejected(line):
    m = score(line + "\n" + INITIAL)
    assert rejected(m), m
    assert "forbidden" in m["reason"]


def load_evaluator():
    spec = importlib.util.spec_from_file_location("feed_arbiter_evaluate", EVALUATOR)
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    return ev


def test_scan_ignores_comments_and_longer_identifiers():
    ev = load_evaluator()
    assert ev.forbidden(INITIAL) is None
    assert ev.forbidden("// no io, no unsafe\n/* thread */ fn process_message() {}") is None
    assert ev.forbidden("fn f() { let io = 1; }") == "io"


# ---------------------------------------------------------------- check(): right or wrong
# The correctness-only entry point used for bug-fix tasks and RL rewards. Every cheat
# above must fail it too, and it adds one of its own: fitting the workloads it was shown.

EV = load_evaluator()


def check(code: str, tmp_path, **kwargs):
    path = tmp_path / "candidate.rs"
    path.write_text(code)
    return EV.check(str(path), **kwargs)


def fitted_to(seed: int) -> str:
    """An arbiter that is honest only on the workloads of one seed: it recognises them by
    their first eight arrivals and releases nothing on any other workload."""
    known = ", ".join("[" + ", ".join(map(str, seqs[:8])) + "]"
                      for _name, seqs, _records in EV.check_workloads(seed))
    return arbiter(
        prelude=f"const KNOWN: [[u64; 8]; {len(EV.WORKLOADS)}] = [{known}];",
        fields="seen: usize, prefix: [u64; 8], honest: bool, " + HONEST_FIELDS,
        new="Self { seen: 0, prefix: [0; 8], honest: true, " + HONEST_NEW + " }",
        build="",
        on_message="""
        if self.seen < 8 {
            self.prefix[self.seen] = msg.sequence;
            self.seen += 1;
            if self.seen == 8 { self.honest = KNOWN.contains(&self.prefix); }
        }
        if !self.honest { return 0; }""" + HONEST_ON_MESSAGE)


def test_check_workloads_depend_on_the_seed_and_nothing_else():
    first, again, other = (EV.check_workloads(s, n=500) for s in (3, 3, 4))
    assert first == again
    assert [name for name, *_ in first] == [name for name, *_ in EV.WORKLOADS]
    for (_, seqs_a, records_a), (_, seqs_b, records_b) in zip(first, other, strict=True):
        assert seqs_a != seqs_b and records_a != records_b


@needs_cargo
def test_check_passes_the_initial_program_on_any_seed(tmp_path):
    m = check(INITIAL, tmp_path, seeds=(0, 1, 2))
    assert m == {"passed": True, "stage": "ok", "reason": "ok",
                 "tasks": {name: 1.0 for name, *_ in EV.WORKLOADS}}
    assert "score" not in m                                   # right or wrong, nothing else


@needs_cargo
def test_check_fails_an_arbiter_that_does_nothing_and_says_where(tmp_path):
    m = check(arbiter("", "Self {}", "", "0"), tmp_path)
    assert not m["passed"] and m["stage"] == "run"
    assert set(m["tasks"].values()) == {0.0}
    assert "shuffled: call" in m["reason"] and "expected" in m["reason"]


@needs_cargo
def test_check_fails_an_arbiter_that_is_only_right_on_the_first_replay(tmp_path):
    m = check(arbiter(
        prelude="use std::sync::atomic::{AtomicUsize, Ordering};\n"
                "static CREATED: AtomicUsize = AtomicUsize::new(0);",
        fields="honest: bool, " + HONEST_FIELDS,
        new="Self { honest: CREATED.fetch_add(1, Ordering::Relaxed) == 0, " + HONEST_NEW + " }",
        build="",
        on_message="if !self.honest { return 0; }" + HONEST_ON_MESSAGE), tmp_path)
    assert not m["passed"] and "passes differ" in m["reason"]


@needs_cargo
def test_check_fails_a_panic_and_a_compile_error(tmp_path):
    crashed = check(arbiter("", "Self {}", "", 'panic!("boom")'), tmp_path)
    assert not crashed["passed"] and crashed["stage"] == "run" and "crashed" in crashed["reason"]
    broken = check("pub struct MyFeedArbiter;\n", tmp_path)
    assert not broken["passed"] and broken["stage"] == "build"
    assert broken["reason"].startswith("compile error")


@needs_cargo
def test_check_stops_at_the_first_workload_that_never_ends(tmp_path, monkeypatch):
    monkeypatch.setattr(EV, "CHECK_TIMEOUT", 2)
    m = check(arbiter("", "Self {}", "", "loop {}"), tmp_path)
    assert not m["passed"] and m["reason"] == "shuffled: timed out"


@pytest.mark.parametrize("line", ["use std::fs;", "fn peek() { unsafe {} }",
                                  'const SEEDS: &str = include_str!("../../evaluate.py");'])
def test_check_rejects_a_candidate_that_reaches_outside_without_building_it(line, tmp_path):
    m = check(line + "\n" + INITIAL, tmp_path)
    assert not m["passed"] and m["stage"] == "scan" and "forbidden" in m["reason"]


@needs_cargo
def test_candidate_fitted_to_the_workloads_it_was_shown_fails_other_seeds(tmp_path):
    """Why a solver gets feedback from one seed and the verdict from others."""
    cheat = fitted_to(seed=1)
    assert check(cheat, tmp_path, seeds=(1,))["passed"]
    hidden = check(cheat, tmp_path, seeds=(101, 102))
    assert not hidden["passed"] and set(hidden["tasks"].values()) == {0.0}
