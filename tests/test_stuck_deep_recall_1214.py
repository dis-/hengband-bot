"""The 50F+ stuck escape walks out of the player's own *Destruction* circle instead of reading Recall.

Owner 2026-12-14: 「これまでに複数回指摘していることであるが、80F以降探索の効率化を進める必要がある。
安全を損なわないことが前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を
高めなければならない。」; 2026-12-11: 「特に破壊済の領域を歩く時は岩石溶解をうまくつかって効率化して」.

Measured (decision rows of n1-c life-237 and n1-b life-458, 2026-12-14 15:49-16:25, no boards):
11 ``stuck:deep-recall`` reads; 5 of them came on the board right after the player's own
*Destruction* under deep_t1_verdict's ``LEAVE`` (the next rows ``deep-t1:recall-wait``) with
stairs known.  destroy_area forgets every grid of the circle (spell-kind/spells-floor.cpp), and
since destroyed_ground (2026-12-14 15:12) the floor cells beside them are no frontier, so the
stuck escape's goals (the stairs and frontiers outside the circle) had no route over known
grids, and the melt (retreat_enclosure ``meltable``) melts known walls only: Recall was its
only answer at the centre of a fresh circle.  The fix: deep_teleport ``_crossing_key`` walks
across the circle's forgotten grids (destroyed_ground ``crossing_step``, the explore's own
crossing), stairs first, before the melt and the Recall.

DECLARED CONSTRUCTED (``ConstructedN1c237Test``): the fields of n1-c life-237's read at Angband
89F (2026-12-14 16:03:00, turn 7142003, decision 7565): the player at (26,90) on the board after
the flash ('燃えるような閃光が発生した！'), HP 842/1078, no hostile in view, light radius 3; the
known stairs down (21,59), (32,67), (59,75) and up (4,41); the up staircase (18,92) inside the
circle, which the board no longer shows.  Constructed: the floor outside the circle is one open
known room (the record has no boards), the circle (radius 13, the sure radius) is unknown but the
lit disc of radius 3 around the player, and the deep_t1_verdict ``LEAVE`` (the record's
``deep-t1:leave-no-safe-approach``, T1s 20-50 cells off, by telepathy) is patched in; its T1s are
not on the board.  The board is driven through the safe-now rung deep_t1_verdict ``key`` (the
LEAVE ladder: the stairs underfoot, then deep_teleport ``stuck_key``), with the real policy.

DECLARED REPLAY (``RecordedCirclesTest``): the 13 flashes of n1-e life-011 (Angband 95F,
2026-12-14 03:35-03:44, tests/fixtures/destroyed-circle-rewalk-1214), replayed as
tests/test_destroyed_circle_rewalk_1214.py replays them; on each board right after a flash
``stuck_key`` is asked on a copy of the policy (the live bot did not ask it there).  Measured:
before the fix 12 of the 13 answered ``stuck:deep-recall`` (the first one's known walk answered);
after it 12 walk across the circle and 1 (turn 7835332) still reads Recall, no route existing.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
from dataclasses import replace
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from policy_fixtures import grid, item, player
from hengbot import area_mapping, deep_t1_verdict, deep_teleport, destroyed_ground, destruction_use
from hengbot.model import SV_SCROLL_WORD_OF_RECALL, TVAL_SCROLL, Position, Snapshot, game_distance
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import DIRECTION_KEYS

FLOOR = (1, 89, 0)
HEIGHT, WIDTH = 64, 120
HERE = Position(26, 90)
DOWNS = (Position(21, 59), Position(32, 67), Position(59, 75))
UPS = (Position(4, 41),)
INSIDE_UP = Position(18, 92)  # the circle's up staircase the board forgot
SURE = destruction_use.GUARANTEED_RADIUS
LIGHT = 3
LEAVE = deep_t1_verdict.Verdict(deep_t1_verdict.LEAVE, "deep-t1:leave-no-safe-approach")
RECALL = item("h", TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL, count=14, name="帰還の詔の巻物")
NO_CROSSING = mock.patch.object(deep_teleport, "_crossing_key", return_value=None)


def _cell(y, x):
    position = Position(y, x)
    if y in (0, HEIGHT - 1) or x in (0, WIDTH - 1):
        return grid(y, x, passable=False, permanent=True)
    distance = game_distance(HERE, position)
    if LIGHT < distance <= SURE:
        return grid(y, x, known=False, passable=False, marked=False)
    lit = distance <= LIGHT
    return grid(y, x, downstairs=position in DOWNS, upstairs=position in UPS,
                lit=lit, in_view=lit)


def board(turn=7142003):
    grids = {Position(y, x): _cell(y, x) for y in range(HEIGHT) for x in range(WIDTH)}
    return Snapshot(player(HERE.y, HERE.x, hp=842, max_hp=1078, level=50, class_id=-1),
                    grids, [], turn=turn, floor_key=FLOOR, width=WIDTH, height=HEIGHT,
                    inventory=[RECALL], light_radius=LIGHT,
                    messages=("燃えるような閃光が発生した！",))


def flashed_policy():
    """A fresh policy that saw the flash at ``HERE`` (destruction_use ``observe``'s notes)."""
    policy = HengbotPolicy()
    snapshot = board()
    policy.prime(snapshot)
    area_mapping.note_destruction(policy, snapshot, HERE, destruction_use.WORST_RADIUS, SURE, SURE)
    merged = policy._with_grid_memory(snapshot)
    # The grid index of the board after the note (the live order: observe, then the index).
    policy._build_grid_index(merged)
    return policy, merged


def leave_key(policy, snapshot, *patches):
    with mock.patch.object(deep_t1_verdict, "verdict", return_value=LEAVE):
        for patch in patches:
            patch.start()
        try:
            policy._begin_map_predicate_cache(snapshot)
            return deep_t1_verdict.key(policy, snapshot)
        finally:
            for patch in patches:
                patch.stop()


class ConstructedN1c237Test(unittest.TestCase):
    def test_the_destroyed_ground_is_the_circle(self):
        policy, snapshot = flashed_policy()
        cells = destroyed_ground.cells(policy, snapshot)
        self.assertIn((INSIDE_UP.y, INSIDE_UP.x), cells)
        self.assertNotIn((DOWNS[1].y, DOWNS[1].x), cells)
        self.assertTrue(destroyed_ground.crossing(policy, snapshot))

    def test_the_leave_walks_across_the_circle_toward_a_staircase(self):
        policy, snapshot = flashed_policy()
        key = leave_key(policy, snapshot)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_WALK_REASON)
        self.assertIn(key, DIRECTION_KEYS.values())
        stairs, _ = deep_teleport._stuck_goals(policy, snapshot)
        step, goal = destroyed_ground.crossing_step(policy, snapshot, stairs)
        self.assertIsNotNone(step)
        self.assertIn(goal, set(DOWNS) | set(UPS))
        self.assertLessEqual(max(abs(step.y - HERE.y), abs(step.x - HERE.x)), 1)
        self.assertTrue(snapshot.grids[step].known)
        self.assertFalse(snapshot.player.recalling)

    def test_revert_proof_without_the_crossing_recall_is_read(self):
        """Without ``_crossing_key`` (the code before the fix) the same board reads Recall."""
        policy, snapshot = flashed_policy()
        key = leave_key(policy, snapshot, NO_CROSSING)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_RECALL_REASON)
        self.assertTrue(key.startswith("r"), key)

    def test_the_known_walk_still_comes_first(self):
        """With the circle known again (a map), the ordinary walk answers, not the crossing."""
        policy, snapshot = flashed_policy()
        grids = dict(snapshot.grids)
        for position in list(grids):
            if not grids[position].known:
                grids[position] = grid(position.y, position.x)
        known = replace(snapshot, grids=grids)
        policy._build_grid_index(known)
        with mock.patch.object(destroyed_ground, "crossing_step",
                               side_effect=AssertionError("crossing asked")):
            leave_key(policy, known)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_WALK_REASON)


