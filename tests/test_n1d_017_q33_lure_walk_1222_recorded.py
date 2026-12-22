"""Quest 33 on n1-d life-017 (2026-12-22 11:40): the assault's walk and the lure stepped back and forth.

n1-d life-017 (Magic-Eater Lv47, HP 998/998) stopped with ``loop-detected`` on the quest floor
[0,45,33] at (25,69) with nothing in view; on resume it stopped again within seconds.  Of the last
121 decisions 110 were the lure's walk (``quest-strategy:summoned-lure-walk``).  What was left on the
map: the six clones of Freesia (race 57, level 2, BASH_DOOR, ANIMAL: the map's ``f``) in their room
[25..26,75..78] behind the locked doors (LOCKED_DOOR_7) at [25..26,74], the lure's group read as never
coming, so closed on to the door cell; and Fasolt the Giant (index 17, race 506, EVIL, not one of the
plan's ``tracked_races``) far north at (5,70).

Telepathy shows Fasolt from [25,69] (20 away, MAX_PLAYER_SIGHT) and not from [25,68] (21 away).  From
[25,69] the mixed assault (owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」) stepped west for
him; on [25,68] its goal had no cell (``remain_seen`` keeps the tracked races only), so it was dropped,
and the lure stepped east again toward the cats' door, '4' and '6' in turn, and the livelock's teleport
put the player back in the west, from where the lure walked the same 40 steps east.

Now the assault's walk keeps the cell a board last showed its goal on for any race
(``mixed_assault_goal_seen``) and walks on for Fasolt.

Recorded: tests/fixtures/n1d-017-q33-lure-walk-1222 (tests/extract_n1d_017_q33_lure_walk_1222_fixture.py):
the stop capture's 75 boards, its 121 decisions, the shown device lists and the Quest 33 navigator
summary of its checkpoint.

DECLARED CONSTRUCTED: a fresh production policy (tests.support.recorded ``_policy``) is given the
capture's device lists and its navigator restored from the checkpoint's summary (11:40:09, a few
boards after the first board, as in tests/test_n1e_021_q33_walled_firing_1220_recorded ``_restore``).
No other value is hand-given.  The replay is open-loop: each board is the recorded one whatever key
was chosen on the board before.  The revert-proof puts the old goal reading back by wrapping
``_goal_entry`` (``remain_seen`` only).
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import quest_mixed_assault
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.quest_plan_base import _navigator
from tests.support.recorded import EDIT, _policy
from tests.test_n1e_021_q33_walled_firing_1220_recorded import _restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-017-q33-lure-walk-1222" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
QUEST = 33
FREESIA = 57
FASOLT = 506
FASOLT_INDEX = 17
LURE = "quest-strategy:summoned-lure-walk"
ASSAULT = quest_mixed_assault.WALK_REASON
DIRECTORIES = []


def _old_goal_entry(navigator):
    """The goal's cell before the fix: the detections' record of the tracked races only."""
    entry = navigator.remain_seen.get(navigator.mixed_assault_goal)
    return None if entry is None else (entry[0], tuple(entry[1]))


def _decide_all(*, old=False):
    """(cell, reason, key, goal) of each recorded board through the public choose_key."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    answers = []
    with mock.patch.object(quest_mixed_assault, "_goal_entry",
                           _old_goal_entry if old else quest_mixed_assault._goal_entry):
        for index, raw in enumerate(CASE["boards"]):
            snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
            if index == 0:
                policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
            snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
            navigator = _navigator(policy, snapshot, QUEST)
            if index == 0:
                _restore(navigator, CASE["navigator"])
                policy._me_device_lists = {kind: (entry[0], entry[1])
                                           for kind, entry in CASE["me_device_lists"].items()}
            key = str(policy.choose_key(snapshot))
            policy.confirm_key_posted(key)
            cell = (snapshot.player.position.y, snapshot.player.position.x)
            answers.append((cell, policy.last_reason, key, navigator.mixed_assault_goal))
    return answers


def tearDownModule():
    for directory in DIRECTORIES:
        directory.cleanup()


def _shown(raw):
    return {(monster["index"], monster["race_id"]): (monster["y"], monster["x"])
            for monster in (*raw["visible_monsters"], *raw["detected_monsters"])}


class TheRecord(unittest.TestCase):
    def test_the_cats_locked_in_and_fasolt_at_the_edge_of_telepathy(self):
        self.assertEqual(CASE["navigator"]["summon_state"], "luring")
        self.assertEqual({entry[0] for entry in CASE["navigator"]["summon_group"].values()}, {FREESIA})
        self.assertTrue(CASE["navigator"]["mixed_assault"])
        last = CASE["boards"][-4:]   # on (25,69), (25,68), (25,69), (25,68)
        self.assertEqual(_shown(last[0]).get((FASOLT_INDEX, FASOLT)), (5, 70))
        self.assertNotIn((FASOLT_INDEX, FASOLT), _shown(last[1]))
        reasons = [row["reason"] for row in CASE["decisions"]]
        self.assertGreater(reasons.count(LURE), 100)

    def test_the_replay_is_the_record(self):
        recorded = {row["turn"]: (row["reason"], row["key"]) for row in CASE["decisions"]}
        answers = _decide_all(old=True)
        for raw, (_cell, reason, key, _goal) in zip(CASE["boards"][:-1], answers):
            if raw["turn"] in recorded and recorded[raw["turn"]][0] != "livelock:teleport-explore":
                self.assertEqual((reason, key), recorded[raw["turn"]], raw["turn"])


class TheAssaultKeepsItsGoal(unittest.TestCase):
    def test_on_the_cell_fasolt_is_not_shown_from_the_walk_goes_on(self):
        answers = _decide_all()[-4:]   # the boards on (25,69), (25,68), (25,69), (25,68)
        self.assertEqual([cell for cell, *_rest in answers], [(25, 69), (25, 68), (25, 69), (25, 68)])
        for _cell, reason, key, goal in answers:
            self.assertEqual(reason, ASSAULT)
            self.assertNotEqual(key, "6")   # never back east toward the cats' door
            self.assertEqual(goal, FASOLT_INDEX)

    def test_reverted_the_lure_steps_back_east(self):
        answers = _decide_all(old=True)[-4:]
        self.assertEqual([(reason, key) for _cell, reason, key, _goal in answers[:3]],
                         [(ASSAULT, "4"), (LURE, "6"), (ASSAULT, "4")])
        self.assertEqual(answers[-1][1], "livelock:exhausted")


if __name__ == "__main__":
    unittest.main()
