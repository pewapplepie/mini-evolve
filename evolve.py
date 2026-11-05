"""mini-evolve: a minimal AlphaEvolve-style loop.

    python evolve.py examples/circle_packing --iterations 200 --workers 8
    python evolve.py examples/circle_packing --mock      # no API key, tests the plumbing

A problem folder needs:
    initial.*    - starting program in any language (initial.py, initial.rs, ...), with
                   the editable region between two comment lines containing
                   EVOLVE-BLOCK-START and EVOLVE-BLOCK-END
    evaluate.py  - defines evaluate(program_path) -> {"score": float, ...}
                   optional "tasks": {name: value in [0, 1]} for per-task attribution
                   optional quick_check(program_path) -> bool  (cascade stage 1; it gets
                   at most 10 s, so keep it cheap and do not run the whole candidate)
    problem.md   - optional plain-English description put in the prompt

Each run writes runs/<time>/ledger.jsonl (one line per proposal: status, score delta,
tasks gained and lost, size change, the proposer's stated idea, tokens), programs.jsonl
(every program kept, with code; --resume <run_dir> continues a run from it), run.json
(island count and migration interval, which a resumed run keeps) and
lineage.md (the winner's version history), so you can tell real gains from growth.
The proposer is shown the last --history attempts on its parent's lineage and the lines
removed earlier, so it does not retry or re-add what the run already tried (0 = off).
"""
import argparse, asyncio, json, math, os, random, re, signal, sys, tempfile, time
from dataclasses import dataclass, asdict
from pathlib import Path

# ---------------------------------------------------------------- 1. programs + database

@dataclass
class Program:
    id: int
    code: str
    score: float
    metrics: dict
    parent_id: int | None
    island: int
    generation: int


COMMENT = {"python": "#", "rust": "//"}      # what starts a comment-only line


def fingerprint(code: str, lang: str = "python") -> str:
    """Code with comment-only lines, blank lines and spacing removed: two programs that
    differ only in formatting or comments count as the same program. What can change the
    program is kept: Python's indentation, and Rust's `#[...]` lines, which are attributes.
    A language without an entry in COMMENT keeps its comment lines: calling two different
    programs the same throws one away, missing a duplicate only costs an evaluation."""
    prefix, out = COMMENT.get(lang), []
    for ln in code.splitlines():
        body = "".join(ln.split())
        if not body or (prefix and body.startswith(prefix)):
            continue
        indent = ln[:len(ln) - len(ln.lstrip())] if lang == "python" else ""
        out.append(indent + body)
    return "\n".join(out)


class Database:
    """Islands model: separate sub-populations that evolve mostly independently,
    with occasional migration of the best program. Keeps diversity."""

    def __init__(self, n_islands=4, island_size=20, lang="python"):
        self.islands = [[] for _ in range(n_islands)]
        self.island_size = island_size
        self.lang = lang
        self.all: list[Program] = []
        self.seen_code: set[str] = set()     # fingerprints of every program tried

    def add(self, p: Program):
        self.all.append(p)
        self.seen_code.add(fingerprint(p.code, self.lang))
        isl = self.islands[p.island]
        isl.append(p)
        isl.sort(key=lambda x: x.score, reverse=True)
        del isl[self.island_size:]          # keep only the island's elites

    def best(self) -> Program:
        return max(self.all, key=lambda x: x.score)

    def sample(self, island: int):
        """Parent: tournament pick inside the island (exploit).
        Inspirations: global top programs + one random one (explore)."""
        isl = self.islands[island] or self.all
        parent = max(random.sample(isl, min(3, len(isl))), key=lambda x: x.score)
        top = sorted(self.all, key=lambda x: x.score, reverse=True)[:2]
        insp = [p for p in top if p.id != parent.id]
        others = [p for p in self.all if p.id != parent.id and p not in insp]
        if others:
            insp.append(random.choice(others))
        return parent, insp[:3]

    def migrate(self):
        """Copy each island's best into the next island."""
        bests = [isl[0] for isl in self.islands if isl]
        for i, b in enumerate(bests):
            tgt = self.islands[(i + 1) % len(self.islands)]
            if b not in tgt:
                tgt.append(b)
                tgt.sort(key=lambda x: x.score, reverse=True)
                del tgt[self.island_size:]

