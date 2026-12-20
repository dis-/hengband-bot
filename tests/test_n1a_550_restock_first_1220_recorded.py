"""Below the recall line with the suppliers out, the town end waits for the restock instead of
departing into a bounce (n1-a life-550, 2026-12-20 15:07-15:19).

Recorded: the town-arrival checkpoint of n1-a life-550's return from Angband 90F at 15:19:37
(fixture ``n1a-550-town-end-1220``, tests/extract_n1a_550_town_end_1220_fixture.py), replayed
through the public ``choose_key`` as the soak CLI ran: 2 Word of Recall scrolls and a charged Rod
of Recall (the dive's line 4 = ``_recall_adequate_line``), 1110 gold, 21 of 23 stacks.  Row 19
adopted the open 1F set, row 20 closed it on the same pack, gear and purse; the refused adoption's
waiver (departure_leaf_classes ``departs_after_refused_adoption``) would depart below the line.  Such
a departure lands with 2 scrolls under the dungeon's recall-shortage return (3 at 90F,
ladder_objectives / ``_recall_shortage_retreat_threshold``), which reads one at once: between 15:07
and 15:19 the character made 30-second trips to 90F and back, Word of Recall 9 -> 3, while the
Temple and the Alchemist had none.

Coordinator 2026-12-20 (n1a-550-90f-churn-1220, option 1 approved): while the restock wait is
admissible (restock_wait ``recall_wait_admissible``: below the line, a restock could end in a
purchase, and the wait's buy stage has room for a cycle) the town end takes it before that
departure (restock_wait ``town_end_key``); otherwise the departure by the rod stays
(tests/test_n1a_550_town_end_1220_recorded.py).

Pins: (a) row 20 is the restock wait (RESTOCK_WAIT_MACRO), no departure committed and no scroll
read; (b) with the Alchemist remembered stocked at a price the purse pays, row 20 routes to it
(the purchase) instead; (c) the departure line is the one the dungeon's return keeps: at the line
a scroll read leaves the return threshold, one below it does not.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import restock_wait
from hengbot.model import SV_SCROLL_WORD_OF_RECALL, STORE_ALCHEMIST, TVAL_SCROLL, StoreItem, StoreState
from hengbot.policy_constants import RESTOCK_WAIT_MACRO
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-end-1220"
STOP_ROW = 20
ANGBAND_LANDING = 90
# An Alchemist's Word of Recall row the 1110 gold pays (DECLARED CONSTRUCTED for pin (b)).
RECALL_PRICE = 150


def replay(before_stop=None):
    """(policy, the stop board, the stop's (key, reason), stdout): the recorded rows through row 20,
    with ``before_stop(policy)`` applied just before row 20 is decided."""
    scratch = TemporaryDirectory()
    root = Path(scratch.name)
    driver = cli_driver(root)
    policy, _journal, steps = load(FIXTURE, root, driver=driver)
    boards = []

    def kept(supply):
        def board():
            boards.append(supply())
            if len(boards) == STOP_ROW + 1 and before_stop is not None:
                before_stop(policy)
            return boards[-1]
        return board

    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        result = replay_window(FIXTURE.name, policy,
                               [(recorded, kept(supply)) for recorded, supply in steps], driver)
    return policy, boards[STOP_ROW], result, stdout.getvalue(), scratch


class N1a550RestockFirstRecordedTest(unittest.TestCase):
    def run_replay(self, before_stop=None):
        policy, board, result, stdout, scratch = replay(before_stop)
        self.addCleanup(scratch.cleanup)
        self.assertEqual(result.matched_rows, STOP_ROW)
        return policy, board, result.first_divergence["new"], stdout

    def test_the_stop_board_waits_for_the_restock(self):
        policy, board, (key, reason), stdout = self.run_replay()
        # Before: 'zja' (the rod's recall to Angband 90F) under town:repetition-depart:recall.
        self.assertEqual(key, RESTOCK_WAIT_MACRO)
        self.assertTrue(reason.startswith("town:wait-restock:"), reason)
        self.assertIn("<restock-before-departure> recall=2 line=4 gold=1110", stdout)
        self.assertIsNone(policy._visit_departure_committed)
        self.assertTrue(restock_wait.recall_wait_installed(policy))
        self.assertEqual(policy._count_recall_scrolls(board), 2)

    def test_a_stocked_supplier_is_bought_from_instead(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the Alchemist remembered with Word of Recall
        def stocked(policy):
            policy._town_supplier_stock[STORE_ALCHEMIST] = StoreState(STORE_ALCHEMIST, [StoreItem(
                "a", "帰還の詔の巻物", 5, TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL, RECALL_PRICE)])
            policy._town_restock_rechecked.update(restock_wait.RECALL_STORES)
            policy._town_restock_wait_until = None

        policy, _board, (key, reason), _stdout = self.run_replay(stocked)
        self.assertNotEqual(key, RESTOCK_WAIT_MACRO)
        self.assertFalse(reason.startswith(("town:blocked", "town:repetition-depart")), reason)
        self.assertIsNone(policy._visit_departure_committed)
        self.assertNotIn(STORE_ALCHEMIST, policy._town_store_attempted)

    def test_the_line_is_the_dungeons_return_after_the_read(self):
        policy, board, _new, _stdout = self.run_replay()
        line = policy._recall_adequate_line(ANGBAND_LANDING)
        threshold = policy._recall_shortage_retreat_threshold(ANGBAND_LANDING)
        # A departure at the line reads one scroll and lands at the return threshold, kept; the
        # recorded 2 land at 1 (a scroll read) or 2 (the rod), under it: the bounce.
        self.assertEqual(line - 1, threshold)
        self.assertLess(policy._dungeon_recall_units(board), threshold)


if __name__ == "__main__":
    unittest.main()
