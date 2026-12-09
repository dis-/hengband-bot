"""A Word of Recall stock-out known by a remembered shelf sends the visit to another town, no stop
(n1-a life-546, 2026-12-09, owner 2026-11-17 「他の町に買いに行く。」, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1a_546_recall_stockout_halt_1209_fixture.py,
``n1a-546-recall-stockout-halt-1209``): the town-arrival checkpoint of 13:36:58 (turn 17790663,
the Outpost, 9.5M gold, pack 23 of 23, Home 240 of 240) after the pack-full churn
(tests/test_n1a_546_pack_full_churn_1209_recorded.py) had read its Word of Recall scrolls down to
2 of 11.  The visit went rest -> Home page -> leave -> Alchemist (no scroll) -> leave -> the
identify-staff mining step-off, and stopped at 13:37:19 on
town:blocked:survival:recall_departure_ready (owner-halt).

Cause: recall's suppliers are the Temple and the Alchemist.  The Temple, not entered this visit,
was known empty by its page remembered in its restock window: the supply gap
(``_supply_purchase_gap``) and the shopping (``_shelf_stop_tried``) read it as tried, so the
supplier-visit rescue skipped it and left the gap to the town end's mining, which had no digger
(fundraising-no-digging-tool).  The cross-town rescue asked ``_cross_town_unobtainable_categories``,
whose recall row read only the time-pass judgement (``_recall_stockout_persists``): an unentered
store is optimistically a seller there, so no category was unobtainable, no circuit started and
the end named the stop.

Fix: the recall row also reads the local shortfall the other departure supplies read
(``_cross_town_local_shortfall``: this visit's pages, else the pages remembered in the restock
window, and the Home's stack).  The town end's cross-town rescue then starts the circuit and the
visit leaves for town 1 by the inn.

With the full-Home relief of the churn fix on, the visit sells a parked ring and enters the
Temple, which ends the stock-out by itself; the relief is turned off to replay the recorded path.

Revert proof: with the relief off and ``_cross_town_local_shortfall`` read as False for recall the
simulated visit stops on town:blocked:survival:recall_departure_ready again.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import item_fate
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-recall-stockout-halt-1209"
STOP = "town:blocked:survival:recall_departure_ready"
TRAVEL = "town:cross-town-shopping:travel-"
# The visit as the build ran it: the full-Home relief sells no parked deposit
# (tests/test_n1a_546_pack_full_churn_1209_recorded.py), so no store sale brings the Temple in.
RELIEF_OFF = mock.patch.object(HengbotPolicy, "_home_full_deposit_sold_for_room",
                               lambda self, snapshot, item: False)
RECORDED = ("town:recover", "shop:approach", "policy:none-store-exit", "shop:approach",
            "shop:observe-and-leave", "town:entrance-step-off:town:identify-staff-stockout-mining",
            STOP)


class RecallStockoutHalt546Test(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.driver = cli_driver(self.root)
        self.boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))

    def visit(self, limit=60):
        """Rest on the recorded arrival board, then simulate the town from the rested board."""
        policy, journal, steps = load(FIXTURE, self.root, driver=self.driver)
        _row, supply = steps[0]
        board = supply()
        self.driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            key = self.driver(policy, board, policy.choose_key(board))
        post(policy, key)
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        knowledge = self.boards["knowledge"]
        town = TownVisit(policy, json.loads(journal[1]["line"]), pages=self.boards["pages"],
                         shelf=knowledge["knowledge"]["items"], home_answer=knowledge,
                         driver=self.driver, scratch=self.root,
                         sale_price=lambda item: prices.get((item["tval"], item["sval"]),
                                                            item.get("price", 0) or 0))
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                _board, key = town.decide()
                reason = policy.last_reason
                if reason.startswith(("town:blocked:", TRAVEL)):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return policy, town

    def test_recorded_visit_stopped_on_recall(self):
        policy, journal, _steps = load(FIXTURE, self.root, driver=self.driver)
        self.assertEqual(tuple(row["reason"] for row in journal), RECORDED)
        stop = json.loads(journal[-1]["line"])
        recall = [item for item in stop["inventory"] if "帰還" in item["name"]]
        self.assertEqual(sum(item["count"] for item in recall), 2)
        self.assertEqual(len(stop["inventory"]), 23)

    def test_visit_travels_to_another_town_for_recall(self):
        policy, town = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(reasons[-1].startswith(TRAVEL), reasons[-8:])
        expedition = policy._cross_town_shopping
        self.assertIsNotNone(expedition)
        self.assertIn("recall", expedition.blocking_categories)

    def test_recorded_path_travels_too(self):
        """With the full-Home relief off (the visit as recorded: no sale, the Temple not entered)
        the remembered Temple page alone starts the circuit."""
        with RELIEF_OFF:
            policy, town = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(reasons[-1].startswith(TRAVEL), reasons[-8:])
        self.assertNotIn("shop:in-store-sell", reasons)

    def test_revert_stops_on_recall(self):
        original = HengbotPolicy._cross_town_local_shortfall

        def without_recall(self, snapshot, category, quantity):
            return False if category == "recall" else original(self, snapshot, category, quantity)

        with RELIEF_OFF, mock.patch.object(HengbotPolicy, "_cross_town_local_shortfall",
                                           without_recall):
            _policy, town = self.visit()
        self.assertEqual(town.rows[-1][1], STOP)


if __name__ == "__main__":
    unittest.main()
