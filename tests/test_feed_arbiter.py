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


def test_scan_ignores_comments_and_longer_identifiers():
    spec = importlib.util.spec_from_file_location("feed_arbiter_evaluate", EVALUATOR)
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    assert ev.forbidden(INITIAL) is None
    assert ev.forbidden("// no io, no unsafe\n/* thread */ fn process_message() {}") is None
    assert ev.forbidden("fn f() { let io = 1; }") == "io"
