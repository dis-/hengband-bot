"""A KILL_ALL quest whose plan has ended with the quest not won: detect, patrol, fight.

Owner 2026-11-13 (n1-b life-378, Quest 25): 「全滅クエストで作戦を完了しても終了しない場合、周回して
敵を探す。感知を持っていれば感知して敵を探す。」  Every fixed KILL_ALL quest (QuestKindType
KILL_ALL, type 6: lib/edit/quests 1, 2, 10-13, 16, 19-23, 25, 27, 29-34) is won only when every
monster on the floor is dead (quest.cpp check_quest_completion).  When the approved plan of such a
floor has ended -- no step left (``_quest_execute_key`` answered None, the navigator's
``quest:blocked:execute``) and no phase of it still running (``_plan_running``) -- this rung takes
over:

 1. a hostile known (seen, detected, or by telepathy, ESP shows it as detected): beside the player
    the blow, else a shot at one in view (quest_plan_base._shot, as the plans shoot).  On an
    approved quest floor the navigator's answer ends the ladder (dungeon_ladder's
    plan-approved-quest layer), so no ordinary combat rung fights for this rung; else the walk to
    the cell a hostile was last seen or detected at (``_remember``: a detection shows it for one
    board only, so the cells of the hostiles on the board and the ones remembered are one list, the
    nearest walked to first: ``_hunt_remembered``), forgotten when reached empty, the detection then
    asked again.  A target whose walk comes back onto its own trail ``ROUNDS`` times is written off
    for the floor (``_walked_back``).  A walk the remembered map does not carry passes the cells
    it does not know inside the known walls (``_toward_unmapped``: a room behind a door never
    opened);
 2. a monster detection the character holds, once per round (asked again after a cast that failed,
    and after one whose prompt the menu walk closed, the list showing it charging or empty):
    the absorbed Rod of Detection, then the absorbed Staff of Detect Evil, then a carried rod or
    staff of them (detection.cpp detect_all shows every monster, Detect Evil only the evil); a
    rod list remembered charging from an earlier time is read again first (``_rod_read_key``);
 3. else the round: the nearest remembered floor cell no stand of this round looked at
    (``_looked_at``: in the player's sight, lit, within ``COVER``), walked to -- so every room is
    looked into and every closed door opened; then the ground no walk reaches, its wall
    melted (``_sealed_ground_key``); the round over, the next one starts with a new detection, up to
    ``ROUNDS`` rounds, then the named stop ``STOP_REASON``.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from hengbot import combat_answer, line_of_fire, me_absorbed_substitutes, me_capability
from hengbot.item_reservation import reserved_item_command
from hengbot.magic_eater_devices import power_command_refused
from hengbot.model import (
    Position, SV_ROD_DETECTION, SV_STAFF_DETECT_EVIL, TVAL_ROD, TVAL_STAFF, game_distance)
from hengbot.policy_constants import NEIGHBOR_OFFSETS
from hengbot.quest_knowledge import QUEST_TYPE_KILL_ALL

REASON = "quest-patrol"   # no word of the breeder window's attack guess (reasons)
WALK_REASON = f"{REASON}:walk"
HUNT_REASON = f"{REASON}:hunt"
MELEE_REASON = "quest-strategy:melee"   # the quest plans' blow
DETECT_REASON = f"{REASON}:detect"
MELT_REASON = f"{REASON}:melt-sealed"
# The absorbed detection's owner: me_device_attacks_input answers its kind question and power prompt
# from the game's list, and closes the prompt with ESC when the list shows the power charging or
# empty (me_absorbed_substitutes.cast).
ABSORBED_DETECT_REASON = DETECT_REASON + me_absorbed_substitutes.CAST_SUFFIX
POWERED_DETECT_REASON = f"{DETECT_REASON}:powerful"   # the rod through Powerful Activation
STOP_REASON = "quest:blocked:quest-patrol-rounds"
COVER = 4        # how far a stand of the round looks, at most (``_looked_at``)
ROUNDS = 5       # rounds before the named stop
FAILED_LINES = ("うまく唱えられなかった", "うまく使えなかった", "failed to use", "You failed")
SENSED_LINES = ("の存在を感じとった", "sense the presence")


@dataclass
class Patrol:
    floor: tuple
    round: int = 0
    # the cells the stands of this round looked at (``_looked_at``)
    looked: set = field(default_factory=set)
    detected_round: int = -1
    detect_turn: int | None = None
    # monster index -> the cell a hostile was last seen or detected at (``_remember``)
    targets: dict = field(default_factory=dict)
    # the round whose detection read the rod list again (``_rod_read_key``)
    rod_read_round: int = -1
    # The hunt's walk (``_hunt_remembered``): the target index this board walks to (None when it
    # walks to none), the cell the player stood on the previous board, each target's race
    # (``_remember``), its trail (``Trail``), and the targets written off for the floor (index ->
    # race, ``_walked_back``).
    hunting: int | None = None
    last_cell: tuple | None = None
    races: dict = field(default_factory=dict)
    trails: dict = field(default_factory=dict)
    written_off: dict = field(default_factory=dict)


@dataclass
class Trail:
    """The cells the hunt stood on while walking to one target's cell ``cell`` on the remembered map
    of ``known`` cells, and the boards it came back onto one of them (``returns``)."""
    cell: tuple
    known: int
    stood: set = field(default_factory=set)
    returns: int = 0


def _patrol_fields(patrol: Patrol) -> Patrol:
    """A patrol restored from a checkpoint older than the hunt's memory, or than the round's looks,
    gets them empty."""
    for name, default in (("hunting", None), ("last_cell", None), ("races", {}), ("trails", {}),
                          ("written_off", {}), ("looked", set())):
        if not hasattr(patrol, name):
            setattr(patrol, name, default)
    return patrol


def applies(policy, snapshot) -> bool:
    quest = snapshot.quests.get(snapshot.floor_key[2]) if snapshot.floor_key[2] else None
    if quest is None or quest.status == 2:
        return False
    info = policy._quest_knowledge.get(quest.id)
    kind = info.type if info is not None else quest.type
    return kind == QUEST_TYPE_KILL_ALL


def _memory(policy, snapshot) -> Patrol:
    patrol = getattr(policy, "_kill_all_patrol", None)
    if patrol is None or patrol.floor != tuple(snapshot.floor_key):
        patrol = Patrol(tuple(snapshot.floor_key))
        policy._kill_all_patrol = patrol
    return _patrol_fields(patrol)


def _plan_running(policy, snapshot) -> bool:
    """A plan of this floor with a phase still running owns every move of it: its own step, else
    none, never this patrol's (the patrol is the owner's 「作戦を完了しても終了しない場合」).

    n1-b life-382 (2026-11-13 05:38-05:39, Quest 25): the tome phase answered one board ('8' from
    [7,6], '4' from [4,8]) and nothing on the next, this rung walked that one back ('2' from [6,6],
    '6' from [4,7]), and the two alternated until the loop guard stopped the bot twice.  Q25 asks
    this rung itself once its last phase ended (quest25_battle._after_the_phases)."""
    from hengbot import quest25_battle   # the plan imports this module

    return quest25_battle.phases_left(policy, snapshot)


def key(policy, snapshot) -> str | None:
    """The rung's key on a KILL_ALL floor whose plan has ended; None elsewhere."""
    if not applies(policy, snapshot) or _plan_running(policy, snapshot):
        return None
    patrol = _memory(policy, snapshot)
    _settle_detection(patrol, snapshot)
    here = snapshot.player.position
    patrol.looked |= _looked_at(snapshot)
    hostiles = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
                if monster.hostile]
    _remember(patrol, snapshot, hostiles)
    walked_from, patrol.last_cell = patrol.last_cell, (here.y, here.x)
    patrol.hunting = None
    if hostiles and (struck := _hunt(policy, snapshot, hostiles)) is not None:
        return struck
    # One no walk reaches is passed for the others remembered, the detection and the round (a None
    # here once ended the room sweep by name; it gives the quest up since 2026-12-01, quest_sweep_end);
    # it is asked again on every board that shows it.
    if patrol.targets:
        hunted = _hunt_remembered(policy, snapshot, patrol, walked_from)
        if hunted is not None:
            return hunted
    if patrol.detected_round < patrol.round and (read := _rod_read_key(policy, snapshot, patrol)) is not None:
        return read
    if patrol.detected_round < patrol.round and (detect := _detect_key(policy, snapshot)) is not None:
        patrol.detected_round, patrol.detect_turn = patrol.round, snapshot.turn
        return detect
    step = _toward(policy, snapshot, lambda cell: cell not in patrol.looked)
    if step is not None:
        policy.last_reason = WALK_REASON
        return policy._step_toward(snapshot, step)
    if (opened := _sealed_ground_key(policy, snapshot, patrol)) is not None:
        return opened
    if patrol.round + 1 >= ROUNDS:
        policy.last_reason = STOP_REASON
        return "5"
    patrol.round += 1
    patrol.looked = set()
    policy.last_reason = WALK_REASON
    return "5"


