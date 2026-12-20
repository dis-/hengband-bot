"""The forced departure after a refused 1F adoption leaves with the recall it carries (n1-a life-550,
2026-12-20 15:20:03 and 15:22:21, town:blocked:repetition).

Recorded (tests/extract_n1a_550_town_end_1220_fixture.py): the town-arrival checkpoint of n1-a
life-550's return from Angband 90F (Amberite Chaos Warrior Lv49, build bot-835bd5cad), replayed
through the public ``choose_key`` as the soak CLI ran.  The character carried 2 Word of Recall
scrolls and a charged Rod of Recall (the supply ledger's 3 of 11; the dive's line 4 =
``_recall_adequate_line``: the return line 3 plus the departure's read), 1110 gold and 21 of 23
stacks.  The Temple and the Alchemist had no scroll (the second run's town:recall-stockout-mining),
and the open 1F set could not carry its digger and Treasure Detection.  Row 19 adopted the set
(``town:end-mining-adopt``); row 20 closed it on the same pack, gear and purse, the refused
adoption's waiver (departure_leaf_classes ``departs_after_refused_adoption``, owner 2026-11-30
「足りなければ出発（止まらない）」) waived ``recall_departure_ready`` below its line for the visit, and
the departure minimum held and was committed.  The town-to-dungeon boundary
(policy_navigation ``_dungeon_entry_allowed``) asked the line again without the waiver, refused the
recall read, and the rung's wait became the halt (no key, town:blocked:repetition).

Fix (one answer, MAINTAINABILITY.md rule 3): the boundary reads the visit's waiver through
departure_leaf_classes ``boundary_holds``, as the minimum the departure was committed on reads it
(``adequate_top_ups``); and the repetition rung reads Recall with the ordinary read point's device
(``_town_recall_device``: the charged rod before a scroll), so the scrolls go with the dive for the
way home.

Since n1a-550-90f-churn-1220 the town end first takes the recall restock wait while it is
admissible (restock_wait ``town_end_key``; tests/test_n1a_550_restock_first_1220_recorded.py).
DECLARED CONSTRUCTED: here the buy stage's room is spent before the stop board (town_visit
``stage_decisions``, restock_wait ``wait_bound_left``), so the departure by the rod remains the
answer this test pins.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import departure_leaf_classes, restock_wait, town_terminal
from hengbot.town_visit import town_visit
from hengbot.town_visit_plan import STAGE_DEADLINES
from hengbot.policy_constants import PACK_CAPACITY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-town-end-1220"
ADOPT_ROW, STOP_ROW = 19, 20
STOP = (None, "town:blocked:repetition")
# Row 20 after the fix: zap the Rod of Recall (pack slot j) and choose Angband (a) at the prompt.
DEPARTURE = ["zja", "town:repetition-depart:recall"]
ANGBAND_LANDING = 90


class N1a550TownEndRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        root = Path(cls.scratch.name)
        driver = cli_driver(root)
        policy, cls.journal, steps = load(FIXTURE, root, driver=driver)
        cls.boards = []

        def kept(supply):
            def board():
                cls.boards.append(supply())
                if len(cls.boards) == STOP_ROW + 1:
                    town_visit(policy).stage_decisions[restock_wait.WAIT_STAGE] = (
                        STAGE_DEADLINES[restock_wait.WAIT_STAGE] - restock_wait.RESTOCK_CYCLE)
                return cls.boards[-1]
            return board

        cls.stdout = io.StringIO()
        with contextlib.redirect_stdout(cls.stdout):
            cls.result = replay_window(FIXTURE.name, policy,
                                       [(recorded, kept(supply)) for recorded, supply in steps],
                                       driver)
        cls.policy = policy

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_record(self):
        self.assertEqual(self.journal[ADOPT_ROW]["reason"], "town:end-mining-adopt")
        self.assertEqual((self.journal[STOP_ROW]["key"], self.journal[STOP_ROW]["reason"]), STOP)
        board = self.boards[STOP_ROW]
        self.assertEqual(board.player.gold, 1110)
        self.assertEqual(PACK_CAPACITY - len(board.inventory), 2)
        self.assertEqual(self.policy._count_recall_scrolls(board), 2)
        self.assertIsNotNone(self.policy._carried_recall_rod(board, charged=True))
        self.assertEqual(self.policy._dungeon_recall_units(board), 2)
        self.assertEqual(self.policy._recall_adequate_line(), 4)
        self.assertFalse(self.policy._recall_adequate(board, ANGBAND_LANDING))

    def test_the_stop_board_departs_by_the_rod(self):
        # Before: (None, town:blocked:repetition) on row 20, the bot halted.
        self.assertEqual(self.result.matched_rows, STOP_ROW)
        self.assertEqual(self.result.first_divergence["row"], STOP_ROW)
        self.assertEqual(self.result.first_divergence["new"], DEPARTURE)
        self.assertIn("<town-end-waived> recall_departure_ready", self.stdout.getvalue())
        self.assertEqual(self.policy._visit_departure_committed,
                         town_terminal.ADOPTION_REFUSED_CAUSE)

    def test_the_boundary_reads_the_visits_waiver(self):
        board = self.boards[STOP_ROW]
        self.assertIn("recall_departure_ready",
                      departure_leaf_classes.waived_for_visit(self.policy))
        self.assertFalse(departure_leaf_classes.boundary_holds(self.policy,
                                                               "recall_departure_ready"))
        self.assertTrue(departure_leaf_classes.boundary_holds(self.policy, "food_ready"))
        self.assertTrue(self.policy._dungeon_entry_allowed(
            board, via_recall=True, minimum=True, destination_depth=ANGBAND_LANDING))
        # An uncommitted departure is held to the line as before.
        committed = self.policy._visit_departure_committed
        self.policy._visit_departure_committed = None
        try:
            self.assertTrue(departure_leaf_classes.boundary_holds(self.policy,
                                                                  "recall_departure_ready"))
        finally:
            self.policy._visit_departure_committed = committed


if __name__ == "__main__":
    unittest.main()
