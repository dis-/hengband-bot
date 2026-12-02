"""n1-c life-228 wore +12 with six Rings of Speed owned (2026-12-03 02:49, 90F band).

Recorded: the town-arrival checkpoint of the 02:49 visit and journal rows 0-1
(tests/extract_n1c_228_speed_ring_1203_fixture.py), through the public choose_key.  Row 0
runs the equipment optimizer on the 170-item catalog (past the incremental threshold: the
single-slot closure).

The Zombie Magic-Eater (Lv50, permanent +12: スピードの指輪 (+10) and ★ワーウィンドル (+2))
wore the 秩序の指輪 for confusion and chaos, while the Home held six more Rings of Speed
(+9, +9, +9, +8, +5, +3).  The 91F +25 was out of reach (+21 at most) and the band read
``no-set`` for the whole life, so the speed completions built nothing; and a Ring of Speed in
place of the 秩序の指輪 loses two depth abilities that the Home holds only in two further
slots (confusion: 耐性のアミュレット; chaos: ★北極の聖獣ムックの毛皮のクローク).  The recorded
row 0 kept the worn set (shop:approach).

Since 2026-12-03 (supervisor) an out-of-reach speed gate completes the fastest sets the swaps
make, and a lost depth ability is put back by two swaps when no one swap holds them all: row 0
chooses the +21 set at the 90F band and starts its equipment transaction (travel to the Home).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from support.town_arrival_fixture import load
from hengbot.equipment_optimizer import ABILITY_FLAG
from hengbot.warrior_defense_evaluator import TR_SPEED
from hengbot.warrior_loadout_search import SpeedGate

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-228-speed-ring-1203"
ORDER_RING = "秩序の指輪"
SPEED_RING = "スピードの指輪"
AMULET = "耐性のアミュレット"
MOOK = "★北極の聖獣ムックの毛皮のクローク"


class N1c228SpeedRing1203RecordedTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.policy, self.recorded, self.steps = load(FIXTURE, Path(scratch.name))

    def test_the_arrival_starts_the_swap_to_the_faster_set(self):
        board = self.steps[0][1]()
        self.assertEqual(self.recorded[0]["reason"], "shop:approach")
        worn = {item.slot: item.name for item in board.equipment}
        self.assertTrue(any(name.startswith(ORDER_RING) for name in worn.values()), worn)
        key = self.policy.choose_key(board)
        reason = self.policy.last_reason
        self.assertTrue(reason.startswith("equipment-transaction"), (key, reason))
        self.assertNotEqual(key, self.recorded[0]["key"])
        preparation = self.policy._equipment_optimization_preparation
        result = preparation.result
        self.assertEqual(result.chosen_depth, 90)
        self.assertEqual([(entry.band, entry.refusal_reason)
                          for entry in result.band_decisions[:2]], [(91, "no-set"), (90, None)])
        best = result.best.loadout
        current = preparation.current
        self.assertEqual(SpeedGate(0, 0).skill(current), 12)
        self.assertEqual(SpeedGate(0, 0).skill(best), 21)
        changed = {slot: item.item.name for slot, item in best.slots
                   if current.item_at(slot) is None or current.item_at(slot).id != item.id}
        self.assertEqual(sorted(changed), ["main_ring", "neck", "outer"], changed)
        self.assertIn(SPEED_RING, changed["main_ring"])
        self.assertTrue(changed["neck"].startswith(AMULET), changed)
        self.assertTrue(changed["outer"].startswith(MOOK), changed)
        rings = [item.item.name for slot, item in best.slots if slot in ("main_ring", "sub_ring")]
        self.assertTrue(all(SPEED_RING in name for name in rings), rings)
        # The set keeps every depth ability the worn one holds (confusion, chaos, free action).
        for ability in ("resist_conf", "resist_chaos", "free_action", "resist_shard"):
            self.assertIn(ABILITY_FLAG[ability], best.flags, ability)
        self.assertIn(TR_SPEED, best.flags)
        # The existing transaction path plans it (no blocker).
        self.assertIsNotNone(preparation.transaction)
        self.assertEqual(tuple(preparation.blockers), ())


if __name__ == "__main__":
    unittest.main()
