"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 100F, 2026-12-30 22:41-22:43: the Serpent of
Chaos was in a shown line on 66 of the fight's 1004 boards, and four of them teleported for another
monster in the line with it, with no summon, the HP at 800 or more and the MP of a cast.

Supervisor 2027-01-02: in the Mana Storm battle such a board is the cast's (angband_finale_battle
``_storm_takes_board``); a summon, the 即死 board and the HP below 800 teleport as before.

The record: ``fixtures/n1a-550-serpent-storm-share-0102`` (its extract script names the source).
DECLARED: the policy is that of test_n1a_550_finale_sealed_pocket_1227_recorded, a new one for each
board, in the battle's phase, hasted; it is asked the board before first, so that the hit and the
summon are read from the record."""
import gzip
import json
import unittest
from pathlib import Path
from unittest import mock

import tests.test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
from hengbot import angband_finale_battle as battle
from hengbot import finale_style, realm_spells, spell_finale

RECORD = (Path(__file__).with_name("fixtures") / "n1a-550-serpent-storm-share-0102"
          / "state.jsonl.gz")
CROWDED = (38010481, 38010507, 38011505, 38011932)
SUMMONED = (38010441, 38010574)   # Cyberdemons (the 即死 board too), uniques
BELOW_800 = 38010988              # 1132 -> 720 by a nether breath, the Serpent adjacent
NO_LINE = 38010777                # the Serpent 2 cells away behind rock
RECALLING = 38012442              # Word of Recall counting down, the Serpent in the line 6 away


class SerpentStormShare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(RECORD, "rt", encoding="utf-8") as stream:
            cls.rows = [json.loads(line) for line in stream]

    def board(self, turn):
        """(the policy that was asked the board before ``turn``, that turn's board)."""
        policy, before = pocket.started(type(self)), None
        for row in self.rows:
            if row["type"] == "spell_list":
                realm_spells.observe_list(policy, row)
            elif row["turn"] == turn:
                break
            else:
                before = row
        previous = pocket.parsed(policy, before)
        pocket.began(policy, previous)
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            pocket.answer(policy, previous)
        battle.battle(policy, previous).phase = battle.BATTLE
        return policy, pocket.parsed(policy, row)

    def answer(self, turn):
        policy, board = self.board(turn)
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            return pocket.answer(policy, board)

    def test_the_record(self):
        for turn in CROWDED:
            with self.subTest(turn=turn):
                policy, board = self.board(turn)
                board = policy._with_grid_memory(board)
                target = battle.target_monster(board)
                self.assertGreaterEqual(board.player.hp, battle.TELEPORT_BELOW)
                self.assertTrue(battle.crowded(policy, board, target))

    def test_another_monster_in_the_line_does_not_take_the_cast(self):
        """38011932's Potion of Resistance had run out (the last one 237 game turns before): the dose
        ``_fight_key`` takes before a cast is the board's, and the cast is the next one's."""
        for turn in CROWDED:
            with self.subTest(turn=turn):
                key, reason = self.answer(turn)
                if turn == 38011932:
                    self.assertEqual(reason, "angband-finale:resistance")
                    continue
                self.assertEqual(reason, spell_finale.STORM_REASON)
                self.assertTrue(key.startswith("mcf@"), key)

    def test_the_sweep_does_not_take_the_cast(self):
        """The arrival's sweep not ended, the Serpent in the line 7 cells away."""
        policy, board = self.board(38010507)
        battle.battle(policy, board).phase = battle.SWEEP
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            self.assertEqual(pocket.answer(policy, board)[1], spell_finale.STORM_REASON)

    def test_the_other_leaves_stay_in_front(self):
        for turn in (*SUMMONED, BELOW_800, NO_LINE):
            with self.subTest(turn=turn):
                self.assertEqual(self.answer(turn)[1], battle.TELEPORT_REASON)

    def test_the_instant_death_board_is_not_the_casts(self):
        """DECLARED CONSTRUCTED: the 即死 reading on a board the cast takes."""
        with mock.patch("hengbot.deep_teleport.instant_death_in_fire", return_value=True):
            self.assertNotEqual(self.answer(38010481)[1], spell_finale.STORM_REASON)

    def test_no_cast_while_the_recall_counts_down(self):
        self.assertNotEqual(self.answer(RECALLING)[1], spell_finale.STORM_REASON)

    def test_the_device_battle_still_leaves_a_crowded_line(self):
        policy, board = self.board(38010507)
        board = policy._with_grid_memory(board)
        target = battle.target_monster(board)
        self.assertTrue(battle._storm_takes_board(policy, board, target))
        with mock.patch.object(finale_style, "finale_style", return_value=finale_style.DEVICE):
            self.assertFalse(battle._storm_takes_board(policy, board, target))


if __name__ == "__main__":
    unittest.main()
