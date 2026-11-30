"""The one place a return to town starts (the ``_returning_to_town`` latch and its trigger).

Whole-bot maintainability review 2026-11-17 (N6): "a return to town starts here" was written by
hand as ``_note_return_start(trigger)`` / ``_returning_to_town = True`` /
``_last_return_trigger = trigger`` at about fifty sites in fifteen modules.  Every site now calls
one of the functions below; ``scripts/return_start_lint.py`` fails on a latch or trigger write
outside them (a reset to False / None stays where it is).

- ``start(policy, trigger)``: the town hold's note, then the latch, then -- when ``trigger`` is
  not None -- the trigger.  ``start(policy)`` (no trigger) re-asserting a running return leaves
  ``_last_return_trigger`` as it was; starting a new return it records the trigger
  ``set_trigger`` recorded on this decision, else the decision's reason (``settle``).
- ``relatch(policy)``: re-assert the latch with the trigger already recorded (the fundraising
  emergency teleports re-latch an income run's return without a trigger of their own).
- ``set_trigger(policy, trigger)``: record why a return is (or would be) wanted without latching
  it (the town-return chooser records the condition; the return's own rung latches it).
- ``settle(policy)``: at the decision's end (policy ``choose_key``), a return ``start`` began
  with no trigger records the decision's reason as its trigger.

Until 2026-12-01 a new return started with no trigger kept the previous return's trigger: n1-c
life-227 (Angband 50-90F, 2026-11-30 23:05-00:12) recorded ``quest-unviable`` and
``next-depth-kit`` on its stuck, livelock and deep-teleport Recalls long after those returns,
and the readers of the trigger (destruction_use ``_end_emergency``'s count returns, the
objectives' loot sweep, the survival return's ``emergency-`` prefix) read the old return's.
"""

from __future__ import annotations

# The decision sequence ``set_trigger`` last recorded a trigger on.
TRIGGER_DECISION = "_return_trigger_decision"
# The decision sequence a return began on with no trigger (``settle`` names it).
UNNAMED_DECISION = "_return_trigger_unnamed"


def _decision(policy):
    return getattr(policy, "_decision_sequence", None)


def start(policy, trigger: str | None = None) -> None:
    """A return to town starts: note it for the town hold, latch it and record its trigger."""
    new = not getattr(policy, "_returning_to_town", False)
    policy._note_return_start(trigger)
    policy._returning_to_town = True
    if trigger is not None:
        policy._last_return_trigger = trigger
    elif new and getattr(policy, TRIGGER_DECISION, None) != _decision(policy):
        policy._last_return_trigger = None
        setattr(policy, UNNAMED_DECISION, _decision(policy))


def relatch(policy) -> None:
    """Re-assert the return latch under the trigger already recorded (no trigger write)."""
    policy._note_return_start(policy._last_return_trigger)
    policy._returning_to_town = True


def set_trigger(policy, trigger: str) -> None:
    """Record why the return is wanted without latching it."""
    policy._last_return_trigger = trigger
    setattr(policy, TRIGGER_DECISION, _decision(policy))


def settle(policy) -> None:
    """The decision's end: a return begun on it with no trigger takes the decision's reason."""
    if getattr(policy, UNNAMED_DECISION, None) != _decision(policy):
        return
    setattr(policy, UNNAMED_DECISION, None)
    if policy._returning_to_town and policy._last_return_trigger is None and policy.last_reason:
        policy._last_return_trigger = policy.last_reason
