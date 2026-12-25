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

Coordinator 2026-12-24 (n1-b life-472, Amberite Warrior-Mage Lv29, 51,707 gold): the shops do not
sell the ability now and nobody sits in town for it.  The recall depth Angband 21F and every other
dungeon's landing (21F, 22F, 25F, 30F) asked confusion resistance, and the character rested for the
restock 16:33-16:54 until the guard retired it.  So before a wait starts the departure goes to the
Yeek cave, the town end's dive (town_end_dive ``key``) with the last answer the guardian bounce
already takes (guardian_bounce_fallback, 2026-12-07); the shops are seen again on the return
(town_end_dive ``settle``).  The wait stays when that landing is refused too.
"""
from __future__ import annotations

from typing import Any

from hengbot import ability_sources, restock_wait, town_end_dive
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
    """The released shop's route, else the dive to an admitted landing, else the restock wait, in
    place of the depth_abilities stop."""
    if "depth_abilities" not in conditions or board.store is not None:
        return None
    missing = wares(policy, board)
    if not missing:
        return None
    # A Cure Critical wait still behind the supplier circuit is not begun (restock_wait).
    waiting = (policy._town_restock_wait_until is not None
               and restock_wait.wait_ware(policy) != restock_wait.CURE)
    released = policy._retry_after_store_restock(board, WAIT_STORES)
    if released is not None:
        print(f"<gate-ware-restock> released={released} missing={','.join(sorted(missing))}",
              flush=True)
        return policy._town_producer_entry(
            "_released_restock_store_key",
            lambda: policy._released_restock_store_key(board, (released,)))
    if not waiting and not board.player.recalling:
        dive = town_end_dive._target_dive_key(policy, board, allow_yeek_cave=True)
        if dive is not None:
            # The wait the question above installed is not begun: the character leaves.
            policy._town_restock_waiting_for = ()
            policy._town_restock_wait_until = None
            return dive
    wait = policy._town_restock_wait_key(board)
    if wait is not None:
        print(f"<gate-ware-restock> wait until={policy._town_restock_wait_until} "
              f"missing={','.join(sorted(missing))}", flush=True)
    return wait
