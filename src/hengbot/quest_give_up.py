"""A fixed quest's floor given up by a plan: the one leave every plan's "nothing left to try" ends in.

Owner 2026-11-17 (verbatim): 「固定クエストの失敗処理（諦めて帰還）はそんなに手厚くしなくていい」.  A plan
that has tried every rung it has and still cannot finish the quest leaves the floor instead of
stopping the bot (MAINTAINABILITY.md rule 2: a stop only when a mechanism broke).  The quest fails:
leaving an incomplete ONCE quest fails it for good (src/dungeon/quest.cpp leave_quest_check), and
the life goes on from the town.

The leave (``leave_key``), the same for every plan that gives up:

 1. the floor is latched given up (policy ``_unviable_quest_floor``): the leave the ONCE quest's
    hold does not reverse (once_quest_recall ``_deliberate_leave``), so the plan's own key and the
    floor's hold hand the board to the return from here on;
 2. the return to town is started (return_start, trigger ``quest-unviable``, the unviable-quest
    return's own name);
 3. Word of Recall is read (once_quest_recall.read_key, ``deliberate``): no walk over the floor;
 4. with no readable scroll the floor's up stair or quest exit is walked to and taken; on a plan
    with throwing stands by the plan's own route, which keeps off the cells beside its live fixed
    targets (``_exit_step``).

Two plans use it: Q34's opening light that cannot be met (quest_opening_light) and the room sweep
whose stops, hunt and wake have nothing left to do (quest_sweep_end).  Each passes its own reasons.
"""

from __future__ import annotations

from hengbot import once_quest_recall, return_start
from hengbot.policy_constants import UP_STAIRS_KEY

# The return trigger the latch records (the unviable-quest return's own name, policy
# ``_latch_unviable_quest_return``).
TRIGGER = "quest-unviable"


def given_up(policy, snapshot) -> bool:
    """This floor was given up already (the latch of ``leave_key`` or of the unviable-quest return)."""
    return getattr(policy, "_unviable_quest_floor", None) == snapshot.floor_key


def leave_key(policy, snapshot, *, recall_reason: str, stairs_reason: str, walk_reason: str) -> str | None:
    """Give the quest floor up (module docstring); None while the recall counts down or when no way
    out is known (the floor's own hold answers that board)."""
    policy._unviable_quest_floor = snapshot.floor_key
    return_start.start(policy, TRIGGER)
    recall = once_quest_recall.read_key(policy, snapshot, recall_reason, deliberate=True)
    if recall is not None:
        return recall
    if snapshot.player.recalling:
        return None
    here = snapshot.grid_at(snapshot.player.position)
    if here is not None and _way_out(here):
        policy.last_reason = stairs_reason
        return UP_STAIRS_KEY
    step = _exit_step(policy, snapshot)
    if step is None:
        return None
    policy.last_reason = walk_reason
    return policy._step_toward(snapshot, step)


def _exit_step(policy, snapshot):
    """The first step to the nearest way out.  n1-b life-474 (Q34, 2026-12-28 21:04:44, CL4, HP 64/79):
    the plain route's first step from the stand [11,11] was [10,11], beside the death sword at [9,11]
    (speed +20, up to 90 a turn of blows), and the character died there."""
    profile = policy.approved_quest_strategy(snapshot.floor_key[2])
    if profile is None or not profile.engagement_plan.get("throwing_points"):
        return policy._nearest_goal_step(snapshot, _way_out)
    here = snapshot.player.position
    exits = sorted((grid.position for grid in snapshot.grids.values() if _way_out(grid)),
                   key=lambda cell: (here.distance_to(cell), cell.y, cell.x))
    return next((step for cell in exits
                 if (step := policy._quest_strategy_route_step(snapshot, profile, cell)) is not None),
                None)


def _way_out(grid) -> bool:
    """A cell the quest floor is left by: its up stair or its exit."""
    return bool(grid.has_up_stairs or grid.has_quest_exit)
