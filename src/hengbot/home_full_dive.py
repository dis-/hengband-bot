"""While the Home is full, the dive is not ended for the pack, and loot it has no room for stays.

n1-a life-550 2026-12-22 12:04-12:23 (Amberite Chaos-Warrior Lv50, build 5598f51d5, Home 240 of
240 with about 140 pieces unidentified): six round trips in eighteen minutes.  The dives at
Angband 58-60F lasted one or two minutes and ended for the pack ("pack-full" with 0 free, or the
pickup of one unidentified ring that filled the last slot), while the town sold one or two pieces
a visit and deposited as many back: the town could not take what the dive brought, and each
visit rebought Potions of Resistance (gold 166k -> 121k).

The rule (coordinator 2026-12-22, game-rule decision A):
- While the Home is known full (``applies``: in the dungeon, policy ``_equipment_home_full``,
  the last Home page of the town visit or its census), the pack does not end the dive: dive_haul
  ``filled_pack`` (the one answer of the pack-full return and of the full pack's stairs) answers
  no.  Every other return line stays.
- A floor pile that would take a new pack slot is not picked up and not walked to
  (``kept_out``), unless it holds a must-take kind (``must_take``: the hunted Ring of Speed, or a
  kind that closes a required ability or the *Destruction* means of the next floor, hunt_items
  ``must_take_kind``).  A pile whose objects all join carried stacks (or gold) stays loot.
  Asked by the three loot owners: the pickup underfoot (policy ``_current_floor_item_key``), the
  loot candidates (policy_identification ``_loot_candidates``: seek-loot, the full-pack exchange
  and the kill drops) and the *Destruction* fetch (destruction_loot ``_wanted``).
- A floor artifact is not told apart: the found-item rows carry kinds, not artifact names.
"""
from __future__ import annotations

from typing import Any

from hengbot.model import TVAL_GOLD


# The Home rows left at which it still counts as full for the dive: n1-a life-550 2026-12-22
# 14:47-14:55 stood at 238-240 of 240 (a piece sold, another deposited), read as "not full" at 239
# and ended its dives for the pack again.
NEAR_FULL_ROWS = 3


def home_near_full(policy: Any, snapshot: Any) -> bool:
    """The Home is full or within ``NEAR_FULL_ROWS`` rows of it (page, visit fact or census)."""
    from hengbot import home_cap
    if policy._equipment_home_full(snapshot):
        return True
    fact = policy._home_capacity_fact()
    if fact and fact[1] > 0 and fact[0] >= fact[1] - NEAR_FULL_ROWS:
        return True
    return bool(policy._home_knowledge_current
                and len(policy._home_knowledge_items) >= home_cap.HOME_CAPACITY - NEAR_FULL_ROWS)


def applies(policy: Any, snapshot: Any) -> bool:
    """In the dungeon, with the Home known full or nearly so (the town cannot take the dive's loot)."""
    if getattr(snapshot, "in_town", True):
        return False
    return home_near_full(policy, snapshot)


def _new_slots(snapshot: Any, position: Any) -> int:
    """Pack slots a pickup of the pile on ``position`` takes: the shown pile less the objects that
    join carried stacks (town_pack_budget ``pile_slots``), else every non-gold found item."""
    from hengbot.town_pack_budget import pile_slots
    grid = snapshot.grids.get(position) if getattr(snapshot, "grids", None) else None
    if grid is not None and grid.object_count > 0:
        return pile_slots(grid, snapshot)
    row = next((row for row in getattr(snapshot, "found_items", None) or ()
                if (row[0], row[1]) == (position.y, position.x)), None)
    if row is None:
        return 0
    return sum(tval != TVAL_GOLD for tval in row[3:])


def must_take(policy: Any, snapshot: Any, position: Any) -> bool:
    """The pile on ``position`` holds a must-take kind (hunt_items ``must_take_pile``)."""
    from hengbot import hunt_items
    return hunt_items.must_take_pile(policy, snapshot, position)


def kept_out(policy: Any, snapshot: Any, position: Any) -> bool:
    """The pile on ``position`` is left: the Home is full, it takes a new slot, nothing in it is a
    must-take kind."""
    if not applies(policy, snapshot):
        return False
    if _new_slots(snapshot, position) <= 0:
        return False
    return not must_take(policy, snapshot, position)
