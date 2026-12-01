"""A committed leave holds over a T1 shown again and read no T1 alone, and no second lap of a walk
cycle between two movers (n1-a life-546 76F, the fifth stop of the day).

n1-a life-546 (Rogue Lv50, HP 1129, Angband 76F, build bot-36b651837) was stopped by the owner-halt
``loop-detected`` at 2026-12-01 18:46:07 (turn 10716263), two minutes after resuming.  It had come
up from 78F by the stairs (turn 10715916, the leave's '<'), so the descent waited 200 decisions.
From turn 10716159 it walked four laps of ten steps: the approach to a *Destruction*
(sensed-t1:approach-destruction, verdict deep-t1:destroy-walk) '6' '6' '6' '3' '9' from (20,32) to
(20,37), and the leave's stairs walk (stuck:deep-walk, deep-t1:leave-no-safe-approach then
leave-held) '1' '7' '4' '4' '4' back.  On the west cells the floor visit's remembered T1 (index 25,
race 789, remembered by the deep T1 memory) was shown asleep at (16,14), and the shown monster is
judged with its company (threat_tiers ``alone_t1``): no T1 alone there.  The verdict's facts
(``_facts``: the T1s known by ``known_t1s``) changed with it, so the committed ``LEAVE`` was given
up there; east of it the T1 was out of view, remembered, and the leave was chosen again.

The answer (coordinator 2026-12-01): one floor-visit rule.  The facts are the T1 identities of the
floor visit (the known ones and every one the deep T1 memory holds); a committed ``LEAVE`` holds
until the floor is left, a T1 comes within reach of a use (``destroy-in-reach``), the HP falls
under the HP of the last board that read the leave, or a T1 identity it was not chosen for is
learned (``_leave_holds``); a board that knows no T1 but the floor visit's facts hold one keeps it
(``_leave_held``).  The backstop: deep_turnback refuses the step that completes the second lap of
any cycle up to 12 steps between two movers.

Recorded (tests/extract_n1a_546_76f_cycle_1201_fixture.py): the 76F boards from the arrival
(10715917) to the stop board and the live decisions.

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board, each decision
  completed with the live key: the boards are live's, so the window shows the answer on each
  board, not the walk it would have made;
* the descent waits ``DESCENT_BLOCK_DECISIONS`` from the first board, as live's did after its '<'
  from 78F (policy ``_defer_descent``; the checkpoint at the stop read 88 left);
* in the replay the west cells read no verdict (``known_t1s`` empty) where live read
  destroy-walk; the live flip is reproduced by handing ``_committed`` a destroy-walk on the
  replayed (20,32) board;
* the revert reads the facts as ``known_t1s`` alone, holds a leave only on the same facts and
  drops ``_leave_held`` (``_evidence`` is not put back: no known T1 is shown awake here);
* the guard's test feeds deep_turnback ``step_key`` live's lap steps on the recorded boards.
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

from hengbot import deep_t1_verdict, deep_teleport, deep_turnback, t1_spell_range, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import DESCENT_BLOCK_DECISIONS
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-76f-cycle-1201"
WINDOW = (10716156, 10716263)
LAP_START = 10716159
WEST, EAST = Position(20, 32), Position(20, 37)
WEST_BOARD = 10716159


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    key = (key or "").lstrip("T")
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


def _old_facts(policy, snapshot):
    return frozenset((monster.index, monster.race_id)
                     for monster in t1_spell_range.known_t1s(policy, snapshot))


def revert():
    """The verdict before this change: the facts are ``known_t1s`` alone, a leave holds only on
    the same facts, no leave held on a board that knows no T1."""
    return (mock.patch.object(deep_t1_verdict, "_facts", _old_facts),
            mock.patch.object(deep_t1_verdict, "_leave_holds",
                              lambda memory, facts, hp: facts == memory[2] and hp >= memory[3]),
            mock.patch.object(deep_t1_verdict, "_leave_held", lambda policy, snapshot: None))


class N1a54676fCycle1201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-76f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}

    def replay(self, last=WINDOW[1], keep=False, reverted=False):
        """{turn: (cell, reason, key, verdict reason)} of the boards to ``last``; ``keep``: and
        (policy, {turn: board})."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        decided, parsed, previous = {}, {}, None
        with contextlib.ExitStack() as stack:
            for patch in revert() if reverted else ():
                stack.enter_context(patch)
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._descent_blocked = True
            policy._descent_block_countdown = DESCENT_BLOCK_DECISIONS
            for count, raw in enumerate(self.boards):
                if raw["turn"] > last:
                    break
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[raw["turn"]] = (board.player.position, policy.last_reason, key,
                                        deep_t1_verdict.report(policy, board).get("reason"))
                if keep:
                    parsed[raw["turn"]] = board
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        return (decided, policy, parsed) if keep else decided

    def window(self, decided):
        return {turn: row for turn, row in decided.items() if WINDOW[0] <= turn <= WINDOW[1]}

    def test_the_record(self):
        lap = [(turn, *self.live[turn]) for turn in sorted(self.live) if LAP_START <= turn <= WINDOW[1]]
        east = [row for row in lap if row[1] == threat_tiers.APPROACH_REASON]
        west = [row for row in lap if row[1] == deep_teleport.STUCK_WALK_REASON]
        self.assertGreaterEqual((len(east), len(west)), (20, 19))
        self.assertEqual({key for _turn, _reason, key in east}, {"6", "3", "9"})
        self.assertEqual({key for _turn, _reason, key in west}, {"1", "7", "4"})

    def test_the_leave_holds_over_the_lap(self):
        window = self.window(self.replay())
        self.assertTrue(all(row[3] in (deep_t1_verdict.PREFIX + "leave-held",
                                       deep_t1_verdict.PREFIX + "leave-no-safe-approach")
                            for row in window.values()), window)
        self.assertNotIn(threat_tiers.APPROACH_REASON, {row[1] for row in window.values()})
        west = [row for row in window.values() if row[0] == WEST]
        self.assertGreaterEqual(len(west), 4)
        self.assertTrue(all(row[3] == deep_t1_verdict.PREFIX + "leave-held" for row in west), west)
        # Every walk of the window goes the leave's way (west), none back east.
        self.assertFalse([row for row in window.values()
                          if (target := _target(row[0], row[2])) is not None and target.x > row[0].x])

    def test_revert_reads_no_verdict_on_the_west_cell(self):
        window = self.window(self.replay(reverted=True))
        west = [row for row in window.values() if row[0] == WEST]
        self.assertGreaterEqual(len(west), 4)
        self.assertTrue(all(row[3] is None for row in west), west)

    def test_a_destroy_walk_on_the_west_cell_is_held(self):
        found = deep_t1_verdict.Verdict(deep_t1_verdict.DESTROY, deep_t1_verdict.PREFIX + "destroy-walk")
        _decided, policy, boards = self.replay(last=WEST_BOARD - 1, keep=True)
        board = parse_snapshot(copy.deepcopy(next(raw for raw in self.boards if raw["turn"] == WEST_BOARD)),
                               self.monrace)
        self.assertEqual(getattr(policy, deep_t1_verdict.COMMIT)[1], deep_t1_verdict.LEAVE)
        self.assertEqual(deep_t1_verdict._committed(policy, board, found).reason,
                         deep_t1_verdict.PREFIX + "leave-held")
        _decided, policy, boards = self.replay(last=WEST_BOARD - 1, keep=True)
        with contextlib.ExitStack() as stack:
            for patch in revert():
                stack.enter_context(patch)
            self.assertEqual(deep_t1_verdict._committed(policy, board, found).reason,
                             deep_t1_verdict.PREFIX + "destroy-walk")

    def test_the_guard_refuses_the_second_lap(self):
        _decided, policy, boards = self.replay(keep=True)
        setattr(policy, deep_turnback.MEMORY, None)
        answers = []
        for turn in sorted(boards):
            if turn < LAP_START:
                continue
            board, (reason, key) = boards[turn], self.live[turn]
            step = _target(board.player.position, key)
            if step is None:
                continue
            policy.last_reason = reason
            answers.append((turn, deep_turnback.step_key(policy, board, step), policy.last_reason))
        refused = [row for row in answers if row[1] is not None]
        self.assertTrue(refused, answers)
        # The first lap (ten steps) is free.
        self.assertGreater(answers.index(refused[0]), 10)
        self.assertEqual(refused[0][2], deep_teleport.STUCK_RECALL_REASON)

    def test_the_cycle_detector(self):
        a, b, c = Position(1, 1), Position(1, 2), Position(1, 3)
        facts = frozenset({(25, 789)})
        lap = [(a, b, "sensed-t1:approach-destruction", facts, 1129), (b, c, "sensed-t1:approach-destruction", facts, 1129),
               (c, b, deep_teleport.STUCK_WALK_REASON, facts, 1129), (b, a, deep_teleport.STUCK_WALK_REASON, facts, 1129)]
        self.assertIsNone(deep_turnback.second_lap(lap))
        self.assertIsNone(deep_turnback.second_lap(lap + lap[:3]))
        self.assertEqual(deep_turnback.second_lap(lap + lap), 4)
        # One mover alone, a new T1 identity or an HP drop is no cycle to refuse.
        self.assertIsNone(deep_turnback.second_lap([(row[0], row[1], "explore", *row[3:]) for row in lap + lap]))
        self.assertIsNone(deep_turnback.second_lap(lap + lap[:3] + [(b, a, lap[3][2], facts | {(1, 2)}, 1129)]))
        self.assertIsNone(deep_turnback.second_lap(lap + lap[:3] + [(b, a, lap[3][2], facts, 1000)]))


if __name__ == "__main__":
    unittest.main()
