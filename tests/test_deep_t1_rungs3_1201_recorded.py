"""The approach to a *Destruction* keeps one subject on the floor visit (n1-b life-424 81F, the
third stop of the day).

n1-b life-424 (Klackon Magic-Eater Lv38, HP 607, Angband 81F) was stopped by the owner-halt
``loop-detected`` at 2026-12-01 08:13:20 (turn 8702986), HP full, no hostile in view.  The
verdict (deep_t1_verdict) read DESTROY (destroy-walk) on every board of the tail, and one rung
answered both sides: sensed-t1:approach-destruction '9' at (24,117) and '1' at (23,118), 36
times.  The approach chose its subject afresh on every board from the monsters the telepathy
showed there: at (24,117) 眠りの主『ヒュプノス』 (asleep, 19 off) was sensed, no way led to it, and
the remembered approach walked toward the remembered <コーン>の渇血悪魔 (awake, 17-19 off); at
(23,118) Hypnos was out of the telepathy, the demons were sensed, no way led to them, and the
remembered approach (Hypnos among its targets) walked back.

The answer (coordinator 2026-12-01): the approach commits to one subject for the floor visit
(deep_t1_verdict ``approach_commit``), looks it up by identity among the shown and the
remembered T1s (threat_tiers ``_known_subject``) until the floor no longer knows it; when its walk
has no step another subject may be taken, but never one whose walk steps back to the cell the
committed walk came from.

Recorded (tests/extract_deep_t1_rungs3_1201_fixture.py): the 81F boards from the arrival
(8700531) to the stop board, the live decisions and the absorbed-power lists of the town-arrival
checkpoint before the floor (8650912).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board (partial
  state), each decision completed with the live key: the boards are live's, so the window shows
  the answer on each board, not the walk it would have made;
* the revert check takes the approach's commitment away (``approach_commit`` read as none), with
  the verdict's leave held as it was then (the 2026-12-01 18:46 floor-visit leave reverted too);
* (2026-12-12) the powered *Destruction* (destruction_use ``_powered_ready``) is read as not ready
  but on the board ``replay``'s ``ready_at`` names: the walks are pinned for a character whose
  Powerful Activation cannot be cast.  With it ready the demons 17 off are erased from A instead
  (owner 「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険なモンスターを消す」,
  ``test_the_powered_cast_in_place_of_the_walk``), and in a replay whose casts never show their
  flash every board after one is the failed use's fallback.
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

from hengbot import deep_t1_verdict, destruction_use, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy
from tests.test_n1a_546_76f_cycle_1201_recorded import revert as cycle_revert

FIXTURE = Path(__file__).with_name("fixtures") / "deep-t1-rungs3-1201"
WINDOW = (8702583, 8702986)
STOP = 8702986
A, B = Position(24, 117), Position(23, 118)
PINNED = 8702598  # the window's first board at A
READY = destruction_use._powered_ready  # the production gate, before any replay patches it


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _target(cell, key):
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    key = (key or "").lstrip("T")
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    return Position(cell.y + dy, cell.x + dx)


class DeepT1Rungs31201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-81f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, last=STOP, ready_at=None):
        """{turn: (cell, reason, key, verdict kind)} of the boards to ``last``.  The powered
        *Destruction* (destruction_use ``_powered_ready``) is ready on the board ``ready_at`` only
        (the module docstring)."""
        unready = mock.patch.object(destruction_use, "_powered_ready", lambda policy, snapshot: (
            snapshot.turn == ready_at and READY(policy, snapshot)))
        unready.start()
        self.addCleanup(unready.stop)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous = {}, None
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
                                    deep_t1_verdict.report(policy, board).get("kind"))
            if raw["turn"] == last:
                read = deep_t1_verdict.report(policy, board).get("reason")
                found = deep_t1_verdict.verdict(policy, board)
                # The reason the decision read (``report``); asked again after the use, the
                # verdict sees that use made already.  The targets do not depend on it.
                self.ready_board = (read, [destruction_use.in_sure_radius(board, monster)
                                                   for monster in getattr(found, "targets", ())],
                                    getattr(policy, threat_tiers.APPROACH_MEMORY, None))
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        return decided

    def aims(self, decided):
        """{cell: the cells the replay's walks aim at from it} over the window."""
        aims = {}
        for turn, (cell, _reason, key, _kind) in decided.items():
            if WINDOW[0] <= turn <= WINDOW[1] and (target := _target(cell, key)) is not None:
                aims.setdefault(cell, set()).add(target)
        return aims

    def test_the_record(self):
        tail = [self.live[turn] for turn in sorted(self.live) if turn >= 8702611]
        self.assertTrue(all(reason == threat_tiers.APPROACH_REASON for reason, _key in tail))
        self.assertGreaterEqual(len(tail), 60)
        self.assertEqual({key for _reason, key in tail}, {"1", "9", "6", "8"})

    def test_the_approach_does_not_walk_back(self):
        decided = self.replay()
        aims = self.aims(decided)
        self.assertIn(B, aims.get(A, set()))
        self.assertNotIn(A, aims.get(B, set()))
        for cell, targets in aims.items():
            for target in targets:
                self.assertNotIn(cell, aims.get(target, set()), (cell, target))

    def test_the_powered_cast_in_place_of_the_walk(self):
        """Owner 2026-12-12: at A the acting T1s are 17 off, none in the sure radius 13, nothing
        spared within 22: with the powered *Destruction* ready on that board the verdict reads the
        use in reach (deep_t1_verdict asks ``usable``, not the sure radius) and the cast is made;
        without it the verdict leaves (no use in reach and no safe step)."""
        turn = PINNED
        unready = self.replay(last=turn)
        self.assertEqual(unready[turn][0], A)
        self.assertEqual(unready[turn][3], deep_t1_verdict.LEAVE, self.ready_board[0])
        self.assertFalse(unready[turn][1].endswith(destruction_use.POWERED_SUFFIX))
        decided = self.replay(last=turn, ready_at=turn)
        reason, in_sure, _approach = self.ready_board
        self.assertEqual(decided[turn][1:], ("emergency:destruction" + destruction_use.POWERED_SUFFIX,
                                             "UA3", deep_t1_verdict.DESTROY))
        self.assertEqual(reason, deep_t1_verdict.PREFIX + "destroy-in-reach")
        self.assertTrue(in_sure)
        self.assertFalse(any(in_sure))

    def test_revert_walks_back(self):
        # The verdict's leave as it held then (test_n1a_546_76f_cycle_1201_recorded ``revert``): the
        # floor-visit leave of 2026-12-01 18:46 also ends this walk back, by another rule.
        with contextlib.ExitStack() as stack:
            for patch in (*cycle_revert(),
                          mock.patch.object(deep_t1_verdict, "approach_commit", lambda *args: None),
                          mock.patch.object(deep_t1_verdict, "set_approach_commit", lambda *args: None)):
                stack.enter_context(patch)
            aims = self.aims(self.replay())
        self.assertIn(B, aims.get(A, set()))
        self.assertIn(A, aims.get(B, set()))


if __name__ == "__main__":
    unittest.main()
