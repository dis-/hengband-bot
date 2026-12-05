"""The melee battle on Angband 99F (Oberon) and 100F (the Serpent of Chaos): stage S4.

Supervisor 2026-12-05, stage S4 of jsonlog/n1a-melee-finale-design-1205.md (its correction
section included), after the owner's 2026-12-05 「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、
必要なステータスや物資を逆算する時期」 and two answers of the same day (verbatim):

* 「n1-a の戦い方について。仙術の魔法で召喚された敵に対応できないケースは非常に多いが、その場合どう
  立ち回るつもりか。基本的にはテレポートで離脱しなければならないはずである。」 -- a summon is answered
  by a Teleportation scroll whatever the HP (``_summon_key``); Sorcery's Banishment stands in only
  when every summoned monster in view is known non-RES_TELE, none is merely sensed, and the shown
  success is at least the reliability line (realm_spells ``castable`` at RELIABLE_MIN_SUCCESS:
  the existing answer, no new line).  The *Destruction* scroll beside the target is no answer.
* 「寄り直す間はうまく壁を挟んで召喚や攻撃魔法を受けないようにしなければならない」 -- the walk back
  to the target uses covered cells only (``covered``) up to the step that makes the player
  adjacent; with no such walk the player waits in a covered cell (``_cover_key``), bounded.

Still in force from the device finale (owner 2026-11-20 .. 11-26): the small floor
(angband_finale_battle ``_small_floor``), the arrival sweep with *Destruction* (破壊で一巡, the
device's ``_sweep_key``, the target allowed only before the fight starts), no search on 99F/100F
(the battle answers every board, ``_cover_key`` waits, never searches), no Light Area (none cast
here), the full heal after a teleport before acting (``_recover_key``), walking away is no
escape, no disintegration attack.  The device's leaves dropped for melee (the design's 7-1, 7-2,
7-5): the teleport at distance 2 or less, below 800 after a hit, and with the target and another
monster in one line.

The game (C:/hengband/src):

* A monster casts a direct spell only along a projectable line to the player's grid
  (mspell-lite.cpp:209-216 decide_lite_projection).  Without one it aims a ball, a breath or a
  summon at a grid next to the player that is projectable from it (adjacent_grid_check,
  mspell-lite.cpp:39-80; only a grid whose terrain has PROJECTION is tried, :64), and with
  neither only the indirect spells at a remembered target (mspell-lite.cpp:180-186).  A BR_DISI
  monster also breathes through walls while ``cdis < get_max_range() / 2`` = 9
  (mspell-lite.cpp:139-151; angband-system.cpp:45-48 max range 18).  Hence ``covered``: the
  player's grid and every neighbouring PROJECTION grid unreachable by a projection from the
  target (line_of_fire ``cell_exposed``, the bot's one reading of a monster's line of fire to a
  cell), and against the Serpent a distance of ``DISINTEGRATE_REACH`` or more where it can be
  had.
* The Serpent of Chaos (MonraceDefinitions.jsonc id 862, :52238) is KILL_WALL and comes through
  rock; Oberon (id 860, :52006) is OPEN_DOOR / BASH_DOOR / MOVE_BODY only (``_target_walk``).
* *Destruction* (spells-floor.cpp destroy_area :264-289) heals a QUESTOR to full and teleports it;
  every other monster is deleted.  The scroll's and the staff's radius is 13 + randint0(5)
  (scroll-read-executor.cpp:342, cmd-usestaff.cpp:282): once the fight started, no *Destruction*
  unless the target is shown and farther than ``DESTRUCTION_CLEARANCE`` (the worst radius + 2,
  coordinator 2026-12-05).
* *Healing* heals 1200 (quaff-effects.cpp:131), Healing 300 (:129), Cure Critical Wounds 6d8
  (:127); each cures blindness and confusion (cure_critical_wounds).  Heroism (:118), Berserk
  Strength (:120, sval 33), Speed +10 (player-speed.cpp:189-190).

The per-board order (``key``), the first that answers wins:
 1. *Healing* below ``table.STAR_HEAL_BELOW`` (800); without one, the teleport (the design's
    「*体力回復* が尽きた」), or (unable to read) a Potion of Life;
 2. the abort recall (``abort_due``) and the device's recall cases (angband_finale_battle
    ``recall_permitted``);
 3. blindness or confusion: Cure Critical Wounds, Healing, *Healing*; with none the teleport is
    tried (the game refuses a scroll then: ``_can_read_scrolls``, so the fight goes on);
 4. a summon: Banishment under its three conditions, else the Teleportation scroll;
 4b. STR or DEX drained by ``RESTORE_FIGHT_POINTS`` or more (any amount once the blows fell):
    a Mushroom of Restoring, else the stat's Restore potion (coordinator 2026-12-05);
 5. the device's eating rungs (hunger, the recharge food);
 6. the arrival sweep while the fight has not started;
 7. the recovery after a teleport: to a covered cell, the heal to full, STR/DEX/CON restored,
    then *Destruction* of the
    others while the target is shown beyond ``DESTRUCTION_CLEARANCE``;
 8. the detection where the teleport landed and the map after a *Destruction* (the device's);
 9. adjacent: Speed (total +35 wanted, ``table.FIGHT_SPEED``), Berserk against the Serpent with
    resist curse, Heroism, then the blow;
10. the walk back over covered cells; the buffs before the adjacency step; else the wait in the
    best covered cell (``_cover_key``), bounded by ``COVER_WAIT_GAME_TURNS``: then *Destruction*
    reshapes the ground (the target shown beyond the clearance), the detection, or a teleport;
11. the target shown nowhere: the walk to its last-seen cell over covered cells, the device's
    search lap (``_lost_key``) and its wait.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import NamedTuple

from hengbot import angband_finale, angband_finale_battle as device, finale_style
from hengbot import melee_finale_table as table
from hengbot.model import (
    RESTORE_POTION_SVAL_BY_STAT, STAT_NAMES, SV_POTION_CURE_CRITICAL, SV_POTION_HEALING,
    SV_POTION_HEROISM, SV_POTION_LIFE, SV_POTION_STAR_HEALING, TVAL_POTION, Position,
    game_distance,
)
from hengbot.policy_constants import MONSTER_SPELL_MAX_RANGE

# The in-fight reasons share one prefix, a HOLD row of reasons.STATIONARY_ROWS: the blow and the
# potions beside the target stay on one cell by design, bounded by the fight's own supplies.
FIGHT_REASON = "angband-finale:melee-fight"
STRIKE_REASON = f"{FIGHT_REASON}:strike"
STAR_HEAL_REASON = f"{FIGHT_REASON}:star-healing"
LIFE_REASON = f"{FIGHT_REASON}:life"
CURE_REASON = f"{FIGHT_REASON}:cure"
HASTE_REASON = f"{FIGHT_REASON}:haste"
HERO_REASON = f"{FIGHT_REASON}:heroism"
BERSERK_REASON = f"{FIGHT_REASON}:berserk"
# Counted by finale_fight_record (its BANISH_WORDS).
BANISH_REASON = f"{FIGHT_REASON}:banish"
HEAL_REASON = f"{FIGHT_REASON}:recover-healing"
RESTORE_REASON = f"{FIGHT_REASON}:restore"
APPROACH_REASON = "angband-finale:melee-approach"
COVER_STEP_REASON = "angband-finale:melee-to-cover"
# The wait in a covered cell (an EXEMPT row of reasons.STATIONARY_ROWS, stationary_bounds
# ``MELEE_COVER_WAIT_MAX_GAME_TURNS`` above this module's own ``COVER_WAIT_GAME_TURNS``).
COVER_WAIT_REASON = "angband-finale:melee-cover-wait"
# The reasons of this module's own keys (``planned_step``).
BATTLE_REASONS = (FIGHT_REASON, APPROACH_REASON, COVER_STEP_REASON, COVER_WAIT_REASON)
CLEAR_SUFFIX = ":angband-finale-melee-clear"
RESHAPE_SUFFIX = ":angband-finale-melee-reshape"

STAR_HEALING = (TVAL_POTION, SV_POTION_STAR_HEALING)
HEALING = (TVAL_POTION, SV_POTION_HEALING)
CURE_CRITICAL = (TVAL_POTION, SV_POTION_CURE_CRITICAL)
LIFE = (TVAL_POTION, SV_POTION_LIFE)
HEROISM = (TVAL_POTION, SV_POTION_HEROISM)
BERSERK = (TVAL_POTION, 33)    # sv-potion-types.h SV_POTION_BESERK_STRENGTH
BANISHMENT = 30                # realm_spells SPELLS: 怪物追放 (realm-sorcery.cpp:428-438)
RESIST_CURSE = "resist_curse"  # the design's 11: Berserk against the Serpent only with it
OBERON_RACE, SERPENT_RACE = 860, 862
# mspell-lite.cpp:143: BR_DISI through walls while cdis < get_max_range() / 2.
DISINTEGRATE_REACH = MONSTER_SPELL_MAX_RANGE // 2
# Coordinator 2026-12-05: the scroll's and staff's worst radius 17 (13 + randint0(5)) + 2.
DESTRUCTION_CLEARANCE = 17 + 2
# The design's abort: 1.5 times the planned *Healing* used while the target keeps half its HP.
OVERSPENT_SHARE = (3, 2)
# The wait in a covered cell before the bound's answer (reshape, detect, teleport): about 120
# hasted player turns.  Oberon regenerates about 218 HP and the Serpent about 600 per 100 game
# turns (design 1); a wait is the price of the owner's cover rule, so it is short.
COVER_WAIT_GAME_TURNS = 300
# The searches' sizes: the covered walk (cells expanded) and the covered cells a wait may move to.
APPROACH_SEARCH_CELLS = 2500
COVER_SEARCH_STEPS = 12
AMBUSH_CANDIDATES = 8
TARGET_WALK_CELLS = 4000
DIRECTIONS = device.DIRECTIONS
# Coordinator 2026-12-05 (the Serpent's BITE LOSE_ALL, MonraceDefinitions id 862; n1-a sustains
# CON and INT only): in the fight STR or DEX drained by this many points of the sheet (top - use,
# 18/120 -> 18/100 is 20), or by any amount once the blows per round fell, is restored; after an
# escape STR, DEX and CON are restored whatever the amount.  WIS and CHR are left in the fight.
RESTORE_FIGHT_POINTS = 20
FIGHT_RESTORE_STATS = ("str", "dex")
RECOVER_RESTORE_STATS = ("str", "dex", "con")


class _Source(NamedTuple):
    """A projection's origin where no monster stands now (the target's last-seen cell, a cell of
    its walk): line_of_fire ``cell_exposed`` reads an awake monster out of view."""
    position: Position
    index: int = -1
    asleep: bool = False


@dataclass
class Melee:
    """The melee battle's floor memory, kept in angband_finale_battle ``Battle.melee``."""
    engaged: bool = False            # the fight started: the target hurt or adjacent
    star_seen: int | None = None
    life_seen: int | None = None
    star_used: int = 0
    life_used: int = 0
    target_half: bool = True         # the target's last shown health at half or more
    wait_since: int | None = None    # the game turn the covered wait began
    escapes: int = 0
    escape: str | None = None        # why the last teleport (record only)
    bound: str | None = None         # the last wait bound's answer (record only)
    blows_full: int = 0              # the most blows per round seen with STR and DEX undrained


