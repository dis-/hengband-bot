"""A load the forced give-way departs with spends its slowdown step on the Restore Strength and Word
of Recall first, no stop (n1-b life-450, 2026-12-11; owner 2026-11-30 「採掘をもう1回許す…足りなければ
出発」, coordinator 2026-12-11, MAINTAINABILITY.md 2).

Recorded (tests/extract_n1b_450_recall_order_1211_fixture.py, ``n1b-450-recall-order-1211``): the
town-arrival checkpoint of 01:35:27 (turn 1523531, the Outpost, Mindflayer Magic-Eater Lv17, 11823
gold, build bot-676775415 with the forced-step admission of 2026-12-10).  Strength drained 13 -> 3,
81.9 lb of a 50.0 lb limit (59.9 lb tolerated, 89.9 lb the top of its slowdown step), nothing to
shed; Word of Recall 2 of 10, Teleportation 3 of 15.  No shelf of the town held a Restore Strength.
The step's 8.0 lb went in the order the stores were walked: the Home's Flask of oil (1.0 lb), the
Alchemist's 12 Teleportation (6.0 lb), the General store's ration (1.0 lb); the Temple's Word of
Recall (0.5 lb each) was then refused, the town end stopped at 01:35:50 on
town:blocked:survival:recall_departure_ready (owner-halt), twice more, and the runner replaced the
character.

Cause: ``overweight_departure.forced_step_admits`` admitted any addition up to the step's top, first
come first served.  Fix: the step is spent in an order (town_pack_budget ``forced_step_claims``): the
Restore Strength that lifts the limit, each mandatory supply to its adequacy count
(departure_leaf_classes ``adequate_count``), then to its departure target in the leaves' order (Word
of Recall first); an addition leaves free what the claims ahead of it still need
(``forced_step_reserve``).

The 2026-12-10 test (tests/test_n1b_450_overweight_recall_1210_recorded.py) passed because its
fixture's Alchemist page held a Restore Strength and the simulation drank it: the limit rose and every
purchase fitted, so the step's order was never exercised.  Here the town has none; the second case
puts one on the Alchemist's page (DECLARED CONSTRUCTED, the 2026-12-10 22:46 page's row at 364).

Revert proof: with ``forced_step_reserve`` read as 0 and ``forced_step_units`` as the whole stack (the
first admission) the simulated visit stops on town:blocked:survival:recall_departure_ready again with 2
scrolls; the recorded boards replay all 43 rows to the stop on bot-676775415 and leave the recorded
path before row 20 after the fix.

The Home held 6 Word of Recall (row 15's page).  The visit queued them behind the Flask of oil; the
oil's atomic take left the Home, the periodic list browse (row 17) took the decision the batch's next
step would have, and at row 18 the identification processor activated the Recall entry, found the
carried Recall stack of the same signature and counted it as withdrawn (policy_town
``_town_item_processing_dispatch_key``): a separate defect, not fixed here.  ``home_recall=False``
models that loss; the simulation, without the periodic browse, takes the 6 otherwise.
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

from hengbot import departure_leaf_classes, item_fate, overweight_departure, town_pack_budget
from hengbot.angband_finale import slowdown
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-450-recall-order-1211"
STOP = "town:blocked:survival:recall_departure_ready"
RECALL = "帰還の詔の巻物"
RECORDED_TAIL = ("home:queue-catalogue-shortage", "town:entrance-step-off:town:end-step-off", STOP)
DEPARTURES = ("town:recall-to-", "town:repetition-depart:", "town:depart")
# Rows 0-3 are the periodic reads; row 4 is the first shop travel.
FIRST_TOWN_ROW = 4
# The Home's page, open (home:queue-catalogue-shortage).
ROW_HOME_PAGE = 15
# The recorded row after the 12 Teleportation were bought (shop:in-store-done, 88.9 lb).
ROW_TELEPORT_DONE = 20
# Potion of Restore Strength (sv-potion-types.h SV_POTION_RESTORE_STR).
RESTORE_STRENGTH = (75, 42)


def _restore_strength(raw) -> None:
    """A Potion of Restore Strength drunk (DECLARED CONSTRUCTED, the simulation leaves stats alone):
    the drained ``use`` back to the undrained ``top`` and the index the board reports for it
    (player-status/player-basic-statistics.cpp:159-160: ``use - 3`` up to 18)."""
    strength = raw["player"]["stats"]["str"]
    strength["use"] = strength["top"]
    strength["drained"] = False
    if strength["top"] <= 18:
        strength["index"] = strength["top"] - 3


def _recall_count(board) -> int:
    return sum(item.count for item in board.inventory if RECALL in item.name)


class RecallOrder450Test(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.driver = cli_driver(self.root)
        self.boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))

    def visit(self, limit=150, restore_on_shelf=True, home_recall=True):
        """Rest on the recorded arrival board, then simulate the town from the rested board."""
        policy, journal, steps = load(FIXTURE, self.root, driver=self.driver)
        # The Home history lives in the process's runtime directory, shared by the tests (and by
        # the modules of a batch): start from none and leave none.
        policy._home_disposal.history_path.unlink(missing_ok=True)
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
        # The recorded periodic reads (the skill list, the three Magic-Eater power lists) and their
        # answers, as the live visit went; the simulation starts on the first shop row's board.
        for _row, supply in steps[:FIRST_TOWN_ROW]:
            board = supply()
            self.driver.visit_before = copy.copy(policy._store_visit)
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.driver(policy, board, policy.choose_key(board))
            post(policy, key)
        steps[FIRST_TOWN_ROW][1]()
        # DECLARED: the CLI's wall-clock timers (the Magic-Eater list browse, the save and the dump)
        # are not simulated; the recorded latches are cleared once the first reads were made.
        policy._me_power_refresh_pending = ()
        policy._periodic_dump_requested = policy._periodic_save_requested = False
        prices = {}
        for item in policy._home_knowledge_items:
            prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
        pages = copy.deepcopy(self.boards["pages"])
        if not restore_on_shelf:
            # DECLARED CONSTRUCTED: the Black market's one Restore Strength (1347 gold) taken off
            # its page, a town with none (as the Alchemist and the Temple had none).
            for page in pages.values():
                kept = [item for item in page["items"]
                        if (item["tval"], item.get("sval")) != RESTORE_STRENGTH]
                for letter, item in zip("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                                        kept):
                    item["letter"] = letter
                page["items"] = kept
        knowledge = self.boards["knowledge"]
        town = TownVisit(policy, json.loads(journal[FIRST_TOWN_ROW]["line"]), pages=pages,
                         shelf=self.home_shelf(journal, home_recall), home_answer=knowledge,
                         driver=self.driver, scratch=self.root,
                         sale_price=lambda item: prices.get((item["tval"], item["sval"]),
                                                            item.get("price", 0) or 0))
        last = None
        with contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                last, key = town.decide()
                reason = policy.last_reason
                if reason.startswith(("town:blocked:", *DEPARTURES)):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                if reason == "restore:quaff-str":
                    _restore_strength(following)
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return policy, town, last

    @staticmethod
    def home_shelf(journal, home_recall=True):
        """The Home as its page showed it when the visit opened it (row 15: a Flask of oil first,
        6 Word of Recall fifth); the recorded knowledge answer (row 13) left the oil out.
        ``home_recall=False`` (DECLARED CONSTRUCTED): the 6 Word of Recall taken off, as the live
        visit lost them -- queued behind the oil, dropped at row 18 when the identification
        processor read the carried Word of Recall stack as the withdrawn one."""
        page = json.loads(journal[ROW_HOME_PAGE]["line"])["store"]
        return [{key: value for key, value in item.items() if key != "letter"}
                for item in page["items"] if home_recall or RECALL not in item["name"]]

    def assert_departs_with_recall(self, policy, town, last):
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(reasons[-1].startswith(DEPARTURES), reasons[-12:])
        self.assertTrue(policy._recall_departure_ready(last), _recall_count(last))

    def test_recorded_visit_stopped_on_recall(self):
        _policy, journal, _steps = load(FIXTURE, self.root, driver=self.driver)
        self.assertEqual(tuple(row["reason"] for row in journal[-3:]), RECORDED_TAIL)
        stop = json.loads(journal[-1]["line"])
        recall = [item for item in stop["inventory"] if RECALL in item["name"]]
        self.assertEqual(sum(item["count"] for item in recall), 2)

    def test_recorded_boards_refuse_the_step_before_recall(self):
        """The recorded visit through the public ``choose_key``: the fixed order leaves the recorded
        path before the stop, at the first acquisition that would spend the step's weight Word of
        Recall needs (on bot-676775415 all 43 rows replay to the stop)."""
        policy, _journal, steps = load(FIXTURE, self.root, driver=self.driver)
        policy._home_disposal.history_path.unlink(missing_ok=True)
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            result = replay_window("n1b-450-recall-order-1211", policy, iter(steps), self.driver)
        self.assertIsNotNone(result.first_divergence, result.matched_rows)
        self.assertLess(result.first_divergence["row"], ROW_TELEPORT_DONE)

    def test_step_buys_recall_first_and_departs(self):
        """No Restore Strength in town, the Home's recall lost as live: the load stays three speed
        down and the step's weight goes to Word of Recall before the Teleportation beyond its
        adequacy (the Alchemist's 12 bought as 4)."""
        policy, town, last = self.visit(restore_on_shelf=False, home_recall=False)
        reasons = [reason for _key, reason in town.rows]
        self.assertNotIn("restore:quaff-str", reasons)
        self.assert_departs_with_recall(policy, town, last)
        self.assertTrue(departure_leaf_classes._teleport_adequate(policy, last))
        raw = policy._inventory_weight_limit(last)
        self.assertLessEqual(slowdown(policy._inventory_weight(last), raw), 3)

    def test_home_recall_taken_and_departs(self):
        """The Home's page as recorded (6 Word of Recall on it), no Restore Strength in town."""
        policy, town, last = self.visit(restore_on_shelf=False)
        self.assert_departs_with_recall(policy, town, last)

    def test_restore_strength_first_then_departs(self):
        """The Black market's Restore Strength as recorded: bought and drunk, the limit lifts."""
        policy, town, last = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertIn("restore:quaff-str", reasons)
        self.assert_departs_with_recall(policy, town, last)
        self.assertEqual(slowdown(policy._inventory_weight(last),
                                  policy._inventory_weight_limit(last)), 0)

    def test_revert_stops_on_recall(self):
        """The first admission (no order, whole stacks): the live stop again."""
        with mock.patch.object(town_pack_budget, "forced_step_reserve",
                               lambda policy, snapshot, item, added: 0),                 mock.patch.object(overweight_departure, "forced_step_units",
                                  lambda policy, snapshot, item, quantity: quantity):
            _policy, town, last = self.visit(restore_on_shelf=False, home_recall=False)
        self.assertEqual(town.rows[-1][1], STOP)
        self.assertEqual(_recall_count(last), 2)


if __name__ == "__main__":
    unittest.main()
