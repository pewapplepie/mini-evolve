# Research resource map

Everything the project knows about evolutionary coding agents, harness evolution, agent
memory, evaluators and the RL alternative, in one place. Use this page to find the right
document; each one states its own verification status.

## Start here

| Document | What it is | Read when |
|---|---|---|
| `HANDOFF.md` | goal, decisions reached, planned evaluator design, task families | starting any new work |
| `GYM_PLAN.md` | the plan since 2026-11-13: goal, decisions and their reasons, order of work, what exists | deciding what to build next |
| `REVIEW.md` | known gaps, fixed exploits, revised order of work | before touching `evolve.py` or the evaluator |
| `READING_LIST.md` | every cited paper, tiered by lab, venue and citations, per topic | choosing what to read or cite |

## Concepts (`primer/`)

Written for a developer who knows ML basics and wants the mental model, not a survey.

| Part | Covers |
|---|---|
| `01-evolution-rl-and-harnesses.md` | why AlphaEvolve and RL are the same loop, where they store the lesson, what frontier labs do with each, where mini-evolve sits |
| `02-three-places-to-store-a-lesson.md` | worked walk-throughs: program (circle packing), weights (GRPO on a FIX task), harness (the planned coding agent); how the harness loop differs from the current one |
| `03-harness-anatomy-and-context.md` | the agent loop, the four harness component types with Claude Code as example, parameters versus context versus harness files, context-control middleware |
| `04-agent-memory.md` | kinds of memory, why files beat vector stores for coding agents, writing memory without collapse, and the attention-level mechanics of reading a memory |
| `05-rl-gym-flow.md` | the RL track as three diagrams: task factory, referee and environment; one episode and where the reward is; the three feedback loops; what SkyRL provides |

## Papers

| Location | Depth | Trust |
|---|---|---|
| `READING_LIST.md` | one row per paper: who, venue, citations, use | affiliations read from PDFs for the load-bearing papers; tiers explained at the top |
| `../reports/Agentic evolution frontier papers.md` | synthesis: grades each handoff claim, ranks new papers, lists concrete plan changes | every arXiv ID verified; some sources later downgraded, see `READING_LIST.md` section 7 |
| `../research_notes/Agentic evolution frontier papers/` | raw notes per topic with a verification legend per item | `[abs-verified]`, `[listing]` and `UNVERIFIED` marked inline |

## Reading paths, by what you are about to build

- **The search loop** (`evolve.py`): AlphaEvolve 2506.13131, ShinkaEvolve 2509.19349,
  AdaEvolve 2602.20133, EvoTrace 2605.20086, Evolution or Illusion 2609.19799.
- **The coding-agent harness** (`examples/coding_agent/`): Agentic Harness Engineering
  2604.25850, Meta-Harness 2603.28052, Self-Harness 2606.09498, Life-Harness 2605.22166,
  Anthropic's harness-design post; `primer/03`.
- **The evaluator and sandbox**: Google Cloud's AlphaEvolve reward-hacking guide, CapCode
  2606.07379, On Randomness in Agentic Evals 2602.07150, Harness-Delta Attribution
  2610.22466, Rethinking the Evaluation of Harness Evolution 2607.12227, the Arctic-SWE task
  audit (Snowflake blog), Rust-SWE-bench 2602.22764.
- **Memory for the worker agent**: ReasoningBank 2509.25140, Agentic Context Engineering
  2510.04618, SWE-Exp 2507.23361, MemoryAgentBench 2507.05257, MemoProAgent 2610.22671,
  Anthropic memory tool docs;
  `primer/04`.
- **The RL gym** (task factory and environment): SWE-smith 2504.21798, R2E-Gym 2504.07164,
  Self-play SWE-RL 2512.18552, the Arctic-SWE task audit (Snowflake blog), RAGEN 2504.20073,
  the SkyRL repository's new-environment tutorial; `primer/05`.
- **Deciding whether to move to RL**: GEPA 2507.19457, Naive Prompt Optimization
  2608.27266, WHALE 2609.00196, Arctic-SWE 2610.24914, the agentic RL survey 2509.02547;
  `primer/01`.

## Conventions for adding material

- Cite by arXiv ID and the paper's real title. Record the version and date when a headline
  number changed between versions (GEPA v1 said +10%, v2 says +6%).
- Mark verification status on every item in `research_notes/`: `[abs-verified]`,
  `[listing]` or `UNVERIFIED`. Do not promote a `[listing]` item into a claim in `reports/`.
- Add every new paper to `READING_LIST.md` with a tier and the evidence for it (affiliation,
  venue, citations). Single-author, vendor and consultancy sources go in "not kept" unless a
  major venue accepted them.
- Keep claims traceable: a number in `reports/` or `primer/` names its source ID in the same
  sentence or table row.

## Refreshing the list

`scripts/litcheck.py` fetches arXiv metadata, venue hints, OpenAlex citation counts and the
first PDF page (authors and affiliations, when `pdftotext` is installed) for a set of IDs:

    uv run python scripts/litcheck.py --ids-file ids.txt --out lit.tsv

Collect the IDs to check with:

    grep -rhoE '\b2[0-9](0[1-9]|1[0-2])\.[0-9]{4,5}\b' docs reports research_notes | sort -u > ids.txt

Re-run it when re-tiering, since citation counts and acceptance notes change.