def applies(policy, snapshot) -> bool:
    """The melee style's battle owns the board (angband_finale_battle ``applies`` and the style)."""
    return (finale_style.finale_style(snapshot) == finale_style.MELEE
            and device.applies(policy, snapshot))


def planned_step(policy, snapshot) -> bool:
    """The melee battle decided this board's step or blow (policy ``_low_hp_walk_gate`` lets it
    stand: the battle answers its own survival, *Healing* below 800 and the teleports, as the
    plan-above-survival layer's plans do, dungeon_ladder)."""
    reason = policy.last_reason or ""
    return reason.startswith(BATTLE_REASONS) and applies(policy, snapshot)


def memory(held) -> Melee:
    melee = getattr(held, "melee", None)
    if melee is None:
        melee = held.melee = Melee()
    return melee


def ready_for_serpent(snapshot) -> bool:
    """The Serpent's turn (the readiness column): Oberon's quest done (melee_finale
    ``next_target``).  The supplies of the Serpent's column are the town's (stage S3): no descent
    to 100F before they are owned."""
    from hengbot import melee_finale
    return melee_finale.next_target(snapshot) == table.SERPENT


# -- the abort lines --------------------------------------------------------------------------

def _carried_count(snapshot, kind) -> int:
    return sum(item.count for item in snapshot.inventory
               if (item.tval, item.sval) == kind and getattr(item, "aware", True))


