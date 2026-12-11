"""A worn full telepathy keeps its value in the selector's melee cut (owner 2026-12-11).

Owner 2026-12-11, verbatim: 「必須でないときもテレパシーありの装備を選ぶように評価を調整して」.

Before, the telepathy bonus (equipment_utility ``TELEPATHY_BONUS``, +10%) was folded into the
combat margin only (warrior_loadout_evaluator), and the selector (equipment_optimizer
``_stable_operational_best``) cuts the field to the sets within 95% of the best melee per game
time before it reads the margin: a set without telepathy 5% ahead in melee cut every telepathy
set first.  Now the same 10% stands in that cut (equipment_utility ``telepathy_melee_credit``):
a telepathy set stays in it down to 0.95 / 1.10 = 86.4% of the best melee, and the margin
decides as before.

DECLARED CONSTRUCTED: the fields below are built from one-slot sets with the metrics written
here (the shape of tests/test_speed_valuation_1117.py's ``entry``).  The margins follow the
evaluator: a set's combat margin is survival / kill turns times (1 + its utility), so the
telepathy set's margin carries the +10% and its slower kill (melee 8% lower: kill turns 1/0.92
longer).

Pins:
- a field with telepathy not required, where the telepathy set is 8% behind in melee: it was cut
  (old valuation) and is chosen now;
- the exchange rate against speed: a telepathy set one point slower is chosen, two points slower
  is not, at +10 and at +20 alike (the margin's speed weight up to +20, speed_valuation
  ``weighted_margin``, adds to the energy's own share);
- a character with permanent telepathy: no credit (no double counting);
- a depth requirement: a telepathy set missing free action at 20F is never chosen.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from unittest import mock

from hengbot import equipment_optimizer, equipment_utility
from hengbot.equipment_optimizer import (
    EvaluatedLoadout,
    Loadout,
    LoadoutMetrics,
    OwnedEquipment,
    TR_FREE_ACT,
    TR_RES_FIRE,
    _stable_operational_best,
    optimize_loadout,
)
from hengbot.equipment_utility import TELEPATHY_BONUS, TR_TELEPATHY
from hengbot.model import InventoryItem
from hengbot.policy_constants import speed_energy

SURVIVAL = 100.0
KILL_TURNS = 10.0


def owned(name, flags=()):
    item = InventoryItem(
        slot=name, name=name, count=1, tval=40, sval=1, aware=True, known=True,
        fully_known=True, is_equipment=True, known_flags=frozenset(flags))
    return OwnedEquipment(name, item, "home")


def entry(name, *, dps, speed=120, flags=(), utility=0.0):
    """One neck-slot set: its survival in player turns grows with the speed's energy (the
    evaluator divides the incoming damage by it), and its margin is survival / kill turns (kill
    turns grow as the melee per action falls) times (1 + utility), as the evaluator computes it."""
    kill = KILL_TURNS * 100.0 / dps
    survival = SURVIVAL * speed_energy(speed) / speed_energy(120)
    return EvaluatedLoadout(
        Loadout((("neck", owned(name, flags)),), "empty"),
        LoadoutMetrics(expected_dps=dps, survival_turns=survival,
                       combat_margin=survival / kill * (1.0 + utility),
                       speed_bonus=speed - 110, player_speed=speed, utility_value=utility))


def chosen(entries, **kwargs):
    return _stable_operational_best(entries, frozenset(), **kwargs).loadout.slots[0][1].id


def without_credit():
    return mock.patch.object(equipment_optimizer, "telepathy_melee_credit",
                             lambda *args, **kwargs: 0.0)


class TelepathyStandingValueTest(unittest.TestCase):
    def test_a_telepathy_set_eight_percent_behind_in_melee_is_chosen(self):
        field = (entry("damage", dps=100.0),
                 entry("telepathy", dps=92.0, flags=(TR_TELEPATHY,), utility=TELEPATHY_BONUS))
        with without_credit():
            self.assertEqual(chosen(field), "damage")   # the old valuation's cut
        self.assertEqual(chosen(field), "telepathy")

    def test_two_points_of_speed_are_not_given_for_telepathy(self):
        for speed in (120, 130):
            field = (entry("speed", dps=100.0, speed=speed),
                     entry("telepathy", dps=100.0, speed=speed - 2, flags=(TR_TELEPATHY,),
                           utility=TELEPATHY_BONUS))
            self.assertEqual(chosen(field), "speed", speed)

    def test_one_point_of_speed_is_given_for_telepathy(self):
        for speed in (120, 130):
            field = (entry("speed", dps=100.0, speed=speed),
                     entry("telepathy", dps=100.0, speed=speed - 1, flags=(TR_TELEPATHY,),
                           utility=TELEPATHY_BONUS))
            self.assertEqual(chosen(field), "telepathy", speed)

    def test_a_permanent_telepathy_earns_no_credit(self):
        # Every set carries the permanent telepathy's utility (equipment_utility.utility_value
        # counts it once): the worn one adds nothing to the margin and nothing to the cut.
        field = (entry("damage", dps=100.0, utility=TELEPATHY_BONUS),
                 entry("telepathy", dps=92.0, flags=(TR_TELEPATHY,), utility=TELEPATHY_BONUS))
        self.assertEqual(chosen(field, intrinsic_telepathy=True), "damage")
        self.assertEqual(equipment_utility.telepathy_melee_credit(field[1].loadout, True), 0.0)
        self.assertEqual(equipment_utility.telepathy_melee_credit(field[1].loadout, False),
                         TELEPATHY_BONUS)
        self.assertEqual(equipment_utility.telepathy_melee_credit(field[0].loadout, False), 0.0)

    def test_the_search_reads_the_permanent_telepathy(self):
        # optimize_loadout passes the permanent telepathy (``intrinsic_abilities``) to the
        # selector.  A telepathy set 8% behind in melee with the same margin (more survival)
        # and a better shot is in the cut only by the credit, and then wins on the shot.
        mind = owned("telepathy", (TR_TELEPATHY,))
        plain = owned("damage")
        tele = entry("telepathy", dps=92.0, flags=(TR_TELEPATHY,))
        metrics = {
            "damage": entry("damage", dps=100.0).metrics,
            "telepathy": type(tele.metrics)(**{
                **tele.metrics.__dict__, "survival_turns": SURVIVAL / 0.92,
                "combat_margin": entry("damage", dps=100.0).metrics.combat_margin,
                "ranged_dps": 50.0}),
        }
        loadouts = tuple(Loadout((("neck", piece),), "empty") for piece in (plain, mind))

        def search(intrinsic):
            return optimize_loadout(
                (plain, mind), lambda loadout: metrics[loadout.slots[0][1].id], depth=1,
                intrinsic_abilities=intrinsic, candidate_loadouts=loadouts,
                require_light=False, require_body=False, require_armor_slots=frozenset(),
                require_weapon=False, timeout_seconds=30.0).best.loadout.slots[0][1].id

        self.assertEqual(search(frozenset()), "telepathy")
        self.assertEqual(search(frozenset({"telepathy"})), "damage")

    def test_a_depth_requirement_is_not_traded_for_telepathy(self):
        # 20F requires free action and resist fire (DEPTH_ABILITY_REQUIREMENTS): the telepathy
        # set without free action is no candidate, whatever its credit.
        fire = owned("free-action", (TR_FREE_ACT, TR_RES_FIRE))
        mind = owned("telepathy", (TR_TELEPATHY, TR_RES_FIRE))
        metrics = {
            "free-action": entry("free-action", dps=100.0).metrics,
            "telepathy": entry("telepathy", dps=99.0, flags=(TR_TELEPATHY,),
                               utility=TELEPATHY_BONUS).metrics,
        }
        loadouts = tuple(Loadout((("neck", piece),), "empty") for piece in (fire, mind))
        result = optimize_loadout(
            (fire, mind), lambda loadout: metrics[loadout.slots[0][1].id], depth=20,
            candidate_loadouts=loadouts, require_light=False, require_body=False,
            require_armor_slots=frozenset(), require_weapon=False, timeout_seconds=30.0)
        self.assertEqual(result.best.loadout.slots[0][1].id, "free-action")


if __name__ == "__main__":
    unittest.main()
