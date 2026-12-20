"""Set a recall depth back with a Scroll of Reset Recall: Angband to its cap (owner 2026-11-21),
a dungeon pinned on its guardian floor to the floor above it (``pinned_guardian``, 2026-12-20).

Owner (verbatim, LOCKED) 「帰還の深さが96F以上なら遠征以外で鉄獄へ帰還しない」 with its option
「拾ったり闇市に並んだフロア・リセットの巻物があれば使って95Fに戻す」: while Angband's saved recall
depth is 96F or deeper and no finale expedition is under way (angband_cap ``deep_recall_refused``),
a carried Scroll of Reset Recall is read in town and its prompts answered to set Angband to 95F.

The game (C:/hengband/src): scroll-read-executor.cpp:421 SV_SCROLL_RESET_RECALL calls
spell-kind/spells-world.cpp reset_recall: ``choose_dungeon`` (the same dungeon chooser as Word of
Recall, policy ``_recall_selection_key``), then ``input_numerics`` 「何階にセットしますか？(min-max)」
with the saved depth as its default; core/asking-player.cpp askfor: the first printable key clears
the default (the overwrite mode), so ``95`` and Return set 95.  The scroll is kept while the depth
is refused (consumable_policy ``carry_required``) and the Black Market's is bought
(angband_finale ``black_market_wanted``).
"""
from __future__ import annotations

from hengbot import angband_cap, overextend_ceiling
from hengbot.model import DUNGEON_ANGBAND, TVAL_SCROLL

SV_SCROLL_RESET_RECALL = 53  # sv-definition/sv-scroll-types.h
REASON = "reset-recall:read"
CLOSE_STORE_REASON = "reset-recall:close-store"


def is_reset_recall(item) -> bool:
    return (item.tval, item.sval) == (TVAL_SCROLL, SV_SCROLL_RESET_RECALL) and getattr(item, "aware", True)


def wanted(policy, snapshot) -> bool:
    """A recall depth the scroll should set (``target``)."""
    return target(policy, snapshot) is not None


def target(policy, snapshot) -> tuple[int, int] | None:
    """(dungeon, depth) the scroll sets, else None: Angband first (``_angband_wanted``, set to its
    cap), else a dungeon whose recall depth is pinned on its guardian floor (``pinned_guardian``,
    set one floor above it)."""
    if _angband_wanted(policy, snapshot):
        depth = angband_cap.cap(DUNGEON_ANGBAND, policy)
        return None if depth is None else (DUNGEON_ANGBAND, depth)
    return pinned_guardian(policy, snapshot)


def _angband_wanted(policy, snapshot) -> bool:
    """Angband's recall depth refused outside the expedition (angband_cap ``deep_recall_refused``),
    or saved more than one floor past the speed ceiling (supervisor 2026-11-27: a landing
    angband_cap ``landing_gaps`` does not admit; the scroll sets it to the ceiling, ``key``), or
    saved past the over-extension streak's lowered cap (overextend_ceiling, supervisor
    2026-11-29: the scroll spares the climb to it)."""
    if angband_cap.deep_recall_refused(snapshot, DUNGEON_ANGBAND, policy):
        return True
    ceiling = angband_cap.cap(DUNGEON_ANGBAND, policy)
    if ceiling is None:
        return False
    if ceiling == overextend_ceiling.ceiling(policy):
        past = ceiling
    elif ceiling == getattr(policy, angband_cap.CEILING, None):
        past = ceiling + 1
    else:
        return False
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    try:
        return int(depths.get(DUNGEON_ANGBAND, 0) or 0) > past
    except (TypeError, ValueError):
        return False


