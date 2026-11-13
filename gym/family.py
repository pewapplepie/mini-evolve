"""A task family: one specification, the referee that judges it, and a correct program."""
import importlib.util, os, tempfile
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from types import ModuleType

LANGUAGES = {".rs": "rust", ".py": "python"}


@dataclass(frozen=True)
class Family:
    name: str            # the folder's name, e.g. feed_arbiter
    variant: str         # which set of rules. One per family until spec variants exist:
                         # tasks that share a variant share one correct answer.
    root: Path
    reference: str       # a program that passes every check
    suffix: str
    problem: str         # the specification, as shown to a solver
    referee: ModuleType

    @property
    def lang(self) -> str:
        return LANGUAGES.get(self.suffix, self.suffix.lstrip("."))

    def check(self, source: str, seeds, n: int | None = None) -> dict:
        """The referee's verdict on a whole program, for the workloads of these seeds."""
        fd, path = tempfile.mkstemp(suffix=self.suffix)
        try:
            with os.fdopen(fd, "w") as f:
                f.write(source)
            extra = {} if n is None else {"n": n}
            return self.referee.check(path, seeds=tuple(seeds), **extra)
        finally:
            os.unlink(path)


@lru_cache(maxsize=None)
def _load(root: Path) -> Family:
    initial = sorted(root.glob("initial.*"))
    if len(initial) != 1:
        raise ValueError(f"{root} needs exactly one initial.* program, found {len(initial)}")
    spec = importlib.util.spec_from_file_location(f"gym_referee_{root.name}", root / "evaluate.py")
    referee = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(referee)
    if not hasattr(referee, "check"):
        raise ValueError(f"{root / 'evaluate.py'} has no check(): a family needs a "
                         "correctness-only entry point, see gym/__init__.py")
    problem = root / "problem.md"
    return Family(name=root.name, variant="base", root=root,
                  reference=initial[0].read_text(), suffix=initial[0].suffix,
                  problem=problem.read_text() if problem.exists() else "", referee=referee)


def load(root) -> Family:
    return _load(Path(root).resolve())
