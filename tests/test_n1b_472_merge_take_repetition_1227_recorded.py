"""A Home take that piles onto a carried stack is progress: the walk back from it is no town
repetition (n1-b life-472, 2026-12-27 05:49:25, build bot-865042405, town:blocked:repetition; the
same stop at 05:39:52).

Lv42 Warrior-Mage, pack 21 of 23, gold 48,427.  After its last purchase the visit walked from the
Temple to the Black Market (22 decisions), to the Home for one Potion of Healing (43) and back toward
the Black Market (28), step by step.  The take piled onto the carried Potions of Healing, so neither
the gold nor the stack count moved, and the 96th decision read as a cycle: town:cycle-break and, on
the next board, the stop.

1. The recorded visit replays up to the board of that cycle-break, which is now the walk's next step.
2. The visit from there, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only), buys the next Potion of Healing and commits its departure.  The
   inn's leg to the wand tower that follows is not simulated.
3. The transfer count only grows, once per kind and direction: a loop cannot keep resetting on it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import home_round_trip
from hengbot.model import STORE_BLACK, STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-merge-take-repetition-1227"
CYCLE_BREAK = "town:cycle-break"
LIMIT = 60


class MergedTakeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.addClassCleanup(holder.cleanup)
        # The recorded pack kept the books and scrolls the Home takes since 2026-12-27 (their visit is
        # tests/test_n1b_472_pack_full_churn_1227_recorded.py); held off: this pins the merged take.
        cls.enterClassContext(held_off())
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        policy, cls.journal, steps = load(FIXTURE, scratch, driver=driver)
        cls.stop = next(index for index, row in enumerate(cls.journal)
                        if row["reason"] == CYCLE_BREAK)
        cls.differ = []
        for index, (row, supply) in enumerate(steps[:cls.stop]):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            if (key, policy.last_reason) != (row["key"], row["reason"]):
                cls.differ.append((index, row["key"], row["reason"], key, policy.last_reason))
            post(policy, row["key"])
        steps[cls.stop][1]()
        # The Home page the visit saw last; the visit asked for no Home list (DECLARED CONSTRUCTED).
        home = [store for row in cls.journal[:cls.stop] for line in [*row["inputs"], row["line"]] if line
                if (store := json.loads(line).get("store")) and store["store_type"] == STORE_HOME][-1]
        cls.visit = TownVisit(
            policy, json.loads(cls.journal[cls.stop]["line"]),
            pages=json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes())),
            shelf=home["items"], home_answer=None, driver=driver, scratch=scratch)
        for _ in range(LIMIT):
            if policy._visit_departure_committed:
                break
            cls.visit.run(1)
        cls.committed = policy._visit_departure_committed

    def test_the_recorded_visit_replays(self):
        self.assertEqual(self.differ, [])
        self.assertEqual(self.journal[self.stop + 1]["reason"], "town:blocked:repetition")

    def test_the_walk_back_goes_on(self):
        self.assertEqual(self.visit.rows[0][1], "shop:approach")

    def test_the_visit_departs(self):
        self.assertTrue(self.committed, self.visit.rows[-5:])
        self.assertEqual([event[:2] for event in self.visit.events], [("buy", STORE_BLACK)])
        self.assertFalse([row for row in self.visit.rows
                          if row[1] == CYCLE_BREAK or "town:blocked" in row[1]])


class TransferCountTest(unittest.TestCase):
    def test_a_repeated_transfer_counts_once(self):
        policy = SimpleNamespace(_town_visit_epoch=1)
        potion = ("体力回復の薬", 75, 37)
        for _ in range(3):
            home_round_trip.note(policy, potion, home_round_trip.WITHDRAW)
        self.assertEqual(home_round_trip.transfers_made(policy), 1)
        home_round_trip.note(policy, potion, home_round_trip.DEPOSIT)
        self.assertEqual(home_round_trip.transfers_made(policy), 2)
        policy._town_visit_epoch = 2
        self.assertEqual(home_round_trip.transfers_made(policy), 0)


if __name__ == "__main__":
    unittest.main()
