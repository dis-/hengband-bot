"""No walk back and forth on the recorded 50F+ floors while nothing on the board changes.

n1-b life-424 stopped three times on 2026-12-01 (Angband 77F 03:53, 66F 05:56, 81F 08:13), each
time by the viewing server's loop detector: the character walked between two cells, owned by two
rungs (an approach and a fetch, an approach and the leave) or by one rung choosing afresh on each
cell.  This property is the check before deploy (coordinator 2026-12-01): it replays every
recorded 50F+ floor the deep tests hold through the real ``choose_key`` (each recorded test's own
replay, its fixture and declared constructions) and fails when the policy aims a walk from a cell A
to B and from B back to A twice each (A->B->A->B, four steps), or walks a closed cycle of 2 to
``MAX_PERIOD`` steps twice in a row (n1-a life-546 76F, 2026-12-01 18:46: ten steps, five cells
out and five back, four laps), while the board's facts stay the same -- whatever the reasons
owning the steps.

The facts of a board: the floor and the floor visit's T1s by identity (deep_t1_verdict ``_facts``);
not the hostiles in view, which change along a lap as monsters come into and out of sight; and an
HP drop ends the stretch.  The recorded boards are live's, so the cells are where live stood: an
aim is the cell the replay's walk key points at from there.

Covered (the module's replays): n1-c life-226 84F (test_n1c_226_death_1130_recorded), n1-c life-224
95F (test_n1c_224_loot_danger_1128_recorded, ``held_sleeper=False``), n1-b life-423 90F
(test_n1b_423_echizen_death_1129_recorded), the eight n1-c life-227 cases
(test_deep_stuck_one_answer_1201_recorded), n1-b life-424 77F, 66F and 81F
(test_deep_t1_rungs_1201_recorded, test_deep_t1_rungs2_1201_recorded,
test_deep_t1_rungs3_1201_recorded), n1-c life-207 60F (test_deep_teleport_1114_recorded, its two
roles), n1-b life-416 80F (test_deep_recall_loot_1123_recorded) and n1-b life-424 90F
(test_n1b_424_90f_loop_1201_recorded, the fourth stop: a held approach with no step), the LEAVE
walks of n1-c life-227 89F and n1-b life-424 83F (test_deep_leave_stairs_first_1201_recorded) and
n1-a life-546 76F (test_n1a_546_76f_cycle_1201_recorded, the fifth stop: a ten-step cycle) and n1-c
life-228 83F (test_deep_leave_walk_flip_1202_recorded, 2026-12-02: the leave's frontier tour alone,
re-picking its frontier on each cell) and n1-a life-546 90F (test_n1a_546_90f_choke_1204_recorded,
2026-12-04: the walk and the detected choke of a T3 pack, no T1 known; the facts are the empty set
there, so only the floor or an HP drop ends a stretch).

The 99F/100F battle's floors (2026-12-04, n1-b life-427 99F 18:08, loop-detected: the stand walk
and the close-in, two ``angband-finale:*`` rungs, between (10,25) and (9,24)): n1-b life-427 99F
(test_n1b_427_finale_oscillation_1204_recorded, the whole floor) and n1-b life-416 100F
(test_finale_approach_no_reversal_1124_recorded, the whole floor).  The detector reads no
reason, so any pair of the battle's movement rungs (stand walk, approach, close-in, sweep walk,
outflank, out of line, stalemate walk) that sends the player A->B and B->A on an unchanged
board is caught, not only the pair of that stop.

Position feedback (2026-12-04, ``_Recorder``): where the policy steps elsewhere than live, the next
board is the replay's latest board that stood the player on the cell it stepped to, so its own
walk is followed as far as the recording has seen those cells.  The detector reads no reason: a
new step owner is covered by the replays without a change here.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import dataclasses
import io
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_turnback
from hengbot.model import Position
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import DIRECTION_KEYS
from tests import test_deep_leave_stairs_first_1201_recorded as leave_stairs
from tests import test_deep_leave_walk_flip_1202_recorded as walk_flip
from tests import test_deep_recall_loot_1123_recorded as recall_loot
from tests import test_deep_stuck_one_answer_1201_recorded as stuck_1201
from tests import test_deep_t1_rungs2_1201_recorded as rungs2
from tests import test_deep_t1_rungs3_1201_recorded as rungs3
from tests import test_deep_t1_rungs_1201_recorded as rungs1
from tests import test_deep_teleport_1114_recorded as teleport_1114
from tests import test_finale_approach_no_reversal_1124_recorded as finale_416_100f
from tests import test_n1a_546_76f_cycle_1201_recorded as cycle_546_76f
from tests import test_n1a_546_90f_choke_1204_recorded as choke_546_90f
from tests import test_n1b_423_echizen_death_1129_recorded as death_423
from tests import test_n1b_424_90f_loop_1201_recorded as loop_424_90f
from tests import test_n1b_427_finale_oscillation_1204_recorded as finale_427
from tests import test_n1c_224_loot_danger_1128_recorded as death_224
from tests import test_n1c_226_death_1130_recorded as death_226

OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}
DEEP = 50
MAX_PERIOD = deep_turnback.MAX_PERIOD
# The decisions back a board standing the player on a cell may come from (position feedback): one
# lap of the two-cell walk and back.  An older board holds an older map and older monsters: fed
# again, it makes a walk re-chosen on stale facts (the first try, 2 * MAX_PERIOD, found the stuck
# walk turning back on stale boards in two n1-c life-227 replays: deep-stuck-one-answer-1201,
# 6500600, and n1c-227-trap-death-1201 89F, 12957589).
FEEDBACK_WINDOW = 4


def _aim(cell, key):
    """The cell a walk or tunnel key aims at from ``cell``, else None."""
    key = (key or "").lstrip("T")
    if key not in OFFSETS:
        return None
    dy, dx = OFFSETS[key]
    return Position(cell.y + dy, cell.x + dx)


def _free(snapshot, cell) -> bool:
    """Whether a step onto ``cell`` moves the player there: a known passable cell with no
    monster shown on it (a step into a monster is an attack, a step into a wall a bump)."""
    grid = snapshot.grid_at(cell)
    if grid is None or not grid.passable:
        return False
    return not any(monster.position == cell
                   for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters))


def _deep_board(snapshot) -> bool:
    return snapshot.dungeon_level >= DEEP and not snapshot.in_town


def _deep_facts(policy, snapshot):
    return (snapshot.floor_key, deep_t1_verdict._facts(policy, snapshot))


class _Recorder:
    """Every decision of every policy: (floor, cell, aim, facts, hp, reason, turn).

    Position feedback (2026-12-04): the recorded boards are live's, so where the policy steps
    elsewhere than live did, the next recorded board stands the player where live stood and the
    walk it would have made is never seen.  After a step onto a free cell B on a 50F+ board, the
    next board this policy is asked is, when the player is not on B there, the latest board of
    this replay on the same floor within ``FEEDBACK_WINDOW`` decisions that stood the player on B,
    at the current turn (the board as seen from B: what is in view, what is detected).  With no
    such board the replay goes on with live's board (``unfollowed``).  So a policy that steps
    A->B where live stepped B->A is asked again on a board at B, and an owner that steps it back
    shows as a walk back and forth, whatever the reasons owning the steps."""

    def __init__(self, feedback=True, *, applies=None, facts=None):
        self.rows = {}
        self.real = HengbotPolicy.choose_key
        self.feedback = feedback
        # The boards recorded (default: 50F+ out of town) and a board's facts (default: the floor and
        # the floor visit's T1s).  The quest floors' property (test_quest_no_alternation_property)
        # passes its own.
        self.applies = applies or _deep_board
        self.facts = facts or _deep_facts
        self.seen = {}      # id(policy) -> the recent 50F+ boards asked, live's
        self.expected = {}  # id(policy) -> the free cell its last step aimed at
        self.followed = self.unfollowed = 0

    def _fed(self, policy, snapshot):
        expected = self.expected.pop(id(policy), None)
        if (not self.feedback or expected is None or snapshot.player.position == expected
                or not self.applies(snapshot)):
            return snapshot
        for earlier in reversed(self.seen.get(id(policy), ())):
            if earlier.floor_key == snapshot.floor_key and earlier.player.position == expected:
                self.followed += 1
                return dataclasses.replace(earlier, turn=snapshot.turn)
        self.unfollowed += 1
        return snapshot

    def choose_key(self, policy, snapshot):
        live_board = snapshot
        snapshot = self._fed(policy, snapshot)
        key = self.real(policy, snapshot)
        if self.applies(snapshot):
            here = snapshot.player.position
            aim = _aim(here, key)
            facts = self.facts(policy, snapshot)
            self.rows.setdefault(id(policy), []).append(
                (here, aim, facts, snapshot.player.hp, policy.last_reason, snapshot.turn))
            seen = self.seen.setdefault(id(policy), [])
            seen.append(live_board)
            del seen[:-FEEDBACK_WINDOW]
            if aim is not None and not (key or "").startswith("T") and _free(snapshot, aim):
                self.expected[id(policy)] = aim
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


def cycles(rows, max_period=None):
    """The stretches of consecutive walks that go round one closed cycle of 2 to ``max_period``
    (``MAX_PERIOD``) steps twice (each aim the next walk's cell, the lap ending where it began)
    under the same facts with no HP drop: [(period, the lap's cells, first turn, last turn,
    reasons)], one per stretch (its shortest period)."""
    max_period = MAX_PERIOD if max_period is None else max_period
    moves = [row for row in rows if row[1] is not None]
    found, covered = [], -1
    for end in range(len(moves)):
        for period in range(2, max_period + 1):
            start = end - 2 * period + 1
            if start < 0 or start <= covered:
                continue
            laps = moves[start:end + 1]
            if any((laps[k][0], laps[k][1]) != (laps[k + period][0], laps[k + period][1])
                   for k in range(period)):
                continue
            if any(earlier[1] != later[0] for earlier, later in zip(laps, laps[1:])):
                continue
            if laps[period - 1][1] != laps[0][0]:
                continue
            if any(lap[2] != laps[0][2] or lap[3] < laps[0][3] for lap in laps):
                continue
            found.append((period, tuple(lap[0] for lap in laps[:period]), laps[0][5], laps[-1][5],
                          tuple(sorted({lap[4] for lap in laps}))))
            covered = end
            break
    return found


class DeepNoAlternationPropertyTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        for case in (death_226.N1c226Death1130RecordedTest, death_224.N1c224LootDanger1128RecordedTest,
                     death_423.N1b423EchizenDeath1129RecordedTest,
                     stuck_1201.DeepStuckOneAnswerRecordedTest, rungs1.DeepT1Rungs1201RecordedTest,
                     rungs2.DeepT1Rungs21201RecordedTest, rungs3.DeepT1Rungs31201RecordedTest,
                     teleport_1114.DeepTeleportRecordedTest, recall_loot.DeepRecallLoot1123RecordedTest,
                     loop_424_90f.N1b42490fLoop1201RecordedTest,
                     leave_stairs.N1c227LeaveStairsFirstTest, leave_stairs.N1b424LeaveStairsFirstTest,
                     cycle_546_76f.N1a54676fCycle1201RecordedTest,
                     walk_flip.N1c228LeaveWalkFlip1202RecordedTest,
                     choke_546_90f.N1a54690fChoke1204RecordedTest):
            case.setUpClass()

    def helper(self, case, name):
        instance = case(name)
        self.addCleanup(instance.doCleanups)
        return instance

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
            helper(leave_stairs.N1c227LeaveStairsFirstTest, "test_the_record").replay()
            helper(leave_stairs.N1b424LeaveStairsFirstTest, "test_the_record").replay()
            helper(cycle_546_76f.N1a54676fCycle1201RecordedTest, "test_the_record").replay()
            helper(walk_flip.N1c228LeaveWalkFlip1202RecordedTest, "test_the_record").replay()
            helper(choke_546_90f.N1a54690fChoke1204RecordedTest, "test_the_record").replay()
            # The 99F/100F battle's floors (finale_416.drive: the policy's own choose_key).
            finale_427.replay()
            finale_416_100f.replay()
        self.assertGreater(recorder.followed, 0)
        return recorder.rows

    def test_no_walk_back_and_forth_under_the_same_facts(self):
        rows = self.run_replays()
        self.assertGreaterEqual(len(rows), 17)
        # The battle's floors were replayed: their movement rungs are in the rows.
        finale = {row[4] for decided in rows.values() for row in decided
                  if (row[4] or "").startswith("angband-finale:") and row[1] is not None}
        self.assertTrue({"angband-finale:stand-walk", "angband-finale:approach"} <= finale, finale)
        self.assertGreaterEqual(sum(len(decided) for decided in rows.values()), 1000)
        found = [stretch for decided in rows.values() for stretch in alternations(decided)]
        self.assertEqual(found, [])
        found = [stretch for decided in rows.values() for stretch in cycles(decided)]
        self.assertEqual(found, [])

    def test_the_reverted_choke_walks_back_and_forth(self):
        """The 90F replay without deep_t1_verdict ``walk_on`` (the choke owners as before): the
        property finds the walk between the pocket's end and its mouth, owned by the walk and the
        detected choke."""
        recorder = _Recorder()

        def choose_key(policy, snapshot):
            return recorder.choose_key(policy, snapshot)

        with contextlib.ExitStack() as stack:
            for patch in (mock.patch.object(HengbotPolicy, "choose_key", choose_key),
                          contextlib.redirect_stdout(io.StringIO()), *choke_546_90f.revert()):
                stack.enter_context(patch)
            self.helper(choke_546_90f.N1a54690fChoke1204RecordedTest, "test_the_record").replay()
        found = [stretch for decided in recorder.rows.values() for stretch in alternations(decided)]
        self.assertTrue(found)
        self.assertIn((choke_546_90f.END, choke_546_90f.MOUTH),
                      {(cell, aim) for cell, aim, *_rest in found} | {(aim, cell) for cell, aim, *_rest in found})
        self.assertIn("detected:prepare-choke", {reason for *_head, reasons in found for reason in reasons})

    def test_the_detector_finds_a_back_and_forth(self):
        facts = ((1, 81, 0), frozenset({(1, 2)}), frozenset())
        a, b = Position(24, 117), Position(23, 118)
        rows = [(a, b, facts, 600, "x", 1), (b, a, facts, 600, "y", 2),
                (a, b, facts, 600, "x", 3), (b, a, facts, 600, "y", 4)]
        self.assertEqual(len(alternations(rows)), 1)
        changed = ((1, 81, 0), frozenset({(1, 3)}))
        rows[2] = (a, b, changed, 600, "x", 3)
        self.assertEqual(alternations(rows), [])

    def test_the_detector_finds_the_finale_rungs_back_and_forth(self):
        """n1-b life-427 (Angband 99F, 2026-12-04 18:08): the close-in ('7', reason
        angband-finale:approach) from the stand (10,25) to (9,24) and the stand walk ('3') back,
        Oberon at (10,14) the whole time.  Any two battle rungs on those steps are caught: the
        detector reads the cells and the facts, not the reasons."""
        facts = ((1, 99, 0), frozenset())
        stand, off = Position(10, 25), Position(9, 24)
        for out, back in (("angband-finale:approach", "angband-finale:stand-walk"),
                          ("angband-finale:sweep-walk", "angband-finale:outflank-walk"),
                          ("angband-finale:stand-walk", "angband-finale:stand-walk")):
            rows = [(stand, off, facts, 988, out, 13074508), (off, stand, facts, 988, back, 13074510),
                    (stand, off, facts, 988, out, 13074513), (off, stand, facts, 988, back, 13074516)]
            found = alternations(rows)
            self.assertEqual([(cell, aim) for cell, aim, *_rest in found], [(stand, off)])
            self.assertEqual(set(found[0][4]), {out, back})

    def test_the_detector_finds_a_longer_cycle(self):
        facts = ((1, 76, 0), frozenset({(25, 789)}))
        cells = [Position(20, 32 + offset) for offset in range(6)]
        out = [(cells[k], cells[k + 1], facts, 1129, "sensed-t1:approach-destruction", k) for k in range(5)]
        back = [(cells[5 - k], cells[4 - k], facts, 1129, "stuck:deep-walk", 5 + k) for k in range(5)]
        lap = out + back
        self.assertEqual(cycles(lap), [])
        self.assertEqual(cycles(lap + lap[:9]), [])
        second = [(*row[:5], row[5] + 10) for row in lap]
        found = cycles(lap + second)
        self.assertEqual([(period, first, last) for period, _cells, first, last, _reasons in found], [(10, 0, 19)])
        # A new T1 identity ends the stretch (the hostiles in view are no fact).
        moved = [(*row[:2], ((1, 76, 0), frozenset({(25, 789), (1, 2)})), *row[3:]) if row[5] == 19 else row
                 for row in second]
        self.assertEqual(cycles(lap + moved), [])


if __name__ == "__main__":
    unittest.main()
