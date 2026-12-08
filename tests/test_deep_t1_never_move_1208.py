"""A remembered NEVER_MOVE T1 is read at its last shown cell, not as having come nearer
(deep_t1_verdict ``stays_put``, coordinator 2026-12-08, owner approved).

n1-d life-004 (Magic-Eater, bot-0ca4c1336, Angband 80-98F): 4 of the 9 LEAVEs within 80
decisions after *Destruction* had one threatening T1, ★シヴァの化身の軟革ブーツ (race 1264, a mimic
``]``: NEVER_MOVE, EMPTY_MIND, speed +30, 1_IN_7 HOLD, BR_ACID/DISE/NEXU/GRAV), not shown,
``"distance": 20, "nearest": 19, "bound": "detection"``: a detection since its last sighting
bounded it, less two cells for each of the actions it was assumed to walk, so 20 cells off read
inside the spell range plus its actions and the floor was left.  monster-move.cpp:425-430 refuses
every step of a NEVER_MOVE race.

DECLARED CONSTRUCTED: the evidence rows carry no boards.  The board is n1-c life-228's recorded
86F board 39029897 (tests/fixtures/n1c-228-deep-pending-1203: a telepathic Magic-Eater, HP 1028,
the Rod of Detection absorbed); the T1 is its shown 禁断の護り手 given race 1264's name, race and
another index, placed 20 cells west, remembered 60 game turns before the board, with a carried
rod's zap landed at the player's cell 30 game turns before it (the record's detection bound); the
verdict's other readings (known T1s, can act, the *Destruction* gates, no walk step) are patched
to the record's state: after the use, no use in reach and no safe walk.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
from dataclasses import replace
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import (deep_detection_rod, deep_t1_verdict, deep_teleport, destruction_use, me_powers,
                     monster_memory, t1_spell_range, threat_tiers)
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-deep-pending-1203"
BOARD_TURN = 39029897
GUARDIAN = 22         # 禁断の護り手's index on the board
REMEMBERED = 200      # the constructed T1's index (none on the board)
SHIVA_BOOTS = 1264    # NEVER_MOVE, EMPTY_MIND, no spell that moves it
BLINKING_IMMOBILE = 727  # NEVER_MOVE, EMPTY_MIND, BLINK and TPORT
SHADOW_NAME = "あやしい影"
ELAPSED = 60
ZAP_AGO = 30
PENDING_REASON = deep_t1_verdict.PREFIX + deep_t1_verdict.PENDING
LEAVE_REASON = deep_t1_verdict.PREFIX + "leave-no-safe-approach"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class DeepT1NeverMove1208Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.raw = next(board for board in map(json.loads, filter(str.strip, _xz("boards.jsonl.xz").splitlines()))
                       if board["turn"] == BOARD_TURN)
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.policy = _policy(Path(directory.name), self.monrace)
        self.board = parse_snapshot(copy.deepcopy(self.raw), self.monrace)
        self.policy.prime(self.board)
        self.policy._me_device_lists = {kind: (self.board.turn, tuple(rows))
                                        for kind, (_turn, rows) in self.lists.items()}
        me_powers.observe(self.policy, self.board)
        here = self.board.player.position
        deep_detection_rod._memory(self.policy, self.board)["landed_at"] = [(here, BOARD_TURN - ZAP_AGO)]

    def remember(self, race, cells, name=None):
        here = self.board.player.position
        guardian = monster_memory.shown_by_index(self.board)[GUARDIAN]
        self.monster = replace(guardian, index=REMEMBERED, race_id=race,
                               name=self.monrace[race].names[0] if name is None else name,
                               position=Position(here.y, here.x - cells))
        monster_memory.put(self.policy, self.board, monster_memory.DEEP_T1, {
            (REMEMBERED, race): (self.monster, BOARD_TURN - ELAPSED)})

    def verdict(self):
        """The verdict of the board with the remembered T1 the only known one, acting."""
        gates = (mock.patch.object(deep_t1_verdict, "in_scope", return_value=True),
                 mock.patch.object(t1_spell_range, "known_t1s", return_value=[self.monster]),
                 mock.patch.object(threat_tiers, "instant_death", return_value=mock.Mock(holds=False)),
                 mock.patch.object(t1_spell_range, "can_act", return_value=True),
                 mock.patch.object(destruction_use, "walk_spared_race", return_value=None),
                 mock.patch.object(destruction_use, "spares", return_value=False),
                 mock.patch.object(destruction_use, "approach_gates", return_value=True),
                 mock.patch.object(destruction_use, "in_sure_radius", return_value=False),
                 mock.patch.object(deep_teleport, "_walk_step", return_value=None))
        for gate in gates:
            gate.start()
            self.addCleanup(gate.stop)
        return deep_t1_verdict.verdict(self.policy, self.board)

    def test_the_record(self):
        self.remember(SHIVA_BOOTS, 20)
        knowledge = self.monrace[SHIVA_BOOTS]
        self.assertTrue({"NEVER_MOVE", "EMPTY_MIND"} <= knowledge.flags)
        self.assertLess(t1_spell_range.cast_sum(self.policy, self.board, self.monster), self.board.player.hp)
        with mock.patch.object(deep_t1_verdict, "stays_put", return_value=False):
            # The record's reading: the detection bound less its assumed moves, inside the reach.
            nearest, bound = deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)
            self.assertEqual(bound, deep_t1_verdict.DETECTION)
            self.assertLess(nearest, 20)
            self.assertTrue(deep_t1_verdict.threatens_now(self.policy, self.board, self.monster))
            found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_twenty_cells_off_does_not_leave(self):
        self.remember(SHIVA_BOOTS, 20)
        self.assertEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster),
                         (20, deep_t1_verdict.NEVER_MOVE))
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.PENDING, PENDING_REASON))
        row = deep_t1_verdict.report(self.policy, self.board)["t1s"][0]
        self.assertEqual((row["nearest"], row["bound"], row["threatens"]),
                         (20, deep_t1_verdict.NEVER_MOVE, False))

    def test_inside_the_spell_range_leaves(self):
        self.remember(SHIVA_BOOTS, t1_spell_range.SPELL_RANGE)
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_inside_the_spell_range_leaves_without_a_redetection(self):
        """Its cell is known: a detection would show nothing new, so with none landed since its
        sighting and the absorbed Rod of Detection ready the leave stands."""
        deep_detection_rod._memory(self.policy, self.board)["landed_at"] = []
        self.remember(SHIVA_BOOTS, t1_spell_range.SPELL_RANGE)
        self.assertTrue(me_powers.detection_ready(self.policy, self.board))
        found = self.verdict()
        self.assertEqual((found.kind, found.reason), (deep_t1_verdict.LEAVE, LEAVE_REASON))

    def test_one_beyond_the_spell_range_does_not_leave(self):
        """No moves are added to its reach: 19 cells off is out of it."""
        self.remember(SHIVA_BOOTS, t1_spell_range.SPELL_RANGE + 1)
        self.assertEqual(self.verdict().reason, PENDING_REASON)

    def test_a_shadower_keeps_the_assumed_approach(self):
        self.remember(SHIVA_BOOTS, 20, name=SHADOW_NAME)
        self.assertNotEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                            deep_t1_verdict.NEVER_MOVE)
        self.assertEqual(self.verdict().kind, deep_t1_verdict.LEAVE)

    def test_one_that_blinks_keeps_the_assumed_approach(self):
        knowledge = self.monrace[BLINKING_IMMOBILE]
        self.assertIn("NEVER_MOVE", knowledge.flags)
        self.assertTrue({"BLINK", "TPORT"} <= set(knowledge.abilities))
        self.remember(BLINKING_IMMOBILE, 20)
        self.assertNotEqual(deep_t1_verdict.nearest_reading(self.policy, self.board, self.monster)[1],
                            deep_t1_verdict.NEVER_MOVE)
        self.assertTrue(deep_t1_verdict.threatens_now(self.policy, self.board, self.monster))


if __name__ == "__main__":
    unittest.main()