def _looked_at(snapshot) -> set:
    """The cells a monster would be seen on from the player's cell: within ``COVER``, in the
    player's sight (line_of_fire ``known_sight``: a wall or a closed door ends it), in the player's light or drawn lit
    beyond it (quest_room_light ``drawn_lit``); blind, the player's own cell only.  A closed door is
    looked at once it is open: what stands behind it is not seen before.

    n1-d life-034 (2027-01-01 08:22, Quest 25, every phase over, no absorbed Rod of Detection): a
    Nexus quylthulg (480: NEVER_MOVE, INVISIBLE, EMPTY_MIND, not evil, so neither telepathy nor the
    five Detect Evil casts show it) blinked from [9,13] at turn 3813593 and was not seen again.  The
    round counted every cell within ``COVER`` steps as looked at, through walls and closed doors, so
    the rooms [11..13,4..8] and [11..13,10..12] were covered from the hall north of their closed
    doors [10,6] and [10,11], never opened, and the five rounds ended in ``STOP_REASON``."""
    from hengbot import quest_room_light   # its imports reach the navigator, which imports this module

    here = snapshot.player.position
    looked = {(here.y, here.x)}
    if snapshot.player.blind:
        return looked
    light = COVER if snapshot.light_radius is None else max(1, snapshot.light_radius)
    for dy in range(-COVER, COVER + 1):
        for dx in range(-COVER, COVER + 1):
            cell = Position(here.y + dy, here.x + dx)
            if ((game_distance(here, cell) <= light or quest_room_light.drawn_lit(snapshot, (cell.y, cell.x)))
                    and line_of_fire.known_sight(snapshot, here, cell)):
                looked.add((cell.y, cell.x))
    return looked


