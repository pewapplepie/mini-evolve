"""Summarise runs so loop settings can be compared, e.g. --history 0 against --history 10.

    uv run python scripts/ledger_stats.py examples/circle_packing/runs/*

One row per run: proposals by status, new bests, best score, tokens, how often the proposer
repeated an idea already tried on the same parent, and what share of added lines re-added
code the lineage had removed earlier (the cycling that EvoTrace measured). Compare runs
with the same seed and budget, and several seeds per setting: single runs are noise.
"""
import json, re, sys
from pathlib import Path


def block(code):
    """Non-blank lines inside the EVOLVE block, stripped."""
    lines = code.splitlines()
    start = next((i for i, ln in enumerate(lines) if "EVOLVE-BLOCK-START" in ln), -1)
    end = next((i for i in range(start + 1, len(lines)) if "EVOLVE-BLOCK-END" in lines[i]),
               len(lines))
    return {ln.strip() for ln in lines[start + 1:end] if ln.strip()}


def readable(run, name):
    path = Path(run) / name
    return [json.loads(ln) for ln in path.read_text().splitlines()] if path.exists() else []


def stats(run):
    ledger, programs = readable(run, "ledger.jsonl"), readable(run, "programs.jsonl")
    by_id = {p["id"]: p for p in programs}
    counts = {s: sum(r["status"] == s for r in ledger) for s in ("ok", "failed", "bad_diff", "dup")}
    ideas = [(r["parent"], re.sub(r"\W+", " ", r.get("idea", "")).lower().strip()[:80])
             for r in ledger if r.get("idea")]
    repeats = len(ideas) - len(set(ideas))
    added = readded = 0
    for p in programs:
        if p["parent_id"] is None:
            continue
        chain, q = [], by_id.get(p["parent_id"])
        while q is not None:                       # ancestors, nearest first
            chain.append(block(q["code"]))
            q = by_id.get(q["parent_id"]) if q["parent_id"] is not None else None
        new = block(p["code"]) - chain[0]
        seen_before = set().union(*chain[1:]) - chain[0] if len(chain) > 1 else set()
        added += len(new)
        readded += len(new & seen_before)
    return {"run": Path(run).name, **counts,
            "new_best": sum(bool(r.get("new_best")) for r in ledger),
            "best": max((p["score"] for p in programs), default=float("nan")),
            "in_tok": sum(r.get("in_tokens", 0) for r in ledger),
            "out_tok": sum(r.get("out_tokens", 0) for r in ledger),
            "idea_repeat": f"{repeats / len(ideas):.0%}" if ideas else "-",
            "readded": f"{readded / added:.0%}" if added else "-"}


def main(runs):
    rows = [stats(r) for r in runs if (Path(r) / "ledger.jsonl").exists()]
    if not rows:
        sys.exit("no run directories with a ledger.jsonl given")
    keys = list(rows[0])
    widths = {k: max(len(k), *(len(str(r[k])) for r in rows)) for k in keys}
    print("  ".join(k.ljust(widths[k]) for k in keys))
    for r in rows:
        print("  ".join(str(r[k]).ljust(widths[k]) for k in keys))


if __name__ == "__main__":
    main(sys.argv[1:])
