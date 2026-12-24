"""A question about an assumed purse leaves the visit's settled Home settled (n1-b life-472,
2026-12-24 05:38:42 and 06:13:14, town:blocked:stage-deadline:home).

n1-b life-472 (Amberite Warrior-Mage Lv26, 3,922 gold) entered the Home 21 times at one gold, pack
and listing: every page closed as home:identify-staff-reserve-no-pack-space and the town plan's
stop [Home] walked back in.  ``_note_home_entry`` settled the Home at each second entry, and no
route walks into a settled Home (``_store_observed_unavailable``), but the settlement was gone on
the next outside board: the shelf evidence asks what a boundless purse would buy
(``_shelf_evidence_entry``, a board with 1,000,000,000 gold), that dry run reads
``_town_space_deposit_actionable`` -> ``_store_settled_for_visit`` (a reader since fb45e75680,
2026-12-23), and the answer for the assumed gold DROPPED the count.

Fix: the Home's answer is an answer only; the next entry at another state restarts the count.

Recorded (tests/extract_n1b_472_settled_home_1224_fixture.py): the visit's rows 0-145 through the
public ``choose_key`` as the soak CLI ran, each acknowledged with the recorded key.

DECLARED: the checkpoint is rebuilt from the process's decision log and responses, not saved by the
live process (the capture holds no restorable policy).  The rebuilt policy's own keys differ from
the recording in this visit, so the keys are not compared; the test reads what the settled-Home
rule answers on the recorded boards.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-settled-home-1224"
SECOND_ENTRY = 130   # the Home's second entry at one gold, pack and listing
NO_ROOM = "home:identify-staff-reserve-no-pack-space"


class N1b472SettledHome1224RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        policy, cls.journal, steps = load(FIXTURE, scratch, driver=driver)
        cls.policy = policy
        cls.outside = []
        cls.entries = []
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                driver(policy, board, policy.choose_key(board))
            if row["row"] >= SECOND_ENTRY:
                if board.store is None:
                    cls.outside.append((
                        row["row"], policy._store_settled_for_visit(STORE_HOME, board),
                        policy._store_observed_unavailable(STORE_HOME, "home-errand", True, board)))
                    cls.board = board
                else:
                    cls.entries.append((row["row"], board.player.gold,
                                        tuple(map(repr, board.inventory)),
                                        tuple(map(repr, board.store.items))))
            post(policy, row["key"])

    def test_record(self):
        rows = [entry[0] for entry in self.entries]
        self.assertEqual(rows, [130, 133, 136, 139, 142, 145])
        self.assertEqual({self.journal[row]["reason"] for row in rows}, {NO_ROOM})
        self.assertEqual(len({entry[1:] for entry in self.entries}), 1)
        self.assertEqual(self.entries[0][1], 3922)
        # The walk back in the settlement should have refused.
        self.assertEqual([self.journal[row - 1]["reason"] for row in rows[1:]],
                         ["shop:approach"] * 5)

    def test_the_home_stays_settled_on_every_outside_board(self):
        self.assertEqual(len(self.outside), 10)
        self.assertEqual([row for row, settled, _refused in self.outside if not settled], [])

    def test_no_route_walks_into_it(self):
        self.assertEqual([row for row, _settled, refused in self.outside if not refused], [])

    def test_an_assumed_or_another_board_is_not_settled_and_drops_nothing(self):
        policy, board = self.policy, self.board
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the last outside board with the purse the shelf
        # evidence assumes (policy_shop ``_shelf_evidence_entry`` makes this very board), and with one
        # stack less, as a sale would leave it.
        rich = replace(board, player=replace(board.player, gold=1_000_000_000))
        other = replace(board, inventory=board.inventory[1:])
        self.assertFalse(policy._store_settled_for_visit(STORE_HOME, rich))
        self.assertFalse(policy._store_settled_for_visit(STORE_HOME, other))
        self.assertTrue(policy._store_settled_for_visit(STORE_HOME, board))


if __name__ == "__main__":
    unittest.main()
