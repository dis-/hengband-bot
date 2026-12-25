"""finale_style: the one class seam of the finale modules (supervisor 2026-12-05, melee S1).

The Magic-Eater fights the finale with its devices (``device``), the classes played as the
Warrior in melee (``melee``), the rest has no plan.  ``melee`` is not played: a melee
Rogue at the 95F exploration does not prepare, is not lifted, and no finale rung (the battle, the
descent, the hold, the small-floor option, the no-ammunition rule) takes its board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from types import SimpleNamespace
from unittest import mock

from hengbot import (
    angband_finale, angband_finale_battle, finale_descent, finale_hold, finale_style,
    healing_reserve,
)
from hengbot.class_roles import PLAYER_CLASS_MAGIC_EATER, PLAYER_CLASS_ROGUE, PLAYER_CLASS_WARRIOR
from hengbot.model import DUNGEON_ANGBAND, PlayerState, Position, QuestState, Snapshot

PLAYER_CLASS_MAGE = 1


def board(class_id, *, depth=99, recall=99, town=False):
    player = PlayerState(position=Position(5, 5), hp=1100, max_hp=1129, mp=0, max_mp=0,
                         level=50, exp=0, gold=0, class_id=class_id)
    return Snapshot(player=player, grids={}, visible_monsters=[], turn=1000,
                    floor_key=(0, 0, 0) if town else (DUNGEON_ANGBAND, depth, 3),
                    town_flag=town, dungeon_recall_depths={DUNGEON_ANGBAND: recall},
                    quests={8: QuestState(id=8, status=1), 9: QuestState(id=9, status=1)})


class FinaleStyleTest(unittest.TestCase):
    def test_the_styles(self):
        cases = {PLAYER_CLASS_MAGIC_EATER: "device", PLAYER_CLASS_ROGUE: "melee",
                 PLAYER_CLASS_WARRIOR: "melee", PLAYER_CLASS_MAGE: None}
        for class_id, style in cases.items():
            with self.subTest(class_id=class_id):
                self.assertEqual(finale_style.finale_style(board(class_id)), style)

    def test_the_device_and_the_spell_finale_are_played(self):
        self.assertEqual(finale_style.ACTIVE_STYLES,
                         frozenset({finale_style.DEVICE, finale_style.SPELL}))
        self.assertTrue(finale_style.active(board(PLAYER_CLASS_MAGIC_EATER)))
        self.assertFalse(finale_style.active(board(PLAYER_CLASS_ROGUE)))

    def test_preparing_reads_the_seam(self):
        self.assertTrue(angband_finale.preparing(board(PLAYER_CLASS_MAGIC_EATER, recall=95)))
        for class_id in (PLAYER_CLASS_ROGUE, PLAYER_CLASS_WARRIOR, PLAYER_CLASS_MAGE):
            with self.subTest(class_id=class_id):
                self.assertFalse(angband_finale.preparing(board(class_id, recall=95)))
                self.assertFalse(angband_finale.preparing(board(class_id, recall=100)))

    def test_no_finale_rung_takes_a_melee_board(self):
        """Even with the phase's lift forced on, the device battle and its rungs refuse a melee
        board: they ask ``finale_style.device``."""
        policy = SimpleNamespace(last_reason=None, _quest_regen_phase=None)
        with mock.patch.object(angband_finale, "lifted", return_value=True):
            for depth in (99, 100):
                snapshot = board(PLAYER_CLASS_ROGUE, depth=depth)
                with self.subTest(depth=depth):
                    self.assertFalse(angband_finale_battle.applies(policy, snapshot))
                    self.assertFalse(angband_finale_battle.keeps_scrolls(policy, snapshot))
                    self.assertIsNone(angband_finale_battle.key(policy, snapshot))
                    self.assertIsNone(finale_descent.key(policy, snapshot))
                    self.assertFalse(finale_hold.relay_floor(policy, snapshot))
                    self.assertFalse(finale_hold.applies(policy, board(PLAYER_CLASS_ROGUE,
                                                                       town=True)))
                    self.assertFalse(angband_finale.no_ammunition(policy, snapshot))
                    self.assertFalse(healing_reserve.finale_reserve(snapshot))


if __name__ == "__main__":
    unittest.main()
