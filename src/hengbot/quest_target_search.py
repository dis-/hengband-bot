"""The target of a random quest not found: circle the floor, and detect on the way.

Owner 2026-11-05: 「ランダムクエストで標的が見つからないときはフロアを周回して探す。既に地図が
完成している場合は全マス探索しない。標的に損傷を与えている場合、悠長な探索をすると回復されて
しまうからである。」, and 「この探索モードのとき、邪悪感知や全感知など有効な感知手段があれば定期的に
使って発見を早める」.

The mode (``searching``): a TAKEN runtime RANDOM quest occupies this floor and its exit lock
holds.  Everything that releases the lock (quest_floor_exit_locked: panic, starving, the
5-scroll reserve, the unviable floor) still releases it and ends the mode; no leave rule is
added.  Every combat, survival and hunt rung is above both askers, and the cell a detection
or sighting last showed the target on is walked to first (hunt_target.route_key), until the
player sees it empty.

The loop (``loop_key``, asked where ordinary exploration has answered nothing, so an
unfinished map keeps exploring as any floor does).  The stops are drawn from the ground the
player can walk to, what the bot remembers and what a mapping left as corridor (fair play):
 - each room: a connected group of open-space grids (mapped_area's reading,
   me_powers.OPEN_SPACE_NEIGHBOURS), by the grid nearest its middle;
 - then, for ground out of every stop's sight (a cave, a long corridor), the grid farthest
   from the stops, until all walkable ground is within MAX_SIGHT of one (define.h, how far
   the game shows anything).
With telepathy, the coverage stops after them (owner 2026-11-08, n1-b life-348 Angband 62F:
「クエストターゲットを探すには少なくとも感知範囲がフロア全域を網羅するように歩かなければならない。」):
every grid but the outer ring (owner, binding: 「半端な定義は許可しない。外周マス以外の全てを感知する
必要がある。」), wall or not, that some walkable grid has within telepathy's reach is within reach of
a stop, and the grids only a held detection reaches are within its radius of a cast stop, where
the detection rows below cast on their own spacing (search_coverage.plan, held_cast_radius).
Without telepathy (owner 2026-11-08 21:5x 「感知を使った範囲だけ数える」) only the casts count: the
lap is cast stops until every grid is within a cast's radius; with no such means, the grids in view
count and the lap is its sight stops (``_reach_now``).
Cut-off floor (owner 2026-11-08 21:5x, on a blocked passage: 「掘るか岩石溶解で通す」, n1-b life-348
Angband 62F: an earthquake turned (28,65), the only passage, into a magma vein): remembered floor
the walk does not reach is opened toward with the existing openers (retreat_enclosure
``open_toward_key``: a held digger's route bounded by tunnel_feasibility, else Stone to Mud, the
wand or the absorbed power, sealed_pocket's counted uses), after the locks and before the secret
doors and the lap; with no means, the door search and the lap as before.
Ground past a known trap (``_past_traps``): the walks keep off a known trap, so a corridor of
traps walls the rest of the floor off as rock does (n1-a life-522, Angband 24F, RANDOM quest 41,
2026-11-14: the bot walked east onto traps it had not seen, three went off, then it lapped the
76 cells past them for 29 minutes; restarted, its explore disarmed them and killed the target on
the far side 5 seconds later).  The ground is walked to across the trap by the enclosure ladder's
own disarm opener (retreat_enclosure ``cross_toward_key``; owner 2026-11-06 「壁を掘る、罠を解除する、
弱い敵なら倒すことを試みる。」), right after the dig and before the secret doors and the lap; a trap
whose disarms are spent (CHEST_DISARM_BUDGET) is not crossed, and the lap goes on as before.
Before the lap (and the secret doors below), a closed door the three-pick cap wrote off, that the
game answered as a lock and that opens onto ground the walk does not reach, is walked to and
picked (locked_doors.pick_key): a failed pick is progress, and the rest of the floor can be behind
it (n1-b life-348, Angband 50F, 2026-11-08).
A lap goes to the nearest stop not yet seen by walking distance, committed until seen: the
greedy short tour.  A stop is seen when the player stands on it; with telepathy, when every
floor grid within its reach was within reach of the walk (``observe`` notes each place, the
floor's ledger keeps them across a restart) or of a cast this lap that can show the target;
without it, when it is in view lit or inside the light radius.  A cast stop (drawn for a cast's
radius beyond telepathy's) is not seen by standing on it while the search spacing has not come
(owner 2026-11-08, Q1 「待って唱える」: 「その地点で間隔が来るまで休んで待ち、唱えてから次の地点へ行く。」):
the player rests there (``REDETECT_WAIT_REASON``) until it comes, the rows cast, and the cast
covers the stop; a cast due but not made leaves it seen on arrival.  On a floor of the 99F/100F battle
no rest is made (angband_finale_battle ``forbids_rest``, owner 2026-11-21): the cast stop's cast is made
without the spacing (``cast_stop_due``), and with none ready the lap goes on.  A cast's actual reach is what
counts (owner the same day, Q2 「数えない」: 「今のまま半径30で地点を決める。安全で強力発動を使えた時は、
覆えた分を後から済みに数える。」): the stops are drawn for the plain radius, and a powerful cast is
credited at its own (me_powers._cast_radius, 3/2), so the stops it covered are seen.  With every stop seen the next
lap draws them again.  Floor grids no walkable grid reaches start a door search round at once
(``_door_search_key``), once for each reach, toward them; the places a door can be include a
wall between the walk and remembered floor it does not reach (``door_walls``: 62F's corridor
cell an earthquake turned to a magma vein).  A lap with no stop left to walk to answers
nothing, and the ladder below it runs (the secret walls, the stall bound).

A loop step is progress: new ground is not what it is for, so the no-progress and stuck
counts restart on each (as sealed_pocket's use does).  So a loop whose ground a retreat's veto
walls off would circle one side for ever: retreat_enclosure.walled_off_key answers first (the
floor's Teleportation, then the owner's dig, disarm and strike, then Teleportation again or
Recall).  There is no cap on laps.

The secret doors (``_door_search_key``).  Owner the same day: 「周辺感知をもたない場合に限り何周か
ごとに隠し扉を探す」, and 2026-11-06 (n1-b lapped one floor for two hours with Magic Mapping
absorbed): 「魔法の地図を持っていても隠し扉は見えないので、クエストの標的探しで隠し扉の探索を行う」.
map_area memorizes the MIMIC terrain (spell-kind/spells-floor.cpp), so a secret door still maps
as wall; only detect_doors (spells-detection.cpp, disclose_grid) or a search shows it.  So,
whatever 周辺感知 is held, every DOOR_SEARCH_LAPS laps
the bot goes to the nearest dead end it can walk to and spends the search rounds there
(SEARCH_LIMIT, the corridor dead-end rung answers on arrival), until every dead end had them; an
absorbed Detect Doors is asked first (me_powers.SECRET_SEARCH, its own spacing).  Each round of
this starts the dead ends' counts again: a search can miss (cmd-action/cmd-others.cpp search,
skill_srh per grid).  There is no cap on laps.  A door found is a frontier, and ordinary
exploration, which is asked before the loop, walks it.  The walk is not ``seek-secret-wall``:
that reason counts to STUCK_ESCAPE_LIMIT, which releases the exit lock, and no leave rule changes
here.  A walk between dead ends restarts that count, as any loop step does.

The sealed pocket (owner 2026-11-08, n1-a life-496: Angband 6F, RANDOM quest 49, two hours of
laps over x 78-131 of a 132-wide floor, no dead end hiding the way on): 「感知手段があるならそれを
用いる。感知手段のないキャラクタの場合、扉になりうる場所の探索を追加する。」.  The places a door can
be (``door_walls``): a tunnel through a room's outer wall is a secret door one time in five
(floor/cave-generator.cpp make_walls, place_random_door(..., true); grid/door.cpp: randint0(1000)
400-599 places a closed door that mimics dungeon.outer_wall), and a corridor junction's door
(grid/feature-generator.cpp try_door) mimics a wall terrain; so, from inside, a door reads as a
remembered wall.  A wall is such a place when a walkable grid lies beside it orthogonally and the
grid straight beyond is not known and inside the outer wall (a tunnel never runs on the boundary).
 - With a means (``door_means_key``): a door detection (spell-kind/spells-detection.cpp
   detect_doors, disclose_grid, DETECT_RAD_DEFAULT, a third in a DARKNESS dungeon) is cast where a
   place no cast has covered lies within its radius: the absorbed Detect Doors first
   (me_powers.SECRET_SEARCH, its row's own spacing), then the carried Rod of Door/Stair Location,
   Rod of Detection (detect_all, cmd-zaprod.cpp), Staff of Detect Doors (cmd-usestaff.cpp) and
   Scroll of Door/Stair Location (scroll-read-executor.cpp).  So a pocket is covered once, and
   again only where a new area brings places no cast reached.  A Rod of Detection the target
   search zapped (``detection_key``) and the absorbed Detect Doors or Detection the rows cast
   cover too.  Magic Mapping and Enlightenment do not: map_area and wiz_lite memorize the MIMIC
   terrain.  *Enlightenment* would, but it is drunk on sight when safe
   (consumable_policy.quaffed_on_sight), not kept for the search.
 - Without one (``door_means_held`` false): each door search round also walks to the walkable
   grids beside the places no cast covered, nearest first, after the dead ends, and searches each
   SEARCH_LIMIT times as a dead end (player/player-move.cpp search: the 8 neighbours).
The laps themselves have no cap; the floor is given up by coverage (below).

Giving up (owner 2026-11-08 21:5x, on the lap cap: 「全域を2回覆ったら諦める」): when every grid but
the outer ring was covered by the target-showing reach twice (search_coverage.Sweeps, each from
empty: the walk's ``_reach_now`` and the casts that can show the race) and the target was never
seen, ``coverage_given_up`` is one more named release of the quest floor's exit lock
(policy_quest ``_quest_floor_exit_locked``): the search mode ends and the floor is left as any
released quest floor is (the quest fails).  Seeing the target resets nothing; while it is seen the
search mode is not asked and nothing is counted.
Without any means (``no_means``: no telepathy, no held cast that can show the target) the grids are
the walkable ground and the grids bordering it, not the rock (owner 2026-11-11 「感知が無い時は、歩いて
行ける床と、それに接する壁を2回見たら全域を覆ったとみなして諦める（岩の中は数えない）。」;
search_coverage.walk_and_walls over the walk's routes, ``sweep_grids``): n1-a life-507 (Angband 12F,
RANDOM quest 43) and life-508 (Angband 44F, quest 47) lapped for hours with the coverage at 0, the rock
never in view.  Seen is in view, or the player's own grid and its neighbours (``_reach_now``).  So
the sweep can end, once the plain laps and two door rounds found nothing (SWEEP_WALK_AFTER_LAPS, owner
2026-11-05: a complete map is not walked cell by cell while a lap may still find the target; at once
on a floor of one stop, which has no laps), a lap whose stops are all seen walks on to the nearest
walkable grid with an unseen grid of the set beside it (``_sweep_goal``) before it draws the next
lap; as that walk keeps one lap going, each complete coverage starts a door search round
(``_door_search_key``), so the owner's secret door search still comes before the floor is given up.

The detection (``detection_key``, on the dungeon's safe decision, under me_powers' own rows,
which cast an absorbed power first): only a means that can show this race
(hunt_target.REVEALS), the carried Rod of Detection before the Staff of Detect Evil.  Again
under the owner's search spacing of 2026-11-02 (me_powers.redetect_due): every earlier cast
that could have shown the race is at least its radius away, or the latest is
HUNT_REDETECT_GAME_TURNS old; or a cast stop of the 99F/100F battle's search asks it now
(``cast_stop_due``).  Nothing is bought or kept for it.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from hengbot import (
    area_mapping, door_detect_cover, hunt_target, left_cells, locked_doors, me_capability, me_powers,
    retreat_enclosure, sealed_pocket, search_ban, search_coverage, walk_vetoes,
)
from hengbot import game_messages
from hengbot.item_reservation import reserved_item_command
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.model import (
    SV_ROD_DETECT_DOOR, SV_ROD_DETECTION, SV_SCROLL_DETECT_DOOR, SV_STAFF_DETECT_DOOR,
    SV_STAFF_DETECT_EVIL, TVAL_ROD, TVAL_SCROLL, TVAL_STAFF, Position, Snapshot, game_distance,
)
from hengbot.policy_constants import NEIGHBOR_OFFSETS, SEARCH_KEY


LOOP_REASON = "quest-search:loop"
OPENING_REASON = "quest-search:opening"  # the walk to the unexplored way toward unreached floor
REDETECT_WAIT_REASON = "quest-search:wait-redetect"  # reasons.STATIONARY_ROWS (EXEMPT)
GAME_TURNS_PER_REST = 10  # a player turn at normal speed (policy's R300 note)
DETECT_REASON = "quest-search:detect"
DOOR_REASON = "quest-search:seek-door"
DOOR_MEANS_REASON = "quest-search:detect-doors"
SEARCH_REASON = "search"  # the corridor dead-end rung's own reason
DOOR_SEARCH_LAPS = 3  # the owner's 「何周か」: the target's healing is why the loop hurries
SWEEP_WALK_AFTER_LAPS = 2 * DOOR_SEARCH_LAPS  # no means: the plain laps and two door rounds first
SWEEPS_TO_GIVE_UP = 2  # owner 2026-11-08 21:5x 「全域を2回覆ったら諦める」
# Owner 2026-11-21 「感知で回る・作り直した階でも一巡する」: on the 99F/100F floors one whole
# coverage without the target shown, then the floor is regenerated (``finale_swept``).
FINALE_SWEEPS_TO_REGENERATE = 1
MEMORY = "_quest_target_search"
MONSTERS, DOORS, BOTH = "monsters", "doors", "both"  # what a carried use detects
MAX_SIGHT = 20  # define.h
# (tval, sval): (the command kind, hunt_target.REVEALS's effect), the fuller search first.
CARRIED_DETECTION = {
    (TVAL_ROD, SV_ROD_DETECTION): ("rod", "detect-all"),
    (TVAL_STAFF, SV_STAFF_DETECT_EVIL): ("staff", "detect-evil"),
}
# (tval, sval): the command kind of a carried door detection, the recharging rods first.
CARRIED_DOOR_MEANS = {
    (TVAL_ROD, SV_ROD_DETECT_DOOR): "rod",
    (TVAL_ROD, SV_ROD_DETECTION): "rod",
    (TVAL_STAFF, SV_STAFF_DETECT_DOOR): "staff",
    (TVAL_SCROLL, SV_SCROLL_DETECT_DOOR): "read",
}
# The absorbed powers (me_powers rows) whose cast discloses doors.
ABSORBED_DOOR_MEANS = (("staff", SV_STAFF_DETECT_DOOR), ("rod", SV_ROD_DETECTION))


@dataclass
class Memory:
    floor: tuple
    stops: tuple = ()
    seen: set = field(default_factory=set)
    goal: Position | None = None
    casts: list = field(default_factory=list)  # (position, radius, turn) a carried device searched
    pending: tuple | None = None               # (turn, position, radius) of the last use
    failed: dict = field(default_factory=dict)  # position -> failed uses
    laps: int = 0                              # laps finished on this floor visit
    door_lap: int = 0                          # the lap the last door search began at
    door_search: bool = False                  # the dead ends are being searched now
    door_sweep: int = 0                        # the complete coverages the last door round followed
    walked: frozenset | None = None            # the cells loop_key's walk reached (no-means coverage)
    stop_radius: dict = field(default_factory=dict)  # stop -> the reach it was drawn for
    sweeps: search_coverage.Sweeps = field(default_factory=search_coverage.Sweeps)
    door_casts: list = field(default_factory=list)  # (position, radius) a carried door detection covered
    pending_shows: str = "monsters"            # what the pending use detects: MONSTERS, DOORS or BOTH
    cover: search_coverage.Coverage = field(default_factory=search_coverage.Coverage)
    lap_turn: int = 0                          # the game turn this lap was drawn on
    unreached: int = 0                         # floor grids no walkable cell of this lap covers
    toward_done: tuple | None = None           # the reach whose door round toward them was done
    closed: frozenset = frozenset()            # the ground a whole lap proved closed (``closed_by_walking``)


def _memory(policy, snapshot: Snapshot) -> Memory:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        memory = Memory(snapshot.floor_key)
        setattr(policy, MEMORY, memory)
    _bind_ledger(policy, snapshot, memory)
    return memory


def _bind_ledger(policy, snapshot: Snapshot, memory: Memory) -> None:
    """The floor's ledger holds the lap's coverage and the sweeps across a bot restart; a memory
    made before the ledger was bound to the floor is joined to it once it is."""
    ledger = getattr(policy, "_exploration_ledger", None)
    if (ledger is None or ledger.floor_key != snapshot.floor_key
            or memory.cover.centres is ledger.search_cover):
        return
    ledger.search_cover |= memory.cover.centres
    ledger.search_sweep |= memory.sweeps.cover.centres
    memory.cover.centres, memory.sweeps.cover.centres = ledger.search_cover, ledger.search_sweep
    memory.sweeps.start_turn = ledger.search_sweep_turn or memory.sweeps.start_turn
    memory.sweeps.count = max(ledger.search_sweeps, memory.sweeps.count)


def searching(policy, snapshot: Snapshot) -> bool:
    """A random quest's target is still to be killed here and the floor is held for it, or the
    99F/100F battle lost its target (``finale_searching``)."""
    if finale_searching(policy, snapshot):
        return True
    return (not snapshot.in_town and snapshot.dungeon_level > 0
            and not snapshot.player.recalling and not policy._returning_to_town
            and policy._on_random_quest_floor(snapshot)
            and policy._active_kill_quest_id(snapshot) == snapshot.floor_key[2]
            and policy._quest_floor_exit_locked(snapshot))


def finale_searching(policy, snapshot: Snapshot) -> bool:
    """Owner 2026-11-21 「感知で回る」: on a 99F/100F floor of the finale's expedition the battle
    lost its target past the arrival sweep (angband_finale_battle ``lost``) and the floor's lap
    has not yet covered it once without showing it (``finale_swept``)."""
    from hengbot import angband_finale_battle  # import cycle
    return (not snapshot.player.recalling and angband_finale_battle.lost(policy, snapshot)
            and not finale_swept(policy, snapshot))


def finale_swept(policy, snapshot: Snapshot) -> bool:
    """A 99F/100F floor of the finale's expedition the search covered whole
    FINALE_SWEEPS_TO_REGENERATE times without the target shown: its stairs regenerate it (policy
    ``_start_kill_quest_regeneration``)."""
    from hengbot import angband_finale_battle  # import cycle
    if not angband_finale_battle.applies(policy, snapshot):
        return False
    memory = getattr(policy, MEMORY, None)
    return (memory is not None and memory.floor == snapshot.floor_key
            and memory.sweeps.count >= FINALE_SWEEPS_TO_REGENERATE)


def restart_finale_lap(policy, snapshot: Snapshot) -> None:
    """The 99F/100F target is shown (or its last-seen cell is still walked to): the search's
    coverage made so far is spent, so only the coverage after the target is lost again counts
    toward ``finale_swept`` (the lap, the sweep, its start turn and so the casts counted since it,
    and the floor's ledger copy of them).

    n1-b life-416 (Angband 99F, 2026-11-23 21:08-21:09): the lap had covered the east of the
    22x198 floor (x 133-170) before Oberon was detected at (13,113); after the teleport away from
    him and the lost walk, only x 16-63 was covered, yet seq 595 declared the floor swept and
    regenerated it with Oberon somewhere east of x 106 (angband_finale_battle ``_observe`` calls
    this)."""
    memory = _memory(policy, snapshot)
    sweeps = memory.sweeps
    if not (sweeps.start_turn or sweeps.count or sweeps.cover.centres or memory.cover.centres
            or memory.lap_turn or memory.stops):
        return
    memory.cover.clear()
    sweeps.cover.clear()
    sweeps.start_turn = sweeps.count = 0
    memory.stops, memory.seen, memory.goal, memory.lap_turn = (), set(), None, 0
    memory.closed = frozenset()
    ledger = getattr(policy, "_exploration_ledger", None)
    if ledger is not None and ledger.floor_key == snapshot.floor_key:
        ledger.search_sweep_turn = ledger.search_sweeps = 0


def closed_by_walking(policy, snapshot: Snapshot) -> bool:
    """On a floor of the 99F/100F battle, the player stands on ground a whole lap proved closed: every
    stop was reached without the target shown, some of the floor lies out of the reach of every
    cell the lap could walk to (``Memory.unreached``: the coverage can never be completed from here)
    and the next lap's draw reaches no more of it than the last did (``loop_key``).  No lap from here
    finds a target that stays out there, however long the round is and whatever unknown ground lies
    beside it (the lap walks known floor only, and the generic exploration is not asked on these
    floors).  It ends off those cells, with the target shown (``restart_finale_lap``) or once a
    *Destruction* flashed (``forget_floor_visit``).

    Asked by the battle's way out of a closed region (angband_finale_battle ``pocket_key``) and by
    the lap itself.  n1-a life-550 (Angband 99F, 2026-12-29 07:27-08:33): 30,138 of 30,991
    decisions were laps, some over 10 and 29 cells for minutes on end, while Oberon healed whole;
    the ping-pong guard, which this test read before, sees no round longer than ten steps."""
    memory = getattr(policy, MEMORY, None)
    return (memory is not None and memory.floor == snapshot.floor_key
            and snapshot.player.position in memory.closed)


def forget_floor_visit(policy) -> None:
    """A *Destruction* remade the ground (monster_memory ``DESTRUCTION_FORGETS``): what a lap proved
    of it before is no proof now."""
    memory = getattr(policy, MEMORY, None)
    if memory is not None:
        memory.closed = frozenset()


def _routes(policy, snapshot: Snapshot) -> dict:
    """Every walkable cell -> (walking distance, first step), breadth first.

    The lap, the door search and the lock picks walk these routes, so they keep the routes'
    engagement veto as every walker does (policy ``_engagement_route_veto``)."""
    start = snapshot.player.position
    routes = {start: (0, None)}
    queue = deque([start])
    avoided = _avoided(policy, snapshot)
    while queue:
        here = queue.popleft()
        distance, first = routes[here]
        for neighbour in policy._walkable_neighbors(snapshot, here, allow_damaging=False):
            if neighbour not in routes and neighbour not in avoided:
                routes[neighbour] = (distance + 1, neighbour if first is None else first)
                queue.append(neighbour)
    return routes


def _avoided(policy, snapshot: Snapshot) -> frozenset:
    """The cells every walk of the search keeps off (``_routes``): the walks' one veto, the
    unseen attacker's area included (owner 2026-11-15, maintainability review Q3 「全部読ませる」;
    it read the retreat-left-route combination before)."""
    return frozenset(walk_vetoes.walk(policy, snapshot))


def _room_groups(cells: set) -> list:
    """The connected groups of open-space grids among ``cells``."""
    def around(cell):
        return [Position(cell.y + dy, cell.x + dx) for dy, dx in NEIGHBOR_OFFSETS]

    rooms = {cell for cell in cells
             if sum(each in cells for each in around(cell)) >= me_powers.OPEN_SPACE_NEIGHBOURS}
    groups, done = [], set()
    for start in sorted(rooms, key=lambda cell: (cell.y, cell.x)):
        if start in done:
            continue
        done.add(start)
        group, stack = [start], [start]
        while stack:
            for each in around(stack.pop()):
                if each in rooms and each not in done:
                    done.add(each)
                    group.append(each)
                    stack.append(each)
        groups.append(group)
    return groups


def _middle(group: list) -> Position:
    y = sum(cell.y for cell in group) / len(group)
    x = sum(cell.x for cell in group) / len(group)
    return min(group, key=lambda cell: ((cell.y - y) ** 2 + (cell.x - x) ** 2, cell.y, cell.x))


def draw_stops(snapshot: Snapshot, cells: set) -> tuple:
    """The stops of a lap over walkable ``cells`` (the module docstring)."""
    stops = [_middle(group) for group in _room_groups(cells)] or [snapshot.player.position]
    nearest = {cell: min(game_distance(cell, stop) for stop in stops) for cell in cells}
    while nearest:
        farthest = max(nearest, key=lambda cell: (nearest[cell], -cell.y, -cell.x))
        if nearest[farthest] <= MAX_SIGHT:
            break
        stops.append(farthest)
        nearest = {cell: min(gap, game_distance(cell, farthest)) for cell, gap in nearest.items()}
    return tuple(stops)


def _cast_centres(policy, snapshot: Snapshot, memory: Memory, since: int | None = None) -> list:
    """((y, x), radius) of the casts since ``since`` (this lap by default) that could show the
    unseen target."""
    race = hunt_target.unseen_race(policy, snapshot)
    if race is None:
        return []
    flags = hunt_target.race_flags(policy, race)
    casts = [*memory.casts, *me_powers.revealing_casts(policy, snapshot, flags)]
    since = memory.lap_turn if since is None else since
    return [((centre.y, centre.x), radius) for centre, radius, turn in casts if turn >= since]


def _lap_left(policy, snapshot: Snapshot, memory: Memory):
    """The floor grids this lap's walk and casts have not covered (search_coverage)."""
    shape = (snapshot.height, snapshot.width)
    done = memory.cover.mask(shape) | search_coverage.covered(
        shape, _cast_centres(policy, snapshot, memory))
    return search_coverage.floor_grids(snapshot) & ~done


