"""Each loss of a carried Staff of *Destruction*, with its time, turn, depth and cause.  Record only.

Nothing here is read on the decision path, and no key depends on it (life_records feeds it after
each written decision, its ``guarded`` call: a failure is counted, never raised).

Why (owner 2026-12-11, the n1-a life-546 lockout): the life's staff ledger (life_records
``count_staff_lines``) counts the game's lines naming the staff, but not when, where or why the
last staff went.  n1-a lost its last staff on 2026-12-06 between 10:33 and 10:50 and the soak
records could not say how; without the means the 50F+ gate refused Angband for five days.

The pack's staves are compared board by board (``held``: the count of the pack's Staves of
*Destruction*, and the charges of the known ones).  A change is one row of the life summary's
``destruction_staff_losses`` (the last ``KEEP`` rows; ``total`` counts them all):

- ``time`` / ``turn``, ``dungeon`` / ``depth`` of the board that shows it, ``units`` the staves
  gone, ``charges`` the pack's known charges before;
- ``cause``: ``destroyed`` (an element destroyed it in the pack, inventory-damage.cpp:66),
  ``stolen`` (monster-eating.cpp:145), ``sold`` (store-purchase.cpp's sale line), all read from
  the board's messages (life_records ``_STAFF_LINES``); else from the previous decision: ``deposited``
  is the Home's (not counted as a loss, no row), ``destroyed-by-bot`` its force-mode destroy
  (``k``), ``dropped`` its drop (``d`` outside a store); else ``unexplained``.  ``used-up``: no staff
  left the pack but its known charges fell to 0 (the staff is no means, destruction_means
  ``charged_staves``);
- ``key`` the previous decision's key and ``reason`` its reason, ``message`` the line read.
"""
from __future__ import annotations

import re
import time

VERSION = 1
KEEP = 64
KEY_CHARS = 40
TEXT_CHARS = 120
HOME_CAUSE = "deposited"


def held(snapshot) -> tuple[int, int]:
    """(staves, known charges) of the pack's Staves of *Destruction*."""
    from hengbot import destruction_means
    staves = [item for item in snapshot.inventory if destruction_means.is_staff(item)]
    count = sum(max(1, int(item.count or 1)) for item in staves)
    charges = sum(destruction_means.stack_charges(item) for item in destruction_means.known_staves(staves))
    return count, charges


def _message_cause(messages) -> tuple[str | None, str | None]:
    from hengbot.life_records import STAFF_NAMES, _STAFF_LINES
    for message in messages:
        if not any(name in message for name in STAFF_NAMES):
            continue
        for name, marks in _STAFF_LINES:
            if name != "picked" and name != "bought" and any(mark in message for mark in marks):
                return name, message
    return None, None


def _key_cause(last: dict) -> str:
    from hengbot.model import STORE_HOME
    key = str(last.get("key") or "").lstrip("\x1b")
    store = last.get("store")
    if store == STORE_HOME:
        return HOME_CAUSE
    if store is None and _DESTROY.match(key):
        return "destroyed-by-bot"
    if store is None and _DROP.match(key):
        return "dropped"
    return "unexplained"


# The force-mode destroy (``0<count>k<letter>``, town_visit_sim's reading) and the drop
# (``d<letter>``, a count before it).
_DESTROY = re.compile(r"^0?\d*k[a-zA-Z]")
_DROP = re.compile(r"^0?\d*d[a-zA-Z]")


class StaffLosses:
    """The last board's staves (persisted) and the loss rows."""

    def __init__(self) -> None:
        self.last: dict | None = None
        self.rows: list = []
        self.total = 0

    def as_record(self) -> dict:
        return {"version": VERSION, "last": self.last, "rows": self.rows, "total": self.total}

    @classmethod
    def from_record(cls, stored) -> "StaffLosses":
        losses = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return losses
        losses.last = stored.get("last")
        losses.rows = list(stored.get("rows") or [])[-KEEP:]
        losses.total = int(stored.get("total", 0))
        return losses

    def note(self, snapshot, key: str, reason: str, now: float) -> None:
        count, charges = held(snapshot)
        last = self.last
        if last is not None:
            gone = last["count"] - count
            if gone > 0:
                cause, message = _message_cause(snapshot.messages)
                cause = cause or _key_cause(last)
                if cause != HOME_CAUSE:
                    self._row(snapshot, now, cause, gone, last, message)
            elif gone == 0 and last["charges"] > 0 and charges == 0 and count > 0:
                self._row(snapshot, now, "used-up", 0, last, None)
        store = snapshot.store
        self.last = {"count": count, "charges": charges, "key": str(key)[:KEY_CHARS],
                     "reason": str(reason)[:TEXT_CHARS],
                     "store": store.store_type if store is not None else None}

    def _row(self, snapshot, now: float, cause: str, units: int, last: dict, message) -> None:
        row = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(now)),
               "turn": snapshot.turn, "dungeon": snapshot.floor_key[0],
               "depth": snapshot.dungeon_level, "cause": cause, "units": units,
               "charges": last["charges"], "key": last.get("key"), "reason": last.get("reason")}
        if message:
            row["message"] = str(message)[:TEXT_CHARS]
        self.rows = (self.rows + [row])[-KEEP:]
        self.total += 1
