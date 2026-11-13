# mini-evolve

A gym for coding agents in one domain: market-data and connectivity code in Rust. It has
three parts and two users.

- **Referees** (`examples/*/evaluate.py`) judge a program in its own process against
  workloads it never sees.
- **A task factory** (`gym/`) injects one bug at a time into a correct program and keeps
  only the bugs the referee catches.
- **An RL environment** (`gym/env.py`) lets a trainer use both: feedback is text, the
  reward is pass or fail.

The two users are an RL trainer, which stores what it learns in a model's weights, and
`evolve.py`, a minimal AlphaEvolve-style loop that keeps the model frozen and stores what
it learns in a file: an LLM proposes code diffs, an evaluator scores them, an island
database keeps the best and most diverse programs.

[docs/GYM_PLAN.md](docs/GYM_PLAN.md) has the plan and what exists.
[docs/HANDOFF.md](docs/HANDOFF.md) has the goal and decisions, [docs/REVIEW.md](docs/REVIEW.md)
the known issues, and [docs/README.md](docs/README.md) maps the research material. The
earlier goal, evolving a coding-agent harness for HFT-style Rust work, follows once the
task suite exists.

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

## The gym

    # every single-change bug of the reference, validated; needs cargo
    uv run python -m gym.build examples/feed_arbiter

It writes to `examples/feed_arbiter/tasks/` (git-ignored):

- `tasks.jsonl` – one valid bug per line, with the answer in `description`.
- `rows.jsonl` – the same tasks as trainer rows: prompt, `env_class`, `reward_spec`,
  `extra_info`.
- `report.md` – what happened to every bug, and the yield of each operator.

A bug becomes a task only if it builds and fails checks the reference passes. A bug that
passes is rerun on larger workloads; if it fails there, the everyday check would reward
wrong fixes and the build exits with an error. On the feed arbiter today: 18 bugs, 17
valid, 1 the checks cannot see, none exposing a weak check.

All tasks of one family currently share one correct answer, so they are not yet a
training set: see the first decision in [docs/GYM_PLAN.md](docs/GYM_PLAN.md).

The environment needs the optional group:

    uv sync --group gym

It follows SkyRL-Gym's interface. A solver replies with SEARCH/REPLACE edits; each reply
is compiled and run on one seed's workloads and the failure comes back as text; at the
end the program is judged once on other seeds and that verdict is the whole reward.
[docs/primer/05-rl-gym-flow.md](docs/primer/05-rl-gym-flow.md) draws the flow.

To add a family, give its `evaluate.py` a `check(path, seeds, n)` that returns
`{"passed", "stage", "reason", "tasks"}` (see `gym/__init__.py`), with an anti-gaming test
for every way a wrong program could pass it.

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
    examples/feed_arbiter/    Rust: merge an A/B market-data feed in order; evaluate() scores
                              speed, check() judges right or wrong
    gym/                      task factory and RL environment: mutate, validate, build, env
    tests/                    unit tests and evaluator anti-gaming tests
    docs/HANDOFF.md           goals, decisions, evaluator design for the Rust HFT agent
    docs/GYM_PLAN.md          the plan: decisions, order of work, what exists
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
