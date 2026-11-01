# LLM-Driven Evolutionary Code Search: AlphaEvolve, Successors, Open Re-implementations (as of 2026-11-01)

Context for the reader: the user runs a minimal AlphaEvolve-style loop (island database, LLM SEARCH/REPLACE diffs, cascade evaluation) and wants to evolve a coding-agent harness for Rust HFT systems (FIX protocol, WebSocket market data). "Takeaway for user" lines are inferences, not findings from the sources. All arXiv IDs below were checked against their arxiv.org abstract pages unless marked UNVERIFIED.

## Q1. Verification of the four arXiv IDs, plus the canonical OpenEvolve source

### Takeaway
All four IDs are correct and match the claimed papers. OpenEvolve has **no arXiv paper**. Its canonical source is the GitHub repo `algorithmicsuperintelligence/openevolve` (Asankhaya Sharma, Apache-2.0). The ID 2509.10719, which one listing gives for OpenEvolve, is a different paper (an RL prefetcher).

### Cited Findings
- **2506.13131: VERIFIED.** "AlphaEvolve: A coding agent for scientific and algorithmic discovery". First author Alexander Novikov, with Matej Balog last among 18 authors (Google DeepMind; the abs page lists no affiliation). Submitted 16 Jun 2025, v1 only, cs.AI. It describes an evolutionary coding agent in which LLMs edit code under evaluator feedback. Reported results: a more efficient data-center scheduling algorithm, a simpler accelerator circuit, a speedup in training the LLM that powers AlphaEvolve, and a 4x4 complex matrix multiplication using 48 scalar multiplications, "first improvement in 56 years" over Strassen in that setting. — [arXiv 2506.13131](https://arxiv.org/abs/2506.13131)
- AlphaEvolve extends FunSearch from evolving single functions to evolving whole codebases in multiple languages. — [search summary of arXiv 2506.13131 / Wikipedia](https://en.wikipedia.org/wiki/AlphaEvolve)
- **2509.19349: VERIFIED.** "ShinkaEvolve: Towards Open-Ended And Sample-Efficient Program Evolution". Robert Tjarko Lange (first), Yuki Imajuku, Edoardo Cetin (Sakana AI). Submitted 17 Sep 2025, v1. It makes three contributions: (1) parent sampling that balances exploration and exploitation, (2) **novelty rejection sampling**, and (3) **bandit-based selection over an LLM ensemble**. It finds a new SOTA circle packing with **only 150 samples**, evolves agentic harnesses for AIME, improves ALE-Bench solutions, and discovers MoE load-balancing losses. The paper is 52 pages. — [arXiv 2509.19349](https://arxiv.org/abs/2509.19349)
- ShinkaEvolve was published at ICLR 2026 (a camera-ready PDF headed "Published as a conference paper at ICLR 2026" appears on a Humies 2026 entry page). — [Humies 2026 entry PDF](https://www.egr.msu.edu/~goodman/HumiesEntries2026/Lange/Paper1.pdf)
- ShinkaEvolve's agent-scaffold experiment capped each AIME problem at 10 LLM queries and reported an accuracy vs. query-budget Pareto frontier. — [arXiv 2509.19349 (via search summary)](https://arxiv.org/pdf/2509.19349)
- **2510.14150: VERIFIED.** "CodeEvolve: an open source evolutionary coding agent for algorithmic discovery and optimization". Henrique Assumpção (first), Diego Ferreira, Leandro Campos, Fabricio Murai. v1 is dated 15 Oct 2025, with revisions through v6 on 27 Aug 2026. Its design: islands plus a **CVT-MAP-Elites** archive, a weighted LLM ensemble, inspiration-based crossover, meta-prompting, and depth-based refinement. Results: it matches or beats AlphaEvolve's reported numbers on **5/9** problems, and beats OpenEvolve and ShinkaEvolve **under matched conditions on 6/9**. With open-weight **Qwen3-Coder-30B** it beats AlphaEvolve on both CirclePackingSquare instances at "roughly an order of magnitude lower cost" than a frontier closed ensemble. The authors attribute gains to component interaction rather than any single operator. — [arXiv 2510.14150](https://arxiv.org/abs/2510.14150)
- In CodeEvolve's matched rerun, OpenEvolve won 2 problems and ShinkaEvolve won 1. This comparison was run by a competitor, not an independent party. — [CodeEvolve v4 HTML](https://arxiv.org/html/2510.14150v4)
- A CodeEvolve repo appeared in search results at `bfs2021/science-codeevolve`. I did not open it. — [GitHub](https://github.com/bfs2021/science-codeevolve)
- **2605.20086: VERIFIED.** "What Do Evolutionary Coding Agents Evolve?". Nico Pelleriti (first), Sree Harsha Nelaturu, Zhanke Zhou, Zongze Li, Max Zimmer, Bo Han, Sebastian Pokutta. Submitted 19 May 2026, v1 only. It introduces the **EvoTrace** dataset and the **EvoReplay** method. Detailed findings are under Q4. — [arXiv 2605.20086](https://arxiv.org/abs/2605.20086)
- **OpenEvolve canonical source:** [github.com/algorithmicsuperintelligence/openevolve](https://github.com/algorithmicsuperintelligence/openevolve), described as an "Open-source implementation of AlphaEvolve". Apache-2.0, about 7.7k stars, 1.2k forks, 894 commits on main. The citation is a 2025 software BibTeX entry crediting **Asankhaya Sharma**, and no paper is cited. Listed features: islands with ring migration, a MAP-Elites grid, cascade evaluation (`cascade_evaluation: true`), and weighted LLM ensembles with fallback. Self-reported results: circle packing n=26 matches published results, a 2.8x Metal-kernel speedup on an M1 Pro, and +23% on HotpotQA prompt optimization. The repo shows no GitHub releases; it is distributed via the `openevolve` PyPI package. — [GitHub](https://github.com/algorithmicsuperintelligence/openevolve)
- **2509.10719 is NOT OpenEvolve.** One search summary cited "OpenEvolve (arXiv:2509.10719)", but that ID is "Coordinated Reinforcement Learning Prefetching Architecture for Multicore Systems" (Mohammed Humaid Siddiqui, 12 Sep 2025). — [arXiv 2509.10719](https://arxiv.org/abs/2509.10719)

### Inferences
- The user's architecture (islands, SEARCH/REPLACE diffs, cascade evaluation) is essentially OpenEvolve's. The verified ShinkaEvolve and CodeEvolve additions (novelty rejection, bandit LLM selection, CVT-MAP-Elites, inspiration crossover) are the most direct next upgrades.
- When citing OpenEvolve, cite the GitHub repo or software BibTeX, never an arXiv ID.

### Gaps
- I could not confirm whether OpenEvolve was previously hosted at `codelion/openevolve` and transferred. The repo page does not say, though linked HF blog URLs contain "codelion".
- The ShinkaEvolve GitHub URL (expected `SakanaAI/ShinkaEvolve`) is UNVERIFIED: not fetched.
- The arXiv abstract pages do not list affiliations. Org attributions (DeepMind, Sakana) come from common knowledge and the repo/blog context.

## Q2. Frontier of the line in 2026 (ranked by relevance to evolving a Rust HFT coding-agent harness)

### Takeaway
2026 work has moved from "better single-program evolution" to (a) **adaptive/meta-evolved search control** (EvoX, AdaEvolve, AEvo, SeaEvo), (b) **cost-efficient routing and proxy evaluation** (LEVI), (c) **agentic/multi-agent evolution, where the agent's guidance and skills evolve** (CORAL, EvE), and (d) **auditing what evolution actually achieves** (EvoTrace, Evolution or Illusion). DeepMind's 2026 output is deployment and impact (a May 2026 impact post and an enterprise/Cloud offering), not a new technical paper.

### Cited Findings (ranked)

**1. LEVI: "Stronger Search Architectures Can Substitute for Larger LLMs in Evolutionary Search"**, arXiv **2605.09764**, Temoor Tanveer et al., 10 May 2026, cs.NE.
- It attributes cost to poor search allocation: archives that lose diversity, frontier models spent on trivial local edits, and full-set evaluations that waste compute on redundant examples. Fixes: (1) a solution database that **builds diversity from the start** and maintains it, (2) a **mutation router assigning edits to large vs. small LLMs**, and (3) a **rank-preserving proxy benchmark** for rollout-heavy settings. — [arXiv 2605.09764](https://arxiv.org/abs/2605.09764)
- Results: top score on systems-research benchmarks with a **3.3–6.7x smaller budget** than published frontier-model runs of ShinkaEvolve, GEPA and AdaEvolve, and **35x lower cost** to match the previous best on one problem. On prompt optimization across 4 benchmarks it matches or beats GEPA with **less than half** the rollouts. Open source. — [arXiv 2605.09764](https://arxiv.org/abs/2605.09764)
- A search summary reports "up to 15x sample efficiency" under matched budget and model. I did not see this on the abstract page, so treat it as UNVERIFIED. — [LEVI HTML](https://arxiv.org/html/2605.09764v1)
- Takeaway for user (inference): a harness eval (an agent writing Rust FIX/WebSocket code, then cargo build, tests and latency benches) is rollout-heavy and expensive. LEVI's proxy subset with rank preservation and its small/large model router are the highest-ROI ideas.

**2. EvoX: "Meta-Evolution for Automated Discovery"**, arXiv **2602.23413**, Shu Liu et al. (17 authors, UC Berkeley with Bespoke Labs), 26 Feb 2026, v2 16 Mar 2026.
- It jointly evolves solutions **and the search strategy** (parent selection and prompting). The strategy is rewritten by an LLM when progress stalls, and strategies are scored by improvement over a window. — [arXiv 2602.23413](https://arxiv.org/abs/2602.23413); [EvoX blog](https://skydiscover-ai.github.io/blog-evox.html)
- Abstract: about 200 real-world tasks, beating AlphaEvolve, OpenEvolve, GEPA and ShinkaEvolve on the majority. — [arXiv 2602.23413](https://arxiv.org/abs/2602.23413)
- Blog numbers (self-reported): on math it matches or beats AlphaEvolve/SOTA on 6/8 tasks (7/8 with GPT-5, 8/8 with Gemini-3.0-Pro). On systems: 29% lower KV-cache pressure in GPU placement and 14% better MoE GPU load balance. On 172 Frontier-CS problems, mean 62.6 and median 75.5, about +34% median over OpenEvolve. **Cost to reach Heilbronn-triangle 0.031:** under $1 for EvoX vs. about $7.6 ShinkaEvolve, about $15.4 OpenEvolve, and about $28 for Claude Code with Sonnet-4.6. Code: [skydiscover-ai/skydiscover](https://github.com/skydiscover-ai/skydiscover). — [EvoX blog](https://skydiscover-ai.github.io/blog-evox.html)

**3. AdaEvolve: "Adaptive LLM Driven Zeroth-Order Optimization"**, arXiv **2602.20133**, Mert Cemri, Shubham Agrawal et al. (UC Berkeley), 23 Feb 2026, cs.NE. The ID was seen in arxiv.org listings; I did not open the abstract page myself.
- It uses an "accumulated improvement signal" for three-level control: local exploration intensity per population, **global bandit allocation of budget across islands**, and meta-guidance that generates new tactics on stagnation. It needs only the model name and an iteration count, vs. OpenEvolve's per-task tuning. Reported to beat open-source baselines on **185** problems (from an author profile, not verified in the paper). Code is in SkyDiscover. — [arXiv 2602.20133 HTML](https://arxiv.org/html/2602.20133); [HF papers](https://huggingface.co/papers/2602.20133)
- Takeaway for user (inference): replacing fixed island and migration schedules with a bandit over islands keyed to recent improvement is a small code change.

**4. "Evolution or Illusion? Rethinking Evaluation in LLM Evolutionary Search"**, arXiv **2609.19799**, Tal Oved, Roi Pony, Oshri Naparstek, Udi Barzelay, 17 Sep 2026.
- It runs 3 strategies on 5 standard tasks over a full grid of seeds x iterations. The best breadth-vs-depth split depends on strategy, task and budget, and **rankings flip with budget**: one strategy is worst with 1 seed and best with **40 seeds**. On another task the best iteration count is "well below" common practice. They propose reporting the seeds-by-iterations frontier. — [arXiv 2609.19799](https://arxiv.org/abs/2609.19799)
- Takeaway for user (inference): before tuning operators, test many short independent runs against few long ones on the HFT harness task.

**5. SeaEvo: "Advancing Algorithm Discovery with Strategy Space Evolution"**, arXiv **2604.24372**, Sichun Luo et al., 27 Apr 2026, v2 8 May 2026.
- It attaches an explicit **natural-language strategy** to each program, clusters the archive by strategy semantics, retrieves complementary inspirations, and steers away from saturated strategies. It is a drop-in layer over existing backbones and was tested on algorithm discovery, systems optimization and **agent-scaffold design**. Results: **+20.6%** average relative improvement across 4 systems benchmarks, and one Prism run scored **3x** higher. — [arXiv 2604.24372](https://arxiv.org/abs/2604.24372)
- Takeaway for user (inference): for harness evolution, where code diffs are noisy proxies for "idea", MAP-Elites niches keyed on an LLM-written strategy label are a cheap diversity descriptor.

**6. EvE: "Evolving Ensemble of Agents"**, arXiv **2605.09018**, Zongmin Yu, Liu Yang, 9 May 2026 (v4 17 Aug 2026).
- The **base coding agent stays fixed**. What evolves is its accumulated **guidance and skills**, co-evolved alongside a population of code solvers. Agents race synchronously with Elo-style ratings based on marginal gains. Stage-dependent agent adaptation beats both a fixed initial agent and a frozen best-evolved agent. The abstract gives no numbers. — [arXiv 2605.09018](https://arxiv.org/abs/2605.09018)
- Search summary: runs use Codex with GPT-5.4 at about **40–60 min per iteration** (from the PDF; not verified on the abstract page). — [arXiv PDF 2605.09018](https://arxiv.org/pdf/2605.09018)
- Takeaway for user (inference): this is the closest published analogue to "evolve a coding-agent harness". The genome is guidance text plus skills, not the agent binary. The finding that the best harness changes over the run argues against freezing a single winner.

**7. AEvo: "Harnessing Agentic Evolution"**, arXiv **2605.13821**, Jiayi Zhang et al., 13 May 2026.
- It treats evolution as an environment whose state is the accumulated evolution context. A **meta-agent edits the procedure or agent context** that controls future evolution, rather than proposing candidates itself. It beats 5 baselines on agentic and reasoning benchmarks (reported as a "26" relative improvement over the strongest; the unit is ambiguous on the page, likely %), and beats 4 baselines on 3 open-ended optimization tasks at an equal iteration budget. — [arXiv 2605.13821](https://arxiv.org/abs/2605.13821)

**8. CORAL: "Towards Autonomous Multi-Agent Evolution for Open-Ended Discovery"**, arXiv **2604.01658**, Ao Qu et al., 2 Apr 2026 (v3 2 Sep 2026).
- Long-running LLM agents use shared persistent memory, asynchronous execution, and heartbeat interventions instead of fixed heuristics. Safeguards: **isolated workspaces, evaluator separation**, resource and health management. New SOTA on 10 math, algorithm and systems tasks, with **3–10x higher improvement rates** than fixed evolutionary baselines and far fewer evaluations. On **Anthropic's kernel-engineering task**, 4 co-evolving agents improved the best known score from **1363 to 1103 cycles**. — [arXiv 2604.01658](https://arxiv.org/abs/2604.01658)
- Takeaway for user (inference): the low-latency, cycle-count kernel result is the nearest public evidence for HFT-style performance code. Evaluator separation (the agent cannot see or modify the scorer) is mandatory if the evolved thing is itself an agent with shell access.

**9. ArchAgent v2: "A Case Study with the Data Prefetching Championship"**, arXiv **2608.09874**, Abraham Gonzalez et al., 10 Aug 2026.
- **Cascaded evolution**: it evolves and freezes prefetchers one cache level at a time, with a feedback loop that estimates hardware size during evolution. Under DPC4 rules it reached **3.8% geomean IPC** over baseline, **+0.3%** over the prior champion BertiGO, and 4.6% vs. 2.6% on low-bandwidth single-core runs. **Multi-core evolution is still hard because simulation latency slows the loop.** The run profiled over **12,000 candidates**. — [arXiv 2608.09874](https://arxiv.org/abs/2608.09874)
- Takeaway for user (inference): slow evaluators (like realistic exchange simulators) are the bottleneck. Decompose the problem (e.g., freeze the parser, then evolve the order-book path) and keep a cheap first cascade stage.

**10. AlphaEvolve one-year impact (Google DeepMind blog, 7 May 2026).**
- Systems results: **Spanner write amplification down 20%** via LSM-tree compaction heuristics, about **9% smaller software storage footprint** via compiler optimization, cache-replacement policies built "in two days" vs. months, and use in next-generation TPU design. Other results: DeepConsensus variant errors down 30%, AC-OPF feasibility up from 14% to over 88%, Willow quantum circuits with 10x lower error. Commercial: Klarna doubled training speed, FM Logistic improved routing 10.4%, Schrödinger got about 4x. An AlphaEvolve API and UI for Google Cloud customers is mentioned. No new technical method is described. — [DeepMind blog](https://deepmind.google/blog/alphaevolve-impact/)
- Secondary coverage says AlphaEvolve became generally available on Google Cloud's Gemini Enterprise Agent Platform around 9 Jul 2026 (Kinaxis forecasting runtime down 90%). Not verified from a primary source. — [AlphaSignal](https://alphasignal.ai/news/google-deepmind-opens-alphaevolve-to-everyone-after-doubling-klarna-s-ai); [digitaltoday](https://www.digitaltoday.co.kr/en/view/54172/google-deepmind-releases-one-year-results-for-alphaevolve-dna-variant-detection-errors-cut-30-percent)
- Earlier secondary reporting claims AlphaEvolve recovers about 0.7% of Google's global compute. That figure dates from the 2025 data-center scheduling result. — [buildmind](https://buildmind.ai/blog/google-deepmind-alphaevolve-may-2026-production-algorithm-discovery/)

**11. "Self-Evolving Coding Agents" (survey)**, arXiv **2608.03392**, Hao Zhou et al., 4 Aug 2026 (v4 24 Sep 2026).
- A taxonomy of what evolves (framework, memory, skills, tools, workflows, context), when it evolves, and which code-specific signals drive it. Open challenges listed: feedback reliability, **benchmark overfitting**, reversibility, complexity, safety, **cost**, and generalization. — [arXiv 2608.03392](https://arxiv.org/abs/2608.03392)

**Background (2025, pre-2026 foundations):**
- **Darwin Gödel Machine**, arXiv **2505.22954**, Jenny Zhang et al., 29 May 2025 (v3 12 Mar 2026). An open-ended archive of self-modifying coding agents. SWE-bench went from **20.0% to 50.0%** and Polyglot from **14.2% to 30.7%**, run with sandboxing and human oversight. This is the canonical prior for "evolve a coding-agent harness". — [arXiv 2505.22954](https://arxiv.org/abs/2505.22954)
- **"Barbarians at the Gate: How AI is Upending Systems Research" (ADRS)**, arXiv **2510.06189**, Audrey Cheng et al., 7 Oct 2025. It used OpenEvolve for load balancing, MoE inference, LLM-SQL, and transaction scheduling, with **up to 5.0x runtime improvements or 50% cost reductions**. Its success depends on a reliable verifier, and it distills practices "from prompt design to evaluator construction". — [arXiv 2510.06189](https://arxiv.org/abs/2510.06189)

**Seen in arxiv.org search listings only. Titles seen, abstracts NOT fetched, contents UNVERIFIED:**
- 2607.03691 "Don't Blame the Large Language Model: How Scaffolding Evolution Shapes Coding Agent Quality" (a study of 35 Qwen Code CLI releases, per search summary). — [arXiv HTML](https://arxiv.org/html/2607.03691v1)
- 2607.05202 "EvoAgentBench: Benchmarking Agent Self-Evolution via Ability Transfer". — [arXiv PDF](https://arxiv.org/pdf/2607.05202)
- 2608.14441 "PACE-Bench: Benchmarking Physics Adaptation via Code Evolution in Dynamic Environments". — [arXiv PDF](https://arxiv.org/pdf/2608.14441)
- 2607.23286 "Adaptive Graph-of-Islands Evolution for Automatic Feature Engineering with LLMs". — [arXiv PDF](https://arxiv.org/pdf/2607.23286)
- 2606.13662 "EurekAgent: Agent Environment Engineering is All You Need For Autonomous Scientific Discovery". — [arXiv PDF](https://arxiv.org/pdf/2606.13662)
- 2610.18933 "The Agentic Scientist: Orchestrating Coding…" (Oct 2026). — [arXiv PDF](https://arxiv.org/pdf/2610.18933)
- A "SIFT" scaffold-patching method (Fu et al., 2026) is mentioned in a search summary with no arXiv ID: UNVERIFIED.

### Inferences
- The clearest 2026 consensus is that **search-control quality beats model size**. LEVI, CodeEvolve (Qwen3-Coder-30B) and EvoX all report matching frontier-model results at about 10x lower cost through better diversity, routing and adaptive allocation.
- For harness evolution, the genome should be the agent's prompts, skills and tool policy (EvE, AEvo, DGM). The evaluator should run in an isolated workspace the evolved agent cannot touch (CORAL).
- Neither a GEPA 2026 paper nor a Rust/HFT-specific evolutionary-search paper was found.

### Gaps
- I found no 2026 DeepMind technical paper (e.g., an "AlphaEvolve 2"). The 2026 DeepMind outputs I found are the impact blog and Cloud availability.
- I found no paper applying LLM evolutionary search to Rust, FIX, WebSocket or HFT latency code. The nearest are CORAL's cycle-count kernel task and ArchAgent v2's microarchitecture work.
- I did not check NeurIPS 2026 or ICML 2026 acceptance status for the 2026 papers.

## Q3. Key techniques and concrete takeaways for a small framework

### Takeaway
The verified, cheapest-to-adopt upgrades are: novelty rejection before evaluation (ShinkaEvolve), bandit LLM or island selection (ShinkaEvolve, AdaEvolve), a small/large model router plus a rank-preserving proxy eval (LEVI), strategy-labelled archive niches (SeaEvo), a stagnation-triggered meta-prompt or strategy rewrite (EvoX, AEvo, CodeEvolve meta-prompting), and post-hoc constant tuning (EvoTrace).

### Cited Findings
- Novelty rejection sampling plus bandit LLM-ensemble selection gave SOTA circle packing in 150 samples. — [ShinkaEvolve 2509.19349](https://arxiv.org/abs/2509.19349)
- CVT-MAP-Elites plus inspiration crossover plus meta-prompting with a weighted ensemble: gains come from component interaction, and an open 30B model matches AlphaEvolve on circle packing. — [CodeEvolve 2510.14150](https://arxiv.org/abs/2510.14150)
- Mutation router (small vs. large LLM), diversity-from-start database, and rank-preserving proxy benchmark: 3.3–6.7x budget reduction. — [LEVI 2605.09764](https://arxiv.org/abs/2605.09764)
- Bandit allocation across islands plus stagnation-triggered tactic generation, with no per-task tuning. — [AdaEvolve 2602.20133](https://arxiv.org/html/2602.20133)
- Strategy evolved when progress stalls, scored over a window: <$1 vs. $7.6–$15.4 for baselines on Heilbronn. — [EvoX blog](https://skydiscover-ai.github.io/blog-evox.html)
- Bayesian optimisation of constants (24 evaluator calls per program) matched or beat the run's final best on 13/15 intermediate programs (median delta +0.025). In the largest case, a Heilbronn program went from 0.521 to 0.886. — [EvoTrace HTML 2605.20086](https://arxiv.org/html/2605.20086v1)
- Per-edit odds of a positive score change: external-dependency edits 3.58x, efficiency 1.61x, architectural 1.55x. Hyperparameter tuning is the most frequent edit but not the most useful per edit. — [EvoTrace HTML](https://arxiv.org/html/2605.20086v1)
- Cascaded evolve-then-freeze decomposition is useful when evaluation is slow. — [ArchAgent v2 2608.09874](https://arxiv.org/abs/2608.09874)

### Inferences
- Concrete recipe for mini-evolve (inference):
  - Add an embedding or AST-diff novelty gate before the cascade.
  - Put a UCB bandit over (model x island).
  - Route trivial or constant edits to a cheap model.
  - Split harness parameters (timeouts, retry counts, buffer sizes) out of the LLM loop into a BO or Optuna inner loop.
  - Add a stagnation detector that rewrites the meta-prompt.
  - Pick seeds vs. iterations empirically (Q4).
- For Rust, cascade stage 0 should be `cargo check` and clippy, with a deterministic FIX/WebSocket replay test suite before any latency benchmark. This follows the cascade and proxy-eval logic in LEVI and ArchAgent.

### Gaps
- Most head-to-head numbers are self-reported by framework authors (CodeEvolve, EvoX, LEVI). No neutral benchmark across all frameworks was found other than EvoTrace's descriptive analysis.

## Q4. Reported failure modes: evaluator exploitation, overfitting, diversity collapse, cost

### Takeaway
Failure modes are now measured, not anecdotal:
- **Overfitting to public evaluators:** 2 of 4 frameworks overfit on ≥30% of ALE problems.
- **Cycling:** about 30% of added lines re-add previously deleted code.
- **Non-reproducibility:** replays recover the score but almost never the program.
- **Parametric "gains":** much of the late-run improvement is constant tuning.
- **Single-budget evaluation:** method rankings flip.
- **Cost:** ranges from under $1 to about $28 per target on a small math task. Harness-scale runs take tens of minutes per iteration.

### Cited Findings
- **EvoTrace setup:** 4 frameworks (OpenEvolve, GEPA, EvoX, ShinkaEvolve) and 5 models (deepseek-reasoner, claude-sonnet-4-6, claude-haiku-4-5, gemini-3-flash-preview, deepseek-chat). Scale: 121 runs x 100 iterations, 16 tasks (6 Python math, 10 C++ ALE-Bench), 10,672 programs, 18,400 LLM calls. The LLM judge was validated on 200 edits (macro κ=0.77, micro-F1=0.90). — [arXiv 2605.20086 HTML](https://arxiv.org/html/2605.20086v1)
- **Evaluator overfitting:** when ALE public scores are re-scored on the private test set, 2 of 4 frameworks overfit on ≥30% of problems. On ahc024, OpenEvolve gained 1,606 private rating points while ShinkaEvolve **lost 1,610** despite a positive public change. — [arXiv 2605.20086 HTML](https://arxiv.org/html/2605.20086v1)
- **Cycling / diversity collapse:** about 30% of added lines are byte-identical to lines the same lineage deleted earlier. The rate rises over the run in 118/121 runs, with a median re-introduction gap of about 5 iterations, and it appears across all frameworks, languages and models. Suggested fixes: lineage-aware credit assignment, deletion-aware novelty filters, and showing the parent's deletion history in the prompt. — [arXiv 2605.20086 HTML](https://arxiv.org/html/2605.20086v1)
- **Non-reproducibility:** across 36 breakthrough events, replay exact-match median is 0.00, but a median of 0.76 of the score is recovered. — [arXiv 2605.20086 HTML](https://arxiv.org/html/2605.20086v1)
- **Parametric gains masquerading as discovery:** see the BO constant-tuning result in Q3. The authors recommend reporting the single-program tuning ceiling. — [arXiv 2605.20086 HTML](https://arxiv.org/html/2605.20086v1)
- **Misleading evaluation protocol:** a single-seed, fixed-iteration comparison misranks methods (worst at 1 seed becomes best at 40 seeds), and over-deep runs waste budget. — [arXiv 2609.19799](https://arxiv.org/abs/2609.19799)
- **Diversity loss in archives** and **frontier models wasted on trivial edits** are named as primary cost drivers. — [LEVI 2605.09764](https://arxiv.org/abs/2605.09764)
- **Sample inefficiency** ("thousands of samples") motivated ShinkaEvolve. — [arXiv 2509.19349](https://arxiv.org/abs/2509.19349)
- **Cost per run:**
  - Heilbronn 0.031 threshold: EvoX under $1, ShinkaEvolve about $7.6, OpenEvolve about $15.4, Claude Code with Sonnet-4.6 about $28. — [EvoX blog](https://skydiscover-ai.github.io/blog-evox.html)
  - CodeEvolve with Qwen3-Coder-30B: about 10x cheaper than a frontier ensemble. — [arXiv 2510.14150](https://arxiv.org/abs/2510.14150)
  - EvE harness evolution: about 40–60 min per iteration with Codex and GPT-5.4 (UNVERIFIED detail from PDF via search). — [arXiv PDF 2605.09018](https://arxiv.org/pdf/2605.09018)
- **Slow evaluators** stall multi-core evolution in ArchAgent v2. — [arXiv 2608.09874](https://arxiv.org/abs/2608.09874)
- **Agent-level safeguards** needed when evolving agents: isolated workspaces, evaluator separation, resource and health management. — [CORAL 2604.01658](https://arxiv.org/abs/2604.01658)
- The survey lists benchmark overfitting, feedback reliability, reversibility, safety and cost as open problems for self-evolving coding agents. — [arXiv 2608.03392](https://arxiv.org/abs/2608.03392)

### Inferences
- For HFT harness evolution (inference):
  - Hold out a private set of FIX sessions and market-data replays the loop never sees, and re-score winners on it, mirroring the ALE public/private split.
  - Make the latency benchmark tamper-proof: run it in a separate process, with fixed CPU pinning, and with the evaluator code read-only to the evolved agent. Evolved agents with shell access are the most likely to game timers or skip work.
  - Add a deletion-history and novelty filter to stop cycling.
  - Report results over multiple seeds.

### Gaps
- No paper found documents a concrete reward-hacking incident on latency or performance benchmarks in 2026 (e.g., timer manipulation). CORAL's evaluator separation implies the concern, but I found no quantified incident.
- No published dollar cost per run exists for full coding-agent-harness evolution beyond EvE's wall-clock figure.
