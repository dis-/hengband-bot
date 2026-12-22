"""The sides already mixed and summoning at each other: hasten there and kill one side by force
(``room_sweep.alignment_split.when_mixed``).

QUEST_33 (クローン地獄).  The plan keeps a GOOD and an EVIL summoner from facing each other
(quest_alignment_split: no walk enters a cell where both act; the 段2 lure disengages when a Queen and
a Gachapin come to the same place, quest_lure_approach).  n1-c life-221 (2026-11-23 13:00-13:58) found
them past that: the last Queen and the three Gachapins in the east rooms, a Gachapin with the Queens'
ants beside it (巨大シロアリ at [20,56] by the Gachapin at [20,57], 巨大黒アリ at [22,56] by the one at
[22,57]), about forty ants killed on the way.  Asked 「善と悪の召喚持ちがすでに同じ部屋に混ざって互いに
召喚し合っている時、どうしますか？」, the owner (2026-11-23, verbatim): 「加速して向かい、強引に邪悪側を
排除する。」  While they are not mixed the split and the lure's disengage stay as they were.

What the game does (C:/hengband/src):

* A monster casts at a hostile-aligned monster it can ``projectable`` to within the spell range
  (melee/melee-spell.cpp ``monst_spell_monst``, melee-spell-flags-checker.cpp
  ``check_melee_spell_projection``, MAX_RANGE 18), and a summon cast at a monster lands beside that
  monster (mspell-summon.cpp).  GOOD and EVIL are hostile to each other (monster-entity.cpp
  ``check_sub_alignments``); a summoned monster of a race with neither takes its summoner's side
  (monster-floor/one-monster-placer.cpp): the Queens' ants are GOOD, the Gachapins' hydras EVIL.  A
  summon lands within 2 of its target (monster-floor/monster-summon.cpp ``summon_specific``:
  ``mon_scatter(..., 2)``).  So the sides are mixed and summoning at each other (``mixed_now``) when a
  summoned monster of one side -- a race with no side of its own, read by the plan's
  ``good_summons_symbols`` / ``evil_summons_symbols`` (quest_alignment_split ``_monster_side``) -- stands
  within ``SUMMON_SCATTER`` of an awake summoner of the other side: that side's summoner has cast at it,
  and it casts back (a sleeping one does nothing, ``decide_process_continue``; n1-c life-221 at [7,72],
  4492304: a fire ant beside the sleeping Spawn of Tsathoggua).  A summoner in a line with a monster of
  the other side only (a random monster passing, the player's own walk bringing them in sight) is not
  yet mixed: the split and the lure answer that.
* Each kill of either side is a KILL_ALL target (dungeon/quest-completion-checker.cpp
  ``complete_kill_all`` completes on the death of the last hostile, ``count_all_hostile_monsters``):
  while both sides summon, the floor's count grows.  With one side dead nobody on the floor is hostile
  to the other (the player's own fight remains).
* *Destruction* is refused on a fixed quest floor (spell-kind/spells-floor.cpp ``destroy_area`` returns
  false; destruction_use keeps it so): no part of this answer.  Even elsewhere it deletes monsters
  without the death that ``complete_kill_all`` is called from (monster-death.cpp).

The answer, once mixed (latched on the navigator, ``mixed_assault``, until the side to kill is dead:
its tracked summoner races ``living`` 0 and none of it on the board):

1. not hasted: the haste (speed_dose, the plan's own rule ``always_hasted``: the absorbed Speed, else a
   potion);
2. a monster of that side beside the player: the blow (combat_answer);
3. one in view or firing at the player: the shot, summoners first, then the nearest (quest_plan_base
   ``_shot``: me_ranged_first's choice by the shared expected value, me_device_attacks ``use_value``,
   with the area attack first where it out-damages every one-target answer over the group);
4. else a walk toward the nearest of them known on the board or kept fresh by the detections
   (quest_detect_remaining ``kept_rows``), over the cells where both sides act (they are mixed:
   ``split=False``), round the warning's and the owners' refusals.  The member the walk goes for
   (``navigator.mixed_assault_goal``) stays its target off the board at any age, at the cell a board
   last showed it on (``remain_seen``, or for a race the detections do not keep the walk's own
   ``mixed_assault_goal_seen``, n1-d life-017), until that cell is in the player's light and line with
   nothing on it (quest_room_sweep ``_in_light_and_line``, the sweep hunt's reading of a kept cell gone).
   The way is chosen through the monsters (``_through``): a hostile of either side beside the player
   on its next cell is struck (the plan's blow, combat_answer); only when that blow is refused, or a
   monster not beside stands there, is the way chosen round the monsters seen (``board.occupied``).

The walk does not go round the monsters it sees.  n1-d life-012 (Quest 33, 2026-12-17 01:47 and 01:51,
Zombie Magic-Eater Lv46, HP 889/890 at the first, ``loop-detected``): the walk's target was the same
Gachapin (index 10, last at (20,57)) on every board; its way changed with the monsters each cell
showed.  On (12,37) two of the Queens' fire ants (race 548, GOOD, not the side 2 strikes) stood on
(13,37) and (14,37) in the corridor down, the way round them led back by (11,38), where they were out
of view and the way led through (12,37) again.  On (26,38) a monster on the north way at (25,43) sent
the walk south by (27,37), from where it was out of view and the north way by (26,38) was the
shorter.  '9' and '1' in turn, until the pingpong guard's escalation stopped the bot on a floor it
cannot leave.  A seen monster moves and another cell shows others; a way that went round them was
undone by the next cell.

The walk's own member is not dropped for its age.  n1-c life-237 (Quest 33, 2026-12-13 06:57, Zombie
Magic-Eater Lv46, stall:floor-dwell:quest-strategy:mixed-assault-walk at turn 4855834): telepathy
(MAX_PLAYER_SIGHT 20, monster-update.cpp decide_sight_invisible_monster) showed the Gachapin (race 441,
+10) in its room at (22,58) only from [3,55] (game distance 20).  The walk to it goes west along row 1
and down the centre corridor, out of that reach at once; the detections' fresh window then
(quest_detect_remaining ``stale_turns``: 10 moves, 50 game turns at +10) ended on [4,39]-[6,39], about
16 steps on, the assault had no target and the lure of the steps after a summon (quest_summon_answer
``after_key``, its member's pulling cells about (9,51)) walked back east to [3,55], where the Gachapin
was sensed again: about 100 game turns a lap, 746 lure and 739 assault walks in the last 1500
decisions.  The fresh window is the wait reader's (whether a monster is still on the ground it was
judged on); the walk to kill one goes on to its last cell until it is shown again or looked at empty.
A member the walk never went for is not walked to from a stale cell: n1-c life-235's Bokrugs, last
shown 1371 game turns before its stop, stay the lure's (tests/test_n1c_235_q33_lure_approach_1211_recorded).

The survival rungs of the plan stay above it (quest_room_sweep ``key``: the summon answer, the 即死
escape, the cures, the withdrawal line, the heal, the haste); on a quiet board below the rest ratio
the rest comes first.  While mixed, the lure of 段2 and the walk out of a contact cell give way to it.
"""

