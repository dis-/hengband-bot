"""The town end's dive when only optional equipment work is left and Home cannot serve it.

n1-a life-550 2026-12-18 06:47:49 and 07:40:18 (Amberite Chaos Warrior Lv47, 126,601 gold): Angband's
90F recall was refused for shard resistance, the unsafe-recall fallback found no landing, no town
claim was left, and an armour piece without full identification and the unread Home pieces counted
as outstanding equipment work with Home blocked.  The town stopped on
town:blocked:equipment-work-home-route-exhausted; before that it went to the 1F fundraising three
times in five minutes (06:42-06:47) and came straight back each time.

Coordinator 2026-12-18 (owner 2026-11-02 / 2026-11-30 「出発する、止まらない」, 2026-11-25 「帰還の深さ
50F以上は潜って稼ぐ・1F採掘しない」): the missing ability is found by exploring; a stop or a 1F trip
finds nothing.  So the departure goes to the deepest dungeon the character may enter, picked by
``_pick_alternate_dungeon`` below the refused landing without the fallback depth floor (owner
2026-11-13 「最新到達-20F」), the reading the finale's funds dive uses (``depth_floor=False``).

The pick is held as the target under ``REASON`` until the next town board after the dive
(``settle``): the depth floor (fallback_depth_floor ``settle``) and the Angband hold (angband_hold
``settle``) do not end it on the town boards before the recall is read, or the town would pick it
again on every board.

The town end asks it twice: before its rescues (``town_end_key``) and before it names any stop
with the target's abilities among the stop's leaves (``stop_key``).
"""
from __future__ import annotations

from typing import Any

from hengbot import departure_leaf_classes
from hengbot.policy_constants import FUNDRAISING_START_GOLD, WAIT_KEY

REASON = "town_end_dive"
TOWN_REASON = "town:town-end-dive"
# The yielded board is one per pick: the next board reads the recall to the held dungeon (its
# target is safe), so the wait is bounded for the position loop guard (reasons.BOUNDED_WAITS).
WAITS_PER_PICK = 1


def key(policy: Any, snapshot: Any, refused_id: int, *,
        allow_yeek_cave: bool = False) -> str | None:
    """Hold the deepest enterable dungeon below ``refused_id``'s landing and yield the board, or
    None when none fits (the caller's neighbour decides then)."""
    if getattr(policy, "_alternate_dungeon_reason", None) == REASON:
        # Picked on an earlier board of this visit: the pick skips the alternate it leaves.
        policy._alternate_dungeon = None
    refused_depth, alternate = _pick(policy, snapshot, refused_id, allow_yeek_cave)
    if alternate is None:
        if getattr(policy, "_alternate_dungeon_reason", None) == REASON:
            policy._alternate_dungeon_reason = None
        return None
    from hengbot import dive_floor  # dive_floor reads policy_town's neighbours
    if climb_landing_picked(policy, snapshot, alternate):
        from hengbot import guardian_landing  # import cycle
        guardian_landing.plan(policy, alternate)
    policy._alternate_dungeon = alternate
    policy._alternate_dungeon_reason = REASON
    setattr(policy, dive_floor.STATE, None)
    policy._target_dungeon_id = alternate
    policy._target_dungeon_reason = REASON
    policy._conquest_committed = None
    print(f"<town-end-dive> refused={refused_id}@{refused_depth} dungeon={alternate}", flush=True)
    policy.last_reason = TOWN_REASON
    policy._offer_execution(
        WAIT_KEY, producer="departure", work_id=TOWN_REASON,
        next_step="recall.observe-fallback", expected_effect="safe-destination-selected",
    )
    return WAIT_KEY


def _pick(policy: Any, snapshot: Any, refused_id: int,
          allow_yeek_cave: bool = False) -> tuple[int, int | None]:
    """(``refused_id``'s recall landing, the deepest enterable dungeon below it or None): the
    finale's funds dive reading (``_pick_alternate_dungeon`` without the fallback depth floor).

    The one ranking of the dive's landings (supervisor 2026-12-20, n1a-550-unlock-1220): an
    ordinary landing that can progress, else a pinned guardian floor's climb landing
    (guardian_landing ``climb_landing``, the unlock of last resort: it never competes by depth with
    an ordinary landing), else a conquered dungeon's last floor (``dead_end_landing``: n1-a
    life-550 Lv48 was sent to the conquered Orc cave 23F).  ``allow_yeek_cave``: the reserved Yeek
    cave is a candidate under the same checks (gate_ware_wait ``town_end_key``, before it waits)."""
    refused_depth = policy._dungeon_entry_depth(snapshot, refused_id, via_recall=True)
    dead_end = None
    for guardian_climb in (False, True):
        excluded: frozenset = frozenset()
        while True:
            alternate = policy._pick_alternate_dungeon(
                snapshot, max_entry_depth=max(1, refused_depth - 1), prefer_deepest=True,
                refused_dungeon=refused_id, depth_floor=False, excluded=excluded,
                guardian_climb=guardian_climb, allow_yeek_cave=allow_yeek_cave)
            if alternate is None or alternate == refused_id or alternate in excluded:
                break
            if not dead_end_landing(policy, snapshot, alternate):
                return refused_depth, alternate
            dead_end = alternate if dead_end is None else dead_end
            excluded = excluded | {alternate}
    return refused_depth, dead_end


