"""The permanent max HP row of the depth gates: 800 from Angband 80F (supervisor 2026-12-20).

The owner's decision of 2026-12-20 「80階以降の門に、レベルか最大HPの下限を足す」 left the kind and the
value to the supervisor's measurement; the row, its value and the measurement are at
policy_constants ``MAX_HP_GATE_DEPTH`` / ``MAX_HP_GATE_MINIMUM``.

The row is one more label of the one depth-gate answer (policy_constants ``required_depth_gates``
adds ``MAX_HP_GATE_LABEL`` from 80F; policy_observation ``_missing_required_abilities`` discards it
when ``met``), so every reader of that answer -- the stairs, the recall landing and the town
departure, the alternate destination, the no-depth-progress count, the conquest target's
``depth_gated``, the finale's conditions -- reads it.  Short of it the character is held as the
speed rows hold one (``ceiling``: the floor above the row, angband_cap ``board_ceiling``): Angband's
cap is 79F, no stair passes it, a deeper saved recall depth is reset there (the reset-recall
question and the Scroll of Reset Recall), and a floor past it started without the row is left by
the ordinary ``resist-gap`` town return (policy_town ``_should_start_town_return``), the way a
required ability lost at depth is left.

What lowers the permanent max HP and can be restored (a drained CON, the experience drained below
a level) is restored by the town's existing paths (policy_shop ``_restore_potion_purchase``,
experience_restore); the row is read again on every board, so the hold ends with the restore.

The one exception (MAINTAINABILITY.md 2, 「満たせない条件で止まらない」): a character at the
maximum level whose CON is not drained cannot raise its max HP any further (``exempt``); the row
does not apply to it and it goes on as before.  The record (max_hp_gate_record) names the pass.
"""
from __future__ import annotations

from hengbot import permanent_max_hp
from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy_constants import MAX_HP_GATE_DEPTH, MAX_HP_GATE_MINIMUM

# The stat whose drain lowers the max HP (player-status.cpp update_max_hitpoints: the CON's
# adj_con_mhp bonus; bot-json-output's ``drained_stats`` names).
HP_STAT = "con"


def _max_level() -> int:
    from hengbot.realm_spells import PY_MAX_LEVEL  # the game's PY_MAX_LEVEL, read in one place

    return PY_MAX_LEVEL


def exempt(snapshot) -> bool:
    """The row cannot be met by growing: the maximum level, the permanent max HP short of the
    row, and no drained CON to restore (a drained experience is below the maximum level)."""
    player = snapshot.player
    return (int(player.level) >= _max_level()
            and permanent_max_hp.permanent_max_hp(player) < MAX_HP_GATE_MINIMUM
            and HP_STAT not in tuple(player.drained_stats or ()))


def met(snapshot) -> bool:
    """The row is met: the permanent max HP (timed additions left out) reaches the minimum, or the
    row does not apply (``exempt``)."""
    return (permanent_max_hp.permanent_max_hp(snapshot.player) >= MAX_HP_GATE_MINIMUM
            or exempt(snapshot))


def ceiling(snapshot) -> int | None:
    """The deepest Angband floor the row admits (the floor above it), or None when it is met."""
    return None if met(snapshot) else MAX_HP_GATE_DEPTH - 1


def holding(snapshot) -> bool:
    """The row holds the character back: unmet, and Angband's saved recall depth (or the floor
    stood on in Angband) has reached the ceiling's floor.  Read by the record only."""
    return not met(snapshot) and reached_ceiling(snapshot)


def reached_ceiling(snapshot) -> bool:
    """Angband's saved recall depth, or the Angband floor stood on, is at the floor above the row
    or deeper (where the row starts to matter).  Read by the record only."""
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    try:
        saved = int(depths.get(DUNGEON_ANGBAND, 0) or 0)
    except (TypeError, ValueError):
        saved = 0
    floor_key = getattr(snapshot, "floor_key", None)
    here = (int(floor_key[1]) if floor_key and floor_key[0] == DUNGEON_ANGBAND
            and not getattr(snapshot, "in_town", True) else 0)
    return max(saved, here) >= MAX_HP_GATE_DEPTH - 1
