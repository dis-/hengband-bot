"""The Home's own *Identify* stock as the identification means of a full Home's backlog.

n1-a life-550 2026-12-21 22:28-22:36: Home 240 of 240 with 145 known pieces still owing their
*Identify* and 241 *Identify* scrolls on its own shelves (99, 99, 43), none carried.  The
full-Home relief waited for a source (``awaiting_identification_source``) because the source
answer (policy ``_carried_identification_source``) reads the pack only, the visit departed with
one free slot, the first pickup filled the pack ("pack-full") and the character came back six
times in eight minutes.

Here the Home's stock is a means: the one answer "is an identification means available" for
the pack and the Home together is ``source_available``; ``_carried_identification_source``
stays the carried-only answer for the readers that compose a read now.  A full Home with a
backlog and no carried *Identify* takes a working stack (``WORKING_STACK``) through the Home
catalogue's shortage take (policy_home ``_queue_home_catalogue_shortages``, the first Home-page
owner), the retention keeps it carried while the backlog lasts, and the relief then works the
backlog one piece at a time by its existing fate rules.  Owner 11-03 「鑑定できない訪問では取り出さ
ない」 holds: such a visit can identify (``source_available`` is not None).
"""
from __future__ import annotations

from typing import Any

from hengbot.model import SV_SCROLL_STAR_IDENTIFY, TVAL_SCROLL

# One take's stack: the scrolls this visit's relief can read before the visit's stage deadline
# ends it (one per piece), never the whole shelf (n1-a 550 held 241).  Taken again only when
# the pack holds none.
WORKING_STACK = 20

RETENTION_BRANCH = "home-identify-backlog"


def is_star_identify(item: Any) -> bool:
    return (item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY
            and getattr(item, "aware", True))


def backlog(policy: Any) -> int:
    """The Home pieces known but owing *Identify*: policy_home ``_home_full_identify_targets``
    without its visit deferral.  The town end's identification wait (identification_wait
    ``release``) defers the Home candidates of a visit with no means; with the Home's own stock
    the means exists, so the deferral does not shrink the backlog this answer reads."""
    from hengbot.model import item_requires_full_identification
    return sum(1 for owned in policy._equipment_catalog.items
               if owned.origin == "home" and owned.item.known
               and item_requires_full_identification(owned.item)
               and not owned.item.fully_known)


def home_stock(policy: Any) -> list:
    """The Home's *Identify* stacks in the current Home knowledge."""
    if not policy._home_knowledge_current:
        return []
    return [item for item in policy._home_knowledge_items
            if is_star_identify(item) and item.count > 0]


def source_available(policy: Any, snapshot: Any, *, full: bool) -> str | None:
    """The one answer to "is an identification means available": "carried", "home" or None.

    Carried: ``_carried_identification_source``.  Home: a *Identify* stack (``full``) on the
    Home's shelves while the Home knowledge is current; the normal tier keeps the carried answer
    (the Identify staffs and scrolls have their own Home owners)."""
    if policy._carried_identification_source(snapshot, full=full) is not None:
        return "carried"
    if full and home_stock(policy):
        return "home"
    return None


def home_missing(policy: Any, snapshot: Any, item: Any) -> int:
    """The *Identify* a Home take of ``item`` (a Home shelf stack) brings for the backlog.

    Only for a full Home with a backlog and no carried *Identify*, only the first Home stack,
    and at most ``WORKING_STACK`` (or the backlog when smaller)."""
    if not is_star_identify(item):
        return 0
    stock = home_stock(policy)
    if not stock or item is not stock[0] or not policy._home_is_full(snapshot):
        return 0
    if policy._carried_identification_source(snapshot, full=True) is not None:
        return 0
    return min(item.count, WORKING_STACK, backlog(policy))


def retained_count(policy: Any, snapshot: Any, item: Any) -> int:
    """The carried *Identify* the retention keeps while the Home backlog lasts."""
    if not is_star_identify(item):
        return 0
    if backlog(policy) <= 0:
        return 0
    return min(item.count, WORKING_STACK)


def room_work_key(policy: Any, board: Any) -> str | None:
    """The town end's room-making work before it waives ``free_pack_slots_ready`` at one free slot.

    ``_slots_adequate`` (departure_leaf_classes) accepts one free slot, or none when nothing legal
    is left to shed: the dive goes on with a pack whose every stack is kit.  While the Home is
    full with a backlog whose means now exists, room can still be made, so the waiver waits for
    it: the carried *Identify* hands the visit to the full-Home relief (identify, then sell or
    keep by the fate rules); a Home stack not yet taken walks back to the Home, whose catalogue
    shortage binds the working stack (``home_missing``).  n1-a life-550 2026-12-21 22:34: the
    town end printed ``<town-end-waived> free_pack_slots_ready cause=top-up-adequate free=1``,
    the first pickup filled the pack, six "pack-full" returns in eight minutes.

    Never a block: None when the Home is not full, nothing awaits *Identify*, no means exists,
    the take does not fit or was refused this visit (home_take_admission), or the Home cannot be
    reached; the town end then departs as before.  Each answer is bounded by its own owner: the
    take is made once (then the pack holds the means), and the relief answers None when it has
    nothing left to do."""
    from hengbot import home_take_admission
    from hengbot.model import STORE_HOME
    from hengbot.town_pack_budget import home_take_fits
    if not getattr(board, "in_town", False) or board.store is not None:
        return None
    if not policy._home_is_full(board) or backlog(policy) <= 0:
        return None
    source = source_available(policy, board, full=True)
    if source is None:
        return None
    if source == "carried":
        key = policy._town_producer_entry(
            "_home_full_relief_key", lambda: policy._home_full_relief_key(board),
            family="home-visit")
        if key is not None:
            print("<home-identify-backlog> room-work cause=carried-identify", flush=True)
        return key
    epoch = getattr(policy, "_town_visit_epoch", None)
    if epoch is not None and getattr(policy, "_home_identify_room_epoch", None) == epoch:
        # One walk back per town visit: a Home page that then composes nothing (the take
        # released by the pack budget, the page observed with no operation) departs as before.
        return None
    stack = home_stock(policy)[0]
    take = home_missing(policy, board, stack)
    if (take <= 0 or not home_take_fits(board, stack, take, policy=policy, batch_slots=1)
            or not home_take_admission.admit(policy, board, stack, take)):
        return None
    if policy._home_pending_item is None and not policy._home_pending_batch:
        # Bound as the Identify-staff reserve take binds (policy ``home:queue-withdraw-identify-
        # staff-reserve``): the Home page then hands it to the outside composer
        # (``home:leave-for-pending-withdraw``) instead of observing no operation.
        signature = policy._item_signature(stack)
        policy._home_pending_item = signature
        policy._requeue_home_withdrawal(signature)
        policy._home_pending_quantity = take
        policy._home_pending_quantities[signature] = take
        policy._home_withdrawal_queued = True
    policy._rearm_town_store_for_new_work(STORE_HOME)
    if not policy._ensure_home_visit_request(board):
        return None
    step = policy._shopping_approach_step(board, STORE_HOME, requester="home-visit")
    if step is None:
        return None
    key = policy._shopping_approach_key(board, step, "shop:travel")
    if key is not None:
        policy.last_reason = "town:home-identify-backlog:travel-home"
        policy._home_identify_room_epoch = epoch
        print(f"<home-identify-backlog> room-work cause=home-identify take={take}", flush=True)
    return key