def climb_landing_picked(policy: Any, snapshot: Any, dungeon_id: int) -> bool:
    """``dungeon_id``'s recall landing is a pinned guardian floor admitted only to climb at once
    (guardian_landing ``climb_landing``): the pick is the last resort's."""
    from hengbot import guardian_landing  # import cycle
    landing = policy._dungeon_entry_depth(snapshot, dungeon_id, via_recall=True)
    return (policy._recall_landing_guardian_blocked(snapshot, dungeon_id, landing)
            and guardian_landing.climb_landing(policy, snapshot, dungeon_id, landing))


def dead_end_landing(policy: Any, snapshot: Any, dungeon_id: int) -> bool:
    """``dungeon_id``'s recall landing is its last floor and the dungeon is conquered: no stair
    down (explored_floor ``no_way_down``) and no guardian, so a dive there gains nothing."""
    from hengbot import explored_floor  # import cycle
    info = policy._dungeon_knowledge.get(dungeon_id)
    if info is None or dungeon_id not in (snapshot.conquered_dungeon_ids or ()):
        return False
    landing = snapshot.dungeon_recall_depths.get(dungeon_id, info.min_depth)
    return explored_floor.no_way_down(policy, dungeon_id, landing)


def held(policy: Any) -> bool:
    """The town end's dive holds the target."""
    return getattr(policy, "_alternate_dungeon_reason", None) == REASON


def settle(policy: Any, snapshot: Any, *, returned: bool) -> bool:
    """The first town board back from a dungeon (``returned``) drops the hold, so the town judges
    the destination again.  True when dropped."""
    if not held(policy) or not snapshot.in_town or not returned:
        return False
    from hengbot import alternate_lease, dive_floor  # import cycle
    policy._alternate_dungeon = None
    policy._alternate_dungeon_reason = None
    alternate_lease.forget(policy)
    setattr(policy, dive_floor.STATE, None)
    return True


# The departure leaves a dive elsewhere answers: the target's abilities at its landing and the
# equipment departure that waits for them.  Neither is bought (n1-a life-550 2026-12-18 09:44:17,
# town:blocked:survival:depth_abilities after a 1F mining set adopted with 100,000 gold).
ABILITY_LEAVES = frozenset({"depth_abilities", "equipment_departure_ready"})


def town_end_key(policy: Any, snapshot: Any, unmet: tuple[str, ...],
                 purchase_gaps: tuple[str, ...]) -> str | None:
    """The town end's leaves are the target's abilities and, beside them, only leaves it may depart
    without: the deepest dungeon the character may enter instead of the 1F mining it would adopt or
    start and the survival stop (coordinator 2026-12-18), else None.

    A leaf beside the abilities must be waivable (departure_leaf_classes ``town_end_waivable``: a
    TOP_UP at or above its line, or OPTIONAL), so a real survival shortage (no Recall scroll, no
    food, no light) keeps the verdict.  A purchase gap among them is no reason to mine unless the
    purse is what refuses it (``purse_short``): a stock-out at every reachable shop with the gold
    far above the price is not fixed by a 1F run.  n1-a life-550 2026-12-18 11:10:57: Word of
    Recall 8 of 11 (adequate), every town out of stock, 130,474 gold, the 1F set adopted and
    town:blocked:survival:depth_abilities.
    """
    if not unmet or "depth_abilities" not in unmet or snapshot.player.recalling:
        return None
    gaps = set(purchase_gaps) & set(unmet)
    if gaps & ABILITY_LEAVES:
        return None
    beside = tuple(leaf for leaf in unmet if leaf not in ABILITY_LEAVES)
    if beside:
        if set(departure_leaf_classes.town_end_waivable(policy, snapshot, beside)) != set(beside):
            return None
    if any(purse_short(policy, snapshot, leaf) for leaf in gaps):
        return None
    return _target_dive_key(policy, snapshot)


