"""Score = sum of radii of N=26 non-overlapping circles in the unit square.
Invalid packings score 0. (AlphaEvolve reported ~2.635 on this problem.)

The candidate runs in its own interpreter and only hands back numbers, so it
cannot monkeypatch anything the validator below relies on."""
import ast, json, math, os, subprocess, sys, tempfile

N, TOL = 26, 1e-9
CANDIDATE_TIMEOUT = 50   # keep below evolve.py's --timeout

LOADER = r"""
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("cand", sys.argv[1])
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
centers, radii = mod.construct_packing()
data = {"centers": [[float(x), float(y)] for x, y in centers],
        "radii": [float(r) for r in radii]}
with open(sys.argv[2], "w") as f:
    json.dump(data, f)
"""


def _load(path):
    fd, out = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        subprocess.run([sys.executable, "-I", "-c", LOADER, path, out],
                       check=True, timeout=CANDIDATE_TIMEOUT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with open(out) as f:
            data = json.load(f)
    finally:
        os.unlink(out)
    return [tuple(c) for c in data["centers"]], data["radii"]


def _valid(centers, radii):
    if len(centers) != N or len(radii) != N:
        return False, "wrong count"
    if not all(math.isfinite(v) for c in centers for v in c) or \
            not all(math.isfinite(r) for r in radii):
        return False, "non-finite value"
    for (x, y), r in zip(centers, radii, strict=True):
        if r <= 0 or x - r < -TOL or x + r > 1 + TOL or y - r < -TOL or y + r > 1 + TOL:
            return False, "outside square"
    for i in range(N):
        for j in range(i + 1, N):
            (x1, y1), (x2, y2) = centers[i], centers[j]
            if math.hypot(x1 - x2, y1 - y2) < radii[i] + radii[j] - TOL:
                return False, "overlap"
    return True, "ok"


def quick_check(path):
    """Cascade stage 1: is it valid Python that defines construct_packing?
    Static on purpose. Stage 1 has a short time limit, so running the candidate
    here would cap every program at that limit and run it twice."""
    try:
        with open(path) as f:
            tree = ast.parse(f.read())
    except SyntaxError:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "construct_packing":
            return True
        if isinstance(node, ast.Name) and node.id == "construct_packing" \
                and isinstance(node.ctx, ast.Store):
            return True
    return False


def evaluate(path):
    centers, radii = _load(path)
    ok, reason = _valid(centers, radii)
    return {"score": sum(radii) if ok else 0.0, "valid": ok, "reason": reason}
