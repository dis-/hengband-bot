"""A Ring of Speed hunt floor is explored whatever its feeling (n1-b life-423, 2026-11-29).

Owner 2026-11-29: 「破壊を使ったフロアの探索がすぐ終わると言っているが、私が確認したところフロアの未探索
領域がたっぷりあり、なぜ帰還したのか明確ではない」.  The supervisor's 2026-11-28 rule (a hunt floor's
feeling of 8-10 ruled the Ring of Speed out and ended the floor at once) recalled n1-b life-423
from Angband 90F 150-200 decisions in, the map mostly unexplored; it is withdrawn.

Recorded (tests/extract_n1b_423_90f_feeling_1129_fixture.py, ``n1b-423-90f-feeling-1129``): the
town-arrival checkpoint of 15:25:05 JST (Klackon Magic-Eater CL41, HP 741, worn speed +14, the
speed ceiling 90F), its 27 journal rows up to the Word of Recall to Angband, then the snapshot
log's player-turn boards of the 90F floor of 15:25:14-15:25:43.  Live, the known feeling became 8
at turn 8351255 and the bot turned to the return at once (``return:seek-loot``); at 8351418 it read
Word of Recall (``rf``, ``return:recall``, explored-dead-end-floor) with 1,959 cells known, 90
visited, 98 open frontiers, 7 remembered piles and two known stairs down.

DECLARED CONSTRUCTED: the snapshot log keeps no operation receipt, so each board after a posted key
carries ``_completed_operation_owner`` = the previous decision's reason (as the executor's receipt
does), which lets a cast Magic-Eater power count as used.  The policy's own keys are posted; the
boards are the recorded ones.  The replay reproduces the live decisions with the 2026-11-28 rule
in place (``return:seek-loot`` from 8351255, ``rf`` at 8351418).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_cap, explored_floor
from hengbot.model import DUNGEON_ANGBAND, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-90f-feeling-1129"
FEELING_KNOWN = 8351255   # live: ('1', 'return:seek-loot'), the feeling 8 first known
RECALL = 8351418          # live: ('rf', 'return:recall'), trigger explored-dead-end-floor
CEILING = 90


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class Feeling90F423RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        last = (None, None)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            for _recorded, supply in steps:
                key = policy.choose_key(supply())
                post(policy, key)
                last = (key, policy.last_reason)
        cls.town_departure = last
        raws = [json.loads(line) for line in
                lzma.decompress((FIXTURE / "boards.jsonl.xz").read_bytes()).decode("utf-8").splitlines()
                if line.strip()]
        cls.decided = {}
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            for raw in raws:
                if raw["turn"] > RECALL:
                    break
                if last[0]:
                    raw["_completed_operation_owner"] = last[1]
                board = policy.with_known_skill_exp(parse_snapshot(raw, policy._monrace_knowledge))
                key = policy.choose_key(board)
                post(policy, key)
                last = (key, policy.last_reason)
                cls.decided[raw["turn"]] = (key, policy.last_reason, board)
        cls.policy = policy

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_town_visit_ends_in_the_recall_wait(self):
        self.assertEqual(self.town_departure, ("R&\r", "town:wait-recall"))

    def test_the_floor_is_a_hunt_floor_of_feeling_8(self):
        _key, _reason, board = self.decided[RECALL]
        self.assertEqual(board.floor_key, (DUNGEON_ANGBAND, CEILING, 0))
        self.assertEqual(board.feeling, 8)
        self.assertEqual(angband_cap.speed_ceiling(self.policy, board), CEILING)
        self.assertTrue(angband_cap.ring_hunt_floor(self.policy, board))

    def test_the_known_feeling_does_not_start_the_return(self):
        key, reason, _board = self.decided[FEELING_KNOWN]
        self.assertFalse(reason.startswith("return:"), (key, reason))
        for turn, (key, reason, _board) in self.decided.items():
            self.assertFalse(reason.startswith("return:"), (turn, key, reason))

    def test_the_recorded_recall_board_explores(self):
        key, reason, board = self.decided[RECALL]
        self.assertNotEqual(key, "rf")
        self.assertNotEqual(reason, explored_floor.REASON)
        self.assertIn(reason, ("explore", "seek-loot", "pickup"), key)
        self.assertNotEqual(self.policy._last_return_trigger, explored_floor.TRIGGER)
        self.assertFalse(explored_floor.explored(self.policy, board, exhausted=True))
        self.assertFalse(self.policy._returning_to_town)


if __name__ == "__main__":
    unittest.main()
