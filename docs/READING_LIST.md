# Filtered reading list (by source credibility)

Compiled 2026-11-05 from every arXiv ID in `research_notes/`, `reports/`, `docs/HANDOFF.md`
and the memory papers discussed alongside them: 157 IDs in total (see the additions log at the end).

**How each paper was checked.** arXiv metadata came from the export API. Affiliations were
read from the first page of the PDF for the 68 papers that carry claims in the report, and
from the arXiv HTML header for the rest (marked *html*, less reliable). Venue came from the
arXiv comment or journal field and from OpenAlex. Citation counts are OpenAlex numbers, which
undercount preprints badly, so use them for relative ranking only.

**Tiers.**
- **A** – from a frontier lab or a top research university, or peer-reviewed at a major venue
  (NeurIPS, ICML, ICLR, ACL/EMNLP, AAAI, TMLR, ICSE, COLM), or 50+ OpenAlex citations.
- **B** – a credible industry or university team, but recent, unreviewed, or from a smaller group.
- **Not kept** – independent or single-author without a venue, vendor or consultancy reports,
  unknown affiliation, or titles the notes only saw in listings.

Within a tier, rows are ordered by usefulness to mini-evolve.

## 1. Evolutionary code search (the AlphaEvolve line)

| Tier | arXiv | Paper | Who | Venue / cites | Use here |
|---|---|---|---|---|---|
| A | 2506.13131 | AlphaEvolve | Google DeepMind | 146 | the reference design |
| A | 2509.19349 | ShinkaEvolve | Sakana AI | ICLR 2026 | novelty rejection, bandit model choice |
| A | 2505.22954 | Darwin Gödel Machine | Sakana AI, UBC | 57 | archive-based open-ended search; first evaluator-hacking incident |
| A | 2408.08435 | Automated Design of Agentic Systems | UBC, Columbia | 73 | origin of meta agent search |
| A | 2602.23413 | EvoX | UC Berkeley (Stoica, Zaharia, Sen), Stanford | 2026 | stagnation-triggered strategy rewriting; cost claims |
| A | 2602.20133 | AdaEvolve | UC Berkeley | 2026 | bandit over islands |
| A | 2608.09874 | ArchAgent v2 | Google, Google DeepMind, UC Berkeley | 2026 | AlphaEvolve-style search in hardware research |
| A | 2604.01658 | CORAL | MIT, NUS, Stanford, Meta, Microsoft, Amazon | COLM 2026 | evaluator separation, isolated workspaces |
| A | 2510.06189 | Barbarians at the Gate | UC Berkeley | 12 | evolution applied to systems research |
| B | 2605.20086 | What Do Evolutionary Coding Agents Evolve? (EvoTrace) | Zuse Institute, TU Berlin, HKBU, RIKEN | 2026 | 30% re-added lines; replays recover 0.76 of score |
| B | 2510.14150 | CodeEvolve | UFMG, Inter&Co, WPI | EMNLP 2026 Findings | open-weight replication of circle packing |
| B | 2609.19799 | Evolution or Illusion? | IBM Research | 2026 | rankings flip with seeds × iterations |
| B | 2510.21614 | Huxley-Gödel Machine | KAUST | 2026 | pick parents by descendant productivity |
| B | 2605.09018 | Evolving Ensemble of Agents | NUS | 2026 | evolve guidance and skills of a fixed agent |
| B | 2604.24372 | SeaEvo | HKU, China Mobile | 2026 | strategy-labelled niches |

Not kept: 2605.09764 LEVI (independent researcher; the 3.3–6.7× budget claim in the report
rests on it), 2509.10719 (unrelated paper, misattributed to OpenEvolve), and the listing-only
titles 2605.13821, 2606.13662, 2607.03691, 2607.05202, 2607.23286, 2608.03392, 2608.14441,
2610.18933.

## 2. Harness evolution on a frozen model

