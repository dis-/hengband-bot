"""The floor items the bot's own kills dropped (the kill drops), remembered for the floor visit.

Owner 2026-11-29 (verbatim): 「今のbotの特性からすると床落ちアイテムの回収よりは敵を倒すほうが得意で、
どちらもあまり効率が良くない。効率化のためにはどちらかを良くする改良が必要である。」  The
supervisor chose the killing side, and this module is its first part: what the kills drop is kept.
The measurement of 2026-11-29 (the supervisor's kill-efficiency sample, Angband 80F+, the
Magic-Eaters n1-c life-225 / n1-b life-423): of the items the killed monsters dropped, 28% / 24%
were picked up, 39% / 32% went to the pick rules' auto-destroy, 18% / 25% were erased by a later
*Destruction* of the bot's own and 12% / 13% were left on the floor when it was left.

A kill drop (``piles``) is a found floor pile (grid_map ``found_items``: y, x, count, tval...) that
appeared, or whose classes changed, within ``ATTRIBUTION_TURNS`` game turns after a kill line
(game_messages ``KILL_LINES``) named a hostile of the board before that is gone from this one, and
within ``SCATTER`` of that hostile's last cell.  The game drops a dead monster's items at its cell
(monster-floor/monster-death.cpp:88-287 ``drop_near`` at ``md_ptr->get_position()``), each on a
cell at most 3 off in either axis with dy*dy + dx*dx <= 10 (floor/floor-object.cpp:329-335) while
one is free.  The attribution window is the measurement's own (30 game turns, as its
ke_snap.py attributed the 18% / 25% and the 12% / 13% above): a drop out of the light is shown
when the light or the map reaches it, as the shield of n1-c life-225's 8407154 kill was 18 game
turns later (8407172).

A kept kill drop (``kept_piles``) is one the loot owner would take now (policy ``_loot_candidates``: the
one floor value and safety judgement, so the pick rules' junk, the corpses and the plain sale-only
gear of the speed ceiling are not).  The askers: destruction_loot (the fetch before a non-urgent
*Destruction*) and hunt_items ``walk_key`` (the walk before a planned exit).  No class or character
is named.
"""

from __future__ import annotations

from hengbot import game_messages
from hengbot.model import Position

# The game turns after a kill line in which a new or changed pile near the dead hostile's cell is
# its drop (the 2026-11-29 measurement's attribution, module docstring).
ATTRIBUTION_TURNS = 30
# The farthest a drop lands from the dead monster's cell in either axis while a cell is free
# (floor/floor-object.cpp:329-335 drop_near: dy, dx in -3..3, dy*dy + dx*dx <= 10).
SCATTER = 3
# {"floor": floor_key, "turn": the game turn of the board observed last, "hostiles": {index:
#  (name, Position)} of that board, "rows": {Position: tuple of the pile's classes} of that board,
#  "sites": [(game turn, Position)] the dead hostiles' last cells within ATTRIBUTION_TURNS,
#  "drops": set of Position (the kill drops still on the floor)}
MEMORY = "_kill_drops_memory"


def _memory(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        memory = {"floor": snapshot.floor_key, "turn": None, "hostiles": {}, "rows": {},
                  "sites": [], "drops": set()}
        setattr(policy, MEMORY, memory)
    return memory


def _kill_line_name(line: str) -> str | None:
    """The monster a kill line names (game_messages), else None."""
    from hengbot.unseen_strike import message_text  # import cycle
    line = message_text(line)
    for prefix in (game_messages.ECHIZEN_PREFIX, game_messages.ECHIZEN_PREFIX_EN):
        if line.startswith(prefix):
            line = line[len(prefix):]
    for suffix in game_messages.KILL_LINES:
        if line.endswith(suffix):
            return line[:-len(suffix)] or None
    for prefix in game_messages.KILL_LINES_EN:
        if line.startswith(prefix):
            return line[len(prefix):].rstrip(".!") or None
    return None


def _rows(snapshot) -> dict:
    return {Position(row[0], row[1]): tuple(row[3:]) for row in snapshot.found_items or ()}


def observe(policy, snapshot) -> None:
    """Each dungeon board: the kill sites of this board's kill lines, the new piles beside a
    recent site (the kill drops) and the drops gone from the floor."""
    if snapshot.in_town or snapshot.found_items is None:
        return
    memory = _memory(policy, snapshot)
    turn = snapshot.turn
    shown = {monster.index: (monster.name, monster.position)
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile}
    rows = _rows(snapshot)
    if memory["turn"] != turn:
        names = {name for name in map(_kill_line_name, snapshot.messages) if name}
        if names:
            memory["sites"].extend((turn, position) for index, (name, position)
                                   in memory["hostiles"].items()
                                   if index not in shown and name in names)
        memory["sites"] = [(at, position) for at, position in memory["sites"]
                           if 0 <= turn - at <= ATTRIBUTION_TURNS]
        before = memory["rows"]
        for position, classes in rows.items():
            if before.get(position) != classes and any(
                    max(abs(position.y - site.y), abs(position.x - site.x)) <= SCATTER
                    for _at, site in memory["sites"]):
                memory["drops"].add(position)
    memory["drops"] &= set(rows)
    memory["turn"] = turn
    memory["hostiles"] = shown
    memory["rows"] = rows


def piles(policy, snapshot) -> frozenset:
    """The kill drops still on this floor (``observe``)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return frozenset()
    return frozenset(memory["drops"])


def kept_piles(policy, snapshot) -> frozenset:
    """The kill drops the loot owner would take (policy ``_loot_candidates``)."""
    drops = piles(policy, snapshot)
    if not drops:
        return frozenset()
    return drops & frozenset(policy._loot_candidates(snapshot))