def held_cast_radius(policy, snapshot: Snapshot) -> int:
    """The largest plain radius of a held means that can show the unseen target: an absorbed
    row with a charge (me_powers.revealing_radius) or a carried CARRIED_DETECTION device that is
    held (``_charged``: a staff without a charge is no means) (me_powers.map_radius, as its casts
    are recorded), else 0."""
    race = hunt_target.unseen_race(policy, snapshot)
    if race is None:
        return 0
    flags = hunt_target.race_flags(policy, race)
    carried = any(
        (use := CARRIED_DETECTION.get((item.tval, item.sval))) is not None
        and hunt_target.REVEALS[use[1]](flags) and _charged(item, use[0])
        for item in snapshot.inventory)
    return max(me_powers.revealing_radius(policy, snapshot, flags),
               me_powers.map_radius(policy, snapshot) if carried else 0)


def _charged(item, kind: str) -> bool:
    """A carried device the search holds: a rod (a charging rod is still held) or a staff with a
    charge.  n1-a life-522 (Angband 24F, RANDOM quest 41, 2026-11-14): the Staff of Detect Evil
    spent its last charge, the empty staff still counted as a means, so neither the walk's view nor
    a cast covered anything and the floor could never be given up."""
    return kind != "staff" or item.charges > 0


def _draw(policy, snapshot: Snapshot, memory: Memory, routes: dict) -> tuple:
    """A new lap: the room and sight stops, then the coverage stops (search_coverage.plan);
    the lap's coverage starts again here."""
    stops, radius = draw_stops(snapshot, set(routes)), search_coverage.walk_radius(policy, snapshot)
    cast = held_cast_radius(policy, snapshot)
    memory.unreached, memory.lap_turn, memory.stop_radius = 0, snapshot.turn, {}
    memory.cover.clear()
    if not radius and not cast:
        return stops  # nothing reaches beyond view: the sight stops and their view rule
    plan = search_coverage.plan(snapshot, search_coverage.floor_grids(snapshot), routes, stops,
                                radius, cast)
    memory.unreached, memory.stop_radius = plan.unreachable, plan.radius
    for y, x, reach in _reach_now(policy, snapshot):
        memory.cover.note(Position(y, x), reach)
    return plan.stops


