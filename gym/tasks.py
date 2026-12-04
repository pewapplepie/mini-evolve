"""Tasks as data: ids, the prompt a solver sees, and dataset rows for a trainer."""
import hashlib

from gym.family import Family
from gym.validate import Verdict

ENV_ID = "rust_fix"                 # the name gym.env registers with SkyRL-Gym
MAX_TURNS = 4

SYSTEM = """You are fixing a bug in a program. The specification is given, and the program
below it is wrong in one place. Only code between EVOLVE-BLOCK-START and EVOLVE-BLOCK-END
may change. Reply with one or more edits in exactly this format:

<<<<<<< SEARCH
exact lines copied from the current program
=======
replacement lines
>>>>>>> REPLACE

SEARCH text must match the current program exactly, including indentation. After each
reply the program is compiled and run, and you are told what went wrong, if anything."""


def task(family: Family, verdict: Verdict) -> dict:
    """One valid bug as a task record. `description` is the answer: for people and for
    analysis, never for a solver."""
    m = verdict.mutant
    digest = hashlib.sha1(m.source.encode()).hexdigest()[:10]
    return {"id": f"{family.name}/{family.variant}/{m.operator}-{digest}",
            "family": family.name, "variant": family.variant, "operator": m.operator,
            "line": m.line, "description": m.description, "source": m.source,
            "failed": list(verdict.failed), "visible": verdict.visible}


def prompt(family: Family, source: str) -> list[dict]:
    """What a solver is shown: the rules, the specification and the program. Not which
    line is wrong, not the reference, not a seed."""
    user = (f"## Specification\n{family.problem.strip()}\n\n"
            f"## Current program\n```{family.lang}\n{source}```\n\n"
            "Find the bug and fix it with SEARCH/REPLACE edits.")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def row(family: Family, record: dict, max_turns: int = MAX_TURNS) -> dict:
    """A task in the row format SkyRL's trainer reads (docs/primer/05-rl-gym-flow.md).
    The environment needs the program and the family; it gets them from extra_info."""
    return {"data_source": f"mini-evolve/{family.name}",
            "prompt": prompt(family, record["source"]),
            "env_class": ENV_ID,
            "reward_spec": {"method": "rule", "ground_truth": record["id"]},
            "extra_info": {"family": family.name, "variant": family.variant,
                           "source": record["source"], "max_turns": max_turns}}
