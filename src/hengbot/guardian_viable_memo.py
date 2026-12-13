"""The guardian duel's verdict (policy_quest ``_guardian_fight_viable``), remembered per kit.

Since 2026-12-13 (df6d67cd2d, "Count the absorbed attack in the guardian duel projection") each
action of the duel is the stronger of the main hand and the adjacent chooser's answer
(me_ranged_first ``best_expected``), so a strong kit passes the 20-attack cap and the projection
goes on to the guardian's damage over the fight (``_unique_fight_projection``: one threat
prediction per Healing dose tried), for every guardian the conquest selection
(``_conquest_target``, every entered dungeon) and the guardian floor checks ask, in the decision
and again in the decision row's facts (cli ``_capture_decision_facts``, whose writes into the
policy are discarded).  The live bots' decision rose from 163-190 ms to 341 ms (n1-c, Angband 90F,
facts 18-31 ms to 215 ms) after that build.

The verdict reads the duel board alone: the guardian's static race data and the player at full HP
with the kit as it is, never the floor's grids or monsters (the duel board replaces them), and
the turn only where ``strength_signature`` takes it.  So it is remembered per
``strength_signature`` (what the duel reads of the player, the pack and the absorbed powers) and
guardian; a changed signature forgets every remembered verdict.  The read set was traced on the
n1-b life-454 board (every snapshot, player, item and policy attribute the duel touched).  Not policy state, as
bm_destruction_fund's plan: a restored or copied policy judges again on its first read, and the
facts' read of a verdict the decision already made is the decision's verdict.
"""

from __future__ import annotations

import weakref
from dataclasses import replace
from typing import Any, Callable

from hengbot import speed_dose
from hengbot.equipment_optimizer import equipment_identity
from hengbot.model import Position

# (strength signature, {guardian race id: verdict}) per policy (``viable``).
_VERDICTS: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()

# The duel board's player cell (policy_quest ``_duel_fight_viable``).
DUEL_PLAYER_POSITION = Position(10, 10)


def strength_signature(policy: Any, snapshot: Any) -> tuple:
    """What the duel reads of the character, from ``snapshot`` and the policy.

    - The player as the duel board has it (``_duel_fight_viable``: its cell, HP at max): level,
      speed, skills, stats, blows, abilities, status, mana.
    - The worn kit and the pack by their stable identity (equipment_optimizer
      ``equipment_identity``: a light's fuel left out, as the loadout cache does), with the pack
      stack's awareness and charges (Healing and Speed potions, wands, torches, ammunition).
    - The absorbed powers by their displayed lists' turns (arena ``_signature``) and the boards
      their success was read on (me_power_success ``_me_device_list_boards``).
      The absorbed counts the record holds (me_capability ``recorded``: the Speed staff's cast in
      place of the potion, speed_dose) and the kinds a Restore Mana made stale.
    - The floor and the town flag (the absorbed powers' and the missile's per-floor reads:
      me_ranged_first ``_me_missile_unlearned_floor``, speed_dose's failed cast; the town's
      friendly bystanders) and the game's refusal of the powers here.
    - The two reads that pass with game time: the absorbed Magic Missile's refill
      (me_ranged_first ``missile_regaining``) and the empty power the board's own list or wand
      charge shows (me_capability ``recorded_charges``, ``_missile_ready``'s notes): such a board
      is judged on its own turn.
    """
    from hengbot import me_capability, me_device_attacks, me_ranged_first  # import cycle

    player = snapshot.player
    lists = getattr(policy, "_me_device_lists", None) or {}
    boards = getattr(policy, "_me_device_list_boards", None) or {}
    memory = getattr(policy, speed_dose.MEMORY, None)
    shown_empty = (snapshot.magic_eater_power_list is not None
                   or snapshot.magic_eater_wand_charges in (0, -1)
                   or getattr(policy, "_me_missile_empty_turn", None) == snapshot.turn)
    return (
        replace(player, position=DUEL_PLAYER_POSITION, hp=player.max_hp),
        tuple((item.slot, equipment_identity(item)) for item in snapshot.equipment),
        tuple((item.slot, item.aware, item.charges, item.charging, item.fuel,
               equipment_identity(item))
              for item in snapshot.inventory),
        tuple(sorted((kind, turn) for kind, (turn, _rows) in lists.items())),
        tuple(sorted(boards.items())),
        tuple(sorted(me_capability.recorded(policy).items())),
        tuple(sorted(me_device_attacks.stale_kinds(policy))),
        snapshot.floor_key,
        snapshot.town_flag,
        snapshot.inside_arena,
        snapshot.magic_eater_command_refused,
        snapshot.magic_refused_here,
        snapshot.magic_eater_wand_charges,
        getattr(policy, "_me_missile_unlearned_floor", None),
        getattr(memory, "failed_floor", None),
        me_ranged_first.missile_regaining(policy, snapshot),
        snapshot.turn if shown_empty else None,
    )


def viable(policy: Any, snapshot: Any, guardian_id: int, fresh_verdict: Callable[[], bool]) -> bool:
    """``fresh_verdict()``'s verdict for ``guardian_id``, judged once per ``strength_signature``."""
    signature = strength_signature(policy, snapshot)
    try:
        remembered = _VERDICTS.get(policy)
    except TypeError:  # an unhashable test double judges every time
        return fresh_verdict()
    if remembered is None or remembered[0] != signature:
        remembered = (signature, {})
        _VERDICTS[policy] = remembered
    verdicts = remembered[1]
    if guardian_id not in verdicts:
        verdicts[guardian_id] = fresh_verdict()
    return verdicts[guardian_id]