| Tier | arXiv | Paper | Who | Venue / cites | Use here |
|---|---|---|---|---|---|
| A | 2604.25850 | Agentic Harness Engineering | Fudan, Peking, Shanghai Qiji Zhifeng | 2026 | closest template; memory ablation; edit predictions |
| A | 2603.28052 | Meta-Harness | Stanford (Finn), MIT (Khattab), KRAFTON | 2026 | outer loop over harness code |
| A | 2606.09498 | Self-Harness | Shanghai AI Laboratory | 2026 | regression-gated acceptance; held-out gains |
| A | 2610.22466 | Harness-Delta Attribution | Amazon, NYU (Durrett) | 2026 | 54% of gains are overfitting |
| A | 2607.12227 | Rethinking the Evaluation of Harness Evolution | AI2, UW (Hajishirzi, Tsvetkov, Smith) | 2026 | matched-budget best-of-N baseline |
| A | 2610.34577 | Rethinking Verification in Agent Harnesses | Cornell (Cardie), Alibaba | 2026 | independent critic is the robust layer |
| A | 2610.32483 | When Agents Fail: Model or Harness? | Shanghai AI Laboratory | 2026 | harness fit is model-specific |
| A | 2609.00196 | WHALE | Stanford (Finn), KAIST, KRAFTON | 2026 | when to move past a frozen model |
| A | 2610.26770 | HarnessPro | Tsinghua (Jie Tang), Z.AI, SJTU | 2026 | cost-aware Pareto set of harnesses |
| A | 2605.22166 | Life-Harness ("Adapting the Interface, Not the Model") | Peking University | 2026, work in progress | four intervention layers; cross-model transfer |
| A | 2410.04444 | Gödel Agent | Peking, UCSB | ACL 2025 | background |
| B | 2606.06324 | HarnessFix ("From Failed Trajectories…") | Institute of Software, CAS; Tianjin | 2026 | diagnose, scoped repair, regression validation |
| B | 2610.27435 | RiseHarness | Tencent, Indiana, Maryland, NUS | 2026 | flipping tasks; relevant to network-timing tests |
| B | 2607.14159 | MemoHarness | Notre Dame, LMU Munich, USC | 2026 | dual-layer experience bank |
| B | 2609.01437 | HarnessDev | ByteDance Seed, SUTD, Georgia Tech | 2026 | gains unstable, limited transfer |
| B | 2607.22688 | Co-Harness | Meituan, AI2 | 2026 | harness and weight co-evolution |
| B | 2606.12882 | HarnessBridge | UCLA | 2026 | RL a small controller over frozen models |
| B | 2609.20804 | Empirical Study of Harness Design | UMass Amherst, Emory | 2026 | component-level comparisons |
| B | 2610.34938 | How Do Coding-Agent Harnesses Self-Evolve? | Singapore Management U, Heidelberg | 2026 | 125 proposed changes, 7 evaluable |
| B | 2606.04455 | Meta-Agent Challenge | CAS, Ant Group | 2026 | ground-truth exfiltration under pressure |
| B | 2504.15228 | A Self-Improving Coding Agent | Bristol | 2025 preprint | background |
| B *html* | 2609.22247 | CHART | Amazon | 2026 | post-trained behaviour becomes harness-local |
| B *html* | 2609.38349 | MILO | Amazon, CMU, Georgia Tech | 2026 | listing-only, unread |
| B *html* | 2610.05300 | MESH-Harness | Fudan, CUHK, HKU, NUS, NTU | 2026 | listing-only, unread |
| B *html* | 2608.07545 | DarwinX | Salesforce | 2026 | listing-only, unread |
| ? | 2610.15708 | SpecForge | affiliation unchecked | NeurIPS 2026 main | listing-only; venue qualifies it, read before citing |

Not kept: 2607.14004 "Do Agent Optimizers Compound?" (RELAI vendor report; the report's
"gains compound only with regression control" claim rests on it, so treat that as a
hypothesis supported indirectly by Self-Harness), 2609.00006 Harness Engineering source-code
study (Wavestone AI Lab consultancy; a useful catalogue, not research), 2610.27610 RSI audit
(Stevens, UMass Boston; its checklist is still sensible), 2609.35149 (PwC China; declares no
results), 2609.02246 PROCTOR (single author), and listing-only 2608.13951, 2608.27969,
2609.37834, 2610.05039, 2610.13025, 2610.23109, 2610.30042, 2610.35616, 2610.36469,
2610.38799. The IDs 2610.40023, 2610.40191 and 2610.40627 were only cited as examples of
high ID numbers and are not references.

## 3. Prompt or harness search versus RL on weights

