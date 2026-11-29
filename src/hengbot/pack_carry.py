"""How many units a Home take adds to the departure pack keeps: one answer for both sides (rule 3).

What the pack keeps is what the Home deposit does not shelve: policy_home ``_home_deposit_units``
(the deposit candidate and its quantity, from the retention authority ``_retention_reservation``).
A Home take of units the deposit shelves is undone by the next deposit, so the take asks the
deposit's answer, on the board where the units are already carried.

n1-a life-546 2026-11-30 03:40-03:42 (Rogue CL43): before each Potion of Resistance on the Black
Market's shelf the Home-first gate took one more of the 166 at Home with 10 carried, the carry cap
retention keeps (``_procurement_missing_amount``'s fall-through answers 1 for every kind it does not
name), and the deposit put it back: pC1 then di1/di2 seven times until
town:blocked:stage-deadline:equipment.  A purchase over the cap is not this: the Black Market's
optional buy-out (owner 2026-11-05) shelves the units above the cap at Home once.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any

from hengbot.model import InventoryItem

# The slot letter of a probe stack the pack does not hold yet: after every pack letter, so the
# retention's pack-order allocation (food, supplies) counts every carried stack before it.
NEW_STACK_SLOT = "~"


def _merges(carried: Any, item: Any) -> bool:
    """Whether the game puts ``item`` onto the carried stack (consumables of one kind)."""
    if carried.tval != item.tval or carried.sval != item.sval:
        return False
    if carried.is_equipment or getattr(item, "is_equipment", False):
        return False
    return (getattr(carried, "aware", True) == getattr(item, "aware", True)
            and getattr(carried, "charges", 0) == getattr(item, "charges", 0)
            and getattr(carried, "pval", 0) == getattr(item, "pval", 0))


def _as_pack_item(policy: Any, item: Any) -> InventoryItem:
    if isinstance(item, InventoryItem):
        return item
    return policy._inventory_item_from_store_item(item)


def kept_units(policy: Any, snapshot: Any, item: Any, units: int) -> int:
    """Of ``units`` of ``item`` (a Home or shop stack) added to the pack, how many the deposit leaves.

    The probe board carries the units: merged into the carried stack of the same kind, or as a
    new stack after the pack.  The units the deposit would shelve from that stack beyond what it
    shelves of the carried stack now are the ones not kept.
    """
    if units <= 0:
        return 0
    carried = next((stack for stack in snapshot.inventory if _merges(stack, item)), None)
    if carried is not None:
        shelved_now = policy._home_deposit_units(snapshot, carried)
        probe = replace(carried, count=carried.count + units)
        inventory = [probe if stack is carried else stack for stack in snapshot.inventory]
    else:
        shelved_now = 0
        probe = replace(_as_pack_item(policy, item), slot=NEW_STACK_SLOT, count=units)
        inventory = [*snapshot.inventory, probe]
    board = replace(snapshot, inventory=inventory)
    shelved = policy._home_deposit_units(board, probe) - shelved_now
    return max(0, units - max(0, shelved))


def take_shortage(policy: Any, snapshot: Any, item: Any, missing: int) -> int:
    """A Home take's shortage ``missing`` (the procurement ledgers) as far as the pack keeps it.

    Ammunition has its own stack-aware owner (``_home_ammo_top_up``) and is answered as asked.
    When the pack keeps the whole Home stack the shortage stands (a *Destruction* staff's
    shortage counts uses, not staves); otherwise it is capped at the units kept.
    """
    if missing <= 0 or getattr(item, "is_ammo", False):
        return missing
    kept = kept_units(policy, snapshot, item, item.count)
    if kept >= item.count:
        return missing
    return min(missing, kept)
