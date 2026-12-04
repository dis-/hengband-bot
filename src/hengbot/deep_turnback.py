"""No second lap of a walk cycle between two movers on a 50F+ floor while nothing changes
(coordinator 2026-12-01).

n1-b life-424 stopped four times on 2026-12-01 by the viewing server's loop detector, each time
walking between two cells under two rungs that move the character for a known 50F+ T1: 77F (a
fetch and the approach to a *Destruction*), 66F (the approach and the leave's stuck walk at the
telepathy's edge), 81F (the approach choosing its subject afresh on each cell) and 90F (13:40:04,
turn 11955933: the approach '1' from (26,136), where the T1 was shown asleep, to (27,135), where it
was not and the held approach had no step, and the explore / stuck walk '9' back, 40 decisions).
n1-a life-546 (Angband 76F, 18:46:07, turn 10716263) walked a longer cycle: the approach five
cells east from (20,32) to (20,37), the leave's stairs walk the same five back, four laps.  Each was
fixed at its root (deep_t1_verdict's one floor-visit commitment), and
tests/test_deep_no_alternation_property.py replays the recorded floors; this is the mechanical
backstop for a board no recording holds.

``step_key`` is asked by policy_navigation ``_step_toward`` (the one walk every mover composes,
scripts/step_gate_lint.py) for each step it composes.  On a 50F+ floor in the verdict's scope
(deep_t1_verdict ``in_scope``) with a T1 known, the floor visit keeps the last
``2 * MAX_PERIOD - 1`` steps composed (one per game turn: the decision's last one): from, to, the
reason, the facts (the floor visit's T1s by identity, deep_t1_verdict ``_facts``; not the hostiles
in view, which change along a lap as monsters come into and out of sight), the HP.  A step that
would complete the second lap of a cycle of ``period`` steps (2 to ``MAX_PERIOD``): the last
``2 * period`` steps, this one included, are one closed walk of ``period`` steps (each step starts
where the one before ended, and the walk ends where it began) taken twice, under the same facts
with no HP drop, with a watched mover's step in it (``WATCHED_PREFIXES``: the rungs that move
for a known T1, a fetch or the stairs, scripts/deep_t1_mover_lint.py reads this tuple), is refused:
the movers disagree, or one mover re-chooses its goal on each cell, and none makes progress, so
the board goes to the stuck escape's last rung, Word of Recall (deep_teleport
``_recall_key``, ``STUCK_RECALL_REASON``; the countdown is then deep_t1_verdict's
``deep-t1:recall-wait``); with no Recall to read the step is taken and the loop guard stops the
floor as before (no wait is added: a wait in place would only move the stop).  The first lap is
free: a fetch and the walk back from it is an ordinary pair.  A-B-A-B is the cycle of period 2.

One mover alone (2026-12-02): until then the cycle had to be owned by two reasons, and the leave's
stuck walk (``stuck:deep-walk``) going '9' from (15,96) and '1' from (14,97) by itself was let
through until the viewing server's loop detector stopped n1-c life-228 on Angband 83F (2026-12-02
17:24:13, turn 31656360, 32 decisions; the root, the tour re-picking its frontier on each cell, is
fixed in deep_teleport ``_tour_step``).

No T1 needed (2026-12-04): until then the guard read only boards where a T1 was known (the
verdict not None), and n1-a life-546 (Angband 90F, 2026-12-04 05:46:47, turn 12422487, a T3 pack
of eight シャウラス・リーパー and no T1) walked '9' (the stuck walk, seek-loot) from (38,9) and
'1' (the detected choke, ``detected:prepare-choke``) back from (37,10) until the loop detector
stopped it.  The root, two answers to "walk on or hold a choke here", is fixed in
deep_t1_verdict ``walk_on``; the facts of a board with no T1 are the empty set, so the stretch
ends only by an HP drop or the floor.  The choke owners' reasons are watched too
(``detected:``, ``melee:choke``).
"""
from __future__ import annotations

MEMORY = "_deep_turnback_steps"  # (floor_key, ((from, to, reason, facts, hp, turn), ...))
# The longest cycle looked for, in steps (coordinator 2026-12-01: "period up to at least 12";
# n1-a life-546 76F walked one of 10: five cells out, five back).
MAX_PERIOD = 12
# The reasons of the rungs that move the character for a known 50F+ T1, for the items before a
# *Destruction*, for the stairs, or to a choke for a pack (scripts/deep_t1_mover_lint.py: its
# WATCHED_PREFIXES).
WATCHED_PREFIXES = ("sensed-t1:", "destruction-loot:", "stuck:deep", "seek-downstairs",
                    "approach-descent", "nav:break-oscillation", "seek-loot", "deep-t1:",
                    "detected:prepare-choke", "melee:choke")


def _watched(reason) -> bool:
    return isinstance(reason, str) and reason.startswith(WATCHED_PREFIXES)


def _applies(policy, snapshot) -> bool:
    """Every 50F+ board in the verdict's scope, a T1 known or not (2026-12-04, the module
    docstring)."""
    from hengbot import deep_t1_verdict  # import cycle

    return deep_t1_verdict.in_scope(policy, snapshot)


def step_key(policy, snapshot, step) -> str | None:
    """The key in place of the step ``step`` when it completes a second lap (the module
    docstring), else None (the step is taken, and noted)."""
    from hengbot import deep_t1_verdict  # import cycle

    if step == snapshot.player.position or not _applies(policy, snapshot):
        return None
    floor = snapshot.floor_key
    memory = getattr(policy, MEMORY, None)
    steps = memory[1] if memory is not None and memory[0] == floor else ()
    # One step a game turn: a rung's step composed and then given up for another's on the same
    # board is not a step taken.
    steps = tuple(row for row in steps if row[5] != snapshot.turn)
    row = (snapshot.player.position, step, policy.last_reason,
           deep_t1_verdict._facts(policy, snapshot), snapshot.player.hp, snapshot.turn)
    rows = (*steps, row)
    if second_lap(rows) is not None:
        from hengbot import deep_teleport  # import cycle

        setattr(policy, MEMORY, (floor, ()))
        # With no Recall to read the step is taken: the loop guard stops the floor as before.
        return deep_teleport._recall_key(policy, snapshot, deep_teleport.STUCK_RECALL_REASON)
    setattr(policy, MEMORY, (floor, rows[-(2 * MAX_PERIOD - 1):]))
    return None


def second_lap(rows) -> int | None:
    """The period of the cycle whose second lap the last row completes (the module docstring),
    else None.  ``rows``: (from, to, reason, facts, hp, ...) oldest first."""
    for period in range(2, MAX_PERIOD + 1):
        if len(rows) < 2 * period:
            break
        laps = rows[-2 * period:]
        if any((laps[step][0], laps[step][1]) != (laps[step + period][0], laps[step + period][1])
               for step in range(period)):
            continue
        if any(earlier[1] != later[0] for earlier, later in zip(laps, laps[1:])):
            continue
        if laps[period - 1][1] != laps[0][0]:
            continue
        if any(lap[3] != laps[0][3] or lap[4] < laps[0][4] for lap in laps):
            continue
        # One watched mover going round alone is no progress either (2026-12-02, n1-c life-228
        # 83F: the leave's stuck walk alone, '9'/'1' 32 times, to the loop detector's stop).
        if any(_watched(lap[2]) for lap in laps):
            return period
    return None