def _sealed_ground_key(policy, snapshot, patrol: Patrol) -> str | None:
    """The round's last step: known ground no walk reaches, not looked at, opened with Stone to Mud
    (the walk to the nearest stand beside a wall that melts and borders the ground, then the use:
    sealed_pocket ``melt_at_key``, the absorbed power first); once melted the round walks in.

    A teleporting monster lands there: inside a quest spells-teleport.cpp teleport_away does not read
    NO_TELEPORT_DEST, and Quest 25's pocket [7,4] [8,3] [8,4] (its granite [9,3] melts from [10,2])
    held a quylthulg twice (n1-c life-211, n1-b life-416).  Owner 2026-11-15 「溶かして撃つ」 for that
    pocket, 2026-11-25 「感知が届いた壁はサーチせず溶かして出る」.  Its 「無ければ帰還」 is for a
    monster a detection showed there; with none shown and no Stone to Mud the round just ends."""
    from hengbot import sealed_pocket   # its imports reach the navigator, which imports this module

    if not sealed_pocket.can_melt(policy, snapshot):
        return None
    sealed = _sealed_ground(policy, snapshot) - patrol.looked
    walls = {Position(y + dy, x + dx) for y, x in sealed for dy, dx in NEIGHBOR_OFFSETS}
    walls = {wall for wall in walls
             if (grid := snapshot.grid_at(wall)) is not None and grid.known and not grid.passable
             and sealed_pocket.melts(policy, grid) and not sealed_pocket.worn_out(policy, snapshot, wall)}
    if not walls:
        return None
    here = snapshot.player.position
    for wall in sorted(walls, key=lambda wall: (wall.y, wall.x)):
        if max(abs(wall.y - here.y), abs(wall.x - here.x)) == 1:
            melted = sealed_pocket.melt_at_key(policy, snapshot, wall, MELT_REASON, power_first=True)
            if melted is not None:
                return melted
    stands = {(wall.y + dy, wall.x + dx) for wall in walls for dy, dx in NEIGHBOR_OFFSETS}
    if (here.y, here.x) in stands:
        return None   # beside such a wall and no use answered (blind, confused, recalling)
    step = _toward(policy, snapshot, lambda cell: cell in stands)
    if step is None:
        return None
    policy.last_reason = WALK_REASON
    return policy._step_toward(snapshot, step)


