"""The Angband 50F+ exposure and its dangerous boards, by speed and level.  Record only.

Nothing here is read on the decision path, and no key depends on it: the counters are written
into the life's summary (life_records ``life-summary.json``, block ``deep_exposure``) and read by
``scripts/deep_exposure_report.py`` off the server.  tests/test_deep_exposure.py checks that no
decision module imports this one (only life_records and cli, the recorders).

Why (supervisor 2026-12-04, jsonlog/speed-causation-1204.md 7.3): whether the permanent speed or
the character level causes the deaths at 81-90F could not be decided from 7 deaths (a twofold
effect needs 70-170), and the decision log that held the boards is rotated away.  The question
is settled by the dangerous boards, tens of times more frequent than the deaths, counted per
million game turns in the same split.

Per depth band (``BANDS``, Angband only) and bucket (``bucket``: the permanent speed, a timed
haste on the board or not, the character level):

- ``game_turns``: the game turns from a decision to the next, the earlier decision's band and
  bucket (life_records counts its bands the same way); ``decisions``.
- ``instant_death``: decisions on the 50F+ teleport's 即死 board (deep_teleport ``lethal`` on the
  ``fire_reading`` cli's decision facts read once, in the facts' observer scope).
- ``big_hits``: the HP fell by ``BIG_HIT_PERCENT`` of the maximum HP or more since the previous
  decision.
- ``escapes``: the escapes by kind (``escape_kind``, from the reason registry's rows).
- ``arrivals`` and ``arrivals_exposed``: a new floor entered; of them, those with a board among
  the first ``ARRIVAL_WINDOW`` decisions unhasted, the engagement read T1 and an awake monster
  with a line of fire (deep_teleport ``fire_reading``).

And ``first_entry`` (the level, maximum HP and permanent speed on first entering each band) and
``deaths`` (at most ``DEATHS_KEPT``: band, bucket, level, maximum HP, permanent speed, hasted).
The speeds are the game's +N (``speed_plus``), not the board's 110-based field.

Every update is O(1) per decision; the rows exist for the buckets visited (at most 5 x 18).
"""
from __future__ import annotations

from hengbot.model import DUNGEON_ANGBAND
from hengbot.policy_constants import DEEP_FLOOR_DEPTH

VERSION = 1
# The bands of the 2026-12-04 question (deepest level of the band, name): 70F and 81F/91F are
# where the depth table's speed rows begin (AGENTS.md: +10 from 70F, +25 below 90F), 99-100F
# the finale's floors.
BANDS = ((69, "50-69"), (80, "70-80"), (90, "81-90"), (98, "91-98"), (None, "99-100"))
# The permanent speed buckets (upper bound exclusive, name): the depth table's +10 and +25 rows.
SPEED_BUCKETS = ((10, "s<10"), (25, "s10-24"), (None, "s25+"))
# The level buckets (deepest level, name): speed-causation-1204 4 -- of the lives first entering
# 81-90F at Lv41 or below 6 of 8 died there, at Lv42+ none of 10; 47 splits the 42+ lives.
LEVEL_BUCKETS = ((41, "L<=41"), (46, "L42-46"), (None, "L47+"))
# speed-causation-1204 7.3 「1回の手番で最大HPの30%以上減った盤面」.
BIG_HIT_PERCENT = 30
# speed-causation-1204 7.2 (n1-c life-229): the landing's first boards.
ARRIVAL_WINDOW = 3
DEATHS_KEPT = 4
ESCAPE_KINDS = ("teleport", "destruction", "teleport_other", "recall", "other")
COUNTERS = ("game_turns", "decisions", "instant_death", "big_hits", "arrivals",
            "arrivals_exposed")
FACTS = "deep_exposure"  # cli's decision facts key (board_facts)


def band_of(snapshot) -> str | None:
    """The band of an Angband board at ``DEEP_FLOOR_DEPTH`` or deeper, else None."""
    depth = snapshot.dungeon_level
    if snapshot.in_town or snapshot.floor_key[0] != DUNGEON_ANGBAND or depth < DEEP_FLOOR_DEPTH:
        return None
    for deepest, name in BANDS:
        if deepest is None or depth <= deepest:
            return name
    return BANDS[-1][1]


