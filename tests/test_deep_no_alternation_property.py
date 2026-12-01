"""No walk back and forth on the recorded 50F+ floors while nothing on the board changes.

n1-b life-424 stopped three times on 2026-12-01 (Angband 77F 03:53, 66F 05:56, 81F 08:13), each
time by the viewing server's loop detector: the character walked between two cells, owned by two
rungs (an approach and a fetch, an approach and the leave) or by one rung choosing afresh on each
cell.  This property is the check before deploy (coordinator 2026-12-01): it replays every
recorded 50F+ floor the deep tests hold through the real ``choose_key`` (each recorded test's own
replay, its fixture and declared constructions) and fails when the policy aims a walk from a cell A
to B and from B back to A twice each (A->B->A->B, four steps) while the board's facts stay the same
-- whatever the reasons owning the steps.

The facts of a board: the floor, the known T1s by identity (deep_t1_verdict ``_facts``), the hostiles
in view by identity; and an HP drop ends the stretch.  The recorded boards are live's, so the cells
are where live stood: an aim is the cell the replay's walk key points at from there.

Covered (the module's replays): n1-c life-226 84F (test_n1c_226_death_1130_recorded), n1-c life-224
95F (test_n1c_224_loot_danger_1128_recorded, ``held_sleeper=False``), n1-b life-423 90F
(test_n1b_423_echizen_death_1129_recorded), the eight n1-c life-227 cases
(test_deep_stuck_one_answer_1201_recorded), n1-b life-424 77F, 66F and 81F
(test_deep_t1_rungs_1201_recorded, test_deep_t1_rungs2_1201_recorded,
test_deep_t1_rungs3_1201_recorded), n1-c life-207 60F (test_deep_teleport_1114_recorded, its two
roles), n1-b life-416 80F (test_deep_recall_loot_1123_recorded) and n1-b life-424 90F
(test_n1b_424_90f_loop_1201_recorded, the fourth stop: a held approach with no step; from the
stop's stretch on, ``SKIPPED``).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import unittest
from unittest import mock

from hengbot import deep_t1_verdict
from hengbot.model import Position
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import DIRECTION_KEYS
from tests import test_deep_recall_loot_1123_recorded as recall_loot
from tests import test_deep_stuck_one_answer_1201_recorded as stuck_1201
from tests import test_deep_t1_rungs2_1201_recorded as rungs2
from tests import test_deep_t1_rungs3_1201_recorded as rungs3
from tests import test_deep_t1_rungs_1201_recorded as rungs1
from tests import test_deep_teleport_1114_recorded as teleport_1114
from tests import test_n1b_423_echizen_death_1129_recorded as death_423
from tests import test_n1b_424_90f_loop_1201_recorded as loop_424_90f
from tests import test_n1c_224_loot_danger_1128_recorded as death_224
from tests import test_n1c_226_death_1130_recorded as death_226

OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}
DEEP = 50
# n1-b life-424 90F (test_n1b_424_90f_loop_1201_recorded) counts from the stop's stretch on: before
# it, the leave's stuck walk alone (one reason) toured the frontiers and crossed (1,97)-(2,96) twice
# each way over 140 game turns (11951068-11951205), as live did; that tour is the 50F+ leave walk
# the deep-leave-walk-1201 work shortens, not two movers disagreeing.
SKIPPED = (((1, 90, 0), 11950661, 11955700),)


def _aim(cell, key):
    """The cell a walk or tunnel key aims at from ``cell``, else None."""
    key = (key or "").lstrip("T")
    if key not in OFFSETS:
        return None
    dy, dx = OFFSETS[key]
    return Position(cell.y + dy, cell.x + dx)


class _Recorder:
    """Every decision of every policy: (floor, cell, aim, facts, hp, reason, turn)."""

    def __init__(self):
        self.rows = {}
        self.real = HengbotPolicy.choose_key

    def choose_key(self, policy, snapshot):
        key = self.real(policy, snapshot)
        if (snapshot.dungeon_level >= DEEP and not snapshot.in_town
                and not any(snapshot.floor_key == floor and first <= snapshot.turn < last
                            for floor, first, last in SKIPPED)):
            facts = (snapshot.floor_key, deep_t1_verdict._facts(policy, snapshot), frozenset(
                (monster.index, monster.race_id) for monster in snapshot.visible_monsters if monster.hostile))
            self.rows.setdefault(id(policy), []).append(
                (snapshot.player.position, _aim(snapshot.player.position, key), facts,
                 snapshot.player.hp, policy.last_reason, snapshot.turn))
        return key


def alternations(rows):
    """The stretches where the aims go A->B, B->A, A->B, B->A under the same facts with no HP drop:
    [(A, B, first turn, last turn, reasons)]."""
    found = []
    moves = [row for row in rows if row[1] is not None]
    for start in range(len(moves)):
        cell, aim, facts, hp, _reason, _turn = moves[start]
        pattern = [(cell, aim), (aim, cell), (cell, aim), (aim, cell)]
        index, matched, reasons = start, 0, []
        while index < len(moves) and matched < len(pattern):
            here, there, now, hp_now, reason, _t = moves[index]
            if now != facts or hp_now < hp:
                break
            if (here, there) == pattern[matched]:
                matched += 1
                reasons.append(reason)
            index += 1
        if matched == len(pattern):
            found.append((cell, aim, moves[start][5], moves[index - 1][5], tuple(reasons)))
    return found


class DeepNoAlternationPropertyTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        for case in (death_226.N1c226Death1130RecordedTest, death_224.N1c224LootDanger1128RecordedTest,
                     death_423.N1b423EchizenDeath1129RecordedTest,
                     stuck_1201.DeepStuckOneAnswerRecordedTest, rungs1.DeepT1Rungs1201RecordedTest,
                     rungs2.DeepT1Rungs21201RecordedTest, rungs3.DeepT1Rungs31201RecordedTest,
                     teleport_1114.DeepTeleportRecordedTest, recall_loot.DeepRecallLoot1123RecordedTest,
                     loop_424_90f.N1b42490fLoop1201RecordedTest):
            case.setUpClass()

    def run_replays(self):
        recorder = _Recorder()

        def choose_key(policy, snapshot):
            return recorder.choose_key(policy, snapshot)

        def helper(case, name):
            instance = case(name)
            self.addCleanup(instance.doCleanups)
            return instance

        with mock.patch.object(HengbotPolicy, "choose_key", choose_key), \
                contextlib.redirect_stdout(io.StringIO()):
            helper(death_226.N1c226Death1130RecordedTest,
                   "test_the_step_into_the_awake_wyrms_range_is_not_taken").replay(death_226.DEATH_BOARD)
            helper(death_224.N1c224LootDanger1128RecordedTest,
                   "test_a_the_awake_pack_makes_the_use_where_it_is_due").replay(9050926, held_sleeper=False)
            helper(death_423.N1b423EchizenDeath1129RecordedTest,
                   "test_the_sensed_rocketeer_is_a_t1").replay(death_423.DEATH_BOARD)
            for name in stuck_1201.DeepStuckOneAnswerRecordedTest.data["cases"]:
                case = helper(stuck_1201.DeepStuckOneAnswerRecordedTest, "test_the_record")
                at = case.exhausted if name.startswith("livelock") else None
                case.replay(name, at_target=at)
            helper(rungs1.DeepT1Rungs1201RecordedTest, "test_the_record").replay()
            helper(rungs2.DeepT1Rungs21201RecordedTest, "test_the_record").replay(rungs2.STOP)
            helper(rungs3.DeepT1Rungs31201RecordedTest, "test_the_record").replay(rungs3.STOP)
            teleport = helper(teleport_1114.DeepTeleportRecordedTest, "test_sensed_only_instant_death_walks_to_destruction")
            for role, boards in teleport_1114.DeepTeleportRecordedTest.cases.items():
                teleport.decide(role, boards[-1]["turn"])
            helper(recall_loot.DeepRecallLoot1123RecordedTest,
                   "test_the_wait_picks_the_item_before_the_destruction").replay()
            helper(loop_424_90f.N1b42490fLoop1201RecordedTest, "test_the_record").replay(loop_424_90f.STOP)
        return recorder.rows

    def test_no_walk_back_and_forth_under_the_same_facts(self):
        rows = self.run_replays()
        self.assertGreaterEqual(len(rows), 15)
        self.assertGreaterEqual(sum(len(decided) for decided in rows.values()), 1000)
        found = [stretch for decided in rows.values() for stretch in alternations(decided)]
        self.assertEqual(found, [])

    def test_the_detector_finds_a_back_and_forth(self):
        facts = ((1, 81, 0), frozenset({(1, 2)}), frozenset())
        a, b = Position(24, 117), Position(23, 118)
        rows = [(a, b, facts, 600, "x", 1), (b, a, facts, 600, "y", 2),
                (a, b, facts, 600, "x", 3), (b, a, facts, 600, "y", 4)]
        self.assertEqual(len(alternations(rows)), 1)
        changed = ((1, 81, 0), frozenset({(1, 3)}), frozenset())
        rows[2] = (a, b, changed, 600, "x", 3)
        self.assertEqual(alternations(rows), [])


if __name__ == "__main__":
    unittest.main()
