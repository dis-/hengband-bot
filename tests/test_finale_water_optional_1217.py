"""The finale's water resistance is scored, not required (coordinator 2026-12-17,
finale-water-optional-1217).

The owner's 2026-11-24 「加速+25 知力18/150 耐久18/200 閃光轟音時間以外の耐性を必須とする。それ以降は
加点式。」 was read with water among "the resistances"; the owner, 2026-12-17: 「最終戦に水耐性を要求した
覚えはないんだけど必須になってる？」.  Of the two targets only Oberon casts BA_WATE (50 + 1d(level*3),
mspell-damage-calculator.cpp:212); without the resistance its extras are stun (resist sound), confusion
(resist confusion, still required) and a 1-in-5 inventory breakage (effect-player-resist-hurt.cpp:204).
Water now adds 1% to ``finale_score`` like light and time.

DECLARED CONSTRUCTED: the catalog items (one light, rings carrying the gates each test names) and
the evaluator's metrics (INT 18/130, CON 18/200, Rockets 88%, HP 1150, speed +25).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest

from hengbot.equipment_optimizer import (
    FINALE_REQUIRED_RESISTANCES, SLOT_MAIN_RING, EvaluatedLoadout, FinaleReading, Loadout,
    LoadoutMetrics, OwnedEquipment, finale_conditions_met, finale_elements, finale_gate_failures,
    finale_missing, finale_score, optimize_loadout,
)
from hengbot.model import InventoryItem

TR_TELEPATHY, TR_RES_CURSE, TR_RES_BLIND, TR_RES_WATER = 79, 148, 56, 144
# Every counted element written out (TR_RES_ACID..TR_RES_DISEN and TR_RES_TIME, tr-types.h), not
# read from the constants under test: every gate but the stats and the speed, without water.
NO_WATER = frozenset({TR_RES_CURSE, TR_TELEPATHY, TR_RES_BLIND}) | frozenset(range(48, 64)) | {143}
SPEED = 135  # +25, the finale's speed gate
# INT 18/150 (168): the line without sustain INT since the coordinator's 2026-12-17.


def gear(item_id, flags=()):
    item = InventoryItem(slot=item_id, name=item_id, count=1, tval=45, sval=1, aware=True,
                         known=True, fully_known=True, is_equipment=True, pval=0,
                         known_flags=frozenset(flags))
    return OwnedEquipment(item_id, item, "home")


def metrics():
    return LoadoutMetrics(expected_dps=10, survival_turns=10, combat_margin=10,
                          player_speed=SPEED, finale_power_success=88,
                          finale_reading=FinaleReading(1150, 168, 218))


class FinaleWaterOptionalTest(unittest.TestCase):
    def setUp(self):
        self.light = gear("light")

    def entry(self, ring):
        return EvaluatedLoadout(
            Loadout((("light", self.light), (SLOT_MAIN_RING, ring)), "empty"), metrics())

    def test_water_is_not_a_gate(self):
        """A set meeting every other gate without water resistance misses nothing: the gate list,
        the set's report (``finale_missing``) and the finale's readiness."""
        self.assertNotIn(TR_RES_WATER, FINALE_REQUIRED_RESISTANCES)
        self.assertEqual(finale_gate_failures(NO_WATER, SPEED, 168, 218), ())
        dry = self.entry(gear("dry", NO_WATER))
        self.assertEqual(finale_missing(dry), ())
        self.assertTrue(finale_conditions_met(dry))

    def test_water_adds_one_percent(self):
        """Between two otherwise equal sets the one with water resistance scores 1% higher, and
        the finale search chooses it in either order."""
        dry = finale_score(1150, SPEED, finale_elements(NO_WATER), 88)
        wet = finale_score(1150, SPEED, finale_elements(NO_WATER | {TR_RES_WATER}), 88)
        self.assertGreater(wet, dry)
        # Both hold light (1%), time (1%) and sound (5%): 1.07 against 1.08.
        self.assertAlmostEqual(wet / dry, 1.08 / 1.07, places=9)
        rings = (gear("dry", NO_WATER), gear("wet", NO_WATER | {TR_RES_WATER}))
        for order in (rings, rings[::-1]):
            with self.subTest(first=order[0].id):
                result = optimize_loadout(
                    (self.light, *order), lambda loadout: metrics(), depth=1, finale=True,
                    candidate_loadouts=tuple(self.entry(ring).loadout for ring in order))
                self.assertEqual(result.best.loadout.item_at(SLOT_MAIN_RING).id, "wet")


if __name__ == "__main__":
    unittest.main()
