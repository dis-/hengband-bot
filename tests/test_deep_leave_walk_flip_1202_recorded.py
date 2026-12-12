"""The 50F+ LEAVE's frontier tour keeps the frontier it picked; one watched mover going round
alone is refused on the second lap (deep_teleport ``_tour_step``, deep_turnback ``second_lap``,
2026-12-02).

n1-c life-228 (zombie Magic-Eater Lv50, HP 1028, Angband 83F, build bot-06975e862) was stopped by
the viewing server's loop detector at 2026-12-02 17:24:13 (turn 31656360): under the
deep_t1_verdict LEAVE the stuck walk ``stuck:deep-walk`` went '9' from (15,96) and '1' from
(14,97), 32 decisions, full HP, no hostile in view.  Four staircases were known by detection
(the nearest, (33,104), 20 from (15,96) and 21 from (14,97)) with no known floor to them, so the
tour walked to the frontiers nearer a staircase than the player (``_toward_stairs``).  From
(14,97) the frontier (19,90) (20 from the staircase) was nearer than the player and was walked
to through (15,96); from (15,96) it was no longer nearer, the set was empty and the walk went to
the nearest frontier of all, (11,96), through (14,97).  The 23 ``livelock:recall-escape`` reads of
the 3.3 retained hours before the stop (6.9 an hour, 29% of the forced Recalls) each followed the
same back-and-forth of ``stuck:deep-walk`` (the navigation livelock's valve reading Recall); here
the valve did not fire and the loop detector stopped the floor.  deep_turnback let it through:
its cycle had to be owned by two reasons.

Recorded: tests/fixtures/n1c-228-leave-walk-flip-1202 (tests/extract_n1c_228_leave_walk_flip_1202_fixture.py),
the 104 decided boards of 83F from the LEAVE stretch's start (turn 31655988) to the stop.

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each
  decision completed with the live key: the boards are live's, so the cell the replay aims at
  from each live cell is compared, not where it would have walked;
* the walk on the stop's board (``walk``) moves the player by the replay's own keys on that one
  board (the monsters do not move, the turn goes up by one a step);
* the reverts: the tour picking afresh on each board (``_tour_step`` given no kept frontier),
  and the backstop's rule before this change (two reasons in the cycle);
* the powered *Destruction* (destruction_use ``_powered_ready``, owner 2026-12-12) is unready on
  every board but the one a test names (``ready_at``).  On the first board (31655988) the awake
  勇者『イケタ』 is 18 off with nothing spared within 22: ready, it is cast there in place of the
  approach, and the replay (live keys, no flash) never meets the LEAVE stretch again.  The answers
  above are those of the powered cast unready.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, deep_turnback, destruction_use
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-leave-walk-flip-1202"
A, B = Position(15, 96), Position(14, 97)
FLIP = 31656251  # the first board of the back-and-forth (live '1' from B)
STOP = 31656360
FIRST = 31655988  # the first board: the awake 勇者『イケタ』 18 off (owner 2026-12-12)
UNREADY = -1  # no board: the powered *Destruction* unready on the whole replay
READY = destruction_use._powered_ready
OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _aim(cell, key):
    key = (key or "").lstrip("T")
    if key not in OFFSETS:
        return None
    dy, dx = OFFSETS[key]
    return Position(cell.y + dy, cell.x + dx)


def fresh_tour():
    """The tour before 2026-12-02: a fresh pick on each board."""
    original = deep_teleport._tour_step
    return mock.patch.object(deep_teleport, "_tour_step",
                             lambda policy, snapshot, target, cells: original(policy, snapshot, None, cells)
                             if target is None else (None, None))


def two_reason_guard():
    """The backstop before 2026-12-02: a cycle owned by two reasons, one of them watched."""
    original = deep_turnback.second_lap

    def second_lap(rows):
        period = original(rows)
        if period is None or len({row[2] for row in rows[-2 * period:]}) >= 2:
            return period
        return None
    return mock.patch.object(deep_turnback, "second_lap", second_lap)


class N1c228LeaveWalkFlip1202RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-83f.jsonl.xz").splitlines() if line.strip()]
        by_turn = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.live = [by_turn[board["turn"]] for board in cls.boards]
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def setUp(self):
        self.ready_at = UNREADY
        patcher = mock.patch.object(destruction_use, "_powered_ready",
                                    lambda policy, snapshot: snapshot.turn == self.ready_at
                                    and READY(policy, snapshot))
        patcher.start()
        self.addCleanup(patcher.stop)

    def _fresh(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        return policy

    def replay(self, *, revert=(), until=STOP):
        """[(turn, cell, reason, key, aim, the tour's kept frontier)] of every board."""
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = self._fresh()
            previous = None
            for count, raw in enumerate(self.boards):
                if raw["turn"] > until:
                    break
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                tour = getattr(policy, deep_teleport.LEAVE_TOUR_MEMORY, None)
                decided.append((board.turn, board.player.position, policy.last_reason, key,
                                _aim(board.player.position, key), tour[3] if tour is not None and len(tour) > 3 else None))
                live_reason, live_key = self.live[count]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return decided

    def walk(self, *, revert=(), steps=24):
        """The cells the replay's own walk keys take the player through on the stop's board."""
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = self._fresh()
            for count, raw in enumerate(self.boards):
                raw = copy.deepcopy(raw)
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    policy.choose_key(board)
                reason, key = self.live[count]
                if key:
                    policy.confirm_key_posted(key)
            last = copy.deepcopy(self.boards[-1])
            cells, reasons = [], []
            cell = Position(last["player"]["y"], last["player"]["x"])
            for step in range(steps):
                raw = copy.deepcopy(last)
                raw["turn"] = last["turn"] + 1 + step
                raw["player"]["y"], raw["player"]["x"] = cell.y, cell.x
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                cells.append(cell)
                reasons.append(policy.last_reason)
                aim = _aim(cell, key)
                if policy.last_reason != deep_teleport.STUCK_WALK_REASON or aim is None:
                    break
                policy.confirm_key_posted(key)
                cell = aim
            return cells, reasons

    def test_the_record(self):
        flip = [(board["turn"], (board["player"]["y"], board["player"]["x"]), key)
                for board, (reason, key) in zip(self.boards, self.live)
                if board["turn"] >= FLIP and reason == deep_teleport.STUCK_WALK_REASON]
        self.assertEqual(len(flip), 33)
        self.assertEqual({(cell, key) for _turn, cell, key in flip}, {((14, 97), "1"), ((15, 96), "9")})

    def test_the_tour_keeps_its_frontier(self):
        decided = [row for row in self.replay() if row[0] >= FLIP]
        walks = [row for row in decided if row[2] == deep_teleport.STUCK_WALK_REASON]
        self.assertGreaterEqual(len(walks), 25)
        self.assertEqual({row[5] for row in walks}, {Position(19, 90)})
        # From A the walk goes on toward the kept frontier, not back to B.
        self.assertNotIn(B, {row[4] for row in walks if row[1] == A})
        self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, {row[2] for row in decided})
        self.assertNotIn("livelock:recall-escape", {row[2] for row in decided})

    def test_revert_flips_between_two_frontiers(self):
        decided = [row for row in self.replay(revert=(fresh_tour(), two_reason_guard())) if row[0] >= FLIP]
        walks = [row for row in decided if row[2] == deep_teleport.STUCK_WALK_REASON]
        self.assertEqual({(row[1], row[4]) for row in walks}, {(A, B), (B, A)})

    def test_the_walk_reaches_its_frontier(self):
        # From B through A on to the cell beside the kept frontier (19,90), each cell once; there
        # the frontier is seen and the floor's own ladder (a detection) answers.
        cells, reasons = self.walk()
        self.assertEqual(len(cells), len(set(cells)), cells)
        self.assertEqual(cells[:2], [B, A])
        self.assertEqual(cells[-1], Position(18, 90))
        self.assertEqual(reasons[:-1], [deep_teleport.STUCK_WALK_REASON] * (len(cells) - 1))
        self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, reasons)
        self.assertNotIn("livelock:recall-escape", reasons)

    def test_revert_walks_back_and_forth(self):
        # Back to B, and the navigation livelock's valve reads Recall (the 23 reads of the 3.3 hours).
        cells, reasons = self.walk(revert=(fresh_tour(), two_reason_guard()))
        self.assertEqual(cells, [B, A, B])
        self.assertEqual(reasons[-1], "livelock:recall-escape")

    def test_the_powered_cast_on_the_first_board(self):
        """Owner 2026-12-12 (「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険な
        モンスターを消す」): the awake T1 18 off is within the powered radius and nothing spared is
        within 22: the powered *Destruction* in place of the approach's step."""
        self.assertEqual(self.replay(until=FIRST)[0][2:4], ("sensed-t1:approach-destruction", "6"))
        self.ready_at = FIRST
        self.assertEqual(self.replay(until=FIRST)[0][2:4], ("emergency:destruction:powered", "UA3"))

    def test_the_guard_refuses_one_mover_going_round(self):
        # The tour reverted: the backstop alone ends the back-and-forth with Recall on its second
        # lap (A-B-A-B), not the loop detector's stop.
        decided = [row for row in self.replay(revert=(fresh_tour(),)) if row[0] >= FLIP]
        refused = [row for row in decided if row[2] == deep_teleport.STUCK_RECALL_REASON]
        self.assertTrue(refused, decided[:8])
        before = [row for row in decided if row[0] < refused[0][0]]
        self.assertLessEqual(len(before), 4, before)
        self.assertEqual(deep_t1_verdict.LEAVE, "leave")


if __name__ == "__main__":
    unittest.main()
