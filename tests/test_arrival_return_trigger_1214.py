"""The town return's cause on the 50F+ arrival lines (supervisor 2026-12-14).

n1-d life-009 (2026-12-12/13) entered 642 of 1252 floors by Word of Recall, ending floors on
``return:wait-recall`` 437 and ``deep-t1:recall-wait`` 171 times, and the rotated decision log lost
each return's cause.  A floor left by Recall now carries ``rt`` (the return latch's trigger as
it rose, the free pack slots, the *Destruction* uses, the turn) and ``rd`` (the decision that
read the Recall).  Record only: driven through life_records ``observe`` as cli does.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import arrival_record, life_records
from hengbot.model import InventoryItem, PlayerState, Position, Snapshot
from hengbot.town_pack_budget import PACK_CAPACITY


def board(*, depth=0, turn=1000, recalling=False, items=0):
    in_town = depth == 0
    player = PlayerState(position=Position(5, 5), hp=500, max_hp=500, mp=0, max_mp=0,
                         level=40, speed=110, recalling=recalling)
    inventory = [InventoryItem(slot=chr(ord("a") + index), name=f"thing {index}", count=1,
                               tval=70, sval=index, aware=True, known=True)
                 for index in range(items)]
    return Snapshot(player=player, grids={}, visible_monsters=[], detected_monsters=[],
                    turn=turn, floor_key=(0 if in_town else 1, depth, 0), town_flag=in_town,
                    messages=(), inventory=inventory, equipment=[], equipment_observed=True)


def recorded_policy(directory, uses=7):
    policy = SimpleNamespace(last_reason=None, _returning_to_town=False,
                             _last_return_trigger=None)
    policy._total_destruction_uses = lambda snapshot: uses
    policy._life_summary_path = Path(directory) / life_records.SUMMARY_FILE
    return policy


def lines(directory):
    path = Path(directory) / arrival_record.FILE
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


class ReturnTriggerTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.policy = recorded_policy(self.scratch.name)

    def observe(self, snapshot, reason="explore", latch=None, trigger=None):
        """One decision: the policy's latch/trigger as the decision left them, then the record."""
        if latch is not None:
            self.policy._returning_to_town = latch
        if trigger is not None:
            self.policy._last_return_trigger = trigger
        life_records.observe(self.policy, snapshot, ";", reason, None, 0.0, 10_000)

    def test_a_floor_ended_by_a_return_names_its_trigger(self):
        self.observe(board(depth=85, turn=100, items=10))
        self.observe(board(depth=85, turn=110, items=12), reason="return:read-recall",
                     latch=True, trigger="speed-ring-hunt:floor-done")
        self.observe(board(depth=85, turn=120, items=11, recalling=True),
                     reason="return:wait-recall")
        self.observe(board(depth=85, turn=300, items=11, recalling=True),
                     reason="return:wait-recall")
        self.observe(board(turn=310), reason="town:arrive", latch=False)
        (line,) = lines(self.scratch.name)
        self.assertEqual((line["end"], line["lr"], line["lt"]), ("recall", "return:wait-recall", 300))
        self.assertEqual(line["rt"], {"tr": "speed-ring-hunt:floor-done", "t": 110,
                                      "fs": PACK_CAPACITY - 12, "du": 7})
        self.assertEqual(line["rd"], {"r": "return:read-recall", "t": 120,
                                      "fs": PACK_CAPACITY - 11, "du": 7})

    def test_a_floor_ended_by_stairs_has_none(self):
        self.observe(board(depth=85, turn=100))
        self.observe(board(depth=85, turn=110), reason="return:search-upstairs", latch=True,
                     trigger="pack-full")
        self.observe(board(depth=84, turn=120), reason="return:search-upstairs")
        (line,) = lines(self.scratch.name)
        self.assertEqual(line["end"], "stairs_up")
        self.assertNotIn("rt", line)
        self.assertNotIn("rd", line)
        # The same return goes on and ends the next floor by Recall: named, from an earlier floor.
        self.observe(board(depth=84, turn=130, recalling=True), reason="return:wait-recall")
        self.observe(board(turn=140), reason="town:arrive", latch=False)
        last = lines(self.scratch.name)[-1]
        self.assertEqual(last["rt"], {"tr": "pack-full", "t": 110, "fs": PACK_CAPACITY,
                                      "du": 7, "of": 1})
        self.assertEqual(last["rd"]["r"], "return:search-upstairs")
        self.assertNotIn("of", last["rd"])

    def test_a_stale_trigger_is_not_named_on_a_later_floor(self):
        # Dive 1: a return with its trigger, ended in town; the trigger outlives the latch.
        self.observe(board(depth=85, turn=100))
        self.observe(board(depth=85, turn=110), reason="return:read-recall", latch=True,
                     trigger="destruction-spent")
        self.observe(board(depth=85, turn=120, recalling=True), reason="return:wait-recall")
        self.observe(board(turn=130), reason="town:arrive", latch=False)
        self.assertEqual(self.policy._last_return_trigger, "destruction-spent")
        # Dive 2: a stairs floor, then a floor left by a Recall read outside the return latch.
        self.observe(board(turn=140, recalling=True), reason="town:wait-recall")
        self.observe(board(depth=86, turn=150))
        self.observe(board(depth=87, turn=160), reason="descend")
        self.observe(board(depth=87, turn=170), reason="stuck:deep-recall")
        self.observe(board(depth=87, turn=180, recalling=True), reason="deep-t1:recall-wait")
        self.observe(board(turn=190), reason="town:arrive")
        first, stairs, recall = lines(self.scratch.name)
        self.assertEqual(first["rt"]["tr"], "destruction-spent")
        self.assertNotIn("rt", stairs)
        self.assertNotIn("rd", stairs)
        self.assertEqual(recall["end"], "recall")
        self.assertNotIn("rt", recall)
        self.assertEqual(recall["rd"], {"r": "stuck:deep-recall", "t": 180, "fs": PACK_CAPACITY,
                                        "du": 7})

    def test_the_watch_survives_a_restart(self):
        self.observe(board(depth=85, turn=100))
        self.observe(board(depth=85, turn=110), reason="return:read-recall", latch=True,
                     trigger="healing-short")
        life_records.at_exit(self.policy, "deploy", 0.0)
        restored = recorded_policy(self.scratch.name)
        restored._returning_to_town, restored._last_return_trigger = True, "healing-short"
        life_records.restore(restored)
        self.policy = restored
        self.observe(board(depth=85, turn=120, recalling=True), reason="return:wait-recall")
        self.observe(board(turn=130), reason="town:arrive", latch=False)
        (line,) = lines(self.scratch.name)
        self.assertEqual(line["rt"]["t"], 110)
        self.assertEqual(line["rt"]["tr"], "healing-short")


if __name__ == "__main__":
    unittest.main()
