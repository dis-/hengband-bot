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

The town end asks it twice: before its rescues (``town_end_key``) and, when the spent verdict
would stop on the target's abilities alone, before that stop (``spent_key``).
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


def key(policy: Any, snapshot: Any, refused_id: int) -> str | None:
    """Hold the deepest enterable dungeon below ``refused_id``'s landing and yield the board, or
    None when none fits (the caller's neighbour decides then)."""
    if getattr(policy, "_alternate_dungeon_reason", None) == REASON:
        # Picked on an earlier board of this visit: the pick skips the alternate it leaves.
        policy._alternate_dungeon = None
    refused_depth = policy._dungeon_entry_depth(snapshot, refused_id, via_recall=True)
    alternate = policy._pick_alternate_dungeon(
        snapshot, max_entry_depth=max(1, refused_depth - 1), prefer_deepest=True,
        refused_dungeon=refused_id, depth_floor=False)
    if alternate is None or alternate == refused_id:
        if getattr(policy, "_alternate_dungeon_reason", None) == REASON:
            policy._alternate_dungeon_reason = None
        return None
    from hengbot import dive_floor  # dive_floor reads policy_town's neighbours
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


def spent_key(policy: Any, snapshot: Any, conditions: tuple[str, ...]) -> str | None:
    """The town end's stop once its rescues are spent names only the target's abilities
    (``conditions`` are the verdict's mandatory leaves, every other leaf departs without its
    rescue): the deepest dungeon the character may enter instead of the stop, else None (no
    legal destination: the stop stays).

    n1-a life-550 2026-12-19 18:55:00 (bot-4d5ffe6e4, Lv46, 19,344 gold): back from the Dark cave
    71F the hold was settled and the target was Angband 90F again (shard resistance missing,
    owner 2026-11-28).  ``town_end_key`` was asked before the rescues, beside the unspent
    Identify staff and the weight (survival leaves, not waivable then), and declined; the weight's
    relief then gave way and the Identify staff departs when spent, so the spent verdict named
    depth_abilities alone and the town stopped on town:blocked:survival:depth_abilities, where
    every earlier visit since 16:52 had gone to the Dark cave."""
    if not conditions or not set(conditions) <= ABILITY_LEAVES or "depth_abilities" not in conditions:
        return None
    if snapshot.player.recalling:
        return None
    return _target_dive_key(policy, snapshot)


def _target_dive_key(policy: Any, snapshot: Any) -> str | None:
    """``key`` for the refused target, or None while the dive is held or no target is set."""
    if held(policy):
        # Held already and the leaf still unmet: picking again would yield board after board.
        return None
    target = getattr(policy, "_target_dungeon_id", None)
    if target is None:
        return None
    return key(policy, snapshot, target)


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
