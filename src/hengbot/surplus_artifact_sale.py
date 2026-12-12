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
* the wares (``candidates``, ``surplus``): carried, known artifacts (their fate is then ``SELL``,
  without the rule Home) that no depth band selects (item_need ``keep_reason`` is None: not worn, not the visit's target
  loadout, not the only owned source of a depth-table ability, not closing the unmet depth row, not
  a melee-finale piece, not the transaction's), that a store buys (a price above 0,
  sellable_artifacts ``unsellable``);
* the order: the lowest sale value first, one at a time: each sale is released alone
  (``released``) and the stop asks again on the board after it, so only as many go as the need
  takes.  The Staff of *Destruction*, the Restore Mana and the character's realm books are no
  artifacts, so none of them is ever a ware;
* with no ware the named stops stay.

Widened the same day (coordinator 2026-12-12 follow-up): with the Home full, every town visit
sells every carried ware of the rule (``surplus``: no band selects it and a store buys it), the
lowest valued first, at the visit's ordinary sell stage (policy_town
``_find_town_organization_surplus`` asks ``organization_ware`` first); a newly picked-up artifact
follows on the next visit.  n1-a life-546 2026-12-12 11:34-12:27: about 17 round trips to the
Mountain 45F, each return by pack-full after 1-3 pickups, each departure at 21-22 of 23 stacks
with three such artifacts (51.5 lb) carried and never sold.  The named stops' ``relief_key``
stays: on a board where the ordinary sale has not answered yet, it releases the next ware.

