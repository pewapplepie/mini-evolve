# mini-evolve

A minimal AlphaEvolve-style loop: an LLM proposes code diffs, an evaluator scores them,
an island database keeps the best and most diverse programs.

The long-term goal is to evolve a coding-agent harness specialised as a Rust data
engineer for HFT-style systems (FIX, WebSocket market data, streaming pipelines).
See [docs/HANDOFF.md](docs/HANDOFF.md) for the plan and [docs/REVIEW.md](docs/REVIEW.md)
for known issues and the revised order of work.

## Setup

Requires [uv](https://docs.astral.sh/uv/) (Python 3.12 is installed automatically).

    uv sync
    cp .env.example .env        # then fill in ANTHROPIC_API_KEY

## Run

    # no API key; random numeric tweaks, tests the plumbing
    uv run python evolve.py examples/circle_packing --mock --iterations 150 --workers 8

    # real run (loads the key from .env)
    uv run --env-file .env python evolve.py examples/circle_packing --iterations 200 --workers 8

Each run saves to `examples/<problem>/runs/<timestamp>/` (git-ignored):

- `best.py` – best program found.
- `ledger.jsonl` – one line per evaluated edit, written as it happens: parent, score
  delta, tasks gained and lost, change in EVOLVE-block size, the proposer's stated
  idea, model and tokens.
- `lineage.md` – the winner's version history, root first, as a table.
- `history.jsonl` – every program kept (without code).

Use the ledger to tell real gains from growth: an edit that gains no task while the
code grows is a candidate for removal.

## Test

    uv run pytest
    uv run ruff check .

## Adding a problem

Make a folder under `examples/` with:

- `initial.py` – starting program; the editable region sits between
  `# EVOLVE-BLOCK-START` and `# EVOLVE-BLOCK-END`. Edits outside it are rejected.
- `evaluate.py` – `evaluate(path) -> {"score": float, ...}`. Return
  `"tasks": {name: value in [0, 1]}` too (1 = pass) to get per-task attribution in
  the ledger. Optional
  `quick_check(path) -> bool` (cascade stage 1).
- `problem.md` – optional plain-English description put in the prompt.

Run the candidate in its own process inside `evaluate.py` and validate only the data it
returns (see `examples/circle_packing/evaluate.py`). Never trust anything the candidate
can reach.

## Layout

    evolve.py                 the whole loop: database, prompt, LLM, diffs, evaluation
    examples/circle_packing/  26 circles in a unit square (AlphaEvolve ~2.635, baseline 1.82)
    tests/                    unit tests and evaluator anti-gaming tests
    docs/HANDOFF.md           goals, decisions, evaluator design for the Rust HFT agent
    docs/REVIEW.md            review findings and recommended next steps

## Safety

Candidate code runs as a subprocess with a timeout, not in a real sandbox. Run inside a
container or VM before letting it evolve for long, and before evolving agents that run
code.
