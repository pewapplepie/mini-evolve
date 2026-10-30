"""mini-evolve: a minimal AlphaEvolve-style loop.

    python evolve.py examples/circle_packing --iterations 200 --workers 8
    python evolve.py examples/circle_packing --mock      # no API key, tests the plumbing

A problem folder needs:
    initial.py   - starting program, with the editable region between
                   '# EVOLVE-BLOCK-START' and '# EVOLVE-BLOCK-END'
    evaluate.py  - defines evaluate(program_path) -> {"score": float, ...}
                   optional quick_check(program_path) -> bool  (cascade stage 1)
    problem.md   - optional plain-English description put in the prompt
"""
import argparse, asyncio, json, math, os, random, re, sys, tempfile, time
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


class Database:
    """Islands model: separate sub-populations that evolve mostly independently,
    with occasional migration of the best program. Keeps diversity."""

    def __init__(self, n_islands=4, island_size=20):
        self.islands = [[] for _ in range(n_islands)]
        self.island_size = island_size
        self.all: list[Program] = []
        self.seen_code: set[str] = set()

    def add(self, p: Program):
        self.all.append(p)
        self.seen_code.add(p.code)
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


def build_prompt(problem_md, parent, inspirations):
    parts = []
    if problem_md:
        parts.append(f"## Problem\n{problem_md}")
    for i, p in enumerate(inspirations):
        parts.append(f"## Inspiration program {i+1} (score={p.score:.4f}, "
                     f"metrics={json.dumps(p.metrics)})\n```python\n{p.code}\n```")
    parts.append(f"## Current program (score={parent.score:.4f}, "
                 f"metrics={json.dumps(parent.metrics)})\n```python\n{parent.code}\n```")
    parts.append("Propose an improvement to the current program as SEARCH/REPLACE edits.")
    return "\n\n".join(parts)

# ---------------------------------------------------------------- 3. LLM (ensemble)

DIFF_RE = re.compile(r"<<<<<<< SEARCH\n(.*?)\n=======\n(.*?)\n>>>>>>> REPLACE", re.S)


class LLM:
    """Cheap fast model most of the time, stronger model occasionally."""

    def __init__(self, fast="claude-haiku-5-5", strong="claude-sonnet-5-5", p_strong=0.2):
        from anthropic import AsyncAnthropic
        self.client = AsyncAnthropic()
        self.fast, self.strong, self.p_strong = fast, strong, p_strong

    async def propose(self, prompt: str) -> str:
        model = self.strong if random.random() < self.p_strong else self.fast
        msg = await self.client.messages.create(
            model=model, max_tokens=16000, system=SYSTEM,
            messages=[{"role": "user", "content": prompt}])
        if msg.stop_reason == "refusal":
            raise RuntimeError(f"{model} refused the request")
        # current models put a (possibly empty) thinking block before the text
        return "".join(b.text for b in msg.content if b.type == "text")


class MockLLM:
    """No API: nudges one numeric literal inside the EVOLVE block.
    Dumb random search, but it exercises the whole pipeline."""

    async def propose(self, prompt: str) -> str:
        code = prompt.rsplit("```python\n", 1)[1].split("\n```", 1)[0]
        block = code.split("# EVOLVE-BLOCK-START", 1)[1].split("# EVOLVE-BLOCK-END", 1)[0]
        lines = [l for l in block.splitlines() if re.search(r"\d+\.\d+", l)]
        if not lines:
            return "no idea"
        line = random.choice(lines)
        def nudge(m):
            v = float(m.group()) * random.uniform(0.9, 1.1)
            return f"{v:.4f}"
        new = re.sub(r"\d+\.\d+", nudge, line, count=1)
        await asyncio.sleep(0.01)
        return f"<<<<<<< SEARCH\n{line}\n=======\n{new}\n>>>>>>> REPLACE"


def _outside_block(code: str):
    head, sep, rest = code.partition("# EVOLVE-BLOCK-START")
    _, sep2, tail = rest.partition("# EVOLVE-BLOCK-END")
    return (head, tail) if sep and sep2 else None