from __future__ import annotations

from hengbot import combat_answer, quest_alignment_split, quest_exposure, quest_plan_base, speed_dose
from hengbot.model import Position

FIELD = "when_mixed"
ASSAULT_EVIL = "assault_evil"
ASSAULTS = {ASSAULT_EVIL: quest_alignment_split.EVIL}
WALK_REASON = "quest-strategy:mixed-assault-walk"
# A walk is tried toward this many of the nearest targets before the rung gives way.
WALK_TRIES = 3
SUMMON_SCATTER = 2  # monster-summon.cpp summon_specific: mon_scatter(..., 2)
_NEIGHBOURS = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)


def valid(value) -> bool:
    """The schema (quest_alignment_split.valid reads it)."""
    return value in ASSAULTS


def _side(plan) -> str | None:
    split = quest_alignment_split.split_of(plan)
    return None if split is None else ASSAULTS.get(split.get(FIELD))


def _known(snapshot) -> list:
    return [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters) if monster.hostile]


def mixed_now(policy, snapshot, navigator, plan) -> bool:
    """A summoned monster of one side within ``SUMMON_SCATTER`` of an awake summoner of the other side
    on the board: the one side has summoned at it (module docstring)."""
    split = quest_alignment_split.split_of(plan)
    if split is None:
        return False
    summoners, summoned = [], []
    for monster in _known(snapshot):
        mark = quest_alignment_split._monster_side(policy, monster, split)
        if mark is None:
            continue
        knowledge = policy._monrace_knowledge.get(monster.race_id)
        cell = (monster.position.y, monster.position.x)
        if getattr(knowledge, "can_summon", False) and not monster.asleep:
            summoners.append((mark, cell))
        if quest_alignment_split.side(knowledge) is None:
            summoned.append((mark, cell))   # the side read from the plan's summons symbols
    return any(mark != other and quest_exposure.game_distance(cell, spot) <= SUMMON_SCATTER
               for mark, cell in summoners for other, spot in summoned)


