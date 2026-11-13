"""SkyRL-Gym environment: fix the bug in one program, in a few turns.

Needs the optional group (`uv sync --group gym`). Nothing else in the repo imports it.

An episode: the solver replies with SEARCH/REPLACE edits. Each reply that applies is
compiled and run on the VISIBLE seed's workloads and the solver is told what went wrong.
When that check passes, or the turns run out, the program is judged once on the HIDDEN
seeds, and that verdict is the whole reward: 1.0 or 0.0. Feedback is text and changes
what the solver does next; the reward never reaches the solver as text.

To train with it, register it inside the trainer's entrypoint (see SkyRL's new-environment
tutorial) and point the trainer at rows.jsonl from gym.build, converted to parquet:

    from gym.env import register_env; register_env()
"""
from pathlib import Path
from typing import Any

from skyrl_gym.envs.base_text_env import BaseTextEnv, BaseTextEnvStepOutput

from evolve import apply_diffs
from gym import family as families
from gym.tasks import ENV_ID, MAX_TURNS
from gym.validate import HIDDEN_SEEDS, VISIBLE_SEED

FAMILIES = Path(__file__).resolve().parent.parent / "examples"

NO_EDIT = ("No edit was applied. Reply with SEARCH/REPLACE edits whose SEARCH text matches "
           "the current program exactly and stays between the EVOLVE-BLOCK markers.")


class RustFixEnv(BaseTextEnv):
    def __init__(self, env_config: Any = None, extras: dict | None = None):
        super().__init__()
        extras = extras or {}
        info = extras["extra_info"]
        root = getattr(env_config, "families", None) or FAMILIES
        self.family = families.load(Path(root) / info["family"])
        self.task_id = extras["reward_spec"]["ground_truth"]
        self.source = info["source"]                 # the program as it stands now
        self.max_turns = int(extras.get("max_turns", info.get("max_turns", MAX_TURNS)))
        self.applied = 0                             # replies whose edits applied

    def step(self, action: str) -> BaseTextEnvStepOutput:
        self.turns += 1
        edited = apply_diffs(self.source, action)    # refuses edits outside the block
        shown = None
        if edited is not None:
            self.source, self.applied = edited, self.applied + 1
            shown = self.family.check(self.source, (VISIBLE_SEED,))
        looks_fixed = bool(shown and shown["passed"])

        if looks_fixed or self.turns >= self.max_turns:
            verdict = self.family.check(self.source, HIDDEN_SEEDS)
            return BaseTextEnvStepOutput(
                observations=[], reward=1.0 if verdict["passed"] else 0.0, done=True,
                metadata={"task": self.task_id, "looked_fixed": looks_fixed,
                          "passed": verdict["passed"]})

        feedback = NO_EDIT if shown is None else "The program is still wrong. " + shown["reason"]
        left = self.max_turns - self.turns
        feedback += f"\n{left} {'reply' if left == 1 else 'replies'} left."
        return BaseTextEnvStepOutput(
            observations=[{"role": "user", "content": feedback}], reward=0.0, done=False,
            metadata={"task": self.task_id, "stage": shown["stage"] if shown else "no_edit"})

    def get_metrics(self) -> dict:
        return {"turns": self.turns, "edits_applied": self.applied}


def register_env() -> None:
    """Make the environment findable as `rust_fix`. Safe to call more than once."""
    from skyrl_gym.envs.registration import register, registry
    if ENV_ID not in registry:
        register(id=ENV_ID, entry_point="gym.env:RustFixEnv")