# ---------------------------------------------------------------- 2. prompt

SYSTEM = """You are an expert programmer improving a program through iterative evolution.
Only change code between EVOLVE-BLOCK-START and EVOLVE-BLOCK-END.
Return one or more edits in exactly this format:

<<<<<<< SEARCH
exact lines copied from the current program
=======
replacement lines
>>>>>>> REPLACE

SEARCH text must match the current program exactly (including indentation).
Briefly state your idea first, then the edits. Aim to raise the score."""


LANGUAGES = {".py": "python", ".rs": "rust"}        # initial.* suffix -> prompt code fence


def build_prompt(problem_md, parent, inspirations, lang="python", history=""):
    parts = []
    if problem_md:
        parts.append(f"## Problem\n{problem_md}")
    for i, p in enumerate(inspirations):
        parts.append(f"## Inspiration program {i+1} (score={p.score:.4f}, "
                     f"metrics={json.dumps(p.metrics)})\n```{lang}\n{p.code}\n```")
    if history:                                  # what this lineage already tried
        parts.append(history)
    parts.append(f"## Current program (score={parent.score:.4f}, "
                 f"metrics={json.dumps(parent.metrics)})\n```{lang}\n{parent.code}\n```")
    parts.append("Propose an improvement to the current program as SEARCH/REPLACE edits.")
    return "\n\n".join(parts)

# ---------------------------------------------------------------- 3. LLM (ensemble)

# The replacement part is optional (lazily, so it cannot swallow the next edit):
# an empty one deletes the SEARCH text.
DIFF_RE = re.compile(r"<<<<<<< SEARCH\n(.*?)\n=======\n(?:(.*?)\n)??>>>>>>> REPLACE", re.S)


class LLM:
    """Cheap fast model most of the time, stronger model occasionally."""

    def __init__(self, fast="claude-haiku-5-5", strong="claude-sonnet-5-5", p_strong=0.2):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic()
        self.fast, self.strong, self.p_strong = fast, strong, p_strong

    async def propose(self, prompt: str) -> tuple[str, dict]:
        """Returns (response text, {"model", "in_tokens", "out_tokens"})."""
        model = self.strong if random.random() < self.p_strong else self.fast
        msg = await self.client.messages.create(
            model=model, max_tokens=16000, system=SYSTEM,
            messages=[{"role": "user", "content": prompt}])
        if msg.stop_reason == "refusal":
            raise RuntimeError(f"{model} refused the request")
        usage = {"model": model, "in_tokens": msg.usage.input_tokens,
                 "out_tokens": msg.usage.output_tokens}
        # current models put a (possibly empty) thinking block before the text
        return "".join(b.text for b in msg.content if b.type == "text"), usage


class MockLLM:
    """No API: nudges one numeric literal inside the EVOLVE block.
    Dumb random search, but it exercises the whole pipeline."""

    async def propose(self, prompt: str) -> tuple[str, dict]:
        usage = {"model": "mock", "in_tokens": 0, "out_tokens": 0}
        code = re.findall(r"```\w*\n(.*?)\n```", prompt, re.S)[-1]    # the current program
        block = (_split_block(code) or ("", code, ""))[1]
        lines = [l for l in block.splitlines() if re.search(r"\d+\.\d+", l)]
        if not lines:
            return "no idea", usage
        line = random.choice(lines)
        def nudge(m):
            v = float(m.group()) * random.uniform(0.9, 1.1)
            return f"{v:.4f}"
        new = re.sub(r"\d+\.\d+", nudge, line, count=1)
        await asyncio.sleep(0.01)
        return (f"nudge a constant\n<<<<<<< SEARCH\n{line}\n=======\n{new}\n>>>>>>> REPLACE",
                usage)