def _side_living(policy, snapshot, navigator, plan, side) -> bool:
    split = quest_alignment_split.split_of(plan)
    tracked = any(quest_alignment_split.side(policy._monrace_knowledge.get(race)) == side
                  and quest_alignment_split.living(policy, snapshot, navigator, plan, race) > 0
                  for race in split["tracked_races"])
    return tracked or any(quest_alignment_split._monster_side(policy, monster, split) == side
                          for monster in _known(snapshot))


def observe(policy, snapshot, navigator, plan) -> None:
    """Every board: latch the assault when the sides are seen mixed; release it when its side is dead."""
    side = _side(plan)
    if side is None:
        return
    if not navigator.mixed_assault:
        if mixed_now(policy, snapshot, navigator, plan):
            navigator.mixed_assault = True
        return
    if not _side_living(policy, snapshot, navigator, plan, side):
        navigator.mixed_assault = False
        navigator.mixed_assault_goal = None
        navigator.mixed_assault_goal_seen = None


def active(policy, snapshot, navigator, plan) -> bool:
    return _side(plan) is not None and bool(navigator.mixed_assault)


def _summons(policy, race) -> bool:
    return bool(getattr(policy._monrace_knowledge.get(race), "can_summon", False))


def _goal_entry(navigator) -> tuple | None:
    """(race, cell) where a board last showed the member the walk goes for: the detections' record
    (``remain_seen``, the tracked races), else the walk's own (``mixed_assault_goal_seen``, any race)."""
    goal = navigator.mixed_assault_goal
    if (entry := navigator.remain_seen.get(goal)) is not None:
        return entry[0], tuple(entry[1])
    seen = navigator.mixed_assault_goal_seen
    if seen is not None and seen[0] == goal:
        return seen[1], tuple(seen[2])
    return None


def _goal_cell(policy, snapshot, navigator, plan, side) -> tuple[int, tuple[int, int]] | None:
    """(race, cell) of the member the walk goes for (``navigator.mixed_assault_goal``) when the board
    does not show it: where a board last showed it (``_goal_entry``), at any age; the goal is dropped
    when that member is no longer known, is not of the side, or its cell is in the player's light and
    line with nothing on it (quest_room_sweep ``_in_light_and_line``, the sweep hunt's reading of a kept
    cell gone).

    The walk's own record is for a race the detections do not keep.  n1-d life-017 (Quest 33,
    2026-12-22 11:40, Magic-Eater Lv47, HP 998/998, ``loop-detected``): Fasolt the Giant (index 17,
    race 506, EVIL, not a tracked race) at (5,70) was shown by telepathy from [25,69], 20 away
    (MAX_PLAYER_SIGHT), and not from [25,68], 21 away.  From [25,69] this walk stepped west for it to
    [25,68]; there the goal had no cell (no ``remain_seen`` row) and was dropped, the board had no EVIL
    member, and the lure (quest_summon_answer ``_lure``) stepped east again toward the cats locked in
    their room, until the loop detector stopped the bot."""
    from hengbot import quest_room_sweep  # it asks this module for its rung

    entry = _goal_entry(navigator)
    if (entry is None or quest_alignment_split.side(policy._monrace_knowledge.get(entry[0])) != side
            or (not snapshot.player.blind and quest_room_sweep._in_light_and_line(
                navigator, snapshot, quest_plan_base._cell(snapshot.player.position), entry[1]))):
        navigator.mixed_assault_goal = None
        navigator.mixed_assault_goal_seen = None
        return None
    return entry


