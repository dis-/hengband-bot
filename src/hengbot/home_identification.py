"""Which catalogued Home equipment this town visit can take out and identify.

Owner 2026-10-31 「鑑定の手段がある時に、預けた未鑑定の装備を空きに収まる分
ずつ取り出して鑑定」.  One rule answers it for every owner: the catalogue
take's binder (policy_home._bind_catalogued_home_identification_withdrawal),
the release of a filed take that can no longer be done, and the town end's
identification wait (identification_wait.visit_can_identify).  An item is
doable when the current Home catalogue observed it, the visit has not
deferred it, a reliable carried source of the needed tier identifies it
(a known item that needs *Identify* takes a full-tier source), and its take
fits the pack reserve.

n1-a life-472 (2026-11-03 12:05): the cloak's take was filed while an
Identify scroll was carried; the scroll was then shelved, the take stayed
filed and unposted, and the armour the carried *Identify* could identify
was never filed: the visit stopped under
town:blocked:unmet:home_candidate_resolved (the fourth such stop).

Every identification take (equipment, devices, the Magic-Eater's *Identify*) is filed through
``file_take`` after ``admitted``: the take must also keep the pack under the Home weight
deposit's line (``weight_keeps``), and a take the Home got back unidentified is not filed again
in the visit until the pack is lighter (``put_back``).  n1-a life-546 2026-12-03 08:20 (Rogue
Lv50, 171.1 of 175.0 lb): a 5.0 lb device was taken out for identification and shelved again by
home:weight-overload-deposit seven times; the 18 Home decisions spent the home stage's deadline
(22) and the visit stopped under town:blocked:stage-deadline:home.
"""

from __future__ import annotations

from typing import Any

from hengbot.model import item_requires_full_identification
from hengbot.town_pack_budget import home_take_fits

# The Home errand purpose of a catalogue identification take.
CATALOGUE_PURPOSE = "identification-catalog"
# (town visit epoch, {signature: True}): the identification takes filed this visit (file_take).
TAKES = "_home_identification_takes"
# (town visit epoch, {signature: pack weight after the deposit}): identification takes the
# Home took back unidentified this visit (note_deposits, put_back).
PUT_BACK = "_home_identification_put_back"


def source(policy: Any, board: Any, item: Any):
    """The reliable carried source that identifies the Home ``item`` now."""
    full = bool(item.known and item_requires_full_identification(item)
                and not item.fully_known)
    return policy._carried_identification_source(
        board, full=full,
        reservation_target=policy._item_signature(item))


def _observed(policy: Any) -> set:
    if not policy._home_knowledge_current:
        return set()
    return {policy._item_signature(item) for item in
            policy._home_knowledge_items[:policy._home_knowledge_valid_before]}


def _uncatalogued_in_home(policy: Any, signature: tuple) -> bool:
    """The current Home catalogue (every catalogued shelf, also beyond a
    take's shortened address prefix) holds nothing of ``signature``."""
    return policy._home_knowledge_current and all(
        policy._item_signature(item) != signature for item in policy._home_knowledge_items)


def weight_keeps(policy: Any, board: Any, item: Any) -> bool:
    """One more ``item`` keeps the pack at or under the weight the Home weight deposit sheds
    above (policy_home ``_weight_deposit_limit``, the limit ``_inventory_overweight`` reads).

    ``home_take_fits`` answers whether the load still departs (overweight_departure: the relief
    may sell the excess later); an identification take above this line is put back at once by
    ``home:weight-overload-deposit`` before the identification runs (n1-c life-150 19:09, the
    Magic-Eater's *Identify* takes; n1-a life-546 2026-12-03 08:20, a device).

    Equipment the town identification owns (``_identification_flow_candidate``) is not shed by
    that deposit while its source is carried (policy_home ``_weight_relief_selection``
    ``identification-flow``): its take is identified first, so the line does not refuse it
    (n1-a life-546 2026-12-01 17:3x took 18.6 lb of armour at 160.2 of 175.0 lb and identified
    it)."""
    if policy._identification_flow_candidate(item):
        return True
    limit = policy._weight_deposit_limit(board)
    return limit is None or policy._inventory_weight(board) + max(0, item.weight) <= limit