def _split_block(code: str):
    """(head, block, tail) around the two marker lines, or None without both. Markers
    are matched without their comment prefix, so any language's comments work."""
    lines = code.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if "EVOLVE-BLOCK-START" in line), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if "EVOLVE-BLOCK-END" in lines[i]), None)
    if end is None:
        return None
    return "".join(lines[:start + 1]), "".join(lines[start + 1:end]), "".join(lines[end:])


def _outside_block(code: str):
    parts = _split_block(code)
    return (parts[0], parts[2]) if parts else None


def apply_diffs(code: str, response: str) -> str | None:
    """Apply SEARCH/REPLACE blocks. Returns None if any edit fails to apply
    or touches code outside the EVOLVE block."""
    edits = DIFF_RE.findall(response.replace("\r\n", "\n"))
    if not edits:
        return None
    frame = _outside_block(code)
    for search, replace in edits:
        start = code.find(search)
        if not search.strip() or start < 0:
            return None
        end = start + len(search)
        if not replace and code[end:end + 1] == "\n":
            end += 1                             # deletion: drop the line, not just its text
        code = code[:start] + replace + code[end:]
    if frame is not None and _outside_block(code) != frame:
        return None
    return code

# ---------------------------------------------------------------- 4. evaluation (sandboxed)

RUNNER = r"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("ev", sys.argv[1])
ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)
stage, prog, out = sys.argv[2], sys.argv[3], sys.argv[4]
if stage == "quick":
    res = {"ok": bool(ev.quick_check(prog)) if hasattr(ev, "quick_check") else True}
else:
    res = ev.evaluate(prog)
with open(out, "w") as f:
    json.dump(res, f)
"""


async def run_stage(evaluator: Path, prog_path: str, stage: str, timeout: float):
    """Run one cascade stage in a fresh interpreter. The result is read from a file
    written after evaluation, so anything the candidate prints is ignored."""
    with tempfile.NamedTemporaryFile("w", suffix="_runner.py", delete=False) as f:
        f.write(RUNNER)
        runner = f.name
    result = runner[:-len("_runner.py")] + "_result.json"
    proc = await asyncio.create_subprocess_exec(
        sys.executable, "-I", runner, str(evaluator), stage, prog_path, result,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
        start_new_session=True)                  # own process group, so we can kill all of it
    try:
        await asyncio.wait_for(proc.wait(), timeout)
        if proc.returncode != 0:
            return None
        with open(result) as f:
            return json.load(f)
    except Exception:                            # includes the timeout
        return None
    finally:
        if proc.returncode is None:              # timed out or cancelled. Kill the group:
            try:                                 # evaluators run the candidate as a child,
                os.killpg(proc.pid, signal.SIGKILL)   # which proc.kill() would orphan
            except ProcessLookupError:
                pass
            await proc.wait()
        for path in (runner, result):
            if os.path.exists(path):
                os.unlink(path)


async def evaluate(evaluator: Path, code: str, timeout: float, suffix: str = ".py"):
    """Evaluation cascade: cheap check first, full evaluation only if it passes."""
    with tempfile.NamedTemporaryFile("w", suffix=suffix, delete=False) as f:
        f.write(code)
        path = f.name
    try:
        quick = await run_stage(evaluator, path, "quick", timeout=min(10, timeout))
        if not quick or not quick.get("ok"):
            return None
        full = await run_stage(evaluator, path, "full", timeout)
        if not full or not isinstance(full.get("score"), (int, float)):
            return None
        if not math.isfinite(full["score"]):
            return None
        return full
    finally:
        os.unlink(path)

async def confirmed(evaluator: Path, code: str, timeout: float, suffix: str, first: dict,
                    runs: int):
    """A noisy evaluator can hand any program one lucky score. Before a program is crowned
    best, evaluate it `runs` times in all and keep the evaluation with the median score.
    Returns (that evaluation, all scores in order), or (None, scores) if a rerun fails."""
    results = [first]
    while len(results) < runs:
        m = await evaluate(evaluator, code, timeout, suffix)
        if m is None:
            return None, [r["score"] for r in results]
        results.append(m)
    scores = [r["score"] for r in results]
    return sorted(results, key=lambda r: r["score"])[len(results) // 2], scores

# ---------------------------------------------------------------- 5. ledger (gain or just growth?)

def block_size(code: str) -> int:
    """Non-blank lines inside the EVOLVE block: the size we want to stay small."""
    block = (_split_block(code) or ("", code, ""))[1]
    return sum(1 for line in block.splitlines() if line.strip())


def flips(before: dict, after: dict) -> dict:
    """Per-task attribution: which tasks an edit fixed and which it broke.
    A task passes when its value reaches 1."""
    names = sorted(set(before) | set(after))
    return {"gained": [t for t in names if after.get(t, 0) >= 1 > before.get(t, 0)],
            "lost": [t for t in names if before.get(t, 0) >= 1 > after.get(t, 0)]}


def idea_of(response: str) -> str:
    """The proposer's stated idea (text before the first edit), one line."""
    return " ".join(response.split("<<<<<<< SEARCH", 1)[0].split())[:300]


