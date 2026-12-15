"""The one answer to "may this item be added to the pack, and which kit does the weight keep?"
(MAINTAINABILITY.md 3, review 2026-12-15).

Three facts make the answer, and they are read here only (scripts/weight_halt_lint.py
``limit_read_findings`` fails a new private read of the limit elsewhere):

* the raw limit and the carried weight (policy ``_inventory_weight_limit`` / ``_inventory_weight``:
  player/player-status.cpp:2556-2563, ``adj_str_wgt[STR] * 50`` tenths of a pound);
* the kit the weight keeps (``weight_kit_categories``): the departure-blocking town needs an item
  supplies (policy_town ``_cross_town_item_categories``, the need registry's ``departure_blocking``)
  and the mining kit while a mining set is open or about to open (spare_gear ``mining_kit_piece`` /
  ``mining_planned``).  The weight relief holds the same kit (policy_home ``_weight_deposit_holds``
  ``required-supply:``) and departs with its load by the ladder (overweight_departure);
* the ladder itself (overweight_departure ``addition_departs``, the one weight answer of a town
  acquisition): no speed lost up to the tolerated weight, the relief's shed above it.

Why one place: n1-a life-547 2026-12-15 13:11 walked Yeek 1F with Treasure Detection and no
digger.  The relief held the Home's shovel as the open set's kit, while the take of it asked the raw
limit (174.8 lb of 175.0 lb) and was refused, so the set settled to the diggerless scavenge.  The
same split held for every required supply (Word of Recall, Cure Critical Wounds, food, light...):
the relief kept it over the limit, the acquisition under the limit refused it.  Where the readers
disagreed, the answer keeps the required kit: it is weighed by the ladder in town.
"""
from __future__ import annotations

from typing import Any

from hengbot import overweight_departure, spare_gear
from hengbot.model import TVAL_LITE

# The relief's hold names a category by its family (``identification-source:full`` ->
# ``identification-source``; ``stat-restore:str`` -> ``stat-restore``), as the need registry does.
_FAMILY_PREFIXES = ("identification-source:", "stat-restore:")


def weight_kit_categories(policy: Any, snapshot: Any, item: Any) -> set[str]:
    """The departure-blocking town needs ``item`` supplies: the kit the weight keeps.

    The item's own categories (policy_town ``_cross_town_item_categories``, with the family of a
    ``identification-source:`` / ``stat-restore:`` category), and while a mining set is open or
    about to open the mining kit (``fundraising-detection`` / ``fundraising-digger``:
    spare_gear ``mining_kit_piece``) and its light (``fundraising-light``).  Only the categories the
    need registry marks ``departure_blocking`` count.  The relief's holds add the carried quest
    force and drop a digger the plan does not reserve (policy_home ``_weight_deposit_holds``)."""
    blocking = {spec.category for spec in policy._town_need_registry() if spec.departure_blocking}
    categories = set(policy._cross_town_item_categories(item))
    categories.update(category.split(":", 1)[0] for category in tuple(categories)
                      if category.startswith(_FAMILY_PREFIXES))
    if spare_gear.mining_kit_piece(policy, snapshot, item):
        if item.is_treasure_detection_scroll:
            categories.add("fundraising-detection")
        if item.is_digging_tool:
            categories.add("fundraising-digger")
    if item.tval == TVAL_LITE and spare_gear.mining_planned(policy, snapshot):
        categories.add("fundraising-light")
    return categories & blocking


def weight_kit_protected(policy: Any, snapshot: Any, item: Any) -> bool:
    """Whether the weight keeps ``item`` as required kit (``weight_kit_categories``)."""
    return bool(weight_kit_categories(policy, snapshot, item))


def weight_addition_admitted(policy: Any, snapshot: Any, item: Any, *,
                             quantity: int | None = None) -> bool:
    """Whether ``quantity`` of ``item`` (its whole stack when None) may be added to the pack.

    Under the raw limit an addition must stay within it, except the required kit in town
    (``weight_kit_protected``): the relief holds it, so its load departs by the relief's ladder.
    Over the raw limit no addition makes the overload (the town's shedding owns that), but the
    load after it must still depart by the ladder (overweight_departure ``addition_departs``;
    n1-a life-546 2026-12-01, the halt of 190.1 lb on a 180.0 lb limit)."""
    limit = policy._inventory_weight_limit(snapshot)
    if limit is None:
        return True
    current = policy._inventory_weight(snapshot)
    added = max(0, item.weight) * max(1, item.count if quantity is None else quantity)
    if current > limit or (snapshot.in_town and weight_kit_protected(policy, snapshot, item)):
        return overweight_departure.addition_departs(policy, snapshot, added, item=item)
    return current + added <= limit
