# The gym: tasks, referee, reward, and three feedback loops

How the reinforcement-learning (RL) track fits together: what gets built, where
the reward comes from, and how feedback flows at three timescales. Companion to `01` (why
evolution and RL are one loop) and `02` (where each stores the lesson). arXiv IDs refer to
rows in `docs/READING_LIST.md`.

**Status, 2026-11-13.** The referee's correctness-only check, the task factory and the
environment exist for one family, `examples/feed_arbiter/`, with one spec variant. Spec
variants, calibration and any training run do not exist yet, and the environment has only
been driven by scripted replies. Turn limits and group sizes below are plan settings, not
measured values. `docs/GYM_PLAN.md` has the order of work.

## The one-line version

We are building a gym, not an athlete. The gym is a factory that makes verified practice
tasks, a referee that cannot be argued with, and a thin wrapper that lets a trainer use
both. The athlete is a small open model and the coach is an off-the-shelf trainer. The same
gym also scores the evolve loop, so nothing built here is specific to RL except the wrapper.

## What gets built

```mermaid
flowchart TD
    subgraph FACTORY["TASK FACTORY"]
        SPEC["Spec variant, we write these<br/>the rules of one feed or session"]
        ORACLE["Python oracle<br/>computes the right output"]
        REF["Reference Rust file<br/>agrees with the oracle"]
        MUT["Inject one bug<br/>flip a comparison, drop a check"]
        VAL{"Validate<br/>fix passes the checks<br/>bug fails the checks<br/>a bug that passes meets<br/>a stronger check"}
        SPEC --> ORACLE
        SPEC --> REF
        REF --> MUT --> VAL
        ORACLE --> VAL
    end

    VAL -- kept --> TRAIN[("Train tasks<br/>some variants")]
    VAL -- kept --> HELD[("Held-out tasks<br/>other variants<br/>never trained on")]
    VAL -- dropped --> BIN["Discard<br/>bugs the checks cannot see,<br/>bugs that do not build"]

    REFEREE["REFEREE<br/>compile, run in its own process,<br/>judge output against the oracle"]

    subgraph RL["RL LOOP"]
        ENV["RL environment<br/>thin wrapper around the referee"]
        POLICY["Policy<br/>small open model, off the shelf"]
        TRAINER["Trainer GRPO<br/>SkyRL, off the shelf"]
        ENV -- "prompt, then feedback text" --> POLICY
        POLICY -- "action = an edit" --> ENV
        ENV -- "reward 0 or 1" --> TRAINER
        TRAINER -- "weight update, the lesson lands in WEIGHTS" --> POLICY
    end

    EVO["EVOLVE LOOP, exists today<br/>frozen Claude proposes diffs<br/>lesson lands in FILES"]

    TRAIN --> ENV
    ENV <-- "check this file" --> REFEREE
    EVO <-- "score this file" --> REFEREE

    HELD --> SCORE["Scorecard on held-out variants<br/>base model vs trained model<br/>vs frozen Claude as the ceiling"]
    POLICY -- "checkpoint" --> SCORE
    SCORE -. "too easy, too hard, a cheat found" .-> SPEC
```

| Piece | Where it comes from |
|---|---|
| Task factory: bug injection and validation | `gym/mutate.py`, `gym/validate.py`, `gym/build.py` |
| Spec variants, each with its own oracle and reference | not built yet |
| Referee | `check()` in each family's `evaluate.py`; exists for the feed arbiter |
| RL environment | `gym/env.py`, a thin wrapper around the referee |
| Trainer and inference engine | SkyRL and vLLM, off the shelf |
| Policy | a small open model, off the shelf |
| GPU | rented |

The factory adapts three published recipes to a domain they do not cover. SWE-smith
(2504.21798) injects bugs into working code and keeps a bug only if tests fail on it and
pass on the fix. R2E-Gym (2504.07164) builds executable tasks with verifiers and synthetic
variants. Self-play SWE-RL (2512.18552) lets the policy write the bugs. Here the
"repository" is one Rust file implementing a trait, and the test suite is a Python oracle
that computes the right output for workloads the candidate never sees.

### The unit is the spec variant, not the bug