def lineage(db: Database, p: Program) -> list[Program]:
    """Ancestors of p, root first: the winner's version history."""
    by_id = {q.id: q for q in db.all}
    chain = [p]
    while chain[-1].parent_id is not None:
        chain.append(by_id[chain[-1].parent_id])
    return chain[::-1]


def lineage_table(chain: list[Program], notes: dict) -> str:
    rows = ["| id | gen | score | delta | size | gained | lost | idea |",
            "|---|---|---|---|---|---|---|---|"]
    for p in chain:
        n = notes.get(p.id, {})
        idea = n.get("idea", "initial program")[:80].replace("|", "\\|")
        rows.append(f"| {p.id} | {p.generation} | {p.score:.4f} | {n.get('delta', 0):+.4f} "
                    f"| {block_size(p.code)} | {', '.join(n.get('gained', []))} "
                    f"| {', '.join(n.get('lost', []))} | {idea} |")
    return "\n".join(rows) + "\n"


OUTCOME = {"failed": "failed evaluation (crashed, timed out, or did not pass the quick check)",
           "bad_diff": "edit did not apply",
           "dup": "duplicate of a program already tried"}


def removed_lines(chain: list[Program], limit=8) -> list[str]:
    """Lines some ancestor dropped that the newest program does not have, most recently
    removed first: what the lineage already tried and took out."""
    blocks = [{ln.strip() for ln in (_split_block(p.code) or ("", p.code, ""))[1].splitlines()
               if ln.strip()} for p in chain]
    gone = []
    for older, newer in reversed(list(zip(blocks, blocks[1:], strict=False))):
        gone += sorted(older - newer - blocks[-1] - set(gone))
    return gone[:limit]


def attempt_history(db: Database, parent: Program, attempts: dict, limit=10) -> str:
    """What the loop remembers about this lineage, for the proposer: the most recent
    proposals on the parent and its ancestors with their outcome, and lines removed
    earlier. Only this lineage, capped, so it cannot crowd out the program itself.
    Programs with the same code share their attempts: every island starts from its own
    copy of the initial program, and what one island tried on it the others should know."""
    chain = lineage(db, parent)
    codes = {p.code for p in chain}
    recs = sorted((r for p in db.all if p.code in codes for r in attempts.get(p.id, [])),
                  key=lambda r: r["step"], reverse=True)[:limit]
    lines = []
    for r in recs:
        if r["status"] == "ok":
            out = f"{r['delta']:+.4f}"
            if r.get("reason"):                  # scored, but the evaluator rejected it
                out += f", invalid: {r['reason']}"
            if r.get("gained") or r.get("lost"):
                out += f" (gained {', '.join(r['gained'])}; lost {', '.join(r['lost'])})"
        else:
            out = OUTCOME[r["status"]]
        lines.append(f"- on program {r['parent']}: {r['idea'] or '(no stated idea)'} -> {out}")
    parts = []
    if lines:
        parts.append("## Attempts on this lineage, most recent first\n" + "\n".join(lines))
    gone = removed_lines(chain)
    if gone:
        parts.append("## Removed earlier in this lineage (re-add only with a new reason)\n"
                     + "\n".join(f"- {ln}" for ln in gone))
    return "\n\n".join(parts)


