"""A destination's depth-row ability no owned gear supplies waits for the shops' restock.

n1-a life-550 (Amberite Chaos Warrior Lv50, 96,050 gold), 2026-12-21 12:45:55-12:46:10: back in
town without its only confusion resistance (the Cutlass the pack overflow dropped on Angband 94F),
the equipment search ran complete (1376 sets) and found no set of the destination's band: the
Home's confusion pieces each break another row (★聖騎士の首飾り takes the neck from the
telepathy amulet, ★イシルドゥアのフル・プレート・メイル and ★黒のガラドリエル the body from the
shard piece).  No shop page of the visit had a confusion row (ability_gear buys nothing), the
Black Market tour did not arm (gold under bm_tour.MIN_GOLD and the row not a gate ware), the
deepest enterable dungeon (town_end_dive) had no landing (every row from 21F asks it), and the
town end stopped on town:blocked:survival:depth_abilities.

Coordinator 2026-12-21 (the owner's 2026-12-11 *Destruction* staff rule -- tour every Black
Market and wait -- and 2026-12-20 「品切れなら入荷を待つ」): a destination-gate ability an
object flag gives becomes the shops' ware (bm_tour ``GATE_WARES`` arms the tour from
``GATE_BOUND_MIN_GOLD``; ability_gear buys the cheapest row the gear search wears), and while no
shelf has one the town end waits for the Black Market's and the Armoury's restock
(policy_shop ``_retry_after_store_restock``, the ordinary wait and its release) instead of the
stop.  The gate is not changed: a row nothing worn gives (*Destruction*, speed) is not this
module's (no object flag, ability_sources ``ability_flag``).
"""
from __future__ import annotations

from typing import Any

from hengbot import ability_sources
from hengbot.model import STORE_ARMOURY, STORE_BLACK

# The shops whose shelves can hold a worn piece of a depth row: the Black Market's egos and
# artifacts and the Armoury's armour (store/articles-on-sale.cpp).
WAIT_STORES = (STORE_BLACK, STORE_ARMOURY)


def wares(policy: Any, board: Any) -> frozenset:
    """The destination's missing depth-row abilities when every one of them is a worn flag
    (the target's owned pieces counted), else empty."""
    missing = frozenset(policy._missing_required_abilities(
        board, policy._equipment_departure_destination_depth(board), owned=True))
    if not missing or any(ability_sources.ability_flag(name) is None for name in missing):
        return frozenset()
    return missing


def town_end_key(policy: Any, board: Any, conditions) -> str | None:
    """The restock wait (or the released shop's route) in place of the depth_abilities stop."""
    if "depth_abilities" not in conditions or board.store is not None:
        return None
    missing = wares(policy, board)
    if not missing:
        return None
    released = policy._retry_after_store_restock(board, WAIT_STORES)
    if released is not None:
        print(f"<gate-ware-restock> released={released} missing={','.join(sorted(missing))}",
              flush=True)
        return policy._town_producer_entry(
            "_released_restock_store_key",
            lambda: policy._released_restock_store_key(board, (released,)))
    wait = policy._town_restock_wait_key(board)
    if wait is not None:
        print(f"<gate-ware-restock> wait until={policy._town_restock_wait_until} "
              f"missing={','.join(sorted(missing))}", flush=True)
    return wait
