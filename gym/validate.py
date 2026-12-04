"""Which generated bugs are real tasks, and can the checks be trusted as a reward?

Two filters.

1. Fail to pass (SWE-smith, arXiv 2504.21798). The reference passes the checks, so the
   bug must build and fail them. A bug that does not build is a compile error, not a
   task. A bug that passes changes nothing the checks can see.

2. Survivors meet a stronger check. A bug that passes is either harmless or proof that
   the checks accept wrong programs, and a reward built on such checks pays for wrong
   fixes: Snowflake found 5,351 of 17,861 "validated" public tasks did (Arctic-SWE,
   arXiv 2610.24914). Every survivor is run again on larger workloads and more seeds.
   If it fails there, the everyday check is too weak and the family is not ready.

All tasks of one variant share the same checks, so "the checks reject the other bugs"
is filter 1 again. Filter 2 is the part that can fail.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from gym.family import Family
from gym.mutate import Mutant

VISIBLE_SEED = 1                    # a solver is shown the result for this one
HIDDEN_SEEDS = (101, 102)           # these decide; no solver sees their workloads
STRONG_SEEDS = (201, 202, 203)      # for survivors only
STRONG_N = 50_000

VALID, EQUIVALENT, WEAK, NO_BUILD, REJECTED = \
    "valid", "equivalent", "weak_check", "no_build", "rejected"
STATUSES = (VALID, EQUIVALENT, WEAK, NO_BUILD, REJECTED)


@dataclass(frozen=True)
class Verdict:
    mutant: Mutant
    status: str
    reason: str                     # what the checks said
    failed: tuple = ()              # workloads the hidden seeds caught it on
    visible: bool = False           # does the feedback seed catch it too


def require_reference(family: Family) -> None:
    """The fix has to pass: without that, nothing below means anything."""
    for label, seeds, n in (("visible", (VISIBLE_SEED,), None), ("hidden", HIDDEN_SEEDS, None),
                            ("strong", STRONG_SEEDS, STRONG_N)):
        result = family.check(family.reference, seeds, n)
        if not result["passed"]:
            raise ValueError(f"{family.name}: the reference fails the {label} check: "
                             f"{result['reason']}")


def judge(family: Family, mutant: Mutant) -> Verdict:
    hidden = family.check(mutant.source, HIDDEN_SEEDS)
    if hidden["stage"] == "scan":
        return Verdict(mutant, REJECTED, hidden["reason"])
    if hidden["stage"] == "build":
        return Verdict(mutant, NO_BUILD, hidden["reason"])
    if not hidden["passed"]:
        failed = tuple(name for name, ok in hidden["tasks"].items() if not ok)
        shown = family.check(mutant.source, (VISIBLE_SEED,))
        return Verdict(mutant, VALID, hidden["reason"], failed, visible=not shown["passed"])
    strong = family.check(mutant.source, STRONG_SEEDS, STRONG_N)
    if not strong["passed"]:
        return Verdict(mutant, WEAK, "passes the everyday check, fails the strong one: "
                       + strong["reason"])
    return Verdict(mutant, EQUIVALENT, "passes every check, the strong one included")


def validate(family: Family, mutants: list[Mutant], workers: int = 4) -> list[Verdict]:
    require_reference(family)
    with ThreadPoolExecutor(workers) as pool:       # the work is in subprocesses
        return list(pool.map(lambda m: judge(family, m), mutants))
