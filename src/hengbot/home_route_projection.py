"""The decision row's ``home_route_projection``: the town's Home route as the row records it.

Record only (the decision row's ``equipment_optimization`` block, policy
``equipment_optimization_state``); no decision reads it.

In town policy ``equipment_optimization_state`` computes it inline (the town-work data proof
reads its calls there as observer data): whether a Home goal or an equipment-work need is
pending, the Home visit bounds and the town plan's projection.

In the dungeon it is not computed (supervisor 2026-12-18, dungeon-facts-1218): the two
enumerations of the town's needs (``_home_owner_goal_pending`` and
``_enumerate_live_store_claims``) were about three quarters of a dungeon decision's row
facts, and nothing acts on the Home route there.  Every field is then None and
``not_computed`` names the reason (``NOT_COMPUTED_IN_DUNGEON``), so a reader cannot take the
row for "no Home work pending".
"""
from __future__ import annotations

# The row's value of ``not_computed`` for a dungeon board.
NOT_COMPUTED_IN_DUNGEON = "dungeon"
FIELDS = (
    "home_owner_goal_pending",
    "equipment_work_need_present",
    "equipment_work_home_route_available",
    "outstanding_equipment_work",
    "town_plan_exhausted",
    "home_approach_fails",
    "home_visit_limit",
    "home_unsatisfied_passes",
    "home_blocked",
    "projection",
)


def dungeon_row() -> dict[str, object]:
    """The row's ``home_route_projection`` on a dungeon board: every field None, and why."""
    return {**dict.fromkeys(FIELDS), "not_computed": NOT_COMPUTED_IN_DUNGEON}