def _planned_star_healing(snapshot) -> int:
    target = table.SERPENT if snapshot.dungeon_level == 100 else table.OBERON
    return dict((name, counts) for name, _kind, counts in table.SUPPLIES)["star_healing"][target]


def _note_supplies(snapshot, melee: Melee, target) -> None:
    """The floor's *Healing* and Life used (the pack's count falling) and the target's health."""
    for name, kind in (("star", STAR_HEALING), ("life", LIFE)):
        now = _carried_count(snapshot, kind)
        seen = getattr(melee, f"{name}_seen")
        if seen is not None and now < seen:
            setattr(melee, f"{name}_used", getattr(melee, f"{name}_used") + seen - now)
        setattr(melee, f"{name}_seen", now)
    if target is not None and target.max_hp > 0:
        melee.target_half = target.hp * 2 >= target.max_hp


def abort_cases(policy, snapshot) -> tuple:
    """The design's 7 abort lines that hold (the supervisor's rules): no *Healing* carried, a
    Potion of Life used, more than 1.5 times the planned *Healing* used while the target keeps
    half its HP.  Empty off the melee battle."""
    if not applies(policy, snapshot):
        return ()
    held = getattr(policy, device.MEMORY, None)
    melee = getattr(held, "melee", None) if held is not None else None
    cases = []
    if _carried_count(snapshot, STAR_HEALING) <= 0:
        cases.append("star-healing-out")
    if melee is not None and melee.life_used >= 1:
        cases.append("life-used")
    if (melee is not None and melee.target_half and melee.star_used * OVERSPENT_SHARE[1]
            > _planned_star_healing(snapshot) * OVERSPENT_SHARE[0]):
        cases.append("star-healing-overspent")
    return tuple(cases)


