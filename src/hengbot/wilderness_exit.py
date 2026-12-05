"""Whether an up staircase leaves the dungeon for the open wilderness.

Going up from a floor whose ``dun_level - climb`` is below the dungeon's
``mindepth`` lands on the surface (src/floor/floor-leaver.cpp:335-338) at the
dungeon's entrance tile (``exit_to_wilderness``).  That tile is a town only
for a dungeon entered from a town (Yeek cave, Outpost); for every other
dungeon such a '<' puts the player in the wilderness, which the bot must
never enter -- it returns to town by recall (live 2026-10-02 11:50: Castle
20F, ``status-threat:stairs``).

An up shaft climbs two floors (STAIRS + SHAFT terrain, FloorChangeMode::SHAFT,
``move_num *= 2``), so on the floor below the top it lands on the surface too
(輪6, #47, n1-c life-059: the '<' on 鉄獄2階 [5,62] was SHAFT_UP).
"""

from hengbot.stair_destination import SHAFT_TERRAIN_IDS, stair_floors  # noqa: F401

# src/floor/wild.cpp change_wild_mode: an awake hostile monster within
# MAX_PLAYER_SIGHT (seen or not) refuses the global map without a turn.
GLOBAL_MAP_REFUSED_MESSAGES = (
    "敵がすぐ近くにいるときは広域マップに入れない！",
    "You cannot enter global map, since there are some monsters nearby!",
)


MAX_PLAYER_SIGHT = 20  # src/system/gamevalue.h, the range change_wild_mode refuses for


def global_map_refused(snapshot) -> bool:
    """Whether this board reports the refused '<' to the global map."""
    return any(message.startswith(GLOBAL_MAP_REFUSED_MESSAGES)
               for message in snapshot.messages)


# Every way the game refuses '<' on a surface map, each without a turn: the ambush flag and food
# below PY_FOOD_WEAK (src/io/input-key-processor.cpp:326-333, ahead of change_wild_mode), then an
# awake hostile within MAX_PLAYER_SIGHT (src/floor/wild.cpp:689-696).  ``refusal`` is the one answer
# to "will '<' (or did it) fail here, and why"; tests/test_wilderness_refusal_1203.py checks the
# table against the game source and that no refused '<' is sent again unchanged.
EAT_REASON = "wilderness:eat"
AMBUSH = "ambush"
HUNGER = "hunger"
MONSTERS = "monsters"
REFUSAL_MESSAGES = {
    AMBUSH: ("襲撃から逃げるにはマップの端まで移動しなければならない。",
             "To flee the ambush you have to reach the edge of the map."),
    HUNGER: ("その前に食事をとらないと。", "You must eat something here."),
    MONSTERS: GLOBAL_MAP_REFUSED_MESSAGES,
}
# bot-json-output.cpp food_state: "weak" and "fainting" are exactly food < PY_FOOD_WEAK.
REFUSING_FOOD_STATES = frozenset({"weak", "fainting"})


def refusal(snapshot) -> str | None:
    """Why '<' to the global map is refused on this surface board, None when it is not.

    Hunger is read from the board (the food state predicts it before a '<' is wasted); the ambush
    flag and the unseen monster are not exported, so they are read from this board's refusal.
    """
    if snapshot.player.food_state in REFUSING_FOOD_STATES:
        return HUNGER
    for kind, messages in REFUSAL_MESSAGES.items():
        if any(message.startswith(messages) for message in snapshot.messages):
            return kind
    return None


def meal_key(policy, snapshot, reason: str) -> str | None:
    """Eat on the surface before '<' or a global-map step; None with nothing to eat or no need.

    A global-map step costs 132 player turns of digestion (zul_trip.GLOBAL_STEP_PLAYER_TURNS), and
    on becoming weak the game drops the player onto a local map (digestion-processor.cpp:202),
    where '<' is refused until the player has eaten (input-key-processor.cpp:331).  So the surface
    eats while hungry and, an ordinary eater, on to full before the trip (meal.due before_global,
    supervisor 2026-12-03); the bite is the meal's (policy._find_edible, meal.choose).
    """
    from hengbot import meal
    if not meal.due(policy, snapshot, before_global=True):
        return None
    food = policy._find_edible(snapshot) if snapshot.player.hungry else meal.choose(snapshot)
    if food is None:
        return None
    from hengbot.item_reservation import reserved_item_command
    policy.last_reason = reason
    return reserved_item_command(policy, snapshot, "eat", food)


