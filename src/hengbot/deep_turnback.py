"""No second turn back between two movers on a 50F+ floor while nothing changes (coordinator
2026-12-01).

n1-b life-424 stopped four times on 2026-12-01 by the viewing server's loop detector, each time
walking between two cells under two rungs that move the character for a known 50F+ T1: 77F (a
fetch and the approach to a *Destruction*), 66F (the approach and the leave's stuck walk at the
telepathy's edge), 81F (the approach choosing its subject afresh on each cell) and 90F (13:40:04,
turn 11955933: the approach '1' from (26,136), where the T1 was shown asleep, to (27,135), where it
was not and the held approach had no step, and the explore / stuck walk '9' back, 40 decisions).
Each was fixed at its root (deep_t1_verdict's one floor-visit commitment), and
tests/test_deep_no_alternation_property.py replays the recorded floors; this is the mechanical
backstop for a board no recording holds.

``step_key`` is asked by policy_navigation ``_step_toward`` (the one walk every mover composes,
scripts/step_gate_lint.py) for each step it composes.  On a 50F+ floor in the verdict's scope
(deep_t1_verdict ``in_scope``) with a T1 known, the floor visit keeps the last
``PATTERN_STEPS - 1`` steps composed (one per game turn: the decision's last one): from, to, the
reason, the facts (the known T1s by identity, deep_t1_verdict ``_facts``, and the hostiles in view
by identity), the HP.  A step that would complete A->B, B->A, A->B, B->A (the property test's
pattern) under the same facts with no HP drop, where the two directions are owned by different
reasons and one of them is a watched mover's (``WATCHED_PREFIXES``: the rungs that move for a known
T1, a fetch or the stairs, scripts/deep_t1_mover_lint.py reads this tuple), is refused: the two
movers disagree and neither makes progress, so the board goes to the stuck escape's last rung,
Word of Recall (deep_teleport ``_recall_key``, ``STUCK_RECALL_REASON``; the countdown is then
deep_t1_verdict's ``deep-t1:recall-wait``); with no Recall to read the step is taken and the loop
guard stops the floor as before (no wait is added: a wait in place would only move the stop).  The
first turn back is allowed: a fetch and the walk back from it is an ordinary pair.
"""
from __future__ import annotations

MEMORY = "_deep_turnback_steps"  # (floor_key, ((from, to, reason, facts, hp, turn), ...))
# Four steps make the pattern (tests/test_deep_no_alternation_property.py ``alternations``).
PATTERN_STEPS = 4
# The reasons of the rungs that move the character for a known 50F+ T1, for the items before a
# *Destruction* or for the stairs (scripts/deep_t1_mover_lint.py: its WATCHED_PREFIXES).
WATCHED_PREFIXES = ("sensed-t1:", "destruction-loot:", "stuck:deep", "seek-downstairs",
                    "approach-descent", "nav:break-oscillation", "seek-loot", "deep-t1:")


def _watched(reason) -> bool:
    return isinstance(reason, str) and reason.startswith(WATCHED_PREFIXES)


def _facts(policy, snapshot):
    from hengbot import deep_t1_verdict  # import cycle

    return (deep_t1_verdict._facts(policy, snapshot), frozenset(
        (monster.index, monster.race_id) for monster in snapshot.visible_monsters if monster.hostile))


def _applies(policy, snapshot) -> bool:
    from hengbot import deep_t1_verdict  # import cycle

    return (deep_t1_verdict.in_scope(policy, snapshot)
            and deep_t1_verdict.verdict(policy, snapshot) is not None)


def step_key(policy, snapshot, step) -> str | None:
    """The key in place of the step ``step`` when it is the second turn back (the module
    docstring), else None (the step is taken, and noted)."""
    if step == snapshot.player.position or not _applies(policy, snapshot):
        return None
    here = snapshot.player.position
    floor = snapshot.floor_key
    memory = getattr(policy, MEMORY, None)
    steps = memory[1] if memory is not None and memory[0] == floor else ()
    # One step a game turn: a rung's step composed and then given up for another's on the same
    # board is not a step taken.
    steps = tuple(row for row in steps if row[5] != snapshot.turn)
    reason = policy.last_reason
    facts = _facts(policy, snapshot)
    hp = snapshot.player.hp
    if len(steps) == PATTERN_STEPS - 1 and _turns_back(steps, here, step, reason, facts, hp):
        from hengbot import deep_teleport  # import cycle

        setattr(policy, MEMORY, (floor, ()))
        # With no Recall to read the step is taken: the loop guard stops the floor as before.
        return deep_teleport._recall_key(policy, snapshot, deep_teleport.STUCK_RECALL_REASON)
    steps = (*steps, (here, step, reason, facts, hp, snapshot.turn))[-(PATTERN_STEPS - 1):]
    setattr(policy, MEMORY, (floor, steps))
    return None


def _turns_back(steps, here, step, reason, facts, hp) -> bool:
    """``steps`` and the step ``here`` -> ``step`` are A->B, B->A, A->B, B->A under ``facts`` with
    no HP drop, the two directions owned by different reasons, one of them watched."""
    rows = (*steps, (here, step, reason, facts, hp, None))
    a, b = rows[0][0], rows[0][1]
    pattern = ((a, b), (b, a), (a, b), (b, a))
    if any((row[0], row[1]) != cells for row, cells in zip(rows, pattern)):
        return False
    if any(row[3] != facts for row in rows) or any(later[4] < earlier[4]
                                                    for earlier, later in zip(rows, rows[1:])):
        return False
    forth = {rows[0][2], rows[2][2]}
    back = {rows[1][2], rows[3][2]}
    return not (forth & back) and any(_watched(name) for name in forth | back)
