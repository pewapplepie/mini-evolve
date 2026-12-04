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

### Later fixes (2026-11-04)
- A SEARCH/REPLACE edit with an empty replacement did not parse, so the proposer could
  not delete code; a deletion followed by another edit spliced the second edit's markers
  into the program. CRLF responses did not parse either. All three now apply.
- Circle packing's `quick_check` ran the whole candidate under the 10 s stage-1 limit,
  so the real time limit was 10 s (the prompt said 60) and every candidate ran twice.
  It is now a static check; the candidate runs once, with 50 s.
- On timeout only the runner was killed. The candidate, a grandchild started by
  `evaluate.py`, kept running. The runner now gets its own process group and the whole
  group is killed, also when the run is cancelled.

### Rust problems (2026-11-04)
- `evolve.py` no longer assumes Python: the initial program is `initial.*`, markers are
  matched without their comment prefix, and the prompt fences code in the problem's
  language.
- `examples/feed_arbiter/` is the first Rust problem, with anti-gaming tests in
  `tests/test_feed_arbiter.py`. It is a single-file optimisation task, not yet the
  coding-agent harness: a step towards hand-off step 1, useful for exercising a noisy,
  compiled evaluator cheaply.
- Open for this problem: the source scan is a deny list, so it is a second layer behind
  `forbid(unsafe_code)` and the stdin hand-over, not a sandbox.

### Noisy selection (2026-11-04)
The first real run on the feed arbiter (30 proposals) reported a best of 184; re-measured
five times the same program scored 152, 152, 153, 153, 186. The loop had crowned a lucky
measurement. Two causes, two fixes:
- The driver allocated its recording buffers inside each timed pass, so page faults
  landed in the measurement, and five passes were too few to warm up. Buffers are now
  allocated once and touched first. Some programs also ran one workload at one of two
  speeds, fixed per process, so each workload is now launched five times and the fastest
  pass counts. Spread across repeated evaluations fell from about 20% to about 2%.
- `--confirm N` evaluates a would-be best N times and scores it by the median (gap 1
  below, in part: programs that are never a would-be best keep a single measurement).
Still open from that run: every island found the same first improvement, and later
proposals repeated earlier ones because the prompt has no record of what was tried.

### Memory for the proposer (2026-11-05)
The loop kept a ledger but never read it, so the proposer saw where the population was
and not where it had been. Changes, each with a test in `tests/test_evolve.py`:
- Every proposal is now in the ledger, including edits that did not apply and duplicates,
  so their tokens are accounted for.
- The prompt carries the last `--history` proposals on the parent's lineage with their
  outcome, and the lines earlier generations removed (EvoTrace found about 30% of added
  lines re-add deleted code). Only this lineage, capped, placed before the current program.
  `--history 0` disables it so runs can be compared.
- Duplicates are detected on a fingerprint that ignores formatting and comments, and a
  child is claimed as seen before evaluation, which closes the race in gap 2 above.
- `programs.jsonl` is written as programs are added, with code, replacing the end-of-run
  `history.jsonl`; `--resume <run_dir>` rebuilds the population, the attempt history and
  the step counter from it and appends to the same files. This closes gap 1 above.
- `scripts/ledger_stats.py` summarises runs so `--history 0` and `--history 10` can be
  compared on repeated ideas, re-added lines, new bests and tokens.
Not done: semantic novelty rejection (embedding distance), a distilled insights block
updated by code every K evaluations, and any measurement of whether the history helps.
That measurement needs real API runs with several seeds per setting.

Fixed after review of the above, each with a test:
- The fingerprint treated every line starting with `#` as a comment, so a Rust edit that
  only added `#[inline(always)]` was discarded as a duplicate, and it dropped indentation,
  so moving a Python line out of a loop was too. It now takes the language.
- The history said that an attempt scored nothing but not why. The evaluator's `reason`
  is now in the ledger and in the prompt when it reports `valid: false`.
- Each island's copy of the initial program has its own id, so islands could not see each
  other's first attempts. Programs with the same code now share their attempts.
- Resume lost every migrated program, failed if `--islands` was smaller than the run's,
  and failed on a ledger line cut off by a crash. Migrations are replayed, `run.json`
  holds the island count and migration interval, and a cut-off last line is dropped.

Still open:
- `idea_repeat` in `scripts/ledger_stats.py` only matches identical wording. On the first
  real feed arbiter run it reports 0%, although one idea was proposed three times on the
  same parent. Do not use it to judge the history until it compares meaning.
- The first `--workers` proposals of a run start before any result exists, so they share
  no history whatever the setting.
- Programs that failed evaluation are not saved, so a resumed run can evaluate one again.

### The gym (2026-11-13)
The project's primary goal moved from harness evolution to building a gym: verified
bug-fix tasks, a referee, and an RL environment (docs/GYM_PLAN.md). Added, each with tests:
- `check()` in the feed arbiter evaluator: right or wrong, no timing, workloads picked by
  a seed. Every cheat the speed evaluator rejects fails it too, and a candidate fitted to
  the seed it was shown fails other seeds.
- `gym/`: nine bug operators, two validation filters, a task builder with a per-operator
  report, and a SkyRL-Gym environment whose feedback comes from one seed and whose reward
  comes from others.
A review of the first plan found three of its claims wrong: that cargo builds would
dominate a rollout (a check is about half a second), that newer GPUs were the risk
(SkyRL needs CUDA 13 and a recent driver on any card), and that a few hundred bugs in two
files were a few hundred tasks (they share two correct answers). The second validation
filter was also first described as "the checks reject the other bugs", which is the
first filter again when all tasks of a variant share their checks; it is now a rerun of
every surviving bug on a stronger check.
Open: one variant only, no sandbox or memory limit around `check()`, no run under a
trainer. See the open items in docs/GYM_PLAN.md.

## Not fixed: worth doing before real runs
1. **No checkpoint or resume.** *Fixed 2026-11-05, see below.* `history.jsonl` is written only at the end and omits
   code (`ledger.jsonl` is written as the run goes, but also has no code). A crash after
   hours loses the population. Write each program (with code) as it
   is added, and add `--resume <run_dir>`.
2. **Duplicate check races.** *Fixed 2026-11-05, see below.* Two workers can generate the same child concurrently;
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
*Superseded on 2026-11-13 by the order of work in docs/GYM_PLAN.md. This list is the order
for the harness goal, which resumes after the task suite exists. Its first point still
holds for anything that runs code a model wrote.*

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