def abort_due(policy, snapshot) -> bool:
    return bool(abort_cases(policy, snapshot))


# -- the cover -----------------------------------------------------------------------------

def _exposed_to(policy, snapshot, source, cell: Position) -> bool:
    """``source`` (the target, or a stand-in where it was) has a line of fire to ``cell``."""
    from hengbot import line_of_fire
    if policy._monster_cast_distance(source.position, cell) > MONSTER_SPELL_MAX_RANGE:
        return False
    return line_of_fire.cell_exposed(policy, snapshot, source, cell)


def _projection_grid(policy, snapshot, cell: Position) -> bool:
    """A grid a spell may be aimed at beside the player (adjacent_grid_check reads PROJECTION
    terrain only, mspell-lite.cpp:64): an unknown grid counts (the cautious reading)."""
    if not (0 < cell.y < snapshot.height - 1 and 0 < cell.x < snapshot.width - 1):
        return False
    return not policy._may_block_projection(snapshot, cell)


def covered(policy, snapshot, source, cell: Position) -> bool:
    """「壁を挟んで」: no line of fire from ``source`` to ``cell`` nor to a PROJECTION grid next to
    it (no direct spell, no ball, breath or summon aimed beside it), and none from a strong
    non-target (angband_finale_battle ``_exposed``: the device's 「射線を通さないように近づく」)."""
    from hengbot.item_reservation import decision_memo
    memo = decision_memo(policy, "melee_finale_battle.covered", snapshot,
                         (source.position.y, source.position.x), dict)
    if cell in memo:
        return memo[cell]
    result = True
    if game_distance(cell, source.position) <= MONSTER_SPELL_MAX_RANGE + 2:
        result = not _exposed_to(policy, snapshot, source, cell) and not any(
            _projection_grid(policy, snapshot, near) and _exposed_to(policy, snapshot, source, near)
            for near in (Position(cell.y + dy, cell.x + dx) for dy, dx in DIRECTIONS))
    if result and device.shunned(policy, snapshot):
        result = not device._exposed(policy, snapshot, cell)
    memo[cell] = result
    return result


def _source(snapshot, target, held):
    if target is not None:
        return target
    if held.last_seen is not None:
        return _Source(Position(*held.last_seen))
    return None


def _serpent(snapshot) -> bool:
    return angband_finale.target_race(snapshot) == SERPENT_RACE


def _adjacent(snapshot, position: Position) -> bool:
    here = snapshot.player.position
    return here != position and max(abs(here.y - position.y), abs(here.x - position.x)) <= 1


def approach_step(policy, snapshot, source) -> Position | None:
    """The first step of the shortest walk to a cell next to ``source`` whose every cell before
    the last is covered (the owner's 2026-12-05 「寄り直す間はうまく壁を挟んで」); None when none."""
    start = snapshot.player.position
    goal = source.position
    veto = device._battle_veto(policy, snapshot)
    parent = {start: None}
    queue = deque([start])
    while queue and len(parent) < APPROACH_SEARCH_CELLS:
        position = queue.popleft()
        for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
            if neighbour in parent or neighbour in veto or neighbour == goal:
                continue
            last = max(abs(neighbour.y - goal.y), abs(neighbour.x - goal.x)) <= 1
            if not last and not covered(policy, snapshot, source, neighbour):
                continue
            parent[neighbour] = position
            if last:
                while parent[neighbour] != start:
                    neighbour = parent[neighbour]
                return neighbour
            queue.append(neighbour)
    return None


