"""A recall landing on a dungeon's last floor whose guardian is T1 is no destination.

Owner 2026-11-10 (the n1-b life-367 report's P3, verbatim): 「守護者が T1 の最下層は、*破壊* の
有無に関係なく帰還先にしない。」  n1-b recalled to the Mountain 50F, its last floor, 116 times in a
day; 大鷲王『ソロンドール』 (speed +35, summons) is placed there on every generation and read T1,
so the sensed-T1 leave ended dive after dive.

The guardian floor is the dungeon's ``max_depth`` (DungeonDefinitions final_floor.guardian, placed
by the game on the last floor), until the dungeon is conquered.  Its tier is the threat tiers'
reading (threat_tiers ``tiered``, contact=True, the hunted guardian's reading in
hunt_target._guardian_beatable) on the duel board ``_guardian_fight_viable`` builds: the race's
static data (lib/edit/MonraceDefinitions.jsonc, fair play), adjacent, at its average HP, against
the player at full HP with the pack as it is.  Only T1 refuses: an undecided reading (the
projection's cost cap) is not T1.

Askers: the recall landing checks (policy ``_recall_landing_guardian_blocked``, so the voluntary
recall, the guardian valve's Angband and every alternate that asks ``_recall_destination_safe``)
and the alternates' own landing check (policy_helpers ``_fallback_landing_allowed``); the
deepest-that-fits rule (owner 2026-11-10 「収まる中で一番深い所へ」) then picks among the rest.
"""

from __future__ import annotations

from dataclasses import replace

from hengbot.item_reservation import decision_memo
from hengbot.model import GridState, MonsterState, Position


def race_duel(policy, snapshot, race_id: int, label: str):
    """(the duel board, the stand-in) of ``race_id`` alone: the race's static data
    (MonraceDefinitions, fair play), adjacent, at its average HP, against the player at full HP
    with the pack as it is; None for a race the knowledge lacks.  ``label`` names the stand-in
    (``label:race``).  The guardian's landing (``guardian_tier``) and the random-quest target
    judged on arrival (hunt_target ``_judge_quest_race``) read it."""
    knowledge = policy._monrace_knowledge.get(race_id)
    if knowledge is None:
        return None
    hp = knowledge.average_hp or knowledge.max_hp
    player_position, target_position = Position(10, 10), Position(10, 11)
    monster = MonsterState(
        index=-race_id, position=target_position, hp=hp, max_hp=hp, distance=1,
        friendly=knowledge.friendly, pet=False, speed=knowledge.speed,
        name=f"{label}:{race_id}", race_id=race_id,
        can_summon=knowledge.can_summon, level=knowledge.level,
        max_melee_damage=knowledge.max_melee_damage,
        max_ranged_damage=knowledge.max_ranged_damage, can_multiply=knowledge.can_multiply)
    grids = {
        player_position: GridState(player_position, True, True, False, False, False, False, False),
        target_position: GridState(target_position, True, True, False, True, False, False, False),
    }
    board = replace(snapshot, player=replace(snapshot.player, position=player_position,
                                             hp=snapshot.player.max_hp),
                    grids=grids, visible_monsters=[monster], detected_monsters=[], store=None)
    return board, monster


def _duel(policy, snapshot, info):
    return race_duel(policy, snapshot, info.guardian_id, "guardian")


def guardian_tier(policy, snapshot, info) -> str | None:
    """The tier of ``info``'s guardian alone at contact on the duel board, else None."""
    def compute():
        from hengbot import threat_tiers

        duel = _duel(policy, snapshot, info)
        if duel is None:
            return None
        board, guardian = duel
        # The tier alone (threat_tiers ``tier_alone``): the escape means never enter the tier, and
        # reading them here asked this guardian's tier again through the Teleport Level means
        # (deep_fall_guard ``guardian_floor_below``, n1-e life-022 2026-12-20).
        return threat_tiers.tier_alone(policy, board, [guardian], contact=True)
    return decision_memo(policy, "guardian_landing.tier", snapshot, info.id, compute)


