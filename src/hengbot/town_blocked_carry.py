"""A town:blocked:* reason carries only the halt (MAINTAINABILITY.md rule 2, 2026-11-30).

A ``town:blocked:<fragment>`` reason names a town visit that cannot go on.  Unless it is a final
stop (``policy_constants.POLICY_FINAL_STOP_REASONS`` / ``POLICY_FINAL_STOP_PREFIXES``: the driver
halts on it and sends nothing), it reached the driver on a wait or a step, which the next decision
repeated until the loop detector stopped the bot:

* n1-c life-227 2026-11-30 07:33 (town:blocked:repetition): the entrance's refused entry was
  rewritten into a step-off, and the route walked back, 15 times;
* n1-a life-546 2026-11-30 11:31 (town:blocked:equipment-home-unavailable): one step off the shop
  door, then '5' 23 times.

In the recorded decision logs (pdca captures and the soak's logs, 2026-11-14..30) every '5' under a
town:blocked reason that is no final stop was followed by another blocked decision or a stop; the
only decisions that went on were the step off a store's door (an entrance cell: a wait there
enters the store), after which another owner took the town.

``carry`` is the one seam at the ``choose_key`` exit (policy.choose_key, after the envelope seam's
entrance rewrite and the stage deadline), so every producer of a town:blocked reason gets its key
here:

* a step off an entrance cell keeps going, under ``town:entrance-step-off:<the blocked reason>``
  (the envelope's own name for that step, town_hold reads the blocked reason's family through it);
* any other step, a wait or a rest becomes the block's halt: the same reason with no key
  (``halted``), on which the driver stops at once with the block named (cli, the no-key branch)
  instead of resending the key.  No recorded decision had a town:blocked reason with no key before.

scripts/designed_stop_lint.py checks that ``choose_key`` calls ``carry``; the recorded tests check
the rule over their windows (tests/test_n1a_546_equip_home_1130_recorded.py).
"""
from __future__ import annotations

from typing import Any

from hengbot.policy_constants import (
    DIRECTION_KEYS, POLICY_FINAL_STOP_PREFIXES, POLICY_FINAL_STOP_REASONS, WAIT_KEY,
)

BLOCKED_PREFIX = "town:blocked:"
STEP_OFF_PREFIX = "town:entrance-step-off:"
# The game's rest command (cmd-move.cpp REST_UNTIL_DONE / a count): it holds the cell as '5' does.
REST_KEY_PREFIX = "R"
MOVEMENT_KEYS = frozenset(DIRECTION_KEYS.values())


STOP_MESSAGE = ("the town block reached the decision exit on a wait or a step, which the next "
                "decision would repeat (town_blocked_carry)")


def is_halt(reason: str) -> bool:
    """Whether the driver halts on ``reason`` and sends no key (cli._policy_final_stop_required)."""
    return reason in POLICY_FINAL_STOP_REASONS or reason.startswith(POLICY_FINAL_STOP_PREFIXES)


def halted(reason: str | None, key: str | None) -> bool:
    """A town:blocked:* reason with no key: the block's halt (``carry``); the driver stops."""
    return (reason or "").startswith(BLOCKED_PREFIX) and not key


def holds_cell(key: str | None) -> bool:
    """A wait or a rest: the key leaves the character where it is."""
    return bool(key) and (key == WAIT_KEY or key.startswith(REST_KEY_PREFIX))


def violates(reason: str | None, key: str | None) -> bool:
    """A town:blocked:* reason that is no halt, on a step, a wait or a rest (the rule's breach)."""
    reason = reason or ""
    return (reason.startswith(BLOCKED_PREFIX) and not is_halt(reason)
            and (key in MOVEMENT_KEYS or holds_cell(key)))


def _on_entrance(snapshot: Any) -> bool:
    """The character stands on an entrance cell outside a store (the envelope seam's test)."""
    if getattr(snapshot, "store", None) is not None:
        return False
    here = snapshot.grid_at(snapshot.player.position)
    return here is not None and bool(
        here.has_entrance or here.store_number >= 0 or here.building_special >= 0)


def carry(policy: Any, snapshot: Any, key: str | None) -> str | None:
    """The key a town:blocked:* reason may carry: the halt, or the step off an entrance."""
    reason = policy.last_reason or ""
    if not violates(reason, key):
        return key
    if key in MOVEMENT_KEYS and _on_entrance(snapshot):
        policy.last_reason = f"{STEP_OFF_PREFIX}{reason}"
        return key
    return None
