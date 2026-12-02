"""The 50F+ LEAVE's frontier tour keeps the frontier it picked until it is reached, stops being a
goal or has no route; no test measured from the player's cell drops it (deep_teleport
``stuck_key`` / ``_tour_step``, the second change of 2026-12-02).

n1-c life-228 (zombie Magic-Eater Lv50, HP 1053, Angband 76F, build bot-825a13bcc, overextend
ceiling 73), 2026-12-02 22:07:15 - 22:07:29: under the deep_t1_verdict LEAVE the tour picked the
frontier (51,106) east (32 from the staircase (23,97), the player at (49,82) 33).  One step on, at
(48,84) (31), the kept frontier was "passed" (farther from the staircase than the player) and
dropped, and the nearest frontier of all, (49,80) west, was picked; at (49,82) it was passed in
turn and (51,106) picked again.  The walk went (48,83) <-> (49,82) until deep_turnback refused the
second lap and read Recall (``stuck:deep-recall``, turn 34202429).  8 of the 9 ``stuck:deep-recall``
reads of the first 0.54 hours of build 825a13bcc were such short back-and-forths.

Recorded: tests/fixtures/n1c-228-tour-passed-1202 (tests/extract_n1c_228_tour_passed_1202_fixture.py),
the 33 decided boards of the 76F visit.

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, the overextend
  ceiling of the live rows (73) set, each decision completed with the live key;
* the absorbed-power lists are an earlier checkpoint's of the same life (turn 31621372);
* the walk on the last board (``walk``) moves the player by the replay's own keys on that one board
  (the monsters do not move, the turn goes up by one a step);
* the revert: the kept frontier dropped once the player stands nearer a staircase than it (the
  rule before this change), emulated around ``_tour_step``.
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

from hengbot import deep_teleport
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-tour-passed-1202"
CEILING = 73
EAST = Position(51, 106)
A, B = Position(48, 83), Position(49, 82)
PICKED = 34202409  # the board the tour picked (51,106)
STOP = 34202429
OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _aim(cell, key):
    key = (key or "").lstrip("T")
    if key not in OFFSETS:
        return None
    dy, dx = OFFSETS[key]
    return Position(cell.y + dy, cell.x + dx)


def passed_drop():
    """The rule before this change: a kept frontier farther from a staircase than the player is
    dropped (``stuck_key`` then picks afresh)."""
    original = deep_teleport._tour_step

    def tour_step(policy, snapshot, target, cells):
        if target is not None:
            stairs, _frontiers = deep_teleport._stuck_goals(policy, snapshot)
            here = snapshot.player.position
            if stairs and (deep_teleport._stairs_distance(target, stairs)
                           > deep_teleport._stairs_distance(here, stairs)):
                return None, None
        return original(policy, snapshot, target, cells)
    return mock.patch.object(deep_teleport, "_tour_step", tour_step)


class N1c228TourPassed1202RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-76f.jsonl.xz").splitlines() if line.strip()]
        by_turn = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.live = [by_turn[board["turn"]] for board in cls.boards]
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def _fresh(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        policy._overextend_ceiling = CEILING
        return policy

    def _decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        tour = getattr(policy, deep_teleport.LEAVE_TOUR_MEMORY, None)
        return board, key, (tour[3] if tour is not None and len(tour) > 3 else None)

    def replay(self, *, revert=()):
        """[(turn, cell, reason, key, the tour's kept frontier)] of every board."""
        decided = []
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = self._fresh()
            previous = None
            for count, raw in enumerate(self.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board, key, kept = self._decide(policy, raw)
                decided.append((board.turn, board.player.position, policy.last_reason, key, kept))
                live_reason, live_key = self.live[count]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return decided

    def walk(self, *, revert=(), steps=16):
        """(cells, reasons) of the replay's own walk keys on the last board."""
        with contextlib.ExitStack() as stack:
            for patch in revert:
                stack.enter_context(patch)
            policy = self._fresh()
            for count, raw in enumerate(self.boards[:-1]):
                self._decide(policy, copy.deepcopy(raw))
                _reason, key = self.live[count]
                if key:
                    policy.confirm_key_posted(key)
            last = self.boards[-1]
            cell = Position(last["player"]["y"], last["player"]["x"])
            cells, reasons = [], []
            for step in range(steps):
                raw = copy.deepcopy(last)
                raw["turn"] = last["turn"] + step
                raw["player"]["y"], raw["player"]["x"] = cell.y, cell.x
                _board, key, _kept = self._decide(policy, raw)
                cells.append(cell)
                reasons.append(policy.last_reason)
                aim = _aim(cell, key)
                if policy.last_reason != deep_teleport.STUCK_WALK_REASON or aim is None:
                    break
                policy.confirm_key_posted(key)
                cell = aim
            return cells, reasons

    def test_the_record(self):
        self.assertEqual(self.live[-1][0], deep_teleport.STUCK_RECALL_REASON)
        tail = [((board["player"]["y"], board["player"]["x"]), key)
                for board, (_reason, key) in zip(self.boards[-6:-1], self.live[-6:-1])]
        self.assertEqual(tail[-4:], [((48, 84), "4"), ((48, 83), "1"), ((49, 82), "9"), ((48, 83), "1")])

    def test_the_tour_keeps_its_frontier(self):
        decided = self.replay()
        kept = {row[4] for row in decided if row[0] >= PICKED and row[2] == deep_teleport.STUCK_WALK_REASON}
        self.assertEqual(kept, {EAST})
        self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, {row[2] for row in decided})
        # From A the walk goes on east, not back to B.
        self.assertNotIn(B, {_aim(row[1], row[3]) for row in decided if row[0] > PICKED and row[1] == A})

    def test_revert_reads_recall_as_live(self):
        decided = self.replay(revert=(passed_drop(),))
        self.assertEqual(decided[-1][2], deep_teleport.STUCK_RECALL_REASON)
        kept = {row[4] for row in decided if row[0] >= PICKED and row[2] == deep_teleport.STUCK_WALK_REASON}
        self.assertIn(Position(49, 80), kept)

    def test_the_walk_goes_on_without_recall(self):
        cells, reasons = self.walk()
        self.assertGreaterEqual(len(cells), 8)
        self.assertEqual(len(cells), len(set(cells)), cells)
        self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, reasons)


if __name__ == "__main__":
    unittest.main()
