"""The escape count behind the two-escape return: per floor, and an escape whose cause a
*Destruction* removed no longer counts.

Owner 2026-11-09 (deaths-1109 A, 「全部の逃げを数える」): every relocating escape from enemies
counts, and the second returns to town (``EMERGENCY_RETURN_COUNT``).  Owner 2026-11-11
(verbatim): 「逃げは階が変わればリセット。逃げた原因を後から*破壊*で排除した場合もリセット。」,
on the question 「*破壊*すれば階の脅威は減るので滞在しても問題はない。」.

- The count (``policy._dive_emergencies``) is the floor's: the escape that leaves a floor (a
  stair, Teleport Level) is counted for the floor it left, and may latch the return there as
  before; then the count starts again at 0 on the new floor.
- Each counted escape remembers its cause: the awake hostiles known on the board the escape
  was decided on (seen or detected) of the most dangerous race among them (the largest static
  melee or ranged damage; a pack of that race is one cause), each with its last known position, followed while it stays known
  on the floor.  When a *Destruction* flashes and every cause of an escape was last known
  within the radius it always destroys (``destruction_use.GUARANTEED_RADIUS``) and none of
  them is known on the flash board, that escape leaves the count.  An escape with no known
  cause (an unseen attacker) stays counted.
- The dive's total of counted escapes (``_dive_escapes_total``) is what the over-extension
  judgement reads, as it read the dive's count before (no floor reset, no removal); the dive's
  emergency *Destruction* decisions are added to it alone (``destruction``, overextend_ceiling).
- An escape decided on a floor the unsafe-recall fallback's Castle climbs from (deeper than its
  band, dive_floor.climbing_floor; owner 2026-11-17 「49Fに帰還して上り階段を探して適正階層まで
  行く」) counts for the floor's return as any other but is no over-extension evidence: the
  floor is deeper than the band by the owner's own choice of landing (``judged=False``; the
  floor's share of them, ``_floor_unjudged_escapes``, is left out of ``dive_total``).
- On such a floor the count starts no town return (``returns_on``).  Owner 2026-11-22
  (verbatim) 「上りの間は即死以外でもテレポートを許すが」: during the climb the escape is the
  teleport and the search for the up stairs goes on, without a Recall.  n1-a life-531
  (13:26-13:40, Mountain 47F): the second escape latched the return, the Recall answered n to
  the reset question outside the band and every visit landed on 50F again, six times.  The
  emergency ladder's own returns (low HP, a status, an instant death) are not the count's.
- Whether an escape joins the count is one answer (``joins``): an escape of the registry's
  ``EMERGENCY`` kind joins whenever the decision sent it; any other counted escape (``RELOCATING``)
  joins as the owner's 2026-11-14 line of fire says (line_of_fire ``counts``).  Coordinator
  2026-12-04 (the owner's 2026-12-02 leave to set in-game rules): the emergency ladder already
  judged the board an emergency, and on 50F+ the teleport is read only on the 即死 board of the
  monsters with a line of fire (deep_teleport ``allows``, the ``danger`` reading of 2026-11-15 Q5);
  the count must not judge again with another reading whether that escape was one.  n1-c life-230
  (Angband 89F, 2026-12-04): four Teleportation scrolls read on 即死 boards (the in-fire p95 1130,
  623, 630, 721 against HP 613) were counted none (the ``counting`` reading took the unknown grids
  for walls), so the second (turn 4017536) latched no return and the character died 225 game turns
  later on the fourth landing.  The 11-14 intent (a teleport from a monster that cannot reach the
  player is no escape) stays with the relocating escapes, where the leave from a sensed monster is.
"""

from __future__ import annotations

from hengbot import dive_floor, line_of_fire, reasons
from hengbot.model import Position, game_distance

CAUSE_BOARD = "_escape_cause_board"
ESCAPES = "_floor_escape_causes"
TOTAL = "_dive_escapes_total"
UNJUDGED = "_floor_unjudged_escapes"


def _known_hostiles(snapshot):
    return [m for m in (*snapshot.visible_monsters, *snapshot.detected_monsters) if m.hostile]


def _danger(monster) -> int:
    return max(monster.max_melee_damage, monster.max_ranged_damage)


def causes_of(snapshot) -> dict:
    """{index: (race_id, position)} of the causes an escape decided on ``snapshot`` has: the
    awake known hostiles (every known hostile when none is awake) of the most dangerous race
    among them -- a pack is one cause."""
    hostiles = _known_hostiles(snapshot)
    hostiles = [m for m in hostiles if not m.asleep] or hostiles
    if not hostiles:
        return {}
    worst = max(_danger(m) for m in hostiles)
    races = {m.race_id for m in hostiles if _danger(m) == worst}
    return {m.index: (m.race_id, m.position) for m in hostiles if m.race_id in races}