def read_jsonl(path: Path) -> list[dict]:
    """Records of a run file. Each is written as one line, so a crash can only cut the
    last one short: drop it, and trim the file so later appends start on a clean line."""
    text = path.read_text()
    whole = text[:text.rfind("\n") + 1]
    if whole != text:
        path.write_text(whole)
    return [json.loads(line) for line in whole.splitlines()]

# ---------------------------------------------------------------- 6. the async loop

async def main(args):
    pdir = Path(args.problem)
    evaluator = (pdir / "evaluate.py").resolve()
    problem_md = (pdir / "problem.md").read_text() if (pdir / "problem.md").exists() else ""
    initial = sorted(pdir.glob("initial.*"))
    if len(initial) != 1:
        sys.exit(f"{pdir} needs exactly one initial.* program, found {len(initial)}.")
    init_code, suffix = initial[0].read_text(), initial[0].suffix
    lang = LANGUAGES.get(suffix, suffix.lstrip("."))

    llm = MockLLM() if args.mock else LLM()
    notes = {}                                   # program id -> its ledger record
    attempts = {}                                # parent id -> every proposal made on it
    start = 0                                    # first step number of this session
    added = 0                                    # programs added after the initial ones
    # The shape of the population. A resumed run keeps its own: replaying it with other
    # values would rebuild different islands.
    shape = {"islands": args.islands, "migrate_every": args.migrate_every}
    resume = getattr(args, "resume", None)
    if resume:                                   # continue a run from its own files
        out_dir = Path(resume)
        if (out_dir / "run.json").exists():
            shape = json.loads((out_dir / "run.json").read_text())
        db = Database(n_islands=shape["islands"], lang=lang)
        for line in read_jsonl(out_dir / "programs.jsonl"):
            p = Program(**line)                  # replay in the order they were added,
            db.add(p)                            # migrating where the run did
            added += p.parent_id is not None
            if p.parent_id is not None and added % shape["migrate_every"] == 0:
                db.migrate()
        for rec in read_jsonl(out_dir / "ledger.jsonl"):
            attempts.setdefault(rec["parent"], []).append(rec)
            if rec["status"] == "ok":
                notes[rec["id"]] = rec
            start = max(start, rec["step"] + 1)
        print(f"resumed {len(db.all)} programs on {shape['islands']} islands, "
              f"best {db.best().score:.4f}")
    else:
        db = Database(n_islands=shape["islands"], lang=lang)
        out_dir = pdir / "runs" / time.strftime("%Y%m%d-%H%M%S")
        out_dir.mkdir(parents=True)
        m = await evaluate(evaluator, init_code, args.timeout, suffix)
        if m is not None and args.confirm > 1:    # the first best needs a score to trust too
            m, _ = await confirmed(evaluator, init_code, args.timeout, suffix, m, args.confirm)
        if m is None:
            sys.exit("Initial program fails evaluation; fix it first.")
        (out_dir / "run.json").write_text(json.dumps(shape) + "\n")
        for i in range(shape["islands"]):         # seed every island
            db.add(Program(len(db.all), init_code, m["score"], m, None, i, 0))
        print(f"initial score {m['score']:.4f}")

    stats = {"done": 0, "bad_diff": 0, "dup": 0, "failed": 0, "improved": 0, "confirmed": 0,
             "in_tokens": 0, "out_tokens": 0}
    history_n = getattr(args, "history", 10)
    ledger = open(out_dir / "ledger.jsonl", "a")
    programs = open(out_dir / "programs.jsonl", "a")
    sem = asyncio.Semaphore(args.workers)
    lock = asyncio.Lock()

    def log(rec):
        ledger.write(json.dumps(rec) + "\n")
        ledger.flush()                           # survives a crash mid-run

    def save(p):                                 # the checkpoint that --resume reads
        programs.write(json.dumps(asdict(p)) + "\n")
        programs.flush()

    def remember(rec):                           # shown to the proposer next time
        attempts.setdefault(rec["parent"], []).append(rec)
        log(rec)

    if not resume:
        for p in db.all:
            save(p)

    async def one_step(step):
        nonlocal added
        async with sem:
            island = step % shape["islands"]
            parent, insp = db.sample(island)
            history = attempt_history(db, parent, attempts, history_n) if history_n else ""
            try:
                resp, usage = await llm.propose(
                    build_prompt(problem_md, parent, insp, lang, history))
            except Exception as e:
                print(f"  llm error: {e}")
                stats["failed"] += 1
                return
            stats["in_tokens"] += usage["in_tokens"]
            stats["out_tokens"] += usage["out_tokens"]
            rec = {"step": step, "parent": parent.id, "island": island,
                   "idea": idea_of(resp), **usage}
            child = apply_diffs(parent.code, resp)
            if child is None:
                stats["bad_diff"] += 1
                remember({**rec, "status": "bad_diff"})
                return
            fp = fingerprint(child, lang)
            if fp in db.seen_code:               # cache: skip duplicates
                stats["dup"] += 1
                remember({**rec, "status": "dup"})
                return
            db.seen_code.add(fp)                 # claim it before the slow evaluation, so a
                                                 # concurrent worker with the same child skips it
            metrics = await evaluate(evaluator, child, args.timeout, suffix)
            scores = None
            if metrics is not None and args.confirm > 1 and metrics["score"] > db.best().score:
                metrics, scores = await confirmed(evaluator, child, args.timeout, suffix,
                                                  metrics, args.confirm)
            async with lock:
                stats["done"] += 1
                if scores:                       # every measurement behind a confirmed score
                    stats["confirmed"] += 1
                    rec["scores"] = scores
                if metrics is None:
                    stats["failed"] += 1
                    remember({**rec, "status": "failed"})
                    return
                best_before = db.best().score
                p = Program(len(db.all), child, metrics["score"], metrics,
                            parent.id, island, parent.generation + 1)
                db.add(p)
                save(p)
                added += 1
                rec = {**rec, "status": "ok", "id": p.id, "gen": p.generation,
                       "score": p.score, "delta": p.score - parent.score,
                       **flips(parent.metrics.get("tasks", {}), metrics.get("tasks", {})),
                       "size": block_size(child),
                       "size_delta": block_size(child) - block_size(parent.code),
                       "new_best": p.score > best_before}
                if metrics.get("valid") is False and metrics.get("reason"):
                    rec["reason"] = str(metrics["reason"])[:200]     # why it scored nothing
                notes[p.id] = rec
                remember(rec)
                if p.score > best_before:
                    stats["improved"] += 1
                    print(f"[step {step}] new best {p.score:.4f} "
                          f"(gen {p.generation}, island {island}, size {rec['size_delta']:+d}"
                          f", gained {rec['gained']}, lost {rec['lost']})")
                    (out_dir / f"best{suffix}").write_text(p.code)
                if added % shape["migrate_every"] == 0:
                    db.migrate()

    try:
        await asyncio.gather(*(one_step(s) for s in range(start, start + args.iterations)))
    finally:
        ledger.close()
        programs.close()

    best = db.best()
    (out_dir / f"best{suffix}").write_text(best.code)
    (out_dir / "lineage.md").write_text(lineage_table(lineage(db, best), notes))
    print(f"\nbest score {best.score:.4f}  stats {stats}\nsaved to {out_dir}")
    return out_dir


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("problem")
    ap.add_argument("--iterations", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4, help="concurrent LLM+eval jobs")
    ap.add_argument("--islands", type=int, default=4)
    ap.add_argument("--migrate-every", type=int, default=20)
    ap.add_argument("--timeout", type=float, default=60, help="seconds per evaluation")
    ap.add_argument("--history", type=int, default=10,
                    help="attempts on the parent's lineage shown to the proposer (0 = none)")
    ap.add_argument("--resume", metavar="RUN_DIR",
                    help="continue a run from its programs.jsonl and ledger.jsonl")
    ap.add_argument("--confirm", type=int, default=1,
                    help="for noisy evaluators: evaluate a would-be best this many times "
                         "and score it by the median (1 = trust the first measurement)")
    ap.add_argument("--mock", action="store_true", help="no API; random numeric tweaks")
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)
    asyncio.run(main(a))