def t1_landing(policy, snapshot, dungeon_id: int, depth: int) -> bool:
    """``depth`` of ``dungeon_id`` is its unconquered last floor and the guardian there is T1."""
    from hengbot import threat_tiers

    info = policy._dungeon_knowledge.get(dungeon_id)
    return bool(
        info is not None
        and info.guardian_id > 0
        and info.max_depth > 0
        and depth >= info.max_depth
        and dungeon_id not in snapshot.conquered_dungeon_ids
        and guardian_tier(policy, snapshot, info) == threat_tiers.T1
    )


# The climb landing on a pinned guardian floor (supervisor 2026-12-20, n1a-550-unlock-1220 A(2)),
# an unlock of last resort.  {dungeon: PLANNED once the town end's dive picked its climb landing
#  (town_end_dive ``key``) | OPEN while that dive stands in the dungeon | FAILED once the dive came
#  back to town with the dungeon still pinned}.  PLANNED and OPEN are the attempt in progress
# (``attempting``): only then is the guardian floor a climb floor and the reset answered.  A FAILED
# dungeon is not admitted for the rest of that town visit and again after a dive elsewhere
# (``observe_climb``).
CLIMB_ATTEMPTS = "_guardian_climb_attempts"
PLANNED, OPEN, FAILED = "planned", "open", "failed"


def attempting(policy, dungeon_id: int) -> bool:
    """A climb landing of ``dungeon_id`` this bot planned is in progress (PLANNED or OPEN)."""
    return (getattr(policy, CLIMB_ATTEMPTS, None) or {}).get(dungeon_id) in (PLANNED, OPEN)


def plan(policy, dungeon_id: int) -> None:
    """The town end's dive picked ``dungeon_id``'s climb landing (town_end_dive ``key``)."""
    attempts = dict(getattr(policy, CLIMB_ATTEMPTS, None) or {})
    attempts[dungeon_id] = PLANNED
    setattr(policy, CLIMB_ATTEMPTS, attempts)


def climb_landing(policy, snapshot, dungeon_id: int, depth: int) -> bool:
    """A recall landing on ``dungeon_id``'s guardian floor admitted only to climb at once to the
    floor above, where Word of Recall resets the saved depth (dive_floor ``observe_recall_reset``).

    Supervisor 2026-12-20 (n1a-550-unlock-1220 A(2), in-game decision under the owner's 2026-12-15
    delegation): n1-a life-550's Dark cave, Castle and Mountain were saved on their guardian
    floors (refused: T1 or a guardian the kit cannot pass), the Scroll of Reset Recall that opens
    them is a Black Market or floor find (reset_recall), and the town end's dive sent the Lv48
    character to the conquered Orc cave 23F.  Admitted when:

    - the dungeon is pinned on that floor with an admissible floor above (reset_recall
      ``pinned_above``) and ``depth`` is that guardian floor;
    - no carried Scroll of Reset Recall sets it instead (reset_recall ``key``, the preferred way);
    - the permanent max HP covers the guardian's next-action p95 on the duel board
      (``race_duel``, threat_tiers ``tiered``): the guardian is placed anywhere on the floor,
      awake (monster-generator.cpp alloc_guardian, no PM_ALLOW_SLEEP);
    - no attempt failed in this town visit (``CLIMB_ATTEMPTS``).

    The game (C:/hengband/src): the recall lands at a random place (FloorChangeMode RANDOM_PLACE);
    every cave floor has one or two up stairs (cave-generator.cpp:189, a floor without them is
    generated again); Teleport Level always goes up from the last floor (spells-world.cpp)."""
    from hengbot import reset_recall  # import cycle
    info = policy._dungeon_knowledge.get(dungeon_id)
    if info is None or info.guardian_id <= 0 or depth != info.max_depth:
        return False
    if reset_recall.pinned_above(policy, snapshot, dungeon_id) is None:
        return False
    if (reset_recall.carried(snapshot) is not None
            and reset_recall.target(policy, snapshot) is not None):
        return False
    if (getattr(policy, CLIMB_ATTEMPTS, None) or {}).get(dungeon_id) == FAILED:
        return False
    return hp_covers_guardian(policy, snapshot, info)