# lib/edit/TerrainDefinitions.jsonc id 97 MOUNTAIN: WALL + CAN_FLY, no MOVE.  src/grid/grid.cpp:1100
# player_can_enter admits CAN_FLY terrain to a levitating player, so a mountain tile's local map
# (the global walk crosses '^' levitating) is ground for it; the board's ``passable`` reads MOVE only.
MOUNTAIN_TERRAIN_ID = 97


def levitates(snapshot) -> bool:
    from hengbot import ability_sources
    return ability_sources.has_ability(snapshot.player, "levitation")


def edge_step_open(snapshot, grid, levitation: bool) -> bool:
    """Whether a step toward a local map's edge may try ``grid`` (None: not on the board).

    Unseen ground is tried (a bump teaches the wall; the step's own board answers); a known cell is
    open when the game lets the player enter it (grid.cpp player_can_enter: MOVE, or a mountain
    while levitating), and no monster stands on it.  The one answer of every edge walk on the
    surface (policy_supply._wilderness_edge_key, zul_trip._edge_heading_key).
    """
    if grid is None:
        return True
    if grid.has_monster:
        return False
    return not grid.known or grid.passable or (levitation and grid.terrain_id == MOUNTAIN_TERRAIN_ID)


def perceived_awake_hostiles(snapshot) -> list:
    """The awake hostile monsters the player sees or senses (telepathy, detection).

    change_wild_mode skips the asleep and the non-hostile ones (pets, friendlies).
    """
    perceived = {monster.index: monster
                 for monster in (*snapshot.detected_monsters, *snapshot.visible_monsters)}
    return [monster for monster in perceived.values() if monster.hostile and not monster.asleep]


def refuses_from(cell, monsters) -> bool:
    """Whether one of ``monsters`` is within MAX_PLAYER_SIGHT of ``cell`` by its ``cdis``."""
    from hengbot.policy_combat import CombatMixin
    return any(CombatMixin._monster_cast_distance(cell, monster.position) <= MAX_PLAYER_SIGHT
               for monster in monsters)


def up_stairs_exit_to_wilderness(floor_key, dungeon_knowledge, wilderness_map, grid=None) -> bool:
    """Whether '<' on ``grid`` (an ordinary staircase when None) reaches the wilderness.

    Unknown floor, dungeon or map answers False (the previous behaviour).
    """
    if not entrance_is_wilderness(floor_key, dungeon_knowledge, wilderness_map):
        return False
    return floor_key[1] - stair_floors(grid) < dungeon_knowledge[floor_key[0]].min_depth


def entrance_is_wilderness(floor_key, dungeon_knowledge, wilderness_map) -> bool:
    """Whether this dungeon's top leads to the wilderness instead of a town.

    Then no staircase walk from any of its floors ends in town: it would only
    reach the top floor and read Recall there (loop 3, #47).
    Unknown floor, dungeon or map answers False (the previous behaviour).
    """
    if floor_key is None:
        return False
    dungeon_id, level, _quest = floor_key
    if dungeon_id <= 0 or level <= 0:
        return False
    info = dungeon_knowledge.get(dungeon_id)
    if info is None or wilderness_map is None:
        return False
    y, x = getattr(info, "wild_y", None), getattr(info, "wild_x", None)
    if y is None or x is None:
        return False
    rows = wilderness_map.rows
    cell = rows[y][x] if 0 <= y < len(rows) and 0 <= x < len(rows[y]) else ""
    return not (cell.isdigit() and cell != "0")
