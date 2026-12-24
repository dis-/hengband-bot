"""n1-d life-019 (Magic-Eater Lv46), Angband 94F, stopped 2026-12-24 00:23:07 (turn 4718019): the
exploration was over, and the count that brings the stuck escape was cleared by walks and casts that
were no progress.

94F lies past the lowered cap 85F (overextend_ceiling), so no stair down is taken and the only
known stair up (25,165) had no walk to it.  From decision 101089 the explore was over
(explored_floor ``spent``: 300 explore decisions had grown the map by less than 0.5%) and the
explore rung declined its walk, but

* the stuck escape still took the frontiers for goals the explore goes on from (``stuck:deep-walk``);
* the Detect Evil its walk made due (DEEP_REDETECT_WALK from the last one) cleared the stuck count
  on 101180 and 101287: 60 more ``stuck:wander`` before the escape went on, each time;
* the oscillation's breakout still walked one explore step and cleared the stuck count: from 101381
  every tenth wander was ``breakout:seek-frontier``, no escape came, and the player walked the
  cells (25-26,109-113) until the loop detector stopped the bot.

The fix: one answer (explored_floor ``spent``) for the explore rung, the breakout and the stuck
escape's frontier goals, and the count holds over a detection the walk made due (me_powers
``walk_due_cast``).  The stuck count reaches the escape, and the escape goes for the staircase:
Stone to Mud toward (25,165) (owner 2026-11-15 「岩石溶解で掘る・だめなら帰還」).

Recorded (tests/extract_n1d_019_stuck_wander_1224_fixture.py, its sources and their sha256): the
decisions 101089-101151 (the first 60 wanders and the escape after them) and 101381-101431 (the
last 51 before the stop) with their boards, each window with the policy before its first decision.
DECLARED RECONSTRUCTED there: the boards' completion marks and what the replay to the two policies put
back.  Here: the stuck count before 101089 is 0, the recorded explore of 101088 having cleared it (the
replay's policy was already wandering from 101074); the count then takes 101089 itself, so the escape
comes one board before the record's (``ESCAPE``).
"""
import tests  # noqa: F401 -- isolate live runtime files

import dataclasses
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from hengbot import deep_teleport, explored_floor
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-019-stuck-wander-1224"
FLOOR = (1, 94, 0)
UP_STAIR = Position(25, 165)
WANDER, BREAKOUT = "stuck:wander", "breakout:seek-frontier"
ESCAPE = 59  # the escape window's row the escape is decided on (101148; the record's was 101149)
FLOOR_CELL = Position(5, 39)  # the known floor the escape starts on
DETECT = "me-power:deep-explore-redetect:detect-evil"
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1), "7": (-1, -1),
         "8": (-1, 0), "9": (-1, 1)}


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes())


def _post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def _choose(policy, board):
    with redirect_stdout(io.StringIO()):
        return policy.choose_key(board), policy.last_reason


