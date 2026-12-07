"""The stuck count reads an upkeep posted in place of the ladder's stuck answer (upkeep_substitute).

DECLARED CONSTRUCTED: one-cell dungeon boards (tests/test_policy.py ``StuckEscapeTest``'s) and the
reasons set by hand as the decisions left them.  The recorded case is
tests/test_n1c_232_wander_90f_1207_recorded.py (n1-c life-232, Angband 90F, 2026-12-07: the haste
upkeep's dose in place of the stuck escape's melt walk reset the count at 60 every time).
"""
import tests  # noqa: F401 -- isolate live runtime files

from types import SimpleNamespace
import unittest

from tests.policy_fixtures import grid, player

from hengbot import deep_teleport, haste_sustain, upkeep_substitute
from hengbot.model import PLAYER_CLASS_WARRIOR, Position, Snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import STUCK_ESCAPE_LIMIT

DOSE = haste_sustain.REASON + ":absorbed-power"
MELT = deep_teleport.STUCK_MELT_REASON


def dungeon():
    return Snapshot(player(10, 10, class_id=PLAYER_CLASS_WARRIOR), {Position(10, 10): grid(10, 10)},
                    [], floor_key=(1, 90, 0))


def town():
    return Snapshot(player(10, 10, class_id=PLAYER_CLASS_WARRIOR), {Position(10, 10): grid(10, 10)},
                    [], floor_key=(0, 0, 0), town_flag=True)


class NoteTest(unittest.TestCase):
    def policy(self, sequence=5, reason=DOSE):
        return SimpleNamespace(_decision_sequence=sequence, last_reason=reason)

    def test_a_substitute_is_remembered_with_the_ladder_reason(self):
        policy = self.policy()
        upkeep_substitute.note(policy, "8", MELT, "mAw")
        self.assertEqual(getattr(policy, upkeep_substitute.MEMORY), (5, MELT, DOSE))
        policy._decision_sequence = 6
        self.assertEqual(upkeep_substitute.replaced_reason(policy, DOSE), MELT)

    def test_the_ladder_key_posted_is_no_substitute(self):
        policy = self.policy()
        upkeep_substitute.note(policy, "8", MELT, "mAw")
        decided = "8"
        upkeep_substitute.note(policy, decided, MELT, decided)
        self.assertIsNone(getattr(policy, upkeep_substitute.MEMORY))
        upkeep_substitute.note(policy, "8", MELT, None)
        self.assertIsNone(getattr(policy, upkeep_substitute.MEMORY))

    def test_only_the_previous_decision_and_its_own_reason(self):
        policy = self.policy()
        upkeep_substitute.note(policy, "8", MELT, "mAw")
        policy._decision_sequence = 7   # a decision that left before the filters came between
        self.assertIsNone(upkeep_substitute.replaced_reason(policy, DOSE))
        policy._decision_sequence = 6
        self.assertIsNone(upkeep_substitute.replaced_reason(policy, "livelock:seek-window-edge"))
        self.assertIsNone(upkeep_substitute.replaced_reason(policy, ""))


class StreakTest(unittest.TestCase):
    """policy_observation ``_observe`` with the memory a decision's filters left."""

    def observe_after(self, policy, ladder_reason, posted_reason, board):
        policy._decision_sequence += 1          # the decision that was posted
        policy.last_reason = posted_reason
        upkeep_substitute.note(policy, "8", ladder_reason, "mAw")
        policy._decision_sequence += 1          # the next decision observes it
        policy._observe(board)

    def test_a_dose_in_place_of_the_stuck_escape_holds_the_count(self):
        policy = HengbotPolicy()
        policy._stuck_escape_streak = STUCK_ESCAPE_LIMIT
        self.observe_after(policy, MELT, DOSE, dungeon())
        self.assertEqual(policy._stuck_escape_streak, STUCK_ESCAPE_LIMIT)

    def test_a_dose_in_place_of_the_wander_holds_the_count(self):
        policy = HengbotPolicy()
        policy._stuck_escape_streak = 12
        self.observe_after(policy, "stuck:wander", DOSE, dungeon())
        self.assertEqual(policy._stuck_escape_streak, 12)

    def test_a_dose_in_place_of_progress_resets_as_before(self):
        policy = HengbotPolicy()
        policy._stuck_escape_streak = 12
        self.observe_after(policy, "explore", DOSE, dungeon())
        self.assertEqual(policy._stuck_escape_streak, 0)

    def test_a_dose_the_ladder_decided_itself_resets_as_before(self):
        policy = HengbotPolicy()
        policy._stuck_escape_streak = 12
        policy._decision_sequence += 1
        policy.last_reason = DOSE
        upkeep_substitute.note(policy, "mAw", DOSE, "mAw")
        policy._decision_sequence += 1
        policy._observe(dungeon())
        self.assertEqual(policy._stuck_escape_streak, 0)

    def test_town_resets_as_before(self):
        policy = HengbotPolicy()
        policy._stuck_escape_streak = 12
        self.observe_after(policy, MELT, DOSE, town())
        self.assertEqual(policy._stuck_escape_streak, 0)


if __name__ == "__main__":
    unittest.main()
