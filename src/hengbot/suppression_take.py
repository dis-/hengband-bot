"""Whether a Home piece waiting for its random-teleport inscription can be taken out this visit.

The chosen set wears a Home piece that is known but not fully identified; it may hide random
teleport, so it is inscribed before it is worn (policy ``_needs_random_teleport_suppression``,
blocker ``pending-random-teleport-suppression``), and the inscription needs it in the pack
(policy ``_random_teleport_suppression_producer_action``).  This module is the one answer to
"may that take be made": the producer, the Home route's need and the loadout search all read it,
so the blocker never holds the exchange for a take its only producer refuses.

* A deferral made for another purpose (an identification batch take never made, a Home pass no
  identification owner could act on) does not refuse the take of a piece the worn kit's missing
  depth ability needs: the take is retried once this visit (``release_for_take``, the visit's
  ``_retried_deferred_home_items``, as the Home ammunition top-up retries its deferred stack).
* A take that failed (``TAKE_FAILURE_SITES``, or a retried piece deferred again) cannot be made
  this visit: the loadout search leaves the piece out (``search_excluded_ids``) and chooses a set
  without it instead of waiting for it.
* The take of a piece that recovers a missing depth ability may use the pack's reserve as the
  recovery swap does (town_pack_budget ``suppression_recovery_reserve_use``).

n1-a life-550 2026-12-17 01:55:03 (Amberite Chaos Warrior Lv43, build bot-095e0a105): the curse's
dark aura broke the worn ウルクのパーシャル・プレート・メイル {r酸電火冷破}; the 60F landing
missed resist_elec and resist_fire, and the band-69 set wore the Home's ウルクの汚れたボロ服
(+3,+4) [1,+14], known, not fully identified.  At decision 12 an identification batch that had
never been taken (no pack room) deferred all 96 incomplete Home pieces, this one among them
(``town-item-processing-missing-pending``); the producer refused the deferred piece (and the 3 free
slots), the blocker held the exchange with no session, and the town end stopped as
town:blocked:survival:depth_abilities.
"""

from __future__ import annotations

from typing import Any

from hengbot import ability_sources, deep_climb
from hengbot.model import item_requires_full_identification

# The deferral sites recording a Home take that was attempted and failed: the take command was
# refused or its result not observed (policy ``_observe_home_atomic_withdrawal_outside``,
# policy_home ``_defer_unobserved_home_withdrawal``), or the open Home page no longer held the
# piece (policy_shop ``_shop_core``).  Every other site defers the piece for another purpose (identification, the
# Home's disposal, a closed Home pass).
# The visit epoch and the Home pieces left out of the search for an unreachable take this visit
# (``search_excluded_ids``; a row of state_registry).
UNREACHABLE_STATE = "_suppression_unreachable_take"

TAKE_FAILURE_SITES = frozenset({
    "atomic-withdraw-observed-failure",
    "unobserved-home-withdrawal",
    "home-open-page-item-unavailable",
})


def needs_inscription(owned: Any) -> bool:
    """``owned`` is worn only after its random-teleport inscription because it may hide random
    teleport (known, not fully identified, of a kind that needs *Identify*)."""
    item = owned.item
    return bool(item.is_equipment and item.known and not item.fully_known
                and item_requires_full_identification(item))


def take_failed(policy: Any, signature) -> bool:
    """A take of the Home stack ``signature`` was attempted this visit and failed."""
    if signature not in policy._deferred_home_items:
        return False
    site = getattr(policy, "_deferred_home_item_sites", {}).get(signature)
    return (site in TAKE_FAILURE_SITES
            or signature in getattr(policy, "_retried_deferred_home_items", ()))