def hp_covers_guardian(policy, snapshot, info) -> bool:
    """The permanent max HP is at least the guardian's next-action p95 on the duel board."""
    def compute():
        from hengbot import threat_tiers

        duel = _duel(policy, snapshot, info)
        if duel is None:
            return False
        board, guardian = duel
        p95 = threat_tiers.tiered(policy, board, [guardian], contact=True).next_action_p95
        return p95 is not None and snapshot.player.max_hp >= p95
    return decision_memo(policy, "guardian_landing.hp_covers", snapshot, info.id, compute)


def climb_floor(policy, snapshot, floor_key) -> bool:
    """``floor_key`` is the last floor of a dungeon whose guardian floor no Word of Recall may land
    on (policy ``_recall_landing_guardian_blocked``) while this bot's climb landing of it is in
    progress (``attempting``): it is climbed from (dive_floor ``climbing_floor``).  An arrival
    there any other way (a trap door, the stairs, a Teleport Level) keeps the
    guardian-kit-insufficient return (coordinator 2026-12-20: last resort only)."""
    if not floor_key or floor_key[1] <= 0 or floor_key[2] != 0:
        return False
    if not attempting(policy, floor_key[0]):
        return False
    info = policy._dungeon_knowledge.get(floor_key[0])
    return bool(info is not None and info.guardian_id > 0 and floor_key[1] >= info.max_depth
                and policy._recall_landing_guardian_blocked(snapshot, floor_key[0], floor_key[1]))


def reset_hold(policy, snapshot):
    """(dungeon, shallowest, deepest) on whose floors the reset-recall question is answered y
    (dive_floor ``observe_recall_reset``): the floor stood on is above the guardian floor of a
    dungeon pinned there (reset_recall ``pinned_above``), else None."""
    from hengbot import reset_recall  # import cycle
    floor_key = getattr(snapshot, "floor_key", None)
    if getattr(snapshot, "in_town", False) or not floor_key or floor_key[1] <= 0:
        return None
    if not attempting(policy, floor_key[0]):
        return None
    above = reset_recall.pinned_above(policy, snapshot, floor_key[0])
    if above is None or floor_key[1] > above:
        return None
    info = policy._dungeon_knowledge.get(floor_key[0])
    return (floor_key[0], info.min_depth, above)


def observe_climb(policy, snapshot, *, returned: bool) -> None:
    """Every board: a planned attempt opens in its dungeon; the first town board back from a dive
    (``returned``) ends an attempt in progress -- failed while the dungeon is still pinned (not
    admitted again in this town visit), dropped once it is not; a dungeon board elsewhere drops
    the other dungeons' entries (a failed one is admitted again after it)."""
    from hengbot import reset_recall  # import cycle
    attempts = dict(getattr(policy, CLIMB_ATTEMPTS, None) or {})
    if not attempts:
        return
    if snapshot.in_town:
        if not returned:
            return
        for dungeon_id, state in list(attempts.items()):
            if state in (PLANNED, OPEN):
                if reset_recall.pinned_above(policy, snapshot, dungeon_id) is None:
                    del attempts[dungeon_id]
                else:
                    attempts[dungeon_id] = FAILED
    elif snapshot.dungeon_level > 0:
        here = snapshot.floor_key[0]
        attempts = {dungeon_id: (OPEN if state == PLANNED else state)
                    for dungeon_id, state in attempts.items() if dungeon_id == here}
    setattr(policy, CLIMB_ATTEMPTS, attempts or None)
