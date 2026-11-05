# Harness anatomy, context, and why harnesses fight for a small desk

What a coding-agent harness actually does, using Claude Code as the worked example, and how
the context window relates to model parameters and to the harness files mini-evolve will
mutate. Everything said about Claude Code below is observable from its tools and
instructions, not inferred about its internals.

## The loop

The shape is the same as `evolve.py`, with a conversation in place of a population:

```text
context = system prompt + CLAUDE.md + tool schemas + user message
loop:
    response = model(context)            # thinking, text, tool calls
    if no tool calls: stop
    for each call:
        check permission                 # middleware
        run the tool                     # tool
        truncate or persist the output   # context control
        append the result to context
    if context is too long: summarize it # compaction
```

## Four component types

Agentic Harness Engineering (2604.25850) splits a harness into prompt, tools, middleware and
memory, and finds that the last three carry the gains. Mapped onto Claude Code:

| Component | Concrete pieces | AHE ablation (Terminal-Bench 2, seed 69.7%) |
|---|---|---|
| Prompt | system prompt, `CLAUDE.md`, style and git rules | prompt only: 67.4% (−2.3 pp) |
| Tools | Read, Edit, Bash, Grep, web search, GitHub, subagents | tools only: 73.0% (+3.3 pp) |
| Middleware | permission modes, hooks, result truncation, deferred tool schemas, compaction | middleware only: 71.9% (+2.2 pp) |
| Memory | `CLAUDE.md`, a per-project memory directory, scratchpad, handoff docs by convention | memory only: 75.3% (+5.6 pp) |

Production harnesses are moving behavioural policy "from prompt prose to configuration"
(2609.00006, a descriptive source-code study of eleven harnesses).

## What is model and what is harness

**Thinking is the model, not the harness.** A response that starts with a thinking block is
the same forward pass that produces the text. The harness only decides whether thinking is
on and how much effort to allow. Three things that look like "prompts the agent writes for
itself" are distinct:

- **Thinking text**: the model reasoning before acting.
- **Tool calls**: structured requests the harness executes; each is a model decision.
- **Prompts to subagents**: new conversations the agent starts. This is the one place an
  agent genuinely writes a prompt for another model instance.

**Self-review happens only because the model does it when it reads tool results.** The
default loop has no separate reviewer. A study of 17 harness designs across 7 frontier
models found that an independent critic step gave the largest and most model-robust gain,
+5.9 to +9.5 pp on Terminal-Bench at 1.13–1.25× cost, while prompt reminders gave small,
model-dependent gains (2610.34577). Anthropic's own account is that agents "reliably skew
positive when grading their own work". Claude Code offers independent review as an opt-in
(review skills, hooks, plan mode). The Rust agent harness should make it mandatory.

## Parameters, context, harness files

Three things are easy to blur. Nothing is learned into weights during a session.

| Thing | What it is | Changes when | Analogy |
|---|---|---|---|
| Parameters | the weights of the network | only during training, including RL | what the model learned in school |
| Context window | the token sequence the model reads on each call | every turn; grows as the session runs | what is on the desk right now |
| Harness files | prompt, tools, memory on disk | between sessions, by a person or an evolution loop | the office around the desk |

The model is the same size whether the context holds one line or a whole repository.
Context is working memory. Every tool result, file read, earlier thinking block and user
message is on the desk. When the session ends the desk is cleared; the weights have not
moved.

Context is also a fourth place a lesson can be stored, and the most fragile one. A fact
discovered in step five lives only in the context and disappears at compaction or session
end. Memory files exist to move lessons from the desk into the office (see
`04-agent-memory.md`). `CLAUDE.md` is exactly this; `docs/HANDOFF.md` is it done by hand.

## Why keep context small

- **Cost grows with length.** Every call re-reads the whole desk, so a long context makes
  each step slower and more expensive. Caching lowers the floor but the floor still rises.
- **Attention dilutes.** Instructions buried under a large log are followed less reliably
  than the same instructions on a clean page. `04-agent-memory.md` shows the arithmetic.
  Long contexts also push older material out at compaction, and the summary loses detail.

## Context-control mechanisms in a production harness

Each is a harness feature, not a model feature. They are the middleware mini-evolve's
coding-agent harness will need.

- **Truncation with persistence.** A large tool result is replaced by a preview and written
  to a file; the full output can be fetched if needed.
- **Deferred tool schemas.** Most tool definitions are loaded only when the agent asks for
  them by name, instead of sitting in context on every call.
- **Skills loaded on demand.** Long procedural instructions stay on disk until a task needs
  them.
- **Subagents with their own context.** A delegate's tool output stays on its own desk; the
  parent gets a short report.
- **Compaction.** When the conversation grows long, older parts are summarized. Detail is
  lost; work continues.
- **Partial reads.** An instruction to read only the needed part of a file. This is a
  prompt-level control, the weakest kind, matching the finding that prompt layers give
  small, model-dependent gains.

Anthropic's harness post states the general rule: every component encodes an assumption
about what the model cannot do on its own, and components get removed as models improve.
Context resets were dropped once a newer model stopped degrading on long contexts.

## The intuitive picture

The weights are a very well-read person who cannot learn anything new today. The context is
their desk, with a fixed size. The harness is the office: which tools are within reach,
which rules hang on the wall, a clerk who files old papers into a summary when the desk
overflows, interns who read large documents in another room and come back with one page,
and a notebook that survives overnight. Training changes the person. mini-evolve changes the
office. A session only changes what is on the desk, and the desk is wiped every night.

## Design rules for mini-evolve

- The worker Claude is the person, fixed. Its context per task is the desk. The evaluator
  should record tokens per task so evolution cannot win by burning more.
- Everything else is the office, and that is the genome `evolve.py` should mutate: tools for
  cargo and FIX specs, the mandatory test step, the critic pass, the mistake memory, the
  truncation rules for build logs.
- Split the harness into one file per component, as AHE does, so edits are revertible and
  the ledger can attribute gains to tools, middleware, memory or prompt.