def _bucket_name(value: int, buckets, inclusive: bool) -> str:
    for bound, name in buckets:
        if bound is None or (value <= bound if inclusive else value < bound):
            return name
    return buckets[-1][1]


def bucket(permanent_speed: int, hasted: bool, level: int) -> str:
    """The bucket key: the permanent speed (+N), a timed haste on the board, the level
    ("s10-24|h1|L42-46")."""
    return (f"{_bucket_name(permanent_speed, SPEED_BUCKETS, False)}|h{int(bool(hasted))}"
            f"|{_bucket_name(level, LEVEL_BUCKETS, True)}")


def _speeds(snapshot) -> tuple:
    """(the permanent speed as the game shows it, +N over speed_valuation ``BASE_SPEED``; a timed
    haste shown on the board): the speed field's colour (haste_read), as life_records reads the
    permanent speed (``permanent_player_speed``, the raw 110-based value)."""
    from hengbot import haste_read
    from hengbot.speed_valuation import BASE_SPEED, permanent_player_speed
    return permanent_player_speed(snapshot) - BASE_SPEED, haste_read.adds_speed(snapshot)


def escape_kind(reason: str | None) -> str | None:
    """The kind of escape the decision under ``reason`` is, from the reason registry's row
    (reasons ``lookup``), else None: the emergency *Destruction* (``emergency_destruction``),
    a Teleport Other (a ``teleport-away`` row), and the escapes the per-dive count reads
    (``COUNTED``) by their words: Recall, a teleport or phase or scroll, else other (stairs)."""
    from hengbot import reasons
    row = reasons.lookup(reason)
    if row is None:
        return None
    if reasons.emergency_destruction(reason):
        return "destruction"
    if row.kind in reasons.ESCAPE_KINDS and "teleport-away" in row.pattern:
        return "teleport_other"
    if row.kind not in reasons.COUNTED:
        return None
    if "recall" in row.pattern:
        return "recall"
    if any(word in row.pattern for word in ("teleport", "phase", "scroll")):
        return "teleport"
    return "other"


def board_facts(policy, snapshot, tiers: dict | None) -> dict:
    """cli's decision facts, in their observer scope: the board's 50F+ teleport reading.  Read
    only on a band's board -- or any dungeon's 50F+ floor, the arrival record's (arrival_record
    ``deep_floor``, 2026-12-10) -- with an engagement the tiers assessed (``instant_death`` in
    ``tiers``, threat_tiers ``facts``), where the projection the assessment just made is in the
    prediction memo; else {} (no monster with a line of fire, nothing to read).  ``in_fire``:
    the engagement's monsters with a line of fire (the arrival record's)."""
    from hengbot.arrival_record import deep_floor
    if ((band_of(snapshot) is None and not deep_floor(snapshot)) or not tiers
            or "instant_death" not in tiers):
        return {}
    try:
        from hengbot import deep_teleport
        from hengbot.threat_projection import T1
        fire, in_fire = deep_teleport.fire_reading(policy, snapshot)
        return {"instant_death": deep_teleport.lethal(fire, snapshot.player.hp),
                "awake_t1_in_fire": tiers.get("tier") == T1 and any(not monster.asleep
                                                                    for monster in in_fire),
                "in_fire": len(in_fire)}
    except Exception as exc:  # noqa: BLE001 -- a record never stops the decision writer
        return {"error": f"{type(exc).__name__}: {exc}"}


def _row() -> dict:
    row = {name: 0 for name in COUNTERS}
    row["escapes"] = {}
    return row


