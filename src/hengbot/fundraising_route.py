"""The one gate every fundraising need passes: the dive or the 1F mining set.

Owner 2026-11-25, the answer to 「決戦以外の資金集めでも、深いキャラは1F採掘をやめて潜って稼ぎますか？」
(verbatim): 「帰還の深さ50F以上なら潜る」.  A character whose recall depth (the deepest saved recall
depth of its dungeons, ``recall_depth``) is ``DIVE_RECALL_DEPTH`` or deeper never opens the Yeek
cave 1F mining set for the gold: the owner that needed it yields the town's departure to the
ordinary one (the destination chooser's own pick), which dives, loots, comes back by the ordinary
return rules and sells; the owner asks again on the next town board and goes on once the gold is
there.  A shallower character mines as before.  The precedent was the finale's Black Market
gold (owner 2026-11-25 「1F採掘は明らかに効率が悪いので適当なダンジョンに潜って稼いでくれ」,
finale_bm_tour ``dive_target``); with Angband's recall refused for its 96F+ depth the finale's dive
is the deepest other dungeon (owner 2026-11-25, finale_bm_tour ``settle_dive``, policy_town).

``open_set`` is the only opening of a mining set (fundraising mode ``"prepare"`` from no set):
``morivant_tower.start_fundraising_run``, ``FundraisingMixin._open_one_mining_run`` and every
policy owner that opened one inline call it with their cause.  ``scripts/fundraising_route_lint.py``
fails on any other writer of ``"prepare"`` except the named in-run transitions of an open set.

The causes are of two kinds:

- ``DIVE_CAUSES``: gold for an errand while the ordinary departure itself is ready (the finale's
  Black Markets, the Magic-Eater's staffs and the Tower's recharge, the Q2 Tower recharge and
  Telmora fare, the Zul trip, the plain poverty of a town board).  These dive from 50F.
- ``DEPARTURE_CAUSES``: what the ordinary departure itself lacks (no Word of Recall to buy, a
  required supply no shop sells or the gold cannot pay, no safe recall landing, the
  rumor that names the destination, the town end's unmet conditions, an identification the
  equipment gate waits on).  They keep the mining set only while gold is what is short
  (``town_end_dive.gold_short``: under the fundraising's own start, or the purse refuses a seen
  shelf row of a short supply; the departure's shortage only until the purse pays it,
  ``departure_paid``).

The one rule (coordinator 2026-12-19, owner 2026-11-25 「帰還の深さ50F以上は決戦以外の資金集めも
潜る（1F採掘しない）」 and 2026-11-30 「採掘が使えなければ出発（止まらない）」): a character whose
recall depth is 50F or deeper never goes to the 1F mining unless gold is short.  A stock-out
(the Identify staff, Word of Recall, a supply), a refused landing or the town end's own cycle is
no gold a 1F run earns; the time a 1F run passes for a restock passes on a dive as well.  Every
exit that would open a set for such a cause asks ``dives`` here (``open_set``, and the town end's
``mining_startable``, town_terminal ``gather_town_end``), and the town's departure goes to the
destination chooser instead.  n1-a life-550 2026-12-18: three town stops in one day (11:10,
13:11, 15:23) after a 1F set opened through three different exits (the town end's adoption, the
no-safe-destination fundraising, the Identify staff stock-out) with 130,000-211,000 gold and a
recall depth of 90F.
"""
from __future__ import annotations

from typing import Any

from hengbot import unwieldable_digger

# Owner 2026-11-25 「帰還の深さ50F以上なら潜る」.
DIVE_RECALL_DEPTH = 50

# Errands: the departure is ready, the gold is the errand's.
FINALE_BM = "finale-black-market"
ME_STAFF = "me-staff-sequence"
Q2_TOWER = "q2-tower-recharge"
Q2_TRAVEL = "q2-travel"
ZUL_TRIP = "zul-trip"
POVERTY = "poverty"
DIVE_CAUSES = frozenset({FINALE_BM, ME_STAFF, Q2_TOWER, Q2_TRAVEL, ZUL_TRIP, POVERTY})

# The departure's own lack: no dive can leave town.
RECALL_STOCKOUT = "recall-stockout"
IDENTIFY_STAFF_STOCKOUT = "identify-staff-stockout"
DEPARTURE_SHORTAGE = "departure-shortage"
NO_SAFE_DESTINATION = "no-safe-destination"
IDENTIFICATION_RETRY = "identification-retry"
CROSS_TOWN_FUNDS = "cross-town-funds"
RUMOR_FUNDS = "rumor-funds"
SUPPLY_STOCKOUT = "supply-stockout"
TOWN_END_CYCLE = "town-end-cycle"
RESUME = "resume"  # a restarted process re-reading an open set from its board
DEPARTURE_CAUSES = frozenset({
    RECALL_STOCKOUT, IDENTIFY_STAFF_STOCKOUT, DEPARTURE_SHORTAGE,
    NO_SAFE_DESTINATION, IDENTIFICATION_RETRY, CROSS_TOWN_FUNDS, RUMOR_FUNDS, SUPPLY_STOCKOUT,
    TOWN_END_CYCLE, RESUME,
})
CAUSES = DIVE_CAUSES | DEPARTURE_CAUSES