def stop_key(policy: Any, snapshot: Any, material: Any, end: Any) -> str | None:
    """The one question before the town end names any stop (town_terminal ``town_end_key``, the
    only writer of ``survival:<leaf>`` and ``unmet:<leaf>``): when the target's abilities are among
    the stop's ``end.conditions`` and every other condition is one the town end departs without,
    the deepest dungeon the character may enter answers instead of the stop.  None when no
    destination is legal, the dive is held already, or a condition is one no departure leaves
    without: the stop stays.

    "Departs without": the target's ability leaves (the dive answers them), the leaves the spent
    mining departs without (``departs_when_spent``: waivable TOP_UP and OPTIONAL, the PROVISIONS),
    and the weight once its relief ladder has settled it (overweight_departure ``ladder``: the
    surplus sale's key, or the give-way, forced when nothing is left to shed, owner 2026-11-27).
    The weight is relieved only when a destination exists, so a stop with no legal destination
    keeps its load.

    n1-a life-550 2026-12-19 18:55:00 (bot-4d5ffe6e4): the spent verdict named depth_abilities
    alone (Identify staff departs when spent, the weight given way earlier).  22:10:42
    (bot-c7136d9ee, 1,800 gold, 2115 of 1550 lb, pack and Home full): the identify-staff
    stock-out opened a 1F set (gold short), the end adopted it and closed it on the next board,
    and the spent verdict named depth_abilities and inventory_weight_ready: the weight's relief
    never ran (``blocked_relief`` runs for a stop named on the weight) and the stop was
    town:blocked:survival:depth_abilities with the Dark cave 71F legal."""
    from hengbot import overweight_departure  # import cycle
    conditions = set(getattr(end, "conditions", ()) or ())
    if "depth_abilities" not in conditions or snapshot.player.recalling:
        return None
    rest = conditions - ABILITY_LEAVES - set(material.departs_when_spent)
    if rest - {overweight_departure.WEIGHT_LEAF}:
        return None
    target = getattr(policy, "_target_dungeon_id", None)
    if held(policy) or target is None or _pick(policy, snapshot, target)[1] is None:
        return None
    if overweight_departure.WEIGHT_LEAF in rest and policy._inventory_overweight(snapshot):
        relief = overweight_departure.ladder(policy, snapshot, overweight_departure.LEAF_CAUSE)
        if relief is overweight_departure.UNANSWERED:
            return None
        if relief is not None:
            return relief
    return key(policy, snapshot, target)


def _target_dive_key(policy: Any, snapshot: Any, *, allow_yeek_cave: bool = False) -> str | None:
    """``key`` for the refused target, or None while the dive is held or no target is set."""
    if held(policy):
        # Held already and the leaf still unmet: picking again would yield board after board.
        return None
    target = getattr(policy, "_target_dungeon_id", None)
    if target is None:
        return None
    return key(policy, snapshot, target, allow_yeek_cave=allow_yeek_cave)


def purse_short(policy: Any, snapshot: Any, leaf: str) -> bool:
    """A seen shelf row of a short supply of ``leaf`` is refused by the purse (item_reservation
    ``purchase_funded``): gold the 1F mining could earn.  Rows refused only by the pack or the
    weight, or no row at all (a stock-out), are not."""
    from hengbot.departure_readiness import readiness_table
    ledger = policy._supply_ledger(snapshot, policy._planned_depth())
    return _purse_refuses(policy, snapshot, ledger,
                          readiness_table(policy, snapshot).leaf_kinds(leaf))


def gold_short(policy: Any, snapshot: Any) -> bool:
    """Gold is what the departure lacks: the purse is under the fundraising's own start
    (FUNDRAISING_START_GOLD), or it refuses a seen shelf row of any short supply of the ledger."""
    if snapshot.player.gold < FUNDRAISING_START_GOLD:
        return True
    ledger = policy._supply_ledger(snapshot, policy._planned_depth())
    return _purse_refuses(policy, snapshot, ledger, tuple(ledger))


def before_fundraise(policy: Any, snapshot: Any, refused_id: int) -> str | None:
    """The dive before the depth gate's no-safe-destination 1F fundraising, or None.

    Coordinator 2026-12-18 (n1-a life-550 13:11:45-49): with 163,497 gold the fundraising opened
    after the dive came back pack-full, had nothing to buy, ended on
    fundraise:fallback-exhausted-plan and the visit stopped town:blocked:depth-gate.  The 1F
    fundraising starts only when gold is what is short (``gold_short``); otherwise the deepest
    dungeon the character may enter (``key``) answers; with none the caller goes on as before."""
    if snapshot.player.recalling or held(policy) or gold_short(policy, snapshot):
        return None
    return key(policy, snapshot, refused_id)


def _purse_refuses(policy: Any, snapshot: Any, ledger: Any, kinds: Any) -> bool:
    """A seen shelf row of a short kind among ``kinds`` that the purse refuses."""
    from hengbot.item_reservation import purchase_funded
    short = [kind for kind in kinds
             if kind in ledger and ledger[kind].count < ledger[kind].required_departure]
    pages = dict(getattr(policy, "_town_supplier_stock", {}))
    if snapshot.store is not None:
        pages[snapshot.store.store_type] = snapshot.store
    for kind in short:
        for store_type in ledger[kind].stores:
            page = pages.get(store_type)
            if page is None:
                continue
            if any(policy._supply_ware(snapshot, kind, store_type, item)
                   and not purchase_funded(policy, snapshot, item, 1) for item in page.items):
                return True
    return False
