"""One line per change of the speed items the character holds.  Record only.

Nothing here is read on the decision path, and no key depends on it (life_records feeds it after
each written decision; tests/test_arrival_record.py checks no decision module imports it).

Why (supervisor 2026-12-10, the late-game measurement): when and from where the speed items
were obtained could not be measured; the life summary holds the permanent speed on first
entering each band only.

A speed item is an item whose known flags include TR_SPEED with a positive pval
(depth_gap_gear ``piece_speed``, the one reading of a piece's speed) or an aware Ring of Speed
(depth_gap_gear ``is_speed_ring``, its pval perhaps unknown).  The pack and the worn equipment
are compared board by board (``signature``: (location, tval, sval, pval) -> count); a change is
a line of ``FILE`` (``speed-items.jsonl`` beside the life summary):

- ``t`` / ``w`` game turn and wall time, ``dg`` / ``d`` dungeon and depth, ``n`` the item's
  name, ``pv`` its speed pval, ``sp`` the permanent speed (+N) on the board;
- ``src``: ``worn`` / ``removed`` (moved between the pack and the equipment), ``bought`` (gained
  in a store), ``home`` (gained in the Home), ``picked`` (gained in a dungeon), ``identified``
  (an item already held became a known speed item), ``other`` (gained elsewhere: a reward),
  ``gone`` (no longer held: sold, stored, dropped, destroyed or stolen; ``at`` names the store
  type when in a store), ``initial`` (held on the first board this record saw).

The last signature is kept in the life summary, so a restart does not see the held items anew.
Every written line is also appended to the slot's copy (deep_metrics_copy
``append_slot_copy``, 2026-12-15).
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

FILE = "speed-items.jsonl"
VERSION = 1
NAME_CHARS = 80
PACK, WORN = "p", "e"


def _speed(item) -> int | None:
    from hengbot.depth_gap_gear import is_speed_ring, piece_speed
    speed = piece_speed(item)
    if speed > 0:
        return speed
    if is_speed_ring(item) and getattr(item, "aware", False):
        return int(item.pval or 0)
    return None


def held(snapshot) -> dict:
    """{(location, tval, sval, pval): [count, name]} of the speed items in the pack and worn."""
    found: dict = {}
    for location, items in ((PACK, snapshot.inventory), (WORN, snapshot.equipment)):
        for item in items:
            speed = _speed(item)
            if speed is None:
                continue
            key = (location, item.tval, item.sval, speed)
            row = found.setdefault(key, [0, item.name])
            row[0] += max(1, int(item.count or 1))
    return found


def _kinds(snapshot) -> Counter:
    """(location, tval, sval) -> count of every held item: the identification test's base."""
    counts: Counter = Counter()
    for location, items in ((PACK, snapshot.inventory), (WORN, snapshot.equipment)):
        for item in items:
            counts[(location, item.tval, item.sval)] += max(1, int(item.count or 1))
    return counts


class SpeedItems:
    """The last board's speed items and kinds (persisted) and the lines not written yet."""

    def __init__(self) -> None:
        self.last: list | None = None    # [[location, tval, sval, pval, count, name], ...]
        self.kinds: list | None = None   # [[location, tval, sval, count], ...]
        self.lines = 0
        self.errors = 0
        self.closed: list = []           # this process only

    def as_record(self) -> dict:
        return {"version": VERSION, "last": self.last, "kinds": self.kinds,
                "lines": self.lines, "errors": self.errors}

    @classmethod
    def from_record(cls, stored) -> "SpeedItems":
        items = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return items
        items.last = stored.get("last")
        items.kinds = stored.get("kinds")
        items.lines = int(stored.get("lines", 0))
        items.errors = int(stored.get("errors", 0))
        return items

    def note(self, snapshot, now: float) -> None:
        from hengbot.model import STORE_HOME
        from hengbot.speed_valuation import BASE_SPEED, permanent_player_speed
        if not getattr(snapshot, "equipment_observed", True) and not snapshot.equipment:
            return  # an emitter without the equipment: nothing to compare
        found = held(snapshot)
        kinds = _kinds(snapshot)
        now_counts = Counter({key: row[0] for key, row in found.items()})
        names = {key: row[1] for key, row in found.items()}
        if self.last is None:
            before = None
        else:
            before = Counter({tuple(row[:4]): row[4] for row in self.last})
            old_names = {tuple(row[:4]): (row[5] if len(row) > 5 else None) for row in self.last}
        old_kinds = (None if self.kinds is None
                     else Counter({tuple(row[:3]): row[3] for row in self.kinds}))
        self.last = [[*key, count, names[key][:NAME_CHARS]] for key, count in sorted(now_counts.items())]
        self.kinds = [[*key, count] for key, count in sorted(kinds.items())]
        if before == now_counts:
            return
        base = {"t": snapshot.turn, "w": int(now), "dg": snapshot.floor_key[0],
                "d": snapshot.dungeon_level,
                "sp": permanent_player_speed(snapshot) - BASE_SPEED}
        if before is None:
            for key, count in sorted(now_counts.items()):
                self._line(base, key, names[key], "initial", count)
            return
        gained = now_counts - before
        lost = before - now_counts
        # A move between the pack and the equipment: the same (tval, sval, pval) lost on one
        # side and gained on the other.
        for key in sorted(gained):
            other = ((WORN if key[0] == PACK else PACK),) + key[1:]
            moved = min(gained[key], lost.get(other, 0))
            if moved:
                self._line(base, key, names[key], "worn" if key[0] == WORN else "removed", moved)
                gained[key] -= moved
                lost[other] -= moved
        store = snapshot.store
        for key in sorted(+gained):
            kind = key[:3]
            if old_kinds is not None and kinds[kind] <= old_kinds.get(kind, 0):
                source = "identified"
            elif store is not None:
                source = "home" if store.store_type == STORE_HOME else "bought"
            elif not snapshot.in_town and snapshot.floor_key[0] != 0:
                source = "picked"
            else:
                source = "other"
            self._line(base, key, names[key], source, gained[key])
        for key in sorted(+lost):
            row = dict(base)
            if store is not None:
                row["at"] = store.store_type
            self._line(row, key, old_names.get(key), "gone", lost[key])

    def _line(self, base: dict, key: tuple, name: str | None, source: str, count: int) -> None:
        line = dict(base)
        line.update({"src": source, "loc": key[0], "tv": key[1], "sv": key[2], "pv": key[3],
                     "c": count})
        if name:
            line["n"] = str(name)[:NAME_CHARS]
        self.closed.append(line)
        self.lines += 1

    def write(self, summary_path) -> None:
        if not self.closed:
            return
        path = Path(summary_path).with_name(FILE)
        text = "".join(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n"
                       for line in self.closed)
        try:
            with path.open("a", encoding="utf-8") as file:
                file.write(text)
        except OSError:
            return
        self.closed = []
        from hengbot import deep_metrics_copy  # the slot's copy outlives the life (2026-12-15)
        deep_metrics_copy.append_slot_copy(summary_path, FILE, text)
