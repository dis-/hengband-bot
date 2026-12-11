"""The free-strategy slots sell the carried artifacts no depth band selects while the full Home
refuses the room a town visit needs (coordinator 2026-12-12, under the owner's 2026-11-26 grant of
a free strategy to n1-a and n1-b).

The owner's 2026-11-20 rule sells only the named artifacts (sellable_artifacts); every other
artifact is kept, at Home or carried.  n1-a life-546 2026-12-12 02:40 (Amberite Rogue Lv50): the
pack held 23 of 23 stacks at 258.2 lb of a 185.0 lb limit, the Home 240 of 240, and seven carried
artifacts (105.5 lb) that no band wears; the mandatory Rations and Teleport scrolls were refused by
the load and the visit stopped town:blocked:supply-load-retained:food_ready.  The day before, the
same full Home and full pack refused the net-zero exchange that wears the Angband gate's telepathy
(town:blocked:angband-exchange-pack-retained).

The rule, gated by the instance profile (strategy_profile ``sell_surplus_artifacts``, default off,
so every other slot keeps the 11-20 rule):

* the trigger: the Home is full for the equipment plans (policy_home ``_equipment_home_full``) and
  the visit needs pack slots or weight it cannot otherwise make: the two named stops above
  (policy_equipment ``_angband_exchange_departure_key``, town_terminal ``supply_load_retained``)
  ask ``relief_key`` before they stop;
* the wares (``candidates``): carried, known artifacts whose fate is Home (item_fate ``HOME``),
  that no depth band selects (item_need ``keep_reason`` is None: not worn, not the visit's target
  loadout, not the only owned source of a depth-table ability, not closing the unmet depth row, not
  a melee-finale piece, not the transaction's), that a store buys (a price above 0,
  sellable_artifacts ``unsellable``);
* the order: the lowest sale value first, one at a time: each sale is released alone
  (``released``) and the stop asks again on the board after it, so only as many go as the need
  takes.  The Staff of *Destruction*, the Restore Mana and the character's realm books are no
  artifacts, so none of them is ever a ware;
* with no ware the named stops stay.

A released ware reads as one of the owner's named artifacts (sellable_artifacts ``listed``): its
fate is ``SELL`` and the ordinary sale route (town_pack_headroom ``_relief_route``: the walk, then
the in-store sale) sells it.  The release lasts the visit; ``key`` continues the walk on every
board outside a store (policy ``choose_key``'s town relief); on the shop page the released ware's
fate is ``SELL`` and the page's own sale composer sells it.
"""
from __future__ import annotations

import json
from typing import Any

# The policy attribute of the release: (town visit epoch, item signature, store type, cause).
STATE = "_surplus_artifact_release"
# policy._shop_selector_diagnostics key of the last release's record (that decision's telemetry).
RECORD = "surplus_artifact_sale"
# The policy attribute of this visit's release records: (town visit epoch, [record, ...]).
SALES = "_surplus_artifact_releases"


def releases(policy: Any) -> list:
    """This town visit's release records, the oldest first."""
    sales = getattr(policy, SALES, None)
    if sales is None or sales[0] != policy._town_visit_epoch:
        return []
    return list(sales[1])


def enabled(policy: Any) -> bool:
    """The instance profile turns the rule on (strategy_profile ``sell_surplus_artifacts``)."""
    return bool(getattr(getattr(policy, "_instance_profile", None), "sell_surplus_artifacts", False))


def _state(policy: Any) -> tuple | None:
    state = getattr(policy, STATE, None)
    if state is None or state[0] != policy._town_visit_epoch:
        return None
    return state


def released(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` is the ware this visit's release sells (read by sellable_artifacts ``listed``)."""
    if not getattr(item, "is_artifact", False) or not enabled(policy):
        return False
    state = _state(policy)
    return state is not None and state[1] == policy._item_signature(item)


def candidates(policy: Any, snapshot: Any) -> list:
    """The carried artifacts the rule may sell on ``snapshot``, the lowest sale value first."""
    from hengbot import item_fate, item_need, sellable_artifacts
    if (not enabled(policy) or snapshot is None or not getattr(snapshot, "in_town", False)
            or not policy._equipment_home_full(snapshot)):
        return []
    wares = []
    for item in snapshot.inventory:
        if not (item.is_artifact and item.is_equipment and item.known and item.count > 0):
            continue
        if item_need.keep_reason(policy, snapshot, item) is not None:
            continue   # a depth band's selected set (the target loadout and the depth rows)
        if sellable_artifacts.unsellable(policy, item):
            continue
        if (not released(policy, snapshot, item)
                and item_fate.fate(policy, snapshot, item, item_fate.PACK) != item_fate.HOME):
            continue
        wares.append(item)
    return sorted(wares, key=lambda item: (item_fate.sale_value(policy, item), item.slot))


def _pending(policy: Any, snapshot: Any) -> Any:
    state = _state(policy)
    if state is None:
        return None
    return next((item for item in snapshot.inventory
                 if item.is_artifact and policy._item_signature(item) == state[1]), None)


def key(policy: Any, snapshot: Any) -> str | None:
    """The released ware's next sale step, or None (no release, or the ware is gone)."""
    from hengbot import town_pack_headroom
    if not enabled(policy) or not getattr(snapshot, "in_town", False):
        return None
    item = _pending(policy, snapshot)
    if item is None:
        if _state(policy) is not None:
            # The sale is observed (the ware left the pack): it was the purchases' unit of work
            # (the room or load they were refused for), so the buy stage's deadline count starts
            # again, as the Home cap tidy's (town_visit_plan ``restart_stages``).
            from hengbot.town_visit_plan import restart_stages
            restart_stages(policy, ("buy", "sell"))
        setattr(policy, STATE, None)
        return None
    store = policy._town_organization_sale_store(snapshot, item)
    if store is None:
        return None
    return town_pack_headroom._relief_route(policy, snapshot, store, item)


def relief_key(policy: Any, snapshot: Any, cause: str) -> str | None:
    """Release the lowest-valued ware and return its sale step; None leaves the caller's stop."""
    if snapshot.store is not None:
        return None
    pending = key(policy, snapshot)
    if pending is not None:
        return pending
    for item in candidates(policy, snapshot):
        setattr(policy, STATE, (policy._town_visit_epoch, policy._item_signature(item), cause))
        step = key(policy, snapshot)
        if step is None:
            setattr(policy, STATE, None)
            continue
        from hengbot import item_fate
        record = {"cause": cause, "slot": item.slot, "name": item.name, "weight": item.weight,
                  "value": item_fate.sale_value(policy, item),
                  "store": policy._town_organization_sale_store(snapshot, item),
                  "pack": len(snapshot.inventory),
                  "load": policy._inventory_weight(snapshot),
                  "limit": policy._inventory_weight_limit(snapshot)}
        policy._shop_selector_diagnostics[RECORD] = record
        setattr(policy, SALES, (policy._town_visit_epoch, [*releases(policy), record]))
        print("<surplus-artifact-sale> " + json.dumps(record, ensure_ascii=False), flush=True)
        return step
    return None
