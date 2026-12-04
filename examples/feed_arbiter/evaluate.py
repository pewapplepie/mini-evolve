"""Score = how fast a Rust feed arbiter releases messages, in millions of messages per
second (geometric mean over the timed workloads), or 0 if anything it releases is wrong.

The candidate is one Rust source file. It is compiled into a small driver
(crate/src/main.rs) and run as its own process. The driver replays a workload and writes
down what the arbiter released; the judging happens here, against a reference computed
here, so the candidate cannot mark its own work.

What keeps the candidate honest:
  - it never sees a workload ahead of time: workloads are generated here, and the driver
    reads one in full from stdin before any candidate code runs
  - the driver crate forbids unsafe code, and a word scan rejects file, environment,
    process, network and thread access before anything is compiled
  - every timed pass is recorded and all passes must agree, so being right once and
    fast afterwards does not work
  - the result comes back in a file whose name the candidate cannot learn

This is still a subprocess, not a sandbox: see the Safety note in README.md.

check() is the same judging without the timing: right or wrong, on workloads picked by a
seed. Bug-fix tasks and RL rewards use it, where a speed score would only add noise."""
import fcntl, math, os, random, re, shutil, struct, subprocess, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
N = 50_000                          # distinct sequences per workload
# Timing: each workload is launched LAUNCHES times as a fresh process, each launch replays
# it PASSES times, and the fastest pass of all counts. Noise only ever adds time, so the
# minimum is the estimate least affected by it. Two kinds showed up in practice:
#   - early passes are slow (cold caches, allocator warm-up): hence many passes
#   - a whole launch can be slow: some programs ran the shuffled workload at one of two
#     speeds, 80% apart, fixed for the life of the process: hence several launches
PASSES = 12
LAUNCHES = 5
BUILD_TIMEOUT, RUN_TIMEOUT = 90, 30
FLOOR_NS = 0.3                      # per message; anything faster did not do the work
# check(): smaller workloads, replayed twice (the second replay is what catches a
# candidate that is right once), one launch each, no timing.
CHECK_N, CHECK_PASSES, CHECK_TIMEOUT = 4_000, 2, 10
RECORD = struct.Struct("<QQqIHBB")  # crate/src/types.rs Message, 32 bytes
LOCK = Path(tempfile.gettempdir()) / "mini-evolve-feed-arbiter.lock"

# ---------------------------------------------------------------- source scan

FORBIDDEN_WORDS = (
    "unsafe extern fs env option_env process io net os ffi thread "
    "include include_str include_bytes macro_rules asm global_asm").split()
FORBIDDEN_RE = re.compile(
    r"\b(" + "|".join(FORBIDDEN_WORDS) + r")\b"   # whole words: process_message is fine
    r"|#\s*!"                                     # crate-level attributes
    r"|#\s*\[\s*(path|link|no_mangle|export_name)\b")
COMMENT_RE = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def forbidden(source: str):
    """The first forbidden word or attribute outside comments, or None."""
    m = FORBIDDEN_RE.search(COMMENT_RE.sub(" ", source))
    return m.group().strip() if m else None

# ---------------------------------------------------------------- workloads
# Each generator returns the arrival order as a list of sequence numbers. Duplicates
# are identical copies, as on a real A/B feed.