def _visit_record(policy: Any, name: str) -> dict:
    epoch = getattr(policy, "_town_visit_epoch", None)
    record = getattr(policy, name, None)
    if record is None or record[0] != epoch:
        record = (epoch, {})
        setattr(policy, name, record)
    return record[1]


def put_back(policy: Any, board: Any, item: Any) -> bool:
    """A take of ``item`` this visit went back into the Home unidentified, and the pack is not
    lighter than it was after that deposit (the fingerprint: the item and the weight)."""
    entry = _visit_record(policy, PUT_BACK).get(policy._item_signature(item))
    return entry is not None and policy._inventory_weight(board) >= entry


def admitted(policy: Any, board: Any, item: Any) -> bool:
    """Whether an identification take of the Home ``item`` may be filed: the one admission every
    identification take asks (the catalogue binder for equipment and devices, the
    Magic-Eater's *Identify* take, the release of a filed take and the town end's wait)."""
    return (home_take_fits(board, item, 1, policy=policy)
            and weight_keeps(policy, board, item)
            and not put_back(policy, board, item))


def file_take(policy: Any, board: Any, item: Any) -> bool:
    """File the identification take of the Home ``item`` (the errand ``CATALOGUE_PURPOSE``)
    and remember it for the visit, so its return unidentified is known (``note_deposits``).
    A take ``admitted`` refuses is not filed (scripts/identification_take_lint.py keeps every
    identification take here)."""
    from hengbot.home_errand import HomeErrandRequest
    if not admitted(policy, board, item):
        return False
    signature = policy._item_signature(item)
    if not policy._file_home_errand(
            board, HomeErrandRequest(signature, 1, "home-catalog", CATALOGUE_PURPOSE),
            knowledge_current=policy._home_knowledge_current):
        return False
    _visit_record(policy, TAKES)[signature] = True
    return True


def note_deposits(policy: Any, board: Any, signatures) -> None:
    """Home deposits of ``signatures`` were composed on ``board``: a stack an identification take
    brought out this visit that goes back under the same name (identified, it is a new name)
    is put back, remembered with the pack weight left after it (``put_back``)."""
    takes = _visit_record(policy, TAKES)
    record = _visit_record(policy, PUT_BACK)
    for signature in signatures:
        if signature not in takes:
            continue
        shed = sum(max(0, item.weight) * item.count for item in board.inventory
                   if policy._item_signature(item) == signature)
        record[signature] = policy._inventory_weight(board) - shed


def doable(policy: Any, board: Any, item: Any, observed: set | None = None) -> bool:
    """Whether this visit can take the Home ``item`` out and identify it."""
    signature = policy._item_signature(item)
    return (signature in (_observed(policy) if observed is None else observed)
            and signature not in policy._deferred_home_items
            and source(policy, board, item) is not None
            and admitted(policy, board, item))


def candidates(policy: Any, board: Any) -> list:
    """The incomplete catalogued Home equipment this visit can identify."""
    observed = _observed(policy)
    return [owned.item for owned in policy._equipment_catalog.items
            if owned.origin == "home" and owned.identification_incomplete
            and doable(policy, board, owned.item, observed)]


