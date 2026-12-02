"""Under the 50F+ LEAVE verdict the walk goes to a staircase before any frontier, takes it on
arrival, and the frontier tour is bounded (deep_teleport ``stuck_key``, 2026-12-01).

The 50F+ decision rows of n1-a life-546, n1-b life-424 and n1-c life-227 (2026-12-01
08:39-13:18): ``stuck:deep-walk`` was 17%, 36% and 33% of the 50F+ decisions; of 529 LEAVE
stretches with a stuck walk 479 knew a staircase at the start and 99 ended by leaving the floor.
The walk went to the nearest of the stairs and the frontiers, so a nearer frontier was toured
first; a staircase reached was only marked reached (``stuck_key`` answers None on a goal) and
the next board walked on before the descent layer took it.

Recorded:
* n1-c life-227, Angband 89F (tests/fixtures/n1c-227-trap-death-1201, its extractor): the LEAVE
  stretch for a remembered 『ペロロジラ』 that toured the frontiers with four downstairs known,
  233 ``stuck:deep-walk`` decisions until the death on a hidden trap;
* n1-b life-424, Angband 83F, 2026-12-01 13:11:00 - 13:15:17 (tests/fixtures/
  deep-leave-stairs-1201, tests/extract_deep_leave_stairs_1201_fixture.py): 692 of 1223
  decisions ``stuck:deep-walk``, left at last by the up staircase at (24,88); the downstairs
  were known by detection with no known floor to them.

DECLARED CONSTRUCTED:
* each floor is replayed from a fresh production policy primed with its first board, each
  decision completed with the live key: the boards are live's, so a walk is read as the target
  the replay's walk chose on each board (the goal route's target, ``_claim_target_capture``),
  not as the path it would have walked; after a Recall the replay reads it again on each board
  (live never shows the countdown);
* the take on arrival moves the player onto the downstairs (54,88) of the 89F board 12956694;
* the revert is the code before this change: every goal in one set (``_stuck_goals`` returning
  no stairs and the union as frontiers), no take on arrival (``_down_stairs_key`` None), no bound.
"""
import tests  # noqa: F401 -- isolate live runtime files

import collections
import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport
from hengbot.model import Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DOWN_STAIRS_KEY
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DOWNSTAIRS_89F = Position(54, 88)
ON_STAIRS_TURN = 12956694


def _xz(directory, name):
    return lzma.decompress((FIXTURES / directory / name).read_bytes()).decode("utf-8")


def old_walk_order():
    """The leave walk before 2026-12-01 (the revert here; the recorded tests about the steps live
    took replay it too): every goal in one set, no take on arrival, no tour bound, no frontier
    kept between boards."""
    original = deep_teleport._stuck_goals
    tour_step = deep_teleport._tour_step
    return (mock.patch.object(deep_teleport, "_stuck_goals",
                              lambda policy, snapshot: (set(), set().union(*original(policy, snapshot)))),
            mock.patch.object(deep_t1_verdict, "_down_stairs_key", lambda policy, snapshot: None),
            mock.patch.object(deep_teleport, "LEAVE_FRONTIER_STEPS", 10 ** 9),
            # No frontier kept between boards (2026-12-02): a fresh pick on each one.
            mock.patch.object(deep_teleport, "_tour_step",
                              lambda policy, snapshot, target, cells:
                              (None, None) if target is not None else tour_step(policy, snapshot, None, cells)))


