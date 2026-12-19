"""One line per hold of a character by a depth gate of its own growth.  Record only.

Nothing here is read on the decision path, and no key depends on it (life_records feeds it after
each written decision; tests/test_max_hp_gate_1220.py checks no decision module imports it).

Why (supervisor 2026-12-20, MAINTAINABILITY.md 10): the max HP row of Angband 80F (max_hp_gate,
800, ``g`` ``"hp800"``) holds a character on 70-79F until it has grown, and the level row of Angband
45-49F (level_gate, Lv37 while the 50F row is unmet, ``g`` ``"lv37"``) one at Angband 44F or the
other dungeons; the effect is to be compared after about 10
wins / 15 first 80F arrivals: how long the holds last, what the character gained during them and
where it waited.  The first 80F arrival's level and max HP are already in the arrivals record
(arrival_record ``lv`` / ``mhp``).

``FILE`` (``gate-holds.jsonl`` beside the life summary, the arrivals' family: short keys, the build
``b``, the slot's copy through deep_metrics_copy) gets:

- a hold line (``ev`` ``"hold"``) when the hold ends: ``g`` the gate (``GATES``), ``t`` / ``w`` the
  start's game turn and wall time, ``lv`` / ``mhp`` the start's level and permanent max HP,
  ``dg`` / ``d`` where it started; ``et`` / ``ew`` / ``elv`` / ``emhp`` the same at the end,
  ``why`` ``met`` (the row is met), ``exempt`` (the maximum level with nothing to restore) or
  ``gone`` (no longer held otherwise: the saved depth reset shallower); ``wt`` the boards spent per
  dungeon floor while held, ``"<dungeon>:<depth>"`` (``WAIT_FLOORS`` floors at most, town as
  ``"0:0"``);
- an exemption line (``ev`` ``"exempt"``) once a life, the first board the gate would have held the
  character but the exception let it pass (max_hp_gate ``exempt``).

The open hold is kept in the life summary (``as_record``), so a restart goes on with it.
"""
from __future__ import annotations

import json
from pathlib import Path

FILE = "gate-holds.jsonl"
VERSION = 1
WAIT_FLOORS = 40


def _hp800(_policy, snapshot):
    """(holding, exempt-and-would-hold) of the max HP row (max_hp_gate)."""
    from hengbot import max_hp_gate  # read only
    if not max_hp_gate.exempt(snapshot):
        return max_hp_gate.holding(snapshot), False
    return False, max_hp_gate.reached_ceiling(snapshot)


def _lv37(policy, snapshot):
    """(holding, never exempt) of the level row of Angband 45-49F (level_gate)."""
    from hengbot import level_gate  # read only
    return level_gate.holds(policy, snapshot) and level_gate.reached_ceiling(snapshot), False


# The gate name -> its reader: (the character is held now, the exception lets it pass now).
GATES = {"hp800": _hp800, "lv37": _lv37}


def _facts(snapshot) -> dict:
    from hengbot import permanent_max_hp  # read only
    return {"lv": int(snapshot.player.level),
            "mhp": permanent_max_hp.permanent_max_hp(snapshot.player)}


def _floor(snapshot) -> str:
    if getattr(snapshot, "in_town", False) or not snapshot.floor_key:
        return "0:0"
    return f"{snapshot.floor_key[0]}:{snapshot.dungeon_level}"


class GateHolds:
    """The open holds per gate (persisted), the exemptions noted and the lines not written yet."""

    def __init__(self) -> None:
        self.open: dict = {}        # gate -> the open hold
        self.exempted: list = []    # gates whose exemption line was written this life
        self.lines = 0
        self.closed: list = []      # this process only

    def as_record(self) -> dict:
        return {"version": VERSION, "open": self.open, "exempted": self.exempted,
                "lines": self.lines}

    @classmethod
    def from_record(cls, stored) -> "GateHolds":
        holds = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return holds
        holds.open = dict(stored.get("open") or {})
        holds.exempted = list(stored.get("exempted") or [])
        holds.lines = int(stored.get("lines", 0))
        return holds

    def note(self, policy, snapshot, now: float) -> None:
        from hengbot import deep_metrics_copy
        for gate, read in GATES.items():
            holding, exempt = read(policy, snapshot)
            if exempt and gate not in self.exempted:
                self.exempted.append(gate)
                self._line({"ev": "exempt", "g": gate, "t": snapshot.turn, "w": int(now),
                            **_facts(snapshot), "dg": snapshot.floor_key[0],
                            "d": snapshot.dungeon_level, "b": deep_metrics_copy.BUILD})
            hold = self.open.get(gate)
            if holding:
                if hold is None:
                    hold = {"ev": "hold", "g": gate, "t": snapshot.turn, "w": int(now),
                            **_facts(snapshot), "dg": snapshot.floor_key[0],
                            "d": snapshot.dungeon_level, "b": deep_metrics_copy.BUILD, "wt": {}}
                    self.open[gate] = hold
                waits = hold["wt"]
                floor = _floor(snapshot)
                if floor in waits or len(waits) < WAIT_FLOORS:
                    waits[floor] = int(waits.get(floor, 0)) + 1
                continue
            if hold is None:
                continue
            facts = _facts(snapshot)
            hold.update({"et": snapshot.turn, "ew": int(now), "elv": facts["lv"],
                         "emhp": facts["mhp"], "why": "exempt" if exempt else (
                             "gone" if self._still_unmet(gate, policy, snapshot) else "met")})
            del self.open[gate]
            self._line(hold)

    @staticmethod
    def _still_unmet(gate: str, policy, snapshot) -> bool:
        if gate == "hp800":
            from hengbot import max_hp_gate  # read only
            return not max_hp_gate.met(snapshot)
        if gate == "lv37":
            from hengbot import level_gate  # read only
            return level_gate.holds(policy, snapshot)
        return False

    def _line(self, line: dict) -> None:
        self.closed.append(line)
        self.lines += 1

    def write(self, summary_path) -> None:
        if not self.closed or summary_path is None:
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
        from hengbot import deep_metrics_copy  # the slot's copy outlives the life
        deep_metrics_copy.append_slot_copy(summary_path, FILE, text)
