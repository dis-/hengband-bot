"""The Ring of Speed hunt's band: back down to it from a shallower floor, and its *Destruction*
no over-extension evidence.

A character held under the speed ceiling of the +25 row (angband_cap ``speed_ceiling`` 90 while
permanent +25 is unmet: the 70F row met, the 91F row not) hunts the Ring of Speed on Angband
80-90F (angband_cap ``ring_hunt_floor``; owner 2026-11-27 「大きく加速を得るためにはスピードの指輪が
一番簡単だが、これの生成階層は80Fである。」, 2026-11-28 「80Fから90Fまでは危険度に大きな変化はない。」).
The ring is made from 80F (lib/edit/BaseitemDefinitions.jsonc id 136, level 80, allocation depth
80), so time on 50-79F is lost to the hunt (supervisor decision 2026-12-03).

Two rules held such a character above the band (n1-c life-228, zombie Magic-Eater Lv50,
permanent +12, 2026-12-03 03:06-06:10, build 6680a7f3a):

- The escape descent cooldown (policy ``_defer_descent``: ``DESCENT_BLOCK_DECISIONS`` 200
  decisions after every up-stair escape, owner 2026-10-31 「逃げた階に戻らないための決定」) refused
  every down staircase on the floors after the escape, while the 50F+ LEAVE's walk took the up
  staircases it could reach (deep_teleport ``_stuck_goals``: a down staircase is a goal only while
  the descent is not blocked).  Each sensed-T1 leave of 80F went up, and on 79F, 78F, ... the
  next sensed T1 went up again: 80 -> 79 -> 78 -> 77 -> 76 -> 75 (03:55:59-04:00:28), 81 -> 79 ->
  80 -> 79 -> 77 -> 76 -> 74 (05:13:09-05:15:06).  4,519 of the 7,346 decisions on 50-79F (62%)
  carried the refusal ``descent-cooldown``; of the 47 arrivals on 70-79F, 29 came from another
  70-79F floor.
  The floor the escape fled is kept another way since 2026-11-16: its stair back is no descent
  target (fled_floor_stairs ``leads_back``); every other down staircase is a new floor.  Below
  the band the cooldown no longer refuses the descent (``cooldown_lifted``), and the leave's
  walk heads for an admitted down staircase when one is known (``leave_stairs``) -- the stairs
  it leaves by are still the leave's (no stair the descent gates refuse, no stay on the floor).
- The over-extension streak (over_extension ``judge_dive``) counted the dive's emergency
  *Destruction* decisions (escape_count ``destruction``, supervisor 2026-11-29 for n1-b
  life-423's one-floor 90F dives) and lowered Angband's cap 10 floors under the saved depth
  (overextend_ceiling): from the saved 81-85F to 71-75F, below the band.  In the window above, 29
  dives advanced the streak; 20 of them had no escape at all, only the band's *Destruction* of
  sensed T1s, and 25 ended in the LEAVE's own recalls (deep-teleport:recall 15, stuck:deep-recall
  10).  That *Destruction* is the band's ordinary answer to a sensed T1 (owner 2026-11-10
  「積極的に*破壊*で消しにいく」), not an escape, as the rule-based returns are none (owner
  2026-11-16 Q3 「数えない」).  On a band floor of a hunting character it is no over-extension
  evidence (``destruction_judged``); escapes still are, and the ceiling still trips on them.
"""

from __future__ import annotations

from hengbot.model import DUNGEON_ANGBAND


def hunting(policy) -> bool:
    """The character hunts the Ring of Speed: the speed ceiling held on the last board is the
    +25 row's (angband_cap ``CEILING`` == SPEED_GATE_DEPTH - 1) and the cap is not lifted for the
    finale."""
    from hengbot import angband_cap, angband_finale  # import cycle
    from hengbot.policy_constants import SPEED_GATE_DEPTH

    return (getattr(policy, angband_cap.CEILING, None) == SPEED_GATE_DEPTH - 1
            and not angband_finale.lifted(policy))


def band_floor(policy, floor_key) -> bool:
    """``floor_key`` is an Angband floor (no quest) of the hunting character's band: from the
    ring's allocation depth down to the speed ceiling."""
    from hengbot import angband_cap  # import cycle

    if not floor_key or floor_key[0] != DUNGEON_ANGBAND or floor_key[2] or not hunting(policy):
        return False
    return angband_cap.RING_OF_SPEED_DEPTH <= floor_key[1] <= getattr(policy, angband_cap.CEILING)


def below_band(policy, snapshot) -> bool:
    """The hunting character stands on an Angband floor (no quest) shallower than the band."""
    from hengbot import angband_cap  # import cycle

    floor_key = getattr(snapshot, "floor_key", None)
    if (getattr(snapshot, "in_town", True) or not floor_key or floor_key[0] != DUNGEON_ANGBAND
            or floor_key[2] or floor_key[1] <= 0):
        return False
    return floor_key[1] < angband_cap.RING_OF_SPEED_DEPTH and hunting(policy)


def cooldown_lifted(policy, snapshot) -> bool:
    """The escape descent cooldown refuses no descent here (the module docstring): below the
    band of a hunting character.  The fled floor's stair back stays refused (fled_floor_stairs)."""
    return below_band(policy, snapshot)


def leave_stairs(policy, snapshot, stairs: set, downs: set) -> set:
    """The staircases the 50F+ leave walks to (deep_teleport ``_stuck_goals``): below the band the
    admitted down staircases ``downs`` when one is known, else ``stairs`` as they are."""
    if downs and below_band(policy, snapshot):
        return set(downs)
    return stairs


def destruction_judged(policy, floor_key) -> bool:
    """An emergency *Destruction* decided on ``floor_key`` counts for the over-extension judgement
    (escape_count ``destruction``): not on a band floor of a hunting character."""
    return not band_floor(policy, floor_key)
