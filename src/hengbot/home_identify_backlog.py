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
    """The Home pieces known but owing *Identify* (policy_home ``_home_full_identify_targets``)."""
    return len(policy._home_full_identify_targets())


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
