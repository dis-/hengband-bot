"""No forced Recall inside a 50F+ T1's zone while a walk off it is known, on the recorded floors.

The class (2026-12-05, deep-forced-recall-1205): a player standing on a cell whose T1 danger
reaches the HP, every neighbour in the zone, had no step from any walk (the zone is in the walk
veto) and the leave read Word of Recall (``stuck:deep-recall``), then waited the countdown on the
same cell (``deep-t1:recall-wait``).  n1-c life-231 read 19 of its 38 ``stuck:deep-recall`` at
87-90F so.  This property replays the recorded 50F+ floors of the deep LEAVE tests through the real
``choose_key`` (each recorded test's own replay, its fixture and declared constructions) and fails
when a decision answers ``stuck:deep-recall`` or the countdown's wait in place while
deep_t1_verdict ``zone_exit_step`` (the production function, read after the decision on the same
board) knows a step off the zone: a healthy board with a way on that answers a forced Recall or
stands still in the danger.

Covered: n1-c life-231 90F and 88F (test_deep_zone_exit_1205_recorded), the eight n1-c life-227
cases (test_deep_stuck_one_answer_1201_recorded), the LEAVE walks of n1-c life-227 89F and n1-b
life-424 83F (test_deep_leave_stairs_first_1201_recorded), n1-c life-228 83F
(test_deep_leave_walk_flip_1202_recorded) and n1-c life-228 76F
(test_deep_leave_tour_passed_1202_recorded).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport
from hengbot.policy import HengbotPolicy
from tests import test_deep_leave_stairs_first_1201_recorded as leave_stairs
from tests import test_deep_leave_tour_passed_1202_recorded as tour_passed
from tests import test_deep_leave_walk_flip_1202_recorded as walk_flip
from tests import test_deep_stuck_one_answer_1201_recorded as stuck_1201
from tests import test_deep_zone_exit_1205_recorded as zone_exit

DEEP = 50
# The production answer, kept here so a revert patched into the module is still checked against it.
EXIT_STEP = deep_t1_verdict.zone_exit_step
FORCED = (deep_teleport.STUCK_RECALL_REASON, deep_t1_verdict.WAIT_REASON)


class _Recorder:
    """Every 50F+ decision answering a forced Recall or the countdown's wait in place:
    (turn, cell, reason, the step off the zone known on that board)."""

    def __init__(self):
        self.real = HengbotPolicy.choose_key
        self.decided = 0
        self.found = []

    def choose_key(self, policy, snapshot):
        key = self.real(policy, snapshot)
        if snapshot.dungeon_level >= DEEP and not snapshot.in_town:
            self.decided += 1
            if policy.last_reason in FORCED:
                reason = policy.last_reason
                step = EXIT_STEP(policy, snapshot)
                policy.last_reason = reason
                self.found.append((snapshot.turn, snapshot.player.position, reason, step))
        return key


class DeepZoneNoForcedRecallPropertyTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        for case in (zone_exit.DeepZoneExit1205RecordedTest, stuck_1201.DeepStuckOneAnswerRecordedTest,
                     leave_stairs.N1c227LeaveStairsFirstTest, leave_stairs.N1b424LeaveStairsFirstTest,
                     walk_flip.N1c228LeaveWalkFlip1202RecordedTest,
                     tour_passed.N1c228TourPassed1202RecordedTest):
            case.setUpClass()

    def helper(self, case, name):
        instance = case(name)
        self.addCleanup(instance.doCleanups)
        return instance

    def run_replays(self, *, revert=()):
        recorder = _Recorder()

        def choose_key(policy, snapshot):
            return recorder.choose_key(policy, snapshot)

        with contextlib.ExitStack() as stack:
            for patch in (mock.patch.object(HengbotPolicy, "choose_key", choose_key),
                          contextlib.redirect_stdout(io.StringIO()), *revert):
                stack.enter_context(patch)
            for name in zone_exit.CASES:
                self.helper(zone_exit.DeepZoneExit1205RecordedTest, "test_the_record").replay(name)
            if not revert:
                for name in stuck_1201.DeepStuckOneAnswerRecordedTest.data["cases"]:
                    case = self.helper(stuck_1201.DeepStuckOneAnswerRecordedTest, "test_the_record")
                    at = case.exhausted if name.startswith("livelock") else None
                    case.replay(name, at_target=at)
                self.helper(leave_stairs.N1c227LeaveStairsFirstTest, "test_the_record").replay()
                self.helper(leave_stairs.N1b424LeaveStairsFirstTest, "test_the_record").replay()
                self.helper(walk_flip.N1c228LeaveWalkFlip1202RecordedTest, "test_the_record").replay()
                self.helper(tour_passed.N1c228TourPassed1202RecordedTest, "test_the_record").replay()
        return recorder

    def test_no_forced_recall_with_a_way_off_the_zone(self):
        recorder = self.run_replays()
        self.assertGreaterEqual(recorder.decided, 300)
        self.assertEqual([row for row in recorder.found if row[3] is not None], [])

    def test_the_reverted_walk_reads_recall_with_a_way_off(self):
        """Without the walk off the zone (``zone_exit_step`` None in the policy) the 231 replays read
        ``stuck:deep-recall`` on a board where the production answer knows a step off it."""
        recorder = self.run_replays(revert=zone_exit.revert())
        flagged = [row for row in recorder.found if row[3] is not None]
        self.assertEqual(len({row[0] for row in flagged if row[2] == deep_teleport.STUCK_RECALL_REASON}),
                         len(zone_exit.CASES), flagged)


if __name__ == "__main__":
    unittest.main()
