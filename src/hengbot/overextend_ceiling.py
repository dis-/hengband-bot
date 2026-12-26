"""The over-extension streak of a character held at Angband 50F+ lowers Angband's cap.

The streak (over_extension ``judge_dive``, ``_target_empty_dives``) switches a character to a
shallower entered dungeon after ``EMPTY_DIVE_LIMIT`` dives in a row that brought almost nothing
back and needed emergencies.  Owner 2026-11-19 (verbatim) 「鉄獄50F以降は浅い階層へのフォールバックを
やめる。行き先を変えるのはダンジョンの主討伐のみとする。」 took that switch away from a held character
(angband_hold ``pick``: the valve picks nothing), and nothing took its place: the streak was read,
reset to 0 and dropped.

n1-b life-423 (Klackon Magic-Eater CL41, HP 741, worn speed +14 and the absorbed Speed sustained
for the 70-90F rows, haste_sustain) stair-dived from Angband 49F to 90F between 2026-11-29 13:15
and 13:45 once the Telepathy amulet met the 50F row; 90F is the speed ceiling under the 91F +25
row (angband_cap).  From 13:40 to 14:21 it made 32 dives, 31 of them of the one floor 90F (a few
stepped to 89F and back): recall in, sensed T1 hound packs (the summed free damage of a pack over
the HP) answered by ``emergency:destruction:absorbed-power`` (18 such decisions in the last 68-s
dive), the destroyed floor explored at once and, capped, a dead end (explored_floor), Word of
Recall back, two scrolls bought ($452) and the inn.  30 of the 32 dives kept 4 items or fewer
(``OVEREXTEND_LOOT_MAX``), the gold fell from 15.8k to 3.2k, and the streak stayed at 0-1: an
emergency *Destruction* was no evidence (reasons EXCLUDED, owner 2026-11-04 「破壊の回数だけでは
帰還しない」 -- for the return, not for this judgement) and the held valve did nothing.

The answer here (supervisor 2026-11-29, under the owner's leave of 2026-11-26 to change in-game
choices from measured numbers): for a held character the streak's action is a lower Angband cap,
not another dungeon.

- The evidence: an emergency *Destruction* of the dive counts with its escapes
  (escape_count ``destruction``), so a dive with ``OVEREXTEND_LOOT_MAX`` or fewer kept items and
  ``OVEREXTEND_EMERGENCY_MIN`` or more emergencies advances the streak as before.
- The limit: ``HELD_DIVE_LIMIT`` such dives in a row (not ``EMPTY_DIVE_LIMIT``'s 3; ``applies``
  keeps the 3 for every other character and for a held one's guardian bounces).
- The action (``trip``): the cap (angband_cap ``cap``) is lowered to Angband's saved recall depth
  minus ``CLIMB_FLOORS``, no shallower than the held floor (angband_hold ``HOLD_DEPTH``) and the
  fallback depth floor (owner 2026-11-13 「フォールバックは最新到達-20Fまでにする。」).  The cap's own
  answers do the rest: the next recall lands on the saved depth, the up stairs are taken to the
  lowered cap (ladder_descent ``climb_key``), and Word of Recall read at or above it answers the
  reset-recall question y (angband_cap ``reset_recall_depth``, spells-world.cpp:427-434), as does a
  carried Scroll of Reset Recall in town (reset_recall).
- The end (``settle``, town boards): once Angband's saved depth is at or above the lowered cap the
  cap is lifted again, so the following dives land there and go down floor by floor with the
  ordinary descent -- the band is worked by its stairs instead of by one-floor recall dives.  Also
  lifted when the character is no longer held or the finale keeps Angband's depth.
- The finale (supervisor 2026-12-17, n1-d life-012): while its conditions are met, its preparation
  phase runs or its expedition is under way (angband_finale ``keeps_depth``) the cap is not
  lowered (``trip`` only restarts the streak), and a cap lowered before is lifted (``settle``), so
  no Scroll of Reset Recall sets the finale's 95F back.  n1-d's expedition dives (to the side
  dungeons the conquest target sent it to, then Angband 95F) were counted as empty dives, the cap
  fell to 85 and the scroll set 95F to 85F.  An expedition failing between 95F and 99F ends by the
  supplies: back in town below the finale's counts the phase is not entered again and the 95F
  exploration goes on (finale_prep ``observe``); its dives are no evidence here (over_extension).

- The gates met (coordinator 2026-12-26, n1-a life-550): the lowered cap is for a character a
  depth row holds under Angband's 95F cap (angband_cap ``board_ceiling``: speed, max HP, level).
  With every row met nothing names why the deeper floor cannot be used (owner 2026-11-19
  「鉄獄50F以降は浅い階層へのフォールバックをやめる。」), so the cap is not lowered (``trip`` only
  restarts the streak) and one lowered before is lifted (``settle``).  n1-a (Amberite
  Chaos-Warrior Lv50, HP 1132, permanent +32) went from Angband 95F to 54F between 2026-12-26
  05:15 and 19:22: from 10:57 on seven trips lowered the cap (84->74, 75->67, 74->67, 68->67,
  72->67, 70->60, 64->54), each lifted once reached and tripped again a few floors deeper.  The
  bound (the deepest reached less 20) came down with the saved depth the rule itself lowered: 67,
  after a restart 52.

Not changed: the floor's two-escape return (a *Destruction* still is no escape there), the 95F
cap and the speed ceiling, the conquest target (angband_hold ``depth_gated`` reads the speed
ceiling itself).
"""
from __future__ import annotations

