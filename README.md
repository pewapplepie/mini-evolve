# mini-evolve

A minimal AlphaEvolve-style loop: an LLM proposes code diffs, an evaluator scores them,
an island database keeps the best and most diverse programs.

The long-term goal is to evolve a coding-agent harness specialised as a Rust data
engineer for HFT-style systems (FIX, WebSocket market data, streaming pipelines).
See [docs/HANDOFF.md](docs/HANDOFF.md) for the plan and [docs/REVIEW.md](docs/REVIEW.md)
for known issues and the revised order of work.
[docs/README.md](docs/README.md) maps the rest of the research material.

## Setup

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12 is installed automatically).

    uv sync
    cp .env.example .env        # then fill in ANTHROPIC_API_KEY

## Run

    # no API key; random numeric tweaks, tests the plumbing
    uv run python evolve.py examples/circle_packing --mock --iterations 150 --workers 8

    # real run (loads the key from .env)
    uv run --env-file .env python evolve.py examples/circle_packing --iterations 200 --workers 8

    # Rust problem (needs cargo); each evaluation compiles the candidate, so allow more time
    uv run --env-file .env python evolve.py examples/feed_arbiter --iterations 100 --workers 4 --timeout 120 --confirm 3

Each run saves to `examples/<problem>/runs/<timestamp>/` (git-ignored):

- `best.py` (or `best.rs`, matching the initial program) – best program found.
- `ledger.jsonl` – one line per proposal, written as it happens: status (`ok`, `failed`,
  `bad_diff`, `dup`), parent, score delta, tasks gained and lost, change in EVOLVE-block
  size, the proposer's stated idea, model and tokens.
- `programs.jsonl` – every program kept, with code, written as it is added. It is the
  checkpoint: `--resume examples/<problem>/runs/<timestamp>` continues a run from it,
  appending to the same files.
- `run.json` – the island count and migration interval the run started with. A resumed
  run uses these, not the command line, so its islands are rebuilt exactly as they were.
- `lineage.md` – the winner's version history, root first, as a table.

Use the ledger to tell real gains from growth: an edit that gains no task while the
code grows is a candidate for removal.

## Memory for the proposer

The ledger is also read back during the run. Each prompt carries the last `--history`
proposals made on the parent's lineage, with their outcome (score delta, the evaluator's
reason when it rejected the program, failed, did not apply, duplicate), and the lines
earlier generations removed, so the proposer does not retry or re-add what the run already
tried. Islands share what was tried on the initial program, which they all start from.
Duplicates are detected on a fingerprint that ignores comments and spacing but keeps
Python's indentation and Rust's `#[...]` attributes, and a child is claimed as seen before
its evaluation so two workers cannot evaluate the same program. `--history 0` turns the
section off.

Whether this memory earns its tokens is an experiment, not an assumption. Run the same
problem with `--history 0` and `--history 10`, the same `--seed` and budget, several seeds
each, and compare:

    uv run python scripts/ledger_stats.py examples/circle_packing/runs/*

It prints, per run, proposals by status, new bests, best score, tokens, how often an idea
was repeated on the same parent, and what share of added lines re-added code the lineage
had removed. `--mock` cannot test this: the mock proposer ignores the prompt.

## Test

    uv run pytest
    uv run ruff check .

## Adding a problem

Make a folder under `examples/` with:

- `initial.py` – starting program; the editable region sits between
  `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END`. Edits outside it are rejected.
  Any language works: name the file `initial.<ext>` and put the two markers in that
  language's comments (`// EVOLVE-BLOCK-START` in `initial.rs`). `evaluate.py` receives
  the candidate as a file with the same extension.
- `evaluate.py` – `evaluate(path) -> {"score": float, ...}`. Return
  `"tasks": {name: value in [0, 1]}` too (1 = pass) to get per-task attribution in
  the ledger. Optional
  `quick_check(path) -> bool` (cascade stage 1). It gets at most 10 s, so keep it
  cheap and do not run the whole candidate in it.
- `problem.md` – optional plain-English description put in the prompt.

Run the candidate in its own process inside `evaluate.py` and validate only the data it
returns (see `examples/circle_packing/evaluate.py`). Never trust anything the candidate
can reach.

## Layout

    evolve.py                 the whole loop: database, prompt, LLM, diffs, evaluation
    examples/circle_packing/  26 circles in a unit square (AlphaEvolve ~2.635, baseline 1.82)
    examples/feed_arbiter/    Rust: merge an A/B market-data feed in order; score is speed
    tests/                    unit tests and evaluator anti-gaming tests
    docs/HANDOFF.md           goals, decisions, evaluator design for the Rust HFT agent
    docs/REVIEW.md            review findings and recommended next steps
    docs/README.md            map of all research material, with reading paths
    docs/primer/              concepts: evolution vs RL vs harness, context, memory, RL gym
    docs/READING_LIST.md      cited papers tiered by lab, venue and citations
    reports/, research_notes/ synthesis and verified raw notes
    scripts/litcheck.py       refresh venues, citations and affiliations for arXiv IDs
    scripts/ledger_stats.py   compare runs: statuses, bests, tokens, repeated ideas, re-added lines

## The Rust problem

`examples/feed_arbiter/` evolves one Rust file. Its evaluator compiles the candidate into
a fixed driver crate, runs it as its own process on workloads generated by the evaluator,
and judges the recorded output in Python. A wrong answer scores 0; a right one scores
millions of messages per second. Candidates are limited to safe Rust and the standard
library, and may not touch files, the environment, processes, the network or threads.

Timing is noisy, and a search that keeps the highest score will find the lucky
measurements. Two things guard against that:

- The evaluator launches each workload several times and scores the fastest pass.
  Repeated evaluations of one program now differ by about 2–3% on a laptop.
- `--confirm 3` makes the loop evaluate a would-be best three times and score it by the
  median before crowning it. The ledger records every measurement in `scores`.

A gain smaller than the spread is still not evidence. Re-measure the winner against its
parent before believing a small one. `--mock` only checks the plumbing here: it nudges
decimal constants, and the Rust baseline has none.

## Safety

Candidate code runs as a subprocess with a timeout, not in a real sandbox. Run inside a
container or VM before letting it evolve for long, and before evolving agents that run
code.
