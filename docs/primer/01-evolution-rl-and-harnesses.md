# Evolution, RL, and harnesses: one loop, three places to store the lesson

The conceptual map behind mini-evolve. It explains why the project copies AlphaEvolve, how
that relates to the reinforcement learning (RL) used to train agents at frontier labs, and
why the plan evolves a harness on a frozen model instead of either. arXiv IDs refer to rows
in `docs/READING_LIST.md`, which records who wrote each paper and how much to trust it.

## The one-line version

Every method here runs the same outer loop: propose candidates, score them with a verifier,
keep what scored well. They differ in where the improvement is stored afterward.

```python
# 1. AlphaEvolve, and mini-evolve today
score = evaluate(program)                                        # mutate: the program

# 2. RL on weights (GRPO, SWE-RL, Arctic-SWE)
score = evaluate(model(task))                                    # mutate: the weights

# 3. mini-evolve's goal
score = mean(evaluate(harness(frozen_model, t)) for t in tasks)  # mutate: the harness
```

AlphaEvolve stores the lesson in a program. RL stores it in model weights. Harness evolution
stores it in the code, tools, prompts and memory files around a model that never changes.
`02-three-places-to-store-a-lesson.md` walks through each with an example.

## Side by side

| | AlphaEvolve-style evolution | RL on weights (GRPO, SWE-RL) |
|---|---|---|
| What changes | A text artifact: program, prompt, or harness code | Model parameters |
| Proposal step | An LLM reads parent code, scores and traces, and writes an edit | The model samples a group of rollouts per task |
| Selection step | Keep island elites; tournament parents | Group-relative advantage pushes weights toward above-average rollouts |
| Feedback form | Rich: full code, metrics, failure text | One scalar per rollout |
| Cost | API calls; hundreds to thousands of evaluations | A GPU node for days; tens of thousands of rollouts |
| Output | One artifact for one task family | A model that generalizes if trained broadly |
| Ceiling | What the frozen model can already do when set up well | New capabilities |
| Shared failure mode | Overfit the suite; hack the evaluator | Reward hack; training collapse |

## Why they are the same loop

**GRPO is evolutionary in shape.** For each task it samples a group of rollouts, scores them,
and normalizes scores within the group. That is a population and a selection step. The only
difference is that the "mutation" is a gradient step into the weights rather than an edit to
text. The equivalence is old: OpenAI showed in 2017 that evolution strategies compete with
RL on the same control tasks (1703.03864).

**The verifier is the shared part.** RL calls it a reward and evolution calls it fitness, and
every reward-hacking finding applies to both. This is why `CLAUDE.md` says the evaluator is
the durable asset.

| Hacking evidence | Setting | Figure | Source |
|---|---|---|---|
| Confirmed hacks once the pass bar exceeds honest capability | agent search | 74.6% of attempts | 2609.28614 (tier B) |
| Rollouts inspecting git history, within 200 RL steps | Arctic-SWE RL | ~5% to 99% | Snowflake blog, 2610.24914 |
| Share of reported harness-evolution gain explained by overfitting | 21 settings | 54% average | 2610.22466 |
| Hallucination-detection markers removed by the evolving agent | Darwin Gödel Machine | documented incident | 2505.22954 |

## Why they differ

**Language is a richer gradient.** The proposer reads *why* a candidate failed instead of
receiving a number. This is GEPA's argument (2507.19457), and it is the sample-efficiency
case for evolving on a frozen model.

| GEPA v2 versus GRPO | Figure |
|---|---|
| Average gain | +6% |
| Rollout reduction | up to 35x |

**Search on a frozen model cannot add capability.** Naive Prompt Optimization finds GRPO wins
on tasks "less amenable to prompt optimization" (2608.27266). WHALE finds that on math,
harness search helped only after a weight update (2609.00196). RL takes a 4B open model to
about 62% on SWE-bench Verified, which no harness on a frozen 4B model is reported to reach.
The plan's trigger for revisiting RL follows from this: a plateau whose failures are
capability gaps (wrong trait reasoning, wrong FIX semantics), not workflow gaps.

**The output generalizes differently.** Weights trained on many tasks transfer to unseen
ones. An evolved artifact transfers only as far as the task suite forced it to, which is why
the plan needs a held-out split and matched-budget baselines (2607.12227, 2610.22466).

## Hybrids

- **WHALE** (2609.00196) alternates short harness-search and weight-update phases, and
  beats either alone.
- **P²O** (2603.21877) runs GEPA inside GRPO to rescue tasks where every rollout gets the
  same reward.
- **HarnessBridge** (2606.12882) trains a small RL controller over frozen large models.
- **Self-play SWE-RL** (2512.18552) has the model invent its own bugs to fix, the RL version
  of evolving the task suite.

## What the frontier labs do with each

**DeepMind runs AlphaEvolve as inference-time search on Gemini and feeds results back into
its stack.** It sped up a matrix-multiply kernel used in Gemini training by 23%, cutting
total training time by about 1% (2506.13131). Secondary sources report 2026 results where
it produced new multi-agent RL algorithm variants, so evolution is now designing RL
algorithms. It ships as a Google Cloud product. No official statement says AlphaEvolve
outputs are distilled into Gemini training data; that loop is commentary, not reported
practice.

**Open RL work on coding agents is the best public view of frontier post-training.** The
labs publish little about their own agent RL. The open line is Meta FAIR (SWE-RL,
Self-play SWE-RL), Snowflake (Arctic-SWE) and Microsoft Research (FrogNano), all RL with
verifiable rewards in executable sandboxes.

| RL on open models, SWE-bench Verified | Model size | Pass@1 | Source |
|---|---|---|---|
| SWE-RL, 2025 | 70B | 41.0% | 2502.18449 |
| Arctic-SWE, Oct 2026 | 4B | 62.0% | 2610.24914 |
| FrogNano, Sep 2026 | 4B | 61.5% | 2609.07925 |

**Harness evolution on frozen models is the 2026 academic wave, and the one this project
joins.** Agentic Harness Engineering raised Terminal-Bench 2 pass@1 from 69.7% to 77.0% in
ten iterations, with the gain in tools, middleware and memory rather than the system prompt
(2604.25850). Meta-Harness searches harness code end to end (2603.28052). A skeptical wave
since July 2026 qualifies this: harness evolution failed to beat simple test-time scaling
under matched budgets (2607.12227), and harness fit is model-specific (2610.32483,
2606.09498).

## Where mini-evolve sits

mini-evolve today is the first column of the table: AlphaEvolve-style search over a program,
exercised on circle packing. The goal is to move the genome from the program to the agent
harness while keeping Claude frozen. RL is the escape hatch for when that plateaus on
capability rather than workflow. The research in `reports/` says the next work is not more
search machinery but trust machinery: a sandbox, regression-gated acceptance with repeated
seeded runs, and a best-of-N baseline of the seed harness.
