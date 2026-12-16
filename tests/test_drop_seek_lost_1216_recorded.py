"""The walk to a good dropper keeps its target past the sleeper's sensing radius
(supervisor drop-seek-lost-1216, drop_seek).

Owner 2026-12-14 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、無駄な移動を
省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」

Measured (n1-b life-458, Angband 88-90F, 2026-12-16 06:42-09:59, the 34 floor visits with
walks replayed through ``choose_key``): of 39 walks 25 ended "lost"; 19 of those were sleepers
given up on the board the player entered the race's sensing radius (t1_spell_range
``sleep_holds``), out of sight, and every one of them shown again later was asleep on the same
cell.

Recorded (tests/fixtures/drop-seek-lost-1216/n1b-458-89f-boards.jsonl.gz, server
~/hengbot-soak/n1-b/life-458/jsonlog/snapshots, the boards of turns 7675950-7676211): n1-b
life-458 (Golem Magic-Eater CL50), Angband 89F.  The arrival's all-detect on turn 7675953 showed
『ロボ・ガンダルフ』 (index 123, race 1258, vision 20) asleep at (29,49), and the walk went to it.
On turn 7676165 the player stood at (17,63), 19 off: inside its sensing radius, out of sight.
The live answer there was ``approach-descent`` (the walk ended "lost"); the telepathy showed it
asleep on the same cell on turn 7676193, and it stood in view on turn 7676209.

The boards are replayed through ``choose_key`` from the first, completed as the executor would.

DECLARED CONSTRUCTED:
* the absorbed-power lists and the skill experience as tests/test_drop_seek_1216_recorded.py
  (the same life's town checkpoint, tests/fixtures/drop-seek-1216/me-device-lists.json.xz);
* (c) answers the gate (hunted_fetch ``step_refusal``) "t1-in-fire" on one board;
* (d) and (e) change the drop_seek memory of the target (each says how); (d) also reads its new
  cell as not certified empty.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import lzma
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import drop_seek, hunted_fetch, monster_memory
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
BOARDS = FIXTURES / "drop-seek-lost-1216" / "n1b-458-89f-boards.jsonl.gz"
LISTS = FIXTURES / "drop-seek-1216" / "me-device-lists.json.xz"
GANDALF = (123, 1258)
SHOWN_AT = Position(29, 49)
INSIDE_RADIUS = 7676165   # the live walk ended "lost" here
IN_VIEW = 7676209


class DropSeekLost1216RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.lists = json.loads(lzma.decompress(LISTS.read_bytes()).decode("utf-8"))
        with gzip.open(BOARDS, "rt", encoding="utf-8") as stream:
            cls.raws = [json.loads(line) for line in stream if line.strip()]

    def replay_to(self, turn):
        """(policy, the raw board of ``turn`` completed as the executor would), every board before
        it decided through ``choose_key``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.raws[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        self.previous = None
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor completion fields (sequence and owner) the live executor adds to each board
        for number, raw in enumerate(self.raws, 1):
            raw = copy.deepcopy(raw)
            if self.previous is not None:
                raw["_completed_operation_sequence"] = number
                raw["_completed_operation_owner"] = self.previous
            if raw["turn"] == turn:
                return policy, raw
            self.decide(policy, raw)
        raise AssertionError(f"board {turn} is not in the fixture")

    def board(self, policy, raw):
        return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))

    def decide(self, policy, raw):
        board = self.board(policy, raw)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        self.previous = policy.last_reason if key else None
        if key:
            policy.confirm_key_posted(key)
        return board, key, policy.last_reason

    @staticmethod
    def memory(policy):
        return getattr(policy, drop_seek.MEMORY)

    def test_a_the_walk_goes_on_inside_the_sleepers_radius(self):
        policy, raw = self.replay_to(INSIDE_RADIUS)
        self.assertEqual(self.memory(policy)["walking"], GANDALF)
        board, _key, reason = self.decide(policy, raw)
        shown = monster_memory.shown_by_index(board)
        self.assertNotIn(GANDALF[0], shown)                    # out of sight on this board
        self.assertEqual(reason, drop_seek.REASON)             # live: approach-descent, "lost"
        memory = self.memory(policy)
        self.assertEqual(memory["walking"], GANDALF)
        self.assertNotIn(GANDALF, memory["ended"])
        # read at its last shown cell, awake, with its HP full (the fight's test from contact)
        _turn, sign, _held, verdict = memory["verdicts"][GANDALF]
        index, race, position, hp, _fast, asleep = sign[0]
        self.assertEqual((index, race, position, asleep), (*GANDALF, SHOWN_AT, False))
        self.assertEqual(hp, self.monrace[GANDALF[1]].max_hp)
        self.assertTrue(verdict)

    def test_b_the_walk_ends_reached_when_it_comes_in_view(self):
        policy, raw = self.replay_to(IN_VIEW)
        self.decide(policy, raw)
        memory = self.memory(policy)
        self.assertEqual(memory["ended"].get(GANDALF), drop_seek.REACHED)  # live: "lost"
        self.assertIn(GANDALF, memory["reached"])
        self.assertEqual(sum(memory["why"].values()), 0)

    def test_c_the_gate_is_still_read_for_the_remembered_target(self):
        policy, raw = self.replay_to(INSIDE_RADIUS)
        # DECLARED CONSTRUCTED: the gate answers an awake T1 in line on this board.
        with mock.patch.object(hunted_fetch, "step_refusal", return_value="t1-in-fire"):
            _board, _key, reason = self.decide(policy, raw)
        self.assertNotEqual(reason, drop_seek.REASON)
        memory = self.memory(policy)
        self.assertEqual(memory["ended"].get(GANDALF), "t1-in-fire")
        self.assertEqual(memory["stopped"], "t1-in-fire")

    def seek_on(self, policy, raw):
        """drop_seek's own observe and key on ``raw`` (the rungs above it not asked)."""
        merged = policy._with_grid_memory(self.board(policy, raw))
        policy._build_grid_index(merged)
        drop_seek.seek_observe(policy, merged)
        return merged, drop_seek.seek_key(policy, merged)

    def test_d_beside_the_last_cell_and_not_shown_ends_not_there(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the target's remembered cell moved beside the player on the board inside its radius
        policy, raw = self.replay_to(INSIDE_RADIUS)
        board = self.board(policy, raw)
        here = board.player.position
        entries = monster_memory.entries(policy, board, drop_seek.DROP_SEEK)
        monster, turn = entries[GANDALF]
        beside = Position(here.y + 1, here.x - 1)
        monster_memory.put(policy, board, drop_seek.DROP_SEEK,
                           {**entries, GANDALF: (replace(monster, position=beside), turn)})
        # DECLARED CONSTRUCTED: the cell is not certified empty (as for an invisible race, never
        # seen gone), so the memory keeps the target there.
        with mock.patch.object(policy, "_player_can_see_empty_cell", return_value=False):
            _merged, key = self.seek_on(policy, raw)
        memory = self.memory(policy)
        self.assertEqual(memory["ended"].get(GANDALF), drop_seek.NOT_THERE)
        self.assertEqual(memory["why"], {drop_seek.NOT_THERE: 1})
        self.assertNotEqual(memory["walking"], GANDALF)

    def test_e_a_forgotten_target_ends_gone(self):
        # DECLARED CONSTRUCTED: the target's entry removed from the drop_seek memory (as when its
        # cell is seen empty).
        policy, raw = self.replay_to(INSIDE_RADIUS)
        board = self.board(policy, raw)
        entries = monster_memory.entries(policy, board, drop_seek.DROP_SEEK)
        del entries[GANDALF]
        with mock.patch.object(monster_memory, "observe",
                               side_effect=lambda p, s, kind, *_a: monster_memory.put(p, s, kind, entries)):
            _merged, key = self.seek_on(policy, raw)
        memory = self.memory(policy)
        self.assertEqual(memory["ended"].get(GANDALF), drop_seek.GONE)
        self.assertEqual(memory["why"], {drop_seek.GONE: 1})


if __name__ == "__main__":
    unittest.main()