def _targets(policy, snapshot, navigator, plan, side) -> list[tuple[bool, tuple[int, int], int]]:
    """(summoner, cell, index) of the side to kill: on the board, then the tracked ones the detections
    keep fresh (quest_detect_remaining ``kept_rows``), and the member the walk goes for at its last cell
    at any age (``_goal_cell``; module docstring, n1-c life-237)."""
    from hengbot import quest_detect_remaining

    split = quest_alignment_split.split_of(plan)
    rows = []
    for monster in _known(snapshot):
        if quest_alignment_split._monster_side(policy, monster, split) == side:
            rows.append((_summons(policy, monster.race_id), (monster.position.y, monster.position.x),
                         monster.index))
    shown = {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    kept = quest_detect_remaining.kept_rows(policy, snapshot, navigator, plan)
    for index, (race, cell, _turn) in kept.items():
        if quest_alignment_split.side(policy._monrace_knowledge.get(race)) == side:
            rows.append((_summons(policy, race), tuple(cell), index))
    goal = navigator.mixed_assault_goal
    if goal is not None and goal not in shown and goal not in kept:
        if (entry := _goal_cell(policy, snapshot, navigator, plan, side)) is not None:
            rows.append((_summons(policy, entry[0]), entry[1], goal))
    return rows


def _through(policy, snapshot, navigator, plan, board, goals) -> str | None:
    """The walk's step on the way that does not go round the monsters (module docstring, n1-d
    life-012): its next cell when nothing seen stands on it; the blow when a hostile of either side
    stands there beside the player (the plan's ``board.beside``, combat_answer); else None (the walk
    round them)."""
    from hengbot import quest_room_sweep  # it asks this module for its rung

    way = quest_room_sweep._path(policy, navigator, plan, snapshot, goals, split=False)
    if len(way) < 2:
        return None
    if way[1] not in board.occupied:
        return quest_plan_base._path_step(policy, snapshot, way, WALK_REASON)
    blocker = next((monster for monster in board.beside if monster.position == way[1]), None)
    if blocker is None:
        return None
    answer = combat_answer.adjacent_attack(policy, snapshot, [blocker], quest_plan_base.MELEE_REASON)
    return None if answer is None else answer.key


def key(policy, snapshot, navigator, plan, board, *, quiet: bool = False) -> str | None:
    """The assault's step on this board (module docstring), else None."""
    side = _side(plan)
    if (side is None or not navigator.mixed_assault or snapshot.player.blind or snapshot.player.confused):
        return None
    if quiet and snapshot.player.hp_ratio < float(plan.get("rest_below_ratio", 0)):
        return None  # a quiet board: the plan's rest first
    split = quest_alignment_split.split_of(plan)
    targets = _targets(policy, snapshot, navigator, plan, side)
    if not targets:
        return None
    if not policy._player_hasted(snapshot):
        hasted = speed_dose.key(policy, snapshot, quest_plan_base.SPEED_REASON)
        if hasted is not None:
            return hasted
    here = snapshot.player.position

    def order(monster):
        knowledge = policy._monrace_knowledge.get(monster.race_id)
        return (not getattr(knowledge, "can_summon", False), here.distance_to(monster.position))

    reachable = sorted((monster for monster in (*board.in_view, *board.firing)
                        if quest_alignment_split._monster_side(policy, monster, split) == side), key=order)
    beside = [monster for monster in reachable if here.distance_to(monster.position) <= 1]
    if beside:
        answer = combat_answer.adjacent_attack(policy, snapshot, beside[:1], quest_plan_base.MELEE_REASON)
        if answer is not None and answer.key is not None:
            return answer.key
    for monster in reachable:
        if (shot := quest_plan_base._shot(policy, snapshot, monster)) is not None:
            return shot
    from hengbot import quest_room_sweep  # it asks this module for its rung

    cells = sorted({(not summons, quest_exposure.game_distance((here.y, here.x), cell), cell, index)
                    for summons, cell, index in targets})
    shown = {monster.index: monster.race_id for monster in _known(snapshot)}
    for _summons, _distance, cell, index in cells[:WALK_TRIES]:
        goals = {Position(cell[0] + dy, cell[1] + dx) for dy, dx in _NEIGHBOURS}
        step = _through(policy, snapshot, navigator, plan, board, goals)
        if step is None:
            path = quest_room_sweep._path(policy, navigator, plan, snapshot, goals, board.occupied, split=False)
            step = quest_plan_base._path_step(policy, snapshot, path, WALK_REASON)
        if step is not None:
            # Walked to until shown again or looked at empty (``_goal_cell``), at the cell shown now.
            navigator.mixed_assault_goal = index
            if index in shown:
                navigator.mixed_assault_goal_seen = (index, shown[index], cell)
            return step
    return None