def _target_walk(policy, snapshot, source) -> dict:
    """The target's walk toward the player: parents from ``source`` over the grids it moves
    through (the Serpent's KILL_WALL: every grid but a permanent one; Oberon: the passable grids
    and the doors; a grid the board does not show: passable).  monster-move.cpp."""
    from hengbot.item_reservation import decision_memo

    def compute():
        race = policy._monrace_knowledge.get(angband_finale.target_race(snapshot))
        digs = "KILL_WALL" in getattr(race, "flags", ()) or "PASS_WALL" in getattr(race, "flags", ())
        parent = {source.position: None}
        queue = deque([source.position])
        while queue and len(parent) < TARGET_WALK_CELLS:
            position = queue.popleft()
            for dy, dx in DIRECTIONS:
                cell = Position(position.y + dy, position.x + dx)
                if cell in parent or not (0 < cell.y < snapshot.height - 1
                                          and 0 < cell.x < snapshot.width - 1):
                    continue
                grid = snapshot.grids.get(cell)
                if grid is not None and grid.known:
                    if getattr(grid, "permanent", False):
                        continue
                    if not digs and not (grid.passable or getattr(grid, "is_door", False)):
                        continue
                parent[cell] = position
                queue.append(cell)
        return parent
    return decision_memo(policy, "melee_finale_battle.target_walk", snapshot,
                         (source.position.y, source.position.x), compute)


def ambush_gap(policy, snapshot, source, cell: Position) -> int:
    """How far the target is from ``cell`` when its walk toward it first reaches a grid with a
    line of fire to ``cell`` or a PROJECTION grid beside it: 1 is the owner's ambush at a corner
    (the first grid it sees the player from is beside the player).  A cell its walk does not
    reach reads the largest gap."""
    walk = _target_walk(policy, snapshot, source)
    if cell not in walk:
        return MONSTER_SPELL_MAX_RANGE + 1
    path = []
    step = cell
    while step is not None:
        path.append(step)
        step = walk[step]
    near = [cell] + [Position(cell.y + dy, cell.x + dx) for dy, dx in DIRECTIONS
                     if _projection_grid(policy, snapshot, Position(cell.y + dy, cell.x + dx))]
    for position in reversed(path[1:]):
        stand_in = _Source(position)
        if any(_exposed_to(policy, snapshot, stand_in, each) for each in near):
            return game_distance(position, cell)
    return 1


def cover_choice(policy, snapshot, source) -> tuple[Position, Position | None] | None:
    """(the covered cell to wait or heal on, the first step to it or None when it is here): the
    covered cells reached within ``COVER_SEARCH_STEPS`` (by covered steps from a covered cell,
    by any steps from an exposed one), ranked by the Serpent's
    disintegration reach (``DISINTEGRATE_REACH`` or more first), the ambush gap (nearest the
    player's ``AMBUSH_CANDIDATES``), then the steps.  None when no covered cell is reached."""
    start = snapshot.player.position
    veto = device._battle_veto(policy, snapshot)
    # From a covered cell the walk keeps to covered cells; from an exposed one (a teleport's
    # landing, the target come round) the shortest way out crosses what it must.
    anywhere = not covered(policy, snapshot, source, start)
    steps = {start: 0}
    first = {start: None}
    queue = deque([start])
    while queue:
        position = queue.popleft()
        if steps[position] >= COVER_SEARCH_STEPS:
            continue
        for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
            if (neighbour in steps or neighbour in veto
                    or not (anywhere or covered(policy, snapshot, source, neighbour))):
                continue
            steps[neighbour] = steps[position] + 1
            first[neighbour] = neighbour if position == start else first[position]
            queue.append(neighbour)
    cells = [cell for cell in steps if covered(policy, snapshot, source, cell)]
    if not cells:
        return None
    serpent = _serpent(snapshot)

    def reach(cell) -> int:
        return int(serpent and game_distance(cell, source.position) < DISINTEGRATE_REACH)
    nearest = sorted(cells, key=lambda cell: (reach(cell), steps[cell], cell.y, cell.x))
    gaps = {cell: ambush_gap(policy, snapshot, source, cell)
            for cell in nearest[:AMBUSH_CANDIDATES]}
    best = min(nearest, key=lambda cell: (reach(cell), gaps.get(cell, MONSTER_SPELL_MAX_RANGE + 2),
                                          steps[cell], cell.y, cell.x))
    return best, first[best]


# -- the items -----------------------------------------------------------------------------

def _quaff(policy, snapshot, kind, reason) -> str | None:
    return device._quaff(policy, snapshot, kind, reason)


def _hero(snapshot) -> bool:
    from hengbot import heroism_potion
    return heroism_potion.hero_active(snapshot)


