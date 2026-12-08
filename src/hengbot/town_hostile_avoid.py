"""Keep the town errands away from a hunter the character cannot beat (n1-b life-437, 2026-12-08).

n1-b life-437 (Mindflayer Magic-Eater CL30, HP 349, bot-fd23481c9) died in the Outpost on turn
10595948 (2026-12-08 17:53) to 白衣の高位修行僧 (race 1173: level 38, speed +10, 47d17 HP, four
SUPERHURT blows), which wandered the town.  Four times the bot walked its store errand straight at
the visible, awake monk: the travel to the Alchemist stopped on every step (the monk's moves in
view disturb it, core/disturbance.cpp), and the store-entry wait re-sent the same travel
(``store:entry-interrupted-replan``) on each board from distance 18 down to 1; only a monk beside
the player was answered (a Teleportation scroll), and after the rest the next ``shop:travel`` went
back the same way.  The re-sent travel was no waste of decisions (each board stood one cell further
on, as a walk would); its direction was the fault.  The store-entry wait runs before every survival
rung of the decision, and the town has no threat tiers (``threat_tiers.acts_here`` is a dungeon
floor's), so nothing read the approaching monk until it struck.

Supervisor 2026-12-08: a visible awake hostile in town that the character cannot beat is answered
before any travel, store entry or recovery, while it is still at a distance.  The answer here
(``key``, called before the store-entry wait in ``_choose_key``):

- A *hunter* is a visible awake hostile on the town's surface that the town's one duel reading
  calls unbeatable (``TownMixin._town_monster_unbeatable``, the reading the town hunt and the town
  last stand use; ranged attacks counted).  A beatable one is left to the town's fight rules.
- Within reach (it can stand beside the player before the player's next action: distance - 1 at
  most its p95 action count, ``action_count.p95``): the store-entry wait and the travel are
  released, and the decision's survival rungs answer (the escape order: Teleportation and the
  rest), as they did whenever the wait did not take the board.
- Farther, while the store visit's entrance is reached first (no cell of the walk is within its
  reach by the time the player stands there; inside a building it cannot strike): the errand goes
  on unchanged.
- Farther and approaching (its distance shrank since the last board it was seen on, remembered for
  the visit), with the walk not safe: the errand's store is unavailable for this visit (its
  attempted latch, as an approach that cannot reach it), the store-entry wait and travel are
  released, and the visit ends by the departure the town end already allows
  (``force_visit_departure``, with the town end's waiver of adequate top-ups; a required leaf
  keeps its own path, mining or its rescue).  No key from it leaves the decision to the ordinary
  rungs, with the latch keeping the walk off that store.

No halt is added here (MAINTAINABILITY.md rule 2).
"""

from __future__ import annotations

from hengbot import action_count, goal_route
from hengbot.policy_types import StoreVisitPhase

# The visit's memory of the hunters seen: (visit epoch, {monster index: (race, distance, hunting)}).
MEMORY = "_town_hunters"
# The forced departure's cause and the store latch's site label.
CAUSE = "town-hostile-unbeatable"


def _surface(snapshot) -> bool:
    return (snapshot.town_flag is True and snapshot.dungeon_level == 0
            and snapshot.store is None and not snapshot.player.recalling)


def hunters(policy, snapshot) -> list:
    """The visible awake hostiles on the town's surface that the character cannot beat."""
    if not _surface(snapshot):
        return []
    return [monster for monster in snapshot.visible_monsters
            if monster.hostile and not monster.asleep
            and policy._town_monster_unbeatable(snapshot, monster)]


def _speed(monster) -> int:
    # MonsterEntity::get_temporary_speed: +10 hasted, -10 slowed.
    return monster.speed + (10 if monster.fast else 0) - (10 if monster.slow else 0)


def _actions(policy, snapshot, monster) -> int:
    """Its p95 actions before the player's next action (one move each)."""
    return max(1, action_count.p95(policy, _speed(monster), snapshot.player.speed))


def within_reach(policy, snapshot, monster) -> bool:
    return monster.distance - 1 <= _actions(policy, snapshot, monster)


def _remember(policy, snapshot, seen) -> dict:
    """The visit's memory, updated with this board's hunters; returns {index: hunting}."""
    epoch, memory = policy.__dict__.get(MEMORY) or (None, {})
    if epoch != policy._town_visit_epoch:
        memory = {}
    for monster in seen:
        race, distance, hunting = memory.get(monster.index, (monster.race_id, None, False))
        if race != monster.race_id:
            distance, hunting = None, False
        hunting = hunting or (distance is not None and monster.distance < distance)
        memory[monster.index] = (monster.race_id, monster.distance, hunting)
    policy.__dict__[MEMORY] = (policy._town_visit_epoch, memory)
    return {index: entry[2] for index, entry in memory.items()}


def _walk_reached_first(policy, snapshot, goal, seen) -> bool:
    """Whether the player stands on ``goal`` before any hunter can stand beside a cell of the walk
    (cell ``i`` of the walk is where the player stands after ``i`` actions; each hunter moves its
    p95 count an action).  No walk known is no proof."""
    if goal is None:
        return False
    path = _path(policy, snapshot, goal)
    if path is None:
        return False
    for monster in seen:
        moves = _actions(policy, snapshot, monster)
        for step, cell in enumerate(path[:-1], start=1):
            if cell.distance_to(monster.position) - 1 <= moves * step:
                return False
    return True


def _path(policy, snapshot, goal):
    """The walk to ``goal`` (the town walk's own BFS, ``goal_route.nearest_goal_path``)."""
    found = goal_route.nearest_goal_path(
        policy, snapshot, lambda grid: grid.position == goal, set())
    return None if found is None else found[0]


def _release_entry(policy) -> None:
    """Release the store-entry wait and the native travel (as the interrupted entry does)."""
    policy._store_entry_posted_owner = None
    if policy._store_visit is not None:
        policy._store_visit.transition(StoreVisitPhase.APPROACHING)
    policy._release_town_travel_claim("town-travel:" + CAUSE)
    policy._town_travel_state = None


def key(policy, snapshot) -> str | None:
    """The answer to a hunter in town (module docstring), or None for the ordinary decision."""
    seen = hunters(policy, snapshot)
    if not seen:
        return None
    hunting = _remember(policy, snapshot, seen)
    if any(within_reach(policy, snapshot, monster) for monster in seen):
        _release_entry(policy)
        return None
    visit = policy._store_visit
    goal = getattr(visit, "goal", None) if visit is not None else None
    if goal is not None and _walk_reached_first(policy, snapshot, goal, seen):
        return None
    if not any(hunting.get(monster.index) for monster in seen):
        return None
    if visit is not None:
        policy._set_town_store_attempted(visit.store_type, snapshot.turn, CAUSE)
        policy._town_visit_ledger.approach_fails[visit.store_type] += 1
    _release_entry(policy)
    if visit is not None:
        policy._close_store_visit(CAUSE)
    return policy.force_visit_departure(snapshot, CAUSE, waive_top_ups=True)
