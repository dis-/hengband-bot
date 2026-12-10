"""The Black Market tour enters each town's Black Market, also in a fundraising time-pass
(n1-a life-546, 2026-12-10 21:56, build bot-9d069e9e9).

Owner 2026-11-17, verbatim: 「資金10万以上のときはすべての町の闇市を確認するルーティーンもつけたい。」,
「帰還で町に戻るたび」; 2026-11-18 「必要な物は買う」.

Recorded (tests/extract_n1a_546_bm_tour_live_1210_fixture.py): the first return after the
forced-departure fix took the tour's inn legs to Telmora (row 7), town 2 (row 17) and town 3
(row 27), and in none of them entered the Black Market: the character (13.98M gold) was in an
Identify-staff / Word of Recall stock-out fundraising time-pass, whose town need list
(policy_town ``_town_need_candidates``) returns before the ordinary ``black-market`` need.  In
Telmora it visited the General Store and the Temple and the Alchemist, and row 13 ended the town
(``town:entrance-step-off:town:end-step-off``); the read point counted the town as seen.

Now row 13 walks to Telmora's Black Market (``shop:approach``, store 6).

DECLARED CONSTRUCTED: the first board of a new process (``_floor_key`` None, no tour record), as
after the deploy's restart at 21:52, when the visit had no tour at all.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import bm_tour
from hengbot.cli import _handle_owner_retirement
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import STORE_BLACK
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-live-1210" / "n1a-546-2156"
LOG_ONLY = SimpleNamespace(owner_retired_log_only=True, decision_log=None)
TOWN_END_ROW = 13
TELMORA = 1


def post(policy, board, key, visit_before):
    """Post ``key`` as the live CLI does; returns what was posted."""
    key = policy.validate_read_key(board, key)
    key = _handle_owner_retirement(LOG_ONLY, board, key, policy, visit_before)
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
    return key


class BlackMarketTourLive1210RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Rows 0-12 posted as recorded; the policy before Telmora's town end."""
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        # This life's Home history is its own (other n1-a life-546 modules in the process).
        history = Path(scratch.name) / "home-history"
        history.mkdir()
        environment = mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: str(history)})
        environment.start()
        cls.addClassCleanup(environment.stop)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.supplies = {"first": steps[0][1], "end": steps[TOWN_END_ROW][1]}
        cls.arrival = copy.deepcopy(policy)
        cls.mismatches = []
        for row, supply in steps[:TOWN_END_ROW]:
            board = supply()
            before = copy.copy(policy._store_visit)
            key = policy.choose_key(board)
            entry = recorded[row["row"]]
            if (key, policy.last_reason) != (entry["key"], entry["reason"]):
                cls.mismatches.append(row["row"])
            post(policy, board, entry["key"], before)
        cls.before_end = policy
        cls.recorded = recorded

    def test_the_visit_replays_to_telmoras_town_end(self):
        self.assertEqual(self.mismatches, [])
        self.assertEqual(self.recorded[7]["reason"], f"{bm_tour.TRAVEL_REASON}-{TELMORA}")
        self.assertEqual(self.recorded[TOWN_END_ROW]["reason"],
                         "town:entrance-step-off:town:end-step-off")
        tour = bm_tour.record(self.before_end)
        self.assertEqual((tour.armed, tour.seen, tour.arrived, tour.closed),
                         (True, [0], [TELMORA], None))
        self.assertIn(self.before_end._fundraising_mode, {"prepare", "mine", "scavenge"})
        self.assertNotIn(STORE_BLACK, self.before_end._town_store_attempted)

    def test_the_tour_enters_telmoras_black_market(self):
        policy = copy.deepcopy(self.before_end)
        board = self.supplies["end"]()
        policy.choose_key(board)
        self.assertEqual(policy.last_reason, "shop:approach")
        self.assertEqual(policy._shopping_approach_store_type, STORE_BLACK)
        self.assertTrue(bm_tour.market_wanted(policy, board))

    def test_a_new_process_in_town_opens_the_tour(self):
        policy = copy.deepcopy(self.arrival)
        # DECLARED CONSTRUCTED: a new process's state (module docstring).
        policy._bm_tour = None
        policy._floor_key = None
        board = self.supplies["first"]()
        policy.choose_key(board)
        tour = bm_tour.record(policy)
        self.assertIsNotNone(tour)
        self.assertEqual(tour.return_turn, board.turn)
        self.assertTrue(bm_tour.market_wanted(policy, board))


if __name__ == "__main__":
    unittest.main()