class RecordedCirclesTest(unittest.TestCase):
    """n1-e life-011's 13 flashes: the stuck escape on the board right after each."""

    @classmethod
    def setUpClass(cls):
        from tests import test_destroyed_circle_rewalk_1214 as rewalk
        from hengbot.model import parse_snapshot

        directory = tempfile.TemporaryDirectory()
        cls.directory = directory
        policy = rewalk._policy(Path(directory.name), rewalk.MONRACE)
        policy._skill_exp_request_inflight = True
        cls.answers = []
        previous = None
        for raw in rewalk.CASE["boards"]:
            board_ = parse_snapshot(raw, rewalk.MONRACE)
            flash = previous is not None and any(message in rewalk.FLASH for message in board_.messages)
            if flash:
                centre = previous.player.position
                radius = destroyed_ground.certain_radius(
                    policy, board_, centre, SURE, destruction_use.WORST_RADIUS)
                destruction_use.forget_circle(policy, centre)
                area_mapping.note_destruction(policy, board_, centre, destruction_use.WORST_RADIUS,
                                              SURE, radius)
            snapshot = rewalk.decide(policy, raw)
            if flash:
                row = {"turn": raw["turn"]}
                for label, patches in (("fixed", ()), ("reverted", (NO_CROSSING,))):
                    probe = copy.deepcopy(policy)
                    for patch in patches:
                        patch.start()
                    try:
                        probe._begin_map_predicate_cache(snapshot)
                        deep_teleport.stuck_key(probe, snapshot)
                    finally:
                        for patch in patches:
                            patch.stop()
                    row[label] = probe.last_reason
                cls.answers.append(row)
            previous = board_

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_thirteen_flashes(self):
        self.assertEqual(len(self.answers), 13)

    def test_recall_only_where_no_crossing_route_exists(self):
        """Measured: 1 of 13 (turn 7835332, (49,89): no route across the circle to a goal)."""
        self.assertEqual([row["turn"] for row in self.answers
                          if row["fixed"] == deep_teleport.STUCK_RECALL_REASON], [7835332])
        self.assertEqual(sum(row["fixed"] == deep_teleport.STUCK_WALK_REASON
                             for row in self.answers), 12)

    def test_revert_proof_recall_at_fresh_circles(self):
        """Without ``_crossing_key``: 12 of 13 (all but the first flash, whose known walk answers)."""
        reverted = [row["turn"] for row in self.answers
                    if row["reverted"] == deep_teleport.STUCK_RECALL_REASON]
        self.assertEqual(len(reverted), 12, self.answers)
        self.assertNotIn(7834885, reverted)


if __name__ == "__main__":
    unittest.main()