import sys

from hengbot.model import DUNGEON_ANGBAND

CEILING = "_overextend_ceiling"
# The dives in a row (over_extension ``judge_dive``) that lower a held character's cap.  Measured
# with the evidence above: n1-c life-225 (Zombie Magic-Eater CL46-47, HP 890-904, permanent +30,
# Angband 93-95F, 2026-11-29 10:43-14:29) made 30 dives, 19 of them with 5 or more kept items, its
# longest run of qualifying dives 3; n1-b life-423 on 90F (13:40-14:21) ran 25 in a row.  5 is
# over n1-c's 3 (no trip) and the no-depth-progress valve's NO_DEPTH_PROGRESS_DIVE_LIMIT.
HELD_DIVE_LIMIT = 5
# The floors the cap is lowered by.  From the saved 90F it is 80F, the Ring of Speed's
# allocation depth (angband_cap RING_OF_SPEED_DEPTH), so the band the speed ceiling holds n1-b in
# (80-90F, owner 2026-11-28 「80Fから90Fまでは危険度に大きな変化はない。」) is walked by its stairs.
# The descent through it on 2026-11-29 13:24-13:38 (76F to 90F, three dives) kept 5, 10 and 13
# items; the 32 one-floor dives on 90F after it kept 48 in all.
CLIMB_FLOORS = 10


def ceiling(policy) -> int | None:
    """The lowered cap, or None."""
    value = getattr(policy, CEILING, 0) or 0
    return int(value) if value > 0 else None


def _saved(snapshot) -> int:
    depths = getattr(snapshot, "dungeon_recall_depths", None) or {}
    try:
        return int(depths.get(DUNGEON_ANGBAND, 0) or 0)
    except (TypeError, ValueError):
        return 0


def gates_met(policy, snapshot) -> bool:
    """No depth row holds the character above Angband's 95F cap (angband_cap ``board_ceiling``)."""
    from hengbot import angband_cap  # import cycle (angband_cap reads this module)
    return angband_cap.board_ceiling(policy, snapshot) is None


def applies(policy, snapshot) -> bool:
    """The town board's streak is this module's: a held character (angband_hold ``held``) whose
    target is Angband and whose streak has no guardian bounce (those keep the guardian valve)."""
    from hengbot import angband_hold  # import cycle (angband_hold -> alternate_lease)
    return (snapshot.in_town and angband_hold.held(policy, snapshot)
            and getattr(policy, "_target_dungeon_id", None) == DUNGEON_ANGBAND
            and not getattr(policy, "_guardian_bounce_dives", 0))


def trip(policy, snapshot) -> bool:
    """On a town board ``applies`` answers: at ``HELD_DIVE_LIMIT`` dives lower the cap.  True when
    it was lowered.  The streak starts again at 0 either way once the limit is reached."""
    from hengbot import angband_hold, fallback_depth_floor  # import cycle
    if getattr(policy, "_target_empty_dives", 0) < HELD_DIVE_LIMIT:
        return False
    policy._target_empty_dives = 0
    if gates_met(policy, snapshot):
        # Every depth row met: the streak names no gate the deeper floor asks (2026-12-26).
        print("overextend-ceiling:gates-met", file=sys.stderr)
        return False
    from hengbot import home_full_dive  # import cycle
    if home_full_dive.home_near_full(policy, snapshot):
        # A full Home's dives leave loot on the floor by rule (home_full_dive, 2026-12-22): what
        # they keep is no evidence of an over-extended band, so the cap stays.
        print("overextend-ceiling:home-full-dives-not-counted", file=sys.stderr)
        return False
    from hengbot import angband_finale  # import cycle
    if angband_finale.keeps_depth(policy):
        # The finale's 95F is no band to climb out of (2026-12-17): the cap stays.
        print("overextend-ceiling:finale-keeps-depth", file=sys.stderr)
        return False
    saved = _saved(snapshot)
    bound = max(angband_hold.HOLD_DEPTH, fallback_depth_floor.floor(policy, snapshot))
    lowered = max(bound, saved - CLIMB_FLOORS)
    current = ceiling(policy)
    if lowered >= saved or (current is not None and lowered >= current):
        return False
    setattr(policy, CEILING, lowered)
    print(f"overextend-ceiling:lowered saved={saved} ceiling={lowered} bound={bound}",
          file=sys.stderr)
    return True


def settle(policy, snapshot) -> bool:
    """On a town board: lift the lowered cap once Angband's saved depth is at or above it, or the
    character is no longer held, or every depth row is met (``gates_met``), or the finale keeps
    Angband's depth (angband_finale ``keeps_depth``: the conditions met, the phase or the expedition; the lift spares the Scroll of
    Reset Recall, reset_recall ``wanted``).  True when lifted."""
    lowered = ceiling(policy)
    if lowered is None or not snapshot.in_town:
        return False
    from hengbot import angband_finale, angband_hold  # import cycle
    if (_saved(snapshot) > lowered and angband_hold.held(policy, snapshot)
            and not gates_met(policy, snapshot)
            and not angband_finale.keeps_depth(policy)):
        return False
    setattr(policy, CEILING, 0)
    print(f"overextend-ceiling:lifted saved={_saved(snapshot)} ceiling={lowered}", file=sys.stderr)
    return True
