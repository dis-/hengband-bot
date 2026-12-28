"""The town makes the pack's room: the carried stacks this dive can do without wait at Home.

Owner 2026-12-28 (verbatim): 「荷物満杯が問題なら解消する工夫をすること」.  n1-a life-550 (finale funds'
dives, 2026-12-28 06:03-06:43) left the town 21 times with 19 or 20 of 23 stacks, every one kept by
an owner; ten of the dives ended for ``pack-full``, and the visit's equipment swaps stayed
``pack-space-required`` on every departure.

While a town board has fewer free slots than ``MIN_FREE_PACK_SLOTS``, as many stacks as the shortage
go to the Home through the ordinary deposit, after every stack the ordinary deposits shelve
(policy_home ``_find_home_deposit_on``).  Nothing is sold or destroyed.  Which stack may go is asked
of its owner, "can this dive do without it?" (``QUESTIONS``, the cheapest to miss first); a stack no
owner answers for stays.  Without room the visit departs as before (the forced departure).

The shed stack is not taken out again in the visit: home_round_trip ``take_refused``, the one place.

The finale's tidy step (finale_prep ``releases``) picks its own candidates through the same
``chosen``; while the preparation runs its question (finale_use ``claim``) is the only one.
"""
from __future__ import annotations

from hengbot.policy_constants import MIN_FREE_PACK_SLOTS

# [(owner, item name)]: what the town visit's deposits shed, until the next dive starts.
STATE = "_departure_shed"

IDENTIFY_STAFF = "spare-identify-staff"
FOOD = "spare-food"


def _questions():
    from hengbot import (ammo_carry, destruction_means, food_supply, home_identify_backlog,
                         town_pack_headroom)
    return (("destruction-scroll", destruction_means.dive_does_without),
            (FOOD, food_supply.dive_does_without),
            ("star-identify", home_identify_backlog.dive_does_without),
            (IDENTIFY_STAFF, town_pack_headroom.dive_does_without),
            ("ammunition", ammo_carry.dive_does_without))


def home_merges(policy, item) -> bool:
    """The deposit joins a Home stack (it takes no Home row)."""
    from hengbot.pack_carry import _merges
    return any(_merges(stack, item) for stack in policy._home_knowledge_items or ())


def chosen(policy, candidates, short: int) -> list:
    """The first ``short`` of ``candidates`` the Home holds: a merging one takes no Home row, the
    others its free ones."""
    from hengbot.home_cap import HOME_CAPACITY
    free = HOME_CAPACITY - len(policy._home_knowledge_items or ())
    found = []
    for item in candidates:
        if len(found) >= short:
            break
        if not home_merges(policy, item):
            if free <= 0:
                continue
            free -= 1
        found.append(item)
    return found


def _dispensable(policy, snapshot) -> list:
    """[(owner, stack)] in the shed order."""
    from hengbot import home_round_trip
    free_to_go = [item for item in snapshot.inventory
                  if not home_round_trip.deposit_refused(policy, item, snapshot)
                  and not policy._equipment_transaction_owns_item(item)
                  and policy._item_signature(item) not in policy._home_rejected_deposits
                  and policy._item_signature(item) not in policy._home_pending_batch
                  and item.slot not in {policy._home_pending_slot, policy._pending_disposal_slot}]
    return [(owner, item) for owner, question in _questions() for item in free_to_go
            if question(policy, snapshot, item)]


def short(snapshot) -> int:
    from hengbot.town_pack_budget import free_slots
    return max(0, MIN_FREE_PACK_SLOTS - free_slots(snapshot))


def _shed(policy, snapshot) -> list:
    """[(owner, stack)]: this board's shed."""
    from hengbot import finale_prep, town_pack_headroom
    if (snapshot is None or not snapshot.in_town or short(snapshot) <= 0
            or finale_prep.running(policy)
            or not town_pack_headroom.eligible(policy, snapshot)):
        return []
    asked = _dispensable(policy, snapshot)
    picked = chosen(policy, [item for _owner, item in asked], short(snapshot))
    return [(owner, item) for owner, item in asked if any(item is stack for stack in picked)]


def shed_stacks(policy, snapshot) -> list:
    """The stacks this town board sheds, in order."""
    return [item for _owner, item in _shed(policy, snapshot)]


def releases_item(policy, snapshot, item) -> bool:
    """The whole stack ``item`` is one of the shed (policy_home ``_home_deposit_quantity``)."""
    return any(stack.slot == item.slot
               and policy._item_signature(stack) == policy._item_signature(item)
               for stack in shed_stacks(policy, snapshot))


# -- the visit's record -------------------------------------------------------------

def note_deposits(policy, snapshot, signatures) -> None:
    """The composed deposits' stacks the shed gave (beside home_round_trip ``note``)."""
    given = [(owner, item.name) for owner, item in _shed(policy, snapshot)
             if policy._item_signature(item) in signatures]
    if given:
        setattr(policy, STATE, [*visit_shed(policy), *given])


def visit_shed(policy) -> list:
    """[(owner, item name)] this town visit shed."""
    return list(getattr(policy, STATE, None) or ())


def identify_target_gives_way(policy, snapshot) -> bool:
    """The Identify staves' charge target gives way until the next visit (policy_supply
    ``_identify_staff_ready``): this visit shed a staff, so none is bought or taken in its place; or
    it shed another stack, and one more staff would take the room that made (n1-a life-550
    2026-12-28 06:39, simulated: a staff of 12 charges bought beside one of 19 left four slots)."""
    from hengbot.town_pack_budget import free_slots
    shed = visit_shed(policy)
    return any(owner == IDENTIFY_STAFF for owner, _name in shed) or (
        bool(shed) and free_slots(snapshot) <= MIN_FREE_PACK_SLOTS)


def food_shed(policy) -> bool:
    """This visit shed its spare food: the purchase target's margin gives way until the next visit
    (policy_supply ``_supply_ledger``), so the shed asks for no purchase in its place."""
    return any(owner == FOOD for owner, _name in visit_shed(policy))


def record_dive_start(policy, snapshot) -> None:
    """The dive's first board: the free slots it left the town with, and what the visit shed, which
    is then forgotten.

    ``gold`` and ``last_return_trigger`` (the dive before) make the gold per dive and the dives
    ended by the pack readable from the rows alone."""
    policy._record_departure_event(snapshot, {
        "outcome": "dive-start", "gold": snapshot.player.gold,
        "destination_dungeon": snapshot.floor_key[0], "destination_depth": snapshot.dungeon_level,
        "last_return_trigger": getattr(policy, "_last_return_trigger", None)})
    setattr(policy, STATE, None)
