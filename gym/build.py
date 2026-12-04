"""Build one family's task set.

    uv run python -m gym.build examples/feed_arbiter
    uv run python -m gym.build examples/feed_arbiter --out /tmp/tasks --workers 8

Generates every single-change bug of the reference, validates each (gym/validate.py) and
writes, to examples/<family>/tasks/ unless --out is given:

    tasks.jsonl   one valid bug per line, with the answer (`description`)
    rows.jsonl    the same tasks as trainer rows: prompt, env_class, reward_spec, extra_info
    report.md     what happened to every bug, and the yield of each operator

Exits 1 if a bug passes the everyday check and fails the strong one: the checks would
pay for wrong fixes, so the family is not ready to be used as a reward.
"""
import argparse, json, sys
from pathlib import Path

from gym import family as families
from gym.mutate import OPERATORS, mutants
from gym.tasks import row, task
from gym.validate import STATUSES, VALID, WEAK, EQUIVALENT, Verdict, validate


def report(family, verdicts: list[Verdict]) -> str:
    count = {s: sum(v.status == s for v in verdicts) for s in STATUSES}
    lines = [f"# Task report: {family.name}, variant {family.variant}", "",
             f"{len(verdicts)} bugs generated, {count[VALID]} valid tasks.", "",
             "| operator | generated | " + " | ".join(STATUSES) + " |",
             "|---|---|" + "---|" * len(STATUSES)]
    for name in OPERATORS:
        mine = [v for v in verdicts if v.mutant.operator == name]
        if mine:
            cells = [str(sum(v.status == s for v in mine)) for s in STATUSES]
            lines.append(f"| {name} | {len(mine)} | " + " | ".join(cells) + " |")
    lines += ["", "valid: builds and fails the hidden checks. equivalent: passes every check, "
              "the strong one included. weak_check: passes the everyday check and fails the "
              "strong one. no_build: does not compile. rejected: refused by the source scan."]
    hidden_only = [v for v in verdicts if v.status == VALID and not v.visible]
    for title, chosen in (("Bugs the checks cannot see", [v for v in verdicts
                                                         if v.status == EQUIVALENT]),
                          ("Bugs that show the everyday check is too weak",
                           [v for v in verdicts if v.status == WEAK]),
                          ("Valid bugs the feedback seed does not catch", hidden_only)):
        if chosen:
            lines += ["", f"## {title}", ""]
            lines += [f"- {v.mutant.operator}: {v.mutant.description}. {v.reason}"
                      for v in chosen]
    lines += ["", "## Read before training on these", "",
              f"- All {count[VALID]} tasks belong to one variant, so they share one correct "
              "answer. A model can learn that file instead of learning to fix bugs. Split "
              "by variant, never by bug (docs/GYM_PLAN.md)."]
    if count[WEAK]:
        lines.append(f"- {count[WEAK]} bug(s) pass the everyday check and fail the strong "
                     "one. Raise the check's workload size or add a workload before using "
                     "it as a reward.")
    return "\n".join(lines) + "\n"


def build(root, out=None, workers: int = 4, operators=None) -> dict:
    """Returns {"out", "generated", "valid", <count per status>}."""
    family = families.load(root)
    out = Path(out) if out else family.root / "tasks"
    out.mkdir(parents=True, exist_ok=True)
    verdicts = validate(family, mutants(family.reference, operators, family.lang), workers)
    records = [task(family, v) for v in verdicts if v.status == VALID]
    with open(out / "tasks.jsonl", "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in records)
    with open(out / "rows.jsonl", "w") as f:
        f.writelines(json.dumps(row(family, r)) + "\n" for r in records)
    (out / "report.md").write_text(report(family, verdicts))
    return {"out": out, "generated": len(verdicts),
            **{s: sum(v.status == s for v in verdicts) for s in STATUSES}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build one family's validated bug-fix tasks.")
    ap.add_argument("family", help="a family folder, e.g. examples/feed_arbiter")
    ap.add_argument("--out", help="output folder (default: <family>/tasks, git-ignored)")
    ap.add_argument("--workers", type=int, default=4, help="bugs validated at once")
    a = ap.parse_args()
    summary = build(a.family, a.out, a.workers)
    print(", ".join(f"{k} {v}" for k, v in summary.items() if k != "out"))
    print(f"wrote {summary['out']}/tasks.jsonl, rows.jsonl, report.md")
    sys.exit(1 if summary[WEAK] else 0)
