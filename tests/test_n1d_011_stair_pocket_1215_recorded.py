"""A pocket whose only stair is one the ladder refuses is sealed (n1-d life-011, Angband 48F, 1215).

Recorded (tests/extract_n1d_011_stair_pocket_1215_fixture.py, ``n1d-011-stair-pocket-1215``):
n1-d life-011 (Zombie Magic-Eater Lv41, HP 775/794, build bot-0bc441724) was stopped at 2026-12-15
02:59:42 by ``loop-detected`` (the cell window: 40 decisions over (15,28) (16,26) (16,27) (17,26)
(17,28) and the landing (19,93)).  On the explored 49F it walked to an up stair
(``stuck:seek-stairs``) and went up (``stuck:ascend``, which defers the descent and notes the flight:
the down stair it lands on leads back to that 49F, fled_floor_stairs).  On the 48F arrival
(16,27) it cast *Destruction* at once (``emergency:destruction:absorbed-power``), mapped the circle,
and stood in a 5-cell pocket of known walls whose one stair was that down stair under it.
sealed_pocket ``sealed_region`` read any stair as a way out, so neither the melt
(``livelock:stone-to-mud``) nor the circle's Teleportation answered; the ladder's stair walk refuses
the stair (descent deferred, ``leads_back``), and the idle fallback paced the pocket
(``stuck:wander``, 31 decisions, a six-move round) until the stuck escape read the circle's
Teleportation (17786) and the window filled two decisions later.

Now a stair is a way out of a pocket only when the stuck ladder takes it (ladder_idle
``leaves_floor_by``, the same test as its walk to the known stairs and deep_stairs').

DECLARED REPLAY (``ReplayTest``): a fresh production policy with the checkpoint's absorption record
and descent deferral, and the fled-floor record of the stair under the arrival (what the live
``stuck:ascend`` noted); the deep fall guard's absorbed detection is patched to held (live, the
guard cast the absorbed Detect Traps on this floor: 3015163 and 3015172, so it was held and
reliable; the fresh policy has no staff list).  The boards 3015141, 3015147 and 3015154 are fed
through ``choose_key`` open-loop.  On 3015154, the first live ``stuck:wander`` board, the fixed
policy melts (absorbed Stone to Mud, 'mBg7'); with the old stair test it gives the live
``stuck:wander`` '9'.

DECLARED CAPTURED (``PocketTest``): the board 3015423 (the last wander; on the lone 3015190 board, without the
walls the earlier boards showed, a neighbour is still unknown) as recorded; ``sealed_region`` and ``key``
asked on a policy with the same deferral and record.
The control (``test_a_stair_the_ladder_takes_is_still_a_way_out``) is constructed from the 3015423
board: the up stair (the record's down stair changed to an up stair) is one the ladder takes.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_fall_guard, fled_floor_stairs, sealed_pocket
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, skill

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-011-stair-pocket-1215"
FLOOR = (1, 48, 0)
STAIR = Position(16, 27)  # the arrival's down stair back to the explored 49F
POCKET = {Position(15, 28), Position(16, 26), Position(16, 27), Position(17, 26), Position(17, 28)}
ARRIVAL, FLASH, FIRST_WANDER, LAST_WANDER = 3015141, 3015147, 3015154, 3015423
MELT_REASON = f"{sealed_pocket.REASON}:absorbed-power"


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


def _old_stair_test(policy, snapshot):
    """The stair test before the fix: every stair is a way out."""
    return lambda grid: (grid.has_up_stairs or grid.has_down_stairs or grid.has_entrance
                         or grid.has_quest_exit)


OLD = mock.patch.object(sealed_pocket, "_stair_way_out", _old_stair_test)
HELD = mock.patch.object(deep_fall_guard, "_absorbed_detection", return_value=True)


class _Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {raw["turn"]: raw for raw in _xz("boards.json.xz")}
        cls.live = _xz("live-decisions.json.xz")
        cls.state = _xz("absorbed.json.xz")

    def board(self, turn):
        return parse_snapshot(copy.deepcopy(self.boards[turn]), self.monrace)

    def policy(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy = _policy(Path(scratch.name), dict(self.monrace))
        policy._me_staff_sequence = MeStaffSequence(absorbed=dict(self.state["absorbed"]))
        policy._descent_blocked = self.state["descent_blocked"]
        policy._descent_block_countdown = self.state["descent_block_countdown"]
        setattr(policy, fled_floor_stairs.MEMORY, {FLOOR: frozenset({STAIR})})
        return policy

    def choose(self, policy, turn):
        skill(policy, self.boards[turn])
        snapshot = self.board(turn)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return str(policy.choose_key(snapshot))


class RecordTest(_Base):
    def test_the_record(self):
        tail = [row for row in self.live if row[1] >= ARRIVAL]
        reasons = [row[2] for row in tail]
        self.assertEqual(reasons[0], "emergency:destruction:absorbed-power")
        self.assertEqual(reasons.count("stuck:wander"), 31)
        wander_cells = {Position(row[4], row[5]) for row in tail if row[2] == "stuck:wander"}
        self.assertEqual(wander_cells, POCKET)
        self.assertEqual(reasons[-2:], ["emergency:destruction:absorbed-power", "loop-detected"])
        self.assertIn(sealed_pocket.TELEPORT_REASON, reasons)
        self.assertNotIn(sealed_pocket.REASON, " ".join(reasons))
        before = [row[2] for row in self.live if row[1] < ARRIVAL]
        self.assertEqual(before[-1], "stuck:ascend")
        self.assertTrue(self.state["descent_blocked"])
        self.assertTrue(self.board(ARRIVAL).grid_at(STAIR).has_down_stairs)
        self.assertEqual(self.board(ARRIVAL).floor_key, FLOOR)


class ReplayTest(_Base):
    def replay(self):
        policy = self.policy()
        for turn in (ARRIVAL, FLASH):
            self.choose(policy, turn)
        return policy, self.choose(policy, FIRST_WANDER)

    def test_the_first_wander_board_melts_out(self):
        with HELD:
            policy, key = self.replay()
        self.assertEqual((policy.last_reason, key), (MELT_REASON, "mBg7"))

    def test_the_old_stair_test_wanders_as_live(self):
        with HELD, OLD:
            policy, key = self.replay()
        live = next(row for row in self.live if row[1] == FIRST_WANDER)
        self.assertEqual(live[2:4], ["stuck:wander", "9"])
        self.assertEqual((policy.last_reason, key), ("stuck:wander", "9"))


class PocketTest(_Base):
    def asked(self, turn):
        policy = self.policy()
        snapshot = self.board(turn)
        policy.prime(snapshot)
        return policy, snapshot

    def test_the_pocket_is_sealed_and_melted(self):
        for turn in (LAST_WANDER,):
            with self.subTest(turn=turn):
                policy, snapshot = self.asked(turn)
                self.assertEqual(sealed_pocket.sealed_region(policy, snapshot), POCKET)
                key = sealed_pocket.key(policy, snapshot)
                self.assertIsNotNone(key)
                self.assertTrue(policy.last_reason.startswith(sealed_pocket.REASON), policy.last_reason)

    def test_the_old_stair_test_read_the_pocket_open(self):
        for turn in (LAST_WANDER,):
            with self.subTest(turn=turn), OLD:
                policy, snapshot = self.asked(turn)
                self.assertIsNone(sealed_pocket.sealed_region(policy, snapshot))
                self.assertIsNone(sealed_pocket.key(policy, snapshot))

    def test_a_stair_the_ladder_takes_is_still_a_way_out(self):
        policy, snapshot = self.asked(LAST_WANDER)
        grids = dict(snapshot.grids)
        grids[STAIR] = replace(grids[STAIR], has_down_stairs=False, has_up_stairs=True,
                               in_view=True)
        opened = replace(snapshot, grids=grids)
        self.assertIsNone(sealed_pocket.sealed_region(policy, opened))


if __name__ == "__main__":
    unittest.main()
