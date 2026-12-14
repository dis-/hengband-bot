"""Scrolls of Detect Traps for a 48F/49F landing the deep fall guard refuses only for detection.

Supervisor 2026-12-14 (within the owner's 2026-12-02 delegation of in-game specs; it restores
MAINTAINABILITY.md rule 2 for the landing gate tightened that day, it changes no owner rule):
when the town's recall landing is refused by ``deep_fall_guard.landing_refused`` only because no
usable trap detection is held, the town buys Scrolls of Detect Traps so the landing is admitted
and the floor is kept with the scroll, instead of the unsafe-recall fallback's Castle climb.

n1-d life-010 (Zombie Magic-Eater Lv34, INT 8): its absorbed Detect Traps fails 50% at INT index
5, so the gate refused Angband's 49F from 07:26 on (deep_fall_guard ``_absorbed_detection``) and
the fallback's Castle climb took it to the Castle's 47F, where it died at 16:48:12.  No bot code
bought the scroll: the Alchemist shelves it (store/articles-on-sale.cpp:367, BaseitemDefinitions
id 194, cost 35; 51 gold on n1-d's Alchemist page of 14:03, ten on the shelf).

One definition of "held and usable" (``deep_fall_guard.is_detect_traps_scroll``): a known, aware
scroll is counted by the gate (``holds_detection``) and read by the guard (``_detection_key``,
which also refuses the read while blind, confused or on an unlit grid: policy._can_read_scrolls,
the game's own refusals, a state of the board and not of the stock).

``CARRY_TARGET``: the reads one floor asks.  The guard reads before a walk leaves the detected
area (``key``: a walkable neighbour still CAVE_UNSAFE), at most once a place.  Detect Traps
covers DETECT_RAD_DEFAULT 30 in the game's distance (max + min / 2: an octagon of about 2,400
grids); a read taken at the edge of the detected area adds about half of it (1,200).  The
largest floor (MAX_HGT 66 x MAX_WID 198 = 13,068 grids) is covered in 11 such reads, plus the
arrival's own read: 12.  No recorded floor has a scroll read (none was carried before), so this
is the geometric bound, not a measurement.  When the stock runs out mid-trip ``holds_detection``
turns False and the guard's leave applies, as before.

What is bought and kept:

* ``scrolls_needed``: the town's recall destination (``_target_dungeon_id`` at its recall
  depth) is a landing the gate refuses without the scrolls (``deep_fall_guard.landing_refused`` with the
  scrolls left out: no *Destruction* means, no levitation, no rod, charged staff or reliable
  absorbed power) and every other destination gate admits (policy ``_recall_destination_safe``
  with the fall guard's detection assumed).  A character with a reliable detection buys none.
* ``scroll_purchase_units``: the shortage to ``CARRY_TARGET``, bounded by the gold above the full
  departure resupply (owner 2026-10-08, the optional purchases' reserve), never at the Black
  Market.  The Alchemist errand (``scroll_errand_store``) is tried once a visit
  (``_shelf_stop_tried``); a stock-out is bought in another town by the existing cross-town rules (owner 2026-11-17).
* Never a departure condition: without the scrolls the landing stays refused and the existing
  unsafe-recall fallback applies.  The procurement row (departure_readiness ``_extra_items``)
  reports the count.
* ``scroll_retained_count``: the carried scrolls up to the target are kept while the
  destination's landing needs them (the retention authority's ``RETENTION_BRANCH``).
"""

from __future__ import annotations

from types import SimpleNamespace

from hengbot import deep_fall_guard
from hengbot.item_reservation import purchase_funded
from hengbot.model import STORE_ALCHEMIST, STORE_BLACK, SV_SCROLL_DETECT_TRAP, TVAL_SCROLL

CARRY_TARGET = 12
BASE_COST = 35  # BaseitemDefinitions.jsonc id 194 「トラップ感知」, when the costs are not loaded
SCROLL = (TVAL_SCROLL, SV_SCROLL_DETECT_TRAP)
CATEGORY = "detect-traps"  # the town need and the purchase rung's category
RUNG = "tail:detect-traps"
RETENTION_BRANCH = "detect-traps-carry"
ROW_LABEL = "Detect Traps scrolls"


