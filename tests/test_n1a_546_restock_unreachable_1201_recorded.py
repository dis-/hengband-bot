"""n1-a life-546: the food top-up that stacks needs no slot, and its unreachable store stops nothing.

n1-a life-546 (Rogue Lv50, 65490 gold, 20-23 of 23 pack slots) stopped in town on 2026-12-01
20:44:06 (build bot-aeb3f9d22, turn 10765340) under town:blocked:restock-store-unreachable.  The
visit was short of Word of Recall (9 units of an 11 target: 8 scrolls and a rod; the Home holds 16
Rods of Recall) and of the food target (7 Elvish Waybread {@0} = 52500 food = 10.5 rations of an
11-ration target, one trip being 10: food_supply ``departure_rations`` / ``trip_rations``).  The
Recall restock (policy_shop ``_released_restock_store_key``) sends a food shortage to its supplier
first.  The General Store sold Elvish Waybread (11, 35 gold each), which the game piles onto the
carried {@0} stack (an uninscribed stack joins an inscribed one with stack_force_notes on,
system/item/item-entity.cpp:1146-1152; lib/pref/pref-opt.prf:81), but the pack's slot estimate
(town_pack_budget ``incoming_slots``) compared the inscriptions and asked a new slot, which the
4-slot reserve refused with 3 slots free.  So the store was entered (step 18), left with nothing
bought, entered twice more (steps 31 and 34, shop:observe-and-leave), settled for the visit, and the
route's None named the stop (steps 35-36).

Fixture ``n1a-546-restock-unreachable-1201``
(tests/extract_n1a_546_restock_unreachable_1201_fixture.py): the town-arrival checkpoint, the
visit's 37 journal steps and the dump the game wrote for step 6's ``C``, replayed through the
public ``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver).

1. The estimate lets the waybread join the carried stack (``inscriptions_pile``): on the first
   General Store page (step 18) the bot buys it (recorded: no purchase).
2. DECLARED CONSTRUCTED (the old strict estimate, so the replay follows the recorded visit): on
   the stop's board (step 35) the restock carries one trip's food (``_food_adequate``) and walks
   on to the Recall supplier instead of naming the stop (recorded: the step-off and the halt).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import food_supply, town_pack_budget
from hengbot.model import STORE_GENERAL
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-restock-unreachable-1201"
DUMP_FILE = "character-dump-step6.txt.xz"
DUMP_STEP = 6
STORE_STEP, STEP_OFF_STEP, STOP_STEP = 18, 35, 36
STOP = "town:blocked:restock-store-unreachable"
WAYBREAD = "エルフの行糧"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def strict_inscriptions(first, second):
    """town_pack_budget.inscriptions_pile before 2026-12-01: equal inscriptions only."""
    return (first.inscription or "") == (second.inscription or "")


def replay(last):
    rows = []
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps[:last + 1]):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason))
            if index < last:
                post(policy, recorded["key"])
            if index == DUMP_STEP:
                Path(policy._character_dump_path).write_bytes(
                    lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))
        return rows, policy


class RestockUnreachable546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.policy = replay(STORE_STEP)
        # The old build's pack answers: the strict estimate, and no reserve for a departure supply
        # below its count (town_pack_budget ``supply_floor_reserve_use``, 2026-12-03, n1-a life-546
        # 17:14), which would admit the same waybread through the reserve.
        with mock.patch.object(town_pack_budget, "inscriptions_pile", strict_inscriptions),                 mock.patch.object(town_pack_budget, "supply_floor_reserve_use", lambda *_: 0):
            cls.old_rows, cls.old_policy = replay(STOP_STEP)

    def test_the_visit_replays_as_recorded_to_the_general_store(self):
        for index, recorded, _board, key, reason in self.rows[:STORE_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_recorded_visit_stopped_on_the_restock_route(self):
        recorded = [row[1] for row in self.old_rows]
        self.assertEqual(recorded[STORE_STEP]["reason"], "town-progress-invariant:continue-observed-shop")
        self.assertEqual(recorded[STEP_OFF_STEP]["reason"], "town:entrance-step-off:" + STOP)
        self.assertEqual((recorded[STOP_STEP]["key"], recorded[STOP_STEP]["reason"]), (None, STOP))

    def test_one_trip_of_food_is_carried(self):
        board = self.rows[STORE_STEP][2]
        player = board.player
        self.assertEqual([(item.name, item.count) for item in board.inventory if item.tval == 80],
                         [(WAYBREAD + " {@0}", 7)])
        self.assertEqual((food_supply.carried_rations(board.inventory),
                          food_supply.trip_rations(player), food_supply.departure_rations(player)),
                         (10, 10, 11))
        self.assertFalse(self.policy._food_ready(board))
        self.assertTrue(self.policy._food_adequate(board))

    def test_the_waybread_joins_the_carried_stack_and_is_bought(self):
        _index, _recorded, board, key, reason = self.rows[STORE_STEP]
        self.assertEqual(board.store.store_type, STORE_GENERAL)
        ware = next(item for item in board.store.items if item.name.startswith(WAYBREAD))
        self.assertEqual(town_pack_budget.incoming_slots(board, ware, 1), 0)
        self.assertFalse(town_pack_budget.permits(board, 1))
        self.assertEqual(reason, "shop:in-store-buy")
        self.assertTrue(key.startswith("p"), key)

    def test_the_old_estimate_replays_as_recorded_to_the_stop(self):
        for index, recorded, _board, key, reason in self.old_rows[:STEP_OFF_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_unreachable_food_store_stops_nothing(self):
        _index, _recorded, board, key, reason = self.old_rows[STEP_OFF_STEP]
        self.assertTrue(self.old_policy._food_adequate(board))
        self.assertTrue(key, reason)
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertNotIn(STOP, reason)
        _index, _recorded, _board, key, reason = self.old_rows[STOP_STEP]
        self.assertTrue(key, reason)
        self.assertNotIn("town:blocked", reason)


if __name__ == "__main__":
    unittest.main()