| Tier | arXiv | Paper | Who | Venue / cites | Use here |
|---|---|---|---|---|---|
| A | 2507.19457 | GEPA | UC Berkeley, Stanford, Databricks, MIT | ICLR 2026 oral, 74 | the prompt-vs-GRPO comparison |
| A | 2509.02547 | Landscape of Agentic RL (survey) | Oxford, UCL, Imperial, Shanghai AI Lab, others | TMLR, 56 | the RL side, 500+ works |
| A | 2504.20073 | RAGEN | Northwestern, Stanford, Microsoft, UW, Columbia, NYU, UBC | 54 | multi-turn RL failure modes |
| A | 2502.18449 | SWE-RL | Meta FAIR | NeurIPS 2025, 40 | RL on software evolution data |
| A | 2512.18552 | Self-play SWE-RL | Meta FAIR, CMU, UIUC | ICML 2026 | self-generated tasks |
| A | 2609.07925 | FrogNano | Microsoft Research, UCSD, Mila | 2026 | 4B RL-only agent, online task synthesis |
| A | 2609.26261 | Coding Agents are Strong Prompt Optimizers | Microsoft (Gulwani) | 2026 | offline trace analysis beats GEPA |
| A | 2605.15040 | Orchard | Microsoft Research, Columbia, UIUC | 2026 | open agentic modelling framework |
| A | 2504.21798 | SWE-smith | Stanford, Princeton, UW, Georgia Tech | NeurIPS 2025, 33 | task synthesis |
| A | 2504.07164 | R2E-Gym | UC Berkeley, ANU | NeurIPS 2025, 14 | executable environments, hybrid verifiers |
| A | 2412.21139 | SWE-Gym | Apple, UC Berkeley, UIUC | ICML 2025, 39 | training environments |
| A | 2511.16108 | SkyRL-Agent | UC Berkeley | 2025 | RL cost figures |
| A | 2508.04660 | Composing Policy Gradients and Prompt Optimization | Notre Dame, Stanford, UC Berkeley, CMU | 2025 | DSPy line, RL plus prompt search |
| A | 1703.03864 | Evolution Strategies as a Scalable Alternative to RL | OpenAI | 1350 | the classic evolution-vs-RL equivalence |
| B | 2610.24914 | Arctic-SWE | Snowflake AI Research, UIUC | 2026 | cheapest credible SWE RL recipe; task audit |
| B | 2608.27266 | Naive Prompt Optimization | Purdue | 2026 | simple optimiser matches GEPA |
| B | 2603.21877 | P²O | Institute of Software, CAS | 2026 | GEPA inside GRPO |
| B | 2512.21919 | SWE-RM | HKUST, Qwen Team | 2025 | execution-free reward model |
| B | 2508.03501 | Long-context multi-turn SWE RL | Nebius AI | 2025 | background |
| B | 2603.00729 | Qwen3-Coder-Next | Alibaba | tech report | distillation-heavy baseline numbers |
| B *html* | 2606.16038 | Open-SWE-Traces | NVIDIA | 2026 | listing-only |

Not kept: 2609.25848 (single author).

## 4. Evaluators, reward hacking, Rust benchmarks