Every bug injected into one reference file has the same correct answer: that file. A policy
can learn to emit it whatever the bug is, and it will then also "solve" held-out bugs in
the same file. A few hundred bugs in two reference files are two tasks. So the next step
is to parameterize the rules (where sequences start, what happens after a gap, how
duplicates are treated, how a checksum is formed), with one oracle and one reference per
variant, and to split training and held-out tasks by whole variant. Today there is one
variant, so today's tasks are for building and testing the machinery, not for training.

### What validation has to catch

Seven hand-made bugs in the feed-arbiter baseline, run through the existing evaluator on
2026-11-11. This is an illustration, not a rate.

| Injected bug | Hidden checks |
|---|---|
| `<` becomes `<=` in the already-released test | fail, with the call number and expected count |
| never advances the next sequence | fail |
| starts at sequence 0 | fail |
| releases one message per call | fail |
| type error | fail at compile |
| duplicate overwrites the held copy | pass: equivalent, because A and B copies are identical |
| no check for already-released messages | pass at 40% of baseline speed: output is right, memory leaks |

Two filters follow. First, a bug becomes a task only if it builds and fails checks the
reference passes. Second, a bug that passes is not simply dropped. It is either harmless or
proof that the checks accept wrong programs, and a reward built on such checks pays for
wrong fixes: Snowflake's audit found that 5,351 of 17,861 "validated" public tasks accepted
one (Arctic-SWE, 2610.24914, and its blog). So every surviving bug is rerun on larger
workloads and more seeds. If it fails there, the everyday check is too weak and the build
stops with an error.

The generator itself, run on the same file on 2026-11-13, made 18 bugs with nine
operators. 17 are valid tasks, 1 is the missing check for already-released messages from
the table above, and none exposed a weak check.

## One episode: where the reward is

```mermaid
sequenceDiagram
    autonumber
    participant D as Task row
    participant E as RL environment
    participant P as Policy, small model
    participant R as Referee
    participant T as Trainer, GRPO

    D->>E: buggy Rust file and task id
    E->>P: prompt, this arbiter is wrong, fix it
    loop Inner loop, up to 4 turns, feedback is TEXT
        P->>E: action, an edit to the file
        E->>R: compile and run a visible workload
        R-->>E: compiler error, or call 15488 released 0 expected 1
        E-->>P: observation, that text. Reward 0 for this turn
    end
    P->>E: final edit, or the turns run out
    E->>R: run the hidden workloads
    R-->>E: pass or fail
    E->>T: reward 1 or 0 for the whole episode
    Note over E,T: The same task is attempted 8 times.<br/>Advantage = this reward minus the group average.<br/>All 8 fail or all 8 pass means nothing to learn.
    T->>P: gradient step, passing attempts get more likely
```

- **The reward is one number, issued once.** It is 0 or 1, it comes from the referee on
  hidden workloads, and it arrives only when the episode ends.
- **Feedback and reward are different things.** Feedback is text that enters the context
  and changes what the model does next in this episode. Reward never reaches the model as
  text. It changes the weights, so it changes what the model does in future episodes. In
  the terms of `03`, feedback lands on the desk and reward changes the person.
- **Feedback and reward use different workloads.** Turns inside an episode run a workload
  with a visible seed. The final check runs hidden ones, so the model cannot fit its edit
  to the exact data that decides the reward.
- **The group is why calibration matters.** GRPO learns from the difference between
  attempts at the same task. A task every attempt fails, or every attempt passes, teaches
  nothing. Before training, the base model runs through the environment without updates,
  and only tasks it solves some of the time are kept.

### Why the reward is pass or fail, not speed

The evolve loop scores speed. The RL reward does not, for two reasons. The last bug in the
table above passes every correctness check while running at 40% of baseline speed, so as a
correctness task it is invalid and as a speed task its reward would depend on timing. And
timing on a machine that is busy training is noise. Speed stays in the evolve loop and the
release gate, where it is measured on a quiet machine with repeats.

Dropping the timing also makes an episode cheap. Measured on a 4-core container:

| Step | Time |
|---|---|
| Compile the candidate into the driver | 0.43 s |
| One launch of one workload | 0.18 s |
| Full evaluation as the evolve loop runs it | 4 to 11 s |
| Correctness-only check, as the environment runs it | about 0.5 s |