def _sealed_ground(policy, snapshot) -> set:
    """The known passable cells walled off from the player: no way over open ground, doors not given
    up and rubble joins them to the player's cell.  Ground the walks only avoid (water, a cell an
    owner left) is joined, so it is not walled off."""
    def joins(grid) -> bool:
        return grid.crossable or grid.is_rubble or (
            grid.is_door and (grid.position.y, grid.position.x) not in policy._blocked_doors)

    known = {position: grid for position, grid in snapshot.grids.items() if grid.known}
    start = snapshot.player.position
    joined, queue = {start}, deque([start])
    while queue:
        cell = queue.popleft()
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbor = Position(cell.y + dy, cell.x + dx)
            grid = known.get(neighbor)
            if grid is not None and neighbor not in joined and joins(grid):
                joined.add(neighbor)
                queue.append(neighbor)
    return {(position.y, position.x) for position, grid in known.items()
            if grid.passable and position not in joined}


def _settle_detection(patrol: Patrol, snapshot) -> None:
    """The board after a cast: one that failed is asked again this round, and so is one the menu
    walk closed: the game's list on the board shows the power charging or empty and no game time
    passed (cmd-magiceat.cpp select_magic_eater returns nullopt on ESC and do_cmd_magic_eater
    resets the energy), so the next detection is chosen from that list."""
    if patrol.detect_turn is None:
        return
    if snapshot.turn == patrol.detect_turn:
        if getattr(snapshot, "magic_eater_power_list", None) is not None:
            patrol.detected_round = patrol.round - 1
            patrol.detect_turn = None
        return
    texts = [str(getattr(message, "text", message)) for message in snapshot.messages]
    if any(line in text for text in texts for line in FAILED_LINES) and not any(
            line in text for text in texts for line in SENSED_LINES):
        patrol.detected_round = patrol.round - 1
    patrol.detect_turn = None


def _remember(patrol: Patrol, snapshot, hostiles) -> None:
    """Keep the cell each hostile was last seen or detected at, and forget one whose cell the
    player reached without it showing there.

    A detection marks a monster for that board only (spells-detection.cpp detect_monsters_normal
    sets MFLAG2_MARK and SHOW; the next player turn clears them), so the board after the cast no
    longer lists one that neither the eye nor telepathy shows.  n1-b life-413 (2026-11-22 01:47,
    Quest 25, every phase over): the absorbed Rod of Detection showed the Nexus quylthulg left
    (MonraceDefinitions 480: NEVER_MOVE, INVISIBLE, EMPTY_MIND, BLINK) at [5,17] (turn 2585620),
    the patrol stepped once toward it, and from the next board on walked its round elsewhere; the
    other four rounds' detections were the Staff of Detect Evil (the quylthulg is not evil) and
    the named stop came at turn 2589517.  The owner's 「感知して敵を探す」 (2026-11-13) finds the
    enemy to kill it, so the found cell is walked to as the owner's 「起きた敵も最後の位置を覚える」
    (2026-11-09) keeps an awake enemy's last cell.  A cell reached empty (the quylthulg blinks
    when the player comes in view) is forgotten and the detection is asked again this round."""
    for monster in hostiles:
        if patrol.written_off.get(monster.index, -1) == monster.race_id:
            continue   # written off for the floor (``_walked_back``)
        patrol.targets[monster.index] = (monster.position.y, monster.position.x)
        patrol.races[monster.index] = monster.race_id
    known = {monster.index for monster in hostiles}
    here = snapshot.player.position
    lost = [index for index, (y, x) in patrol.targets.items()
            if index not in known and max(abs(y - here.y), abs(x - here.x)) <= 1]
    for index in lost:
        del patrol.targets[index]
        patrol.trails.pop(index, None)
    if lost:
        patrol.detected_round = min(patrol.detected_round, patrol.round - 1)


