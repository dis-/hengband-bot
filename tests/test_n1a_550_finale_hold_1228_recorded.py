"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-28 03:48:36-03:49:21,
stationary:exhausted:angband-finale:hold: the n1-c life-251 hold (tests/test_n1c_251_finale_hold_1227
_recorded.py) with the SPELL style.

On the outflank's wait cell (26,53), its wait long over (``waited_since`` 25096886), Oberon was shown
by telepathy, unhurt, at (23,35)/(24,35): 19 away with no walk nearer, so the stalemate's
*Destruction* answered None and the wait went on (about 380 boards).  The refusal is counted by the one
rule both styles read (angband_finale_battle ``_hurt_hold_key``), and at ``STALEMATE_BOARDS`` the
battle's Teleportation answers.

The record: ``fixtures/n1a-550-finale-hold-1228`` (the boards of the capture, 25097555-25097817).
DECLARED: the policy is that of test_n1a_550_finale_sealed_pocket_1227_recorded; the battle starts
with the plan, the wait and the stalemate its decision log shows on those boards; open-loop."""
import gzip
import json
import unittest
from pathlib import Path

import tests.test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
from hengbot import angband_finale_battle, realm_spells

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-finale-hold-1228" / "state.jsonl.gz"
WAIT_CELL = (26, 53)
OUTFLANK = (WAIT_CELL, (22, 49), (22, 35), False)
WAITED_SINCE = 25096886
BOUND = angband_finale_battle.STALEMATE_BOARDS


class SpellHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        policy, cls.answers, cls.escape = pocket.started(cls), [], None
        with gzip.open(RECORD, "rt", encoding="utf-8") as stream:
            cls.rows = [json.loads(line) for line in stream]
        for row in cls.rows:
            if row["type"] == "spell_list":
                realm_spells.observe_list(policy, row)
            elif row["type"] == "player_turn":
                board = pocket.parsed(policy, row)
                if not cls.answers:
                    pocket.began(policy, board)
                    held = angband_finale_battle.battle(policy, board)
                    held.outflank, held.waited_since, held.blast = OUTFLANK, WAITED_SINCE, True
                cls.answers.append(pocket.answer(policy, board))
                if cls.escape is None:
                    cls.escape = angband_finale_battle.battle(policy, board).escape

    def test_the_record(self):
        for row in self.rows:
            if row["type"] == "player_turn":
                self.assertEqual((row["player"]["y"], row["player"]["x"]), WAIT_CELL)
                shown = [m for m in row["detected_monsters"] if m["race_id"] == pocket.OBERON]
                self.assertEqual([(m["esp"], m["health"], m["x"]) for m in shown],
                                 [(True, "unhurt", 35)])
                self.assertIn(shown[0]["y"], (23, 24))

    def test_the_hold_is_bounded_and_the_battle_teleports(self):
        reasons = [reason for _, reason in self.answers]
        self.assertIn(pocket.TELEPORT, reasons, reasons)
        first = reasons.index(pocket.TELEPORT)
        self.assertEqual(reasons[:first].count(angband_finale_battle.HOLD_REASON), BOUND - 1,
                         self.answers[:first + 1])
        self.assertIn("stalemate-hold", self.escape["rules"])


if __name__ == "__main__":
    unittest.main()
