"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 100F, 2026-12-29 19:58-20:02: the finale's
stock is spent by the failed battle, not by the funds dives.  15 Potions of Resistance (26,000-36,000
gold each) went in one battle, one at every lapse of any of the five elements.  The Serpent of Chaos
meets only the poison layers (BR_NUKE).

The record: ``fixtures/n1a-550-finale-resistance-1229``, 14 of the 15 boards the potion was drunk on
(the live snapshot ring ``snapshots-20261229-201409-0667c4.jsonl.gz``; the 15th is not in it).
DECLARED: the policy is that of test_n1a_550_finale_sealed_pocket_1227_recorded; a new one for each
board, in the battle's phase, hasted (the record's potion of Speed had been answered first)."""
import copy
import gzip
import json
import unittest
from pathlib import Path
from unittest import mock

import tests.test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
from hengbot import angband_finale_battle, resist_potion

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-finale-resistance-1229" / "state.jsonl.gz"
SERPENT, AIR_HOUND = 862, 338  # MonraceDefinitions.jsonc
DRINK = angband_finale_battle.RESIST_REASON
# The boards whose poison opposition had lapsed; on the others it still ran.
POISON_LAPSED = {26499261, 26499695, 26500975, 26501161, 26501165, 26502457}
KEPT = {26499991, 26500345, 26501412, 26501635, 26501911, 26502378, 26502696, 26502933}


class FinaleResistance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(RECORD, "rt", encoding="utf-8") as stream:
            cls.rows = {row["turn"]: row for row in map(json.loads, stream)}

    def reason(self, row):
        policy = pocket.started(type(self))
        board = pocket.parsed(policy, row)
        pocket.began(policy, board)
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            return pocket.answer(policy, board)[1]

    def test_the_record(self):
        self.assertEqual(set(self.rows), POISON_LAPSED | KEPT)
        for turn, row in self.rows.items():
            bar = {entry["key"] for entry in row["player"]["status_bar"]}
            self.assertEqual("resist_pois" in bar, turn in KEPT, turn)
            self.assertLess(len(bar & {element.bar for element in resist_potion.ELEMENTS}), 5, turn)
            shown = {m["race_id"] for m in (*row["visible_monsters"], *row["detected_monsters"])}
            self.assertIn(SERPENT, shown, turn)

    def test_no_drink_while_the_element_the_board_attacks_with_runs(self):
        for turn in sorted(KEPT):
            with self.subTest(turn=turn):
                self.assertNotEqual(self.reason(self.rows[turn]), DRINK)

    def test_the_drink_when_poison_lapsed(self):
        for turn in sorted(POISON_LAPSED):
            with self.subTest(turn=turn):
                self.assertEqual(self.reason(self.rows[turn]), DRINK)

    def test_another_awake_enemys_element_drinks(self):
        """DECLARED CONSTRUCTED: an awake fire breather detected beside the Serpent's record of
        26499991, whose fire had lapsed; asleep it asks for nothing."""
        policy = pocket.started(type(self))
        fire = next(race for race, known in sorted(policy._monrace_knowledge.items())
                    if "BR_FIRE" in known.abilities)
        for asleep in (False, True):
            row = copy.deepcopy(self.rows[26499991])
            hound = next(m for m in row["detected_monsters"] if m["race_id"] == AIR_HOUND)
            hound["race_id"], hound["asleep"] = fire, asleep
            board = pocket.parsed(policy, row)
            self.assertEqual(resist_potion.covered_against_shown(policy, board), asleep)


if __name__ == "__main__":
    unittest.main()
