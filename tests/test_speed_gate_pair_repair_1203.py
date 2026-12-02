"""The speed completions put two lost depth abilities back with two swaps (constructed loadouts).

Constructed, not recorded: the pieces mirror n1-c life-228's Home on 2026-12-03 02:49
(tests/test_n1c_228_speed_ring_1203_recorded.py replays the board itself).  A 秩序の指輪
(confusion and chaos) is worn beside a Ring of Speed (+10); a second Ring of Speed (+9) waits
in the Home, with confusion only on an amulet and chaos only on a cloak.  The +25 of 91F is out
of reach (+19 of gear at most), and the ring swap loses two depth abilities that no single
other piece holds: before 2026-12-03 no completion was built and the faster set was never a
candidate.
"""
import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs

import random
import unittest
from dataclasses import replace

from hengbot.equipment_optimizer import (
    ABILITY_FLAG, SLOT_BODY, SLOT_LIGHT, SLOT_MAIN_HAND, SLOT_MAIN_RING, SLOT_NECK, SLOT_OUTER,
    SLOT_SUB_RING,
)
from hengbot.policy_constants import SPEED_GATE_MINIMA
from hengbot.warrior_defense_evaluator import TR_SPEED
from hengbot.warrior_loadout_search import (
    REPAIR_PAIR_LIMIT, SpeedGate, enumerate_single_slot_variants, speed_gates,
)
from test_warrior_loadout_search import owned

BASE_SPEED = 110
CONF = ABILITY_FLAG["resist_conf"]
CHAOS = ABILITY_FLAG["resist_chaos"]
FREE = ABILITY_FLAG["free_action"]
REPAIR_FLAGS = frozenset(ABILITY_FLAG.values())


def equipped(item_id, tval, slot, **kw):
    return replace(owned(item_id, tval, **kw), origin="equipped", equipped_slot=slot)


def skill(loadout):
    return SpeedGate(BASE_SPEED, 0).skill(loadout)


class PairRepairTest(unittest.TestCase):
    def setUp(self):
        self.order = equipped("order-ring", 45, SLOT_MAIN_RING, flags=(CONF, CHAOS))
        self.ring10 = equipped("speed-10", 45, SLOT_SUB_RING, flags=(TR_SPEED,), pval=10)
        self.sword = equipped("whirwind", 23, SLOT_MAIN_HAND, flags=(TR_SPEED, FREE), pval=2)
        self.light = equipped("palantir", 39, SLOT_LIGHT)
        self.pendant = equipped("pendant", 40, SLOT_NECK, ac=1)
        self.cloak = equipped("cloak", 35, SLOT_OUTER, ac=3, to_a=28)
        self.armour = equipped("armour", 36, SLOT_BODY, ac=11, to_a=25)
        self.ring9 = owned("speed-9", 45, flags=(TR_SPEED,), pval=9)
        self.amulet = owned("resist-amulet", 40, flags=(CONF,))
        self.mook = owned("mook-cloak", 35, flags=(CHAOS,), ac=3, to_a=20)
        self.items = (self.order, self.ring10, self.sword, self.light, self.pendant, self.cloak,
                      self.armour, self.ring9, self.amulet, self.mook)
        self.current = frozenset(item.id for item in self.items if item.origin == "equipped")
        self.fast = self.current - {"order-ring", "pendant", "cloak"} | {
            "speed-9", "resist-amulet", "mook-cloak"}

    def search(self, items, gates):
        return {loadout.item_ids: loadout for loadout in enumerate_single_slot_variants(
            items, current_item_ids=self.current, require_light=True,
            repair_flags=REPAIR_FLAGS, speed_gates=gates)}

    def test_the_two_repairs_complete_the_fastest_set(self):
        plain = self.search(self.items, ())
        self.assertNotIn(self.fast, plain)
        found = self.search(self.items, speed_gates(BASE_SPEED, SPEED_GATE_MINIMA))
        self.assertIn(self.fast, found)
        self.assertEqual(skill(found[self.fast]), 21)
        self.assertTrue({CONF, CHAOS, FREE} <= found[self.fast].flags)
        # The plain neighbours are all still there.
        self.assertTrue(set(plain) <= set(found))

    def test_a_reachable_gate_keeps_its_completions(self):
        # Gear +19 makes +29 over a base of 116: the gate is reached, the out-of-reach levels
        # are not searched, and every completion opens the gate.
        gate = SpeedGate(BASE_SPEED + 6, BASE_SPEED + 25)
        plain = self.search(self.items, ())
        found = self.search(self.items, (gate,))
        for ids in set(found) - set(plain):
            self.assertTrue(gate.opens(found[ids]), ids)

    def test_property_every_completion_keeps_the_worn_depth_abilities(self):
        # Constructed: random Homes of resistance pieces around the same worn set.  Every set
        # the speed completions add keeps every depth ability the worn set holds, changes the
        # rings, and the repairs of one completion stay within REPAIR_PAIR_LIMIT.
        rng = random.Random(20261203)
        flags_pool = (CONF, CHAOS, ABILITY_FLAG["resist_pois"], ABILITY_FLAG["resist_shard"])
        slots = ((40, "amulet"), (35, "cloak"), (36, "armour"), (39, "light"))
        held = frozenset(flag for item in self.items if item.id in self.current
                         for flag in item.flags) & REPAIR_FLAGS
        for case in range(40):
            extra = []
            for index in range(rng.randint(2, 8)):
                tval, name = rng.choice(slots)
                flags = tuple(rng.sample(flags_pool, rng.randint(1, 2)))
                extra.append(owned(f"{name}-{case}-{index}", tval, flags=flags,
                                   ac=rng.randint(0, 5), to_a=rng.randint(0, 20)))
            items = self.items + tuple(extra)
            plain = self.search(items, ())
            found = self.search(items, speed_gates(BASE_SPEED, SPEED_GATE_MINIMA))
            self.assertTrue(set(plain) <= set(found), case)
            added = [found[ids] for ids in set(found) - set(plain)]
            for loadout in added:
                self.assertTrue(held <= loadout.flags, (case, sorted(loadout.item_ids)))
                self.assertGreater(skill(loadout), 12, case)
            # Per out-of-reach level: one ring combination, each with at most the pair limit.
            self.assertLessEqual(len(added), 2 * 2 * (1 + REPAIR_PAIR_LIMIT), case)


if __name__ == "__main__":
    unittest.main()