The full evaluation is slow because it does 20 timed launches behind a lock. The
correctness check does one launch per workload on smaller workloads, so token generation
on the GPU is the bottleneck, not the compiler. This holds only while a task is one file against a standard-library driver
with simulated transport.

## Three feedback loops, three timescales

```mermaid
flowchart LR
    subgraph SEC["SECONDS, one episode"]
        direction TB
        A1["model writes an edit"] --> A2["environment compiles and checks"]
        A2 --> A3["error text goes back<br/>into the context"]
        A3 --> A1
    end
    subgraph MIN["MINUTES, one training step"]
        direction TB
        B1["many episodes per task"] --> B2["each ends in reward 0 or 1"]
        B2 --> B3["GRPO compares attempts<br/>within each group"]
        B3 --> B4["weights move"]
        B4 --> B1
    end
    subgraph DAY["DAYS, run by hand"]
        direction TB
        C1["score on held-out variants"] --> C2["read trajectories<br/>for cheating"]
        C2 --> C3["change the tasks or fix the referee"]
        C3 --> C1
    end
    SEC -- "ends in a reward" --> MIN
    MIN -- "ends in a checkpoint" --> DAY
    DAY -- "new task set" --> SEC
```

| Loop | Timescale | What carries the feedback | Where the lesson lands |
|---|---|---|---|
| Inside an episode | seconds | compiler errors and failure reasons, as text | the context, gone when the episode ends |
| A training step | minutes | reward, compared within each group | the weights |
| Across runs | days | held-out scores and trajectories we read | the task set and the referee |

Only the third loop involves people, and it is where the value sits. A model that scores
well on tasks it trained on proves nothing until it passes variants it never saw and its
trajectories show no cheating. In one RL run the share of episodes peeking at git history
rose from about 5% to 99% within 200 steps (Arctic-SWE blog), which nobody would have seen
from the reward curve.

## Vocabulary

| Term | Meaning here |
|---|---|
| Policy | the model being trained |
| Episode, rollout, trajectory | one attempt at one task, from the prompt to the final check |
| Action | one model response, here an edit to the file |
| Observation | text the environment sends back |
| Reward | the number the environment returns; here 0 on every turn except the last |
| Group | the attempts at the same task within one training step |
| Advantage | an attempt's reward minus its group's average, usually scaled by the group's spread |
| Checkpoint | the saved weights, or the saved adapter when training with LoRA |
| Held-out variant | a spec variant none of whose tasks were trained on |

## What SkyRL provides

Read from the SkyRL repository at commit `c31630e` (2026-11-10), not run.

- **The environment interface.** Subclass `BaseTextEnv` and implement `step`, which returns
  `observations`, `reward`, `done` and `metadata`. Register it by id with an import path.
  The environment's code lives outside the SkyRL packages, so it can sit in this repository.
- **The dataset row.** `data_source`, a chat-format `prompt`, `env_class`, a `reward_spec`
  with `ground_truth`, and `extra_info`.
- **Outcome rewards.** Intermediate turns return 0 and the final reward is attached to the
  episode's last token. For multi-turn environments the tutorial recommends
  `generator.batched=false`.
- **Requirements.** CUDA 13.0 with an NVIDIA driver of r580 or newer, Python 3.12, vLLM
  0.33. The environment package alone, `skyrl-gym` 0.4.0, needs Python 3.10 or newer and no GPU.
- **Scale.** The GSM8K example runs trainer and inference on one card with a 1.5B model. A
  LoRA example exists. The SWE-agent example needs one 8×H100 node for an 8B model, with
  30K-token contexts and 20 turns, which is why this design stays at one file and a few
  turns.

## How this relates to the evolve loop

Both loops are the propose, score, keep cycle of `01`, and both ask the same referee. The
evolve loop keeps Claude frozen and stores the lesson in a file. The RL loop trains a small
open model and stores the lesson in weights. Running frozen Claude through the same
environment gives the ceiling for the scorecard, and answers the question the plan uses as
its trigger for RL: whether a failure is a capability gap or a workflow gap.