def _berserk_wanted(snapshot) -> bool:
    """The design's 11: never against Oberon (DISPEL); against the Serpent with resist curse."""
    from hengbot.ability_sources import has_ability
    player = snapshot.player
    return (_serpent(snapshot) and has_ability(player, RESIST_CURSE)
            and "berserk" not in (player.status_bar or ()))


def _buff_key(policy, snapshot) -> str | None:
    """Speed (the fight's total ``table.FIGHT_SPEED``: a Potion of Speed adds +10 once, so a
    hasted character short of it has no more to take), Berserk where wanted, Heroism (fear)."""
    from hengbot import haste_read, speed_dose
    if not haste_read.hasted(policy, snapshot):
        dose = speed_dose.key(policy, snapshot, HASTE_REASON)
        if dose is not None:
            return dose
    if _berserk_wanted(snapshot):
        drink = _quaff(policy, snapshot, BERSERK, BERSERK_REASON)
        if drink is not None:
            return drink
    if not _hero(snapshot):
        return _quaff(policy, snapshot, HEROISM, HERO_REASON)
    return None


def _blows(player) -> int:
    return int(player.main_hand_blows or 0) + int(player.sub_hand_blows or 0)


def _note_blows(snapshot, melee: Melee) -> None:
    player = snapshot.player
    if not set(FIGHT_RESTORE_STATS) & set(player.drained_stats):
        melee.blows_full = max(melee.blows_full, _blows(player))


def drain_points(player, stat: str) -> int:
    """How far ``stat`` is drained on the sheet (top - use); a drained stat with no top read
    (an emitter before protocol 3) counts as ``RESTORE_FIGHT_POINTS``."""
    if stat not in player.drained_stats:
        return 0
    index = STAT_NAMES.index(stat)
    if len(player.stat_top) == len(STAT_NAMES) and len(player.stat_use) == len(STAT_NAMES):
        return max(0, int(player.stat_top[index]) - int(player.stat_use[index]))
    return RESTORE_FIGHT_POINTS


def restore_due(snapshot, melee: Melee) -> tuple:
    """The fight's drained STR/DEX to restore now (coordinator 2026-12-05)."""
    player = snapshot.player
    fewer_blows = melee.blows_full > 0 and _blows(player) < melee.blows_full
    return tuple(stat for stat in FIGHT_RESTORE_STATS
                 if (points := drain_points(player, stat)) >= RESTORE_FIGHT_POINTS
                 or (points > 0 and fewer_blows))


def _restore_key(policy, snapshot, stats) -> str | None:
    """A Mushroom of Restoring (every stat, angband_finale ``RESTORING``); none: the Restore
    potion of the first drained stat carried."""
    from hengbot.item_reservation import reserved_item_command
    if not stats:
        return None
    mushroom = next((item for item in snapshot.inventory
                     if (item.tval, item.sval) == angband_finale.RESTORING
                     and item.aware and item.count > 0), None)
    if mushroom is not None:
        key = reserved_item_command(policy, snapshot, "eat", mushroom)
        if key is not None:
            policy.last_reason = RESTORE_REASON
            return key
    for stat in stats:
        drink = _quaff(policy, snapshot, (TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT[stat]),
                       RESTORE_REASON)
        if drink is not None:
            return drink
    return None


def _teleport(policy, snapshot, held, melee: Melee, why: str) -> str | None:
    """The device's Teleportation (a scroll; ``teleports_out`` recalls once none is left), the
    floor's state set for the recovery."""
    away = device._teleport(policy, snapshot)
    if away is None:
        return None
    held.phase, held.stand = device.RECOVER, None
    held.hit_below = False
    held.refused.clear()
    held.detect_due = True
    held.trail_goal = None
    device._end_stalemate(held)
    melee.escapes += 1
    melee.escape = why
    melee.wait_since = None
    return away


def _banishment_holds(policy, snapshot) -> bool:
    """The supervisor's three conditions (2026-12-05): every summoned monster in view known to
    lack RES_TELE (the monster knowledge's flags), none merely sensed (shown by detection or
    telepathy only), the cast at the reliability line (realm_spells ``castable`` at
    RELIABLE_MIN_SUCCESS, the existing answer for the spells)."""
    from hengbot import realm_spells
    race = angband_finale.target_race(snapshot)
    seen = {monster.index for monster in snapshot.visible_monsters}
    others = device.others(snapshot)
    if not others or any(monster.index not in seen for monster in others):
        return False
    for monster in others:
        knowledge = policy._monrace_knowledge.get(monster.race_id)
        if knowledge is None or monster.race_id == race or "RES_TELE" in knowledge.flags:
            return False
    return realm_spells.castable(policy, snapshot, BANISHMENT, realm_spells.RELIABLE_MIN_SUCCESS)


