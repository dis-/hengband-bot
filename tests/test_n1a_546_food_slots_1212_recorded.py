"""The mandatory Rations and Teleport scrolls the load refuses stop by their blocker's name
(n1-a life-546, 2026-12-12; MAINTAINABILITY.md 2).

Recorded (tests/extract_n1a_546_food_slots_1212_fixture.py, ``n1a-546-food-slots-1212``): the
town-arrival checkpoint of 2026-12-12 02:38:02 (turn 19717753, Amberite Rogue Lv50, 14.93M gold,
build bot-14cc5760f), back by recall, 102 journal rows to the stop town:blocked:survival:food_ready
of 02:40:31 (row 101): four towns toured, one Teleport scroll and six Biscuits bought, the Rations
eaten twice (``town:eat-before-travel Ef``, rows 10 and 67), the Alchemist's restock waited for.

Why the supplies were not bought (read on the recorded boards):

* not the pack's slots: the Rations and the Teleport scrolls join the carried stacks ``{@0}`` and
  ``{@6}`` (``incoming_slots`` 0), and the shelves held them (99 Rations at row 6, 26 Teleport
  scrolls at row 25);
* the weight: 258.2 lb of a 185.0 lb limit, the forced step's top 258.9 lb
  (overweight_departure ``waiver_weight``, player-speed.cpp:43-51), so a 1.0 lb Ration or a 0.5 lb
  scroll leaves the step (``weight_departs`` False) and the composer leaves the page
  (``shop:observe-and-leave``); nothing is sheddable: seven artifacts (105.5 lb) the owner's rule
  keeps (owner 2026-11-20: only the named ones are sold) that the full Home (240/240) cannot take,
  the character's own books and the reserved supplies;
* a 0.2 lb Biscuit fits the 0.7 lb left, so the food composer bought Biscuits one or two at a
  time (rows 62, 69, 90-91); a Biscuit is a tenth of a Ration (food_supply ``FOOD_VALUE_BY_SVAL``
  500 of 5000), so 17 Biscuits are 1.7 Rations' worth, and eating Rations before travel took two.

Fix: the town end's stop names the load (town_terminal ``supply_load_retained``):
town:blocked:supply-load-retained:<leaf>, with the refused wares, the weight and the step's top,
whether anything is sheddable, the Home's fullness and every carried stack with its fate.

The replay drives the recorded rows through the public ``choose_key`` and posts the recorded keys;
the pins are read on the recorded boards with the policy restored at those rows.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import food_supply, item_fate, overweight_departure, town_pack_budget, town_terminal
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_ALCHEMIST, STORE_GENERAL, TVAL_FOOD, TVAL_SCROLL
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import SUPPLY_LOAD_RETAINED
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-food-slots-1212"
GENERAL_ROW = 6
ALCHEMIST_ROW = 25
BISCUIT_ROW = 62
STOP_ROW = 101
ROWS = (GENERAL_ROW, ALCHEMIST_ROW, BISCUIT_ROW, STOP_ROW)
SV_RATION, SV_BISCUIT, SV_TELEPORT = 35, 32, 9
STOP = ("5", "town:blocked:survival:food_ready")


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args, **kwargs)


def ware(page, tval, sval):
    return next(item for item in page.items if (item.tval, item.sval) == (tval, sval))


class FoodSlots546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        with contextlib.redirect_stdout(io.StringIO()):
            policy, journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.recorded = {row: (journal[row]["key"], journal[row]["reason"]) for row in ROWS}
        cls.boards, cls.checkpoints = {}, {}
        for row, (recorded, supply) in enumerate(steps[:STOP_ROW + 1]):
            board = supply()
            if row in ROWS:
                cls.boards[row], cls.checkpoints[row] = board, checkpoint_bytes(policy)
            quiet(policy.choose_key, board)
            post(policy, recorded["key"])

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def restored(self, row):
        policy = restore_checkpoint_bytes(HengbotPolicy, self.checkpoints[row])
        policy._in_store_attribute("_shelf_evidence_cache").clear()
        return policy

    def test_the_record(self):
        self.assertEqual(self.recorded[GENERAL_ROW], ("\x1b", "shop:observe-and-leave"))
        self.assertEqual(self.recorded[ALCHEMIST_ROW], ("\x1b", "shop:observe-and-leave"))
        self.assertEqual(self.recorded[BISCUIT_ROW], ("pa1\r\r", "shop:in-store-buy"))
        self.assertEqual(self.recorded[STOP_ROW], STOP)

    def test_the_weight_not_the_slots_refused_the_rations(self):
        policy, board = self.restored(GENERAL_ROW), self.boards[GENERAL_ROW]
        self.assertEqual(board.store.store_type, STORE_GENERAL)
        ration = ware(board.store, TVAL_FOOD, SV_RATION)
        self.assertEqual((ration.count, ration.weight), (99, 10))
        self.assertEqual(town_pack_budget.incoming_slots(board, ration, 1), 0)
        self.assertFalse(town_pack_budget.weight_departs(policy, board, ration, 1))
        raw, weight = policy._inventory_weight_limit(board), policy._inventory_weight(board)
        self.assertEqual((weight, raw), (2582, 1850))
        self.assertEqual(overweight_departure.waiver_weight(raw, weight), 2589)
        self.assertFalse(quiet(overweight_departure.sheddable, policy, board))

    def test_the_weight_not_the_slots_refused_the_teleport_scrolls(self):
        policy, board = self.restored(ALCHEMIST_ROW), self.boards[ALCHEMIST_ROW]
        self.assertEqual(board.store.store_type, STORE_ALCHEMIST)
        scroll = ware(board.store, TVAL_SCROLL, SV_TELEPORT)
        self.assertEqual((scroll.count, scroll.weight), (26, 5))
        self.assertEqual(town_pack_budget.incoming_slots(board, scroll, 1), 0)
        self.assertFalse(town_pack_budget.weight_departs(policy, board, scroll, 1))

    def test_the_load_is_kept_artifacts_the_full_home_cannot_take(self):
        policy, board = self.restored(GENERAL_ROW), self.boards[GENERAL_ROW]
        self.assertTrue(policy._equipment_home_full(board))
        spare = [item for item in board.inventory if item.is_equipment]
        self.assertEqual(len(spare), 7)
        self.assertTrue(all(item.is_artifact for item in spare))
        self.assertEqual(sum(item.weight for item in spare), 1055)
        self.assertEqual({quiet(item_fate.gear_tier, policy, board, item) for item in spare},
                         {item_fate.KEEP})

    def test_a_biscuit_fits_and_counts_a_tenth_of_a_ration(self):
        policy, board = self.restored(BISCUIT_ROW), self.boards[BISCUIT_ROW]
        biscuit = ware(board.store, TVAL_FOOD, SV_BISCUIT)
        self.assertEqual(biscuit.weight, 2)
        self.assertTrue(town_pack_budget.weight_departs(policy, board, biscuit, 1))
        self.assertEqual(food_supply.FOOD_VALUE_BY_SVAL[SV_BISCUIT] * 10,
                         food_supply.RATION_FOOD_VALUE)

    def test_the_stop_names_the_load_and_records_it(self):
        policy, board = self.restored(STOP_ROW), self.boards[STOP_ROW]
        self.assertTrue(food_supply.below_trip(board.player, board.inventory))
        end = town_terminal.TownEnd("stop", ("food_ready", "teleport_ready"))
        record = quiet(town_terminal.supply_load_retained, policy, board, end)
        self.assertIsNotNone(record)
        refused = {(entry["store"], entry["name"]): entry for entry in record["refused"]}
        for store, name in ((STORE_GENERAL, "食料"), (STORE_ALCHEMIST, "テレポートの巻物")):
            entry = refused.get((store, name))
            self.assertIsNotNone(entry, refused)
            self.assertEqual((entry["weight_departs"], entry["slots"]), (False, 0))
        self.assertEqual((record["limit"], record["step_top"]), (1850, 2589))
        self.assertFalse(record["sheddable"])
        self.assertTrue(record["home_full"])
        self.assertEqual((record["pack"], record["free"]), (23, 0))
        kept = [entry for entry in record["retained"] if entry["artifact"]]
        self.assertEqual(len(kept), 7)
        self.assertEqual(policy._shop_selector_diagnostics["supply_load_retained"], record)
        material = town_terminal.gather_town_end(policy, board)
        self.assertEqual(town_terminal.town_end_stop_reason(material, end, load_retained=True),
                         f"{SUPPLY_LOAD_RETAINED}:food_ready")


if __name__ == "__main__":
    unittest.main()
