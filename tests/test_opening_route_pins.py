"""Issue #47: public decisions pin the opening route's return and stop seams."""
import tests  # noqa: F401

from dataclasses import replace
import unittest

from hengbot.policy_opening import OPENING_Q1_RELEASED
from hengbot.model import parse_snapshot
import tests.test_opening_route_recorded as opening_harness


class OpeningRoutePinsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = opening_harness.captured()

    def harness(self):
        harness = opening_harness.OpeningRouteRecordedTest()
        harness.data = self.data
        return harness

    def test_unaffordable_route_releases_the_magic_eater_too(self):
        # Every class is released (n1-a life-543 2026-11-26; the Magic-Eater 2026-11-29,
        # n1-b life-424): the route ends and the ordinary town answers the board.
        policy, raw, _ = self.harness().shopping_case(gold=0)
        raw["store"] = None
        raw["player"]["class_id"] = 16
        board = parse_snapshot(raw, policy._monrace_knowledge)

        key = policy.choose_key(board)

        self.assertNotEqual(policy.last_reason, "quest:blocked:opening-route")
        self.assertIsNotNone(getattr(policy, OPENING_Q1_RELEASED))
        self.assertFalse(policy._opening_q1_active(board))
        self.assertTrue(key, policy.last_reason)

    def test_restarted_income_run_returns_to_the_fixed_route(self):
        # DECLARED CONSTRUCTED from the recorded "throw" Yeek Cave 1F board:
        # the target has gone, the player stands on known upstairs, and HP=250
        # rules out emergency recovery. Q34 reward, protocol and kit are copied.
        # No Q1 funding debt exists: an old ordinary mining/scavenge run must
        # ascend even when it still has supplies and could continue earning.
        for mode in ("mine", "scavenge", None):
            with self.subTest(mode=mode):
                harness = self.harness()
                policy = harness.policy()
                board = harness.seed("throw")
                grids = dict(board.grids)
                grids[board.player.position] = replace(
                    grids[board.player.position], has_up_stairs=True)
                board = replace(
                    board, grids=grids, visible_monsters=[], detected_monsters=[],
                    player=replace(board.player, hp=250, max_hp=250))
                harness.prepare(policy, board)
                policy._fundraising_mode = mode

                key = policy.choose_key(board)

                self.assertEqual((str(key), policy.last_reason),
                                 ("<", "fundraise:ascend"))
                self.assertTrue(policy._returning_to_town)


if __name__ == "__main__":
    unittest.main()
