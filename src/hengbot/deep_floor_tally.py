"""The 50F+ floor's counters an 80F+ decision change is judged by.  Record only.

Nothing here is read on the decision path, and no key depends on it (tests/test_deep_metrics_1215.py
checks that no decision module imports it): life_records feeds it after each written decision and
after a *Destruction* use, and it writes its counters into the open arrival line
(arrival_record ``Arrivals.open``), so they are closed, persisted and copied with that line.

Why (owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」): the arrival line had
the floor's kills, pickups and escapes, but not what a change to the Ring of Speed hunt, to the
use of *Destruction* or to the walk moves: the floor's rings and amulets and their fate, the good
droppers and theirs, the steps over ground already walked, the powered casts and the wall time.
The fates of all the floor items (``lo``) and of the hunted items (``hf``) are the 2026-12-15
loot-before-destruction and ring-fetch records; nothing here counts them again.

The keys (a key is left out while it is zero):

- ``ws``: wall-clock seconds between the floor's decisions (a gap over ``WALL_GAP_CAP_SECONDS``,
  a suspended runner, is not counted -- life_records' rule);
- ``dp``: the *Destruction* uses made with Powerful Activation (destruction_use ``Memory.powerful``
  when the use is made); the ordinary ones are the line's ``esc`` ``destruction`` less ``dp``;
- ``pl``: the powered uses followed within ``LEAVE_WATCH_DECISIONS`` decisions on the floor by the
  verdict ``LEAVE`` (deep_t1_verdict ``MEMORY``, the board's own verdict; coordinator 2026-12-18:
  owner 2026-12-08 「強敵を破壊で消したら探索を続行してよい」, the share of the powered uses that did not);
- ``sv`` / ``sn``: the one-cell steps onto a cell the player stood on before on this floor visit /
  onto a new cell (a longer move -- teleport, a run -- marks its cell, not counted as a step).  The
  cells are this process's only: after a restart, a cell stood on before it counts as new;
- ``jw``: rings and amulets on the floor (grid_map ``found_items``: y, x, count, tval...; tval
  ``TVAL_RING`` / ``TVAL_AMULET``), as instances per (cell, tval) -- ``s`` seen (each rise of a
  cell's count), ``p`` picked (a fall on the player's cell or the previous board's, on a board with
  a pickup line, arrival_record ``pickups``), ``e`` erased (a fall within the use's worst radius,
  destruction_use ``WORST_RADIUS`` / ``POWERED_WORST_RADIUS``, of the cast's position on its flash
  board, destruction_use ``FLASH``); left = s - p - e;
- ``gd``: good droppers (drop_hunt ``race_qualifies``: the race drops good or great, does not
  multiply, is not RES_ALL, and its level reaches the floor's ``level_line``), each monster once a
  visit -- ``n`` known (seen or sensed), ``k`` killed (gone from the board while a kill line names its
  race, game_messages ``killed``), ``e`` erased (gone on the flash board within the worst radius
  of the cast, and not shown again on the floor visit); alive at the leave = n - k - e.  ``u``
  (fit-dropper-spared-1222): the ones counted erased and shown alive later on the same visit, taken
  out of ``e`` (a detection shows a monster for one board, so one beyond the cast's real radius
  or out of the flash board's detection read gone; 177 of 1,595 counted erased at 18-22 cells on
  n1-d life-017 / n1-e life-023, 2026-12-22).  Lines before that build counted them in ``e``: e + u
  is the old reading.
- ``df``: the uses whose next board shows the failed cast (destruction_use ``CAST_FAILED``: the charge
  is kept); ``dr``: the uses cast on a member (index and race) of the ``leaving`` set of the floor's
  last landed use (destruction_use ``Memory.note``): survivors of a circle that did not reach them
  (coordinator 2026-12-21, n1-e life-022: 22 of 95 uses);
- ``ru``: the *Destruction* uses left when the reserve return fired on the floor (destruction_reserve
  ``MEMORY`` ``fired``, supervisor 2026-12-21; 1 to ``DESTRUCTION_RESERVE_USES``, the line's ``d`` its depth);
- ``wd``: the wall-digging sounds (wall_digger_sound, coordinator 2026-12-19) -- ``h`` the fresh boards that
  showed one, ``a`` the decisions a sound made (its detection cast, the rod's zap or wait, the haste
  dose: a reason with one of wall_digger_sound ``REASONS``).

Cost: one pass over the board's found items and hostiles per decision (the lines' own readers do
the same), a set of the visited cells (at most the floor's 198x66 cells).
"""
from __future__ import annotations

