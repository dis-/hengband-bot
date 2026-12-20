"""Give the heap back after the heavy decisions (the live bot's memory growth, 2026-12-20).

The viewing bots grew 100-200 MB of RSS an hour on every build since 2026-10-23
(events.jsonl heartbeats: n1-c life-244 380 MB -> 1.40 GB in 8.4 h, 2026-12-20).  The
growth is not a container that keeps every decision: the policy's pickled state of
that 8.4 h process was about 140 MB deep, the same as one 8 minutes old.  It comes
from the town visit's heavy decisions (the loadout search, 3-29 s): the live n1-c
process jumped 200-250 MB inside one such decision and fell back 170-210 MB a few
decisions later, keeping 30-60 MB each time.  Python 3.14's collector (the server's
3.14.4) frees those decisions' cyclic garbage late, so the peak is high, and the
freed memory stays in the process (pymalloc arenas and glibc heap pages a long-lived
object still touches), so each visit raises the floor.

This module is the decision loop's (cli._run_follow) answer, and it never reads or
changes policy state, so no key or reason changes:

* after a decision that took ``SLOW_DECISION_COLLECT_MS`` or more, a full
  ``gc.collect()`` frees its garbage while the next decision has not yet reused
  the pages;
* on a floor change (leaving town, stairs, recall), glibc ``malloc_trim(0)`` returns
  the free heap pages to the system.  Other C libraries (Windows) skip it.

Measured on six recorded n1-c life-244 town visits (2026-12-20 09:37-10:25, the town
arrival checkpoints replayed in one process under the server's Python 3.14.4, WSL):
RSS after each visit 416/478/502/557/667/679 MB without this, 231/320/318/403/422/424
MB with it; the visits' peaks 615-876 MB -> 417-647 MB; 63 collections cost 9.2 s in
total against 532 s of decisions.
"""
from __future__ import annotations

import ctypes
import ctypes.util
import gc
import time

# A decision at least this long gets a full collection after it.  The town visit's
# loadout searches take 1-29 s (n1-c life-244 2026-12-20: 21 s, 29 s, 14 s) and a full
# collection of that process took 0.15 s on average (63 in 9.2 s), so a collection
# adds at most about 15 % to a decision that was already this slow.  An ordinary
# dungeon decision takes 20-80 ms and is never followed by one.
SLOW_DECISION_COLLECT_MS = 1000.0


def _load_malloc_trim():
    """glibc's ``malloc_trim``, or None where the C library has none (Windows, musl)."""
    name = ctypes.util.find_library("c")
    if not name:
        return None
    try:
        trim = ctypes.CDLL(name).malloc_trim
    except (OSError, AttributeError):
        return None
    trim.argtypes = [ctypes.c_size_t]
    trim.restype = ctypes.c_int
    return trim


class MemoryRelief:
    """Collect after slow decisions and trim the heap on each floor change."""

    def __init__(self, *, collect=gc.collect, trim=None, clock=time.perf_counter) -> None:
        self._collect = collect
        self._trim = _load_malloc_trim() if trim is None else trim
        self._clock = clock
        self._floor = None

    def after_decision(self, floor_key, choose_key_ms: float) -> dict[str, float] | None:
        """Relieve the heap after one decision; the timing row, or None when nothing ran.

        ``floor_key`` is the decided board's; the first board only remembers its floor.
        """
        floor_changed = self._floor is not None and floor_key != self._floor
        self._floor = floor_key
        slow = choose_key_ms >= SLOW_DECISION_COLLECT_MS
        if not slow and not floor_changed:
            return None
        started = self._clock()
        self._collect()
        timing = {"memory_collect_ms": round((self._clock() - started) * 1000, 3)}
        if floor_changed and self._trim is not None:
            started = self._clock()
            self._trim(0)
            timing["memory_trim_ms"] = round((self._clock() - started) * 1000, 3)
        return timing