def recall_depth(snapshot: Any) -> int:
    """The character's recall depth: the deepest saved recall depth of its dungeons (the board's
    own recall depth when the table is missing)."""
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    deepest = 0
    for value in depths.values():
        try:
            deepest = max(deepest, int(value or 0))
        except (TypeError, ValueError):
            continue
    if deepest:
        return deepest
    try:
        return int(getattr(snapshot, "recall_depth", 0) or 0)
    except (TypeError, ValueError):
        return 0


# The causes whose set passes the game time a Word of Recall restock needs (the Temple and the
# Alchemist restock with time, store_regular_sale_table): the recall and supply stock-outs and the
# town end's own cycle.  While the dive cannot leave (``dive_can_leave``) they keep the set: a
# recall dive is impossible without the scroll (coordinator 2026-12-19; owner 2026-11-30
# 「採掘をもう1回許す・足りなければ出発（止まらない）」).
TIME_PASS_CAUSES = frozenset({RECALL_STOCKOUT, SUPPLY_STOCKOUT, TOWN_END_CYCLE})


def dive_can_leave(policy: Any, snapshot: Any) -> bool:
    """The ordinary departure's dive can leave town by recall: the carried Word of Recall reaches
    the dive's own line (policy ``_recall_adequate``: the dungeon's recall-shortage return line
    plus the read out, the line the town end's TOP_UP waiver departs at).  Below it the dive reads
    one scroll and comes straight home (n1-a life-550 2026-12-18 15:23: 3 scrolls, line 4)."""
    return bool(policy._recall_adequate(snapshot))


def departure_paid(policy: Any, snapshot: Any, *, supplier_fare: bool = False) -> bool:
    """The purse above the fare home pays everything the ordinary departure still lacks (policy_shop
    ``_required_departure_supply_reserve``, the one cost of the unmet supplies, read outside the
    set): no 1F gold is needed to leave.  False while a price is unknown.

    The full shortage, not the dive's own lines: n1-b life-476 2026-12-31 08:25-08:31 left with its
    Word of Recall near the line, landed on Angband 95F seven times for some 30 seconds each, spent
    the scrolls and had 956 gold left.

    ``supplier_fare``: with the fares to another town too, where this town's shops are known not to
    complete a supply (policy_shop ``_departure_supplier_fare``): the Home's sale goes on until the
    trip is paid (home_cash_sale ``wares``)."""
    from hengbot.item_reservation import purse_pays
    with policy._outside_fundraising():
        cost = policy._required_departure_supply_reserve(snapshot, quest_carry=False)
        fare = policy._departure_supplier_fare(snapshot) if supplier_fare else 0
    return cost is not None and purse_pays(policy, snapshot, cost, keep=fare)


def dives(policy: Any, snapshot: Any, cause: str) -> bool:
    """``cause`` is answered by the ordinary departure's dive, never the 1F mining set (the one
    rule, module docstring): the recall depth is ``DIVE_RECALL_DEPTH`` or deeper, and the cause is
    an errand's gold, or gold is not short and the dive can leave (``dive_can_leave``; a
    ``TIME_PASS_CAUSES`` set is kept while it cannot).  The departure's own shortage
    (``DEPARTURE_SHORTAGE``) lacks no gold either once the purse pays it (``departure_paid``),
    under the fundraising's start as well.  At any recall depth the plain poverty
    whose digger cannot be had dives too, once its dive can leave (toolless_set).  A restarted process's open set
    (``RESUME``) and a call with no board (nothing to read the purse on) keep the set."""
    if cause not in CAUSES:
        raise ValueError(f"unknown fundraising cause: {cause}")
    if snapshot is None or cause == RESUME:
        return False
    if cause == POVERTY and dive_can_leave(policy, snapshot):
        from hengbot import toolless_set  # toolless_set reads this module's causes
        if toolless_set.toolless(policy, snapshot):
            return True
    if recall_depth(snapshot) < DIVE_RECALL_DEPTH:
        return False
    if cause in DIVE_CAUSES:
        return True
    from hengbot import town_end_dive  # town_end_dive reads the town's ledger
    if town_end_dive.gold_short(policy, snapshot):
        return cause == DEPARTURE_SHORTAGE and departure_paid(policy, snapshot)
    return cause not in TIME_PASS_CAUSES or dive_can_leave(policy, snapshot)


def open_set(policy: Any, snapshot: Any, cause: str) -> bool:
    """Open the mining set (fundraising mode ``"prepare"``) unless ``cause`` dives.

    False: nothing changed, the caller yields its board to the ordinary departure.  Also False
    while the stay's mining runs could not wield their digger (unwieldable_digger ``refuses``):
    the set would send one more run down to leave its floor undug."""
    if dives(policy, snapshot, cause):
        return False
    if unwieldable_digger.refuses(policy):
        print(f"<mining-set-refused> cause={cause} {unwieldable_digger.REFUSED_REASON}", flush=True)
        return False
    policy._fundraising_mode = "prepare"
    policy._fundraising_cause = cause
    return True