def reset(policy) -> None:
    """A new floor or a new dive: no escape counted here yet."""
    policy._dive_emergencies = 0
    setattr(policy, ESCAPES, [])
    setattr(policy, UNJUDGED, 0)


def start_dive(policy) -> None:
    reset(policy)
    setattr(policy, TOTAL, 0)


def _emergency(reason) -> bool:
    row = reasons.lookup(reason)
    return row is not None and row.kind == reasons.EMERGENCY


def joins(policy, snapshot, reason) -> bool:
    """The escape ``reason`` decided on ``snapshot`` joins the floor's count: the one answer the
    observation's count (``joined``) and the latches that start the return on the second escape
    before it is counted (policy ``_latch_repeat_emergency_return``) read (the module docstring)."""
    return _emergency(reason) or line_of_fire.counts(policy, snapshot, reason)


def joined(policy, reason) -> bool:
    """``joins`` for the escape decided on the previous board (the observation's reading)."""
    return _emergency(reason) or line_of_fire.counted(policy, reason)


def count(policy, *, judged: bool = True) -> None:
    """One escape decided on the previous board, counted with that board's causes.
    ``judged``: the over-extension judgement reads it too (not on a climb floor)."""
    policy._dive_emergencies += 1
    if judged:
        setattr(policy, TOTAL, getattr(policy, TOTAL, 0) + 1)
    else:
        setattr(policy, UNJUDGED, getattr(policy, UNJUDGED, 0) + 1)
    escapes = getattr(policy, ESCAPES, None)
    if escapes is None:
        escapes = []
        setattr(policy, ESCAPES, escapes)
    escapes.append(dict(getattr(policy, CAUSE_BOARD, {})))


def destruction(policy, *, judged: bool = True) -> None:
    """One emergency *Destruction* decided on the previous board (reasons
    ``emergency_destruction``): the dive's over-extension total only (``dive_total``), never the
    floor's count -- owner 2026-11-04 「破壊の回数だけでは帰還しない」 keeps it out of the return.
    Supervisor 2026-11-29 (overextend_ceiling, n1-b life-423 on 90F): a dive answered by
    *Destruction* after *Destruction* that kept nothing is over-extended as one that escaped."""
    if judged:
        setattr(policy, TOTAL, getattr(policy, TOTAL, 0) + 1)


def returns_on(policy, snapshot, floor_key) -> bool:
    """The count may start the town return for an escape decided on ``floor_key``: not on a
    climb floor of the held climb switch (dive_floor.climb_switch_floor, owner 2026-11-22)."""
    return not dive_floor.climb_switch_floor(policy, snapshot, floor_key)


def dive_total(policy) -> int:
    """The dive's counted escapes for the over-extension judgement (a count set without the
    observation, as some callers do, is read as it is)."""
    return max(getattr(policy, TOTAL, 0),
               policy._dive_emergencies - getattr(policy, UNJUDGED, 0))


def after_board(policy, snapshot, previous_floor) -> None:
    """After the board's escape was counted: the floor reset, the causes followed, and this
    board's causes kept for the escape that may be decided on it."""
    if not hasattr(policy, ESCAPES):
        setattr(policy, ESCAPES, [])
    if (previous_floor is not None and previous_floor[1] > 0
            and previous_floor != snapshot.floor_key):
        reset(policy)
    else:
        known = {m.index: m for m in _known_hostiles(snapshot)}
        for escape in getattr(policy, ESCAPES):
            for index, (race, _) in list(escape.items()):
                monster = known.get(index)
                if monster is not None and monster.race_id == race:
                    escape[index] = (race, monster.position)
    setattr(policy, CAUSE_BOARD, causes_of(snapshot))


def destroyed(policy, snapshot, centre: Position, radius: int) -> None:
    """The flash: drop every escape whose causes were all inside the destroyed circle."""
    escapes = getattr(policy, ESCAPES, None)
    if not escapes:
        return
    known = {(m.index, m.race_id) for m in _known_hostiles(snapshot)}

    def removed(escape) -> bool:
        return bool(escape) and all(
            game_distance(centre, position) <= radius and (index, race) not in known
            for index, (race, position) in escape.items())

    kept = [escape for escape in escapes if not removed(escape)]
    policy._dive_emergencies = max(0, policy._dive_emergencies - (len(escapes) - len(kept)))
    setattr(policy, ESCAPES, kept)
