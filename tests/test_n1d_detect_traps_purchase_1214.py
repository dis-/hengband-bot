"""The town buys the Scrolls of Detect Traps a 49F landing lacks (n1-d life-010, 2026-12-14).

Supervisor 2026-12-14 (trap_detection_scrolls): a 48F/49F recall landing the deep fall guard
refuses only for the missing trap detection is admitted once the scrolls are carried, and the
guard reads them there, instead of the unsafe-recall fallback's Castle climb (n1-d life-010 died
on the Castle's 47F at 16:48:12).

Recorded:
* tests/fixtures/n1d-fallguard-recall-loop-1214 (test_n1d_fallguard_recall_loop_1214): the town
  board of 07:26 (turn 5054354, Angband recall depth 49), the Angband 49F arrival board (turn
  5054511) and the absorption record (Detect Traps absorbed, 50% fail at INT index 5).
* tests/fixtures/n1d-detect-traps-purchase-1214 (tests/extract_n1d_detect_traps_purchase_1214_
  fixture.py): the Alchemist page of the 14:03:04 stop capture (turn 5055812), shelving ten
  Scrolls of Detect Traps at 51 gold.

Pins:
(a) refused for the detection only, the Alchemist page's scroll is matched by the rung
    ``tail:detect-traps``, the quantity is the shelf's ten (short of 12), the town routes the
    Alchemist errand, and the procurement row names the scrolls;
(b) with 12 scrolls carried the landing is admitted (``_town_recall_destination`` is Angband),
    and on the 49F arrival board ``choose_key`` reads the scroll (deep-fall-guard:detect-traps),
    not Word of Recall;
(c) with a reliable absorbed Detect Traps nothing is bought (no shortage, no match, no errand);
(d) the recorded 76 gold buys none (the gold above the full departure resupply).

DECLARED CONSTRUCTED: the policy of test_n1d_fallguard_recall_loop_1214 (primed with the 07:26
town board, its absorption record and its constructed staff list); the 14:03 Alchemist page given
``GOLD`` gold in place of the recorded 76 (the capture of 14:03 shows 18 gold on the town board
before it; the 16:48 board shows 3,919), and the 07:26 boards with ``CARRY`` Scrolls of Detect
Traps added to the pack (the shelf's own row as the item, the next free letter).
"""
import tests  # noqa: F401 -- isolate live runtime files
# DECLARED CONSTRUCTED (2026-12-20): the max HP row of 80F+ and the level row of 45-49F taken as met
# for the recorded boards (tests/support/growth_rows.py); the boards themselves are unchanged.
from tests.support.growth_rows import setUpModule, tearDownModule  # noqa: F401,E402

import copy
import json
import lzma
from pathlib import Path
import unittest

from hengbot import deep_fall_guard, trap_detection_scrolls
from hengbot.model import STORE_ALCHEMIST, SV_SCROLL_DETECT_TRAP, TVAL_SCROLL, parse_snapshot
from tests import test_n1d_fallguard_recall_loop_1214 as recall_loop

ANGBAND, ARRIVAL, TOWN_DEPART = recall_loop.ANGBAND, recall_loop.ARRIVAL, recall_loop.TOWN_DEPART
RELIABLE_FAIL = recall_loop.RELIABLE_FAIL
DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-detect-traps-purchase-1214"
ALCHEMIST_TURN = 5055812
SHELF_PRICE, SHELF_COUNT, RECORDED_GOLD = 51, 10, 76
GOLD = 20000
CARRY = trap_detection_scrolls.CARRY_TARGET


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


