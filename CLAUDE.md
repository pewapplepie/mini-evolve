# mini-evolve

A gym for Rust market-data coding tasks: a task factory (`gym/`), referees
(`examples/*/evaluate.py`) and an RL environment, plus the AlphaEvolve-style loop
(`evolve.py`) that uses the same referees. Read docs/HANDOFF.md (goal, decisions),
docs/GYM_PLAN.md (order of work) and docs/REVIEW.md (known gaps) before starting new work.
docs/README.md maps the research material (primer, filtered reading list, notes).

## Commands
- `uv run pytest` – tests (fast, no API key)
- `uv run ruff check .` – lint
- `uv run python evolve.py examples/circle_packing --mock --iterations 50` – smoke run
- `uv sync --group gym` – adds skyrl-gym, so the environment's tests run instead of skipping
- `uv run python -m gym.build examples/feed_arbiter` – build and validate the task set

## Rules
- `evolve.py` stays a single readable file; keep the numbered section layout. It is
  maintained, not extended, until the task suite exists (docs/GYM_PLAN.md).
- The evaluator is the durable asset. Any evaluator change needs an anti-gaming test in
  `tests/` showing a cheating candidate scores 0 or `None`.
- Candidate code never runs in the scorer's process and never sees hidden tests or the
  held-out split.
- Model IDs: `claude-haiku-5-5` (fast) and `claude-sonnet-5-5` (strong). Read only `text`
  content blocks from responses; thinking blocks come first.
- Gym tasks: split training and held-out sets by spec variant, never by bug. The RL reward
  is pass or fail from `check()` on hidden seeds; a solver only ever sees the visible seed's
  result. A task's `description` is the answer and never goes into a prompt.
- Never commit `.env`, `examples/*/runs/` or `examples/*/tasks/`.
