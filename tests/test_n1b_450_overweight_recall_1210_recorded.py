"""An overloaded character with nothing to shed buys its Word of Recall within the slowdown step it
already departs with, no stop (n1-b life-450, 2026-12-10; owner 2026-11-30 「採掘をもう1回許す…
足りなければ出発」, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1b_450_overweight_recall_1210_fixture.py,
``n1b-450-overweight-recall-1210``): the town-arrival checkpoint of 22:46:40 (turn 1512677, the
Outpost, Mindflayer Magic-Eater Lv17, 11823 gold).  Strength drained from 13 to 3, the pack and
the worn gear weighed 82.9 lb of a 50.0 lb limit (59.9 lb tolerated, three speed lost), every
carried item worn or reserved; Word of Recall 2 of 10.  The visit observed the Temple (18 scrolls
at 220) and the Alchemist (a Restore Strength at 364) and left them, stepped off at the end,
opened the 1F mining cycle (its kit, a digger and Treasure Detection, unbought; the end closed it
the same board) and stopped at 22:46:53 on town:blocked:survival:recall_departure_ready
(owner-halt).
The visits before it had left by the forced departure (town:repetition-depart:recall), each
reading a scroll the town never replaced: 8 scrolls at 22:45:42, 2 at 22:46:39.

Cause: every acquisition's weight answer (overweight_departure ``addition_departs`` /
``take_departs``) admitted a load over the tolerated weight only when the relief could shed it
back under it.  With nothing to shed the ladder departs by the forced give-way at the top of the
load's slowdown step (``waiver_weight``) anyway, but the composer refused even a 0.5 lb scroll:
recall read as a purchase gap (``_supply_purchase_gap``), the end's mining could not start, and
the mandatory leaf stopped.

Fix: ``forced_step_admits``: an addition within the forced load's slowdown step departs too.  The
simulated visit buys the Restore Strength and drinks it (its effect on the stats modelled here,
``_restore_strength``), then buys the supplies on the restored limit and leaves by Word of Recall;
with the drink's effect left out it still leaves (another town for the Restore Strength).

Revert proof: with ``forced_step_admits`` read as False the simulated visit stops on
town:blocked:survival:recall_departure_ready again.

Since 2026-12-11 the released opening route starts the Magic-Eater staff sequence
(tests/test_n1b_450_opening_release_1211_recorded.py), which takes this visit to the Magic shop
first; the simulated visits here hold the sequence at the rule the recording ran under (the Q1
reward only, ``pre_1211_staff_sequence_applies``), so they keep testing the weight answer.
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

from hengbot import item_fate, me_staff_sequence, overweight_departure
from hengbot.angband_finale import slowdown
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post
from test_n1b_450_opening_release_1211_recorded import pre_1211_staff_sequence_applies

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-450-overweight-recall-1210"
STOP = "town:blocked:survival:recall_departure_ready"
RECALL = "帰還の詔の巻物"
RECORDED_TAIL = ("shop:observe-and-leave", "town:entrance-step-off:town:end-step-off",
                 "town:end-mining-cycle", STOP)
DEPARTURES = ("town:recall-to-", "town:repetition-depart:", "town:depart")
TRAVEL = "town:cross-town-shopping:travel-"


def _restore_strength(raw) -> None:
    """A Potion of Restore Strength drunk (DECLARED CONSTRUCTED, the simulation leaves stats alone):
    the drained ``use`` back to the undrained ``top`` (3 to 13 here) and the index the board reports
    for it (player-status/player-basic-statistics.cpp:159-160: ``use - 3`` up to 18)."""
    strength = raw["player"]["stats"]["str"]
    strength["use"] = strength["top"]
    strength["drained"] = False
    if strength["top"] <= 18:
        strength["index"] = strength["top"] - 3


def _recall_count(board) -> int:
    return sum(item.count for item in board.inventory if RECALL in item.name)


class OverweightRecall450Test(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.driver = cli_driver(self.root)
        self.boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))

    def visit(self, limit=120, restore_strength=True):
        """Rest on the recorded arrival board, then simulate the town from the rested board."""
        with mock.patch.object(me_staff_sequence, "applies", pre_1211_staff_sequence_applies):
            return self._visit(limit, restore_strength)

    def _visit(self, limit, restore_strength):
        policy, journal, steps = load(FIXTURE, self.root, driver=self.driver)
        # The Home history lives in the process's runtime directory, shared by the tests (and by
        # the modules of a batch): start from none and leave none.
        policy._home_disposal.history_path.unlink(missing_ok=True)
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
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
        last = None
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                last, key = town.decide()
                reason = policy.last_reason
                if reason.startswith(("town:blocked:", TRAVEL, *DEPARTURES)):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                if restore_strength and reason == "restore:quaff-str":
                    _restore_strength(following)
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return policy, town, last

    def test_recorded_visit_stopped_on_recall(self):
        _policy, journal, _steps = load(FIXTURE, self.root, driver=self.driver)
        self.assertEqual(tuple(row["reason"] for row in journal[-4:]), RECORDED_TAIL)
        stop = json.loads(journal[-1]["line"])
        recall = [item for item in stop["inventory"] if RECALL in item["name"]]
        self.assertEqual(sum(item["count"] for item in recall), 2)

    def test_visit_restocks_recall_and_departs(self):
        policy, town, last = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(reasons[-1].startswith(DEPARTURES), reasons[-12:])
        self.assertTrue(policy._recall_departure_ready(last), _recall_count(last))
        self.assertIn("restore:quaff-str", reasons)
        # The restored strength (3 -> 13) carries the load with no speed lost.
        self.assertEqual(slowdown(policy._inventory_weight(last),
                                  policy._inventory_weight_limit(last)), 0)

    def test_unrestored_strength_does_not_stop(self):
        """Without the restore modelled the load stays three speed down: the purchases within the
        step are made and the visit still leaves (another town for the Restore Strength the
        Alchemist no longer shows), never the stop."""
        _policy, town, _last = self.visit(restore_strength=False)
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(reasons[-1].startswith((*DEPARTURES, TRAVEL)), reasons[-12:])

    def test_revert_stops_on_recall(self):
        with mock.patch.object(overweight_departure, "forced_step_admits",
                               lambda policy, snapshot, added, item=None: False):
            _policy, town, _last = self.visit()
        self.assertEqual(town.rows[-1][1], STOP)


if __name__ == "__main__":
    unittest.main()
