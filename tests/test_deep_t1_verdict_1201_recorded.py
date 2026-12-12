"""One verdict on a known 50F+ T1 (deep_t1_verdict, coordinator 2026-12-01), on the recorded deaths.

The three latest deep deaths of the Magic-Eater, replayed through the real ``choose_key`` with
the recorded tests' own replays (their fixtures and declared constructions):

* n1-c life-226 84F (tests/test_n1c_226_death_1130_recorded): after the all-detect the two T1s
  shown awake can act and no walk reaches a *Destruction* cell: ``LEAVE`` on every board after it,
  answered by the deep ladder's walk (stuck:deep-walk), never the explore; on the death board the
  live step '7' into the awake wyrm's range is not taken.
* n1-c life-224 95F (tests/test_n1c_224_loot_danger_1128_recorded, ``held_sleeper=False``): live
  began fetching the items out of the circle on 9050827 ('destruction-loot:fetch' '1') and walked
  them for 37 decisions while the unseen 巨大戦艦『グレート・シング』 (vision 14, approached to 13: its
  sleep no longer assumed) woke; on 9050827 no fetch is answered (destruction_use
  ``loot_then_use`` asks ``loot_first``).  Over 9050725-9050878 the verdict switched between
  the walk away and the walk toward 5 times on boards with the same T1s; the floor visit's
  commitment (``_committed``) holds the leave there.
* n1-b life-423 90F (tests/test_n1b_423_echizen_death_1129_recorded): せっかくだから『コンバット越前』
  sensed awake 16 off on 8970685 (each rocket 250, two actions 500 < HP 757 off the 即死 board):
  ``LEAVE`` (no use cell is walked to through its range); the death board (8970693) is
  ``INSTANT_DEATH``, which the emergency rungs above answer (the teleport, unchanged).

DECLARED CONSTRUCTED: the 224 board lets the 2026-11-28 awake-target refusal through (below); the
revert checks patch ``deep_t1_verdict.key`` to None or
``deep_t1_verdict.loot_first`` to True on the asked board only.  The powered *Destruction*
(destruction_use ``_powered_ready``, owner 2026-12-12) is held unready where the answers above
are those before it (``powered``): on 8970685 the awake 『コンバット越前』 at 18 is within its radius
18 with nothing spared within 22, so with it ready the verdict there is ``DESTROY``, answered by
the powered cast; on 224's alternation boards the T1s within 14-18 keep the verdict ``DESTROY``
without the commitment, so the revert's alternation is the one of the powered cast unready.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, destruction_loot, destruction_use, threat_tiers
from hengbot.model import game_distance
from tests import test_n1b_423_echizen_death_1129_recorded as death_423
from tests import test_n1c_224_loot_danger_1128_recorded as death_224
from tests import test_n1c_226_death_1130_recorded as death_226

FETCH_BOARD_224 = 9050827
LEAVE_BOARD_423 = 8970685
# n1-c life-224's boards where the verdict alternated before the commitment (9050725-9050878).
ALTERNATION_START, ALTERNATION_END = 9050725, 9050878
REPLAY_TO = 9050886  # the first board decided after the range
LOOT_PREFIX = destruction_loot.FETCH_REASON.split(":")[0] + ":"
UNREADY = -1  # no board: the powered *Destruction* unready on the whole replay
READY = destruction_use._powered_ready


def _quiet(call):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call()


class DeepT1VerdictRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        death_226.N1c226Death1130RecordedTest.setUpClass()
        death_224.N1c224LootDanger1128RecordedTest.setUpClass()
        death_423.N1b423EchizenDeath1129RecordedTest.setUpClass()

    def powered(self, ready_at=UNREADY):
        """DECLARED CONSTRUCTED: the powered *Destruction* ready on board ``ready_at`` only."""
        patcher = mock.patch.object(destruction_use, "_powered_ready",
                                    lambda policy, snapshot: snapshot.turn == ready_at and READY(policy, snapshot))
        patcher.start()
        self.addCleanup(patcher.stop)
        return patcher

    def helper(self, cls, name):
        helper = cls(name)
        self.addCleanup(helper.doCleanups)
        return helper

    # ------------------------------------------------------------ 226

    def death_226(self):
        helper = self.helper(death_226.N1c226Death1130RecordedTest,
                             "test_the_step_into_the_awake_wyrms_range_is_not_taken")
        policy, board, decided = helper.replay(death_226.DEATH_BOARD)
        policy._explore_path = [death_226.LIVE_DEATH_STEP]
        return policy, board, decided

    def test_226_leaves_instead_of_exploring(self):
        policy, board, decided = self.death_226()
        after = [reason for turn, (reason, _key, _cell, _zone) in decided.items()
                 if turn > death_226.DETECTED]
        self.assertNotIn("explore", after)
        self.assertIn(deep_teleport.STUCK_WALK_REASON, after)
        key = _quiet(lambda: policy.choose_key(board))
        self.assertNotEqual(key, "7")
        self.assertEqual(deep_t1_verdict.report(policy, board)["kind"], deep_t1_verdict.LEAVE)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_WALK_REASON)

    def test_226_revert_explores(self):
        policy, board, _decided = self.death_226()
        with mock.patch.object(deep_t1_verdict, "key", lambda *args: None):
            key = _quiet(lambda: policy.choose_key(board))
        self.assertEqual(policy.last_reason, "explore")
        self.assertNotEqual(key, "7")  # the band of 2026-11-30 still holds the step

    # ------------------------------------------------------------ 224

    def fetch_224(self):
        # DECLARED CONSTRUCTED (as the 224 test's ``test_a_a_hostile_waking...``): the awake-target
        # refusal of 2026-11-28 (destruction_loot ``target_closes``) let through, so that the
        # fetch live began here is asked of the verdict alone.
        patcher = mock.patch.object(destruction_loot, "target_closes", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        helper = self.helper(death_224.N1c224LootDanger1128RecordedTest,
                             "test_a_the_awake_pack_makes_the_use_where_it_is_due")
        policy, raw, _decided = helper.replay(FETCH_BOARD_224, held_sleeper=False)
        return helper, policy, raw

    def test_224_no_fetch_before_the_use(self):
        helper, policy, raw = self.fetch_224()
        board, key, reason = _quiet(lambda: helper.decide(policy, raw))
        # The floor visit's committed leave (from 9050725) or the use: no fetch either way.
        self.assertIn(deep_t1_verdict.report(policy, board)["kind"],
                      (deep_t1_verdict.DESTROY, deep_t1_verdict.LEAVE))
        self.assertFalse(deep_t1_verdict.loot_first(policy, board))
        self.assertFalse(reason.startswith(LOOT_PREFIX), reason)
        self.assertTrue(reason == threat_tiers.APPROACH_REASON or "destruction" in reason, reason)

    def test_224_revert_fetches(self):
        helper, policy, raw = self.fetch_224()
        with mock.patch.object(deep_t1_verdict, "loot_first", lambda *args: True):
            _board, _key, reason = _quiet(lambda: helper.decide(policy, raw))
        self.assertTrue(reason.startswith(LOOT_PREFIX), reason)

    def alternation_224(self, *, committed=True):
        """The DESTROY/LEAVE switches of the verdicts asked on 9050725-9050878 (live prefix, no
        held sleeper) and the kinds."""
        real, seen = deep_t1_verdict.verdict, {}

        def recorded(policy, snapshot):
            found = real(policy, snapshot)
            if found is not None:
                seen[snapshot.turn] = found.kind
            return found
        patchers = [mock.patch.object(deep_t1_verdict, "verdict", recorded)]
        if not committed:
            patchers.append(mock.patch.object(deep_t1_verdict, "_committed", lambda p, s, found: found))
        for patcher in patchers:
            patcher.start()
            self.addCleanup(patcher.stop)
        helper = self.helper(death_224.N1c224LootDanger1128RecordedTest,
                             "test_a_the_awake_pack_makes_the_use_where_it_is_due")
        _quiet(lambda: helper.replay(REPLAY_TO, held_sleeper=False))
        kinds = [kind for turn, kind in sorted(seen.items())
                 if ALTERNATION_START <= turn <= ALTERNATION_END
                 and kind in (deep_t1_verdict.DESTROY, deep_t1_verdict.LEAVE)]
        return sum(1 for before, after in zip(kinds, kinds[1:]) if before != after), kinds

    def test_224_the_verdict_does_not_alternate(self):
        switches, kinds = self.alternation_224()
        self.assertGreaterEqual(len(kinds), 40)
        self.assertLessEqual(switches, 1)

    def test_224_revert_alternates(self):
        self.powered()
        switches, _kinds = self.alternation_224(committed=False)
        self.assertGreaterEqual(switches, 4)

    def test_224_the_powered_reach_holds_the_destroy(self):
        # Owner 2026-12-12: with the powered *Destruction* ready the T1s within 14-18 are reached,
        # so even without the commitment the verdict stays DESTROY past the first boards.
        switches, kinds = self.alternation_224(committed=False)
        self.assertLessEqual(switches, 2)
        self.assertGreaterEqual(kinds.count(deep_t1_verdict.DESTROY), 40)

    # ------------------------------------------------------------ 423

    def test_423_leaves_the_rocketeer_and_its_death_board_is_instant_death(self):
        helper = self.helper(death_423.N1b423EchizenDeath1129RecordedTest, "test_the_sensed_rocketeer_is_a_t1")
        patcher = self.powered()
        policy, board, _decided = helper.replay(LEAVE_BOARD_423)
        reason, _key = helper.decide(policy, board)
        self.assertEqual(deep_t1_verdict.report(policy, board)["kind"], deep_t1_verdict.LEAVE)
        self.assertEqual(reason, deep_teleport.STUCK_WALK_REASON)
        policy, board, _decided = helper.replay(death_423.DEATH_BOARD)
        reason, _key = helper.decide(policy, board)
        self.assertEqual(deep_t1_verdict.verdict(policy, board).kind, deep_t1_verdict.INSTANT_DEATH)
        self.assertEqual(reason, "emergency:teleport")
        # The powered *Destruction* ready on every board: the 即死 board is still the teleport's.
        patcher.stop()
        policy, board, _decided = helper.replay(death_423.DEATH_BOARD)
        reason, _key = helper.decide(policy, board)
        self.assertEqual(deep_t1_verdict.verdict(policy, board).kind, deep_t1_verdict.INSTANT_DEATH)
        self.assertEqual(reason, "emergency:teleport")

    def test_423_the_powered_cast_removes_the_rocketeer(self):
        # Owner 2026-12-12: the awake rocketeer at 18 is within the powered radius and nothing
        # spared is within 22; with the cast ready on that board it is cast in place of the walk.
        self.powered(LEAVE_BOARD_423)
        helper = self.helper(death_423.N1b423EchizenDeath1129RecordedTest, "test_the_sensed_rocketeer_is_a_t1")
        policy, board, _decided = helper.replay(LEAVE_BOARD_423)
        echizen = [monster for monster in board.detected_monsters if monster.race_id == death_423.ECHIZEN]
        self.assertEqual([game_distance(board.player.position, monster.position) for monster in echizen], [18])
        self.assertFalse(echizen[0].asleep)
        reason, key = helper.decide(policy, board)
        self.assertEqual(deep_t1_verdict.report(policy, board)["kind"], deep_t1_verdict.DESTROY)
        self.assertEqual((reason, key), ("emergency:destruction:powered", "UA3"))


if __name__ == "__main__":
    unittest.main()
