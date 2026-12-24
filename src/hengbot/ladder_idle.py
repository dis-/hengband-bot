"""The idle layer of the dungeon ladder (dungeon_ladder.LADDER, layer "idle").

``HengbotPolicy._decide`` asks this layer last, below the descent (ladder_descent).  Eating,
the hunt, the stuck escape and the sealed pocket, the oscillation probe, searching and the
breakout's frontier, the exploration and its probes, the secret-wall search, the walled loot's
melt, the kill quest's regeneration, the way up when stuck, the blocking never-moving monster, and the idle fallback.
The rungs are asked top-down and the first answer wins, as in ``_decide``; the last layer, it
always answers (the idle fallback's entry, None included), and ``_decide`` returns that answer.
scripts/dungeon_ladder_lint.py reads the rows here (dungeon_ladder.LAYER_MODULES), so the table
still states this order.

``here`` is ``_decide``'s cell under the player, computed once above the rest layer and passed
in unchanged, by name.
"""
from __future__ import annotations

from hengbot import damaging_ground, door_detect_cover, engagement_avoid_seal, explored_floor, fled_floor_stairs, goal_route, immobile_ranged_kill, me_powers, quest_target_search, retreat_enclosure, sealed_loot, sealed_pocket, search_ban
from hengbot.item_reservation import reserved_item_command
from hengbot.policy_constants import NEIGHBOR_OFFSETS, SEARCH_KEY, STUCK_ESCAPE_LIMIT, UP_STAIRS_KEY
from hengbot.town_terminal import town_end_key


def leaves_floor_by(policy, snapshot, grid, *, allow_descent: bool, exit_locked: bool) -> bool:
    """``grid`` is a stair the stuck ladder takes off this floor (the walk to the known stairs
    below, deep_stairs, and sealed_pocket's "a stair is a way out"): an up stair the ascent takes,
    or, with ``allow_descent`` (not ``_descent_is_blocked``), a down stair the descent takes
    (``_is_descent_target``: not the stair back to a floor an escape left, fled_floor_stairs);
    none while an active quest locks the floor's exits (``exit_locked``).  The up stair is the
    one up-stair answer (policy ``_is_upstairs_target``): not the stair back to a floor an escape left
    either (coordinator 2026-12-17: after the quiet way back down from n1-b life-459's 87F pack,
    the stuck ascent would take the arrival's up stair into the same pack)."""
    return not exit_locked and (
        policy._is_upstairs_target(snapshot, grid)
        or (allow_descent and policy._is_descent_target(snapshot, grid)))


def remembered_exit_stairs(policy, snapshot) -> set:
    """The remembered stairs (out of view too) the stuck ladder takes off this floor: policy
    ``_remembered_stair_goals`` on ``leaves_floor_by``'s terms -- the descent only when not
    ``_descent_is_blocked``, and none while an active quest locks the floor's exits
    (``_floor_navigation_exit_locked``).  The way-on readers (engagement_avoid_seal,
    immobile_ranged_kill) read it, so a stair no walk may take is no way on for any of them
    (coordinator 2026-12-15, los-readers-1215, after n1-d life-011: two readers of "is this stair
    a way off the floor" disagreed and the bot paced a pocket)."""
    if policy._floor_navigation_exit_locked(snapshot):
        return set()
    return {position for position in policy._remembered_stair_goals(
                snapshot, not policy._descent_is_blocked(snapshot))
            if not fled_floor_stairs.leads_back(policy, snapshot, position)}