def _shuffled(rng, n):
    """Every message once and 10% of them twice, in random order."""
    seqs = list(range(1, n + 1)) + rng.choices(range(1, n + 1), k=n // 10)
    rng.shuffle(seqs)
    return seqs


def _two_feeds(window):
    """Every message twice, each copy delayed by up to `window` positions."""
    def generate(rng, n):
        keyed = [(seq + rng.randrange(window), seq) for seq in range(1, n + 1) for _ in "AB"]
        keyed.sort(key=lambda pair: pair[0])
        return [seq for _, seq in keyed]
    return generate


def _gap(rng, n):
    """One message never arrives, so everything after it must stay held."""
    return [seq for seq in _two_feeds(64)(rng, n) if seq != n // 2]


# (name, generator, seed, counts towards the score)
WORKLOADS = [
    ("shuffled", _shuffled, 11, True),
    ("feeds_tight", _two_feeds(8), 12, True),
    ("feeds_loose", _two_feeds(512), 13, True),
    ("gap", _gap, 14, False),       # checked, not timed: almost nothing is released
]


def _records(rng, n):
    """The encoded message for each sequence 1..n (index 0 is unused)."""
    return [b""] + [
        RECORD.pack(seq, 1_000_000_000 + seq * 1000, rng.randrange(10**10, 10**11),
                    rng.randrange(1, 10_001), rng.randrange(200), rng.choice(b"AXEP"),
                    rng.randrange(2))
        for seq in range(1, n + 1)]

# ---------------------------------------------------------------- reference + judging

def _expected(seqs, n):
    """What a correct arbiter does: (messages released by each call, last one released)."""
    arrived = bytearray(n + 2)
    nxt, counts = 1, []
    for seq in seqs:
        arrived[seq] = 1
        first = nxt
        while arrived[nxt]:
            nxt += 1
        counts.append(nxt - first)
    return counts, nxt - 1


def _judge(data, seqs, records, n, want_passes=PASSES):
    """Compare the driver's result file with the reference.
    Returns (ok, reason, fastest pass in nanoseconds per message)."""
    if len(data) < 32:
        return False, "no result", 0.0
    calls, released, passes, passes_agree = struct.unpack_from("<4Q", data)
    body = 32 + 8 * passes
    if passes != want_passes or calls != len(seqs) or \
            len(data) != body + 4 * calls + RECORD.size * released:
        return False, "malformed result", 0.0

    want, last = _expected(seqs, n)
    got = struct.unpack_from(f"<{calls}I", data, body)
    for call, (g, w) in enumerate(zip(got, want, strict=True)):
        if g != w:
            return False, (f"call {call} (sequence {seqs[call]}) released {g} messages, "
                           f"expected {w}"), 0.0
    if data[body + 4 * calls:] != b"".join(records[1:last + 1]):
        return False, "released messages differ from the ones that arrived", 0.0
    if not passes_agree:
        return False, "passes differ: later replays did not release what the first did", 0.0
    return True, "ok", min(struct.unpack_from(f"<{passes}Q", data, 32)) / calls

# ---------------------------------------------------------------- build + run

def _build(source, work):
    """Compile the candidate into the driver. Returns (worker path, None) or (None, why)."""
    crate = work / "crate"
    shutil.copytree(HERE / "crate", crate, ignore=shutil.ignore_patterns("target", "solution.rs"))
    (crate / "src" / "solution.rs").write_text(source)
    proc = subprocess.run(
        ["cargo", "build", "--release", "--offline", "--quiet", "--message-format=short"],
        cwd=crate, env={**os.environ, "CARGO_TARGET_DIR": str(work / "target")},
        capture_output=True, text=True, timeout=BUILD_TIMEOUT)
    if proc.returncode != 0:
        errors = [line for line in proc.stderr.splitlines() if "error" in line][:5]
        return None, ("compile error: " + " | ".join(errors))[:600]
    return work / "target" / "release" / "worker", None


def _run(worker, seqs, records, n, passes=PASSES, timed=True):
    """Replay one workload through the candidate's process; returns the result file.
    Timed runs go one at a time across workers; untimed ones do not wait for each other."""
    workload = struct.pack("<QQ", n, passes) + b"".join(records[seq] for seq in seqs)
    fd, result = tempfile.mkstemp(suffix=".bin")
    os.close(fd)

    def launch(timeout):
        subprocess.run([str(worker), result], input=workload, check=True, timeout=timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if timed:
            with open(LOCK, "w") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                launch(RUN_TIMEOUT)
        else:
            launch(CHECK_TIMEOUT)
        return Path(result).read_bytes()
    finally:
        os.unlink(result)


def evaluate(path):
    source = Path(path).read_text()
    tasks = {name: 0.0 for name, *_ in WORKLOADS}
    failed = {"score": 0.0, "valid": False, "tasks": tasks}

    word = forbidden(source)
    if word:
        return {**failed, "reason": f"forbidden in candidate code: {word}"}

    with tempfile.TemporaryDirectory() as tmp:
        try:
            worker, why = _build(source, Path(tmp))
        except subprocess.TimeoutExpired:
            worker, why = None, "build timed out"
        if worker is None:
            return {**failed, "reason": why}

        ns, problems = {}, []
        for name, generate, seed, _timed in WORKLOADS:
            rng = random.Random(seed)
            records, seqs = _records(rng, N), generate(rng, N)
            per_message = math.inf
            for _ in range(LAUNCHES):               # every launch is judged, not just timed
                try:
                    ok, why, ns_launch = _judge(_run(worker, seqs, records, N), seqs, records, N)
                except (subprocess.SubprocessError, OSError):
                    ok, why, ns_launch = False, "crashed or timed out", 0.0
                if not ok:
                    break
                per_message = min(per_message, ns_launch)
            if ok and per_message < FLOOR_NS:
                ok, why = False, f"{per_message:.3f} ns per message is not possible"
            if ok:
                tasks[name], ns[name] = 1.0, round(per_message, 2)
            else:
                problems.append(f"{name}: {why}")

    if problems:
        return {**failed, "reason": "; ".join(problems)[:600]}
    speeds = [1000 / ns[name] for name, _, _, timed in WORKLOADS if timed]
    score = math.exp(sum(math.log(s) for s in speeds) / len(speeds))
    return {"score": round(score, 3), "valid": True, "reason": "ok",
            "ns_per_message": ns, "tasks": tasks}

# ---------------------------------------------------------------- correctness only

def check_workloads(seed, n=CHECK_N):
    """The workloads check() uses for one seed: [(name, arrival order, records)].
    Different seeds give different arrival orders and different message contents."""
    out = []
    for i, (name, generate, _seed, _timed) in enumerate(WORKLOADS):
        rng = random.Random(7919 * seed + i)
        records = _records(rng, n)
        out.append((name, generate(rng, n), records))
    return out


def check(path, seeds=(0,), n=CHECK_N):
    """Is the candidate right? No score: {"passed", "stage", "reason", "tasks"}.

    `stage` says how far it got: "scan" (forbidden word), "build" (did not compile),
    "run" (wrong output, crash or timeout) or "ok". `tasks` maps each workload to 1.0 if
    it was right for every seed. `reason` names the first failure of each workload, in
    the words evaluate() uses.

    Show a solver the result for one seed and decide with others it never sees: a
    candidate fitted to the workloads it was shown does not pass different ones."""
    source = Path(path).read_text()
    tasks = {name: 0.0 for name, *_ in WORKLOADS}

    def verdict(stage, reason):
        return {"passed": stage == "ok", "stage": stage, "reason": reason[:600], "tasks": tasks}

    word = forbidden(source)
    if word:
        return verdict("scan", f"forbidden in candidate code: {word}")
    with tempfile.TemporaryDirectory() as tmp:
        try:
            worker, why = _build(source, Path(tmp))
        except subprocess.TimeoutExpired:
            worker, why = None, "build timed out"
        if worker is None:
            return verdict("build", why)

        problems = {}                               # workload -> its first failure
        for seed in seeds:
            for name, seqs, records in check_workloads(seed, n):
                if name in problems:
                    continue
                try:
                    data = _run(worker, seqs, records, n, CHECK_PASSES, timed=False)
                    ok, why, _ = _judge(data, seqs, records, n, CHECK_PASSES)
                except subprocess.TimeoutExpired:
                    # A loop that never ends will not end on the next workload either.
                    problems[name] = "timed out"
                    return verdict("run", "; ".join(f"{k}: {v}" for k, v in problems.items()))
                except (subprocess.SubprocessError, OSError):
                    ok, why = False, "crashed"
                if not ok:
                    problems[name] = why
    for name in tasks:
        tasks[name] = 0.0 if name in problems else 1.0
    if problems:
        return verdict("run", "; ".join(f"{k}: {v}" for k, v in problems.items()))
    return verdict("ok", "ok")