def release_stale_take(policy: Any, board: Any) -> None:
    """An unposted catalogue take that can no longer be done gives way.

    So does any unposted Home errand whose name the complete current Home
    catalogue no longer holds (the take outlived its item's name).

    It gives way only to work this visit can do, another candidate it can identify or the
    full-Home relief's sale ware (``_relief_ware_waits``), so a take waiting for its source to
    be bought keeps its slot otherwise.
    """
    errand = policy._home_errand
    request = errand.request
    if (not errand.active or request is None
            or policy._home_atomic_withdraw_pending is not None):
        return
    if request.purpose != CATALOGUE_PURPOSE:
        # The same name rule holds for every Home errand: n1-b life-395
        # 2026-11-14 06:37, the full-Home sale of 耐久力の指輪 (+2) outlived
        # its name (identified, it became 耐久力の指輪 (+2) {+耐}) and the
        # entrance repeated home-errand:target-unobserved:full-home-sale.
        if _uncatalogued_in_home(policy, request.signature):
            errand.cancel_unposted()
        return
    target = next((owned.item for owned in policy._equipment_catalog.items
                   if owned.origin == "home"
                   and policy._item_signature(owned.item) == request.signature), None)
    if target is None and _uncatalogued_in_home(policy, request.signature):
        # Nothing carries the take's name any more, so no source or slot can
        # make it doable: it gives way at once.  n1-b life-348 2026-11-08 15:16:
        # the *Identify* take of 耐電のアミュレット outlived the item's name (it
        # became 耐電のアミュレット {r電} x9); Home handed the take off to the
        # entrance, the entrance found it unobserved, and the visit alternated
        # until town:blocked:owner-retired-burst.
        errand.cancel_unposted()
        return
    if target is not None and doable(policy, board, target):
        return
    if _relief_ware_waits(policy, request.signature) or any(
            policy._item_signature(item) != request.signature
            for item in candidates(policy, board)):
        errand.cancel_unposted()


def _relief_ware_waits(policy: Any, signature: tuple) -> bool:
    """The full-Home relief chose a shelf ware to sell and the one Home errand, holding the take of
    ``signature``, refused it (home_errand ``file``; policy_home ``_home_full_relief_file_take``).

    n1-a life-550 2026-12-22 06:15 (replayed 2026-12-25): the relief chose an unused torch at the
    pack's reserve floor, where the filed catalogue take cannot be done (``admitted``), so neither
    was taken and the Home entrance answered home:atomic-withdraw-target-unobserved."""
    from hengbot.home_full_relief import relief_of
    relief = relief_of(policy)
    chosen = None if relief is None else relief.useless or relief.round_trip
    return (chosen is not None and relief.mode == "sale" and relief.sale is None
            and not relief.withdrawn and chosen != signature)


def filed_take_route_key(policy: Any, board: Any) -> str | None:
    """Route Home for a filed catalogue take this visit can do.

    The town end is reached with the take filed and no owner walking to Home:
    Home already tried this visit (its pass did another operation and was
    charged), or its tried latch expired and nothing else claimed it.  Home is
    re-armed within its pass bound (``_rearm_town_store_for_new_work``) and the
    router walks there, as ``overweight_home_key`` does for an overload; with
    the bound used up nothing is returned and the named stop stands.

    n1-a life 492 (2026-11-07 09:42): four catalogued Home items, four
    *Identify* carried and the take filed, but the attempted set was {6} only
    (Home's latch had expired); requiring a tried Home returned nothing and
    the visit stopped under home_candidate_resolved.  The restarted process
    took 闇の陣笠 on its first Home entry.
    """
    from hengbot.model import STORE_HOME
    errand = policy._home_errand
    request = errand.request
    if (not errand.active or request is None or request.purpose != CATALOGUE_PURPOSE
            or not any(policy._item_signature(item) == request.signature
                       for item in candidates(policy, board))):
        return None
    if policy._home_store_block_owner == (policy._town_visit_epoch, "equipment-work"):
        # The bound closed Home to the deposit a full Home refused; the take
        # deposits nothing and frees a shelf (n1-a life-487 19:30, 20:08: the
        # deposit closed Home on the pass the take was filed for, and the town
        # end stopped under town:blocked:unmet:home_candidate_resolved).
        policy._rearm_town_store_for_new_work(STORE_HOME, release_visit_bound=True)
    return rearmed_home_route_key(policy, board)


def rearmed_home_route_key(policy: Any, board: Any) -> str | None:
    """Re-arm a tried Home within its pass bound and route there, or None."""
    from hengbot.model import STORE_HOME
    policy._rearm_town_store_for_new_work(STORE_HOME)
    if STORE_HOME in policy._town_store_attempted:
        return None
    step = policy._shopping_approach_step(board, router_plan_stop=True)
    if step is None:
        return None
    key = policy._shopping_approach_key(board, step, "shop:travel")
    if key is not None:
        policy._record_shop_selector_diagnostics(board, key)
    return key
