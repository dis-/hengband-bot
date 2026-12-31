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

# The town end's walks back to the Home per town visit (``room_work_key``).  Each walk carries
# one working stack, and the relief reads at most one scroll per backlog piece, so one visit
# works at most ROOM_WORK_WALKS * WORKING_STACK pieces; the visit's stage deadline still ends it.
ROOM_WORK_WALKS = 3


def bind_working_stack(policy: Any, stack: Any, take: int) -> None:
    """Bind the Home take of the working stack, unless another take is already bound.

    Bound as the Identify-staff reserve take binds (policy ``home:queue-withdraw-identify-staff-
    reserve``): the Home page hands it to the entrance composer (``_atomic_home_withdraw_
    dispatch_key``)."""
    if policy._home_pending_item is not None or policy._home_pending_batch:
        return
    signature = policy._item_signature(stack)
    policy._home_pending_item = signature
    policy._requeue_home_withdrawal(signature)
    policy._home_pending_quantity = take
    policy._home_pending_quantities[signature] = take
    policy._home_withdrawal_queued = True


def relief_take_key(policy: Any, snapshot: Any, relief: Any) -> str | None:
    """The full-Home relief's own take of its identification means from the Home's shelves.

    The relief owns a full Home's page (policy ``_choose_key``: the Home page is handed to
    ``_home_full_relief_key`` while a relief exists) and waits there for a carried source
    (``awaiting_identification_source``).  When the Home itself holds the *Identify*
    (``source_available`` "home"), that wait is this take: the page leaves with the working
    stack bound and the entrance composes the withdrawal.  n1-a life-550 2026-12-22 00:30:24 and
    00:30:26: the town end bound the stack and walked back, both Home pages answered
    ``policy:none-store-exit`` because the relief waited and no other owner was asked."""
    if not getattr(relief, "awaiting_identification_source", False):
        return None
    # The full answer, not the relief's normal one: n1-a 550 carried an Identify staff (a normal
    # source), so the relief stopped waiting, found no backlog piece its staff identifies fully
    # (``_identification_need_met_now``) and waited again on every page.
    if source_available(policy, snapshot, full=True) != "home":
        return None
    stack = home_stock(policy)[0]
    take = home_missing(policy, snapshot, stack)
    from hengbot.item_identity import same_memory
    bound = policy._home_pending_item
    if bound is None or not same_memory(bound, policy._item_signature(stack)):
        if bound is not None or policy._home_pending_batch or take <= 0:
            return None
        from hengbot import home_take_admission
        from hengbot.town_pack_budget import home_take_fits
        if (not home_take_fits(snapshot, stack, take, policy=policy, batch_slots=1)
                or not home_take_admission.admit(policy, snapshot, stack, take)):
            return None
        bind_working_stack(policy, stack, take)
    from hengbot.model import STORE_HOME
    if snapshot.store is None or snapshot.store.store_type != STORE_HOME:
        # Outside, the entrance composer withdraws the bound take (the relief waits).
        return None
    policy._request_store_trip(STORE_HOME, "home-visit")
    print(f"<home-identify-backlog> relief-take take={policy._home_pending_quantity}", flush=True)
    return policy._home_full_leave_key("home:full-identify-backlog-take")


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
               and not owned.item.fully_known and not owned.sold_unread)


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


# Whether the last complete Home catalogue, or a deposit of the bot after it, held *Identify*.
SEEN = "_home_star_identify_seen"


def keep_seen(policy: Any) -> None:
    """A complete Home catalogue was adopted (policy_home ``_adopt_home_catalogue``)."""
    setattr(policy, SEEN, bool(home_stock(policy)))


def note_deposits(policy: Any, snapshot: Any, signatures) -> None:
    """A posted Home deposit carries *Identify* (beside departure_shed ``note_deposits``)."""
    if any(is_star_identify(item) and policy._item_signature(item) in signatures
           for item in snapshot.inventory):
        setattr(policy, SEEN, True)


def home_holds(policy: Any, snapshot: Any) -> bool:
    """This town's Home holds *Identify*: by the current catalogue, else as last seen (``SEEN``).

    Any Home mutation discards the catalogue (policy_home ``_invalidate_home_observation``) until
    the next ``~9``."""
    if not policy._current_town_has_home(snapshot):
        return False
    if policy._home_knowledge_current:
        return bool(home_stock(policy))
    return bool(getattr(policy, SEEN, False))


def home_serves(policy: Any, snapshot: Any) -> bool:
    """The live need is *Identify* and the Home holds it: the Home's take answers the need
    (policy_home ``_queue_home_identification_source``), not the Alchemist.

    Not a full Home, whose working stack ``room_work_key`` takes, and not a Home this visit has
    no attempt left for (policy_shop ``_rearm_town_store_for_new_work`` refuses it): the need then
    goes to the Alchemist and its deferral."""
    visit = getattr(policy, "_home_visit", None)
    return (policy._identification_need == "full" and home_holds(policy, snapshot)
            and not policy._home_is_full(snapshot)
            and (visit is None or visit.attempts_used < visit.attempt_limit)
            and policy._home_claim_uncomposable_signature is None)