Widened to non-artifacts at the named stops only (coordinator 2026-12-13): when no artifact ware
is left, ``relief_key`` releases a carried non-artifact whose fate is the Home (``home_ware``: no
band selects it, a store pays for it; never the Staff of *Destruction*, the Restore Mana, the own
realm books, the owner's kept-at-Home consumables, a named keep), the lowest valued first, one at
a time, so only as many go as the stop's need takes.  A released Home ware's fate is ``SELL``
(item_fate ``fate``) and its ranked-gear sale is allowed (``ranked_gear_saleable``).  n1-a
life-546 2026-12-13 01:04: town:blocked:angband-exchange-pack-retained with the pack 22/23 and
three Home-fate armour pieces carried (tests/test_n1a_546_exchange_room_sale_1213_recorded.py).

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
    """``item`` is the ware this visit's release sells (read by sellable_artifacts ``listed`` for
    an artifact, item_fate ``fate`` and ``ranked_gear_saleable`` for a Home ware)."""
    if not enabled(policy):
        return False
    state = _state(policy)
    return state is not None and state[1] == policy._item_signature(item)


def surplus(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` is a carried ware of the rule on this town board (read by sellable_artifacts
    ``listed``, so its fate is ``SELL`` and the visit's ordinary sale sells it on every visit,
    coordinator 2026-12-12 follow-up): a known artifact in the pack, the Home full for deposits,
    no band selects it (item_need ``keep_reason`` None) and a store buys it.  A Home stack is
    never one (only the carried pieces are sold)."""
    if (not enabled(policy) or snapshot is None or not getattr(snapshot, "in_town", False)
            or not (getattr(item, "is_artifact", False) and item.is_equipment and item.known
                    and item.count > 0)):
        return False
    signature = policy._item_signature(item)
    if not any(policy._item_signature(carried) == signature for carried in snapshot.inventory):
        return False
    from hengbot import item_need, sellable_artifacts
    return bool(policy._equipment_home_full(snapshot)
                and item_need.keep_reason(policy, snapshot, item) is None
                and not sellable_artifacts.unsellable(policy, item))


def candidates(policy: Any, snapshot: Any) -> list:
    """The carried artifacts the rule may sell on ``snapshot``, the lowest sale value first."""
    from hengbot import item_fate
    wares = [item for item in snapshot.inventory if surplus(policy, snapshot, item)] if (
        snapshot is not None) else []
    return sorted(wares, key=lambda item: (item_fate.sale_value(policy, item), item.slot))


def home_ware(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` is a carried non-artifact the named stops' release may sell (coordinator
    2026-12-13, the 12-12 rule's conditions): its fate is the Home (item_fate ``HOME``), no depth
    band selects it (item_need ``keep_reason`` None), a store pays for it, and it is none of the
    never-sold: the Staff of *Destruction*, the Restore Mana, the character's own realm books, the
    owner's kept-at-Home consumables (consumable_policy ``shelved_at_home``), a named keep, or a
    piece whose inscription or class rule refuses the sale (never_dispose ``sink_refused``)."""
    if (not enabled(policy) or snapshot is None or not getattr(snapshot, "in_town", False)
            or getattr(item, "is_artifact", False) or not item.known
            or not getattr(item, "aware", True) or item.count <= 0 or item.is_bounty):
        return False
    from hengbot import consumable_policy, item_fate, item_need, never_dispose, realm_spell_book
    from hengbot.model import (SV_POTION_RESTORE_MANA, SV_STAFF_DESTRUCTION, TVAL_POTION,
                               TVAL_STAFF)
    if ((item.tval, item.sval) in ((TVAL_STAFF, SV_STAFF_DESTRUCTION),
                                   (TVAL_POTION, SV_POTION_RESTORE_MANA))
            or realm_spell_book.own_book(policy, snapshot, item)
            or consumable_policy.shelved_at_home(item)
            or never_dispose.sink_refused(snapshot, item, "sell")
            or policy._home_disposal.decision(policy._item_signature(item)) == "keep"):
        return False
    signature = policy._item_signature(item)
    if not any(policy._item_signature(carried) == signature for carried in snapshot.inventory):
        return False
    return bool(policy._equipment_home_full(snapshot)
                and item_fate.sale_value(policy, item) > 0
                and item_need.keep_reason(policy, snapshot, item) is None
                and item_fate.fate(policy, snapshot, item, item_fate.PACK) == item_fate.HOME)


def relief_candidates(policy: Any, snapshot: Any) -> list:
    """The named stops' wares: the surplus artifacts (``candidates``, the every-visit sale's own
    wares) first, then the Home wares (``home_ware``), each the lowest sale value first."""
    from hengbot import item_fate
    homes = [item for item in snapshot.inventory if home_ware(policy, snapshot, item)] if (
        snapshot is not None) else []
    return [*candidates(policy, snapshot),
            *sorted(homes, key=lambda item: (item_fate.sale_value(policy, item), item.slot))]


def organization_ware(policy: Any, snapshot: Any) -> Any:
    """The visit's ordinary sale's next ware of the rule (policy_town
    ``_find_town_organization_surplus``): the lowest valued candidate that a reachable store
    buys and no other owner holds, or None.

    The ordinary finder answers one ware, the first sold stack in pack order; a parked Home
    deposit ahead of the artifacts (held by its ``home-full-retry`` owner) answered every visit
    and no artifact was offered.  n1-a life-546 2026-12-12 12:25 (the every-visit fixture): the
    broken sword {room-sale, held} stood before ★アスクレピオスの六尺棒 at the Weaponsmith."""
    if not enabled(policy) or snapshot is None or not getattr(snapshot, "in_town", False):
        return None
    from hengbot.item_reservation import item_available
    for item in candidates(policy, snapshot):
        if (policy._town_organization_sale_store(snapshot, item) is not None
                and item_available(policy, snapshot, item, "shop-sell", "sell")):
            return item
    return None


def _pending(policy: Any, snapshot: Any) -> Any:
    state = _state(policy)
    if state is None:
        return None
    return next((item for item in snapshot.inventory
                 if policy._item_signature(item) == state[1]), None)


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
    for item in relief_candidates(policy, snapshot):
        setattr(policy, STATE, (policy._town_visit_epoch, policy._item_signature(item), cause))
        step = key(policy, snapshot)
        if step is None:
            setattr(policy, STATE, None)
            continue
        from hengbot import item_fate
        record = {"cause": cause, "slot": item.slot, "name": item.name,
                  "artifact": bool(item.is_artifact), "weight": item.weight,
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