def _hunt_remembered(policy, snapshot, patrol: Patrol, walked_from=None) -> str | None:
    """The step toward the nearest known hostile's cell, on the board or remembered (``_remember``
    keeps both in one list); the target walked to is ``patrol.hunting``.  One no remembered walk
    reaches is forgotten; one whose walk keeps coming back onto its own trail is written off for the
    floor (``_walked_back``).

    n1-c life-232 (2026-12-07 23:30-23:42, Quest 33, Zombie Magic-Eater CL46, HP 924/924): the
    patrol remembered a hostile at [9,67] (the cell of its last shot, ``UCz@9,67``, not shown since)
    and saw two Ultimate Dungeon Cleaners (race 451, asleep, EMPTY_MIND: no telepathy) at [14,76]
    and [15,76] only from [8,60].  The walk took the hostiles on the board first: from [8,60] the
    remembered walk to the Cleaners ('7', north round the centre and along the corridor of row 14),
    from [7,59] (no Cleaner on the board) the walk to [9,67] ('3', back to [8,60]).  The pair
    alternated, the ping-pong guard's escalation read a Teleport scroll ('rl', livelock:teleport-
    explore), the walk came back by the same way to [8,60], three times, until the driver's
    navigation-exhausted stop (``loop-detected`` at turn 4428102).  In one list [9,67] is the
    nearest from both cells: the walk goes on east to it, reached empty it is forgotten, and the
    Cleaners are walked to."""
    here = snapshot.player.position
    order = sorted(patrol.targets.items(),
                   key=lambda item: max(abs(item[1][0] - here.y), abs(item[1][1] - here.x)))
    for index, (y, x) in order:
        step = _toward_beside(policy, snapshot, (y, x))
        if step is None:
            del patrol.targets[index]
            patrol.trails.pop(index, None)
            continue
        if _walked_back(policy, snapshot, patrol, index, walked_from):
            continue
        patrol.hunting = index
        policy.last_reason = HUNT_REASON
        return policy._step_toward(snapshot, step)
    return None


def _walked_back(policy, snapshot, patrol: Patrol, index: int, walked_from) -> bool:
    """Whether the walk to target ``index`` is written off for the floor: it came back onto a cell of
    its own trail ``ROUNDS`` times (the patrol's own bound: the rounds a floor is walked before the
    quest is given up) with the target's cell and the remembered map unchanged.

    The walk to a cell that does not move, on a map that learns nothing, is the shortest one and
    never stands on a cell twice; a step that comes back onto the trail is a walk that went round
    (two answers taking turns, a teleport's landing walked back the same way).  The trail's cells
    are started again, its returns kept, when the target's cell moves or the map learns a cell (a
    door opened, an unknown cell found a wall: the walk turns back for a reason), and a board that
    stands where the previous one stood (a door opened, a blow, a cast) is no step.  The written-off target is no walk's goal on
    this floor (``_remember`` passes it); the blow beside and the shot in view still take it
    (``_hunt``), and the patrol goes on to the others, the detection and the rounds, whose end gives
    the quest up (quest_sweep_end ``give_up_key``) -- supervisor 2026-12-07 (n1-c life-232)."""
    here = snapshot.player.position
    cell = patrol.targets[index]
    known = len(policy._remembered_known_t)
    trail = patrol.trails.get(index)
    if trail is None or trail.cell != cell or trail.known != known:
        returns = 0 if trail is None else trail.returns
        trail = patrol.trails[index] = Trail(cell, known, returns=returns)
    stood = (here.y, here.x)
    if stood in trail.stood and stood != walked_from:
        trail.returns += 1
    trail.stood.add(stood)
    if trail.returns < ROUNDS:
        return False
    patrol.written_off[index] = patrol.races.get(index, -1)
    del patrol.targets[index]
    del patrol.trails[index]
    return True