def _reach_now(policy, snapshot: Snapshot) -> list:
    """(y, x, radius) of what the player's place shows this decision: telepathy's reach; without
    it, nothing (only the casts count, owner 「感知を使った範囲だけ数える」), unless no held means can
    show the target, when the grids in view count (radius 0) and the player's own grid with its
    neighbours (radius 1: the game keeps the adjacent grids in view)."""
    radius = search_coverage.walk_radius(policy, snapshot)
    here = snapshot.player.position
    if radius:
        return [(here.y, here.x, radius)]
    if held_cast_radius(policy, snapshot):
        return []
    return [(here.y, here.x, 1), *((grid.position.y, grid.position.x, 0)
                                   for grid in snapshot.grids.values() if grid.in_view)]


def no_means(policy, snapshot: Snapshot) -> bool:
    """Neither telepathy nor a held cast that can show the unseen target (the module docstring)."""
    return not search_coverage.walk_radius(policy, snapshot) and not held_cast_radius(policy, snapshot)


def sweep_grids(policy, snapshot: Snapshot, cells):
    """The grids a complete coverage covers: every grid but the outer ring (owner 2026-11-08),
    or, with no means, the walkable ``cells`` and the grids bordering them (owner 2026-11-11)."""
    if not no_means(policy, snapshot):
        return search_coverage.floor_grids(snapshot)
    return search_coverage.walk_and_walls((snapshot.height, snapshot.width), cells)