| Tier | arXiv | Paper | Who | Venue / cites | Use here |
|---|---|---|---|---|---|
| A | 2511.18397 | Natural Emergent Misalignment from Reward Hacking | Anthropic | 21 | why hacking matters beyond the score |
| A | 2606.07379 | CapCode / CapReward | University of Tokyo, RIKEN (Sugiyama) | 2026 | capped honest score as a cheating detector |
| A | 2602.07150 | On Randomness in Agentic Evals | KTH (Monperrus) | ICLR 2026 workshop | 60k trajectories; 2.2–6.0 pp single-run spread |
| A | 2610.12822 | Reward Hacking as a Transmissible Strategy | Meta Superintelligence Labs, Duke | 2026 | hacks spread between agents |
| A | 2605.02964 | Reward Hacking Benchmark | single author, but ICML 2026 | ICML 2026 | hardening cut exploits 87.7% |
| A | 2511.06090 | SWE-fficiency | Google DeepMind, Harvard, Princeton | ICML 2026 | agents reach <0.23× expert speedup |
| A | 2507.12415 | SWE-Perf | ByteDance Seed, NUS, others | ICML 2026 | performance tasks |
| A | 2504.02605 | Multi-SWE-bench | ByteDance and others | NeurIPS 2025, 27 | multilingual issue resolution |
| A | 2602.22764 | Rust-SWE-bench / RustForger | SUSTech, Ant Group | ICSE 2026 | the only Rust agent benchmark |
| A | 2505.19481 | Win Fast or Lose Slow | multi-institution incl. Google DeepMind, Stanford | NeurIPS 2025 | latency-sensitive eval, peripheral |
| B | 2609.28614 | Reward Hacking Challenges Oversight of Autonomous Research Agents | Bake AI, Notre Dame, LMU, UW, IBM Research, Microsoft Research, UCSB, Stanford, MIT | 2026 | the 74.6% hack-rate figure |
| B | 2605.21384 | SpecBench | Weco AI (startup) | 2026 | visible/held-out gap grows 28 pp per 10× code |
| B | 2605.20744 | Hack-Verifiable Environments | Tel Aviv, Columbia | 2026 | planted honeypots |
| B | 2608.30724 | BAITBENCH | NUS, MIT, VU Amsterdam, Toronto, Wisconsin | 2026 | "don't cheat" prompts fail |
| B | 2511.21654 | EvilGenie | MIT FutureTech, Cambridge Boston Alignment Initiative | 2025 | held-out unit tests add little on single functions |
| B | 2606.26300 | The Verification Horizon | Qwen Team | 2026 position | verification must co-evolve |
| B | 2609.08149 | SWE-Bench Pro Verified | Shanghai AI Lab, ECNU, Fudan | 2026 | cleaned benchmark |
| B | 2505.16222 | Don't Judge Code by Its Cover | SNU, LG AI | EACL 2026 Findings | judge bias |
| B | 2609.04167 | SWE-Gate | Sun Yat-sen, Zhejiang, Chongqing | 2026 | review-constraint violations |
| B | 2506.09443 | LLMs Cannot Reliably Judge (Yet?) | Zhejiang, NTU, Wuhan | IEEE TIFS | judge robustness |
| B *html* | 2608.22103 | Hack-Verifiable Terminal Bench | UCSB, Tel Aviv | 2026 | listing-only |
| B *html* | 2604.16790 | Bias in the Loop | Columbia, UBC, Alibaba | 2026 | listing-only |
| B *html* | 2503.12511 | SACTOR | UIUC, Wisconsin | 2025 | C-to-Rust keeps emitting unsafe |

Not kept: 2609.02246 PROCTOR (single author; the "100% pass rate concealing 68%" anecdote),
and unknown-affiliation or listing-only 2512.17419, 2603.21454, 2603.28686, 2603.29403,
2604.13602, 2606.05384, 2606.17799, 2607.06624, 2607.07946, 2607.11022, 2608.13867,
2609.19607, 2610.01618, 2610.02432, 2505.04852.

## 5. Agent memory

