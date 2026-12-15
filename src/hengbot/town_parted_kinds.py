"""The kinds this town visit parted with on purpose: not bought back, not picked up again
(MAINTAINABILITY.md 3, review 2026-12-15).

The visit's two sale records are one ledger here:

* the ordinary sale's (policy_shop ``_batch_sell_key``: ``_town_visit_sale_signatures``, the
  (tval, sval) of every confirmed sale);
* the weight relief's (policy_home ``_observe_overweight_surplus_effect``:
  ``_overweight_surplus_ledger["sold"]``, the sale identities).

Both are bounded by the visit: the relief's ledger is emptied when the town is left
(policy_observation ``observe_town_visit_epoch``) and the sale signatures are the town floor's
holds (town_visit ``FloorHolds``).

Readers: the purchase's sell-then-rebuy guard (policy_shop ``_purchase_churn_rejected``) and the
town floor's loot (policy_helpers ``_floor_pile_is_junk``).  The Home take keeps its own refusal of
the relief's sold identity (home_take_admission ``SOLD_THIS_VISIT``): the same admission serves the
takes that carry a stack out to sell or drop it (item_fate's sweeps, sellable_artifacts), which a
kind-wide refusal would stop.

Why: the relief's sale reached the purchases only for the launcher's rounds
(``_ammo_procurement_target``) and the floor only for them (n1-a life-547 2026-12-15 05:25, the
bolt fired in town picked up again, town:blocked:overweight-surplus-rebuy-loop); any other kind it
sold could be bought or picked up again, and the ordinary sale never reached the floor.

Required beats the ledger (``parted_kind_required``): the kit needed now is bought back whatever the
visit sold, the mining kit while a set is open or about to open (spare_gear ``mining_kit_piece``)
and the Identify staff with more charges than the one sold (policy_shop
``_identify_staff_swap_purchase``, user 2026-10-03).
"""
from __future__ import annotations

from typing import Any

from hengbot import spare_gear
from hengbot.model import StoreItem


def parted_kinds_this_visit(policy: Any) -> frozenset[tuple[int, int]]:
    """The (tval, sval) of every kind this visit's ordinary sale or weight relief sold."""
    kinds = {(int(tval), int(sval))
             for tval, sval in getattr(policy, "_town_visit_sale_signatures", None) or ()}
    ledger = getattr(policy, "_overweight_surplus_ledger", None) or {}
    kinds.update((int(identity[1]), int(identity[2])) for identity in ledger.get("sold", ()))
    return frozenset(kinds)


def parted_kind_required(policy: Any, snapshot: Any, item: Any) -> bool:
    """Whether the kit needed now asks for ``item`` whatever the visit sold.

    ``snapshot`` None (a caller with no board) reads only the open mining set."""
    if policy._identify_staff_swap_purchase(item):
        return True
    if snapshot is None:
        return bool((item.is_digging_tool or item.is_treasure_detection_scroll)
                    and policy._fundraising_mode in spare_gear.MINING_MODES)
    return spare_gear.mining_kit_piece(policy, snapshot, item)


def parted_kind_refused(policy: Any, snapshot: Any, item: Any) -> bool:
    """Whether ``item``'s kind was sold this visit and no required kit asks for it again."""
    return ((item.tval, item.sval) in parted_kinds_this_visit(policy)
            and not parted_kind_required(policy, snapshot, item))


def parted_floor_pile(policy: Any, snapshot: Any, grid: Any) -> bool:
    """Whether the town pile ``grid`` holds only kinds this visit sold (not loot).

    The board shows only a pile's tvals, so a tval stands for every kind of it the visit sold; a
    tval of which the required kit asks for a sold kind is loot again."""
    if not snapshot.in_town or not grid.object_tvals:
        return False
    kinds = parted_kinds_this_visit(policy)
    for tval in set(grid.object_tvals):
        sold = [StoreItem(letter="", name="", count=1, tval=tval, sval=sval, price=0)
                for kind_tval, sval in kinds if kind_tval == tval]
        if not sold or any(parted_kind_required(policy, snapshot, probe) for probe in sold):
            return False
    return True
