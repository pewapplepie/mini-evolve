# The gym plan

Decided 2026-11-13. This replaces the order of work in `docs/REVIEW.md` and the next steps
in `docs/HANDOFF.md`. The flow is drawn in `docs/primer/05-rl-gym-flow.md`. arXiv IDs refer
to rows in `docs/READING_LIST.md`.

## Goal

Build a gym for coding agents in one domain: market-data and connectivity code in Rust.
A gym is a factory that makes verified practice tasks, a referee that judges a program
right or wrong, and a thin environment that lets a trainer use both. The method adapts
SWE-smith (2504.21798), R2E-Gym (2504.07164) and Self-play SWE-RL (2512.18552) to a domain
none of them covers.

The gym has two consumers. The RL track trains a small open model and stores what it
learns in weights. The evolve loop, `evolve.py`, keeps Claude frozen and stores what it
learns in files. The earlier goal, evolving a coding-agent harness, is now a later
consumer of the same tasks, not the next step. Until the task suite exists, `evolve.py` is
maintained and its tests stay green, but it gets no new features.

This is an adaptation, not a reproduction: no paper's numbers apply to a new domain. To
keep it honest the project reports the statistics those papers report (the share of
generated bugs that become valid tasks, per operator; the base model's solve rate) and
runs one stock example first as a known-good baseline.

## What exists (2026-11-13)

| Piece | Where | State |
|---|---|---|
| Referee, correctness only | `check()` in `examples/feed_arbiter/evaluate.py` | done, about 0.5 s per call on a 4-core container |
| Bug generator | `gym/mutate.py` | done, nine text-level operators |
| Validation, both filters | `gym/validate.py` | done |
| Task builder and report | `python -m gym.build examples/feed_arbiter` | done |
| Environment | `gym/env.py`, SkyRL-Gym | done and tested with scripted replies; never run under a trainer |
| Spec variants | | not started |
| Any training or calibration run | | not started; needs a GPU |

First real result, feed arbiter, one variant:

| Operator | Generated | Valid | Checks cannot see | Weak check | Does not build |
|---|---|---|---|---|---|
| relational | 1 | 1 | 0 | 0 | 0 |
| arithmetic | 2 | 2 | 0 | 0 | 0 |
| literal | 8 | 8 | 0 | 0 | 0 |
| loop_once | 1 | 1 | 0 | 0 | 0 |
| negate | 1 | 1 | 0 | 0 | 0 |
| drop_statement | 4 | 4 | 0 | 0 | 0 |
| drop_guard | 1 | 0 | 1 | 0 | 0 |
| **Total** | **18** | **17** | **1** | **0** | **0** |

The one bug the checks cannot see removes the test for already-released messages. The
output stays right; the arbiter holds stale duplicates forever and runs slower. It is a
real bug that a correctness check cannot make into a task.

These 17 tasks are one task for the purpose of generalization. See the first decision.

## Decisions, and why

1. **The unit is the spec variant, not the bug.** Every bug in one reference file has the
   same correct answer, that file. A model can learn the file instead of learning to fix
   bugs, and would then also pass held-out bugs in it. Training and held-out sets are
   split by whole variant. A variant is one setting of the rules: where sequences start,
   what happens after a gap, how duplicates are treated, how a checksum is formed.
2. **The RL reward is pass or fail, not speed.** A speed score on a machine busy training
   is noise, and the bug above shows a speed-only difference cannot be told from timing.
   Speed stays in the evolve loop and the release gate.
3. **Feedback and verdict use different seeds.** A solver sees the result for one seed's
   workloads. The reward comes from other seeds. A candidate fitted to the workloads it
   was shown passes that seed and fails the others; `tests/test_feed_arbiter.py` and
   `tests/test_gym_env.py` both show it.
4. **A bug that passes the checks is examined, not just dropped.** It is rerun on larger
   workloads and more seeds. Failing there means the everyday check would pay for wrong
   fixes, and the build exits with an error. Snowflake found 5,351 of 17,861 "validated"
   public tasks accepted a wrong fix (Arctic-SWE, 2610.24914, and its blog).
5. **Calibrate with the model that will be trained.** Claude solving a task shows it is
   solvable, not that a small model gets signal. GRPO learns nothing from a task where
   every attempt fails or every attempt passes. The base model runs through the
   environment without training first, and only tasks it solves some of the time are kept.
6. **Run a known-good example before ours.** Without one, a flat reward curve cannot be
   told apart from a broken stack.
7. **Procedural bugs first, model-written bugs last.** What an earlier draft called
   self-play is Claude writing bugs for a small model: a teacher-made curriculum, so the
   self-play paper's result does not carry over. Before using model output to train another
   model, read the provider's terms.

## Order of work

| # | Step | Needs | State |
|---|---|---|---|
| 1 | Correctness-only check with anti-gaming tests | repo | done |
| 2 | Bug generator and both validation filters on the feed arbiter | repo | done |
| 3 | SkyRL-Gym environment with scripted-reply tests | repo | done |
| 4 | Three to five spec variants of the feed arbiter: parameterized oracle, one reference each, split by variant | repo | next |
| 5 | A specification text per family written for bug fixing (today's `problem.md` is written for the speed problem) | repo | next |
| 6 | Known-good run: SkyRL's GSM8K example on one GPU | GPU | |
| 7 | Calibration: the base small model through our environment, no training | GPU | |
| 8 | Decision point. Train with LoRA only if enough tasks fall in the solvable band | GPU | |
| 9 | Scorecard on held-out variants: base against trained, several seeds, frozen Claude through the same environment as the ceiling | GPU, API | |
| 10 | More families through the same generator: order-book rebuild, FIX session | repo | |
| 11 | Model-written bugs, filtered by the small model's solve rate | API | |

Success for step 9 is a held-out-variant pass rate for the trained model that beats the
base model by more than the spread across seeds, with trajectories read for cheating.

## Stack and hardware, as checked

- **SkyRL** (repository at commit `c31630e`, 2026-11-10, read not run): CUDA 13.0 with an
  NVIDIA driver of r580 or newer, Python 3.12, vLLM 0.33; a Docker image is provided. The
  GSM8K example runs trainer and inference on one card with a 1.5B model, and a LoRA
  example exists. Its SWE-agent example needs one 8×H100 node for an 8B model with
  30K-token contexts, which is why tasks here are one file and a few turns.
- **The trainer reads parquet rows**; `gym.build` writes `rows.jsonl` in the same shape.
  Converting is a step for the training machine.
- **gputw.ai, prices as listed on 2026-11-11**: RTX 3090 24 GB $0.35 per hour, RTX 4090
  24 GB $0.70, RTX PRO 6000 96 GB $1.97 and book-ahead. A day on the 4090 is about $17.
  Check the host's driver version and Docker with the NVIDIA runtime before renting.

## Open items

- **One variant.** Nothing trained on today's tasks would mean anything (decision 1).
- **Not a sandbox.** `check()` runs the candidate as a subprocess behind a source scan
  and `forbid(unsafe_code)`, with a timeout and no memory limit. That is acceptable for
  bugs made from a known-good file. A model's edits need a container, and the rented
  machine must hold no API keys and nothing proprietary.
- **The edit format may be too strict for a small model.** The environment accepts
  SEARCH/REPLACE edits that must match exactly. Calibration will show how often the base
  model's replies fail to apply; a whole-file reply is the fallback.
- **Performance bugs are not tasks yet.** They need a quiet machine and repeats, like the
  release gate.
- **Not verified:** whether a small model can fix Rust at all, driver versions and CPU
  counts on the rental hosts, and SkyRL end to end.