from collections import Counter

from hengbot import game_messages
from hengbot.model import TVAL_AMULET, TVAL_RING, Position, game_distance

VERSION = 1
JEWELS = (TVAL_RING, TVAL_AMULET)
WALL_GAP_CAP_SECONDS = 300   # life_records.WALL_GAP_CAP_SECONDS (import cycle)
ALIVE, KILLED, ERASED = 0, 1, 2
# The decisions after a powered use a LEAVE verdict is counted against it (``pl``): coordinator
# 2026-12-18, the 80 decisions of the 2026-12-08 count (n1-d life-004: 61 of 175 uses).
LEAVE_WATCH_DECISIONS = 80
LEAVE_KIND = "leave"   # deep_t1_verdict.LEAVE (no decision module is imported here)
VERDICT_MEMORY = "_deep_t1_verdict"   # deep_t1_verdict.MEMORY: (turn, kind, reason, acting)
RESERVE_MEMORY = "_destruction_reserve"   # destruction_reserve.MEMORY: {"peak", "fired"}


def _tally_jewels(snapshot) -> Counter:
    found = Counter()
    for row in snapshot.found_items or ():
        for tval in row[3:]:
            if tval in JEWELS:
                found[f"{row[0]},{row[1]},{tval}"] += 1
    return found


def _tally_cell(name: str) -> Position:
    y, x = name.split(",")[:2]
    return Position(int(y), int(x))


def _tally_bump(counts: dict, name: str, part: str | None = None, times: int = 1) -> None:
    if part is None:
        counts[name] = counts.get(name, 0) + times
    else:
        row = counts.setdefault(name, {})
        row[part] = row.get(part, 0) + times