def _hunt(policy, snapshot, hostiles) -> str | None:
    """The blow beside, else the shot in view; the walk is ``_hunt_remembered``'s.

    n1-c life-208 (2026-11-15 04:48, Quest 25, every phase over): the Nexus quylthulg left
    (MonraceDefinitions 480: NEVER_MOVE, INVISIBLE, BLINK and TELE_AWAY 1_IN_1; the player sees
    invisible) was in view at 3, 2 and 6 grids and this rung only walked toward it; each time it
    teleported the player away, the five rounds ran out and ``STOP_REASON`` repeated until the
    loop guard stopped the bot (twice, then the escalation)."""
    here = snapshot.player.position
    beside = [monster for monster in hostiles if max(abs(monster.position.y - here.y),
                                                     abs(monster.position.x - here.x)) <= 1]
    if beside:
        answer = combat_answer.adjacent_attack(policy, snapshot, beside[:1], MELEE_REASON)
        if answer is not None and answer.key is not None:
            return answer.key
    from hengbot import quest_plan_base   # it imports the navigator, which imports this module

    in_view = sorted((monster for monster in snapshot.visible_monsters
                      if monster.hostile and monster not in beside),
                     key=lambda monster: here.distance_to(monster.position))
    for target in in_view:
        shot = quest_plan_base._shot(policy, snapshot, target)
        if shot is not None:
            return shot
    return None


def _toward_beside(policy, snapshot, target: tuple[int, int]) -> Position | None:
    """The first step of the walk to a cell beside ``target``: the remembered walk, else the walk
    through the floor's unmapped cells (``_toward_unmapped``).

    n1-b life-419 (2026-11-26 05:00-05:01, Quest 25, every phase over): the powered Rod of Detection
    showed the Nexus quylthulg left at [13,10], in the shadow demons' room no board had shown (its
    one door [10,11] closed, the room's cells not on the remembered map).  No remembered walk reached
    a cell beside it, so the patrol forgot it and walked its five rounds over the mapped floor, each
    round's detection showing it there again, until ``STOP_REASON``.  The owner's 「感知して敵を
    探す」 (2026-11-13) finds the enemy to kill it: the walk opens the door and enters the room."""
    def beside(cell):
        return max(abs(cell[0] - target[0]), abs(cell[1] - target[1])) <= 1

    step = _toward(policy, snapshot, beside)
    if step is None:
        step = _toward_unmapped(policy, snapshot, beside)
    return step


def _unmapped_inside(policy, snapshot) -> frozenset:
    """The cells the map does not know strictly inside the bounds of the known ones.

    A fixed quest's map is framed by permanent walls the game reports beyond the map's own size
    (Quest 25: a 15 x 31 map on a 22 x 66 floor), and the frame is known once seen; the cells
    outside it, and the frame's own unseen cells, are no walk's."""
    known = policy._remembered_known_t
    if not known:
        return frozenset()
    top = min(y for y, _x in known)
    bottom = max(y for y, _x in known)
    left = min(x for _y, x in known)
    right = max(x for _y, x in known)
    blocked = getattr(policy, "_blocked_unknown", ())
    return frozenset((y, x) for y in range(top + 1, bottom) for x in range(left + 1, right)
                     if (y, x) not in known and (y, x) not in blocked)


