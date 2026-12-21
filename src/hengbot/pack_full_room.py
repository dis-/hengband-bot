"""A town visit after a "pack-full" return does not depart again in the same shape.

n1-a life-550 2026-12-22 07:49-07:56 (Amberite Chaos-Warrior Lv50, Home 240 of 240): eight round
trips town <-> Angband 59-60F, each dive 7 s to a minute; the dives returned "pack-full" with 0
free slots (arrivals.jsonl rt.tr) and every town visit departed with one free slot
(``town:repetition-depart:recall``, ``<town-end-waived> free_pack_slots_ready``).  The pack held
22 of 23 stacks; the carried stacks no reservation keeps (two Identify staffs, two Amulets of
Resistance and a Blue Dragon Scale Mail waiting for a full Home) were neither deposited (the
Home is full) nor sold (the organization pass sells only whole-stack surplus consumables,
town_pack_headroom ``preservable``).

The rule (coordinator 2026-12-22): when the dive that brought the character back returned
"pack-full" and this visit would depart with no more free slots than that dive departed with, the
town's inventory pass (town_pack_headroom, its one owner) sells the lowest-valued carried stack no
reservation keeps, one at a time, up to ``SALES_PER_VISIT`` a visit.  A stack no store buys is not
destroyed (its value is unknown to the bot's rules); with nothing to sell, the visit departs as
before (owner rule: no town stalls).
"""
from __future__ import annotations

from typing import Any

# The departure's free pack slots, written at every town departure (policy_town
# ``_record_visit_departure``): the shape the next visit compares with.
DEPARTURE_FREE = "_pack_full_room_departure_free"
# (town visit epoch, signatures of the stacks this rule chose this visit).
VISIT_SALES = "_pack_full_room_visit_sales"
# Stacks this rule sells per town visit.
SALES_PER_VISIT = 3
# The free slots the visit makes beyond the previous departure's: one for the *Identify* working
# stack's round trip of a Home piece (home_identify_backlog) and one more than the dive had.
ROOM_GAIN = 2

PACK_FULL_TRIGGER = "pack-full"


def note_departure(policy: Any, free: int) -> None:
    """Remember the free pack slots this departure leaves with."""
    setattr(policy, DEPARTURE_FREE, int(free))


def _chosen(policy: Any) -> frozenset:
    record = getattr(policy, VISIT_SALES, None)
    epoch = getattr(policy, "_town_visit_epoch", None)
    return record[1] if isinstance(record, tuple) and record[0] == epoch else frozenset()


def armed(policy: Any, snapshot: Any) -> bool:
    """The dive returned "pack-full" and this visit has not yet ROOM_GAIN more free slots than
    that dive departed with."""
    from hengbot.town_pack_budget import free_slots
    if not getattr(snapshot, "in_town", False):
        return False
    if getattr(policy, "_last_return_trigger", None) != PACK_FULL_TRIGGER:
        return False
    before = getattr(policy, DEPARTURE_FREE, None)
    return before is not None and free_slots(snapshot) < before + ROOM_GAIN
def candidates(policy: Any, snapshot: Any) -> list:
    """The carried stacks no reservation keeps that a store of this town buys, the lowest sale
    value first."""
    from hengbot import item_fate
    wares = []
    for item in snapshot.inventory:
        if (not item.known or item.is_cursed or item.is_bounty
                or policy._retention_reservation(snapshot, item) != 0
                or policy._home_full_equipment_reserved(snapshot, item)
                or policy._identification_flow_owns(item)
                or not policy._carried_disposal_preserves_departure(snapshot, item, item.count)
                or policy._town_organization_sale_store(snapshot, item) is None):
            continue
        wares.append(item)
    return sorted(wares, key=lambda item: (item_fate.sale_value(policy, item), item.slot))


def sale(policy: Any, snapshot: Any) -> Any | None:
    """The inventory pass's sale for the pack-full shape (town_pack_headroom ``key``), or None."""
    if not armed(policy, snapshot):
        return None
    wares = candidates(policy, snapshot)
    chosen = _chosen(policy)
    # The stack already on its way to the store first (each walk step asks again).
    for item in wares:
        if policy._item_signature(item) in chosen:
            return item
    if not wares or len(chosen) >= SALES_PER_VISIT:
        return None
    item = wares[0]
    setattr(policy, VISIT_SALES, (getattr(policy, "_town_visit_epoch", None),
                                  chosen | {policy._item_signature(item)}))
    print(f"<pack-full-room> sell {item.name[:40]} sold={len(chosen) + 1}", flush=True)
    return item


def room_key(policy: Any, board: Any) -> str | None:
    """The town end's room-making before it waives ``free_pack_slots_ready``: start the
    inventory pass for the pack-full shape (town_terminal ``waived_departure_key``)."""
    from hengbot import town_pack_headroom
    if board.store is not None or sale(policy, board) is None:
        return None
    town_pack_headroom.begin(policy, board)
    key = town_pack_headroom.key(policy, board)
    if key is not None:
        print("<pack-full-room> sale-walk", flush=True)
    return key
