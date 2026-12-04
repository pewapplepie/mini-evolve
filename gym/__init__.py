"""The gym: verified practice tasks for coding agents, made from this repo's referees.

    family.py    a task family: one specification, its referee, a correct reference
    mutate.py    bug generator: one plausible mistake at a time
    validate.py  which generated bugs are real tasks, and whether the checks can be trusted
    tasks.py     task ids, the solver's prompt, dataset rows
    build.py     python -m gym.build examples/feed_arbiter  ->  tasks.jsonl, rows.jsonl, report.md
    env.py       SkyRL-Gym environment (needs the optional group: uv sync --group gym)

The plan and the reasons are in docs/GYM_PLAN.md; the flow is drawn in
docs/primer/05-rl-gym-flow.md.

A family is a folder with `initial.*` (the reference, editable region between the
EVOLVE-BLOCK markers), `problem.md`, and an `evaluate.py` that defines

    check(path, seeds=(0,), n=...) -> {"passed": bool, "stage": str, "reason": str, "tasks": {...}}

Right or wrong, no score, on workloads picked by the seed. The candidate runs in its own
process there, never in ours.

This package is not OpenAI's `gym`. Nothing here or in skyrl-gym imports that one, but the
two cannot share an environment.
"""
