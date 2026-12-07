"""guardian_bounce_fallback: the switch's last answers and the Yeek cave switch's end.

Supervisor 2026-12-07 (n1-b life-435): a guardian bounce with no alternate landing and no rumor
departs to the Yeek cave, else to the no-safe-destination mining set, never the town stop; the
Yeek cave switch ends on every return so the guardian is looked at again.  The recorded incident
is tests/test_n1b_435_guardian_bounce_1207_recorded.py; these are the module's own rules on the
constructed board of tests/test_top_stops_guardian.py (its scene: the Yeek cave, dungeon 2, is the
bounced dungeon, its 13F landing a blocked guardian floor).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from dataclasses import replace

from hengbot import guardian_bounce_fallback, guardian_rumor
from hengbot.model import DUNGEON_YEEK_CAVE
import tests.test_top_stops_guardian as top_stops

ORC_CAVE = 3


class GuardianBounceFallbackTest(unittest.TestCase):
    def scene(self, **kwargs):
        return top_stops.TopStopsGuardianTest("test_public_rumor_funds_use_existing_reserve").scene(**kwargs)

    def yeek_switch(self):
        policy, board = self.scene()
        # DECLARED CONSTRUCTED: the guardian valve's Yeek cave switch (what ``switch`` leaves).
        policy._alternate_dungeon = DUNGEON_YEEK_CAVE
        policy._alternate_dungeon_reason = "guardian_valve"
        policy._target_dungeon_id = DUNGEON_YEEK_CAVE
        return policy, board

    def test_settle_ends_the_yeek_switch_only_on_the_town_board_after_a_dive(self):
        policy, board = self.yeek_switch()
        self.assertTrue(guardian_bounce_fallback.holds_yeek(policy))
        self.assertFalse(guardian_bounce_fallback.settle(policy, board, False))
        self.assertTrue(guardian_bounce_fallback.holds_yeek(policy))
        floor = replace(board, town_flag=False, floor_key=(DUNGEON_YEEK_CAVE, 5, 0))
        self.assertFalse(guardian_bounce_fallback.settle(policy, floor, True))
        self.assertTrue(guardian_bounce_fallback.holds_yeek(policy))
        self.assertTrue(guardian_bounce_fallback.settle(policy, board, True))
        self.assertFalse(guardian_bounce_fallback.holds_yeek(policy))
        self.assertNotEqual(policy._alternate_dungeon_reason, "guardian_valve")

    def test_settle_leaves_other_switches(self):
        for alternate, reason in ((ORC_CAVE, "guardian_valve"),
                                  (DUNGEON_YEEK_CAVE, "deepest_destination"),
                                  (DUNGEON_YEEK_CAVE, "safe_fallback")):
            with self.subTest(alternate=alternate, reason=reason):
                policy, board = self.scene()
                policy._alternate_dungeon = alternate
                policy._alternate_dungeon_reason = reason
                self.assertFalse(guardian_bounce_fallback.holds_yeek(policy))
                self.assertFalse(guardian_bounce_fallback.settle(policy, board, True))
                self.assertEqual((policy._alternate_dungeon, policy._alternate_dungeon_reason),
                                 (alternate, reason))

    def test_switch_opens_the_mining_set_when_the_yeek_cave_is_refused(self):
        # The Yeek cave is the bounced dungeon: its landing is the blocked guardian floor.
        policy, board = self.scene()
        board = replace(board, quests=top_stops.BEFORE_Q2)
        self.assertTrue(policy._guardian_floor_blocked(board, DUNGEON_YEEK_CAVE, 13))
        self.assertIsNone(policy._pick_alternate_dungeon(
            board, guardian_bounced_dungeon=DUNGEON_YEEK_CAVE, allow_yeek_cave=True))
        self.assertTrue(guardian_bounce_fallback.switch(policy, board, DUNGEON_YEEK_CAVE))
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertIsNone(policy._alternate_dungeon)
        self.assertIsNone(policy._town_blocked_reason)

    def test_an_open_mining_set_takes_no_guarded_landing_for_its_recall(self):
        # The set owns the departure (its walk-in); the read point neither switches again
        # nor stops on the refused landing.
        policy, board = self.scene(landing=21)
        guardian_bounce_fallback.switch(policy, board, DUNGEON_YEEK_CAVE)
        self.assertEqual(policy._fundraising_mode, "prepare")
        policy.choose_key(replace(board, turn=board.turn + 1))
        self.assertFalse(policy.last_reason.startswith("town:blocked"), policy.last_reason)
        self.assertNotEqual(policy.last_reason, "town:unsafe-recall-fallback")
        self.assertIsNone(policy._town_blocked_reason)
        self.assertFalse(guardian_rumor.pending(policy))
        self.assertEqual(policy._fundraising_mode, "prepare")


if __name__ == "__main__":
    unittest.main()