class N1d019StuckWanderTest(unittest.TestCase):
    def window(self, name):
        """(the policy before the window, its recorded rows, their boards)."""
        policy = restore_checkpoint_bytes(HengbotPolicy, _xz(f"{name}-policy.pkl.xz"))
        if name == "escape":
            policy._stuck_escape_streak = 0  # 101088's explore cleared it (module docstring)
        rows = json.loads(_xz(f"{name}.json.xz"))
        return policy, rows, [parse_snapshot(row["board"], policy._monrace_knowledge)
                              for row in rows]

    def replay(self, policy, rows, boards):
        """[(sequence, key, reason, stuck count)] decided on the recorded boards, the recorded key
        posted on each."""
        decided = []
        for row, board in zip(rows, boards):
            key, reason = _choose(policy, board)
            decided.append((row["sequence"], key, reason, policy._stuck_escape_streak))
            _post(policy, row["key"])
        return decided

    def test_record(self):
        policy, rows, boards = self.window("breakout")
        self.assertEqual({tuple(board.floor_key) for board in boards}, {FLOOR})
        reasons = [row["reason"] for row in rows]
        self.assertEqual(set(reasons), {WANDER, BREAKOUT, DETECT})
        self.assertEqual(reasons.index(DETECT), 1)
        self.assertEqual(reasons.count(BREAKOUT), 4)
        cells = {(board.player.position.y, board.player.position.x) for board in boards[10:]}
        self.assertLessEqual({y for y, _x in cells}, {24, 25, 26})
        self.assertTrue(explored_floor.spent(policy, boards[0]))
        self.assertIn(UP_STAIR, policy._remembered_upstairs)

    def test_the_breakout_leaves_the_stuck_count_on_an_explored_floor(self):
        decided = self.replay(*self.window("breakout"))
        # Before: breakout:seek-frontier on 101391, 101402, 101413 and 101424, the count 0 after each.
        self.assertEqual({reason for _sequence, _key, reason, _count in decided}, {WANDER, DETECT})
        # The Detect Evil on 101382 holds the count (before: 0 after it).
        self.assertEqual(decided[2][3], decided[1][3])
        counts = [count for _sequence, _key, _reason, count in decided[2:]]
        self.assertEqual([after - before for before, after in zip(counts, counts[1:])],
                         [1] * (len(counts) - 1))

    def test_the_escape_goes_for_the_staircase(self):
        policy, rows, boards = self.window("escape")
        self.assertEqual([row["reason"] for row in rows[:ESCAPE + 2]],
                         [WANDER] * (ESCAPE + 1) + [deep_teleport.STUCK_WALK_REASON])
        decided = self.replay(policy, rows[:ESCAPE + 1], boards[:ESCAPE + 1])
        # The same keys as the record until the escape; before, a walk to the frontier (23,59) there.
        self.assertEqual([(key, reason) for _sequence, key, reason, _count in decided[:-1]],
                         [(row["key"], row["reason"]) for row in rows[:ESCAPE]])
        self.assertEqual(decided[-1][2], deep_teleport.STUCK_MELT_REASON)

    def test_the_escape_reaches_the_staircase(self):
        """Constructed beyond the first board: the recorded map walked on by the chosen keys."""
        policy, rows, boards = self.window("escape")
        self.replay(policy, rows[:ESCAPE], boards[:ESCAPE])
        board, reasons = boards[ESCAPE], []
        for _step in range(300):
            key, reason = _choose(policy, board)
            reasons.append(reason)
            if key == "<":
                break
            _post(policy, key)
            board = _moved(board, key, reason)
        self.assertEqual(board.player.position, UP_STAIR, reasons[-5:])
        self.assertEqual(key, "<")
        self.assertNotIn(WANDER, reasons)
        self.assertNotIn(deep_teleport.STUCK_RECALL_REASON, reasons)


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded escape board walked on by the chosen steps and melts
def _moved(board, key, reason):
    """The recorded board after ``key``: a step moves the player onto the known floor, a Stone to Mud
    turns the first wall in its direction into floor (a copy of ``FLOOR_CELL``); another key (a detection)
    changes the turn alone.  The executor's completion mark names ``reason``."""
    board = dataclasses.replace(
        board, turn=board.turn + 3, messages=(), completed_operation_owner=reason,
        completed_operation_receipt={"owner": reason, "refusal": None})
    if key[-1] not in STEPS:
        return board
    here = board.player.position
    dy, dx = STEPS[key[-1]]
    ahead = Position(here.y + dy, here.x + dx)
    grids = dict(board.grids)
    player = board.player
    if len(key) == 1:
        player = dataclasses.replace(player, position=ahead)
    else:
        while ahead not in grids or grids[ahead].passable:  # a mapped corridor cell has no grid
            ahead = Position(ahead.y + dy, ahead.x + dx)
        grids[ahead] = dataclasses.replace(grids[FLOOR_CELL], position=ahead)
    return dataclasses.replace(board, player=player, grids=grids)


if __name__ == "__main__":
    unittest.main()
