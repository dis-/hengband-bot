"""The level row of Angband 45-49F: Lv37 while the 50F row is unmet (supervisor 2026-12-20).

The value and its measurement are at policy_constants ``LEVEL_GATE_DEPTH`` /
``LEVEL_GATE_MINIMUM``.  The row is Angband's alone (the other dungeons' 30-49F measured a quarter
of the hazard), so it is read where the depth-gate answer meets the dungeon: Angband's ceiling
(angband_cap ``board_ceiling``: 44F while the row holds; the cap, the stairs, the no-depth-progress
count, the recall-depth reset question and the Scroll of Reset Recall read it) and the gaps of an
Angband landing or floor past it (angband_cap ``landing_gaps`` / ``climb_gaps``: ``gaps`` adds
``LEVEL_GATE_LABEL`` on 46-49F; 45F, the floor one past the ceiling, is climbed from as the other
ceilings' floor is).  So the town's destination gates refuse an Angband recall landing on 46-49F
(the town then resets the depth by the scroll, or takes another dungeon as for any gate), and a
floor of 46-49F stood on starts the ordinary ``resist-gap`` town return.

Not held (``holds`` False): Lv37 or more, or the 50F row met (the character goes on to 50F+ as
before).  A level drained below 37 is restored by experience_restore; the row is read again on
every board.  No unmeetable case: the level grows on the floors the cap leaves open.
"""
from __future__ import annotations

from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy_constants import LEVEL_GATE_DEPTH, LEVEL_GATE_LABEL, LEVEL_GATE_MINIMUM


def holds(policy, snapshot) -> bool:
    """Below Lv37 with the 50F row unmet (the worn kit; in town also a carried or Home piece the
    visit's target wears, the town's destination reading)."""
    if int(snapshot.player.level) >= LEVEL_GATE_MINIMUM:
        return False
    return bool(policy._missing_required_abilities(
        snapshot, DEEP_FLOOR_DEPTH, owned=bool(getattr(snapshot, "in_town", False))))


def ceiling(policy, snapshot) -> int | None:
    """The deepest Angband floor the row admits (the floor above it), or None when not held."""
    return LEVEL_GATE_DEPTH - 1 if holds(policy, snapshot) else None


def gaps(policy, snapshot, dungeon_id: int, depth: int) -> frozenset:
    """The row's label for an Angband floor of 46-49F while held: past the ceiling's floor and
    its one climbed floor (45F); the 50F+ floors are the 50F row's."""
    if (dungeon_id != DUNGEON_ANGBAND
            or not LEVEL_GATE_DEPTH < depth < DEEP_FLOOR_DEPTH
            or not holds(policy, snapshot)):
        return frozenset()
    return frozenset({LEVEL_GATE_LABEL})


def reached_ceiling(snapshot) -> bool:
    """Angband's saved recall depth, or the Angband floor stood on, is 44F or deeper.  Read by
    the record only."""
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    try:
        saved = int(depths.get(DUNGEON_ANGBAND, 0) or 0)
    except (TypeError, ValueError):
        saved = 0
    floor_key = getattr(snapshot, "floor_key", None)
    here = (int(floor_key[1]) if floor_key and floor_key[0] == DUNGEON_ANGBAND
            and not getattr(snapshot, "in_town", True) else 0)
    return max(saved, here) >= LEVEL_GATE_DEPTH - 1