def _unmapped_neighbors(policy, snapshot, cell: Position, inside: frozenset) -> list[Position]:
    """The remembered walk's neighbors of ``cell``, and its neighbors the map does not know."""
    neighbors = list(policy._walkable_neighbors(snapshot, cell))
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if (dy or dx) and (cell.y + dy, cell.x + dx) in inside:
                neighbors.append(Position(cell.y + dy, cell.x + dx))
    return neighbors


def _toward_unmapped(policy, snapshot, goal) -> Position | None:
    """The first step of the shortest walk to a cell ``goal`` accepts that may pass cells the map
    does not know (``_unmapped_inside``: a room no board has shown, behind a door never opened);
    the walks' one veto holds as in ``_toward``.  A closed door on the way is opened by the step
    (policy_navigation._step_toward); an unknown cell that is a wall is marked by the bump
    (movement-execution.cpp: 「が行く手をはばんでいるようだ」 sets CAVE_MARK), so the next board's
    walk goes around it, and a target whose every way is known wall is no walk's."""
    inside = _unmapped_inside(policy, snapshot)
    if not inside:
        return None
    start = snapshot.player.position
    refused = policy._walk_veto(snapshot)
    seen, queue = {start}, deque([(start, None)])
    while queue:
        cell, first = queue.popleft()
        if first is not None and goal((cell.y, cell.x)):
            return first
        for neighbor in _unmapped_neighbors(policy, snapshot, cell, inside):
            if neighbor not in seen and neighbor not in refused:
                seen.add(neighbor)
                queue.append((neighbor, first if first is not None else neighbor))
    return None


def _toward(policy, snapshot, goal) -> Position | None:
    """The first step of the shortest remembered walk to a cell ``goal`` accepts, never into a
    cell the walks' one veto holds (``policy._walk_veto``: the cells an owner left, the
    engagement areas, an unseen attacker's area), as the explore (owner 2026-11-15,
    maintainability review Q3 「全部読ませる」; it read the left cells only before)."""
    start = snapshot.player.position
    refused = policy._walk_veto(snapshot)
    seen, queue = {start}, deque([(start, None)])
    while queue:
        cell, first = queue.popleft()
        if first is not None and goal((cell.y, cell.x)):
            return first
        for neighbor in policy._walkable_neighbors(snapshot, cell):
            if neighbor not in seen and neighbor not in refused:
                seen.add(neighbor)
                queue.append((neighbor, first if first is not None else neighbor))
    return None


def _rod_read_key(policy, snapshot, patrol: Patrol) -> str | None:
    """Browse the rod list (``bC``, no game time: me_powers_refresh) once a round when the
    remembered list shows the absorbed Rod of Detection not ready and game time has passed since
    the game displayed it.

    The rods recharge every regeneration tick (hp-mp-regenerator.cpp regenmagic), but the
    remembered row is the one the game last displayed.  n1-b life-413 (2026-11-22, Quest 25): the
    rod list shown charging at turn 2586235 stayed the remembered one, so the next three rounds'
    detections (turns 2587075, 2587878, 2588757) were the Staff of Detect Evil, which never shows
    the Nexus quylthulg left (not evil; the owner 2026-11-13: 邪悪感知だけでは邪悪でない敵が映らない)."""
    ident = me_absorbed_substitutes.DETECTION[0]
    kind, sval = ident
    if (patrol.rod_read_round >= patrol.round
            or not me_capability.has(policy, snapshot, kind, sval)
            or me_capability.charges(policy, snapshot, kind, sval) > 0):
        return None
    shown = (getattr(policy, "_me_device_lists", None) or {}).get(kind)
    if shown is None or shown[0] >= snapshot.turn:
        return None
    if snapshot.player.confused or snapshot.player.paralyzed:
        return None
    from hengbot import me_powers_refresh

    patrol.rod_read_round = patrol.round
    browse = "b" + me_powers_refresh.KIND_LETTER[kind]
    policy.last_reason = me_powers_refresh.REFRESH_REASON
    policy._offer_execution(
        browse, producer="bookkeeping", work_id="quest-patrol-rod-read",
        next_step="magic-eater.browse.send", arguments=(kind,),
        expected_effect="magic-eater-power-list-observed")
    return browse


