"""Two loop-detected stops of 2026-11-29 (bot main d0b1d7c5f) that were no loops.

A. n1-c life-225 (zombie Magic-Eater CL39, digging skill 17, Angband 69F), 04:58:24: exploring
   through a cave of rubble, the walk dug each pile in its way ('T4', 「岩石をくずしている。」 then
   「岩石をくずした。」 and a step).  A monster in the ESP range disturbed the command's repeat, so
   each decision was one try (tunnel-execution.cpp:77, ``skill_dig > randint0(20 * power)`` with
   rubble's power 10: 17 in 200, about 12 tries a pile), and three piles from (11,167) to
   (10,163) put 40 decisions on six cells: the driver's cell window (cli._is_looping) stopped it
   16 tries into the third pile.  Pinned: a board that reports the previous try (DIG_TRY_MESSAGES)
   under a ``T`` that digs on, within the dig predicate (tunnel_feasibility ``digging_on``,
   ``not_dug``'s 100 tries a cell), is no confined decision for any reason; the same decisions
   with the reports taken away, and the guard before the rule, still stop.  Past the bound the
   walk gives the pile up (``_blocked_rubble``) and routes on.

B. n1-b life-423 (Klackon Magic-Eater CL29, Angband 29F), 03:56:48: on grass at (2,25) under a
   row of trees (terrain 96, rows 3-4) with granite behind them (row 5), the sealed-pocket escape
   (livelock:stone-to-mud) aimed the absorbed Stone to Mud at (5,22), (5,28) and (5,25), five
   uses a wall, then the same from (2,26): no board changed.  The game: a beam ends on the first
   grid without PROJECTION (projection-path-calculator.cpp:94 project_stop), a tree has MOVE but
   neither LOS nor PROJECTION (lib/edit/TerrainDefinitions.jsonc TREE), and KILL_WALL changes only
   a STONE grid (effect/effect-feature.cpp:232), which a tree is not: every beam stopped on a tree
   and left it standing.  The bot read a passable grid as one a beam crosses and every TUNNEL
   grid but permanent rock as one it melts.  Pinned: with the terrain facts no line through the
   trees is aimed (sealed_pocket ``opens``), the policy without them (the old reading) aims the
   live cast, and a use whose board shows the wall standing with no melt and no failed use named
   marks the wall ``unchanged``: it is not aimed at again on the floor visit.

Recorded (tests/extract_loop_false_positives_1129_fixtures.py): the first board of every turn
decided on from each stop floor's arrival to the stop, the live decisions, and the absorbed-power
lists of the incident capture's town-arrival checkpoint.

DECLARED CONSTRUCTED:
* each floor is replayed from a fresh production policy primed with its arrival board, every
  decision completed with the live key (the boards are the live ones, so they stay where the live
  keys left the player);
* the absorbed-power lists are the checkpoint's; for A every charge is full (the town visit's
  inn night refilled them; with the checkpoint's empty *Destruction* the means-spent return
  answers the arrival instead of the live detection);
* B's old reading is the same policy with the two terrain facts emptied (the fallback of a
  policy built without them is the reading before the fix);
* A's bound: the tries on the pile set to NOT_DUG_OVER_ATTEMPTS on the stop board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import cli, sealed_pocket, tunnel_feasibility
from hengbot.loop_detection import LOOP_WINDOW
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "loop-false-positives-1129"
RUBBLE_STOP = 4105168
DIG_CELL, PILE = Position(10, 163), Position(10, 162)
TREE_FIRST_CAST, TREE_STOP = 3803276, 3803548
TREE_CELL = Position(2, 25)
GRANITE_BEHIND_TREES = (Position(5, 22), Position(5, 25), Position(5, 28))
TREE = 96
CAST_PREFIX = "mB"  # the absorbed wand list (me_menu): 'mB' + letter + direction


def _xz(case, name):
    return lzma.decompress((FIXTURE / case / name).read_bytes()).decode("utf-8")


class _Floor:
    """One stop floor's recorded boards, replayed with the live keys."""

    def __init__(self, case, monrace, *, full_charges):
        self.boards = [json.loads(line) for line in _xz(case, "boards.jsonl.xz").splitlines()
                       if line.strip()]
        self.live = {}
        for turn, reason, key, _sequence in json.loads(_xz(case, "live-decisions.json.xz")):
            if reason != "loop-detected":
                self.live.setdefault(turn, (reason, key))
        self.lists = json.loads(_xz(case, "me-device-lists.json.xz"))
        self.monrace = monrace
        self.full_charges = full_charges

    def _rows(self, rows):
        if not self.full_charges:
            return tuple(rows)
        full = []
        for row in rows:
            row = dict(row)
            if "current" in row:
                row["current"] = row["max"]
            if "charging" in row:
                row["charging"] = 0
            full.append(row)
        return tuple(full)

    def policy(self, directory):
        policy = _policy(Path(directory), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, self._rows(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        return policy

    def replay(self, policy, *, first=None, last=None, index=0, previous=None):
        """Yield (board, key, reason) of each recorded board, then complete it with the live key;
        ``previous`` is the owner of the live key posted before ``first``."""
        for raw in self.boards:
            if first is not None and raw["turn"] < first:
                continue
            if last is not None and raw["turn"] > last:
                return
            raw = copy.deepcopy(raw)
            index += 1
            if previous is not None:
                raw["_completed_operation_sequence"] = index
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            yield board, key, policy.last_reason
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)


def _without_messages(board):
    from dataclasses import replace
    return replace(board, messages=())


class _CellWindow:
    """The driver's cell loop guard as cli's dungeon loop runs it (recent_cells, the window)."""

    def __init__(self, *, with_policy=True, strip_messages=False):
        self.recent = deque(maxlen=LOOP_WINDOW * 4)
        self.position = self.player = None
        self.with_policy, self.strip = with_policy, strip_messages
        self.stopped = None

    def feed(self, policy, board, key, reason):
        seen = _without_messages(board) if self.strip else board
        applies = cli._cell_loop_guard_applies(
            seen, reason, self.position, self.player, key,
            policy if self.with_policy else None)
        self.position, self.player = board.player.position, board.player
        if not applies:
            self.recent.clear()
            return
        self.recent.append((board.floor_key, board.player.position.y, board.player.position.x))
        if self.stopped is None and cli._is_looping(self.recent, window=LOOP_WINDOW):
            self.stopped = board.turn


class RubbleDigLoop1129RecordedTest(unittest.TestCase):
    """A: n1-c life-225's rubble on Angband 69F."""

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.floor = _Floor("n1c-225", cls.monrace, full_charges=True)
        cls.directory = TemporaryDirectory()
        cls.policy = cls.floor.policy(cls.directory.name)
        cls.windows = {"fixed": _CellWindow(), "reverted": _CellWindow(with_policy=False),
                       "no-report": _CellWindow(strip_messages=True)}
        cls.decided = []
        for board, key, reason in cls.floor.replay(cls.policy):
            for window in cls.windows.values():
                window.feed(cls.policy, board, key, reason)
            cls.decided.append((board, key, reason))

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def test_the_replay_is_the_record(self):
        board, key, reason = self.decided[-1]
        self.assertEqual((board.turn, board.player.position, key, reason),
                         (RUBBLE_STOP, DIG_CELL, "T4", "explore"))
        self.assertIn(board.grids[PILE].terrain_id, tunnel_feasibility.CAN_DIG_POWER_BY_TERRAIN_ID)
        # The third pile: every decision on (10,163) digs it, as live did.
        here = [(row[1], row[0].turn) for row in self.decided if row[0].player.position == DIG_CELL]
        self.assertEqual({key for key, _turn in here}, {"T4"})
        self.assertEqual(len(here), sum(1 for raw in self.floor.boards
                                        if raw["turn"] >= here[0][1]))

    def test_a_dig_reported_by_the_game_is_no_loop(self):
        self.assertIsNone(self.windows["fixed"].stopped)
        # The guard before the rule stopped the run where the live bot stopped ...
        self.assertEqual(self.windows["reverted"].stopped, RUBBLE_STOP)
        # ... and so does the rule when the game reports no dig.
        self.assertIsNotNone(self.windows["no-report"].stopped)

    def test_past_the_bound_the_walk_gives_the_pile_up(self):
        board = self.decided[-1][0]
        pile = board.grids[PILE]
        self.assertLess(tunnel_feasibility.tries(self.policy, board, pile),
                        tunnel_feasibility.NOT_DUG_OVER_ATTEMPTS)
        self.assertTrue(tunnel_feasibility.digging_on(self.policy, board, "T4"))
        policy = copy.deepcopy(self.policy)
        memory = tunnel_feasibility._memory(policy, board)
        memory.tries[(PILE, pile.terrain_id)] = float(tunnel_feasibility.NOT_DUG_OVER_ATTEMPTS)
        memory.posted = None
        self.assertFalse(tunnel_feasibility.digging_on(policy, board, "T4"))
        with contextlib.redirect_stdout(io.StringIO()):
            policy.choose_key(board)
        self.assertIn((PILE.y, PILE.x), policy._blocked_rubble)


class TreeMeltLoop1129RecordedTest(unittest.TestCase):
    """B: n1-b life-423's trees on Angband 29F."""

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.floor = _Floor("n1b-423", cls.monrace, full_charges=False)
        cls.directory = TemporaryDirectory()
        cls.policy = cls.floor.policy(cls.directory.name)
        for _decision in cls.floor.replay(cls.policy, last=TREE_FIRST_CAST - 1):
            pass
        before = [raw["turn"] for raw in cls.floor.boards if raw["turn"] < TREE_FIRST_CAST]
        cls.count = len(before)
        reason, key = cls.floor.live[before[-1]]
        cls.previous = reason if key else None

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def _from_first_cast(self, *, old_reading):
        policy = copy.deepcopy(self.policy)
        if old_reading:
            policy._stone_terrain_ids = frozenset()
            policy._walkable_unprojectable_terrain_ids = frozenset()
        decided = []
        for board, key, reason in self.floor.replay(policy, first=TREE_FIRST_CAST, index=self.count,
                                                     previous=self.previous):
            # The aim of this decision's use, before the next board's observation clears it.
            aim = sealed_pocket._memory(policy, board).aimed
            decided.append((board, key, reason,
                            aim if key and key.startswith(CAST_PREFIX) else None))
        return policy, decided

    def test_no_line_through_the_trees_is_aimed(self):
        policy, decided = self._from_first_cast(old_reading=False)
        board = decided[0][0]
        self.assertEqual(board.player.position, TREE_CELL)
        for wall in GRANITE_BEHIND_TREES:
            self.assertFalse(sealed_pocket.opens(policy, board, TREE_CELL, wall), wall)
        self.assertEqual(board.grids[Position(3, 25)].terrain_id, TREE)
        self.assertTrue(board.grids[Position(3, 25)].passable)
        casts = [(b.turn, key) for b, key, _reason, _aim in decided if key and key.startswith(CAST_PREFIX)]
        self.assertEqual(casts, [])

    def test_the_old_reading_casts_once_a_wall(self):
        policy, decided = self._from_first_cast(old_reading=True)
        first_board, first_key, first_reason, _aim = decided[0]
        # The old reading is the live one: the first board's cast at (5,22) through the trees.
        self.assertEqual(self.floor.live[first_board.turn], (first_reason, first_key))
        # No wall is aimed at again after a use that changed nothing (live: five a wall).
        aimed = []
        failed_before = []
        for (_board, _key, _reason, aim), following in zip(decided, decided[1:] + [None]):
            if aim is None:
                continue
            aimed.append((aim[3].y, aim[3].x))
            failed_before.append(following is not None and any(
                text in message for message in following[0].messages
                for text in sealed_pocket.USE_FAILED_MESSAGES))
        repeats = [wall for index, wall in enumerate(aimed)
                   if wall in aimed[:index] and not failed_before[aimed.index(wall)]]
        self.assertTrue(aimed)
        self.assertEqual(repeats, [])
        self.assertTrue({(wall.y, wall.x) for wall in GRANITE_BEHIND_TREES}
                        & sealed_pocket._memory(policy, decided[-1][0]).unchanged)


if __name__ == "__main__":
    unittest.main()
