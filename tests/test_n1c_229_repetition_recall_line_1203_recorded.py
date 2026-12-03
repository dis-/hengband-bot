"""n1-c life-229: the committed departure's recall read refused at the stock target (the second
stop of the class fixed for n1-b life-427, tests/test_n1b_427_rest_recall_line_1203_recorded.py).

n1-c life-229 (Zombie Magic-Eater Lv39, build bot-aaf7a44c4) stopped on 2026-12-03 23:34:30
(turn 3491828) on town:blocked:repetition, 4 seconds after climbing home from its fundraising
dive with 9 Word of Recall scrolls of the 11 it stocks (no actionable supplier, 22,103 gold).  The
visit ran the equipment transaction (take off 'tb' 'ta', wear 'wi', walk Home, deposit 'di2\r',
the deposit-missing leave), stepped off Home's entrance and asked the Home knowledge scan; the
town end then waived the recall top-up at the dive's own line (``<restock-unwaitable> recall
adequate=True``) and committed the departure (cause top-up-adequate), whose recall read the
town-to-dungeon boundary refused at the stock target's return line.  The equipment rows are no
part of the stop: they replay as live.

Fixture ``n1c-229-repetition-recall-line-1203``
(tests/extract_n1c_229_repetition_recall_line_1203_fixture.py): the visit's town-arrival
checkpoint and all 11 journal rows, replayed through the public ``choose_key`` with the live CLI's
rewrites, each step posting the recorded key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1b_427_rest_recall_line_1203_recorded import post, quiet

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-229-repetition-recall-line-1203"
STOP_STEP = 10
STOP = "town:blocked:repetition"


class RepetitionRecallLine229Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.rows.append((index, key, policy.last_reason))
                if index == STOP_STEP:
                    cls.committed = policy._visit_departure_committed
                post(policy, recorded["key"])

    def test_the_recording_is_the_stop(self):
        self.assertEqual(len(self.recorded), STOP_STEP + 1)
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)
        self.assertIsNone(self.recorded[STOP_STEP]["key"])

    def test_the_visit_replays_as_live_up_to_the_stop(self):
        for (index, key, reason), recorded in zip(self.rows[:STOP_STEP], self.recorded):
            self.assertEqual((key, reason), (recorded["key"], recorded["reason"]), index)

    def test_the_committed_departure_reads_the_recall(self):
        _index, key, reason = self.rows[STOP_STEP]
        self.assertEqual(self.committed, "top-up-adequate")
        self.assertEqual(reason, "town:repetition-depart:recall")
        self.assertTrue(key.startswith("r"), key)


if __name__ == "__main__":
    unittest.main()