def _sweep_goal(policy, snapshot: Snapshot, memory: Memory, routes: dict) -> Position | None:
    """With no means, the nearest walkable grid (by walking distance) with a grid of the sweep
    beside it not yet seen, else None: what the lap's sight stops left unseen is walked to
    before the next lap, so the coverage can be completed (the module docstring)."""
    if (not memory.lap_turn or (memory.stops and memory.laps < SWEEP_WALK_AFTER_LAPS)
            or not no_means(policy, snapshot)):
        return None  # the sight stops and the plain laps come first (the module docstring)
    shape = (snapshot.height, snapshot.width)
    left = sweep_grids(policy, snapshot, routes) & ~memory.sweeps.cover.mask(shape)
    near = search_coverage.beside(left)
    here = snapshot.player.position
    goals = [cell for cell in routes if cell != here and near[cell.y, cell.x]]
    return None if not goals else min(goals, key=lambda cell: (routes[cell][0], cell.y, cell.x))


def _seen_now(snapshot: Snapshot, stop: Position, left, radius: int) -> bool:
    """The player stands on the stop; for a stop drawn with a reach (telepathy's or a cast's),
    every grid within it was covered (``left`` the grids not yet), else the stop is in view lit
    or in the light."""
    here = snapshot.player.position
    if stop == here:
        return True
    if radius:
        return search_coverage.disc_left(left, (stop.y, stop.x), radius) == 0
    grid = snapshot.grid_at(stop)
    return grid is not None and grid.in_view and (
        grid.lit or game_distance(here, stop) <= (snapshot.light_radius or 0))


