"""What a quest would like carried in, if the Home has it: ``consumable_plan.optional_carry``.

Owner 2026-11-05 「Q25の必須要件に啓蒙の薬は入れていないが、自宅にある場合は受注前に持ち出して」.  The field
names potions (QUEST_POTION_SVALS) and how many.  It is no requirement and no acceptance condition: it
buys nothing, blocks no departure, and the quest is accepted without it.

 * ``before_acceptance``: asked by the fixed-quest rung once the quest is ready and about to be
   requested.  With one in the known Home catalogue it files the Home errand and the rung stands aside;
   the need ``CATEGORY`` routes the visit there (never blocking), and on the next board with the potion
   carried the rung requests the quest.  One filing per town visit, so a refused, failed or stopped
   withdrawal (``release_stopped``) ends with the quest accepted.
 * ``scan_key``: the Home catalogue is known only once scanned.  With a scan owed
   (``_home_catalogue_scan_owed``, ``~9``, no game turn) the rung asks for it first; the scan's own
   bookkeeping ends the owing whatever comes back.  Not current with none owed, nothing is known to be
   there and the quest is accepted.
 * ``retained``: while that quest is the one being prepared or taken, the carried count stays out of the
   Home deposit, the weight relief and the sales (the one retention authority), so the withdrawal is not
   undone.  ``wanted_kind`` keeps the stored one out of the Home disposal.

``consumable_plan.optional_carry_gear`` (Q25 owner 2026-11-06 「反テレポート付きで他のデメリットがない装備が
もしあれば、持ち込んでこの戦闘でのみ使用する。」) is filed the same way for one piece of gear
(quest25_druj_gear.home_piece); spare_gear keeps it in the pack (quest25_druj_gear.kept).

The readiness chain reads retention (policy_quest._quest_strategy_for_errand_or_floor), so nothing here
but ``before_acceptance``, which the rung calls after its own readiness, may ask readiness.
"""

from __future__ import annotations

from hengbot import quest25_druj_gear
from hengbot.home_errand import HomeErrandRequest
from hengbot.model import TVAL_POTION
from hengbot.policy_constants import (
    PACK_CAPACITY, QUEST_POTION_SVALS, QUEST_STATUS_TAKEN, QUEST_STATUS_UNTAKEN,
)
from hengbot.town_visit import town_visit

PURPOSE = "quest-optional-carry"
CATEGORY = "quest-optional-carry-home"
RETENTION_BRANCH = "quest-optional-carry"
QUEST_AHEAD = frozenset({QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN})


def _wanted(profile) -> dict[int, int]:
    """sval -> count of the profile's optional carry."""
    field = {} if profile is None else profile.consumable_plan.get("optional_carry", {})
    return {QUEST_POTION_SVALS[name]: int(count) for name, count in field.items()}


def _prepared(policy, snapshot) -> dict[int, int]:
    return _wanted(policy._carry_procurement_strategy(snapshot, cache_fixed_quest_head=False)
                   or policy._quest_strategy_for_errand_or_floor(snapshot))


def wanted_kind(policy, snapshot, item) -> bool:
    """``item`` is of a kind the quest being prepared would like carried in."""
    return item.tval == TVAL_POTION and item.aware and item.sval in _prepared(policy, snapshot)


def wanted_ahead(policy, snapshot, item) -> bool:
    """A quest not yet done would like this kind carried in: the Home keeps it for that quest
    (item_use_route), whichever quest is prepared now.  An untaken quest is absent from the
    board's quest list."""
    if item.tval != TVAL_POTION or not getattr(item, "aware", True):
        return False
    for quest_id in policy._quest_strategies:
        quest = snapshot.quests.get(quest_id)
        if ((quest is None or quest.status in QUEST_AHEAD)
                and item.sval in _wanted(policy.approved_quest_strategy(quest_id))):
            return True
    return False


def _carried_for_quest(policy, snapshot, item) -> bool:
    """False while a fundraising set holds the town and the potion is not on its way in.

    n1-a life-528 (2026-11-16 07:47, Lv40 warrior, Q25 not ready): with no safe landing the
    town opened the no-safe-destination fundraising set (Yeek cave 1F mining).  The 啓蒙の薬
    carried since an earlier visit held the 19th pack slot as Q25's reservation, the
    four-slot reserve refused the set's Treasure Detection (45 on the Alchemist's shelf),
    the tidy found nothing to shelve and the town looped on
    town:blocked:depth-gate:destination-51.  Owner 2026-11-16 「必須携行品だけで枠が不足する
    ことはない。荷物整理処理に不具合がある」: the potion is no requirement (2026-11-05, it
    blocks no departure), and a fundraising set requests no quest (a ready one is taken
    before the set, ``_fixed_quest_key#2``), so during the set it is ordinary Home stock --
    ``wanted_ahead`` keeps it there and ``before_acceptance`` takes it out again.  Filed this
    visit, on foot to the Home, out of town or with its quest taken it stays carried.
    """
    if (policy._fundraising_mode not in {"prepare", "mine", "scavenge"}
            or not snapshot.in_town or routed(policy) or town_visit(policy).optional_carry_filed):
        return True
    return any(quest.status == QUEST_STATUS_TAKEN
               and item.sval in _wanted(policy.approved_quest_strategy(quest_id))
               for quest_id, quest in snapshot.quests.items())


