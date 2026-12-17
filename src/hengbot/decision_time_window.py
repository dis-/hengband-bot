"""The decisions' wall time over the heartbeat's period, town and dungeon apart (record only).

Supervisor 2026-12-17 (decision-speed-1217): the owner saw the viewing bots slow down before the
supervisor did (「観戦3体ともなんか遅くない？」, town 518-757 ms and dungeon 123-260 ms a
decision).  The heartbeat (linux_soak ``log("heartbeat")`` every ``WINDOW_SECONDS``) reads the
life summary's ``current`` block (life_records ``current``); this window adds ``decision_ms`` to it:
per side, the decisions (``n``), the median and the mean ms of the decision's wall time (the
decision log's ``timing`` ``total_ms``: from the read of the board to the posted key, the
viewing bots' deliberate pacing wait left out as the row leaves it out) of the decisions of the
last ``WINDOW_SECONDS``.  The values are the ones the decision log row already holds: no file is read.

Nothing here is read on the decision path.  The window is this process's only (not persisted):
after a restart it holds the decisions since the start.
"""
from __future__ import annotations

from collections import deque

# linux_soak.py: ``next_heartbeat += 1800``.  The summary's ``current`` is rewritten every game save
# period (cli ``DUMP_INTERVAL_SECONDS``, 180 s), so a heartbeat reads the last 30 minutes ending at
# most 180 s before it.
WINDOW_SECONDS = 1800
# The timing field read (cli ``decision_timing``); a row written without it is not counted.
TIMING_FIELD = "total_ms"


def decision_ms(timing: dict | None) -> float | None:
    """The decision's wall time from the decision log row's ``timing``, None without one."""
    if not timing or timing.get(TIMING_FIELD) is None:
        return None
    try:
        return float(timing[TIMING_FIELD])
    except (TypeError, ValueError):
        return None


class DecisionTimeWindow:
    """(clock time, in town, ms) of the decisions of the last ``WINDOW_SECONDS``."""

    def __init__(self) -> None:
        self.rows: deque = deque()

    def note(self, now: float, in_town: bool, timing: dict | None) -> None:
        """One written decision; a row without the decision's timing is not counted."""
        ms = decision_ms(timing)
        if ms is not None:
            self.rows.append((now, bool(in_town), ms))
        self._drop(now)

    def _drop(self, now: float) -> None:
        while self.rows and self.rows[0][0] < now - WINDOW_SECONDS:
            self.rows.popleft()

    def report(self, now: float) -> dict:
        """``{"town": {"n", "median", "mean"}, "dungeon": {...}}``; a side without decisions is
        left out."""
        self._drop(now)
        block = {}
        for side, in_town in (("town", True), ("dungeon", False)):
            values = sorted(ms for _, town, ms in self.rows if town == in_town)
            if not values:
                continue
            middle = len(values) // 2
            median = (values[middle] if len(values) % 2
                      else (values[middle - 1] + values[middle]) / 2)
            block[side] = {"n": len(values), "median": round(median, 1),
                           "mean": round(sum(values) / len(values), 1)}
        return block
