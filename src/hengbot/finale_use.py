"""What the 99F/100F expedition uses of the pack: the one question of the preparation's tidy step.

Coordinator 2026-12-26 (n1a-550-spell-finale-prep-1225, round 3): a full pack stopped the phase
(``check:tidy-pack-short:6``, n1-a life-550's town of 2026-12-25 17:44) although two Staves of
Identify and a Nature book lay in it.  "A stack that the finale itself has no use for may be released
to the Home, as many as needed": deposited, never sold or destroyed.

``claim`` names the consumer of a stack on the expedition, asked of that consumer's own module; a
stack nobody claims is releasable (finale_prep ``_release_candidates``).  The consumables the
departure's supply table counts (food, Cure Critical, Recall) are guarded there by the table itself.

``left_behind``: an unclaimed stack once the phase made its room (finale_prep ``packed``), until the
next town: the ordinary carry (the Identify staves of the departure row, a book of the character's
realm) does not take it out of the Home again.
"""
from __future__ import annotations

from hengbot.model import RESTORE_POTION_SVAL_BY_STAT, TVAL_POTION, TVAL_ROD, TVAL_STAFF, TVAL_WAND


def claim(policy, snapshot, item) -> str | None:
    """Who uses the pack stack ``item`` on 99F/100F, or None."""
    from hengbot import (angband_finale, deep_fall_guard, destruction_means, finale_prep, item_need,
                         realm_spell_book, speed_dose)
    kind = (item.tval, item.sval)
    if kind in angband_finale.phase_targets(policy, snapshot) or kind in angband_finale.home_kept(snapshot):
        return "supplies"
    if destruction_means.is_item(item):
        return "destruction"
    if item.is_recall_scroll or item.is_recall_rod:
        return "recall"
    if item.is_spellbook:
        return "cast-book" if realm_spell_book.expedition_book(policy, snapshot, item) else None
    if kind == speed_dose.POTION:
        return "haste"          # angband_finale_battle ``_fight_key``
    if item.tval == TVAL_POTION and item.sval in RESTORE_POTION_SVAL_BY_STAT.values():
        return "stat-restore"   # angband_finale_battle ``_restore_potion``
    if item.tval in (TVAL_WAND, TVAL_STAFF, TVAL_ROD):
        return "device" if _device_used(snapshot, item, finale_prep.food_wanted(snapshot)) else None
    if deep_fall_guard.is_detect_traps_scroll(item):
        return "trap-detection"
    return item_need.finale_reason(policy, snapshot, item)


def _device_used(snapshot, item, charges_are_food: bool) -> bool:
    """The battle's detections and map, the escapes, the wall breach, a MANA race's food."""
    from hengbot import (area_mapping, blind_teleport_staff, deep_fall_guard, quest_target_search,
                         teleport_away_carry)
    from hengbot.model import SV_WAND_STONE_TO_MUD
    kind = (item.tval, item.sval)
    return bool(kind in quest_target_search.CARRIED_DETECTION or kind in area_mapping.CARRIED
                or teleport_away_carry.is_device(item) or blind_teleport_staff.is_staff(item)
                or kind in deep_fall_guard.TRAP_DEVICES or kind == (TVAL_WAND, SV_WAND_STONE_TO_MUD)
                or (charges_are_food and item.tval != TVAL_ROD))


def left_behind(policy, snapshot, item) -> bool:
    """``item`` stays at Home for the expedition under way (the module's docstring)."""
    from hengbot import finale_prep
    return finale_prep.packed(policy) and claim(policy, snapshot, item) is None