class DeepExposure:
    """The counters of one life (persisted) and the last board's facts (this process only)."""

    def __init__(self) -> None:
        self.rows: dict = {}          # band -> bucket -> row
        self.first_entry: dict = {}
        self.deaths: list = []
        # This process only.
        self.last: dict | None = None
        self.window: list | None = None   # [floor, band, bucket, decisions left]
        self.last_escape: tuple | None = None

    def as_record(self) -> dict:
        return {"version": VERSION, "rows": self.rows, "first_entry": self.first_entry,
                "deaths": self.deaths}

    @classmethod
    def from_record(cls, stored) -> "DeepExposure":
        exposure = cls()
        if not isinstance(stored, dict) or int(stored.get("version", 0)) != VERSION:
            return exposure
        for band, buckets in (stored.get("rows") or {}).items():
            for name, stored_row in (buckets or {}).items():
                row = exposure._at(band, name)
                row.update({key: int(stored_row[key]) for key in COUNTERS if key in stored_row})
                row["escapes"] = {kind: int(count)
                                  for kind, count in (stored_row.get("escapes") or {}).items()}
        exposure.first_entry = dict(stored.get("first_entry") or {})
        exposure.deaths = list(stored.get("deaths") or [])[:DEATHS_KEPT]
        return exposure

    def _at(self, band: str, name: str) -> dict:
        return self.rows.setdefault(band, {}).setdefault(name, _row())

    def note(self, snapshot, reason: str | None, facts: dict | None) -> None:
        """One written decision on ``snapshot`` under ``reason``; ``facts``: cli's decision facts."""
        player = snapshot.player
        band = band_of(snapshot)
        last = self.last
        if last is not None and last["band"] is not None:
            turns = snapshot.turn - last["turn"]
            if turns > 0:
                self._at(last["band"], last["bucket"])["game_turns"] += turns
        if band is None:
            self.last = {"band": None, "turn": snapshot.turn, "hp": player.hp,
                         "max_hp": player.max_hp, "floor": snapshot.floor_key}
            self.window = None
            return
        permanent, hasted = _speeds(snapshot)
        name = bucket(permanent, hasted, player.level)
        row = self._at(band, name)
        row["decisions"] += 1
        board = (facts or {}).get(FACTS) or {}
        if board.get("instant_death"):
            row["instant_death"] += 1
        if (last is not None and last["max_hp"] > 0
                and (last["hp"] - player.hp) * 100 >= BIG_HIT_PERCENT * last["max_hp"]):
            row["big_hits"] += 1
        if last is not None and snapshot.floor_key != last["floor"]:
            row["arrivals"] += 1
            self.window = [snapshot.floor_key, band, name, ARRIVAL_WINDOW]
        window = self.window
        if window is not None:
            if window[0] != snapshot.floor_key:
                self.window = None
            else:
                if not hasted and board.get("awake_t1_in_fire"):
                    self._at(window[1], window[2])["arrivals_exposed"] += 1
                    self.window = None
                else:
                    window[3] -= 1
                    if window[3] <= 0:
                        self.window = None
        kind = escape_kind(reason)
        if kind is not None and (snapshot.turn, reason) != self.last_escape:
            row["escapes"][kind] = row["escapes"].get(kind, 0) + 1
            self.last_escape = (snapshot.turn, reason)
        if band not in self.first_entry:
            self.first_entry[band] = {"turn": snapshot.turn, "level": player.level,
                                      "max_hp": player.max_hp, "speed_plus": permanent}
        self.last = {"band": band, "bucket": name, "turn": snapshot.turn, "hp": player.hp,
                     "max_hp": player.max_hp, "floor": snapshot.floor_key}

    def note_death(self, snapshot) -> None:
        """The death board (life_records ``write_end``): kept when it is a band's board."""
        if snapshot is None or len(self.deaths) >= DEATHS_KEPT:
            return
        band = band_of(snapshot)
        if band is None:
            return
        player = snapshot.player
        permanent, hasted = _speeds(snapshot)
        self.deaths.append({"band": band, "bucket": bucket(permanent, hasted, player.level),
                            "depth": snapshot.dungeon_level, "turn": snapshot.turn,
                            "level": player.level, "max_hp": player.max_hp,
                            "speed_plus": permanent, "hasted": bool(hasted)})
