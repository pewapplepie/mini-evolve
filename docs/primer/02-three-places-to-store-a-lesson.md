# Three places to store a lesson: worked examples

Companion to `01-evolution-rl-and-harnesses.md`. In every approach something gets smarter;
the only question is which object holds the improvement afterward. Scores and pass counts
below are illustrative unless a source is given.

## 1. AlphaEvolve: the lesson is a file

This is what `evolve.py` does on `examples/circle_packing/`.

- **Generation 0.** `initial.py` places circles on a six-column grid, all the same radius.
  The evaluator scores it.
- **Step 1.** The loop shows Claude the program plus its score and asks for an edit. Claude
  writes "grid wastes corners, use a hexagonal layout" and returns a SEARCH/REPLACE diff.
  The evaluator runs the child. Higher score. It joins the island.
- **Step 2.** The next parent is that child. Claude proposes larger circles in the middle
  and small ones in the gaps. Higher again.
- **End.** The best program is written to `best.py`.

| Program | What it "knows" | Score |
|---|---|---|
| Grid, equal radii | nothing | 1.82 (measured) |
| Hexagonal layout | corners are wasteful | ~2.0 |
| Mixed radii, optimized | fill gaps with small circles | ~2.3 |
| AlphaEvolve's reported best | | ~2.635 (2506.13131) |

Where does the lesson "hexagonal beats grid" live? In `best.py`. Claude is byte-for-byte the
same model it was before the run. A new run for 30 circles starts from zero unless `best.py`
is pasted into the prompt. The thing shipped is the program. The model is only the mutation
operator.

## 2. RL: the lesson is a weight change

Here the model itself is improved, and there is no file to ship. One update in a
GRPO-style setup on a coding task:

- **Sample.** Give the model a task, say "the FIX session drops when the counterparty sends a
  TestRequest; fix it." Let it attempt the task several times from the same prompt, each
  attempt a full tool-using run in a sandbox.
- **Score.** Hidden tests run on each attempt. Suppose two attempts pass and six fail.
- **Compare within the group.** Passing attempts get a positive advantage, failing ones
  negative. This is a tournament, the same idea as island selection.
- **Update.** A gradient step makes every token sequence in the passing attempts slightly
  more probable and the failing ones less probable. If the passing attempts ran
  `cargo test` before finishing and echoed the TestReqID in the Heartbeat, those habits get
  a little stronger.
- **Repeat** over tens of thousands of tasks.

| Before training | After training |
|---|---|
| Often declares done without running tests | Tends to run tests unprompted |
| Guesses at FIX heartbeat semantics | Tends to echo TestReqID correctly |
| Behaviour comes from a prompt someone wrote | Behaviour comes from the weights, with an empty prompt |

Where does the lesson live? Spread across billions of parameters as a tendency. It cannot
be read, diffed, or reverted one piece at a time. It generalizes to tasks nobody trained on,
if training was broad. It also requires the weights, so this route means an open model on a
GPU node, not Claude through an API.

## 3. Harness evolution: the lesson is the office around a frozen model

The model is frozen, as in AlphaEvolve. But the evolved program is not a solution. It is an
agent that calls the frozen model and solves tasks.

- **Generation 0.** `examples/coding_agent/initial.py` (planned) is a bare loop: a system
  prompt, three tools for reading files, editing files and running cargo, and a "stop when
  the model says done" rule. Evaluate it on the Rust task suite. Suppose a third of tasks
  pass.
- **Read the failures.** The ledger shows two patterns: the agent says done without running
  tests, and it gets FIX checksums wrong.
- **Step 1.** The proposer, also Claude, is shown the harness code and the failure summary.
  It proposes an edit to the workflow: "before returning, run `cargo test`; if it fails,
  continue the loop." Not an edit to any solution, an edit to the agent. Re-evaluate on all
  tasks. More pass.
- **Step 2.** The proposer adds a `fix_spec` tool that returns tag definitions and the
  checksum rule from a local spec file. More FIX tasks pass.
- **Step 3.** The proposer adds a memory file where the agent appends mistakes it made,
  read at the start of each task. Some tasks improve, one regresses. The regression gate
  must catch that.

| Harness version | Change | What the lesson looks like |
|---|---|---|
| v0 | bare loop | nothing |
| v1 | mandatory test step in the workflow | a line of control flow |
| v2 | spec lookup tool | a tool plus a data file |
| v3 | mistake memory | a file the agent reads and writes |

The lesson lives in code that can be read, diffed and reverted. Claude did not change. The
same failure gets fixed in three different places across the three approaches:

| Failure: the agent skips tests | Where the fix lands |
|---|---|
| AlphaEvolve on a solution | not applicable; there is no agent, the program is the solution |
| RL | the weights make "run tests" more probable |
| Harness evolution | the workflow forces a test run before stopping |

## How the harness loop differs from the circle-packing loop

The machinery is the same. Four things change because the evolved object now contains a
model and runs code. Each maps to an item in `docs/REVIEW.md`.

- **Fitness is noisy.** Circle packing scores a program identically every time. A harness
  gives a different result each run because the inner model samples. Single-run pass@1 on
  SWE-bench Verified varies 2.2–6.0 pp by run (2602.07150). One run per candidate selects
  luck, so candidates need repeated seeded runs and paired comparison.
- **Fitness is slow and costly.** Circle packing takes under a second per candidate. A
  harness takes minutes per task across many tasks, with real API spend, before one child
  gets a score. AHE's ten iterations took about 32 hours (2604.25850).
- **The genome must generalize.** A packing solves one instance. A harness must solve tasks
  it never saw, so the suite needs a held-out split and the acceptance step needs regression
  gates (2606.09498, 2610.22466).
- **The evaluated thing is dangerous.** A packing returns numbers. A harness holds an API
  key, writes files, and runs cargo on LLM-written Rust. The sandbox comes first.

## Two Claudes

Two model instances appear in the harness loop, and it helps to name them.

- **The proposer** mutates the harness, exactly as in circle packing.
- **The worker** runs inside the harness and solves tasks.

Both are frozen. Everything that improves across generations is the text between them, and
that text is what gets carried to the next model version when Claude changes. The 2026
evidence says to treat that upgrade as a fresh, regression-gated evolution run seeded with
the old harness, expecting to delete scaffolding rather than add it (2604.25850; Anthropic
harness-design post).