class FloorTally:
    """The open floor's counters (persisted) and the cells walked (this process only)."""

    def __init__(self) -> None:
        self.line = None          # [t, dg, d] of the arrival line counted
        self.counts: dict = {}
        self.jewels: dict = {}    # "y,x,tval" -> instances on the last board
        self.monsters: dict = {}  # "index:race" -> [y, x, ALIVE | KILLED | ERASED]
        self.cast = None          # [y, x, radius] of the use awaiting its flash
        self.wall = None
        self.watch = 0            # decisions left of the powered use's LEAVE watch (``pl``)
        self.leaving = []         # [index, race] of the cast awaiting its flash (``dr``)
        self.landed = []          # [index, race] of the floor's last landed use (``dr``)
        self.wall = None
        # This process only.
        self.cells: set = set()
        self.position = None
        self.plain: set = set()   # hostiles read not good droppers this visit

    def as_record(self) -> dict:
        return {"version": VERSION, "line": self.line, "counts": self.counts,
                "jewels": self.jewels, "monsters": self.monsters, "cast": self.cast,
                "wall": self.wall, "watch": self.watch, "leaving": self.leaving, "landed": self.landed}

    @classmethod
    def from_record(cls, stored) -> "FloorTally":
        tally = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return tally
        tally.line = stored.get("line")
        tally.counts = dict(stored.get("counts") or {})
        tally.jewels = dict(stored.get("jewels") or {})
        tally.monsters = dict(stored.get("monsters") or {})
        tally.cast = stored.get("cast")
        tally.wall = stored.get("wall")
        tally.watch = int(stored.get("watch") or 0)
        tally.leaving = list(stored.get("leaving") or [])
        tally.landed = list(stored.get("landed") or [])
        return tally

    def _tally_follow(self, arrivals) -> dict | None:
        """The open arrival line; a new line starts the counters anew."""
        line = arrivals.open
        if line is None:
            if self.line is not None:
                self.__init__()
            return None
        key = [line.get("t"), line.get("dg"), line.get("d")]
        if key != self.line:
            self.__init__()
            self.line = key
        return line

    def _tally_emit(self, line: dict) -> None:
        for name, value in self.counts.items():
            if isinstance(value, dict):
                value = {part: count for part, count in value.items() if count}
            if value:
                line[name] = value

    # -- one decision -------------------------------------------------------------------------
    def tally_board(self, policy, snapshot, fresh: bool, now: float, arrivals, picked: int) -> None:
        """One decision; ``picked`` the board's pickup lines (arrival_record ``pickups``, passed
        by life_records so this module reads no record module)."""
        line = self._tally_follow(arrivals)
        if line is None:
            return
        if self.wall is not None and 0 < now - self.wall <= WALL_GAP_CAP_SECONDS:
            self.counts["ws"] = round(self.counts.get("ws", 0) + now - self.wall, 1)
        self.wall = now
        here = snapshot.player.position
        flash = None
        if fresh and self.cast is not None:
            from hengbot.destruction_use import CAST_FAILED, FLASH
            if game_messages.shows(snapshot.messages, FLASH):
                flash, self.cast = self.cast, None
                self.landed, self.leaving = self.leaving, []
            elif game_messages.shows(snapshot.messages, CAST_FAILED):
                _tally_bump(self.counts, "df")
                self.cast, self.leaving = None, []
        self._tally_jewels_board(fresh and picked > 0, here, flash, snapshot)
        self._tally_droppers_board(policy, snapshot, fresh, flash)
        if fresh:
            self._tally_leave_watch(policy, snapshot)
        self._tally_digger(policy, snapshot, fresh)
        self._tally_reserve(policy, snapshot)
        cell = (here.y, here.x)
        if self.position is not None and cell != self.position:
            if max(abs(cell[0] - self.position[0]), abs(cell[1] - self.position[1])) == 1:
                _tally_bump(self.counts, "sv" if cell in self.cells else "sn")
        self.cells.add(cell)
        self.position = cell
        self._tally_emit(line)

    def _tally_reserve(self, policy, snapshot) -> None:
        """``ru``: the uses left of the reserve return fired on this floor."""
        fired = (getattr(policy, RESERVE_MEMORY, None) or {}).get("fired")
        if fired and fired[:2] == [snapshot.floor_key[0], snapshot.dungeon_level]:
            self.counts["ru"] = fired[2]

    def _tally_digger(self, policy, snapshot, fresh: bool) -> None:
        """``wd``: the boards with a wall-digging sound (``h``) and the decisions a sound made (``a``:
        the detection cast, the rod's zap or wait, the haste dose under wall_digger_sound's names)."""
        from hengbot import wall_digger_sound
        if fresh and wall_digger_sound.shows_sound(snapshot):
            _tally_bump(self.counts, "wd", "h")
        reason = policy.last_reason or ""
        if any(name in reason for name in wall_digger_sound.REASONS):
            _tally_bump(self.counts, "wd", "a")

    def _tally_leave_watch(self, policy, snapshot) -> None:
        """One decision of the powered use's watch: a LEAVE verdict on this board counts it once."""
        if self.watch <= 0:
            return
        self.watch -= 1
        verdict = getattr(policy, VERDICT_MEMORY, None)
        if verdict is not None and verdict[0] == snapshot.turn and verdict[1] == LEAVE_KIND:
            _tally_bump(self.counts, "pl")
            self.watch = 0

    def _tally_erased(self, flash, name: str) -> bool:
        return (flash is not None
                and game_distance(Position(flash[0], flash[1]), _tally_cell(name)) <= flash[2])

    def _tally_jewels_board(self, picking: bool, here: Position, flash, snapshot) -> None:
        found = _tally_jewels(snapshot)
        picked_here = {(here.y, here.x)}
        if self.position is not None:
            picked_here.add(tuple(self.position))
        for name, count in self.jewels.items():
            fallen = count - found.get(name, 0)
            if fallen <= 0:
                continue
            cell = _tally_cell(name)
            if self._tally_erased(flash, name):
                _tally_bump(self.counts, "jw", "e", fallen)
            elif picking and (cell.y, cell.x) in picked_here:
                _tally_bump(self.counts, "jw", "p", fallen)
        for name, count in found.items():
            risen = count - self.jewels.get(name, 0)
            if risen > 0:
                _tally_bump(self.counts, "jw", "s", risen)
        self.jewels = dict(found)

    def _tally_droppers_board(self, policy, snapshot, fresh: bool, flash) -> None:
        knowledge = getattr(policy, "_monrace_knowledge", None)
        if knowledge is None:
            return
        shown = {}
        for monster in list(snapshot.visible_monsters) + list(snapshot.detected_monsters):
            if monster.hostile and not monster.pet:
                shown[f"{monster.index}:{monster.race_id}"] = monster
        for name, monster in shown.items():
            row = self.monsters.get(name)
            if row is None:
                if name in self.plain:
                    continue
                from hengbot import drop_hunt  # import cycle; read only
                if not drop_hunt.race_qualifies(policy, snapshot, monster):
                    self.plain.add(name)
                    continue
                row = self.monsters[name] = [monster.position.y, monster.position.x, ALIVE]
                _tally_bump(self.counts, "gd", "n")
            if row[2] == ERASED:
                # Shown alive after it was counted erased (fit-dropper-spared-1222): a detection
                # shows a monster for one board, so one past the circle's real radius, or out of
                # the detection on the flash board, was read gone inside the worst radius.
                row[2] = ALIVE
                _tally_bump(self.counts, "gd", "e", -1)
                _tally_bump(self.counts, "gd", "u")
            if row[2] == ALIVE:
                row[0], row[1] = monster.position.y, monster.position.x
        killed = Counter()
        if fresh:
            from hengbot.game_messages import killed as _killed  # the one parser of a kill line
            for message in snapshot.messages:
                kill = _killed(message)
                if kill is not None:
                    killed[kill[0]] += kill[1]
        for name, row in self.monsters.items():
            if row[2] != ALIVE or name in shown:
                continue
            if self._tally_erased(flash, f"{row[0]},{row[1]}"):
                row[2] = ERASED
                _tally_bump(self.counts, "gd", "e")
                continue
            race = knowledge.get(int(name.split(":")[1]))
            names = [title for title in getattr(race, "names", ()) if killed.get(title)]
            if names:
                killed[names[0]] -= 1
                row[2] = KILLED
                _tally_bump(self.counts, "gd", "k")

    def tally_cast(self, policy, pending, arrivals) -> None:
        """A *Destruction* use this decision made (life_records ``note_use``; ``pending`` is
        destruction_use ``Memory.pending``: floor, turn, position)."""
        line = self._tally_follow(arrivals)
        if line is None:
            return
        from hengbot import destruction_use
        powerful = bool(getattr(getattr(policy, destruction_use.MEMORY, None), "powerful", False))
        if powerful:
            _tally_bump(self.counts, "dp")
            self.watch = LEAVE_WATCH_DECISIONS
        centre = pending[2]
        y, x = (centre.y, centre.x) if hasattr(centre, "y") else (centre[0], centre[1])
        radius = (destruction_use.POWERED_WORST_RADIUS if powerful
                  else destruction_use.WORST_RADIUS)
        self.cast = [y, x, radius]
        note = getattr(getattr(policy, destruction_use.MEMORY, None), "note", None)
        rows = ((note[1] or {}).get("leaving") or []) if isinstance(note, tuple) and len(note) == 2 else []
        self.leaving = [[row[0], row[1]] for row in rows]
        if any(pair in self.landed for pair in self.leaving):
            _tally_bump(self.counts, "dr")
        self._tally_emit(line)