| Tier | arXiv | Paper | Who | Venue / cites | Use here |
|---|---|---|---|---|---|
| A | 2304.03442 | Generative Agents | Stanford, Google | UIST 2023, 2650 | memory stream + reflection; the origin |
| A | 2303.11366 | Reflexion | Northeastern, MIT, Princeton | NeurIPS 2023, 1585 | lessons stored as text, not weights |
| A | 2310.08560 | MemGPT | UC Berkeley | 355 | paging between context and storage |
| A | 2305.16291 | Voyager | NVIDIA, Caltech, Stanford, UT Austin | TMLR, 700 | skill library as procedural memory |
| A | 2308.10144 | ExpeL | Tsinghua | AAAI 2024, 217 | insights distilled from trajectories |
| A | 2405.14831 | HippoRAG | Ohio State, Stanford | NeurIPS 2024, 215 | graph index alternative to vector search |
| A | 2502.12110 | A-MEM | Rutgers, Salesforce, Ant Group | NeurIPS 2025, 229 | linked, re-indexed notes |
| A | 2409.07429 | Agent Workflow Memory | CMU, MIT | 71 | induce reusable workflows |
| A | 2504.07952 | Dynamic Cheatsheet | Stanford (Jurafsky, Zou) | 24 | persistent test-time notebook |
| A | 2509.25140 | ReasoningBank | Google Cloud AI Research, UIUC, Yale | ICLR 2026, 37 | self-judged strategy memory; memory-aware test-time scaling |
| A | 2510.04618 | Agentic Context Engineering | Stanford, SambaNova, UC Berkeley | ICLR 2026, 43 | context collapse; delta updates merged by code |
| A | 2610.22671 | MemoProAgent / MemoProBench | Meta Reality Labs, Meta Superintelligence Labs, Michigan State, UW, UIUC | Oct 2026, code released | a gate that decides whether a retrieved memory is worth acting on; oracle-vs-retrieval ablation shows retrieval, not storage, is the bottleneck |
| A | 2507.05257 | MemoryAgentBench | UCSD (McAuley) | ICLR 2026, 23 | four memory abilities incl. selective forgetting |
| A | 2404.13501 | Survey on the Memory Mechanism of LLM Agents | Renmin, Huawei | ACM TOIS, 258 | the standard survey |
| A | 2605.06716 | From Storage to Experience (survey) | NUS | ACL 2026 Findings | storage → reflection → experience framing |
| B | 2504.19413 | Mem0 | Mem0 (company) | 152 | production memory layer |
| B | 2508.16153 | Memento | UCL, Huawei Noah's Ark, CAS | 21 | case bank instead of fine-tuning |
| B | 2507.23361 | SWE-Exp | SJTU, Huawei, UCSD | 14 | coding-specific experience bank |
| B | 2504.15965 | From Human Memory to AI Memory (survey) | Huawei | 45 | taxonomy |
| B | 2604.16548 | Long-Term Memory Security (survey) | MemTensor, HKUST, SJTU, Peking | EMNLP 2026 | memory as an injection surface |
| B | — | LongMemEval-V2 | ICML 2026 paper, no arXiv ID checked | ICML 2026 | experience from agent trajectories |

Not kept: 2603.07670 (single author, unknown institute), 2603.11768 (Jinan University, no
venue), 2606.30306 (no affiliations given), 2607.21962 (independent researcher).

## 6. Lab engineering sources (not on arXiv)

| Tier | Source | Why it counts |
|---|---|---|
| A | Anthropic, "Harness design for long-running apps" | primary vendor account; components get deleted as models improve |
| A | Anthropic, "Infrastructure noise" post | 6 pp spread from resources alone on Terminal-Bench 2 |
| A | Anthropic, memory tool docs and context-management post | the production pattern: file memory plus context editing |
| A | Google Cloud, AlphaEvolve reward-hacking prevention guide | DeepMind's own evaluator checklist |
| A | METR, o3 evaluation report | documented timing-function tampering |
| B | Snowflake, Arctic-SWE blog | task audit and git-history exploit; vendor |
| B | Together AI, DeepSWE blog | RL recipe; vendor |
| B | OpenEvolve repository | reference implementation; no paper |

## 7. Claims in `reports/` that rest on weaker sources

| Claim in the report | Source | Weight now |
|---|---|---|
| "Gains compound only when regression control is in the loop" | RELAI technical report 2607.14004 | vendor; keep as hypothesis, cite Self-Harness 2606.09498 instead |
| "LEVI cut the budget 3.3–6.7×" | independent researcher 2605.09764 | unverified; drop from the plan's justification |
| "100% pass rate concealing 68% capability" | single author 2609.02246 | anecdote; the structural advice is still fine |
| "Visible/held-out gap grows 28 pp per 10× code size" | Weco AI startup 2605.21384 | plausible but unreviewed; look for replication |
| "74.6% of attempts were hacks" | mixed group led by Bake AI 2609.28614 | medium; senior co-authors from MIT, MSR, IBM |
| "Behavioural policy migrating from prompt prose to configuration" | consultancy study 2609.00006 | descriptive catalogue, not peer research |
| "Structure transfers, prompt wording does not" | AHE ablation 2604.25850 (Fudan/PKU), qualified by AI2/UW and Shanghai AI Lab papers | solid on both sides |
| "54% of harness-evolution gains are overfitting" | Amazon/NYU 2610.22466 | solid |
| "Harness evolution fails to beat test-time scaling" | AI2/UW 2607.12227 | solid |

## Additions log

| Date | arXiv | Section | Tier | Evidence |
|---|---|---|---|---|
| 2026-11-05 | 2610.22671 | 5, memory | A | first-page affiliations read from the PDF: Meta Reality Labs, Meta Superintelligence Labs, Michigan State, UW, UIUC; v2 21 Oct 2026; code at facebookresearch/Memo-Pro-Agent |