def _summon_key(policy, snapshot, held, melee: Melee) -> str | None:
    """The owner's 2026-12-05 answer: a summon -> Teleportation whatever the HP; Banishment in its
    place only under ``_banishment_holds``."""
    if not held.summoned:
        return None
    if _banishment_holds(policy, snapshot):
        from hengbot import realm_spells
        policy.last_reason = BANISH_REASON
        return realm_spells.cast_key(snapshot, BANISHMENT)
    return _teleport(policy, snapshot, held, melee, "summon")


def _cure_key(policy, snapshot, held, melee: Melee) -> str | None:
    player = snapshot.player
    if not (player.blind or player.confused):
        return None
    for kind in (CURE_CRITICAL, HEALING, STAR_HEALING):
        drink = _quaff(policy, snapshot, kind, CURE_REASON)
        if drink is not None:
            return drink
    return _teleport(policy, snapshot, held, melee, "blind-or-confused")


def _low_hp_key(policy, snapshot, held, melee: Melee) -> str | None:
    """*Healing* below 800; none carried: the teleport, else (no read possible) a Life."""
    if snapshot.player.hp >= table.STAR_HEAL_BELOW:
        return None
    drink = _quaff(policy, snapshot, STAR_HEALING, STAR_HEAL_REASON)
    if drink is not None:
        return drink
    away = _teleport(policy, snapshot, held, melee, "star-healing-out")
    if away is not None:
        return away
    return _quaff(policy, snapshot, LIFE, LIFE_REASON)


def _destruction_clear(snapshot, target) -> bool:
    """The coordinator's 2026-12-05 gate: the target shown on this board and farther than the
    worst radius + 2 (a QUESTOR in the circle is healed to full and teleported)."""
    return (target is not None
            and game_distance(snapshot.player.position, target.position) > DESTRUCTION_CLEARANCE)


def _clear_key(policy, snapshot, target) -> str | None:
    """「対象以外のあらゆるモンスターを破壊で排除する」 after an escape: the others within the sure
    radius, the target shown beyond the clearance."""
    from hengbot import destruction_use
    if not _destruction_clear(snapshot, target):
        return None
    near = device._within(snapshot, device.others(snapshot), destruction_use.GUARANTEED_RADIUS)
    return device._destroy(policy, snapshot, near, CLEAR_SUFFIX) if near else None


def _recover_key(policy, snapshot, held, target) -> str | None:
    """After a teleport (owner 2026-11-26 「満タンにしてから行動するべき」, 2026-11-21 no rest): the
    walk to a covered cell; there, the others destroyed while the target is shown beyond the
    clearance (``_clear_key``), and once no awake monster has a line of fire to the cell, the
    Potions of Healing (else Cure Critical Wounds) to the full HP and the drained STR, DEX and
    CON restored (coordinator 2026-12-05); then the battle goes on.  Exposed with no cover in
    reach, the battle's walk and wait answer below."""
    here = snapshot.player.position
    source = _source(snapshot, target, held)
    if source is not None:
        choice = cover_choice(policy, snapshot, source)
        if choice is not None and choice[1] is not None:
            policy.last_reason = COVER_STEP_REASON
            return policy._step_toward(snapshot, choice[1])
    cleared = _clear_key(policy, snapshot, target)
    if cleared is not None:
        return cleared
    if source is not None and not covered(policy, snapshot, source, here):
        return None
    if any(monster.hostile and not monster.asleep and _exposed_to(policy, snapshot, monster, here)
           for monster in device.others(snapshot)):
        return None
    player = snapshot.player
    if player.hp < player.max_hp:
        for kind in (HEALING, CURE_CRITICAL):
            drink = _quaff(policy, snapshot, kind, HEAL_REASON)
            if drink is not None:
                return drink
    drained = tuple(stat for stat in RECOVER_RESTORE_STATS if stat in player.drained_stats)
    restored = _restore_key(policy, snapshot, drained)
    if restored is not None:
        return restored
    held.phase = device.BATTLE
    held.stand = None
    return None


def _bound_key(policy, snapshot, held, melee: Melee, target) -> str | None:
    """The covered wait ran ``COVER_WAIT_GAME_TURNS``: *Destruction* to reshape the ground (the
    target shown beyond the clearance), else the detection (the target shown nowhere), else a
    teleport to other ground.  Each spends a finite supply, and the teleports' end is the recall
    (``teleports_out``): the wait never repeats without end."""
    melee.wait_since = None
    if _destruction_clear(snapshot, target):
        here = snapshot.player.position
        used = device._destroy(policy, snapshot, [here], RESHAPE_SUFFIX)
        if used is not None:
            melee.bound = "reshape"
            return used
    if target is None:
        held.detect_due = True
        detected = device._detect_key(policy, snapshot, held)
        if detected is not None:
            melee.bound = "detect"
            return detected
    melee.bound = "teleport"
    return _teleport(policy, snapshot, held, melee, "cover-wait-bound")


