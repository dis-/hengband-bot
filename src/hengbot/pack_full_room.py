"""A town visit whose pack is in the dive-ending shape does not depart in it unchanged.

n1-a life-550 2026-12-22 07:49-07:56 and 08:53-09:01 (Amberite Chaos-Warrior Lv50, Home 240 of
240): every town visit departed with one or two free slots of 23, and the dives ended within
seconds ("pack-full" with 0 free, or ``identify:pack-pressure`` after one unidentified ring).
The carried stacks no reservation keeps were two Identify staffs (with 16 *Identify* scrolls
carried) and, at 07:55, two Amulets of Resistance and a Blue Dragon Scale Mail waiting for the
full Home; the organization pass sold none (town_pack_headroom ``preservable`` takes whole
surplus consumables only, and the owner's ranking keeps the gear for the Home).

The rule (coordinator 2026-12-22, game-rule decision):
- The shape is read from the board, so a restarted process reads it too: in town with at most
  ``SAME_SHAPE_FREE`` free pack slots (``armed``).
- In that shape the town organization pass (policy_town ``_find_town_organization_surplus``,
  its one owner) sells the
  lowest-valued carried stack no reservation keeps, one at a time, up to ``SALES_PER_VISIT`` a
  visit, at a store of this town that buys it.  Nothing is destroyed.
- While the Home is full, a carried stack that only waits for a Home deposit is sold even when
  the owner's ranking keeps it (``sells_despite_ranking``): the Home cannot take it, and carrying
  it costs every dive (policy_town ``_town_organization_sale_store`` asks here).
- An Identify staff stays while it is the only identification means carried: it goes only
  when a *Identify* scroll stack is carried (``identify_staff_kept``).
- With nothing to sell, the visit departs as before (owner rule: no town stalls).
"""
from __future__ import annotations

from typing import Any

# (town visit epoch, signatures of the stacks this rule chose this visit).
VISIT_SALES = "_pack_full_room_visit_sales"
# Stacks this rule sells per town visit.
SALES_PER_VISIT = 3
# The dive-ending shape: at most this many free pack slots in town (n1-a 550 departed with 1 or 2
# and every dive since 07:49 ended within a minute).
SAME_SHAPE_FREE = 2
# True while ``sells_despite_ranking`` asks the Home's deposit rule (re-entry guard, one decision).
_ASKING = "_pack_full_room_asking"


def armed(policy: Any, snapshot: Any) -> bool:
    """The pack is in the dive-ending shape on this town board (no remembered state)."""
    from hengbot.town_pack_budget import free_slots
    return bool(getattr(snapshot, "in_town", False)) and free_slots(snapshot) <= SAME_SHAPE_FREE


def _chosen(policy: Any) -> frozenset:
    record = getattr(policy, VISIT_SALES, None)
    epoch = getattr(policy, "_town_visit_epoch", None)
    return record[1] if isinstance(record, tuple) and record[0] == epoch else frozenset()


def _unreserved(policy: Any, snapshot: Any, item: Any) -> bool:
    return (item.known and not item.is_cursed and not item.is_bounty
            and policy._retention_reservation(snapshot, item) == 0
            and not policy._home_full_equipment_reserved(snapshot, item)
            and not policy._identification_flow_owns(item))


def sells_despite_ranking(policy: Any, snapshot: Any, item: Any) -> bool:
    """A carried stack that only waits for a deposit into the full Home, in the shape."""
    # An artifact is not sold by this rule: it cannot be found again (coordinator 2026-12-22).
    # ``_home_deposit_candidate`` asks the sale store again (item_fate ``sold_not_shelved`` ->
    # policy_town ``_town_organization_sale_store`` -> here): the inner question is answered by the
    # ranking alone, so the outer one ends (n1-a life-550 2026-12-22 11:26, RecursionError).
    if getattr(policy, _ASKING, False):
        return False
    if not (armed(policy, snapshot) and policy._home_is_full(snapshot)
            and not item.is_artifact
            and any(other is item for other in snapshot.inventory)
            and _unreserved(policy, snapshot, item)):
        return False
    setattr(policy, _ASKING, True)
    try:
        return bool(policy._home_deposit_candidate(item, snapshot))
    finally:
        setattr(policy, _ASKING, False)


def identify_staff_kept(policy: Any, snapshot: Any, item: Any) -> bool:
    """An Identify staff stays unless a *Identify* scroll stack is carried."""
    from hengbot import home_identify_backlog
    from hengbot.model import SV_STAFF_IDENTIFY, TVAL_STAFF
    if item.tval != TVAL_STAFF or item.sval != SV_STAFF_IDENTIFY:
        return False
    return not any(home_identify_backlog.is_star_identify(other) for other in snapshot.inventory)


def candidates(policy: Any, snapshot: Any) -> list:
    """The carried stacks no reservation keeps that a store of this town buys, the lowest sale
    value first."""
    from hengbot import item_fate
    from hengbot.model import SV_STAFF_IDENTIFY, TVAL_STAFF
    wares = []
    for item in snapshot.inventory:
        if not _unreserved(policy, snapshot, item) or identify_staff_kept(policy, snapshot, item):
            continue
        staff = item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
        if not staff and not policy._carried_disposal_preserves_departure(snapshot, item, item.count):
            continue
        if policy._town_organization_sale_store(snapshot, item) is None:
            continue
        wares.append(item)
    return sorted(wares, key=lambda item: (item_fate.sale_value(policy, item), item.slot))


def sale(policy: Any, snapshot: Any) -> Any | None:
    """The organization pass's sale for the shape (policy_town
    ``_find_town_organization_surplus``), or None."""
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
    inventory pass for the shape (town_terminal ``waived_departure_key``)."""
    if board.store is not None or board.player.recalling:
        return None
    item = sale(policy, board)
    if item is None:
        return None
    store = policy._town_organization_sale_store(board, item)
    if store is None:
        return None
    # The store may have been visited this town visit: this sale is new work there.  Inside, the
    # organization's sale (policy_town ``_find_town_organization_surplus``) sells the stack.
    policy._rearm_town_store_for_new_work(store)
    step = policy._shopping_approach_step(board, store, requester="shop-sell")
    if step is None:
        return None
    key = policy._shopping_approach_key(board, step, "shop:travel")
    if key is not None:
        policy.last_reason = "town:pack-full-room:travel-sell"
        print(f"<pack-full-room> sale-walk store={store}", flush=True)
    return key