def recovers_depth_gap(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` gives an ability the worn kit lacks at the departure's landing (the departure
    minimum's ``depth_abilities``: deep_climb ``departure_gaps``), in town."""
    if not getattr(snapshot, "in_town", False) or not getattr(item, "is_equipment", False):
        return False
    try:
        depth = policy._equipment_departure_destination_depth(snapshot)
    except (AttributeError, TypeError, ValueError):
        return False
    if not depth or depth < 1:
        return False
    gaps = deep_climb.departure_gaps(policy, snapshot, depth)
    flags = frozenset(item.known_flags)
    return any(ability_sources.ability_flag(ability) in flags
               and ability_sources.gives_row(ability, item) for ability in gaps)


def deferral_refuses(policy: Any, snapshot: Any, owned: Any) -> bool:
    """The visit's deferral of the Home piece ``owned`` refuses its take for the inscription: a
    failed take always; a deferral for another purpose unless the piece recovers a missing depth
    ability."""
    signature = policy._item_signature(owned.item)
    if signature not in policy._deferred_home_items:
        return False
    return (take_failed(policy, signature)
            or not recovers_depth_gap(policy, snapshot, owned.item))


def take_room(policy: Any, snapshot: Any, owned: Any) -> bool:
    """The pack has room for the take: the reserve a recovery may use for a piece recovering a
    missing depth ability (town_pack_budget ``recovery_take_fits``), else the town's four slots
    (policy ``_town_pack_space_ready``)."""
    from hengbot import town_pack_budget
    if recovers_depth_gap(policy, snapshot, owned.item):
        return town_pack_budget.recovery_take_fits(policy, snapshot, owned.item)
    return policy._town_pack_space_ready(snapshot)


def release_for_take(policy: Any, signature) -> None:
    """The producer arms the take of a deferred piece: the deferral is lifted for its one retry
    this visit (a second deferral makes ``take_failed`` true)."""
    if signature not in policy._deferred_home_items:
        return
    if not hasattr(policy, "_retried_deferred_home_items"):
        policy._retried_deferred_home_items = set()
    policy._retried_deferred_home_items.add(signature)
    policy._deferred_home_items.discard(signature)
    getattr(policy, "_deferred_home_item_sites", {}).pop(signature, None)


def search_excluded_ids(policy: Any, catalog, snapshot: Any = None) -> frozenset:
    """The Home pieces the loadout search leaves out: they need the inscription and no producer
    can take them out to inscribe them this visit -- their take failed, or (with ``snapshot``)
    the worn kit misses a depth ability at the departure's landing and the take is refused, by
    the visit's deferral (``deferral_refuses``; owner 2026-11-03 「鑑定できない訪問では取り出さない」
    stays as it is) or by the pack's room (``take_room``) -- the two refusals of the producer
    (policy ``_random_teleport_suppression_producer_action``) that do not pass with the next board.
    Once left out, a piece stays out for the rest of the visit (``UNREACHABLE_STATE``).

    The second case (coordinator 2026-12-21, n1a-550-reachable-band-1221): n1-a life-550 14:14-14:30
    (Lv50 Chaos Warrior, Angband 94F, confusion resistance lost) -- the band-91 set wore the Home's
    ☆鉄鋲底の靴『嵐龍』 {r乱, .} and the not fully identified アンデッドスレイヤーのフレイル (pack 20 of 23,
    under the town's four free slots); the flail's mark (``pending-random-teleport-suppression``)
    held the whole target not ready, so the boots were never worn, the destination read resist_conf
    missing, and gate_ware_wait waited for a restock the Home did not need.  Left out of the
    search, the band descent chooses the deepest set that can be worn now (the boots without the
    flail).  Without a gap the worn kit departs as before (policy_equipment
    ``_suppression_waits_on_current_loadout``)."""
    excluded = frozenset(owned.id for owned in catalog
                         if owned.origin == "home" and needs_inscription(owned)
                         and take_failed(policy, policy._item_signature(owned.item)))
    if snapshot is None or not getattr(snapshot, "in_town", False):
        return excluded
    epoch = getattr(policy, "_town_visit_epoch", None)
    held_epoch, held = getattr(policy, UNREACHABLE_STATE, None) or (None, frozenset())
    if held_epoch != epoch:
        held = frozenset()
    pending = [owned for owned in catalog
               if owned.origin == "home" and owned.id not in excluded and owned.id not in held
               and needs_inscription(owned)]
    if pending and _worn_gap(policy, snapshot):
        refused = frozenset(owned.id for owned in pending
                            if deferral_refuses(policy, snapshot, owned)
                            or not take_room(policy, snapshot, owned))
        if refused:
            # Kept for the rest of the visit: a pack slot freed later by the swap itself must not
            # bring the piece back and flip the target between the two sets.
            held = held | refused
            setattr(policy, UNREACHABLE_STATE, (epoch, held))
    return excluded | frozenset(owned.id for owned in catalog if owned.id in held)


def _worn_gap(policy: Any, snapshot: Any) -> bool:
    """The worn kit misses a depth ability at the departure's landing (deep_climb
    ``departure_gaps``, the departure minimum's ``depth_abilities``)."""
    try:
        depth = policy._equipment_departure_destination_depth(snapshot)
    except (AttributeError, TypeError, ValueError):
        return False
    return bool(depth and depth >= 1 and deep_climb.departure_gaps(policy, snapshot, depth))
