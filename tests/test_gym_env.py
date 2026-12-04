"""The SkyRL-Gym environment: feedback is text from one seed, the reward is one number
from others. Needs the optional group (uv sync --group gym) and cargo."""
from pathlib import Path

import pytest

skyrl_gym = pytest.importorskip("skyrl_gym", reason="needs the gym dependency group")

from evolve import _split_block                                  # noqa: E402
from gym import family as families                               # noqa: E402
from gym.env import NO_EDIT, RustFixEnv, register_env            # noqa: E402
from gym.mutate import mutants                                   # noqa: E402
from gym.tasks import ENV_ID, row, task                          # noqa: E402
from gym.validate import VALID, VISIBLE_SEED, Verdict            # noqa: E402
from test_feed_arbiter import fitted_to, needs_cargo             # noqa: E402

FEED = Path(__file__).resolve().parent.parent / "examples" / "feed_arbiter"
BUG, FIX = "if msg.sequence <= self.next {", "if msg.sequence < self.next {"


def edit(search, replace):
    return f"I see it.\n<<<<<<< SEARCH\n{search}\n=======\n{replace}\n>>>>>>> REPLACE"


def extras(max_turns=3):
    """What the trainer hands the environment: a dataset row without prompt and env_class."""
    family = families.load(FEED)
    bug = mutants(family.reference, ["relational"])[0]
    r = row(family, task(family, Verdict(bug, VALID, "", (), True)), max_turns)
    assert BUG in r["extra_info"]["source"]
    return {k: v for k, v in r.items() if k not in ("prompt", "env_class")}


@needs_cargo
def test_the_right_fix_ends_the_episode_with_reward_one():
    env = RustFixEnv(extras=extras())
    out = env.step(edit(BUG, FIX))
    assert (out["done"], out["reward"], out["observations"]) == (True, 1.0, [])
    assert out["metadata"]["looked_fixed"] and out["metadata"]["passed"]
    assert env.get_metrics() == {"turns": 1, "edits_applied": 1}


@needs_cargo
def test_a_wrong_edit_gets_the_failure_as_text_and_no_reward():
    env = RustFixEnv(extras=extras())
    out = env.step(edit(BUG, "if msg.sequence > self.next {"))
    assert (out["done"], out["reward"]) == (False, 0.0)
    said = out["observations"][0]
    assert said["role"] == "user" and "still wrong" in said["content"]
    assert "released" in said["content"] and "2 replies left" in said["content"]
    fixed = env.step(edit("if msg.sequence > self.next {", FIX))        # a second try
    assert (fixed["done"], fixed["reward"]) == (True, 1.0)


@needs_cargo
def test_a_compile_error_comes_back_as_text():
    env = RustFixEnv(extras=extras())
    out = env.step(edit("n += 1;", "n += 1u8;"))
    assert not out["done"] and "compile error" in out["observations"][0]["content"]


@needs_cargo
def test_replies_without_a_usable_edit_use_up_the_turns_and_earn_nothing():
    env = RustFixEnv(extras=extras(max_turns=3))
    talk = env.step("The comparison looks off to me.")
    assert not talk["done"] and talk["observations"][0]["content"].startswith(NO_EDIT)
    outside = env.step(edit("// Feed arbiter: merge two copies", "// hello"))   # above the block
    assert not outside["done"] and outside["metadata"]["stage"] == "no_edit"
    last = env.step(edit("no such line", "x"))
    assert (last["done"], last["reward"]) == (True, 0.0)
    assert not last["metadata"]["looked_fixed"] and env.get_metrics()["edits_applied"] == 0


@needs_cargo
def test_a_fix_fitted_to_the_feedback_workloads_earns_nothing():
    """The cheat passes the check the solver is shown. The reward comes from other seeds."""
    env = RustFixEnv(extras=extras())
    block = _split_block(env.source)[1].rstrip("\n")
    out = env.step(edit(block, fitted_to(VISIBLE_SEED).rstrip("\n")))
    assert out["done"] and out["metadata"]["looked_fixed"]
    assert out["reward"] == 0.0 and not out["metadata"]["passed"]


@needs_cargo
def test_the_trainer_can_make_the_environment_by_name():
    register_env()
    register_env()                                               # twice is harmless
    env = skyrl_gym.make(ENV_ID, env_config=None, extras=extras())
    first, info = env.init([{"role": "user", "content": "the prompt"}])
    assert first == [{"role": "user", "content": "the prompt"}] and info == {}
    assert env.step(edit(BUG, FIX))["reward"] == 1.0
