"""The town end's forced departure tours the Black Markets too (n1-a life-546, 2026-12-10).

Owner 2026-11-17, verbatim: 「資金10万以上のときはすべての町の闇市を確認するルーティーンもつけたい。」,
「帰還で町に戻るたび」; 2026-11-18 「必要な物は買う」 (no *Destruction* at 50F+ is itself a defect).

Recorded: n1-a life-546's return by Word of Recall from the Mountain 45F on 2026-12-10 19:46:49
(Rogue Lv50, 13,919,544 gold, no Staff of *Destruction* carried or at Home;
tests/extract_n1a_546_bm_tour_forced_1210_fixture.py).  Every row replays as recorded up to
row 31, where the town end committed a forced departure (top-ups short: Word of Recall, the
Identify staff, free pack slots) and read the recall (``rkj``,
``town:repetition-depart:recall``) without asking the Black Market tour: the tour record stayed
undecided (``armed`` None), as on every return of that life since 2026-12-06.

Now row 31 takes the inn to Telmora (town 1), the one other town whose Black Market can have
restocked since it was last seen (its page of turn 19,060,994 is past the 10,000-turn window;
towns 2 and 3 were seen at 19,064,676 and 19,067,692 and are passed over, bm_tour
``_market_unrestocked``).

DECLARED CONSTRUCTED: row 31's board with Telmora's Black Market page seen one turn ago.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import bm_tour
from hengbot.cli import _handle_owner_retirement
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import STORE_BLACK, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-forced-1210" / "n1a-546-1946"
LOG_ONLY = SimpleNamespace(owner_retired_log_only=True, decision_log=None)
READ_ROW = 31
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


class BlackMarketTourForcedDeparture1210RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Rows 0-30 posted as recorded; the policy before the read row."""
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        # This life's Home history is its own: another recorded n1-a life-546 module in the same
        # test process (an earlier, shorter history) must not meet it.
        history = Path(scratch.name) / "home-history"
        history.mkdir()
        environment = mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: str(history)})
        environment.start()
        cls.addClassCleanup(environment.stop)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.mismatches = []
        for row, supply in steps[:READ_ROW]:
            board = supply()
            before = copy.copy(policy._store_visit)
            key = policy.choose_key(board)
            entry = recorded[row["row"]]
            if (key, policy.last_reason) != (entry["key"], entry["reason"]):
                cls.mismatches.append(row["row"])
            post(policy, board, entry["key"], before)
        cls.before_read = policy
        cls.recorded = recorded
        cls.read_raw = json.loads(recorded[READ_ROW]["line"])

    def policy(self):
        return copy.deepcopy(self.before_read)

    def board(self, policy):
        return parse_snapshot(copy.deepcopy(self.read_raw), policy._monrace_knowledge)

    def test_the_visit_replays_to_the_forced_departure(self):
        self.assertEqual(self.mismatches, [])
        entry = self.recorded[READ_ROW]
        self.assertEqual((entry["key"], entry["reason"]), ("rkj", "town:repetition-depart:recall"))
        self.assertGreaterEqual(self.read_raw["player"]["gold"], bm_tour.MIN_GOLD)
        self.assertIsNone(bm_tour.record(self.before_read).armed)

    def test_the_forced_departure_takes_the_inn_to_a_restocked_market(self):
        policy = self.policy()
        board = self.board(policy)
        before = copy.copy(policy._store_visit)
        key = policy.choose_key(board)
        # The town end committed the forced departure on this board, as recorded.
        self.assertEqual(policy._town_blocked_reason, "repetition")
        self.assertTrue(policy._visit_departure_committed)
        self.assertEqual(policy.last_reason, f"{bm_tour.TRAVEL_REASON}-{TELMORA}")
        self.assertEqual(post(policy, board, key, before), key)
        tour = bm_tour.record(policy)
        self.assertEqual((tour.armed, tour.why, tour.origin, tour.seen, tour.target, tour.closed),
                         (True, "gold", 0, [0], TELMORA, None))
        self.assertTrue(bm_tour.holds_town(policy, board))

    def test_markets_not_restocked_the_read_goes_on(self):
        policy = self.policy()
        board = self.board(policy)
        # DECLARED CONSTRUCTED: Telmora's Black Market seen one turn ago (towns 2 and 3 already
        # inside their windows on the recorded board).
        pages = policy._in_store_attribute("_shelf_evidence")["pages"]
        pages[(TELMORA, STORE_BLACK)] = {**pages[(TELMORA, STORE_BLACK)],
                                         "turn": board.turn - 1, "window": board.turn - 1}
        entry = self.recorded[READ_ROW]
        key = policy.choose_key(board)
        self.assertEqual((key, policy.last_reason), (entry["key"], entry["reason"]))
        tour = bm_tour.record(policy)
        self.assertEqual((tour.armed, tour.closed), (True, bm_tour.UNRESTOCKED_CLOSE))
        # Closed for this return: the next board (the read awaits its countdown) does not reopen it.
        policy.choose_key(board)
        self.assertFalse(policy.last_reason.startswith(bm_tour.TRAVEL_REASON), policy.last_reason)
        self.assertEqual(tour.closed, bm_tour.UNRESTOCKED_CLOSE)


if __name__ == "__main__":
    unittest.main()
