"""The after-ladder upkeep that took the place of the ladder's decided key, as the stuck count reads it.

``HengbotPolicy.choose_key`` asks the upkeep filters after the ladder (``_decide``): the escape's
Speed dose (``_flee_sustain_key``), the strong fight's Speed, the 70-90F haste upkeep
(haste_sustain), the Potion of Heroism, the absorbed Speed before a fight, the Amberite gate, the
periodic save and dump, the finale's small-floor option and the periodic power-list reads.  Each may
post its own key under its own reason in place of the ladder's.  The stuck count
(policy_observation ``_observe``: ``_stuck_escape_streak``, STUCK_ESCAPE_LIMIT) read only the posted
reason, so such a substitute reset the count the ladder's own stuck answer was building.

n1-c life-232 (Zombie Magic-Eater CL 45, HP 1008/1008, Angband 90F, the Ring of Speed band's
ceiling, 2026-12-07 20:00-20:59): its own *Destruction* had left it in a pocket of seven by nine
cells whose 37 frontiers and four stairs were all written off (visits-exhausted, no-route).
``stuck:wander`` circled it for an hour (visit counts ~350 a cell) until the owner stopped it.  Each
time the count reached 60 the stuck escape (deep_teleport ``stuck_key``) answered its Stone to Mud
walk toward the stairs (``stuck:deep-stone-to-mud``, a WALK row since 2026-12-04 so the haste is
kept up on it), the haste upkeep posted its due dose ('mAw', ``haste-sustain:dose:absorbed-power``)
in that step's place -- the dose had waited for the first ordinary step, and the wander is none --
and the next board's count read the dose and started again at 0: 34, 60, 60, 60, 60 wanders between
the five doses of the last 300 decisions, never 61.

The count now reads a substitute as the ladder's answer it replaced (``replaced_reason``): an upkeep
posted in place of a stuck answer holds the count (policy_observation), as the upkeep between
searches does (STUCK_NEUTRAL_REASONS).  The filters below the upkeep block (the ping-pong guard, the
oscillation and livelock breakers, the stationary bounds, the quest plan's gate) keep their own
readings: their walks are answers to the stuck board, not upkeep.
"""

from __future__ import annotations

# (decision sequence, the ladder's reason, the substitute's reason) of the last decision whose
# upkeep filters posted another key than the ladder's, else None.
MEMORY = "_upkeep_substitute"


def note(policy, decided_key, decided_reason, key) -> None:
    """After the upkeep filters: remember the ladder's ``decided_reason`` when a filter posted
    ``key`` (under the policy's current reason) in place of ``decided_key``."""
    if key is None or key is decided_key:
        setattr(policy, MEMORY, None)
        return
    setattr(policy, MEMORY, (policy._decision_sequence, decided_reason or "", policy.last_reason or ""))


def replaced_reason(policy, previous: str) -> str | None:
    """The ladder's reason of the previous decision when an upkeep filter posted ``previous`` (that
    decision's reason, as the stuck count reads it) in its place, else None."""
    memory = getattr(policy, MEMORY, None)
    if (memory is None or memory[0] != getattr(policy, "_decision_sequence", 0) - 1
            or not previous or memory[2] != previous):
        return None
    return memory[1]