def retained(policy, snapshot, item) -> int:
    """How much of this pack stack stays with the player for that quest."""
    if not wanted_kind(policy, snapshot, item) or not _carried_for_quest(policy, snapshot, item):
        return 0
    return min(item.count, _prepared(policy, snapshot)[item.sval])


def _carried(snapshot, sval: int) -> int:
    return sum(item.count for item in snapshot.inventory
               if item.tval == TVAL_POTION and item.aware and item.sval == sval)


def _stored(policy, sval: int):
    """A stack of the kind in the current Home catalogue, addressable or not.

    n1-e life-008 (2026-12-10 11:00, decisions 203410-203442): the visit's take of 経験値復活の薬
    (shelf index 4) shortened the addressable prefix to 4 (``_confirm_home_withdrawal_address``);
    啓蒙の薬 x7 at index 10 was still in the catalogue's content, but this read only the prefix,
    so nothing was filed, no scan was owed (the catalogue stayed current) and Q25 was requested
    without it.  The catalogue's content outlives its addresses (``_invalidate_home_observation``);
    a filed take catalogued beyond the prefix gets a fresh scan from the errand's own flow
    (``_atomic_home_withdraw_dispatch_key``: catalogued beyond a confirmed take's shortened prefix).
    """
    if not policy._home_knowledge_current:
        return None
    return next((item for item in policy._home_knowledge_items
                 if item.tval == TVAL_POTION and item.aware and item.sval == sval
                 and policy._item_signature(item) not in policy._deferred_home_items), None)


def routed(policy) -> bool:
    """The errand is on foot: its need routes the visit to Home."""
    errand = policy._home_errand
    return bool(errand.active and errand.request is not None and errand.request.purpose == PURPOSE)


def release_stopped(policy) -> bool:
    """A stopped Home errand holds the whole bot by name; this one is no condition of anything."""
    errand = policy._home_errand
    if errand.request is None or errand.request.purpose != PURPOSE:
        return False
    errand.release_stopped()
    return True


def _file(policy, snapshot, profile) -> bool:
    if len(snapshot.inventory) >= PACK_CAPACITY or not policy._home_available(snapshot):
        return False
    for sval, count in _wanted(profile).items():
        missing = count - _carried(snapshot, sval)
        stored = _stored(policy, sval) if missing > 0 else None
        if stored is not None:
            return policy._file_home_errand(
                snapshot,
                HomeErrandRequest(policy._item_signature(stored), min(missing, stored.count), "home-catalog", PURPOSE),
                knowledge_current=policy._home_knowledge_current)
    piece = quest25_druj_gear.home_piece(policy, snapshot, profile)
    if piece is not None:
        return policy._file_home_errand(
            snapshot, HomeErrandRequest(policy._item_signature(piece), 1, "home-catalog", PURPOSE),
            knowledge_current=policy._home_knowledge_current)
    return False


def _missing(policy, snapshot, profile) -> bool:
    gear = (quest25_druj_gear.wanted(profile) and quest25_druj_gear.carried_piece(snapshot) is None
            and quest25_druj_gear.worn_piece(snapshot) is None)
    return gear or any(count > _carried(snapshot, sval) for sval, count in _wanted(profile).items())


def scan_key(policy, snapshot, quest_id: int) -> str | None:
    """The owed Home catalogue, when this quest would look in it."""
    if (policy._home_knowledge_current or not policy._home_catalogue_scan_owed()
            or not policy._home_available(snapshot)
            or not _missing(policy, snapshot, policy.approved_quest_strategy(quest_id))):
        return None
    return policy._town_producer_entry(
        "home-full-knowledge", lambda: policy._home_full_knowledge_key(snapshot), family="home-scan")


def before_acceptance(policy, snapshot, quest_id: int) -> bool:
    """True while the rung stands aside for the withdrawal."""
    if routed(policy):
        return True
    visit = town_visit(policy)
    if visit.optional_carry_filed or policy._home_errand.active:
        return False
    if _file(policy, snapshot, policy.approved_quest_strategy(quest_id)):
        visit.optional_carry_filed = True
        return True
    return False