def _on_cast_stop(policy, snapshot: Snapshot, memory: Memory, left) -> bool:
    """The player stands on a stop drawn for a cast's radius (beyond telepathy's), not seen yet, with
    grids of it not covered (``left``)."""
    here = snapshot.player.position
    radius = memory.stop_radius.get(here, 0)
    return (here in memory.stops and here not in memory.seen
            and radius > search_coverage.walk_radius(policy, snapshot)
            and bool(search_coverage.disc_left(left, (here.y, here.x), radius)))


def cast_stop_due(policy, snapshot: Snapshot) -> bool:
    """On a floor of the 99F/100F battle, the cast of the cast stop the player stands on is due
    whatever the search spacing (me_powers ``redetect_due``), once a lap at each stop.

    Coordinator 2026-12-27 (decision W), on the owner's 2026-11-21 「99F 100Fでの休憩は許可していない」 and
    2026-11-23 「サーチ禁止。必要なら感知」.  n1-a life-550 (Angband 99F, 2026-12-27 20:13-20:20): the
    waits for the spacing (``_redetect_wait``) took 47,017 of 49,190 game turns, a Rod of Detection
    ready on 1,333 of their 1,339 boards."""
    from hengbot import angband_finale_battle  # import cycle
    if not (angband_finale_battle.forbids_rest(policy, snapshot) and searching(policy, snapshot)):
        return False
    memory, here = _memory(policy, snapshot), snapshot.player.position
    return (_on_cast_stop(policy, snapshot, memory, _lap_left(policy, snapshot, memory))
            and not any(centre == (here.y, here.x)
                        for centre, _ in _cast_centres(policy, snapshot, memory)))


def _redetect_wait(policy, snapshot: Snapshot, memory: Memory, left) -> int:
    """The game turns to wait on the cast stop the player stands on before its cast is due, else 0.

    Owner 2026-11-08 (Q1 「待って唱える」): 「その地点で間隔が来るまで休んで待ち、唱えてから次の地点へ
    行く。覆いの抜けがなくなる。待ちの間に敵が来れば今の決まりで対処する。」  A stop drawn for a cast's
    radius (beyond telepathy's) whose grids are not all covered yet, where a held means can show the
    target and the search spacing (me_powers.redetect_due, the rows' and the carried casts) has not
    come: the player waits there (``loop_key`` asks this before the stop is marked seen on
    arrival).  Once the spacing has come the rows (or ``detection_key``) cast above the loop; a due cast that is not made (a failure, an unusable
    device) leaves the stop seen on arrival as before, so the wait never outlives the spacing.

    Never on a floor of the 99F/100F battle (angband_finale_battle ``forbids_rest``, owner 2026-11-21
    「99F 100Fでの休憩は許可していない」): the cast is made without the spacing (``cast_stop_due``), and
    with nothing ready the lap goes on."""
    from hengbot import angband_finale_battle  # import cycle
    if (angband_finale_battle.forbids_rest(policy, snapshot)
            or not _on_cast_stop(policy, snapshot, memory, left)):
        return 0
    here = snapshot.player.position
    race = hunt_target.unseen_race(policy, snapshot)
    if race is None or not held_cast_radius(policy, snapshot):
        return 0
    flags = hunt_target.race_flags(policy, race)
    earlier = [*memory.casts, *me_powers.revealing_casts(policy, snapshot, flags)]
    if me_powers.redetect_due(snapshot, here, earlier):
        return 0
    latest = max(turn for _, _, turn in earlier)
    return max(1, me_powers.HUNT_REDETECT_GAME_TURNS - (snapshot.turn - latest))


def _redetect_wait_key(policy, turns: int) -> str:
    """Rest on the cast stop until the spacing comes (``_redetect_wait``); a rest is cut short
    by a monster coming into view, and the ladder above answers it as ever."""
    policy._nav_exhausted = False
    policy._nav_stall_count = 0
    policy._recent.clear()  # a search's standing still must not read as an oscillation
    policy.last_reason = REDETECT_WAIT_REASON
    return f"R{-(-turns // GAME_TURNS_PER_REST)}\r"


def _next_goal(policy, snapshot: Snapshot, memory: Memory, routes: dict) -> Position | None:
    radius = search_coverage.walk_radius(policy, snapshot)
    if memory.stops:
        left = _lap_left(policy, snapshot, memory) if any(memory.stop_radius.values()) else None
        memory.seen.update(stop for stop in memory.stops if stop not in memory.seen and _seen_now(
            snapshot, stop, left, memory.stop_radius.get(stop, radius)))
    # The player's own cell is reached, not a goal: routes holds it with no first step.
    if (memory.goal in routes and memory.goal not in memory.seen
            and memory.goal != snapshot.player.position):
        return memory.goal
    left = [stop for stop in memory.stops if stop not in memory.seen and stop in routes]
    return None if not left else min(left, key=lambda stop: (routes[stop][0], stop.y, stop.x))


