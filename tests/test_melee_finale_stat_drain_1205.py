"""The melee finale's stat-drain answer: the stat restores and the Serpent's sustains (supervisor
2026-12-05, melee S3).

The owner asked for the needed counts; the supervisor's answer: the Serpent of Chaos's third blow is
BITE LOSE_ALL 10d12 (lib/edit MonraceDefinitions id 862; process_lose_all_attack -> do_dec_stat on
all six stats, a sustain blocks its stat, status/base-status.cpp:209-), Oberon (id 860) drains no
stat.  n1-a sustains CON (race) and INT (gear) only, not the melee stats STR and DEX.

* melee_finale_table ``stat_restore``: Oberon 3, the Serpent 20, or 5 when the chosen set sustains
  both STR and DEX; a use is a Mushroom of Restoring or a Restore Strength + Restore Dexterity pair
  (provisional, ``STAT_RESTORE_PROVISIONAL``).  The mushrooms and the potions are kept unsold.
* equipment_optimizer ``melee_finale_rank`` of the Serpent's column (``FINALE_MELEE_SERPENT``):
  the sustains rank right after the gates, before the damage -- a strong preference, no gate.

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205 (the town-arrival board of game
turn 12767104: 26 Mushrooms of Restoring and 20 Restore Strength at Home, no Restore Dexterity).

DECLARED CONSTRUCTED: the Home without its mushrooms and with 7 Restore Dexterity (a copy of
the recorded Restore Strength stack), the two loadouts of the rank's test (one light and one ring each, the metrics
written below) and the chosen set held for the requirement's test (the same constructed loadout).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale, item_fate, melee_finale
from hengbot import melee_finale_table as table
from hengbot.equipment_optimizer import (
    FINALE_MELEE, FINALE_MELEE_SERPENT, SLOT_MAIN_RING, EvaluatedLoadout, FinaleReading, Loadout,
    LoadoutMetrics, OwnedEquipment, finale_order,
)
from hengbot.model import InventoryItem
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
GATES = frozenset(flag for _name, flag, _why in table.EQUIPMENT_ABILITIES)
SUST_STR, SUST_DEX = 32, 35
MUSHROOM = (80, 19)


def gear(item_id, tval, flags=()):
    item = InventoryItem(slot=item_id, name=item_id, count=1, tval=tval, sval=1, aware=True,
                         known=True, fully_known=True, is_equipment=True,
                         known_flags=frozenset(flags))
    return OwnedEquipment(item_id, item, "home")


def entry(ring_flags, damage):
    light = gear("light", 39, GATES)
    ring = gear(f"ring-{damage}", 45, ring_flags)
    metrics = LoadoutMetrics(expected_dps=damage, survival_turns=10, combat_margin=10,
                             player_speed=136, finale_reading=FinaleReading(1129, 200, 200))
    return EvaluatedLoadout(Loadout((("light", light), (SLOT_MAIN_RING, ring)), "empty"), metrics)


class SerpentRankTest(unittest.TestCase):
    def test_the_sustains_rank_before_the_damage_for_the_serpent_only(self):
        sustained = entry({SUST_STR, SUST_DEX}, 400)
        stronger = entry({SUST_STR}, 450)
        serpent = finale_order(FINALE_MELEE_SERPENT)
        oberon = finale_order(FINALE_MELEE)
        self.assertGreater(serpent(sustained), serpent(stronger))
        self.assertGreater(oberon(stronger), oberon(sustained))
        # No gate: a set without the sustains still meets every gate.
        self.assertTrue(serpent(stronger)[0])


class StatRestoreRowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        cls.board = steps[0][1]()

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def setUp(self):
        angband_finale.memory(self.policy).owned_best = None

    def test_the_rows_of_the_recorded_board(self):
        oberon = melee_finale.supply_rows(self.policy, self.board, table.OBERON)["stat_restore"]
        serpent = melee_finale.supply_rows(self.policy, self.board, table.SERPENT)["stat_restore"]
        # 26 mushrooms; the 20 Restore Strength pair with no Restore Dexterity.
        self.assertEqual((oberon["measured"], oberon["required"]), (26, 3))
        self.assertEqual((serpent["measured"], serpent["required"]), (26, 20))
        self.assertEqual(serpent["provisional"], table.STAT_RESTORE_PROVISIONAL)
        self.assertEqual(angband_finale.shortage(self.policy, self.board, MUSHROOM), 0)

    def test_a_restore_pair_stands_for_a_mushroom(self):
        """Without the mushrooms, 7 Restore Dexterity beside the 20 Restore Strength are 7 uses."""
        policy = copy.deepcopy(self.policy)
        strength = next(item for item in policy._home_knowledge_items
                        if (item.tval, item.sval) == table.RESTORE_STR)
        policy._home_knowledge_items = (
            *(item for item in policy._home_knowledge_items if (item.tval, item.sval) != MUSHROOM),
            replace(strength, sval=table.RESTORE_DEX[1], count=7))
        serpent = melee_finale.supply_rows(policy, self.board, table.SERPENT)["stat_restore"]
        self.assertEqual(serpent["measured"], 7)
        # 20 - 7 owed; the hold (not played) keeps the purchase's shortage at 0 (was 13).
        self.assertEqual(melee_finale.owed(policy, self.board, MUSHROOM), 13)
        self.assertEqual(angband_finale.shortage(policy, self.board, MUSHROOM), 0)

    def test_both_sustains_lower_the_serpent_count(self):
        angband_finale.memory(self.policy).owned_best = entry({SUST_STR, SUST_DEX}, 400)
        serpent = melee_finale.supply_rows(self.policy, self.board, table.SERPENT)["stat_restore"]
        self.assertEqual(serpent["required"], table.SERPENT_STAT_RESTORE_SUSTAINED)
        angband_finale.memory(self.policy).owned_best = entry({SUST_STR}, 400)
        serpent = melee_finale.supply_rows(self.policy, self.board, table.SERPENT)["stat_restore"]
        self.assertEqual(serpent["required"], 20)

    def test_the_restores_are_kept(self):
        home = {(item.tval, item.sval): item for item in self.policy._home_knowledge_items}
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, home[MUSHROOM]))
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, home[table.RESTORE_STR]))


if __name__ == "__main__":
    unittest.main()
