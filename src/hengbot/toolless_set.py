"""A poverty mining set whose digging tool cannot be had ends: the Home's wares, then a dive.

Coordinator 2026-12-26 (owner 2026-12-21 「自宅に換金アイテムが大量にあるのだから換金すればよい
だろう」, 2026-11-30 「採掘が使えなければ出発（止まらない）」): a fundraising trip is started only in
a mode whose tool is in the pack.  With no digger carried, none the visit's composer takes from the
Home and none it buys from the General Store's seen shelf (``toolless``), the Home's cash wares are
sold first (home_cash_sale ``pending``) and after them the gold is raised by the ordinary dive,
when its recall can leave (fundraising_route ``dive_can_leave``).  Only a character whose dive
cannot leave keeps the scavenge of the Yeek cave's first floor (owner 2026-10-23, policy_fundraising
``_diggerless_scavenge_allowed``).

``settle`` ends the set already open; fundraising_route ``dives`` (POVERTY) and the cash sale's
``pending`` (policy ``_start_fundraising``) refuse to open it again on the same answers, so the
set cannot alternate between open and closed.  A set opened for another cause (a stock-out, a
refused landing, the town end's cycle) is not a gold errand's and stays.  The Home's sale comes
first whether or not a digger can be had, and for the departure's own shortage too (owner
2026-12-21): n1-b life-476 2026-12-30 21:00-22:29 scavenged 1F 24 times in a ``departure-shortage``
set for some 134 gold a trip.

n1-b life-472 2026-12-26 17:47-18:34: 1,161 gold, two diggers and some 30,000 gold of rings at
Home, 4 free slots.  The town scavenged 1F without a digger, 1F sent it back, 17 times.
"""
from __future__ import annotations

from typing import Any

from hengbot import fundraising_route, home_cash_sale, town_end_mining
from hengbot.policy_constants import STORE_GENERAL

# The causes of a set opened for the plain gold: unrecorded (a set older than the record) and a
# restarted process's own read of an open set ask the question again as poverty.
GOLD_CAUSES = frozenset({None, fundraising_route.POVERTY, fundraising_route.RESUME})
# The causes whose open set yields to the Home's cash wares: policy ``_start_fundraising``, their
# opening, waits on the same sale (home_cash_sale ``pending``), so a set closed here is not reopened
# while a ware is left.  The departure's shortage dives for nothing while gold is short
# (fundraising_route ``dives``), so only the sale ends its set.
SALE_CAUSES = GOLD_CAUSES | {fundraising_route.DEPARTURE_SHORTAGE}


def toolless(policy: Any, snapshot: Any) -> bool:
    """No digger is carried and this town visit can have none: the Home's census is current and
    holds none the composer takes, the General Store's page is known and sells none it composes."""
    if (snapshot is None or not snapshot.in_town or not policy._home_knowledge_current
            or policy._has_digging_tool(snapshot)
            or policy._has_withdrawable_digging_tool(snapshot)):
        return False
    page = (policy._current_town_supplier_page(snapshot, STORE_GENERAL)
            or policy._general_shelf_evidence_page(snapshot))
    return page is not None and not any(
        item.is_digging_tool and policy._shelf_row_composable(snapshot, item)
        for item in page.items)


def _gold_errand(policy: Any, causes: frozenset = GOLD_CAUSES) -> bool:
    """The open set is the plain poverty's (or one of ``causes``): no stock-out, landing or town-end
    plan owns it."""
    return bool(getattr(policy, "_fundraising_cause", None) in causes
                and not policy._identify_staff_mining_plan
                and not policy._recall_stockout_mining_plan
                and getattr(policy, "_supply_stockout_gold_target", None) is None
                and not getattr(policy, "_no_safe_destination_set", False)
                and not town_end_mining.outstanding(policy))


def settle(policy: Any, snapshot: Any) -> bool:
    """End the open gold set the Home's cash wares answer, or the poverty set no tool can be had for
    (True when it ended)."""
    if (policy._fundraising_mode not in home_cash_sale.MINING_MODES
            or snapshot.store is not None
            or policy._home_atomic_withdraw_pending is not None
            or policy._home_atomic_deposit_pending is not None
            or not _gold_errand(policy, SALE_CAUSES)):
        return False
    with policy._outside_fundraising():
        sells = home_cash_sale.pending(policy, snapshot)
    if not sells and not (_gold_errand(policy) and toolless(policy, snapshot)
                          and fundraising_route.dive_can_leave(policy, snapshot)):
        return False
    print(f"<mining-set-closed> toolless next={'home-sale' if sells else 'dive'} "
          f"gold={snapshot.player.gold} turn={snapshot.turn}", flush=True)
    policy._end_mining_set()
    return True