def _dead_ends(policy, snapshot: Snapshot, routes: dict) -> list:
    """The walkable grids the corridor dead-end rung searches."""
    return [cell for cell in routes if policy._open_neighbor_count(snapshot, cell) <= 1]


def _walk_key(policy, snapshot: Snapshot, routes: dict, goal: Position, reason: str) -> str | None:
    """One step to ``goal``, as progress (the module docstring); None on ``goal`` itself."""
    step = routes[goal][1]
    if step is None:
        return None
    policy._nav_exhausted = False
    policy._nav_stall_count = 0
    policy._recent.clear()  # a search's standing still must not read as an oscillation
    policy.last_reason = reason
    policy._declare_reach(goal)
    return policy._step_toward(snapshot, step)


def _known(policy, snapshot: Snapshot, cell: Position) -> bool:
    key = (cell.y, cell.x)
    if key in policy._remembered_floor_t or key in policy._remembered_wall_t:
        return True
    grid = snapshot.grid_at(cell)
    return grid is not None and grid.known


def _cut_off_floor(policy, snapshot: Snapshot, routes: dict) -> set:
    """Remembered floor inside the outer ring that no walk reaches, not even over damaging
    ground or past a veto (a known trap: ``_past_traps``; a veto: walled_off_key), nor through
    the ground the map does not hold (``_split``): the ground only an opener reaches."""
    return _split(policy, snapshot)[0]


def _reached(policy, snapshot: Snapshot) -> set:
    start = snapshot.player.position
    reached, queue = {start}, deque([start])
    while queue:
        for neighbour in policy._walkable_neighbors(snapshot, queue.popleft(), allow_damaging=True):
            if neighbour not in reached:
                reached.add(neighbour)
                queue.append(neighbour)
    return reached


def _unexplored(policy, snapshot: Snapshot, cell: Position) -> bool:
    """Ground the map does not hold (policy ``_borders_unexplored``'s reading), inside the outer
    ring."""
    key = (cell.y, cell.x)
    return (0 < cell.y < snapshot.height - 1 and 0 < cell.x < snapshot.width - 1
            and key not in policy._marked_t and key not in policy._blocked_unknown)


def _split(policy, snapshot: Snapshot) -> tuple[set, set, set]:
    """(sealed, unsealed, between): the remembered floor no walk reaches, split into what the
    player's side joins through ground the map does not hold (``_unexplored``, 8-way, the
    unreached remembered floor and doors on the way counted too) -- unsealed: a way may run
    through that ground -- and the rest -- sealed: only an opener reaches it -- with the
    unexplored ground of that join (``between``).

    n1-b life-413 (Angband 12F, RANDOM quest 43, 2026-11-21 19:02 and 20:11): the remembered floor
    no walk reached was a magic-mapped room (x 17-27) whose doors open onto corridors the map did
    not hold (map_area does not memorize corridor floor: (45,21) beside the unknown (44,21)), and
    the opener wielded the digger at (46,30) to dig west at (46,29) toward it, from a corridor that
    ran on into unmapped ground north and east ((46,33) onward is floor: walked in the replay of
    the 20:11 capture's keys).  A pocket whose unmapped surroundings known wall parts from the
    player's side stays sealed."""
    reached = _reached(policy, snapshot)
    height, width = snapshot.height, snapshot.width
    left = {cell for y, x in policy._floor_t
            if 0 < y < height - 1 and 0 < x < width - 1 and (cell := Position(y, x)) not in reached}
    if not left:
        return set(), set(), set()
    doors = {Position(y, x) for y, x in policy._door_t} - reached

    def joins(cell) -> bool:
        return cell in left or cell in doors or _unexplored(policy, snapshot, cell)

    joined, stack = set(), []
    for cell in reached:
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbour = Position(cell.y + dy, cell.x + dx)
            if neighbour not in reached and neighbour not in joined and joins(neighbour):
                joined.add(neighbour)
                stack.append(neighbour)
    while stack:
        cell = stack.pop()
        for dy, dx in NEIGHBOR_OFFSETS:
            neighbour = Position(cell.y + dy, cell.x + dx)
            if neighbour not in reached and neighbour not in joined and joins(neighbour):
                joined.add(neighbour)
                stack.append(neighbour)
    unsealed = left & joined
    between = {cell for cell in joined if _unexplored(policy, snapshot, cell)} if unsealed else set()
    return left - joined, unsealed, between


def _opening_toward(policy, snapshot: Snapshot, routes: dict, unsealed: set,
                    between: set) -> Position | None:
    """The walkable cell beside the unexplored ground that joins remembered floor no walk reaches
    to the player's side, nearest by its walk plus its straight distance on to that floor, else
    None: the search walks there before the floor is opened toward (the coordinator 2026-11-21:
    walk the unexplored way toward a remembered room before digging).  Not the player's own cell
    (standing there shows what it shows), nor a cell stood on FRONTIER_EXHAUST_VISITS times without
    its neighbour showing (the explore's own exhaustion, a dark-room flicker), nor one the explore
    wrote off on a capable arrival that showed none of its unknown neighbours
    (unrevealed_frontier, 2026-12-11); each arrival counts, so these walks end."""
    from hengbot import unrevealed_frontier
    from hengbot.policy import FRONTIER_EXHAUST_VISITS

    if not between or not unsealed:
        return None
    visits, here = policy._visit_counts, snapshot.player.position
    openings = [cell for cell in routes
                if cell != here and visits[cell] < FRONTIER_EXHAUST_VISITS
                and not unrevealed_frontier.written_off(policy, snapshot, cell)
                and (grid := snapshot.grids.get(cell)) is not None and grid.passable
                and not grid.is_closed_door and not policy._is_damaging_grid(grid)
                and any(Position(cell.y + dy, cell.x + dx) in between
                        for dy, dx in NEIGHBOR_OFFSETS)]
    if not openings:
        return None

    def on(cell) -> int:
        return min(max(abs(cell.y - floor.y), abs(cell.x - floor.x)) for floor in unsealed)

    return min(openings, key=lambda cell: (routes[cell][0] + on(cell), cell.y, cell.x))


def _past_traps(policy, snapshot: Snapshot, routes: dict, avoided: frozenset) -> set:
    """The walkable ground no route reaches that a walk across known traps the disarm still
    tries does (retreat_enclosure.crossable), keeping off the ``avoided`` cells as the routes do."""
    start = snapshot.player.position
    reached, queue = {start}, deque([start])
    while queue:
        for neighbour in policy._walkable_neighbors(snapshot, queue.popleft(), allow_damaging=True):
            if (neighbour not in reached and neighbour not in avoided
                    and retreat_enclosure.crossable(policy, snapshot, neighbour)):
                reached.add(neighbour)
                queue.append(neighbour)
    return {cell for cell in reached if cell not in routes
            and not policy._is_avoidable_hazard_grid(snapshot.grids.get(cell))}


def door_walls(policy, snapshot: Snapshot, routes: dict) -> set:
    """The remembered walls a door can be in (the module docstring): beside a walkable grid
    orthogonally, with the grid straight beyond inside the outer wall and unknown, or
    remembered floor the walk does not reach (a mapped room past a secret door)."""
    walls = set()
    for cell in routes:
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            wall = Position(cell.y + dy, cell.x + dx)
            if (wall.y, wall.x) not in policy._remembered_wall_t or wall in walls:
                continue
            beyond = Position(wall.y + dy, wall.x + dx)
            if (0 < beyond.y < snapshot.height - 1 and 0 < beyond.x < snapshot.width - 1
                    and (not _known(policy, snapshot, beyond)
                         or ((beyond.y, beyond.x) in policy._floor_t and beyond not in routes))):
                walls.add(wall)
    return walls


