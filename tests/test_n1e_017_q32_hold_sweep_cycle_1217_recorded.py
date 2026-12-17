"""Quest 32 on n1-e life-017 (2026-12-17 16:26:25-16:26:44): the hold, two sweep steps and the retake.

n1-e life-017 (Zombie Magic-Eater Lv36, HP 674/674, build bot-708463167, which has the Quest 31 change
ad3c49d4ee) was stopped with ``loop-detected`` on the quest floor [0,25,32].  Five times:
``quest-strategy:hold`` on the stair [19,4] for about 100 boards with nothing in view, then
``quest-strategy:placement-sweep`` '4' '4' to [19,2], where a 馬 (race 956, Lv5) and a 黒豹 (race 198,
Lv10), awake in the north room 17 rows away, came into view; ``quest-strategy:retake-hold`` '6' '6'
back to the stair.  The 3-turn prediction read 0 on [19,2]: the verdict
(policy_quest ``_quest_strategy_may_leave_hold``) denies leaving for any awake, not fleeing, moving
hostile in view, whatever it threatens, and the kept verdict (quest_sweep_target ``hold_kept``) kept
the player at the hold until the two were not shown for UNSEEN_GAME_TURNS.  QUEST_32 has no
``post_wave_light_steps``, so the post-wave phase of the Quest 31 change never begins on its floor.

Recorded: tests/fixtures/n1e-017-q32-hold-sweep-cycle-1217
(tests/extract_n1e_017_q32_hold_sweep_cycle_1217_fixture.py): the capture's 119 boards (the last two
cycles) and their decisions.

DECLARED CONSTRUCTED: the capture holds no restorable policy.  A fresh production policy (the quest's
knowledge and approved plan) is given the opening hold's 30 quiet turns as counted (the record holds
long after them); the boards are the recorded ones, in their order.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.quest_knowledge import load_quest_knowledge
from hengbot.quest_strategies import load_quest_strategies

ROOT = Path(__file__).resolve().parents[1]
EDIT = Path("C:/hengband/lib/edit")
FIXTURE = ROOT / "tests" / "fixtures" / "n1e-017-q32-hold-sweep-cycle-1217" / "stop.json.xz"
QUEST = 32
RETAKE = "quest-strategy:retake-hold"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
EXIT_CELL = [19, 2]


class Deciding:
    """DECLARED CONSTRUCTED: a fresh policy past the opening hold (module docstring)."""

    monraces = None

    def __init__(self):
        if Deciding.monraces is None:
            Deciding.monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        self.policy = HengbotPolicy(
            quest_knowledge={QUEST: load_quest_knowledge(EDIT / "quests")[QUEST]},
            quest_strategies={QUEST: load_quest_strategies(ROOT / "strategy/quests")[QUEST]},
            monrace_knowledge=Deciding.monraces,
        )

    def decide(self, raw):
        snapshot = parse_snapshot(copy.deepcopy(raw), Deciding.monraces)
        self.policy.prime(snapshot)
        # The capture has no knowledge rows (the ~f skill list): an empty cache, as n1b-421's test.
        self.policy._skill_exp_cache = (0, 0, snapshot.player.level, self.policy._town_visit_epoch)
        self.policy._quest_strategy_initial_hold_turns.setdefault(QUEST, 30)
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return snapshot, key, self.policy.last_reason


def in_view(raw) -> list:
    return [monster for monster in raw["visible_monsters"] if not monster.get("friendly")]


class _Quest(unittest.TestCase):
    def setUp(self):
        if not (EDIT / "quests").is_dir():
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_the_record_retakes_the_hold_from_the_exit_cell_on_the_two_animals(self):
        boards = {raw["turn"]: raw for raw in CASE["boards"]}
        retakes = [row for row in CASE["recorded"] if row["reason"] == RETAKE and row["position"] == EXIT_CELL]
        self.assertEqual(len(retakes), 2)
        for row in retakes:
            self.assertEqual(sorted(monster["race_id"] for monster in in_view(boards[row["turn"]])), [198, 956])
            self.assertEqual(row["hp"], 674)


class TheCycleTest(_Quest):

    def test_the_second_sight_of_the_animals_that_did_not_come_is_no_retake(self):
        deciding = Deciding()
        rows = [deciding.decide(raw) for raw in CASE["boards"]]
        at_exit = [(snapshot.turn, key, reason) for snapshot, key, reason in rows
                   if [snapshot.player.position.y, snapshot.player.position.x] == EXIT_CELL
                   and snapshot.visible_monsters]
        self.assertEqual(len(at_exit), 2, at_exit)
        # The first sight: the hold is retaken for them (they may come).
        self.assertEqual(at_exit[0][2], RETAKE, at_exit[0])
        # They did not come while the hold waited: the second sight is no retake.
        self.assertNotEqual(at_exit[1][2], RETAKE, at_exit[1])


if __name__ == "__main__":
    unittest.main()
