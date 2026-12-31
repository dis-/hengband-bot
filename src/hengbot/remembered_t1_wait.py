"""No rest or wait in place inside the spell range of a remembered T1 that reaches the HP.

Supervisor 2026-12-20 (n1-b life-463, Golem Magic-Eater Lv36, max HP 541, no telepathy, Angband
49F, died 2026-12-20 05:29:51 on bot-2efc0b0a6): Detect Evil (3148334) showed the unique
『ウートガルザ・ロキ』 (race 683, BR_COLD 1333, 445 through the cold resistance) asleep 8 cells off
(the game's distance) with its giants.  The detection lasts one board; on the next (3148341, HP
390) the bot rested on the same cell, inside its sensing (vision 30), until HP 469, then read Recall and
waited out the countdown within the breath's range (``return:wait-recall``, a line of fire from
(15,27) by then) until the woken, unseen Loke breathed.

Below 50F (where the 50F+ rule set -- t1_spell_range's zone and deep_t1_verdict -- does not read
the memory, t1_spell_range ``deep_rules_apply``), a rest (``rest``) or a wait in place for the
Recall (any ``*wait-recall`` reason) is not sent on a cell where the danger of the T1s remembered
on this floor visit, asleep or awake (owner 2026-12-07: a sleeper stays in the 即死 sum), reaches
the HP (t1_spell_range ``remembered_danger``, the one reader; within the spell range, no line of
sight asked: on the rest's board no known line led from Loke to the player, and a sleeper within
its sensing wakes and comes).  In its place:

1. the step out of those cells (t1_spell_range ``remembered_zone``) toward the nearest known cell
   outside them (immobile_threat_memory ``step_out_of``, the existing step-out; ``STEP_REASON``);
   the rest or the wait is sent on the board where the player stands outside them;
2. with no known way out (n1-b life-463: the room the flee scroll landed in was joined to the
   rest of the map only through unexplored corridors), the self-teleport, as the sensed T1 leave
   reads it (policy ``_escape_scroll`` with teleport only, ``_read_key``: the absorbed
   Teleportation first; ``TELEPORT_REASON``), counted as an escape only when a remembered T1 it
   leaves has a line of fire (line_of_fire ``note``, owner 2026-11-13 「射線にT1が入っていない=
   感知しただけはカウントしない」); while Recall counts down the finders offer it because the same
   danger reaches the HP (recall_wait_teleport ``withheld``);
3. with neither, the rest or the wait as before (nothing is stopped, MAINTAINABILITY.md 2).

An approach to *Destruction* under way answers first: its walk, its detection on the use's cell and
its cast are no rest (threat_tiers ``remembered_approach_key``, supervisor 2026-12-31, n1-c life-259
46F), so the step out answers only once the approach has ended.

No new number: the HP is compared with the danger the 50F+ zone reads.
"""
from __future__ import annotations

from hengbot import immobile_threat_memory, line_of_fire, t1_spell_range
from hengbot.policy_constants import REST_MACRO, WAIT_KEY

STEP_REASON = "remembered-t1:step-out"
TELEPORT_REASON = "remembered-t1:teleport"
REST_REASON = "rest"
# Every Recall countdown's wait in place: return:, fundraise:, esp-threat:leave-, summoner:,
# combat:disengage-, breeder-breakthrough:, wilderness: and deep-fall-guard's (reasons.STATIONARY_ROWS).
WAIT_RECALL_SUFFIX = "wait-recall"
STATIONARY_KEYS = (REST_MACRO, WAIT_KEY)


def _stationary(policy, key) -> bool:
    reason = policy.last_reason or ""
    return key in STATIONARY_KEYS and (reason == REST_REASON or reason.endswith(WAIT_RECALL_SUFFIX))


def _teleport_key(policy, snapshot) -> str | None:
    """The self-teleport away from the remembered T1s (the module's docstring, 2), else None."""
    scroll = policy._escape_scroll(snapshot, teleport_only=True)
    if scroll is None:
        return None
    line_of_fire.note(policy, snapshot, t1_spell_range.remembered(policy, snapshot))
    policy.last_reason = TELEPORT_REASON
    return policy._read_key(snapshot, scroll)


def after_ladder(policy, snapshot, key):
    """``key``, or in place of a rest or a Recall wait in place inside a remembered T1's lethal
    range the step out of it, else the self-teleport (the module's docstring)."""
    if (snapshot.in_town or snapshot.store is not None or not _stationary(policy, key)
            or t1_spell_range.deep_rules_apply(policy, snapshot)):
        return key
    player = snapshot.player
    if t1_spell_range.remembered_danger(policy, snapshot) < player.hp:
        return key
    cells = t1_spell_range.remembered_zone(policy, snapshot)
    if player.position not in cells:
        return key
    step = immobile_threat_memory.step_out_of(policy, snapshot, cells, STEP_REASON)
    if step is not None:
        return step
    reason = policy.last_reason
    teleport = _teleport_key(policy, snapshot)
    if teleport is not None:
        return teleport
    policy.last_reason = reason
    return key
