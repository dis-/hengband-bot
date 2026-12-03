"""Quest 33 on n1-a life-546 (2026-12-01 05:57-06:03): the steps after a disengage held for a breeder.

Supervisor 2026-12-03 (in-game decision, on the owner's 「Q33の報酬は非常に有用」): 「In a KILL_ALL quest,
a breeder (MULTIPLY) in the level is a hunt target from the moment it is known (seen or sensed), ahead of
any passive hold/wait: kill it while the count is small.」

The chain (Rogue Lv47, HP 1070, heavy crossbow with its bolts spent on the opening's shots):

 * Board 141 (turn 9761709): a 冥界イモムシの大群 (race 213, MULTIPLY) seen beside the summon's group; the
   chase of the summoner and its rest followed (``summoned-approach``, ``summoned-rest``).
 * Board 152 (turn 9761764, [26,19]): the steps after the disengage (quest_summon_answer ``after_key``)
   read the one worm on [29,14], five cells away and in view, as coming, and held for it
   (``quest-strategy:hold``) with no shot to take (no bolts).  The holds went on, there and later on
   [27,21], about 1,900 boards / 8,600 game turns, while the worms grew from one to more than fifty;
   at turn 9770750 the 100-attack window read ``breeder-breakthrough:recall`` and the quest failed
   (HP full throughout).

Now: the wait reads a breeder of a kill-all floor as coming to no cell (quest_wait_placement
``_Reader.comes``, breeder_quest ``hunted``) and the steps close on it first
(quest_summon_answer ``breeder_hunt_key``: ``quest-strategy:breeder-hunt``), toward the dry cells
beside it where the blow reaches it.

Recorded: tests/fixtures/n1a-546-q33-breeder-hunt-1203 (tests/extract_n1a_546_q33_breeder_hunt_1203_fixture.py):
the 03:38 town-arrival checkpoint (the state the 05:50 restart resumed) and the quest's boards 0-156, each
decided in order through the public choose_key.  Open loop: the boards are the recorded ones, so after a
step the next board does not show the player moved.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path
from unittest import mock

from hengbot import breeder_quest
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-q33-breeder-hunt-1203"
BOARDS = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
WORMS = 213
FIRST_HOLD = 152
HUNT = "quest-strategy:breeder-hunt"
HOLD = "quest-strategy:hold"
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}


def decide_through(last: int):
    """The policy after boards 0..last-1, and (snapshot, key, reason) of board ``last``."""
    deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    for index, raw in enumerate(BOARDS[:last + 1]):
        snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
        key = str(deciding.choose_key(snapshot))
        deciding.confirm_key_posted(key)
        if index == last:
            return deciding, snapshot, key, deciding.last_reason
    raise AssertionError(last)


class TheRecordedBoardTest(unittest.TestCase):

    def test_one_worm_in_view_and_no_bolts(self):
        raw = BOARDS[FIRST_HOLD]
        self.assertEqual(raw["turn"], 9761764)
        worms = [monster for monster in raw["visible_monsters"] if monster["race_id"] == WORMS]
        self.assertEqual([(monster["y"], monster["x"]) for monster in worms], [(29, 14)])
        self.assertEqual((raw["player"]["y"], raw["player"]["x"]), (26, 19))
        self.assertFalse(any(item["tval"] in (16, 17, 18) for item in raw["inventory"]))


class BreederHuntTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.policy, cls.snapshot, cls.key, cls.reason = decide_through(FIRST_HOLD)

    def test_the_worm_is_hunted_on_this_kill_all_floor(self):
        self.assertTrue(breeder_quest.hunted(self.policy, self.snapshot, WORMS))

    def test_the_steps_go_for_the_worm_instead_of_holding(self):
        self.assertEqual(self.reason, HUNT)
        dy, dx = STEPS[self.key[-1]]
        here = self.snapshot.player.position
        step = Position(here.y + dy, here.x + dx)
        worm = Position(29, 14)
        self.assertLess(step.distance_to(worm), here.distance_to(worm))

    def test_only_a_breeder_of_a_kill_all_floor_is_hunted(self):
        with mock.patch.object(breeder_quest, "_floor_response", lambda *args: breeder_quest.PURSUE):
            self.assertFalse(breeder_quest.hunted(self.policy, self.snapshot, WORMS))
        self.assertFalse(breeder_quest.hunted(self.policy, self.snapshot, 551))   # ログログ: no MULTIPLY


class WithoutTheHuntTest(unittest.TestCase):
    """The fix reverted (the worm not hunted): the recorded hold."""

    def test_the_hold_comes_back(self):
        with mock.patch.object(breeder_quest, "hunted", lambda *args: False):
            _policy, _snapshot, _key, reason = decide_through(FIRST_HOLD)
        self.assertEqual(reason, HOLD)


if __name__ == "__main__":
    unittest.main()