class _Replay(unittest.TestCase):
    DIRECTORY = BOARDS = None

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz(cls.DIRECTORY, cls.BOARDS).splitlines() if line.strip()]
        # (reason, key) of the live decision of each board, in board order.
        cls.live = cls.live_keys(json.loads(_xz(cls.DIRECTORY, "live-decisions.json.xz")), cls.boards)
        cls.lists = json.loads(_xz(cls.DIRECTORY, "me-device-lists.json.xz"))

    def replay(self, *, revert=False, onto=None):
        """[(turn, verdict kind, reason, key, the walk's target tag)] of every board: the tag is
        'stairs', 'toward' (a frontier nearer a known staircase than the player), 'away' (another
        frontier with a staircase known) or 'frontier' (none known).  ``onto``: (turn, cell) moves
        the player onto ``cell`` from that board on, and the replay stops there."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.toured = {}  # {turn: the frontier steps counted under LEAVE on the floor visit}
        original = deep_teleport.stuck_key
        goals = deep_teleport._stuck_goals
        targets = {}

        def stuck_key(policy, snapshot, **kwargs):
            policy._claim_target_capture = []
            try:
                key = original(policy, snapshot, **kwargs)
            finally:
                captured = policy.__dict__.pop("_claim_target_capture", [])
            targets[snapshot.turn] = (captured[-1] if captured and captured[-1] is not None
                                      and policy.last_reason == deep_teleport.STUCK_WALK_REASON
                                      else None, goals(policy, snapshot)[0])
            return key

        patches = [mock.patch.object(deep_teleport, "stuck_key", stuck_key)]
        if revert:
            patches.extend(old_walk_order())
        with contextlib.ExitStack() as stack:
            for patch in patches:
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                       for kind, (_turn, rows) in self.lists.items()}
            decided, previous = [], None
            for count, raw in enumerate(self.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                if onto is not None and raw["turn"] >= onto[0]:
                    raw["player"]["y"], raw["player"]["x"] = onto[1].y, onto[1].x
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                kind = deep_t1_verdict.report(policy, board).get("kind")
                tag = None
                target, stairs = targets.get(board.turn, (None, set()))
                if policy.last_reason == deep_teleport.STUCK_WALK_REASON and target is not None:
                    grid = board.grids.get(target)
                    if grid is not None and (grid.has_up_stairs or grid.has_down_stairs):
                        tag = "stairs"
                    elif not stairs:
                        tag = "frontier"
                    else:
                        nearest = lambda cell: min(game_distance(cell, stair) for stair in stairs)
                        tag = "toward" if nearest(target) < nearest(board.player.position) else "away"
                decided.append((board.turn, kind, policy.last_reason, key, tag))
                tour = getattr(policy, deep_teleport.LEAVE_TOUR_MEMORY, None)
                self.toured[board.turn] = 0 if tour is None else tour[1]
                if onto is not None and raw["turn"] >= onto[0]:
                    break
                live_reason, live_key = self.live[count]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return decided

    @staticmethod
    def tags(decided):
        return collections.Counter(tag for _turn, kind, _reason, _key, tag in decided
                                   if kind == deep_t1_verdict.LEAVE and tag is not None)


class N1c227LeaveStairsFirstTest(_Replay):
    DIRECTORY, BOARDS = "n1c-227-trap-death-1201", "boards-89f.jsonl.xz"

    @staticmethod
    def live_keys(rows, boards):
        # The extractor keeps one board per live decision, in order.
        return [(reason, key) for _sequence, _turn, reason, key, _cell in rows]

    def test_the_record(self):
        walks = [row for row in self.live if row[0] == deep_teleport.STUCK_WALK_REASON]
        self.assertEqual(len(walks), 233)
        last = parse_snapshot(copy.deepcopy(self.boards[-1]), self.monrace)
        downstairs = {grid.position for grid in last.grids.values() if grid.has_down_stairs}
        self.assertGreaterEqual(len(downstairs), 4)
        self.assertIn(DOWNSTAIRS_89F, downstairs)

    def test_the_leave_walk_heads_for_a_staircase(self):
        tags = self.tags(self.replay())
        self.assertGreaterEqual(tags["stairs"], 270, tags)
        self.assertLessEqual(tags["frontier"] + tags["away"] + tags["toward"], 15, tags)

    def test_revert_tours_the_frontiers(self):
        tags = self.tags(self.replay(revert=True))
        self.assertLessEqual(tags["stairs"], 5, tags)
        self.assertGreaterEqual(tags["frontier"] + tags["away"] + tags["toward"], 200, tags)

    def test_on_a_downstairs_the_leave_takes_it(self):
        turn, kind, reason, key, _tag = self.replay(onto=(ON_STAIRS_TURN, DOWNSTAIRS_89F))[-1]
        self.assertEqual((turn, kind, reason, key),
                         (ON_STAIRS_TURN, deep_t1_verdict.LEAVE, "sensed-t1:stairs", DOWN_STAIRS_KEY))

    def test_revert_walks_off_the_downstairs(self):
        rows = self.replay(revert=True, onto=(ON_STAIRS_TURN, DOWNSTAIRS_89F))
        self.assertNotEqual(rows[-1][3], DOWN_STAIRS_KEY, rows[-1])


class N1b424LeaveStairsFirstTest(_Replay):
    DIRECTORY, BOARDS = "deep-leave-stairs-1201", "boards-83f.jsonl.xz"

    @staticmethod
    def live_keys(rows, boards):
        by_turn = {turn: (reason, key) for turn, reason, key in rows}
        return [by_turn[board["turn"]] for board in boards]

    def test_the_record(self):
        reasons = collections.Counter(reason for reason, _key in self.live)
        self.assertEqual(reasons[deep_teleport.STUCK_WALK_REASON], 692)
        self.assertEqual(self.live[-1], ("sensed-t1:stairs", "<"))

    def test_the_leave_walk_heads_for_the_stairs_and_the_tour_is_bounded(self):
        decided = self.replay()
        tags = self.tags(decided)
        self.assertGreaterEqual(tags["stairs"] + tags["toward"], 200, tags)
        # "away" is measured from the player's cell on each board: since the second change of
        # 2026-12-02 the tour keeps its frontier until reached (deep_teleport ``stuck_key``), and
        # a route that bends nearer a staircase than its frontier tags its last steps "away"
        # (49 here, 30 or fewer before; the revert below tours away 250 times and more).
        self.assertLessEqual(tags["away"], 60, tags)
        # The frontier steps reach the bound, and Recall is read in place of the next one.
        recalls = [row for row in decided if row[2] == deep_teleport.STUCK_RECALL_REASON]
        self.assertTrue(recalls)
        self.assertEqual(self.toured[recalls[0][0]], deep_teleport.LEAVE_FRONTIER_STEPS)
        # A step the step gate replaced by a detection cast was walked to and counts: the boards
        # answered by the walk itself are a few fewer.
        before = [row for row in decided if row[0] < recalls[0][0] and row[4] in ("toward", "away", "frontier")]
        self.assertLessEqual(len(before), deep_teleport.LEAVE_FRONTIER_STEPS)

    def test_revert_tours_away_from_the_stairs(self):
        decided = self.replay(revert=True)
        tags = self.tags(decided)
        self.assertEqual(tags["stairs"], 0, tags)
        self.assertGreaterEqual(tags["away"], 250, tags)
        self.assertFalse([row for row in decided if row[2] == deep_teleport.STUCK_RECALL_REASON])


if __name__ == "__main__":
    unittest.main()
