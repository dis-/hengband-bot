"""Property: whatever hand state a town rule leaves, the re-arm wears the owned combat weapon.

combat_weapon_ready (departure_leaf_classes MUST_HAVE; policy ``_combat_weapon_ready``) asks for a
combat weapon (no digger) in the main hand.  The town rules that change the hands -- the mining
set's digger wield (``_wield_digging_tool_key``), the equipment swap's hand batches
(equipment_transaction_planner), the dungeon's re-arm -- may leave a digger or nothing in the main
hand with the weapon carried or worn in the off hand.  Its restoring producers
(scripts/designed_stop_lint.py ``MUST_HAVE_PRODUCERS``: ``_town_restore_weapon_key``,
``_home_rearm_key``, ``reclaim_at_town_end``) must then reach the requirement before the town end
names town:blocked:survival:combat_weapon_ready.

n1-a life-546 2026-12-05 03:12 (build bot-310fb1e20): the ドワーフのつるはし in the main hand and
the war hammer worn in the off hand, none carried, 21 of 23 slots.  ``_town_restore_weapon_key``
read only the pack (no weapon), the Home's ``_home_rearm_key`` paged for a weapon to take and filed
nothing it could withdraw, and the town end stopped
(tests/test_n1a_546_combat_weapon_1205_recorded.py).

For every hand state below with a usable combat weapon owned (in the pack or the off hand) and
the requirement unmet, the re-arm is asked on the board, its key is applied by the game's own hand
rules (do_cmd_wield's wield_slot and 「二刀流で戦いますか？」, cmd-item/cmd-equipment.cpp:120-195,
object/object-info.cpp:41-55; do_cmd_takeoff's verify_equip_slot, action/weapon-shield.cpp:23-51),
and within ``STEPS`` keys the requirement holds.

DECLARED CONSTRUCTED: the boards (a Lv50 warrior in town, a lantern, the hands and the pack below;
fillers of no weight up to the pack fill) and a fresh policy (no target loadout: the slot's return
is the first usable melee weapon, slot_lending ``_fallback``).  The pack fills keep the forced
departure's one free slot after a takeoff (town_pack_budget ``MINIMUM_LEAF_RESERVE_USE``); a full
pack is the pack's own question.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import itertools
import unittest
from dataclasses import replace

from hengbot import mining_loadout
from hengbot.model import (
    PLAYER_CLASS_WARRIOR, Position, SV_DIGGING_SHOVEL, SV_LITE_LANTERN, Snapshot, TVAL_DIGGING,
    TVAL_LITE, TVAL_SHIELD, TVAL_SWORD,
)
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import EQUIPMENT_SLOT_KEY
from policy_fixtures import grid, item, player

# The keys the re-arm may need: a takeoff, then a wield (the n1-c life-113 off-hand digger).
STEPS = 3
# 5 slots, the departure's reserve line (19) and the forced departure's minimum (21 of 23).
FILLS = (5, 19, 21)
GAME_MELEE_TVALS = frozenset({20, 21, 22, 23})  # BaseitemKey::is_melee_weapon (digger included)
HAND_KEYS = {key: slot for slot, key in EQUIPMENT_SLOT_KEY.items()
             if slot in ("main_hand", "sub_hand")}


def digger(slot):
    return item(slot, TVAL_DIGGING, SV_DIGGING_SHOVEL, name="shovel", is_equipment=True,
                known=True, fully_known=True)


def sword(slot, name="long sword"):
    return item(slot, TVAL_SWORD, 1, name=name, is_equipment=True, known=True, fully_known=True)


def shield(slot):
    return item(slot, TVAL_SHIELD, 2, name="small shield", is_equipment=True, known=True,
                fully_known=True)


HAND_PIECES = {"none": None, "digger": digger, "weapon": sword, "shield": shield}


def board(main, sub, pack_weapon, fill):
    equipment = [item("light", TVAL_LITE, SV_LITE_LANTERN, fuel=5000, is_equipment=True)]
    for slot, kind in (("main_hand", main), ("sub_hand", sub)):
        if HAND_PIECES[kind] is not None:
            equipment.append(HAND_PIECES[kind](slot))
    pack = [sword("a", "carried sword")] if pack_weapon else []
    letters = "bcdefghijklmnopqrstuvwxyz"
    pack += [item(letters[index], 5, 900 + index, name=f"filler {index}")  # TV_SPIKE
             for index in range(fill - len(pack))]
    return Snapshot(
        player(10, 10, level=50, hp=500, max_hp=500, class_id=PLAYER_CLASS_WARRIOR),
        {Position(10, 10): grid(10, 10)}, [], inventory=pack, equipment=equipment,
        town_flag=True)


def worn(snapshot, slot):
    return next((piece for piece in snapshot.equipment if piece.slot == slot), None)


def apply(snapshot, key):
    """The board after the game runs ``key`` (a wield or a takeoff of a hand), else None."""
    equipment = list(snapshot.equipment)
    pack = list(snapshot.inventory)
    main, sub = worn(snapshot, "main_hand"), worn(snapshot, "sub_hand")
    if key.startswith("t") and len(key) >= 2 and key[1] in HAND_KEYS:
        slot = HAND_KEYS[key[1]]
        piece = worn(snapshot, slot)
        if piece is None:
            return None
        equipment.remove(piece)
        pack.append(replace(piece, slot="z"))
        if (slot == "main_hand" and sub is not None and sub.tval in GAME_MELEE_TVALS
                and not sub.is_cursed):
            # verify_equip_slot(INVEN_MAIN_HAND): the off hand's weapon moves into the main hand.
            equipment.remove(sub)
            equipment.append(replace(sub, slot="main_hand"))
        return replace(snapshot, equipment=equipment, inventory=pack)
    if key.startswith("w") and len(key) >= 2:
        piece = next((carried for carried in pack if carried.slot == key[1]), None)
        if piece is None or piece.tval not in GAME_MELEE_TVALS:
            return None
        answer = key[2:3]
        if main is None:
            slot = "main_hand"
            if sub is not None and sub.tval in GAME_MELEE_TVALS and answer != "y":
                slot = "sub_hand"
        elif sub is None:
            slot = "sub_hand" if answer == "y" else "main_hand"
        else:
            slot = HAND_KEYS.get(answer)
            if slot is None:
                return None
        displaced = worn(snapshot, slot)
        pack.remove(piece)
        if displaced is not None:
            equipment.remove(displaced)
            pack.append(replace(displaced, slot="z"))
        equipment.append(replace(piece, slot=slot))
        return replace(snapshot, equipment=equipment, inventory=pack)
    return None


def states():
    for main, sub, pack_weapon, fill in itertools.product(
            ("digger", "none"), ("none", "digger", "weapon", "shield"), (False, True), FILLS):
        if sub == "weapon" or pack_weapon:
            yield main, sub, pack_weapon, fill


class CombatWeaponRestorePropertyTest(unittest.TestCase):
    def test_the_re_arm_reaches_the_requirement_from_every_hand_state(self):
        failures, checked = [], 0
        for state in states():
            snapshot = board(*state)
            policy = HengbotPolicy()
            if policy._combat_weapon_ready(snapshot):
                continue
            checked += 1
            keys = []
            for _step in range(STEPS):
                key = policy._town_restore_weapon_key(snapshot)
                keys.append((key, policy.last_reason))
                if not key:
                    break
                snapshot = apply(snapshot, key)
                if snapshot is None:
                    break
                # The executor's watch of the posted key is not under test here.
                policy._equipment_mutation.release()
                if policy._combat_weapon_ready(snapshot):
                    break
            if snapshot is None or not policy._combat_weapon_ready(snapshot):
                failures.append((state, keys))
        self.assertGreaterEqual(checked, 20)
        self.assertEqual(failures, [])

    def test_the_off_hand_weapon_beside_a_digger_is_the_re_arms(self):
        """The n1-a life-546 hands: the digger comes off at 21 of 23 slots (the forced
        departure's minimum keeps one free)."""
        snapshot = board("digger", "weapon", False, 21)
        policy = HengbotPolicy()
        self.assertIsNotNone(mining_loadout.off_hand_weapon_beside_digger(policy, snapshot))
        self.assertEqual(policy._town_restore_weapon_key(snapshot), "ta")
        self.assertEqual(policy.last_reason, "town:restore-combat-weapon")


if __name__ == "__main__":
    unittest.main()
