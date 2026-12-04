"""scripts/deep_t1_mover_lint.py: a new mover that walks for a known T1, a fetch or the stairs
without asking the one verdict fails; the current tree passes."""
import tests  # noqa: F401 -- isolate live runtime files

import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "deep_t1_mover_lint.py"
SPEC = importlib.util.spec_from_file_location("deep_t1_mover_lint", SCRIPT)
lint = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lint)

NEW_MOVER = '''
REASON = "sensed-t1:" + "approach-somewhere"


def walk(policy, snapshot, step):
    policy.last_reason = REASON
    return policy._step_toward(snapshot, step)


def asks(policy, snapshot, step):
    if not deep_t1_verdict.loot_first(policy, snapshot):
        return None
    policy.last_reason = "destruction-loot:" + "fetch"
    return policy._step_toward(snapshot, step)


def unwatched(policy, snapshot, step):
    policy.last_reason = "explore"
    return policy._step_toward(snapshot, step)


def waits(policy, snapshot):
    policy.last_reason = "deep-t1:" + "new-wait"
    return search_ban.wait_key(snapshot)
'''


class DeepT1MoverLintTest(unittest.TestCase):
    def test_the_tree_passes(self):
        self.assertEqual(lint.main(), 0)

    def test_a_new_mover_without_the_verdict_fails(self):
        with TemporaryDirectory() as directory:
            Path(directory, "new_mover.py").write_text(NEW_MOVER, encoding="utf-8")
            with mock.patch.object(lint, "SOURCE", Path(directory)):
                found = lint.movers()
        self.assertEqual(found, {"new_mover.py:walk": False, "new_mover.py:asks": True})

    def test_the_walk_without_the_turnback_guard_fails(self):
        self.assertTrue(lint.guarded())
        with TemporaryDirectory() as directory:
            path = Path(directory, "policy_navigation.py")
            path.write_text("def _step_toward(self, snapshot, step):\n"
                            "    return deep_detection_rod.step_key(self, snapshot, step)\n",
                            encoding="utf-8")
            with mock.patch.object(lint, "WALK", (path, "_step_toward")):
                self.assertFalse(lint.guarded())
                self.assertEqual(lint.main(), 1)

    def test_a_new_wait_without_its_stationary_row_fails(self):
        with TemporaryDirectory() as directory:
            Path(directory, "new_mover.py").write_text(NEW_MOVER, encoding="utf-8")
            with mock.patch.object(lint, "SOURCE", Path(directory)):
                self.assertEqual(lint.waiters(), {"new_mover.py:waits": {"deep-t1:new-wait"}})
                self.assertEqual(lint.main(), 1)

    def test_the_verdicts_recall_wait_is_held_by_the_loop_guard(self):
        # n1-c life-227 (Angband 75F, 2026-12-01 08:30:22): 38 deep-t1:recall-wait on (17,94)
        # stopped as loop-detected; the wait is emitted only while player.recalling.
        from hengbot import reasons
        # The pack's choke hold is watched too since 2026-12-04 (``melee:choke``): its wait
        # ``melee:choke-hold`` is held by the loop guard as well.
        self.assertEqual(lint.waiters(), {"deep_t1_verdict.py:_recall_wait_key": {"deep-t1:recall-wait"},
                                          "policy_combat.py:_choke_engagement_key": {"melee:choke-hold"},
                                          "policy_combat.py:_melee_swarm_combat_key": {"melee:choke-hold"},
                                          "policy_supply.py:_unseen_retreat_intercept_key": {"melee:choke-hold"}})
        self.assertTrue(reasons.stationary("melee:choke-hold"))
        self.assertTrue(reasons.stationary("deep-t1:recall-wait"))
        self.assertFalse(reasons.stationary("deep-t1:recall-wait-walk"))
        # Revert: without its row the lint fails.
        with mock.patch.object(reasons, "stationary", lambda reason: False):
            self.assertEqual(lint.main(), 1)

    def test_the_wait_is_no_search_on_the_finale_floors(self):
        # Owner 2026-11-23 「99F 100Fはサーチ禁止」: search_ban.wait_key is the hold key there.
        from types import SimpleNamespace
        from hengbot import search_ban
        from hengbot.policy_constants import SEARCH_KEY, WAIT_KEY
        for level, key in ((75, SEARCH_KEY), (99, WAIT_KEY), (100, WAIT_KEY)):
            board = SimpleNamespace(dungeon_level=level, in_town=False, floor_key=(1, level, 0),
                                    floor=SimpleNamespace(dungeon_id=1, level=level))
            self.assertEqual(search_ban.wait_key(board), key, level)


if __name__ == "__main__":
    unittest.main()