def scrolls_carried(snapshot) -> int:
    """The carried scrolls the gate counts and the guard reads."""
    return sum(item.count for item in snapshot.inventory
               if deep_fall_guard.is_detect_traps_scroll(item))


def _scroll_destination(policy, snapshot) -> tuple[int, int] | None:
    dungeon = policy._target_dungeon_id
    if dungeon is None or not policy._destination_allowed(snapshot, dungeon):
        return None
    return dungeon, policy._dungeon_entry_depth(snapshot, dungeon, via_recall=True)


def _scroll_exposed_destination(policy, snapshot) -> tuple[int, int] | None:
    """The destination whose landing the gate refuses with the scrolls left out."""
    destination = _scroll_destination(policy, snapshot)
    if destination is None or not deep_fall_guard.landing_refused(
            policy, snapshot, *destination, scrolls=False):
        return None
    return destination


def scrolls_needed(policy, snapshot) -> bool:
    """The scrolls are what the destination's landing lacks (the module docstring)."""
    destination = _scroll_exposed_destination(policy, snapshot)
    return destination is not None and bool(policy._recall_destination_safe(
        snapshot, destination[0], assume_detection=True))


def scroll_carry_target(policy, snapshot) -> int:
    return CARRY_TARGET if scrolls_needed(policy, snapshot) else 0


def scroll_shortage(policy, snapshot) -> int:
    held = scrolls_carried(snapshot)
    if held >= CARRY_TARGET:
        return 0  # nothing to buy: the destination's gates are not read
    return max(0, scroll_carry_target(policy, snapshot) - held)


def is_scroll_ware(item) -> bool:
    return (item.tval, item.sval) == SCROLL


def scroll_purchase_units(policy, snapshot, item) -> int:
    """Scrolls this shelf sells toward the target: the shortage, bounded by the gold above the
    full departure resupply (owner 2026-10-08); none at the Black Market or with the reserve's
    price unknown."""
    store = snapshot.store
    if not is_scroll_ware(item) or item.price <= 0 or (store is not None
                                                and store.store_type == STORE_BLACK):
        return 0
    short = scroll_shortage(policy, snapshot)
    if short <= 0:
        return 0
    reserve = policy._full_departure_resupply_reserve(snapshot)
    if reserve is None:
        return 0
    # The purse's one answer (item_reservation.purchase_funded: the Outpost fare too), keeping
    # the full departure resupply on top of it.
    units = int(min(short, item.count))
    while units > 0 and not purchase_funded(policy, snapshot, item, units, keep=reserve):
        units -= 1
    return int(units)


def scroll_errand_store(policy, snapshot) -> int | None:
    """The Alchemist, short of the scrolls with the gold above the full departure resupply
    buying one (``purchase_funded``) at the remembered shelf row's price (else a row at the base
    cost), once a visit; else None."""
    if policy._shelf_stop_tried(snapshot, STORE_ALCHEMIST, CATEGORY):
        return None
    if scroll_shortage(policy, snapshot) <= 0:
        return None
    reserve = policy._full_departure_resupply_reserve(snapshot)
    if reserve is None:
        return None
    page = getattr(policy, "_town_supplier_stock", {}).get(STORE_ALCHEMIST)
    rows = [item for item in page.items
            if is_scroll_ware(item) and item.price > 0] if page is not None else []
    row = min(rows, key=lambda item: item.price) if rows else SimpleNamespace(
        tval=TVAL_SCROLL, sval=SV_SCROLL_DETECT_TRAP, count=1,
        price=policy._baseitem_costs.get(SCROLL) or BASE_COST)
    return STORE_ALCHEMIST if purchase_funded(policy, snapshot, row, 1, keep=reserve) else None


def scroll_retained_count(policy, snapshot, item) -> int:
    """The carried scrolls up to the target while the destination's landing needs them."""
    if (not deep_fall_guard.is_detect_traps_scroll(item)
            or _scroll_exposed_destination(policy, snapshot) is None):
        return 0
    return int(min(item.count, CARRY_TARGET))


def scroll_procurement_items(policy, snapshot) -> list[tuple[str, int, int]]:
    """The procurement row (label, carried, target) while the scrolls are needed."""
    target = scroll_carry_target(policy, snapshot)
    return [(ROW_LABEL, scrolls_carried(snapshot), target)] if target else []