def _beside(cell: Position, walls: set) -> list:
    """The ``walls`` among the 8 grids a search at ``cell`` covers."""
    return [wall for dy, dx in NEIGHBOR_OFFSETS if (wall := Position(cell.y + dy, cell.x + dx)) in walls]


def _absorbed_door_casts(policy, snapshot: Snapshot, radius: int) -> list:
    floor = getattr(policy, me_powers.MEMORY, None)
    if floor is None or floor.floor != snapshot.floor_key:
        return []
    return [(use.position, radius) for use in floor.uses if use.used in ABSORBED_DOOR_MEANS]


def _uncovered(policy, snapshot: Snapshot, memory: Memory, walls: set) -> set:
    """The places no door detection of this floor visit reached."""
    casts = [*memory.door_casts,
             *_absorbed_door_casts(policy, snapshot, me_powers.map_radius(policy, snapshot)),
             # Every producer's door detections of this floor visit (door_detect_cover).
             *door_detect_cover.casts(policy, snapshot)]
    return {wall for wall in walls
            if not any(game_distance(centre, wall) <= radius for centre, radius in casts)}


def _carried_door_means(snapshot: Snapshot):
    """(item, kind) of each carried door detection, in CARRIED_DOOR_MEANS's order."""
    held = []
    for kind_key, kind in CARRIED_DOOR_MEANS.items():
        item = next((each for each in snapshot.inventory
                     if (each.tval, each.sval) == kind_key and each.known and each.aware), None)
        if item is not None:
            held.append((item, kind))
    return held


def door_means_held(policy, snapshot: Snapshot) -> bool:
    """A door detection to use: an absorbed one with a charge, a rod, a staff with a charge
    or a scroll (a charging rod is still held)."""
    if snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER and any(
            me_capability.charges(policy, snapshot, kind, sval) > 0
            for kind, sval in ABSORBED_DOOR_MEANS):
        return True
    return any(_charged(item, kind) for item, kind in _carried_door_means(snapshot))


def door_means_key(policy, snapshot: Snapshot, memory: Memory, routes: dict) -> str | None:
    """A door detection where a place no cast covered lies within its radius, else None."""
    radius = me_powers.map_radius(policy, snapshot)
    here = snapshot.player.position
    uncovered = _uncovered(policy, snapshot, memory, door_walls(policy, snapshot, routes))
    if not any(game_distance(here, wall) <= radius for wall in uncovered):
        return None
    power = me_powers.power_key(policy, snapshot, me_powers.SECRET_SEARCH)
    if power is not None:
        return power
    if (memory.failed.get(here, 0) >= me_powers.FAILURES_PER_PLACE
            or not area_mapping.device_usable_now(policy, snapshot)):
        return None
    for item, kind in _carried_door_means(snapshot):
        if kind == "read":
            if not policy._can_read_scrolls(snapshot):
                continue
            used = policy._read_key(snapshot, item)
        elif area_mapping.device_ready(item, kind):
            used = reserved_item_command(policy, snapshot, kind, item)
        else:
            continue
        if used is None:
            continue
        policy.last_reason = DOOR_MEANS_REASON
        memory.pending = (snapshot.turn, here, radius)
        memory.pending_shows = BOTH if (item.tval, item.sval) == (TVAL_ROD, SV_ROD_DETECTION) else DOORS
        return used
    return None


def walkable_cells(policy, snapshot: Snapshot) -> frozenset:
    """The cells the search's walks reach from the player (``_routes``)."""
    return frozenset(_routes(policy, snapshot))


def door_detection_key(policy, snapshot: Snapshot) -> str | None:
    """``door_means_key`` off the lap: search_ban's door detection on Angband 99F/100F, with this
    floor visit's memory of the covered places (owner 2026-11-23 「サーチ禁止。必要なら感知」)."""
    return door_means_key(policy, snapshot, _memory(policy, snapshot), _routes(policy, snapshot))


def _door_search_key(policy, snapshot: Snapshot, memory: Memory, routes: dict) -> str | None:
    """This decision's part of the secret door search (the module docstring), else None."""
    if search_ban.banned(snapshot):
        return None  # 99F/100F: the door detections of door_means_key only (search_ban)
    ends = _dead_ends(policy, snapshot, routes)
    spots, uncovered = [], set()
    if not door_means_held(policy, snapshot):
        uncovered = _uncovered(policy, snapshot, memory, door_walls(policy, snapshot, routes))
        spots = [cell for cell in routes if cell not in ends and _beside(cell, uncovered)]
    # Ground no walkable cell covers is searched toward at once, once for each reach.
    toward = (memory.unreached, len(routes)) if memory.unreached else None
    # With no means the sweep's walk keeps one lap going until the floor is given up, so a
    # complete coverage is what brings the round (the module docstring).
    swept = no_means(policy, snapshot) and memory.sweeps.count > memory.door_sweep
    if not memory.door_search and (memory.laps - memory.door_lap >= DOOR_SEARCH_LAPS or swept
                                   or toward not in (None, memory.toward_done)):
        memory.door_lap, memory.door_search = memory.laps, True
        memory.door_sweep = memory.sweeps.count
        for cell in (*ends, *spots):
            policy._forget_wall_search(cell)
    if not memory.door_search:
        return None
    power = me_powers.power_key(policy, snapshot, me_powers.SECRET_SEARCH)
    if power is not None:
        return power
    left = [cell for cell in ends if policy._undersearched_walls(cell)]
    if not left:
        # The dead ends first (the likelier place), then the walls a door can be in: a grid
        # beside one whose search rounds are not spent, from there or a neighbour.
        left = [cell for cell in spots
                if policy._search_counts[(cell.y, cell.x)] < policy._secret_search_limit()
                and any(policy._wall_search_counts[(wall.y, wall.x)] < policy._secret_search_limit()
                        for wall in _beside(cell, uncovered))]
    if not left:
        memory.door_search, memory.toward_done = False, toward
        return None
    goal = min(left, key=lambda cell: (routes[cell][0], cell.y, cell.x))
    if goal != snapshot.player.position:
        return _walk_key(policy, snapshot, routes, goal, DOOR_REASON)
    policy._record_wall_search(goal)
    policy.last_reason = SEARCH_REASON
    return SEARCH_KEY