def pinned_guardian(policy, snapshot) -> tuple[int, int] | None:
    """(dungeon, the floor above its guardian floor) of the deepest entered dungeon other than
    Angband whose saved recall depth is its guardian floor and refused as a landing (policy
    ``_recall_landing_guardian_blocked``: a guardian the kit cannot pass, or a T1 guardian, owner
    2026-11-10), when the floor above is a landing the alternates admit (policy_helpers
    ``_fallback_landing_allowed`` without the depth floor); else None.

    Supervisor 2026-12-20 (n1a-550-unlock-1220, in-game decision under the owner's 2026-12-15
    delegation): such a recall depth shuts the dungeon for good -- n1-a life-550's own Teleport
    Level put the Castle's on its 65F and the Dark cave's on its 72F, the Mountain's sat on 50F,
    and the town end's dive sent the Lv48 character to the Orc cave 23F -- and the Scroll of Reset
    Recall sets any entered dungeon's depth (spells-world.cpp reset_recall: choose_dungeon, then
    any level from the dungeon's minimum to the saved one)."""
    best = None
    for dungeon_id in snapshot.entered_dungeon_ids or ():
        above = pinned_above(policy, snapshot, dungeon_id)
        if above is not None and (best is None or above > best[1]):
            best = (dungeon_id, above)
    return best


def pinned_above(policy, snapshot, dungeon_id: int) -> int | None:
    """The floor above ``dungeon_id``'s guardian floor when the dungeon (not Angband) is saved on
    that floor, the landing there is refused (policy ``_recall_landing_guardian_blocked``) and the
    floor above is a landing the alternates admit (``_fallback_landing_allowed`` without the
    depth floor); else None.  The one answer for "is this dungeon pinned on its guardian floor"
    (``pinned_guardian``, guardian_landing ``climb_landing``)."""
    info = policy._dungeon_knowledge.get(dungeon_id)
    if dungeon_id == DUNGEON_ANGBAND or info is None or info.max_depth <= 1:
        return None
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    try:
        saved = int(depths.get(dungeon_id, 0) or 0)
    except (TypeError, ValueError):
        return None
    above = info.max_depth - 1
    if (saved < info.max_depth or above < info.min_depth
            or not policy._recall_landing_guardian_blocked(snapshot, dungeon_id, saved)
            or not policy._fallback_destination_allowed(snapshot, dungeon_id)
            or not policy._fallback_landing_allowed(snapshot, dungeon_id, above,
                                                    depth_floor=False)):
        return None
    return above


def carried(snapshot):
    return next((item for item in snapshot.inventory if is_reset_recall(item) and item.count > 0),
                None)


def key(policy, snapshot) -> str | None:
    """In town: read a carried Scroll of Reset Recall to set ``target``'s dungeon to its depth
    (Angband to its cap -- the 95F cap or the speed ceiling, angband_cap ``cap`` -- or a dungeon
    pinned on its guardian floor to the floor above, ``pinned_guardian``)."""
    from hengbot.item_reservation import reserved_item_command
    from hengbot.policy_constants import LEAVE_STORE_KEY
    if not snapshot.in_town or snapshot.player.recalling:
        return None
    goal = target(policy, snapshot)
    if goal is None:
        return None
    scroll = carried(snapshot)
    if scroll is None or not policy._can_read_scrolls(snapshot):
        return None
    if snapshot.store is not None:
        policy.last_reason = CLOSE_STORE_REASON
        policy._offer_execution(
            LEAVE_STORE_KEY, producer="departure", work_id="reset-recall:close-store",
            next_step="store.leave-for-reset-recall", expected_effect="store-exited")
        return LEAVE_STORE_KEY
    dungeon_id, depth = goal
    selection = policy._recall_selection_key(snapshot, dungeon_id)
    prefix = reserved_item_command(policy, snapshot, "read", scroll, "reset-recall")
    if selection is None or prefix is None:
        return None
    read = prefix + selection + f"{depth}\r"
    policy.last_reason = REASON
    policy._offer_execution(
        read, producer="departure", work_id="reset-recall:read",
        next_step="reset-recall.read", arguments=(scroll.slot,),
        expected_effect="angband-recall-depth-reset" if dungeon_id == DUNGEON_ANGBAND
        else "guardian-recall-depth-reset")
    return read