def apply_diffs(code: str, response: str) -> str | None:
    """Apply SEARCH/REPLACE blocks. Returns None if any edit fails to apply
    or touches code outside the EVOLVE block."""
    edits = DIFF_RE.findall(response)
    if not edits:
        return None
    frame = _outside_block(code)
    for search, replace in edits:
        if not search.strip() or search not in code:
            return None
        code = code.replace(search, replace, 1)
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
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout)
        if proc.returncode != 0:
            return None
        with open(result) as f:
            return json.load(f)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        return None
    except Exception:
        return None
    finally:
        for path in (runner, result):
            if os.path.exists(path):
                os.unlink(path)


async def evaluate(evaluator: Path, code: str, timeout: float):
    """Evaluation cascade: cheap check first, full evaluation only if it passes."""
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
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

# ---------------------------------------------------------------- 5. the async loop

async def main(args):
    pdir = Path(args.problem)
    evaluator = (pdir / "evaluate.py").resolve()
    problem_md = (pdir / "problem.md").read_text() if (pdir / "problem.md").exists() else ""
    init_code = (pdir / "initial.py").read_text()

    llm = MockLLM() if args.mock else LLM()
    db = Database(n_islands=args.islands)
    out_dir = pdir / "runs" / time.strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True)

    m = await evaluate(evaluator, init_code, args.timeout)
    if m is None:
        sys.exit("Initial program fails evaluation; fix it first.")
    for i in range(args.islands):                 # seed every island
        db.add(Program(len(db.all), init_code, m["score"], m, None, i, 0))
    print(f"initial score {m['score']:.4f}")

    stats = {"done": 0, "bad_diff": 0, "dup": 0, "failed": 0, "improved": 0}
    added = 0
    sem = asyncio.Semaphore(args.workers)
    lock = asyncio.Lock()

    async def one_step(step):
        nonlocal added
        async with sem:
            island = step % args.islands
            parent, insp = db.sample(island)
            try:
                resp = await llm.propose(build_prompt(problem_md, parent, insp))
            except Exception as e:
                print(f"  llm error: {e}")
                stats["failed"] += 1
                return
            child = apply_diffs(parent.code, resp)
            if child is None:
                stats["bad_diff"] += 1
                return
            if child in db.seen_code:            # cache: skip duplicates
                stats["dup"] += 1
                return
            metrics = await evaluate(evaluator, child, args.timeout)
            async with lock:
                stats["done"] += 1
                if metrics is None:
                    stats["failed"] += 1
                    db.seen_code.add(child)
                    return
                best_before = db.best().score
                p = Program(len(db.all), child, metrics["score"], metrics,
                            parent.id, island, parent.generation + 1)
                db.add(p)
                added += 1
                if p.score > best_before:
                    stats["improved"] += 1
                    print(f"[step {step}] new best {p.score:.4f} "
                          f"(gen {p.generation}, island {island})")
                    (out_dir / "best.py").write_text(p.code)
                if added % args.migrate_every == 0:
                    db.migrate()

    await asyncio.gather(*(one_step(s) for s in range(args.iterations)))

    best = db.best()
    (out_dir / "best.py").write_text(best.code)
    with open(out_dir / "history.jsonl", "w") as f:
        for p in db.all:
            f.write(json.dumps({k: v for k, v in asdict(p).items() if k != "code"}) + "\n")
    print(f"\nbest score {best.score:.4f}  stats {stats}\nsaved to {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("problem")
    ap.add_argument("--iterations", type=int, default=100)
    ap.add_argument("--workers", type=int, default=4, help="concurrent LLM+eval jobs")
    ap.add_argument("--islands", type=int, default=4)
    ap.add_argument("--migrate-every", type=int, default=20)
    ap.add_argument("--timeout", type=float, default=60, help="seconds per evaluation")
    ap.add_argument("--mock", action="store_true", help="no API; random numeric tweaks")
    ap.add_argument("--seed", type=int, default=None)
    a = ap.parse_args()
    if a.seed is not None:
        random.seed(a.seed)
    asyncio.run(main(a))