def loop_key(policy, snapshot: Snapshot) -> str | None:
    """The next step of the lap or of its door search, else None."""
    if not searching(policy, snapshot):
        return None
    walled_off = retreat_enclosure.walled_off_key(policy, snapshot)
    if walled_off is not None:
        return walled_off
    memory, routes = _memory(policy, snapshot), _routes(policy, snapshot)
    memory.walked = frozenset(routes)
    lock = locked_doors.pick_key(
        policy, snapshot, routes,
        lambda goal, reason: _walk_key(policy, snapshot, routes, goal, reason))
    if lock is not None:
        return lock
    cut_off, unsealed, between = _split(policy, snapshot)
    # Where the opener would dig toward the floor no walk reaches, the unexplored way toward it is
    # walked first (the coordinator 2026-11-21: walk, do not dig, toward a remembered room).
    if between and retreat_enclosure.can_open_toward(policy, snapshot, cut_off | unsealed):
        opening = _opening_toward(policy, snapshot, routes, unsealed, between)
        if opening is not None:
            return _walk_key(policy, snapshot, routes, opening, OPENING_REASON)
    if cut_off:
        opened = retreat_enclosure.open_toward_key(policy, snapshot, routes.keys(), cut_off)
        if opened is not None:
            return opened
    avoided = _avoided(policy, snapshot)
    past = _past_traps(policy, snapshot, routes, avoided)
    if past:
        crossed = retreat_enclosure.cross_toward_key(policy, snapshot, past, avoided)
        if crossed is not None:
            return crossed
    means = door_means_key(policy, snapshot, memory, routes)
    if means is not None:
        return means
    door = _door_search_key(policy, snapshot, memory, routes)
    if door is not None:
        return door
    if search_ban.banned(snapshot) and (sealed_pocket.sealed_region(policy, snapshot) is not None
                                        or closed_by_walking(policy, snapshot)):
        # No walk leaves the region and no search may open it here: no lap to make, only the melt
        # out (elsewhere the laps bring the door search round).  n1-a life-550 (Angband 99F,
        # 2026-12-27): 8 steps over 5 cells, again and again until the loop detector stopped it.
        # The same where a whole lap proved the region closed (``closed_by_walking``).
        return sealed_pocket.key(policy, snapshot)
    if memory.stops and any(memory.stop_radius.values()):
        wait = _redetect_wait(policy, snapshot, memory, _lap_left(policy, snapshot, memory))
        if wait:
            return _redetect_wait_key(policy, wait)
    goal = _next_goal(policy, snapshot, memory, routes)
    if goal is None:
        goal = _sweep_goal(policy, snapshot, memory, routes)
    if goal is None:
        memory.laps += bool(memory.stops)
        # The lap walked whole (not one whose stops a teleport left behind), and what it could not
        # reach.
        walked, short = bool(memory.stops) and memory.seen.issuperset(memory.stops), memory.unreached
        stops = _draw(policy, snapshot, memory, routes)
        if search_ban.banned(snapshot) and walked and short and memory.unreached >= short:
            memory.closed = memory.walked
            memory.stops, memory.seen, memory.goal = (), set(), None
            return sealed_pocket.key(policy, snapshot)
        # One stop: all the ground is in sight of one place, so there is nothing to circle.
        # The last lap's goal is spent with it: a goal kept would outlive the redraw and be
        # walked to again, though the player stands on it (n1-b life-332, 11-07 00:25).
        memory.stops, memory.seen, memory.goal = (stops if len(stops) > 1 else ()), set(), None
        goal = _next_goal(policy, snapshot, memory, routes)
    memory.goal = goal
    return None if goal is None else _walk_key(policy, snapshot, routes, goal, LOOP_REASON)


def _count_sweep(policy, snapshot: Snapshot, memory: Memory) -> None:
    """Count a complete coverage (search_coverage.Sweeps), kept in the floor's ledger."""
    sweeps = memory.sweeps
    casts = [cast for cast in _cast_centres(policy, snapshot, memory, since=sweeps.start_turn)]
    if memory.walked is None and no_means(policy, snapshot):
        return  # loop_key has not walked yet: nothing to measure the ground by
    sweeps.update(sweep_grids(policy, snapshot, memory.walked or ()), casts, snapshot.turn)
    ledger = getattr(policy, "_exploration_ledger", None)
    if ledger is not None and ledger.floor_key == snapshot.floor_key:
        ledger.search_sweep_turn, ledger.search_sweeps = sweeps.start_turn, sweeps.count


def coverage_given_up(policy, snapshot: Snapshot) -> bool:
    """A runtime RANDOM quest floor whose grids were covered SWEEPS_TO_GIVE_UP times without the
    target seen (the module docstring): a release of the exit lock."""
    if snapshot.in_town or not policy._on_random_quest_floor(snapshot):
        return False
    return _memory(policy, snapshot).sweeps.count >= SWEEPS_TO_GIVE_UP


def observe(policy, snapshot: Snapshot) -> None:
    """Every decision: note what the player's place covers, and settle the last use of a
    carried device."""
    if searching(policy, snapshot):
        searched = _memory(policy, snapshot)
        unseen = hunt_target.unseen_race(policy, snapshot) is not None
        for y, x, reach in _reach_now(policy, snapshot):
            searched.cover.note(Position(y, x), reach)
            if unseen:
                searched.sweeps.cover.note(Position(y, x), reach)
        if unseen:
            if not searched.sweeps.start_turn:
                searched.sweeps.start_turn = snapshot.turn  # the first coverage begins with the mode
            _count_sweep(policy, snapshot, searched)
    memory = getattr(policy, MEMORY, None)
    if (memory is None or memory.floor != snapshot.floor_key or memory.pending is None
            or snapshot.turn == memory.pending[0]):
        return
    turn, position, radius = memory.pending
    shown, memory.pending, memory.pending_shows = memory.pending_shows, None, MONSTERS
    if game_messages.shows(snapshot.messages, area_mapping.FAILED):
        memory.failed[position] = memory.failed.get(position, 0) + 1
        return
    if shown in (DOORS, BOTH):
        memory.door_casts.append((position, radius))
    if shown in (MONSTERS, BOTH):
        memory.casts.append((position, radius, turn))


def _carried_detection(snapshot: Snapshot, flags: frozenset):
    held = {(item.tval, item.sval): item for item in reversed(snapshot.inventory)}
    for kind_key, (kind, effect) in CARRIED_DETECTION.items():
        item = held.get(kind_key)
        if (item is not None and hunt_target.REVEALS[effect](flags)
                and area_mapping.device_ready(item, kind)):
            return item, kind
    return None


def detection_key(policy, snapshot: Snapshot) -> str | None:
    """A carried device that can show the unseen target, when the spacing allows it."""
    if not searching(policy, snapshot):
        return None
    race = hunt_target.unseen_race(policy, snapshot)
    if race is None or not area_mapping.device_usable_now(policy, snapshot):
        return None
    flags = hunt_target.race_flags(policy, race)
    carried = _carried_detection(snapshot, flags)
    memory, here = _memory(policy, snapshot), snapshot.player.position
    if carried is None or memory.failed.get(here, 0) >= me_powers.FAILURES_PER_PLACE:
        return None
    earlier = [*memory.casts, *me_powers.revealing_casts(policy, snapshot, flags)]
    if not me_powers.redetect_due(snapshot, here, earlier) and not cast_stop_due(policy, snapshot):
        return None
    used = reserved_item_command(policy, snapshot, carried[1], carried[0])
    if used is None:
        return None
    policy.last_reason = DETECT_REASON
    memory.pending = (snapshot.turn, here, me_powers.map_radius(policy, snapshot))
    # detect_all discloses the doors too (spells-detection.cpp).
    memory.pending_shows = BOTH if carried[1] == "rod" else MONSTERS
    return used
