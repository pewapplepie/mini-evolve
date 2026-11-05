# Project hand-off: mini-evolve → Rust HFT coding agent

Context for a new coding session. Read this first, then README.md and evolve.py.

## Goal
Build an AlphaEvolve-style framework (LLM proposes code diffs → evaluator scores → island
database keeps best/diverse programs), then use it to evolve a **coding-agent harness**
specialised as a **Rust data engineer for HFT-style systems**: FIX protocol, WebSocket
market data, streaming pipelines.

## What exists (tested)
- `evolve.py` (~300 lines, async): island database + migration, parent/inspiration sampling,
  prompt builder, LLM ensemble (claude-haiku-5-5 80% / claude-sonnet-5-5 20%),
  SEARCH/REPLACE diff application, sandboxed subprocess evaluation with timeout,
  2-stage cascade (`quick_check` → `evaluate`), duplicate-code cache, `--mock` mode.
- `examples/circle_packing/`: 26 circles in unit square, maximise sum of radii
  (AlphaEvolve reported ~2.635; baseline grid = 1.82; mock run reached ~2.14).
- Verified: crash → None, infinite loop → timeout → None, bad diff → rejected.
- Run: `python evolve.py examples/circle_packing --mock --iterations 150 --workers 8`

## Not yet implemented
- MAP-Elites diversity bins, meta-prompt evolution, multi-objective scores, full-file rewrites.
- Semantic novelty rejection / bandit LLM selection (ideas from ShinkaEvolve). Exact and
  formatting-level duplicates are rejected; the proposer sees its lineage's attempt history.
- Real sandbox (currently subprocess + timeout only) — needed before evolving agents that run code.

## Key decisions / understanding reached
- AlphaEvolve does NOT train weights; it's inference-time search. Output = a program.
- Three possible optimisation targets: a solution (program), an agent harness (DGM-style),
  or model weights (RL). We are going with **evolving the agent harness** on a frozen model.
- The durable asset is the **task suite + evaluator**; the harness is its current output.
- Generality requires a broad task set + **held-out tasks** (~20%) never optimised against.
- Harness research (Life-Harness, HarnessFix, harness-engineering study): **structure
  (tools, workflow, memory) transfers across models; prompt wording does not** →
  put domain knowledge into tools/workflow, re-tune prompts per new model.
- Continuous loop: deploy → collect failures → convert to eval tasks → re-evolve →
  release gate (beat old overall AND no per-category regression) → deploy.
  Run the fixed suite on a schedule to detect model drift; pin model versions.

## Evaluator design for the Rust HFT agent (planned)
Per task, layered score:
- Gate: `cargo build`, `cargo clippy -D warnings`, no unjustified `unsafe` → else 0.
- Correctness (~45%): hidden tests; FIX transcript diff vs scripted counterparty.
- Robustness (~30%): fault injection.
- Performance (~15%): criterion p99 vs budget, zero-alloc hot path.
- Quality (~10%): LLM rubric judge (keep small; easiest to game).
Anti-gaming: hidden tests, differential testing vs reference (e.g. QuickFIX),
cargo-mutants for agent-written tests, held-out tasks, manually read winners.

Task families:
- FIX: Logon(35=A)/Heartbeat(35=0); TestRequest(35=1) → Heartbeat with TestReqID;
  sequence gap → ResendRequest(35=2) + SequenceReset/GapFill(35=4); bad checksum /
  BodyLength / PossDup handling; disconnect + reconnect with persisted seq nums.
- WebSocket: mock exchange replaying recorded data; order-book rebuild checked against
  exchange-style checksums; inject disconnects, stale heartbeats, out-of-order/duplicate
  updates, mid-stream snapshot, backpressure.
- Streaming: deterministic replay (byte-identical output); crash/restart with no
  loss/duplication; proptest invariants (book never crossed, monotonic seq, no dropped updates).
- Best task source: real past bugs/incidents from own systems (20–30 realistic tasks > 500 synthetic).

## Suggested next steps
1. Build `examples/coding_agent/`: `initial.py` = minimal tool-using coding agent
   (read/edit files, run cargo); `evaluate.py` = run agent on N task repos, return pass rate,
   `quick_check` = 5 tasks.
2. Build the Rust task suite: FIX counterparty simulator with the 5 scenarios above,
   plus one WebSocket order-book task with fault injection.
3. Put evaluation in a container sandbox.
4. Add held-out split, per-category scores, and a release-gate script.

## Reading list
Filtered by source credibility (lab, venue, citations) in docs/READING_LIST.md.
Evolve: AlphaEvolve 2506.13131 · ShinkaEvolve 2509.19349 · CodeEvolve 2510.14150 ·
What Do Evolutionary Coding Agents Evolve? 2605.20086 · Darwin Gödel Machine 2505.22954 · OpenEvolve.
Prompt vs RL: GEPA 2507.19457.
Agentic RL: survey 2509.02547 · RAGEN 2504.20073 · SWE-RL 2502.18449 · Self-play SWE-RL (ICML 2026) · Arctic-SWE.
Drift & transfer: ChatGPT drift 2307.09009 · PromptBridge 2512.01420 · Harness Engineering 2609.00006 ·
Life-Harness 2605.22166 · HarnessFix 2606.06324 · Migration to Calibration 2609.35149 ·
Co-Harness 2607.22688 · MemoHarness 2607.14159 · Self-evolving agents survey 2508.07407.
