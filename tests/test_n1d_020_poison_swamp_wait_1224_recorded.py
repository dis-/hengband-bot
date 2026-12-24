"""A walk the low-HP gate stops on ground that hurts steps off it and drinks before the loss kills
(n1-d life-020, 1224).

Recorded (鉄獄 64F, a Zombie Magic-Eater Lv37, max HP 639, poison resisted, no levitation: a deep
poison swamp 20-35 a game tick; tests/extract_n1d_020_poison_swamp_wait_1224_fixture.py):

- 2733004-2733159: 'sensed-t1:approach-destruction' walked across a poison swamp with no dry way
  toward the sleeping group, HP 623 -> 356.
- 2733170 (HP 333, below the walk gate's line max(639 / 2, 639 - 300) = 339): the gate's escape, off
  the 即死 board, was Word of Recall ('deep-teleport:recall').
- 2733179-2733283: the decided key was the approach's next step, which damaging_ground
  ``leave_first`` passes by (no standstill); the gate (after it, policy ``choose_key``) turned the
  step into 'emergency:wait' on the deep swamp, 12 boards, HP 300 -> 7 -> dead.  An open door (35,51)
  was the nearest dry cell.  The 9 Healing stayed in the finale's reserve: ongoing_damage counted a
  loss as going on only once it had broken a rest, and no rest was sent.

DECLARED CONSTRUCTED: a fresh production policy primed with the capture's first board (2732213),
with the absorbed-power lists and the floor's earlier power uses of the capture's policy state (turn
2732115); each decision is completed with the
live key, and the next board carries the live reason as the completed operation's owner.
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

from hengbot import damaging_ground, me_powers, ongoing_damage
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-020-poison-swamp-wait-1224"
APPROACH, RECALL = 2733004, 2733170
FIRST_WAIT, DEATH = 2733179, 2733283
HERE = Position(32, 58)


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1d020PoisonSwampWaitRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.powers = json.loads(_xz("me-powers.json.xz"))

    def floor_uses(self):
        """The floor's power uses before the first board, as the recorded policy state holds them."""
        recorded = self.powers["_me_power_floor"]
        memory = me_powers.FloorMemory(tuple(recorded["floor"]), recorded["turn"])
        memory.uses = [me_powers.Use(tuple(use["served"]), tuple(use["used"]), use["trigger"],
                                     Position(*use["position"]), use["turn"], use["reason"], use["key"])
                       for use in recorded["uses"]]
        return memory

    def replay(self):
        """{turn: (reason, key, board)} of the capture, and the policy after it."""
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(dict(row) for row in found))
                                       for kind, (_turn, found) in self.powers["_me_device_lists"].items()}
            setattr(policy, me_powers.MEMORY, self.floor_uses())
            decided, previous = {}, None
            for count, (raw, (_sequence, turn, reason, live_key)) in enumerate(zip(self.boards, self.live)):
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[turn] = (policy.last_reason, key, board)
                policy.confirm_key_posted(live_key)
                previous = reason
            return decided, policy

    def waits(self, decided):
        return {turn: decided[turn] for turn in decided if FIRST_WAIT <= turn <= DEATH}

    def test_the_record(self):
        live = {turn: (reason, key) for _sequence, turn, reason, key in self.live}
        waited = [live[turn] for turn in sorted(live) if turn >= FIRST_WAIT]
        self.assertEqual(waited, [("emergency:wait", "5")] * 12)
        self.assertEqual(live[RECALL], ("deep-teleport:recall", "ri"))
        self.assertEqual(self.boards[-1]["player"]["hp"], 7)

    def test_the_approach_boards_are_decided_as_live(self):
        """The approach is not changed here: its way (18 steps, no dry one) deals at most 408 of the
        623 HP, so the ground's estimate of the ranged kill (immobile_ranged_kill, the damage
        reaching the HP) would not refuse it either.  The gate stopped it near its end."""
        decided, _policy_after = self.replay()
        approach = [(turn, reason, key) for _sequence, turn, reason, key in self.live
                    if APPROACH <= turn < RECALL]
        self.assertEqual(len(approach), 18)
        for turn, reason, key in approach:
            with self.subTest(turn=turn):
                self.assertEqual(reason, "sensed-t1:approach-destruction")
                self.assertEqual(decided[turn][:2], (reason, key))

    def test_the_wait_steps_off_the_swamp_and_drinks_before_the_loss_kills(self):
        decided, policy = self.replay()
        self.assertEqual(decided[RECALL][:2], ("deep-teleport:recall", "ri"))
        answers = self.waits(decided)
        self.assertEqual(len(answers), 12)
        for turn, (reason, key, board) in answers.items():
            with self.subTest(turn=turn, hp=board.player.hp, action=(reason, key)):
                self.assertEqual(board.player.position, HERE)
                self.assertTrue(damaging_ground.hurts_here(policy, board))
                if board.player.hp <= 99:
                    self.assertEqual((reason, key[:1]), ("item:heal", "q"))
                else:
                    self.assertEqual((reason, key), (damaging_ground.STEP_REASON, "1"))

    def test_revert_waits_to_death(self):
        """Without the gate's ask of the step off and the ground's loss as one that goes on."""
        real = damaging_ground.step_off_key

        def decided_standstills_only(policy, snapshot, key):
            # The gate's own ask passes the bare wait for a walk that was decided.
            return None if policy.last_reason == "sensed-t1:approach-destruction" else real(policy, snapshot, key)

        with mock.patch.object(damaging_ground, "step_off_key", decided_standstills_only), \
                mock.patch.object(ongoing_damage, "lethal", lambda policy, snapshot: False):
            decided, _policy_after = self.replay()
        self.assertEqual({row[:2] for row in self.waits(decided).values()}, {("emergency:wait", "5")})


if __name__ == "__main__":
    unittest.main()