def _powered_detect_all_key(policy, snapshot) -> str | None:
    """The absorbed Rod of Detection through Powerful Activation (``U`` + rod + its letter) when it
    is ready and 「安全なら」 (me_powers._when_safe: no hostile in view, not just hit, the HP cost
    above the ladder's low-HP rungs).

    Owner 2026-11-01 「全感知が使用可能なら...安全なら強力発動で使う」, and 2026-11-22 (n1-b life-413,
    Quest 25) 「全感知の強力発動ならクエスト全域をカバーできるはずだが」: rod_effect's powerful
    detect_rad is DETECT_RAD_DEFAULT * 3 / 2 = 45 (cmd-item/cmd-zaprod.cpp:50; 30 unpowered,
    spells-detection.cpp detect_monsters_normal measures Grid::calc_distance, the rounded
    Euclidean distance), so one cast reaches the whole of a fixed quest map from any cell of it
    with room to spare (Quest 25's corners [1,1] and [13,29] are 30 apart; a DARKNESS dungeon
    divides the radius by 3).
    me_powerful_activation_input answers the racial, kind and power prompts (a power the list shows
    charging is closed with ESC, no HP paid)."""
    player = snapshot.player
    if (player.blind or player.confused or player.hallucinated or player.paralyzed
            or power_command_refused(snapshot)):
        return None
    kind, sval = me_absorbed_substitutes.DETECTION[0]
    from hengbot import me_powerful_activation   # it imports the device tables

    if (not me_capability.has(policy, snapshot, kind, sval)
            or me_capability.charges(policy, snapshot, kind, sval) <= 0
            or me_powerful_activation.activatable(kind, sval) is None
            or any(monster.hostile for monster in snapshot.visible_monsters)
            or getattr(policy, "_took_damage", False)
            or not me_powerful_activation.pays_safely(policy, snapshot)):
        return None
    policy.last_reason = POWERED_DETECT_REASON
    return me_powerful_activation.racial_key(kind, sval)


def _detect_key(policy, snapshot) -> str | None:
    """The absorbed detection under its menu owner (``ABSORBED_DETECT_REASON``), else a carried one.

    The remembered list is the one the game last displayed, so after a cast it still shows the
    rod ready while it charges.  n1-c life-208 (2026-11-15 04:48 and 04:49, Quest 25): this rung
    sent ``mCg`` under its bare reason, no table of me_device_attacks_input owned it, and with the
    Rod of Detection charging the game kept 「('*'で一覧, ESCで中断) どの魔力を使いますか？」 over
    「g) 全感知 充填: 1/ 1」 unanswered (``stuck-prompt owner=quest-patrol:detect ... reason=unowned``)
    twice; the Anaguma pocket had stopped the same way (n1-c life-187/191)."""
    player = snapshot.player
    if (powered := _powered_detect_all_key(policy, snapshot)) is not None:
        return powered
    for ident in me_absorbed_substitutes.DETECTION:
        # The game refuses the ``m`` command only while confused (cmd-magiceat.cpp
        # do_cmd_magic_eater cmd_limit_confused): a blind or hallucinating player casts it too.
        cast = me_absorbed_substitutes.cast(policy, snapshot, ident, DETECT_REASON,
                                            blind_ok=True, hallucination_ok=True)
        if cast is not None:
            return cast
    if player.blind or player.confused:
        return None
    for tval, sval, verb in ((TVAL_ROD, SV_ROD_DETECTION, "rod"),
                             (TVAL_STAFF, SV_STAFF_DETECT_EVIL, "staff")):
        item = next((item for item in snapshot.inventory if item.tval == tval and item.sval == sval
                     and item.known and not item.charging and (tval == TVAL_ROD or item.charges > 0)),
                    None)
        if item is not None:
            used = reserved_item_command(policy, snapshot, verb, item)
            if used is not None:
                policy.last_reason = DETECT_REASON
                return used
    return None