def purchase_wanted(policy: Any, snapshot: Any) -> bool:
    """The one answer to "does a shop's *Identify* serve this character": a full identification is
    owed, the pack holds no scroll and the Home does not answer (a live need: ``home_serves``; the
    backlog alone: ``home_holds`` with room, a full Home's stack being ``room_work_key``'s).

    n1-a life-550 2026-12-31 12:09-12:12: the departure's shed put the scrolls at Home, the
    Alchemist's buy asked the pack alone (the rung, a stale Home) and bought them again, four
    times in one visit (19 scrolls, 32,387 gold) with 339 on the Home's shelves."""
    if (not policy._full_identification_purchase_wanted()
            or policy._carried_identification_source(snapshot, full=True) is not None):
        return False
    if policy._identification_need == "full":
        return not home_serves(policy, snapshot)
    return policy._home_is_full(snapshot) or not home_holds(policy, snapshot)


def first_home_stack(policy: Any, item: Any, stock: list) -> bool:
    """``item`` is a row of the Home's first *Identify* stack's kind: the take is asked by kind.

    The Home's *Identify* stands in several rows of one signature (99, 99, 17), and the take's
    composer resolves the bound signature to its own row (policy_home
    ``_atomic_home_withdraw_dispatch_key``), not always the first one.  Identity with the first
    row refused that take as an ordinary one against the pack reserve: n1-a life-550 2026-12-22
    07:55 (one free slot) bound the working stack, walked back to the Home and never withdrew it.
    """
    return item is stock[0] or policy._item_signature(item) == policy._item_signature(stock[0])


def home_missing(policy: Any, snapshot: Any, item: Any) -> int:
    """The *Identify* a Home take of ``item`` (a Home shelf stack) brings for the backlog.

    Only for a full Home with a backlog and no carried *Identify*, only the first Home stack,
    and at most ``WORKING_STACK`` (or the backlog when smaller)."""
    if not is_star_identify(item):
        return 0
    stock = home_stock(policy)
    if not stock or not first_home_stack(policy, item, stock) or not policy._home_is_full(snapshot):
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


def round_trip_identify(policy: Any, snapshot: Any, shelf_stock: tuple) -> list:
    """The full-Home relief's shelf pieces owing identification that the carried means identifies
    now, each taken in one free pack slot: [(the piece, its shelf row)].

    For a pack the reserve binds (item_fate ``home_take_blocked``) whose carried stacks have no
    sale, destruction or identification left (policy_home ``_home_full_relief_choice``).  n1-a
    life-550 2026-12-22 06:15: 21 of 23 slots carried, the Home 240 of 240 with 143 pieces owing
    *Identify*, five *Identify* scrolls carried; the relief looked at the pack only, closed, and
    the visit departed with two free slots ("pack-full" a few hundred game turns after each
    landing).  Owner 11-03 「鑑定できない訪問では取り出さない」 holds: only a piece the carried
    means identifies now (item_fate ``can_identify_now``) is taken."""
    from hengbot import item_fate
    from hengbot.town_pack_budget import round_trip_fits
    if not policy._home_is_full(snapshot):
        return []
    deferred = policy._deferred_home_items
    found = []
    for item in shelf_stock:
        if policy._item_signature(item) in deferred:
            continue
        candidate = policy._home_full_discard_candidate(snapshot, item, identify=True)
        if (candidate is not None and item_fate.can_identify_now(policy, snapshot, candidate)
                and round_trip_fits(snapshot, item, item.count)
                and round_trip_weight_departs(policy, snapshot, item)):
            found.append((candidate, item))
    return found


def round_trip_weight_departs(policy: Any, snapshot: Any, item: Any) -> bool:
    """The round trip's weight is tolerated as every round trip's (overweight_departure
    ``addition_departs``: no speed lost)."""
    from hengbot import overweight_departure
    return overweight_departure.addition_departs(
        policy, snapshot, max(0, item.weight) * max(1, item.count))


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
    walks = getattr(policy, "_home_identify_room_epoch", None)
    walked = walks[1] if isinstance(walks, tuple) and walks[0] == epoch else 0
    if epoch is not None and walked >= ROOM_WORK_WALKS:
        # A bounded number of walks back per town visit: a Home page that then composes
        # nothing (the take refused, the page observed with no operation) departs as before.
        return None
    stack = home_stock(policy)[0]
    take = home_missing(policy, board, stack)
    if (take <= 0 or not home_take_fits(board, stack, take, policy=policy, batch_slots=1)
            or not home_take_admission.admit(policy, board, stack, take)):
        return None
    bind_working_stack(policy, stack, take)
    policy._rearm_town_store_for_new_work(STORE_HOME)
    if not policy._ensure_home_visit_request(board):
        return None
    step = policy._shopping_approach_step(board, STORE_HOME, requester="home-visit")
    if step is None:
        return None
    key = policy._shopping_approach_key(board, step, "shop:travel")
    if key is not None:
        policy.last_reason = "town:home-identify-backlog:travel-home"
        policy._home_identify_room_epoch = (epoch, walked + 1)
        print(f"<home-identify-backlog> room-work cause=home-identify take={take}", flush=True)
    return key


def dive_does_without(policy: Any, snapshot: Any, item: Any) -> bool:
    """Whether this dive can do without the *Identify* scrolls ``item`` (departure_shed): a charged
    Staff of Identify is carried for the finds, no carried piece waits for the scroll, no errand
    took it for a Home piece (``_identification_need``: n1-a life-550 2026-12-31 11:37:53-11:38:00
    took one scroll out and shelved it four times), and the Home has room, so its backlog needs no
    working stack (``source_available`` still finds the Home's)."""
    return (is_star_identify(item) and not policy._home_is_full(snapshot)
            and policy._identification_need != "full"
            and any(staff.charges > 0 for staff in policy._carried_identify_staves(snapshot))
            and not any(policy._identification_flow_owns(piece) for piece in snapshot.inventory))
