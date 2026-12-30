"""A volley of casts that reaches nothing closes its line and ends (2026-12-30, two bots stopped).

Recorded (tests/extract_proven_stops_1230_fixture.py): the first 24 boards of each volley.

- B: n1-b life-476 (Warrior-Mage Lv47, Yeek cave 1F, turn 10779305 on) at (14,92): 1286 casts of Zap
  at the グレイ・モルド on (13,86), the unknown grids (13,88) and (13,87) between them.
- A: n1-a life-550 (Chaos-Warrior Lv50, Orc cave 21F, turn 37974830 on) at (16,117): 594 casts of Magic
  Missile at the 魔法おばけキノコ on (15,126), the unknown grids (15,122)-(15,124) between them.

Both spells fail 3% by the list the game showed at the stop; the boards after the casts are silent.

DECLARED RECONSTRUCTED: the policy is fresh and holds the one spell list the capture kept, so it browses
the other books now and then (``periodic:``, turn-free).  The boards are the live bot's, whose every cast
was aimed at the target's own cell; the casts this policy aims past the target are read against the same
silent boards.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import dataclasses
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import line_of_fire, monster_memory, proven_stops, realm_spells
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import RANGED_MAX_DISTANCE
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "proven-stops-1230" / "volleys.json.xz"
SPELL = "ranged:realm-spell"


class SilentVolleyRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(lzma.decompress(FIXTURE.read_bytes()))
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def replay(self, case):
        """(policy, last board, [(reason, key)] of the decisions that are not turn-free browses)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy, record, sent = _policy(Path(directory.name), self.monrace), self.cases[case], []
        first = self.board(record["boards"][0])
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        realm_spells.observe_list(policy, copy.deepcopy(record["spell_list"]))
        for raw in record["boards"]:
            board = self.board(raw)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if not policy.last_reason.startswith("periodic:"):
                sent.append((policy.last_reason, key))
            if key:
                policy.confirm_key_posted(key)
        return policy, board, sent

    def assert_volley_ends(self, case, own_aim, unknown):
        live = [each["key"] for each in self.cases[case]["decisions"]]
        self.assertGreater(live.count(own_aim), 15)
        policy, board, sent = self.replay(case)
        casts = [key for reason, key in sent if reason.startswith(SPELL)]
        self.assertEqual(casts[:proven_stops.PROOF_CASTS], [own_aim] * proven_stops.PROOF_CASTS)
        self.assertNotIn(own_aim, casts[proven_stops.PROOF_CASTS:])
        self.assertIn(frozenset(unknown), policy._proven_stops.closed)
        # The volley is over by the policy's own decision and the floor goes on.
        self.assertFalse([reason for reason, _key in sent[-4:] if reason.startswith("ranged:")], sent)
        self.assertEqual({key for reason, key in sent if reason == "ranged:fire-target"},
                         {"fu*t5\x1b"} if case == "A" else set())   # A: at the patch on (17,126)
        return policy, board, casts

    def test_the_grey_mold_behind_an_unlit_wall(self):
        self.assert_volley_ends("B", "maa@13,86", {Position(13, 88), Position(13, 87)})

    def test_the_mushroom_patch_behind_unlit_grids(self):
        _policy_, _board, casts = self.assert_volley_ends(
            "A", "maa@15,126", {Position(15, 122), Position(15, 123), Position(15, 124)})
        # Two boards print a line (「…瞬時に消えた。」, 「呪文をうまく唱えられなかった！」): no proof.
        self.assertEqual(casts.count("maa@15,127"), proven_stops.PROOF_CASTS + 2)

    def test_the_spell_fails_as_the_list_says(self):
        for case in self.cases.values():
            rows = case["spell_list"]["spell_list"]["spells"]
            self.assertEqual(next(row["fail"] for row in rows if row["spell_id"] == 0), 3)

    def test_what_the_board_shows_lifts_the_proof(self):
        policy, board, _casts = self.assert_volley_ends(
            "B", "maa@13,86", {Position(13, 88), Position(13, 87)})
        here, mold = board.player.position, Position(13, 86)

        def reaches(shown):
            return line_of_fire.player_path(policy, shown, here, mold, RANGED_MAX_DISTANCE)[-1] == mold
        self.assertFalse(reaches(board))
        floor = board.grid_at(Position(14, 90))
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the two unknown grids shown as the corridor's floor
        shown = dataclasses.replace(board, grids={**board.grids, **{
            cell: dataclasses.replace(floor, position=cell) for cell in (Position(13, 88), Position(13, 87))}})
        self.assertTrue(reaches(shown))
        monster_memory.forget_destroyed(policy, board, here, 0, lambda _monster: True)
        self.assertTrue(reaches(board))


if __name__ == "__main__":
    unittest.main()
