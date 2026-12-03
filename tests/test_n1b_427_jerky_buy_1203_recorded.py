"""n1-b life-427: the departure food is bought as the strongest staple, not the page's first food.

n1-b life-427 (Klackon Magic-Eater Lv42, ordinary food, build bot-7f5381c42) bought 24 Jerky
(1500 food each) at the General Store at turn 10616865 ('pa24'), with Rations (5000) and Elvish
Waybread (7500) on the same page.  The food ledger was 9 Rations' worth (6 Waybread) against 16
(the departure plus the Zul trip's extra food).  The buy came from the ordinary order's
``_mandatory_purchase`` predicate row "food", which took the page's first food item and skipped
the one food choice (food_supply.procurement_food: a Ration or Waybread before a Biscuit or
Jerky).  The character then ate one Jerky each time it turned hungry (the pack's first food) and
reached the global map with food just above "hungry" (supervisor 2026-12-03).

The fix: food_supply.procurement_order (procurement_food's wares in page order) is the one order of
every food purchase, the predicate row included.  Row 36 now buys 7 Rations ('pb7').

Fixture ``n1b-427-jerky-buy-1203`` (tests/extract_n1b_427_jerky_buy_1203_fixture.py): the
arrival's town-arrival checkpoint and the first 37 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-jerky-buy-1203"
BUY_STEP = 36


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class JerkyBuy427Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                cls.rows.append((str(key), policy.last_reason))
                if index == BUY_STEP:
                    cls.page = [(ware.name, ware.sval, ware.price) for ware in board.store.items
                                if ware.tval == 80]
                    break
                post(policy, recorded["key"])

    def test_recorded_buy(self):
        self.assertEqual((self.recorded[BUY_STEP]["key"], self.recorded[BUY_STEP]["reason"]),
                         ("pa24\r\r", "shop:in-store-buy"))
        self.assertEqual(self.page, [("乾し肉", 33, 2), ("食料", 35, 3), ("エルフの行糧", 37, 35)])

    def test_the_buy_is_the_ration(self):
        # procurement_food's first ware in page order: 7 Rations (the ledger's 16 less 9).
        self.assertEqual(self.rows[BUY_STEP], ("pb7\r\r", "shop:in-store-buy"))


if __name__ == "__main__":
    unittest.main()
