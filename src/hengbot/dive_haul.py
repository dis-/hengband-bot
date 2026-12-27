"""What a dive brought back: the kept items the over-extension judgement reads.

Owner 2026-11-15 (verbatim): 「持ち帰るべき有効な品を5つ以上拾う、に条件を引き上げる。壊す、
捨てる品をカウントしない。」  Asked why n1-c (life-214, Angband 49F, about fifty dives in two hours,
most of them 20-60 s) never fell back to a shallower depth: a dive with more than
``OVEREXTEND_LOOT_MAX`` pickups reset the over-extended streak (``over_extension.judge_dive``),
and every pickup decision counted -- a pile whose items the game's auto-destroy took on the spot
(自動破壊, src/autopick/autopick.cpp autopick_pickup_items), a piece it destroyed when identified
(destroy_identify, src/spell-kind/spells-perception.cpp), junk the bot destroyed right after
(``junk_destroy_now``), a device absorbed.  At 16:06 a dive of six pickups that kept four items
reset the streak at 2.

Counted now, at the dive's end (its town arrival board), from what is actually carried there:

- an acquisition is a dungeon board of the dive on which the units of an item kind (tval,
  sval) carried -- the pack and the worn slots together, so wielding a find or swapping gear
  moves nothing -- rose above the board before (a pickup, the game's auto-pickup, several
  items of one ``g`` each counted);
- a kind's acquisitions count up to the units of it kept: carried at arrival and not junk
  (``_junk_class``, the one predicate of what is never kept), less what the dive started
  with.  An item destroyed or dropped on the way is no longer carried, so it does not count,
  nor do consumables used up and ammunition shot and picked up again (the kind has no more
  units than the dive started with).

The number counted is ``_dive_kept_loot``; ``_dive_loot`` stays the dive's acquisitions so
far for the viewer.  A process that started in the dungeon begins the dive on its first board
(``policy_observation._observe``) as before; a policy without a recorded start (restored from
an older checkpoint) counts nothing kept.
"""

from __future__ import annotations

from collections import Counter

START = "_dive_start_units"
LAST = "_dive_pack_units"
ACQUIRED = "_dive_acquisitions"
# The pack's stacks by kind at the dive's start (``filled_pack``).
START_STACKS = "_dive_start_stacks"


def _kind(item) -> tuple:
    return (item.tval, item.sval)


def _stacks(snapshot) -> Counter:
    return Counter(_kind(item) for item in snapshot.inventory)


def _units(snapshot) -> Counter:
    units: Counter = Counter()
    for item in (*snapshot.inventory, *snapshot.equipment):
        units[_kind(item)] += max(1, item.count)
    return units


def start(policy, snapshot) -> None:
    """The first dungeon board of a dive: what it starts with, nothing acquired yet."""
    units = _units(snapshot)
    setattr(policy, START, units)
    setattr(policy, LAST, units)
    setattr(policy, ACQUIRED, Counter())
    setattr(policy, START_STACKS, _stacks(snapshot))
    policy._dive_loot = 0


def board(policy, snapshot) -> None:
    """A dungeon board of the dive: the kinds whose carried units rose since the board before."""
    before = getattr(policy, LAST, None)
    units = _units(snapshot)
    setattr(policy, LAST, units)
    if before is None:
        return
    acquired = getattr(policy, ACQUIRED, None)
    if acquired is None:
        acquired = Counter()
        setattr(policy, ACQUIRED, acquired)
    for kind, count in units.items():
        if count > before.get(kind, 0):
            acquired[kind] += 1
            policy._dive_loot = getattr(policy, "_dive_loot", 0) + 1


def kept(policy, snapshot) -> int:
    """The dive's acquisitions still carried, not junk, on its town arrival board."""
    start_units = getattr(policy, START, None)
    acquired = getattr(policy, ACQUIRED, None)
    if start_units is None or not acquired:
        return 0
    carried: Counter = Counter()
    valid: Counter = Counter()
    for item in (*snapshot.inventory, *snapshot.equipment):
        kind = _kind(item)
        if kind not in acquired:
            continue
        carried[kind] += max(1, item.count)
        if policy._junk_class(snapshot, item) is None:
            valid[kind] += max(1, item.count)
    total = 0
    for kind, times in acquired.items():
        gained = min(carried[kind] - start_units.get(kind, 0), valid[kind])
        if gained > 0:
            total += min(times, gained)
    return total


def filled_pack(policy, snapshot) -> bool:
    """The pack is full and this dive filled it (the one answer of the dive's pack-full return and
    of its stairs): the town sent it out with the room its departure asks for.

    A pack that started the dive with fewer free slots than ``MIN_TERMINAL_FREE_PACK_SLOTS`` left
    by the forced departure (every other departure keeps them, policy_town
    ``_town_pack_space_ready``): the town could not make the room, and a return brings the pack back
    to that town.  n1-a life-546 2026-12-09 09:50-12:31 left with 23 of 23 stacks about every 40
    seconds; n1-b life-472 2026-12-27 11:02-12:50 with 21 or 22, and one or two pickups ended 36 of
    its 66 dives.  The dive goes on with the pack as it is (full_pack_exchange judges a pickup on a
    full pack) and returns by its other lines.  A dive without a recorded start (a policy restored
    from an older checkpoint) reads a full pack as filled.
    """
    from hengbot import home_full_dive
    from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS, PACK_CAPACITY
    if len(snapshot.inventory) < PACK_CAPACITY:
        return False
    # While the Home is full the town cannot take the loot: the pack ends no dive and refuses no
    # stairs (home_full_dive, coordinator 2026-12-22 decision A; n1-a life-550 12:04-12:23, six
    # round trips in eighteen minutes of one- or two-minute dives).
    if home_full_dive.applies(policy, snapshot):
        return False
    started = getattr(policy, START_STACKS, None)
    if started is None:
        return True
    return PACK_CAPACITY - sum(started.values()) >= MIN_TERMINAL_FREE_PACK_SLOTS


def end(policy) -> None:
    """The dive is judged: forget its record."""
    for name in (START, LAST, START_STACKS):
        setattr(policy, name, None)
    setattr(policy, ACQUIRED, Counter())