def _cover_key(policy, snapshot, held, melee: Melee, target, source) -> str | None:
    """No covered walk reaches the target: the best covered cell (``cover_choice``), the wait
    there (never a rest or a search) up to ``COVER_WAIT_GAME_TURNS``, then ``_bound_key``."""
    from hengbot.policy_constants import WAIT_KEY
    choice = cover_choice(policy, snapshot, source)
    if choice is not None and choice[1] is not None:
        melee.wait_since = None
        policy.last_reason = COVER_STEP_REASON
        return policy._step_toward(snapshot, choice[1])
    if melee.wait_since is None:
        melee.wait_since = snapshot.turn
    if snapshot.turn - melee.wait_since >= COVER_WAIT_GAME_TURNS:
        bound = _bound_key(policy, snapshot, held, melee, target)
        if bound is not None:
            return bound
    policy.last_reason = COVER_WAIT_REASON
    return WAIT_KEY


def _approach_key(policy, snapshot, held, melee: Melee, target, source) -> str:
    step = approach_step(policy, snapshot, source)
    if step is not None:
        here = snapshot.player.position
        if (target is not None and _adjacent_after(step, target.position)
                and covered(policy, snapshot, source, here)):
            buff = _buff_key(policy, snapshot)
            if buff is not None:
                return buff
        melee.wait_since = None
        policy.last_reason = APPROACH_REASON
        return policy._step_toward(snapshot, step)
    return _cover_key(policy, snapshot, held, melee, target, source)


def _adjacent_after(step: Position, position: Position) -> bool:
    return max(abs(step.y - position.y), abs(step.x - position.x)) <= 1


def key(policy, snapshot, held) -> str | None:
    """The melee battle's answer on a board angband_finale_battle ``key`` hands over (its
    ``_observe`` made)."""
    melee = memory(held)
    target = device.target_monster(snapshot)
    _note_supplies(snapshot, melee, target)
    _note_blows(snapshot, melee)
    if target is not None and (_adjacent(snapshot, target.position) or target.hp < target.max_hp):
        melee.engaged = True
    if melee.engaged and held.phase == device.SWEEP:
        held.phase = device.BATTLE    # the sweep may take the target in only before the fight
    low = _low_hp_key(policy, snapshot, held, melee)
    if low is not None:
        return low
    if device.recall_permitted(policy, snapshot):
        recall = device._recall(policy, snapshot)
        if recall is not None:
            held.recall_why = device._recall_record(policy, snapshot)
            return recall
    cured = _cure_key(policy, snapshot, held, melee)
    if cured is not None:
        return cured
    summoned = _summon_key(policy, snapshot, held, melee)
    if summoned is not None:
        return summoned
    # HP 800+ here (``_low_hp_key`` drank *Healing* first below it).
    restored = _restore_key(policy, snapshot, restore_due(snapshot, melee))
    if restored is not None:
        return restored
    eaten = device._eat_key(policy, snapshot)
    if eaten is not None:
        return eaten
    from hengbot import finale_recharge_food
    recharge = finale_recharge_food.key(policy, snapshot)
    if recharge is not None:
        return recharge
    if held.phase == device.SWEEP:
        swept = device._sweep_key(policy, snapshot, held)
        if swept is not None:
            return swept
    if held.phase == device.RECOVER:
        recovered = _recover_key(policy, snapshot, held, target)
        if recovered is not None:
            return recovered
    if held.detect_due and target is None and held.phase != device.SWEEP:
        detected = device._detect_key(policy, snapshot, held)
        if detected is not None:
            return detected
    mapped = device._map_key(policy, snapshot)
    if mapped is not None:
        return mapped
    if target is not None and _adjacent(snapshot, target.position):
        from hengbot import combat_answer
        melee.wait_since = None
        buff = _buff_key(policy, snapshot)
        if buff is not None:
            return buff
        return combat_answer.strike_key(policy, snapshot, target, STRIKE_REASON)
    source = _source(snapshot, target, held)
    if source is not None:
        return _approach_key(policy, snapshot, held, melee, target, source)
    searched = device._lost_key(policy, snapshot)
    if searched is not None:
        return searched
    return device._wait_key(policy, snapshot, held)
