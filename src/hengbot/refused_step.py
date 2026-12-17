"""A dungeon decision whose chosen step the warning gate refused falls through to the idle layer.

``_step_toward``'s warning gate (policy_navigation) answers WAIT (``warning:blocked-step``) for
a step onto a cell a TR_WARNING prompt was refused on while a movement supply remains.  Every
dungeon step producer is meant to leave such a cell out while choosing (``_warning_step_refused``),
so the WAIT is not reached; a producer that misses it chooses the same cell on every board and the
WAIT repeats until the loop detector.  n1-e life-014 (Yeek cave 11F, 2026-12-17 11:19, turns
848651-848996): at (49,49) with the eight neighbours refused by trap warnings, the absorbed
Trap/Door Destruction beamed the trap off (48,50) for sealed_loot's way to walled-in loot, and
from the next board sealed_loot's walk to its mapping spot (``_map_key``) chose (48,50), still
refused: every decision was this WAIT.  The restarts restored the refusals
(warning_cell_record) and chose it again within seconds.

The one answer for such a decision: the idle layer (``policy._town_idle_key``), the rung every
walker falls to when no walk is left -- the trap's search and crossing (``trap_warning.last_way_key``),
the sealed pocket's Stone to Mud, the wander off the vetoes, and the stuck escapes (the enclosure's
teleport, the walk to a stair, Recall).  Its own answer stands, the stuck streak included; a WAIT
it gives itself keeps the gate's reason.  Town and store boards keep the gate's WAIT: the town
has its own idle end (``town_end_key``) and the owner ruled the town case out (2026-08-03).
"""

from __future__ import annotations

from hengbot.policy_constants import WAIT_KEY

REASON = "warning:blocked-step"


def fall_through(policy, snapshot, key):
    """The decision's key: the idle layer's answer in place of the warning gate's WAIT."""
    if (key != WAIT_KEY or policy.last_reason != REASON or snapshot.in_town
            or getattr(snapshot, "store", None) is not None):
        return key
    answer = policy._town_idle_key(snapshot)
    if answer == WAIT_KEY and policy.last_reason in ("wait", REASON):
        policy.last_reason = REASON
        return key
    return answer
