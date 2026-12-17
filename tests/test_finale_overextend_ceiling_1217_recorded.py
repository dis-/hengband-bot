"""The finale's expedition is no over-extension evidence, and the finale keeps Angband's 95F
(finale-overextend-ceiling-1217).

The incident (n1-d life-012, Zombie Magic-Eater CL50, bot-14195d8ae, 2026-12-17, decision rows
only, no checkpoint): the finale's conditions met, the phase at its recall step (``lifted``), the
conquest target sent the expedition to dungeons 14 and 12; ``over_extended_dive_streak`` went
1-4 on the town boards 11:25:00-11:30:27 (dungeon 12, 65F, kept 0-1, emergencies 3-8), the fifth
was the expedition's Angband 95F dive (11:31:50-11:32:12, kept 0, emergencies 6).  At 11:32:41
``overextend_ceiling.trip`` lowered the cap to 85, and at 11:33:12 a bought Scroll of Reset Recall
set Angband's 95F to 85F ('ria85').

Recorded board: the town-arrival checkpoint of n1-b life-423 (tests/fixtures/n1b-423-90f-churn-1129,
2026-11-29 14:21:13, a held Klackon Magic-Eater, Angband saved 90F) whose row 0 ends a dive of 18
emergency *Destruction* decisions and 4 kept items -- the same judgement and the same ``trip`` on
the same town board as n1-d's.  No n1-d checkpoint exists, so each case below DECLARES what it
constructs on that recorded board (the finale's phase, the dive's dungeon, the saved depth).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (angband_cap, angband_finale, escape_count, finale_prep, over_extension,
                     overextend_ceiling, reset_recall)
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-90f-churn-1129"
RECORDED_DESTRUCTIONS = 18
SAVED = 90
FINALE_SAVED = 95
N1D_CEILING = 85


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


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call(*args)


class FinaleOverextendCeilingTest(unittest.TestCase):
    def arrival(self):
        """The recorded arrival policy (before row 0) with the streak one dive short of the limit
        and the dive's recorded emergency *Destruction* total (the 423 test's declaration)."""
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, _journal, steps = load(FIXTURE, Path(scratch.name))
        policy._target_empty_dives = overextend_ceiling.HELD_DIVE_LIMIT - 1
        setattr(policy, escape_count.TOTAL, RECORDED_DESTRUCTIONS)
        return policy, steps[0][1]

    def expedition(self, policy):
        """DECLARED CONSTRUCTED: the dive ending on row 0 was the finale's expedition -- the phase's
        mark as finale_prep ``observe`` holds it on a dungeon board (``lifted``, step done)."""
        held = finale_prep.phase(policy)
        held.lifted, held.step, held.in_town = True, finale_prep.DONE, False

    def test_the_arrival_drops_lifted_before_the_dive_is_judged(self):
        # Cause (1): the town arrival that ends the expedition resets the phase (finale_prep
        # ``observe`` in policy ``choose_key``) before ``_observe`` judges the dive, so the
        # judgement cannot read ``lifted`` on that board; the dive below still counts.
        policy, supply = self.arrival()
        self.expedition(policy)
        post(policy, decide(policy, supply())[0])
        self.assertFalse(finale_prep.lifted(policy))
        self.assertEqual(overextend_ceiling.ceiling(policy), SAVED - overextend_ceiling.CLIMB_FLOORS)

    def test_an_expedition_dive_is_no_evidence(self):
        policy, supply = self.arrival()
        self.expedition(policy)
        # The mark is taken on a board of the dive while ``lifted`` holds (policy_observation).
        over_extension.note_board(policy)
        post(policy, decide(policy, supply())[0])
        self.assertEqual(policy._target_empty_dives, overextend_ceiling.HELD_DIVE_LIMIT - 1)
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        self.assertEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), SAVED)

    def test_another_dungeons_dive_does_not_advance_a_held_characters_streak(self):
        policy, supply = self.arrival()
        board = supply()
        other = self.other_dungeon(policy, board)
        # DECLARED CONSTRUCTED: the dive ending on row 0 was of ``other`` (the conquest target, as
        # n1-d's four dungeon-12 dives), not of Angband; the recorded evidence is unchanged.
        policy._dive_dungeon = other
        policy._target_dungeon_id = other
        post(policy, decide(policy, board)[0])
        self.assertEqual(policy._target_empty_dives, overextend_ceiling.HELD_DIVE_LIMIT - 1)
        self.assertIsNone(overextend_ceiling.ceiling(policy))

    def other_dungeon(self, policy, board):
        """An entered dungeon other than Angband the town admits as a destination."""
        for dungeon_id in sorted(board.dungeon_recall_depths):
            if dungeon_id != DUNGEON_ANGBAND and quiet(policy._destination_allowed, board, dungeon_id):
                return dungeon_id
        self.fail("the recorded board admits no other dungeon")

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: Angband's saved depth set to the finale's 95F
    def finale_board(self, policy, supply):
        """DECLARED CONSTRUCTED: Angband saved at the finale's 95F, and no speed ceiling (the
        finale's +25 is met; n1-b 423's +14 held it under 90F)."""
        policy._angband_speed_ceiling = None
        board = supply()
        return replace(board, dungeon_recall_depths={**board.dungeon_recall_depths,
                                                     DUNGEON_ANGBAND: FINALE_SAVED})

    def test_the_phase_keeps_the_cap(self):
        policy, supply = self.arrival()
        board = self.finale_board(policy, supply)
        # DECLARED CONSTRUCTED: the phase entered on this arrival (n1-d at 11:32:41: idle, then
        # home and check), the streak at the limit (n1-d's 5).
        finale_prep.phase(policy).step = finale_prep.HOME
        policy._target_empty_dives = overextend_ceiling.HELD_DIVE_LIMIT
        self.assertFalse(quiet(overextend_ceiling.trip, policy, board))
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        self.assertEqual(policy._target_empty_dives, 0)
        self.assertFalse(reset_recall.wanted(policy, board))

    def test_the_finale_conditions_lift_a_lowered_cap(self):
        policy, supply = self.arrival()
        board = self.finale_board(policy, supply)
        # DECLARED CONSTRUCTED: a cap lowered before (n1-d's 85), and the town board's readiness
        # met (the supplies owned and the owned equipment's row ready) with the phase idle.
        policy._overextend_ceiling = N1D_CEILING
        held = angband_finale.memory(policy)
        held.supplied = True
        held.report = {"equipment_owned": {"missing": [], "ready": True}}
        self.assertTrue(quiet(overextend_ceiling.settle, policy, board))
        self.assertIsNone(overextend_ceiling.ceiling(policy))
        self.assertFalse(reset_recall.wanted(policy, board))
        # Without the equipment the conditions are not met: the lowered cap stays (as before).
        policy._overextend_ceiling = N1D_CEILING
        held.report = {"equipment_owned": {"missing": ["speed"], "ready": False}}
        self.assertFalse(quiet(overextend_ceiling.settle, policy, board))
        self.assertTrue(reset_recall.wanted(policy, board))

    def test_a_held_angband_dive_still_lowers_the_cap(self):
        # Not the finale's: the n1-b life-423 churn is unchanged (test_n1b_423_90f_churn_1129).
        policy, supply = self.arrival()
        post(policy, decide(policy, supply())[0])
        self.assertEqual(overextend_ceiling.ceiling(policy), SAVED - overextend_ceiling.CLIMB_FLOORS)


if __name__ == "__main__":
    unittest.main()