class DetectTrapsPurchaseTest(recall_loop.FallGuardRecallLoopTest):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.alchemist = _xz("alchemist.json.xz")

    def shelf_row(self):
        return next(row for row in self.alchemist["store"]["items"]
                    if (row["tval"], row["sval"]) == (TVAL_SCROLL, SV_SCROLL_DETECT_TRAP))

    def page(self, policy, gold=GOLD):
        """DECLARED CONSTRUCTED (module docstring): the Alchemist page with ``gold``."""
        raw = copy.deepcopy(self.alchemist)
        raw["player"]["gold"] = gold
        return policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))

    def carrying(self, policy, turn):
        """DECLARED CONSTRUCTED: the board of ``turn`` with ``CARRY`` scrolls in the pack."""
        raw = copy.deepcopy(self.boards[turn])
        scroll = copy.deepcopy(self.shelf_row())
        scroll.pop("letter", None)
        scroll.pop("price", None)
        used = {row["slot"] for row in raw["inventory"]}
        scroll.update(count=CARRY, slot=next(slot for slot in "abcdefghijklmnopqrstuvw"
                                             if slot not in used))
        raw["inventory"].append(scroll)
        return policy.with_known_skill_exp(parse_snapshot(raw, self.monrace)), scroll["slot"]

    def test_the_alchemist_page(self):
        page = self.page(self.policy(), gold=RECORDED_GOLD)
        self.assertEqual(page.turn, ALCHEMIST_TURN)
        self.assertEqual(page.store.store_type, STORE_ALCHEMIST)
        row = self.shelf_row()
        self.assertEqual((row["price"], row["count"]), (SHELF_PRICE, SHELF_COUNT))
        self.assertEqual(self.alchemist["player"]["gold"], RECORDED_GOLD)
        self.assertEqual(page.dungeon_recall_depths[ANGBAND], 49)

    # (a) ------------------------------------------------------------------------------------
    def test_refused_for_the_detection_the_buy_plan_holds_the_scrolls(self):
        policy = self.policy()
        page = self.page(policy)
        self.assertFalse(deep_fall_guard.holds_detection(policy, page))
        self.assertTrue(trap_detection_scrolls.scrolls_needed(policy, page))
        self.assertEqual(trap_detection_scrolls.scroll_shortage(policy, page), CARRY)
        ware = next(item for item in page.store.items
                    if (item.tval, item.sval) == trap_detection_scrolls.SCROLL)
        rungs = [match.rung_id for match in policy._matching_live_purchase_rungs(page, ware)]
        self.assertIn(trap_detection_scrolls.RUNG, rungs)
        self.assertEqual(
            trap_detection_scrolls.scroll_purchase_units(policy, page, ware), SHELF_COUNT)
        self.assertEqual(policy._purchase_quantity(page, ware), SHELF_COUNT)
        self.assertEqual(trap_detection_scrolls.scroll_errand_store(policy, page), STORE_ALCHEMIST)
        rows = {row["item"]: row for row in policy.procurement_requirements(page)}
        self.assertIn(trap_detection_scrolls.ROW_LABEL, rows)

    def test_the_recorded_gold_buys_none(self):
        policy = self.policy()
        page = self.page(policy, gold=RECORDED_GOLD)
        ware = next(item for item in page.store.items
                    if (item.tval, item.sval) == trap_detection_scrolls.SCROLL)
        self.assertEqual(trap_detection_scrolls.scroll_purchase_units(policy, page, ware), 0)
        self.assertIsNone(trap_detection_scrolls.scroll_errand_store(policy, page))

    # (b) ------------------------------------------------------------------------------------
    def test_carried_scrolls_admit_the_landing_and_are_read_on_49f(self):
        policy = self.policy()
        town, _letter = self.carrying(policy, TOWN_DEPART)
        self.assertTrue(deep_fall_guard.holds_detection(policy, town))
        self.assertFalse(deep_fall_guard.landing_refused(policy, town, ANGBAND, 49))
        self.assertTrue(policy._recall_destination_safe(town, ANGBAND))
        self.assertEqual(policy._town_recall_destination(town), ("angband", ANGBAND))
        self.assertEqual(trap_detection_scrolls.scroll_shortage(policy, town), 0)
        arrival, letter = self.carrying(policy, ARRIVAL)
        self.assertTrue(deep_fall_guard.at_risk(policy, arrival))
        key = self.choose(policy, arrival)
        self.assertEqual(policy.last_reason, deep_fall_guard.DETECT_REASON)
        self.assertTrue(str(key).startswith("r") and letter in str(key), key)

    # (c) ------------------------------------------------------------------------------------
    def test_a_reliable_absorbed_detect_traps_buys_none(self):
        policy = self.policy(fail=RELIABLE_FAIL)
        page = self.page(policy)
        self.assertTrue(deep_fall_guard.holds_detection(policy, page))
        self.assertFalse(trap_detection_scrolls.scrolls_needed(policy, page))
        self.assertEqual(trap_detection_scrolls.scroll_shortage(policy, page), 0)
        ware = next(item for item in page.store.items
                    if (item.tval, item.sval) == trap_detection_scrolls.SCROLL)
        self.assertEqual(trap_detection_scrolls.scroll_purchase_units(policy, page, ware), 0)
        rungs = [match.rung_id for match in policy._matching_live_purchase_rungs(page, ware)]
        self.assertNotIn(trap_detection_scrolls.RUNG, rungs)
        self.assertIsNone(trap_detection_scrolls.scroll_errand_store(policy, page))
        rows = {row["item"] for row in policy.procurement_requirements(page)}
        self.assertNotIn(trap_detection_scrolls.ROW_LABEL, rows)


# The inherited pins run in their own module.
for _name in [name for name in vars(recall_loop.FallGuardRecallLoopTest)
              if name.startswith("test_")]:
    setattr(DetectTrapsPurchaseTest, _name, None)


if __name__ == "__main__":
    unittest.main()
