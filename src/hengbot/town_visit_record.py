"""What the town visits of a life are spent on.  Record only.

Nothing here is read on the decision path, and no key depends on it (life_records feeds it after
each written decision and writes it into ``life-summary.json``, block ``town_time``).

Why (supervisor 2026-12-10, the late-game measurement): what town time is spent on over a whole
life could not be measured; the summary counts the visits and the town band's decisions and
seconds only, and the decision log rotates in hours.

A visit is the run of town boards between two non-town boards (life_records counts the same
visits).  The wall-clock seconds from a decision to the next belong to the earlier decision
(life_records' bands count the same way; a gap over life_records ``WALL_GAP_CAP_SECONDS`` is not
bot time).  Over the life:

- ``families``: per reason family (the reason's first ``FAMILY_SEGMENTS`` ``:``-separated
  segments) [decisions, seconds], at most life_records ``REASON_CAP`` families (the rest
  ``(other)``);
- ``visits``, ``seconds``; ``visit_seconds``: each closed visit's seconds (the first
  ``VISITS_KEPT``; the median and mean are read from them, ``stats``);
- ``finale_wait``: [visits with such a board, seconds after such boards] while the finale's supply wait is on -- the next floor's gate
  is ``FINALE_WAIT_GATE`` (the heartbeat's ``next_gate``: the recall depth + 1 in town) and the
  finale's readiness has unmet rows (life_records ``finale_unmet``, the heartbeat's
  ``finale_unmet``) while the finale is prepared (angband_finale ``preparing``, melee_finale
  ``candidate``: the heartbeat's condition for the rows);
- ``restore_mana``: {Potions of Restore Mana bought in one visit: visits} -- the pack's count rising
  on a board in a store other than the Home.
"""
from __future__ import annotations

import statistics

VERSION = 1
FAMILY_SEGMENTS = 2
VISITS_KEPT = 4000
# The finale's floors begin below 95F (angband_cap: the exploration held at 95F until the finale
# is ready): the next floor's gate of a character waiting for the finale's supplies is 96F.
FINALE_WAIT_GATE = 96


def family(reason: str | None) -> str:
    return ":".join(str(reason or "").split(":")[:FAMILY_SEGMENTS])[:80]


def _restore_mana(snapshot) -> int:
    from hengbot.model import SV_POTION_RESTORE_MANA, TVAL_POTION
    return sum(item.count for item in snapshot.inventory
               if item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_MANA
               and getattr(item, "aware", True))


def finale_wait(policy, snapshot) -> bool:
    """The heartbeat's reading of the finale's supply wait on a town board."""
    from hengbot import angband_finale, life_records, melee_finale, spell_finale
    if int(snapshot.recall_depth or 0) + 1 != FINALE_WAIT_GATE:
        return False
    if not (angband_finale.preparing(snapshot) or melee_finale.candidate(snapshot)
            or spell_finale.candidate(snapshot)):
        return False
    return bool(life_records.finale_unmet(policy))


class TownTime:
    def __init__(self) -> None:
        self.families: dict = {}
        self.visits = 0
        self.seconds = 0.0
        self.visit_seconds: list = []
        self.finale_wait = [0, 0.0]
        self.restore_mana: dict = {}
        self.open: dict | None = None   # the visit under way: seconds, bought, finale, rm
        # This process only: the previous town decision (family, wall time, finale wait).
        self.prev: tuple | None = None

    def as_record(self) -> dict:
        return {"version": VERSION, "families": self.families, "visits": self.visits,
                "seconds": round(self.seconds, 1), "visit_seconds": self.visit_seconds,
                "finale_wait": [self.finale_wait[0], round(self.finale_wait[1], 1)],
                "restore_mana": self.restore_mana, "open": self.open, "stats": self.stats()}

    @classmethod
    def from_record(cls, stored) -> "TownTime":
        town = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return town
        town.families = {name: list(row) for name, row in (stored.get("families") or {}).items()}
        town.visits = int(stored.get("visits", 0))
        town.seconds = float(stored.get("seconds", 0.0))
        town.visit_seconds = list(stored.get("visit_seconds") or [])[:VISITS_KEPT]
        wait = stored.get("finale_wait") or [0, 0.0]
        town.finale_wait = [int(wait[0]), float(wait[1])]
        town.restore_mana = dict(stored.get("restore_mana") or {})
        town.open = stored.get("open") if isinstance(stored.get("open"), dict) else None
        return town

    def stats(self) -> dict:
        kept = self.visit_seconds
        return {"median": round(statistics.median(kept), 1) if kept else None,
                "mean": round(sum(kept) / len(kept), 1) if kept else None}

    def note(self, policy, snapshot, reason: str, now: float, gap_cap: float) -> None:
        from hengbot.life_records import OTHER, REASON_CAP
        from hengbot.model import STORE_HOME
        visit = self.open
        if visit is not None and self.prev is not None:
            # The last town decision's seconds run to this board, a non-town one included.
            self._spend(visit, self.prev, now - self.prev[1], gap_cap)
        if not snapshot.in_town:
            if visit is not None:
                self._close()
            self.prev = None
            return
        if visit is None:
            visit = self.open = {"s": 0.0, "rm": 0, "fw": False, "rmc": _restore_mana(snapshot)}
        name = family(reason)
        if name not in self.families and len(self.families) >= REASON_CAP:
            name = OTHER
        self.families.setdefault(name, [0, 0.0])[0] += 1
        waiting = finale_wait(policy, snapshot)
        visit["fw"] = visit["fw"] or waiting
        self.prev = (name, now, waiting)
        count = _restore_mana(snapshot)
        store = snapshot.store
        if store is not None and store.store_type != STORE_HOME and count > visit["rmc"]:
            visit["rm"] += count - visit["rmc"]
        visit["rmc"] = count

    def _spend(self, visit: dict, previous: tuple, wall: float, gap_cap: float) -> None:
        if not 0 < wall <= gap_cap:
            return
        row = self.families.get(previous[0])
        if row is not None:
            row[1] = round(row[1] + wall, 3)
        visit["s"] = round(visit["s"] + wall, 3)
        self.seconds += wall
        if previous[2]:
            self.finale_wait[1] += wall

    def _close(self) -> None:
        visit = self.open
        self.open = None
        self.visits += 1
        if len(self.visit_seconds) < VISITS_KEPT:
            self.visit_seconds.append(round(visit["s"], 1))
        if visit["fw"]:
            self.finale_wait[0] += 1
        bought = str(int(visit["rm"]))
        self.restore_mana[bought] = self.restore_mana.get(bought, 0) + 1
