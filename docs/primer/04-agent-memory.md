# Agent memory: what it is, how it is written, and how it is read

An agent's memory is anything that outlives the context window. This note covers the kinds
of memory, the approach that dominates in 2026, how memory gets written without degrading,
and, mechanically, what "reading a memory" means inside a transformer. Papers are in
`docs/READING_LIST.md` section 5.

## Four kinds, by what they store

| Kind | Stores | In a coding harness | In mini-evolve today |
|---|---|---|---|
| Working | the current context | the conversation | the prompt built per step |
| Episodic | what happened | transcripts, trajectory corpora (AHE's evidence corpus) | `ledger.jsonl`, `history.jsonl` |
| Semantic | facts | `CLAUDE.md`: "tests need Python 3.12", model IDs | `docs/HANDOFF.md` |
| Procedural | how to do things | skills, workflow code, a mandatory test step | the loop itself |

Memory is compressed, distilled past information, which is not the same as a long context
(2507.05257).

## The prominent approach: files, not vector databases

A source-code study of eleven production coding harnesses found none using embedding-based
retrieval over code; they use grep and file reads, and nine of eleven carry a skills file
format for procedural memory (2609.00006). Anthropic's memory tool for the Claude API is
file-based too: the model reads and edits a memory directory the client stores, paired with
context editing that clears stale tool results while memory keeps durable insights.
Anthropic reports 84% fewer tokens on a 100-turn task from context editing and a 39% gain
over baseline from the two together (vendor figures).

The reason is that coding agents already own a precise retrieval tool, the filesystem, and
exact text beats fuzzy similarity when the question is "what port does the test server use".
Vector and graph memories (A-MEM 2502.12110, HippoRAG 2405.14831, Mem0 2504.19413) matter
more for open-ended assistants than for a repo-scoped coding agent.

## How memory gets written

Three policies, cheapest first.

- **Explicit writes during work.** The agent decides a fact is durable and appends it. Risk:
  it saves trivia and the file bloats, and bloat costs context every session.
- **End-of-session reflection.** Summarize what went wrong and what to do differently next
  time (Reflexion 2303.11366). Risk: generalizing from one episode.
- **Distillation across many episodes.** ReasoningBank distills strategies from
  self-judged successes and failures and contrasts several attempts at the same task
  (2509.25140). MemoHarness keeps per-case diagnoses and separately distills global
  patterns (2607.14159). SWE-Exp keeps a coding-specific bank with three facets: how the
  problem was understood, where the fault was, what modification worked (2507.23361). This
  is the policy that fits an evolution loop, because the loop already produces many episodes.

**Updating without collapse.** Agentic Context Engineering documents *context collapse*:
when an LLM rewrites the whole memory each time, it shrinks into a vague summary. The fix is
small delta updates merged by ordinary code, with separate generator, reflector and curator
roles (2510.04618). Apply this to any memory file the proposer or worker maintains.

**Read cost is the hard part.** Everything loaded at session start is paid on every turn.
Good memory is short, load-bearing and split: facts always loaded, procedures loaded on
demand.

**Gate what enters the context.** Meta's MemoProAgent (2610.22671) is the clearest published
case that the read step, not the store, is where memory systems fail. Its benchmark pairs a
year of distractor-rich personal memory, about 618K tokens per user, with human-verified
moments when an assistant should speak, and scores content and timing jointly. A controlled
ablation locates the loss:

| GPT-5.3-Chat on MemoProBench | Strict accuracy |
|---|---|
| Relevant memory handed over at the right moment (oracle) | 96% |
| Same evidence, model chooses the timing | 38% |
| Retrieval replaces the oracle | 15% |
| Their harness, no training: graph store plus a gate that abstains unless a memory justifies acting | 38% |
| Same harness on Qwen3.8-27B, no training | 37.5% |
| After a lightweight RL stage on Qwen | 42.4% |

The gate is middleware in the AHE sense: a component between retrieval and context that
decides include or abstain, with abstention the default. The same harness lifts a 27B open
model and a frontier model to the same level, so the limit is the memory machinery, not
model capability, which is the regime where frozen-model search is the right lever.

## Reading a memory, mechanically

Picture every token as an arrow in a space with thousands of dimensions. A memory file is
read only when its tokens are in the context. Loading `CLAUDE.md` means tokenizing it and
turning each token into an arrow. If the file is not loaded, the model does not know it
exists, however good it is.

**Attention is a soft lookup.** At each layer, each position makes three arrows from its
current state:

- a **query**: "what am I looking for right now",
- a **key**: "what do I contain, for anyone looking",
- a **value**: "what I hand over if chosen".

The current position takes the dot product of its query with every earlier key. A dot
product is alignment: large when the arrows point the same way. Softmax turns the scores
into a spotlight whose weights sum to one. The position receives the weighted sum of the
values, and that information is now part of its state for the next layer. Many heads do
this in parallel per layer, each asking a different kind of question, across dozens of
layers.

Suppose the model is about to emit the command to run tests. The position generating it has
a query that, loosely, encodes "how are tests run in this project". Illustrative scores,
invented to show the shape:

| Token in context | Alignment score | Spotlight weight |
|---|---|---|
| `uv run pytest` line in `CLAUDE.md` | 9 | 0.87 |
| `pytest` mention in `README.md` | 7 | 0.12 |
| a `.python-version` token | 5 | 0.02 |
| unrelated word in the last message | 2 | 0.00 |

The value arrows of the `CLAUDE.md` tokens flow into the current position and the next-token
distribution tilts toward `uv`. That is what reading the memory is: a question arrow met a
matching key arrow. No lookup table, no file handle.

**Why reading degrades with clutter.** Softmax divides by the total. One correct key at
score 9 against one distractor at 7 keeps most of the spotlight. Against fifty mediocre
distractors at 7, the arithmetic changes:

| Competing tokens at score 7 | Weight on the correct token at score 9 |
|---|---|
| 1 | 0.88 |
| 50 | 0.13 |

Nothing about the memory changed; the desk got crowded. This is the mechanical reason
harnesses truncate tool output and defer schemas, and why a long memory file quietly weakens
itself.

**Why compaction is lossy.** After summarization the original tokens are gone, so their keys
are gone. A query that would have matched "Python 3.12" can only match whatever the summary
kept. If the summary says "fixed the Python version", the number is unrecoverable until the
file is read again.

**The context is literally a key-value store.** Each token's keys and values are computed
once per layer and cached for the rest of the session. Prompt caching is caching exactly
these arrows so a long system prompt is not recomputed every turn.

**Three levels, one operation.** The same dot-product lookup appears at three scales.

| Level | Query | Keys | Granularity | Where it lives |
|---|---|---|---|---|
| Attention | the current position's arrow | one per token in context, per head, per layer | token | inside the model, this session |
| Embedding retrieval | one arrow for the whole question | one per chunk in a database | chunk | outside the model; picks what to load |
| Feed-forward weights | the position's state | learned input patterns in the first weight matrix | pattern | inside the parameters, from training |

The feed-forward row is how facts from training get read: each neuron's input weights act
as a key that fires on a pattern, and its output weights write an association back. That
is where RL stores "run the tests before saying done". It is fuzzy, compressed across
millions of documents, and permanent. Context memory is the opposite: exact tokens from one
document, temporary. Memory files are the bridge: exact facts on disk that re-enter the
exact, temporary store every session.

## Consequences for mini-evolve

- **Charge for memory size.** The worker's memory file is part of the genome. If the
  evaluator does not count its tokens, evolution wins by stuffing it and crowding the desk.
- **Memory is a leak path for overfitting.** Memory that persists across tasks can carry
  task-specific fixes from the search set into the held-out run. Either wipe memory before
  held-out evaluation, or treat memory contents as genome and score them like code.
- **Memory is an injection surface.** Anything written into memory steers future behaviour
  (2604.16548). Keep the worker's memory separate from hidden tests and from the proposer.
- **Gate the worker's memory.** Retrieve candidate lessons from `memory/lessons.md`, then a
  gate decides include or abstain before anything enters context, as in MemoProAgent
  (2610.22671). Let evolution edit the gate's rule, and read its false positives off the
  ledger's "tasks lost". Put an oracle-versus-retrieval ablation in the scorecard: run the
  worker with the relevant lesson injected directly, then with retrieval; the gap is how
  much of a memory gain is retrieval-limited.
- **Distill the ledger.** `ledger.jsonl` is already episodic memory for the loop. The step
  the literature adds is distillation: turn many entries into a few lines the proposer reads
  (ReasoningBank, MemoHarness), rather than showing raw history. Show each parent's deletion
  history to curb the re-adding cycle EvoTrace measured (2605.20086).

## Six papers, in order

1. **ReasoningBank** (2509.25140) for what to store: self-judged strategies, with contrast
   across attempts.
2. **Agentic Context Engineering** (2510.04618) for how to update without collapse.
3. **SWE-Exp** (2507.23361) for a coding-specific memory schema.
4. **MemoryAgentBench** (2507.05257) for how to test memory, including selective forgetting.
5. **Anthropic memory tool and context-management docs** for the production pattern.
6. **MemoProAgent** (2610.22671) for the gate pattern and the oracle-versus-retrieval
   ablation that shows where memory gains are lost.
