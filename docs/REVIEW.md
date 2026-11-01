# Review of the mini-evolve hand-off (2026-10-29)

Scope: `HANDOFF.md`, `evolve.py`, `examples/circle_packing/`. Findings were reproduced
before fixing; each fix has a test in `tests/`.

## Fixed in this repo

### Evaluator could be gamed (3 confirmed exploits)
The original circle-packing evaluator scored these programs far above the true optimum
(~2.635):

| Exploit | Original score | Cause |
|---|---|---|
| Return `nan` centers, radii 0.5 | 13.0 | every comparison with NaN is `False`, so bounds and overlap checks pass |
| `math.hypot = lambda *a: 1e9` at import | 13.0 | candidate ran in the evaluator's process and shared its `math` module |
| `atexit` prints `{"score": 999}` | 999.0 | runner read the result from the last stdout line |

Fixes:
- `evaluate.py` runs the candidate in its own interpreter and only receives numbers back;
  validation rejects non-finite values.
- `evolve.py` runner writes the result to a file the parent names; candidate stdout and
  stderr are discarded. Non-finite scores are rejected for every problem.

This matters more than circle packing: the HFT agent evaluator will face an optimizer
far better at finding holes. **Rule: candidate code never shares a process (or
filesystem view of hidden tests) with the scorer.**

### LLM call would fail on current models
`msg.content[0].text` assumed the first block is text. Claude Haiku 5.5 and Sonnet 5.5
run adaptive thinking by default and return a thinking block first, so every real
proposal would have raised and been counted as `failed`. `--mock` never exercised this.
Now joins only `text` blocks, raises on `stop_reason == "refusal"`, and `max_tokens`
went from 4000 to 16000 so thinking does not truncate the diff.

### Smaller fixes
- `apply_diffs` accepted an empty SEARCH (prepends text to the file) and edits outside
  the EVOLVE block. Both are now rejected.
- Migration fired only when the step whose number was a multiple of `--migrate-every`
  produced a valid program; bad diffs or duplicates on that step skipped it. Now counts
  added programs.
- On timeout the killed process was never awaited (zombie processes over long runs).
- Code needs Python 3.10+ (`int | None`); your default `python3` is 3.8.5. Pinned to
  3.12 via `uv` and `.python-version`.

## Not fixed: worth doing before real runs
1. **No checkpoint or resume.** `history.jsonl` is written only at the end and omits
   code (`ledger.jsonl` is written as the run goes, but also has no code). A crash after
   hours loses the population. Write each program (with code) as it
   is added, and add `--resume <run_dir>`.
2. **Duplicate check races.** Two workers can generate the same child concurrently;
   both get evaluated. Cheap for circle packing, expensive for agent evaluation. Add the
   code to `seen_code` before evaluating.
3. **No cost budget.** Tokens per call are now logged in `ledger.jsonl` and totalled
   in the final stats, but nothing stops the run at a budget yet.

## Hand-off plan: gaps for the Rust HFT agent stage
1. **Noise.** An agent harness scored on N tasks is stochastic. Selection on one run per
   candidate mostly selects noise. Run each candidate on the same task seeds, report a
   confidence interval, and only promote a "new best" when it clears the old best by more
   than the noise. Measure variance of the *initial* harness first (10 runs) to size N.
2. **Evaluation cost and time.** The default `--timeout 60` and a 10 s quick stage are
   far too short for `cargo build` + tests. Plan for pre-built container images with
   vendored crates (offline), a shared `CARGO_TARGET_DIR` or sccache, and per-task time
   budgets. Estimate $ per candidate before starting a run.
3. **The evaluated agent holds an API key.** Inside the sandbox the evolving harness
   calls Claude. Route it through a local proxy with a per-evaluation token budget
   instead of passing the raw key in.
4. **Hidden tests must not be readable by the agent.** Mount them only after the agent
   finishes, in a separate scoring step. Same for the held-out split: keep it out of
   the evaluator path entirely, used only by the release-gate script.
5. **Gate scoring is too sparse early.** `clippy -D warnings` failing scores 0, so a
   weak initial harness gives the search no gradient. Consider partial credit early,
   tightening to a hard gate later.
6. **Performance metric is noisy.** Wall-clock p99 inside shared containers will
   swamp real differences. Prefer instruction counts (e.g. iai-callgrind) or allocation
   counts for the score; keep criterion for the release gate on fixed hardware.
7. **"No unjustified unsafe"** is not mechanically checkable. Use `#![forbid(unsafe_code)]`
   in task crates and allow-list the few tasks where `unsafe` is the point.

## Suggested order (revised)
1. Sandbox first (container, no network except the LLM proxy). Everything after this
   runs code written by an LLM.
2. Three FIX tasks (Logon/Heartbeat, TestRequest, sequence gap) with a scripted
   counterparty and hidden tests. Hand-solve each once to validate the task.
3. Minimal tool-using agent in `examples/coding_agent/initial.py`; measure its variance.
4. `evaluate.py` with per-category metrics, then the evolve run.
5. Held-out split + release-gate script; grow the suite from real incidents.

## Reading list note
Several arXiv IDs in `HANDOFF.md` (2605.x–2609.x) could not be verified from here.
Check them before citing.
