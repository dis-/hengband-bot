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
"""
from __future__ import annotations

from typing import Any

from hengbot.policy_constants import WAIT_KEY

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
    """The town end's leaves are only the target's abilities (nothing to buy): the deepest dungeon
    the character may enter instead of the 1F mining it would adopt or start and the survival
    stop (coordinator 2026-12-18), else None."""
    if (not unmet or "depth_abilities" not in unmet or not set(unmet) <= ABILITY_LEAVES
            or set(purchase_gaps) & set(unmet) or snapshot.player.recalling):
        return None
    if held(policy):
        # Held already and the leaf still unmet: picking again would yield board after board.
        return None
    target = getattr(policy, "_target_dungeon_id", None)
    if target is None:
        return None
    return key(policy, snapshot, target)