def key(policy, snapshot, *, strategic_hostiles, physical_hostiles, here):
    """The idle layer's answer: the last layer, it always answers."""
    player = snapshot.player
    # 7. Eat when hungry and it is safe to do so.
    if player.hungry and not physical_hostiles:
        food = policy._find_edible(snapshot)
        if food is not None:
            policy.last_reason = "eat"
            return reserved_item_command(policy, snapshot, "eat", food)

    # 7. Opportunistic hunt for easy XP while no downstairs is in sight.
    step = policy._town_producer_entry("_hunt_step#3", lambda: policy._hunt_step(snapshot, strategic_hostiles))
    if step is not None:
        policy.last_reason = "hunt"
        policy._declare_monster(getattr(policy, "_hunt_step_target", None))
        return policy._town_producer_entry("_step_toward:hunt", lambda: policy._step_toward(snapshot, step), family="hunt")

    # 7b. Escape a walled-off floor. If we have spent STUCK_ESCAPE_LIMIT turns
    #     running only searching / breaking out / wandering here (no combat, no
    #     stairs, no new frontier — the streak is counted in _observe), the
    #     down-stairs are unreachable and supplies are fine, so the town-return
    #     never fires. Word-of-Recall out; the next dive regenerates the floor
    #     with reachable stairs. Checked BEFORE the search/explore cluster so it
    #     actually runs (those steps return before the old step-10 fallback).
    forgetting_maze = policy._is_forgetting_maze(snapshot)
    completed_forgetting_maze = policy._is_completed_forgetting_maze(snapshot)
    if (
        (
            policy._stuck_escape_streak >= STUCK_ESCAPE_LIMIT
            or policy._breakout_dig_floor == snapshot.floor_key
        )
        and policy._stuck_escape_permitted(
            snapshot, forgetting_maze, completed_forgetting_maze)
    ):
        escape = policy._stuck_escape_key(snapshot)
        if escape is not None:
            return escape

    # Sealed by the player's own *Destruction*: no search comes first (sealed_pocket).
    destroyed_pocket = sealed_pocket.after_destruction_key(policy, snapshot)
    if destroyed_pocket is not None:
        return destroyed_pocket

    # 8. If we are circling the same few tiles (frontiers whose unknown side
    #    the pathfinder can't reach), break out by stepping directly into an
    #    adjacent unknown tile to reveal it. Only when actually oscillating,
    #    so normal directed exploration is unaffected. Wall bumps are harmless
    #    and bounded by PROBE_LIMIT.
    if policy._is_oscillating():
        step = policy._town_producer_entry(
            "oscillating-probe", lambda: policy._probe_unknown_step(snapshot),
            family="explore")
        if step is not None:
            policy._release_explore_walk("explore-oscillating:probe")
            policy.last_reason = "probe"
            return policy._town_producer_entry("_step_toward", lambda: policy._step_toward(snapshot, step), family="explore")
        # A dead-end may be a SECRET door/passage the map can't show until we
        # search for it. Search this spot a few times before treating it as
        # truly closed — it is what breaks an otherwise-unescapable circle
        # (verified live: 's' a few times reveals the hidden corridor).
        # Secret doors/passages only exist in the dungeon; searching in town
        # is wasted turns, so never 's' there — fall straight through to a
        # move instead.
        here_key = (player.position.y, player.position.x)
        if (
            not snapshot.in_town
            and not forgetting_maze
            and policy._search_counts[here_key] < policy._secret_search_limit()
            and not damaging_ground.hurts_here(policy, snapshot)
            # A door detection that reached every grid around showed any secret door there
            # (door_detect_cover, owner 2026-11-25 「感知が届いた壁はサーチせず溶かして出る」).
            and not door_detect_cover.around_covered(policy, player.position)
        ):
            # Owner 2026-11-23 「99F 100Fはサーチ禁止。必要なら感知すること。」 (search_ban).
            if search_ban.banned(snapshot):
                detected = search_ban.detect_key(policy, snapshot)
                if detected is not None:
                    policy._release_explore_walk("explore-oscillating:detect")
                    return detected
            else:
                policy._search_counts[here_key] += 1
                policy._release_explore_walk("explore-oscillating:search")
                policy.last_reason = "search"
                return SEARCH_KEY
        # Once local probes and searches are exhausted, resume the committed
        # exploration planner. It can route across remembered, off-screen
        # floor to an older reachable frontier; choosing a local least-visited
        # neighbour first traps us in a fully-known room forever.  Not once that exploration has
        # stopped opening ground (explored_floor ``spent``, the explore rung's own answer below):
        # the walk is over there too, and the stuck count goes on to the escape.
        step = policy._town_producer_entry("_explore_step#1", lambda: policy._explore_step(snapshot))
        if step is not None and not explored_floor.spent(policy, snapshot):
            # A valid committed route means the oscillation was escaped. Drop
            # the stale stationary/search history now; otherwise it remains
            # "oscillating" for several more decisions and searches at every
            # waypoint until the recall escape threshold is reached.
            policy._recent.clear()
            policy._stuck_escape_streak = 0
            policy.last_reason = "breakout:seek-frontier"
            policy._declare_explore_goal()
            return policy._town_producer_entry("_step_toward:detectors", lambda: policy._step_toward(snapshot, step), family="detectors")
        # No reachable unexplored floor or frontier remains: the ladder
        # below owns the floor (secret walls, known stairs, the wander), and
        # the stuck streak reaches its escape.  A local wander here hid all
        # of that while the two-square confinement kept this branch alive
        # until the loop guard stopped the bot (n1-a life-474).  Town has no
        # wander: no owner answered, so the visit takes its declared end
        # (owner 2026-11-02).
        if snapshot.in_town:
            return town_end_key(policy, snapshot)
        # The engagement retreats' own vetoes (and the areas they guard)
        # enclose what is left of the floor: leave it now instead of
        # wandering among them until the loop detector stops the bot
        # (owner 2026-11-02 「避ける判断になるのであればループではなく迂回する
        # べき」; n1-c life-103).  Only when they do enclose it: a veto left
        # anywhere on the floor by an earlier retreat is no enclosure while
        # a walk avoiding every veto still reaches a frontier or a stair
        # (engagement_avoid_seal.encloses).  n1-c life-205 (dungeon 12 49F,
        # 2026-11-12 22:13): two vetoes 25+ cells away, 295 open frontiers
        # and two known down stairs, the explore found nothing at a searched
        # dead end and this read Recall at full HP with nothing in sight;
        # 16 of the life's ~105 returns that evening left this way.  The
        # ladder below (secret walls, known stairs, the wander and the
        # stuck streak) owns such a floor.
        if (policy._engagement_owned_avoid_cells
                and engagement_avoid_seal.encloses(policy, snapshot)
                and policy._stuck_escape_permitted(
                    snapshot, forgetting_maze, completed_forgetting_maze)):
            escape = policy._stuck_escape_key(snapshot)
            if escape is not None:
                return escape

    # Search a corridor dead-end before ordinary exploration routes us away.
    # This is opportunistic only: never detour toward a remote dead-end.
    if (
        not snapshot.in_town
        and snapshot.dungeon_level > 0
        and not forgetting_maze
        and policy._open_neighbor_count(snapshot, player.position) <= 1
        and policy._undersearched_walls(player.position)
        and not damaging_ground.hurts_here(policy, snapshot)
    ):
        # 99F/100F: a door detection where none has covered this dead end, else on to the
        # exploration below (search_ban, owner 2026-11-23 「サーチ禁止。必要なら感知」).
        if search_ban.banned(snapshot):
            detected = search_ban.detect_key(policy, snapshot)
            if detected is not None:
                return detected
        else:
            policy._record_wall_search(player.position)
            policy.last_reason = "search"
            return SEARCH_KEY

    # A released immobile-breeder plan is only an exploration fallback.
    # Ordinary combat, threat, loot, descent, and hunting owners above must
    # retain their normal priority when another mobile hostile is present.
    immobile_breeder_giveup = policy._town_producer_entry("_immobile_breeder_giveup_key", lambda: policy._immobile_breeder_giveup_key(snapshot))
    if immobile_breeder_giveup is not None:
        return immobile_breeder_giveup

    # 9. Explore toward the unknown (door- and edge-aware).
    step = policy._town_producer_entry("_explore_step#2", lambda: policy._explore_step(snapshot))
    if step is not None:
        # A floor the dive goes no deeper from is left by Word of Recall once its map has
        # stopped growing (explored_floor, owner 2026-11-17 「探索が済んだら帰還する」).
        explored_floor.note_explore(policy, snapshot)
        # Its remembered loot beyond every walk: the owner's way in first (sealed_loot, as on the
        # "nothing left" end below), then the read.
        if snapshot.floor_key[2] == 0 and not forgetting_maze:
            unreachable = explored_floor.unreachable_loot_key(policy, snapshot)
            if unreachable is not None:
                return unreachable
        explored = explored_floor.recall_key(policy, snapshot, exhausted=False)
        if explored is not None:
            return explored
        # A walk that has stopped opening ground ends as the walk with nothing left does: the
        # rungs below (explored_floor.spent, n1-b life-424's Orc cave 23F).
        if not explored_floor.spent(policy, snapshot):
            policy.last_reason = "explore"
            policy._declare_explore_goal()
            return policy._town_producer_entry("_step_toward", lambda: policy._step_toward(snapshot, step), family="explore")
    # Exploration outside an avoided immobile summoner's zone is spent:
    # leave by that owner's exits (its zone stays out of every route).
    summoner_exit = policy._town_producer_entry(
        "_immobile_summoner_exit_key",
        lambda: policy._immobile_summoner_exit_key(snapshot))
    if summoner_exit is not None:
        return summoner_exit
    # A sleeper's reach (the routes' engagement veto) holding every way on is no secret wall:
    # the openers, else the stuck escape, answer it here, before the searches and the wander
    # walk the pocket until the livelock guard (retreat_enclosure.route_veto_sealed_key, n1-c
    # life-216).
    route_sealed = retreat_enclosure.route_veto_sealed_key(policy, snapshot)
    if route_sealed is not None:
        return route_sealed

    # The planner deliberately excludes the current tile as a destination.
    # When this tile is the floor's sole remaining frontier, probe through
    # its unknown edge instead of concluding that exploration is complete.
    # If those probes hit an unseen wall, search here for a secret passage
    # before falling back to stairs.
    frontier_here = here is not None and policy._is_frontier(snapshot, here)
    probed_wall_here = any(
        (player.position.y + dy, player.position.x + dx)
        in policy._blocked_unknown
        for dy, dx in NEIGHBOR_OFFSETS
    )
    if frontier_here or probed_wall_here:
        step = policy._town_producer_entry(
            "frontier-probe", lambda: policy._probe_unknown_step(snapshot),
            family="explore")
        if step is not None:
            policy.last_reason = "probe"
            return policy._town_producer_entry("_step_toward", lambda: policy._step_toward(snapshot, step), family="explore")
        # No secret passages in town — do not waste turns searching there.
        here_key = (player.position.y, player.position.x)
        if (
            not snapshot.in_town
            and not forgetting_maze
            and policy._search_counts[here_key] < policy._secret_search_limit()
            and not damaging_ground.hurts_here(policy, snapshot)
            # A door detection that reached every grid around showed any secret door there
            # (door_detect_cover, owner 2026-11-25 「感知が届いた壁はサーチせず溶かして出る」).
            and not door_detect_cover.around_covered(policy, player.position)
        ):
            if search_ban.banned(snapshot):
                detected = search_ban.detect_key(policy, snapshot)
                if detected is not None:
                    return detected
            else:
                policy._search_counts[here_key] += 1
                policy.last_reason = "search"
                return SEARCH_KEY

    # Nothing is left to explore and a random quest's target is unfound: the floor is
    # circled for it, not walked cell by cell (quest_target_search).
    target_loop = quest_target_search.loop_key(policy, snapshot)
    if target_loop is not None:
        return target_loop

    # The hidden way down: none on the dungeon's last floor, where the game makes no down stairs
    # (explored_floor ``no_way_down``).  There the floor ends by the stairs or Recall below, not
    # by searching every wall for a stair that is not there: n1-a life-550 (Orc cave 23F, the
    # town end's dive, 2026-12-20 10:06-10:49) searched 1,544 times until the floor-dwell watcher
    # stopped it, each oscillation's breakout clearing the stuck streak that would have read Recall.
    if (
        snapshot.dungeon_level > 0
        and not forgetting_maze
        and not explored_floor.no_way_down(policy, snapshot.floor_key[0], snapshot.dungeon_level)
        and not policy._known_downstairs_reachable(snapshot)
    ):
        if (power := me_powers.power_key(policy, snapshot, me_powers.SECRET_SEARCH)):
            return power
        # A search on ground that hurts would only be replaced by the step off it
        # (damaging_ground.leave_first), uncounted rounds walked back to for ever:
        # n1-a life-492 (Orc cave 23F, 11-06 23:55), HEAVY_ELECTRICAL_ZONE.
        if search_ban.banned(snapshot):
            # No search and no walk to a wall to search on 99F/100F (search_ban): a door
            # detection where one has not covered, else the stairs and the Recall rules below.
            detected = search_ban.detect_key(policy, snapshot)
            if detected is not None:
                return detected
        elif (policy._undersearched_walls(player.position)
                and not damaging_ground.hurts_here(policy, snapshot)):
            policy._record_wall_search(player.position)
            policy.last_reason = "search"
            return SEARCH_KEY
        policy._claim_target_capture = []
        try:
            step = policy._secret_wall_search_step(snapshot)
        finally:
            step_target = policy._take_claim_target()
        if step is not None:
            policy.last_reason = "seek-secret-wall"
            policy._declare_reach(step_target)
            return policy._town_producer_entry("_step_toward", lambda: policy._step_toward(snapshot, step), family="explore")

    # Owner 2026-11-13 「価値に関係なく溶かす」: sensed loot walled in on a floor with nothing left to
    # explore is melted into before any stair leaves the floor (sealed_loot).  It was asked only by
    # the stuck escape, which a known stair answers first: n1-c life-216 (Angband 80F, 2026-11-17
    # 13:57) explored the floor to the last cell and took its up stair with an amulet in a granite
    # pocket 43 cells away, Stone to Mud absorbed with 99 charges and nothing in sight.
    if snapshot.floor_key[2] == 0 and not forgetting_maze:
        loot = sealed_loot.key(policy, snapshot)
        if loot is not None:
            return loot

    # Sealed in with every reachable wall searched or within a door detection's range: the melt
    # out comes before the explored floor's Recall below (a sealed pocket is no explored floor;
    # door_detect_cover, owner 2026-11-25 「感知が届いた壁はサーチせず溶かして出る」).  It was asked
    # only after the stairs, by the idle fallback (policy ``_town_idle_key``).
    if snapshot.floor_key[2] == 0 and not forgetting_maze:
        sealed = sealed_pocket.key(policy, snapshot)
        if sealed is not None:
            return sealed

    # Nothing is left to explore on a floor the dive goes no deeper from: Word of Recall, not the
    # up stairs below (explored_floor, owner 2026-11-17 「探索が済んだら帰還する」) -- after the
    # owner's 11-13 rules for the remembered loot (the walk and the steering above, the melt into a
    # walled pocket just before) have had their turn.
    explored = explored_floor.recall_key(policy, snapshot, exhausted=True)
    if explored is not None:
        return explored

    # 9. Nothing to explore: take any known stairs to reach a fresh floor.
    quest_regen = policy._town_producer_entry("_start_kill_quest_regeneration", lambda: policy._start_kill_quest_regeneration(snapshot))
    if quest_regen is not None:
        return quest_regen
    floor_exit_locked = policy._floor_navigation_exit_locked(snapshot)
    allow_descent = not policy._descent_is_blocked(snapshot)
    stair_goal = lambda g: leaves_floor_by(
        policy, snapshot, g, allow_descent=allow_descent, exit_locked=floor_exit_locked)
    if forgetting_maze and not floor_exit_locked:
        # The maze forgets every cell out of view, so a remembered stair is no
        # grid on the board: it is a goal by its cell (n1-c life-156, Labyrinth 10F).
        goal_route.with_remembered_goals(stair_goal, remembered_exit_stairs(policy, snapshot))
    policy._claim_target_capture = []
    try:
        step = policy._nearest_goal_step(snapshot, stair_goal)
    finally:
        step_target = policy._take_claim_target()
    # The stair underfoot comes first: the route never ends on this cell, so
    # with a second stair known it walked on between the two until the stuck
    # bound read a Recall (n1-c life-139, Angband 5F [14,51] and [24,80]).
    if not floor_exit_locked and here is not None and policy._is_upstairs_target(snapshot, here):
        policy._defer_descent(snapshot)
        policy.last_reason = "stuck:ascend"
        return UP_STAIRS_KEY
    if step is not None:
        policy.last_reason = "stuck:seek-stairs"
        policy._declare_reach(step_target)
        return policy._town_producer_entry("_step_toward:detectors", lambda: policy._step_toward(snapshot, step), family="detectors")
    # Owner 2026-11-06 「先にその敵を倒す」: a never-moving monster's ring is what
    # blocks the way in a maze -- shoot it, else the enclosure ladder.
    blocking = immobile_ranged_kill.blocking_key(policy, snapshot)
    if blocking is not None:
        return blocking

    return policy._town_producer_entry(
        "idle-fallback", lambda: policy._town_idle_key(snapshot), family="idle")
