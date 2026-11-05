# mini-evolve

AlphaEvolve-style search loop, being extended to evolve a Rust HFT coding-agent harness.
Read docs/HANDOFF.md (goals, decisions) and docs/REVIEW.md (known gaps, order of work)
before starting new work.
docs/README.md maps the research material (primer, filtered reading list, notes).

## Commands
- `uv run pytest` – tests (fast, no API key)
- `uv run ruff check .` – lint
- `uv run python evolve.py examples/circle_packing --mock --iterations 50` – smoke run

## Rules
- `evolve.py` stays a single readable file; keep the numbered section layout.
- The evaluator is the durable asset. Any evaluator change needs an anti-gaming test in
  `tests/` showing a cheating candidate scores 0 or `None`.
- Candidate code never runs in the scorer's process and never sees hidden tests or the
  held-out split.
- Model IDs: `claude-haiku-5-5` (fast) and `claude-sonnet-5-5` (strong). Read only `text`
  content blocks from responses; thinking blocks come first.
- Never commit `.env` or `examples/*/runs/`.
