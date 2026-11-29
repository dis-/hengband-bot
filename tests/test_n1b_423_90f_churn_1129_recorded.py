"""Fruitless one-floor 90F dives lower a held character's Angband cap (n1-b life-423).

Recorded (tests/extract_n1b_423_90f_churn_1129_fixture.py, ``n1b-423-90f-churn-1129``): the
town-arrival checkpoint of 2026-11-29 14:21:13 (Klackon Magic-Eater CL41, HP 741, worn speed +14,
Angband's saved recall depth 90, the speed ceiling 90F).  The dive that ends on row 0 was one of
the churn's one-floor 90F dives (14:20:05-14:21:13): 4 items kept, 18 emergency *Destruction*
decisions, no escape counted.  Row 102 read Word of Recall to Angband (``rga``), which landed on
90F again; the streak (``_target_empty_dives``) was 1.

DECLARED CONSTRUCTED: the arrival policy was pickled by a build that did not count an emergency
*Destruction* as over-extension evidence, so the dive's total (escape_count ``TOTAL``) is set to
the recorded 18, and the streak before the dive to the dives recorded before it (the qualifying
dives of 14:13:13-14:19:36, more than ``HELD_DIVE_LIMIT``; the test sets ``HELD_DIVE_LIMIT - 1``
so that this dive is the one that reaches the limit).  The 80F and 90F boards of
``test_the_landing_is_climbed_to_the_lowered_cap`` move the recall board's floor only.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_cap, escape_count, overextend_ceiling
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-90f-churn-1129"
RECALL_ROW = 102
RECALL = ("rga", "town:recall-to-angband")
RECORDED_DESTRUCTIONS = 18
SAVED = 90


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


class Churn423RecordedTest(unittest.TestCase):
    def replay(self, streak, total, rows=1):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, journal, steps = load(FIXTURE, Path(scratch.name))
        self.assertEqual((journal[RECALL_ROW]["key"], journal[RECALL_ROW]["reason"]), RECALL)
        self.assertEqual(policy._target_empty_dives, 1)
        policy._target_empty_dives = streak
        setattr(policy, escape_count.TOTAL, total)
        board = None
        for recorded, supply in steps[:rows]:
            board = supply()
            key, _reason = decide(policy, board)
            post(policy, key)
        return policy, board, steps

    def test_the_limit_lowers_the_cap(self):
        policy, board, _steps = self.replay(overextend_ceiling.HELD_DIVE_LIMIT - 1,
                                            RECORDED_DESTRUCTIONS)
        self.assertEqual(board.dungeon_recall_depths[DUNGEON_ANGBAND], SAVED)
        self.assertEqual(policy._dive_kept_loot, 4)
        self.assertEqual(overextend_ceiling.ceiling(policy),
                         SAVED - overextend_ceiling.CLIMB_FLOORS)
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 80)
        self.assertEqual(policy._target_empty_dives, 0)

    def test_the_departure_still_recalls_to_angband(self):
        policy, _board, steps = self.replay(overextend_ceiling.HELD_DIVE_LIMIT - 1,
                                            RECORDED_DESTRUCTIONS, rows=RECALL_ROW)
        reasons = []
        for _recorded, supply in steps[RECALL_ROW:RECALL_ROW + 1]:
            reasons.append(decide(policy, supply()))
        self.assertEqual(reasons[-1], RECALL)
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 80)

    def test_the_landing_is_climbed_to_the_lowered_cap(self):
        policy, board, _steps = self.replay(overextend_ceiling.HELD_DIVE_LIMIT - 1,
                                            RECORDED_DESTRUCTIONS)
        landing = replace(board, floor_key=(DUNGEON_ANGBAND, SAVED, 0), town_flag=False)
        self.assertTrue(angband_cap.climbing(landing, policy))
        lowered = replace(board, floor_key=(DUNGEON_ANGBAND, 80, 0), town_flag=False)
        self.assertFalse(angband_cap.climbing(lowered, policy))
        self.assertTrue(angband_cap.capped(lowered, 81, policy))
        observation = {"floor": {"dungeon_id": DUNGEON_ANGBAND, "level": 80, "quest_id": 0},
                       "progress": {"dungeon_recall_depths": {str(DUNGEON_ANGBAND): SAVED}}}
        self.assertTrue(angband_cap.reset_recall_depth(
            observation, deepest=angband_cap.cap(DUNGEON_ANGBAND, policy)))
        # The reset done, the next town board lifts the lowered cap: the dives land on 80F and
        # go down by the stairs to the speed ceiling again.
        reset = replace(board, dungeon_recall_depths={**board.dungeon_recall_depths,
                                                      DUNGEON_ANGBAND: 80})
        self.assertTrue(overextend_ceiling.settle(policy, reset))
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), SAVED)

    def test_below_the_limit_the_streak_is_kept(self):
        # The streak of a held character is no longer reset at EMPTY_DIVE_LIMIT (3).
        policy, _board, _steps = self.replay(2, RECORDED_DESTRUCTIONS)
        self.assertEqual(policy._target_empty_dives, 3)
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), SAVED)

    def test_a_dive_without_emergencies_holds_the_streak(self):
        policy, _board, _steps = self.replay(overextend_ceiling.HELD_DIVE_LIMIT - 1, 0)
        self.assertEqual(policy._target_empty_dives, overextend_ceiling.HELD_DIVE_LIMIT - 1)
        self.assertIsNone(overextend_ceiling.ceiling(policy))


if __name__ == "__main__":
    unittest.main()
