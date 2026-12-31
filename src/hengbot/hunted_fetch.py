"""The walk to a hunted item known on the floor, and the floor leaves it holds back.

Owner 2026-12-14 (verbatim): 「これまでに複数回指摘していることであるが、80F以降探索の効率化を進める
必要がある。安全を損なわないことが前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、
アイテムの回収率を高めなければならない。」  2026-12-15: 「3キャラクターも十時間以上の単位でタイムが悪化
しているので運だけで済ますわけにはいかない。効率化を進める必要がある。」

Measured (supervisor 2026-12-15, n1-b life-458 and n1-e life-011, Angband 80-90F, the Ring of
Speed hunt before the 91F gate): of 20 Rings of Speed the bots knew on a floor (flavour known,
「スピードの指輪 {未鑑定}」, tval 45 sval 31) 3 were picked up; 16 of the 20 were first known by
detection on a cell not on the map, and only 1 of those ever got on the map.  8 were left when the
floor ended (closest approach 15-29 cells: ``sensed-t1:stairs``, ``deep-t1:recall-wait``,
``descend``), 7 were erased by the bot's own *Destruction*.  The loot owner (policy ``_loot_step``)
routes over known cells only, so detected loot on unmapped cells only steered the explore
(loot_frontier); the hunt walker that crosses unmapped cells (hunt_items ``walk_key``) was asked
only before a planned Recall and at the explored floor's end.

The rule (supervisor 2026-12-15 under the owner's 2026-12-02 delegation of in-game choices;
DECISIONS.md): a hunted item (hunt_items ``hunted_kind``, the one definition: the Ring of Speed
while the permanent speed misses a depth speed row) known on the floor is a goal of its own:

1. ``key`` (the objectives layer, dungeon_ladder: above the ordinary loot, the returns, rest,
   descent and the explore; below every survival rung) walks to it over unmapped cells (hunt_items
   ``walk_key`` restricted to the hunted piles, recall_wait_unknown_path), or maps the area
   (area_mapping ``loot_enclosure_key``) where no route is known and no map of the floor covers
   the player.
2. ``key`` with ``leaving`` (the sensed leave's T1s) or ``lined`` (the deep verdict's acting T1s) is
   asked in front of the floor leaves that are not an emergency: the
   sensed T1 leave by stairs and its scrolls (threat_tiers ``sensed_t1_leave_key``), the deep T1
   verdict's ``LEAVE`` before its stairs (deep_t1_verdict ``key``) and its stuck ladder before
   Recall (deep_teleport ``stuck_key``, the piles also in ``_stuck_goals``), and the Recall
   countdown's wait (deep_t1_verdict ``_recall_wait_key``, within the countdown's reach).
3. The bound is the hunt walker's own (hunt_items ``WALK_DECISIONS_MAX`` a floor visit); past it,
   or with no route, today's behaviour answers.

The safety gate (``refusal``), every board; any finding hands the board back to the rule it
was asked in front of, unchanged:

- 即死 now (threat_tiers ``instant_death``, deep_teleport ``instant_death_in_fire``);
- a shown awake hostile T1 alone (threat_tiers ``alone_t1``) with a line of fire to the player
  (line_of_fire ``danger``): no walk toward an awake unbeatable monster in line of sight;
- a T1 that can act (t1_spell_range ``acting_t1s``) threatens now (deep_t1_verdict
  ``threatens_now``: its casts reach the HP, it is within the spell range plus one player turn of
  its moves -- for a remembered one the moves since it was last shown, assumed toward the
  player -- or it may stand beside the player first), or, shown, came nearer since the last board
  (``observe``: its own move, measured to the player's cell now);
- a T1 of the leave the rule was asked for (``leaving``) that moves at all (deep_t1_verdict
  ``stays_put``): the sensed T1 leave's T1s are awake with the player inside their sensing
  radius, where the game moves them toward the player whatever the line of sight
  (monster-processor.cpp:701 decide_process_continue: ``cdis <= aaf`` processes it).

4. ``before_cast`` (hunted-item-own-cast-0101, supervisor 2027-01-01) is asked by destruction_use
   ``loot_then_use``, the one entry of the *Destruction* uses that wait for no blow, before the
   use: a hunted item in the circle of the use due is fetched first where this gate and a safe
   route allow; else the player steps to a cell near by whose circle still covers the use's
   monster and not the item (dropper_spare ``spare_step``); else the use is made as before.  The
   urgent uses (the emergency rungs, 即死, the 11-08 leave's own, the retreat's sealers) never ask
   it, a T1 that threatens now makes the gate refuse, and here the awake hostiles that are no T1
   are read as well (``_crowd_refuses``).  Bound: destruction_loot ``HUNT_DECISIONS_MAX`` (40, its
   own hold of a use for a hunt pile) held decisions a floor visit, and the first refusal after
   a held one ends the holds of the visit.
   Measured (Angband 80-90F below permanent +25, 9,090 floors since 2026-12-22): of 357 hunted
   items known 165 were erased by the bot's own *Destruction*, 99 of them with no refusal of this
   gate on record.  Of 57 casts that erased a ring or an amulet there (n1-d life-033, n1-b
   life-476, replayed), 34 came from the sensed T1 rules with no T1 threatening: they stand above
   the objectives layer where ``key`` is asked, skipped every item while a T1 that can act was
   known anywhere (deep_t1_verdict ``loot_first``), or knew no way over the mapped cells.

On the route (``safe_route``) a cell is refused when a known T1 (t1_spell_range ``known_t1s``: shown
asleep or awake, and the remembered ones) is within ``CONTACT`` of it, when a T1 of ``leaving``
(or of ``lined``) has a line to it (line_of_fire ``projectable``, the unknown grids open), or when the casts at
p95 of the known T1s with a line to it (t1_spell_range ``cast_sum``, read as if awake) sum to the
HP.  Sleeping T1s stay in that sum (owner 2026-12-07 「今のまま数える」).  The route is planned
again around the refused cells, ``ROUTE_PLANS`` times.

A refusal from the gate after the walk took a step ends the fetch for the floor visit
(``stopped``), so the leave that follows is not turned back by a later calm board.

``observe`` (every decision, policy_observation) keeps the floor visit's counts that the arrival
record reads (arrival_record ``note_hunted``): the hunted piles known, fetched, and the reason the
last ask declined.
"""

from __future__ import annotations

from dataclasses import replace

from hengbot import hunt_items
from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.model import game_distance

REASON = "hunted-fetch"
# The fetch asked in front of a floor leave (the module docstring's 2).
SENSED_REASON = REASON + ":sensed-held"
VERDICT_REASON = REASON + ":verdict-held"
STUCK_REASON = REASON + ":stuck-held"
COUNTDOWN_REASON = REASON + ":countdown"
# The fetch and the step off in front of a non-urgent *Destruction* (``before_cast``).
CAST_REASON = REASON + ":cast-held"
CAST_MOVE_REASON = REASON + ":cast-moved"
# A route cell this near a known T1 is refused (the cell beside it and the next: a step from it).
CONTACT = 2
# The plans of one ask (each keeps off the cells the last one was refused on).
ROUTE_PLANS = 6
# {"floor", "known": set, "fetched": set, "why": str, "steps": int, "stopped": str | None,
#  "shown": {index: position}, "nearer": set of indices, "present": the last found items' hunted
#  piles, "erased" / "powered" / "beside" / "vanished": sets of piles (``_gone``), "held": int,
#  "cast": ``before_cast``'s holds (``_cast_scene``), absent before the first}
# Forgotten on every floor change (floor_visit_memory ``VISIT_MEMORIES``): the floor key is the
# same for every level of one depth.
MEMORY = "_hunted_fetch_memory"
# A pile with a monster of the last board this near it was erased among the monsters the use
# struck (``_gone``): a fetch would have walked into them.
BESIDE = 4

# Gate findings that end the fetch for the visit once it has stepped.
DANGER = frozenset({"instant-death", "t1-in-fire", "t1-threatens", "t1-nearer", "leave-t1-moves"})


def _visit(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        memory = {"floor": tuple(snapshot.floor_key), "known": set(), "fetched": set(), "why": "",
                  "steps": 0, "stopped": None, "shown": {}, "nearer": set(), "present": set(),
                  "erased": set(), "powered": set(), "beside": set(), "vanished": set(),
                  "held": None}
        setattr(policy, MEMORY, memory)
    return memory


def _applies(snapshot) -> bool:
    return not snapshot.in_town and snapshot.dungeon_level >= DEEP_FLOOR_DEPTH


def piles(policy, snapshot) -> frozenset:
    """The hunted piles of this board (hunt_items ``hunted_piles``) the walk has not given up
    (hunt_items' ``tried``: stood on and not taken)."""
    if not _applies(snapshot):
        return frozenset()
    found = hunt_items.hunted_piles(policy, snapshot)
    if not found:
        return frozenset()
    return frozenset(found - hunt_items.walk_memory(policy, snapshot)["tried"])


def _held(snapshot) -> int:
    """The hunted kind's count in the pack (the pickup's evidence)."""
    return sum(item.count for item in snapshot.inventory
               if (item.tval, item.sval) == hunt_items.RING_OF_SPEED)


def _pickup_line(text: str) -> bool:
    """The game's pickup line (src/inventory/player-inventory.cpp:213-227: 「…を持っている。」,
    「…拾って、…を持っている。」, 「…を拾った。」; "You have ….")."""
    return text.endswith(("を持っている。", "を拾った。")) or text.startswith("You have ")


def _gone(policy, snapshot, memory, now, previous_cells, gained) -> None:
    """The fates of the piles the last board showed and this one does not: ``fetched`` where the
    player stands on it and the pack's count of the kind rose or the game printed its pickup line
    (an unseen pile under the player that the floor's end hides is no pickup); ``erased`` on the board of the
    bot's own *Destruction* flash (destruction_use ``FLASH``: destroy_area deletes every item in
    its circle, spells-floor.cpp:310), with ``powered`` and ``beside`` (a monster of the last board
    within ``BESIDE`` of the pile) beside it; else ``vanished``."""
    from hengbot import destruction_use, game_messages

    here = snapshot.player.position
    flash = game_messages.shows(snapshot.messages, destruction_use.FLASH)
    powered = bool(getattr(getattr(policy, destruction_use.MEMORY, None), "powerful", False))
    picked = gained or any(_pickup_line(game_messages.line_text(message))
                           for message in snapshot.messages or ())
    for position in memory["present"] - now:
        if position == here and picked:
            memory["fetched"].add(position)
        elif flash:
            memory["erased"].add(position)
            if powered:
                memory["powered"].add(position)
            if any(game_distance(cell, position) <= BESIDE for cell in previous_cells):
                memory["beside"].add(position)
        else:
            memory["vanished"].add(position)


def observe(policy, snapshot) -> None:
    """Every decision: the visit's known hunted piles and their fates (``_gone``), and which shown
    monsters came nearer the player by their own move since the last board."""
    if snapshot.in_town:
        return
    memory = _visit(policy, snapshot)
    here = snapshot.player.position
    shown = {monster.index: monster.position
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    previous_cells = tuple(memory["shown"].values())
    memory["nearer"] = {index for index, position in shown.items()
                        if index in memory["shown"]
                        and game_distance(position, here) < game_distance(memory["shown"][index], here)}
    memory["shown"] = shown
    held = _held(snapshot)
    gained = held > memory["held"] if memory["held"] is not None else False
    memory["held"] = held
    # A board without the found items (``None``) says nothing of the piles.
    if not _applies(snapshot) or snapshot.found_items is None:
        return
    now = hunt_items.hunted_piles(policy, snapshot)
    if memory["present"] - now and not hunt_items.speed_row_missed(policy, snapshot):
        # The hunt is met (a ring put on): the piles are no longer hunted, not gone.
        memory["present"] = set()
        return
    _gone(policy, snapshot, memory, now, previous_cells, gained)
    memory["vanished"] -= now
    memory["present"] = set(now)
    memory["known"] |= now


def refusal(policy, snapshot, leaving=()) -> str | None:
    """Why no step toward a hunted item may be taken on this board (the module's gate), or None."""
    from hengbot import deep_t1_verdict, deep_teleport, line_of_fire, t1_spell_range, threat_tiers

    if threat_tiers.instant_death(policy, snapshot).holds or deep_teleport.instant_death_in_fire(
            policy, snapshot):
        return "instant-death"
    for monster in snapshot.visible_monsters:
        if (monster.hostile and not monster.asleep
                and threat_tiers.alone_t1(policy, snapshot, monster, contact=True)
                and line_of_fire.danger(policy, snapshot, monster)):
            return "t1-in-fire"
    nearer = _visit(policy, snapshot)["nearer"]
    for monster in t1_spell_range.acting_t1s(policy, snapshot):
        if deep_t1_verdict.threatens_now(policy, snapshot, monster):
            return "t1-threatens"
        if monster.index in nearer:
            return "t1-nearer"
    if any(not deep_t1_verdict.stays_put(policy, monster) for monster in leaving):
        return "leave-t1-moves"
    return None


def _refused(policy, snapshot, cell, leaving, t1s, casts) -> bool:
    from hengbot import line_of_fire, t1_spell_range

    if any(game_distance(monster.position, cell) <= CONTACT for monster in (*t1s, *leaving)):
        return True
    for monster in leaving:
        if (game_distance(monster.position, cell) <= t1_spell_range.SPELL_RANGE
                and line_of_fire.projectable(policy, snapshot, monster.position, cell)):
            return True
    total = 0
    for monster in t1s:
        if game_distance(monster.position, cell) > t1_spell_range.SPELL_RANGE:
            continue
        if monster.index not in casts:
            casts[monster.index] = t1_spell_range.cast_sum(policy, snapshot, monster)
        if casts[monster.index] and line_of_fire.projectable(policy, snapshot, monster.position, cell):
            total += casts[monster.index]
    return total >= snapshot.player.hp


def safe_route(policy, snapshot, hostiles, targets, leaving, max_path_distance) -> tuple:
    """(the route to the nearest of ``targets`` none of whose cells is refused, or [], the
    refused cells found)."""
    from hengbot import recall_wait_unknown_path, t1_spell_range

    t1s = t1_spell_range.known_t1s(policy, snapshot)
    casts, avoid, verdicts = {}, set(), {}
    for _plan in range(ROUTE_PLANS):
        route = recall_wait_unknown_path.path(policy, snapshot, hostiles, max_path_distance,
                                              candidates=targets, avoid_more=frozenset(avoid))
        if not route:
            return [], frozenset(avoid)
        bad = set()
        for cell in route:
            if cell not in verdicts:
                verdicts[cell] = _refused(policy, snapshot, cell, leaving, t1s, casts)
            if verdicts[cell]:
                bad.add(cell)
        if not bad:
            return route, frozenset(avoid)
        avoid |= bad
    return [], frozenset(avoid)


def _map_key(policy, snapshot) -> str | None:
    """The area map toward a hunted item no route reaches (area_mapping ``loot_enclosure_key``),
    where no live map of this floor covers the player (mapped_area ``floor_discs``)."""
    from hengbot import area_mapping, mapped_area

    here = snapshot.player.position
    if any(game_distance(here, centre) < radius
           for centre, radius in mapped_area.floor_discs(policy, snapshot)):
        return None
    return area_mapping.loot_enclosure_key(policy, snapshot)


def step_refusal(policy, snapshot, hostiles, leaving=()) -> str | None:
    """Why no step of a walk to a goal of this floor may be taken on this board: the gate
    (``refusal``), then the loot owner's block (``block:<reason>``, policy ``_loot_block_reason``,
    the pack left out), else None.  The one answer of the walks here and in drop_seek."""
    why = refusal(policy, snapshot, leaving)
    if why is not None:
        return why
    blocked = policy._loot_block_reason(snapshot, hostiles, ignore_pack=True)
    return None if blocked is None else "block:" + blocked


def _crowd_refuses(policy, snapshot, route) -> bool:
    """The awake hostiles shown (seen or sensed), T1 or not, make ``route`` a walk not to begin or
    go on in place of a use that would remove them (``before_cast``): the floor items' own
    arithmetic (destruction_loot ``survivable``, the walk, the pickup and the cast) fails, or their
    p95 damage read with the player on the next cell or halfway (one action), or on the item (the
    pickup and the cast), with the plan's reserve, reaches the HP.  Asked on every board, so no
    step is taken into such a cell.

    n1-e life-023 (Angband 88F, 5521465): the ring at (25,26), and 17 awake beholders 16 to 27 off
    out of view west of the player.  None is a T1, so the gate read nothing; walked over that
    board, the row to the ring went from a next-action p95 of 66 to the instant-death board (867)
    in seven steps."""
    from hengbot import destruction_loot
    from hengbot.threat_projection import plan_reserve

    wait = destruction_loot.PICKUP_ACTIONS + destruction_loot.CAST_ACTIONS
    if not destruction_loot.survivable(policy, snapshot, route[-1], extra_turns=wait):
        return True
    awake = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and not monster.asleep]
    if not awake:
        return False
    player = snapshot.player
    for cell, turns in ((route[0], 1), (route[len(route) // 2], 1), (route[-1], wait)):
        moved = {monster.index: replace(monster, distance=game_distance(cell, monster.position))
                 for monster in awake}
        board = replace(
            snapshot, player=replace(player, position=cell),
            visible_monsters=[moved.get(monster.index, monster)
                              for monster in snapshot.visible_monsters],
            detected_monsters=[moved.get(monster.index, monster)
                               for monster in snapshot.detected_monsters])
        damage = policy._predicted_damage(board, list(moved.values()), turns=turns)
        if damage + plan_reserve(player.max_hp, damage) >= player.hp:
            return True
    return False


def _declined(memory, snapshot, why: str) -> None:
    memory["why"] = why
    memory["declined"] = (snapshot.turn, why)
    if why in DANGER and memory["steps"] > 0:
        memory["stopped"] = why


def key(policy, snapshot, hostiles=None, *, leaving=(), lined=(), max_path_distance=None,
        reason=REASON, crowd=False) -> str | None:
    """The pickup of, the step toward, or the map toward a hunted item (the module's docstring),
    else None.  ``leaving``: the T1s of the leave this ask stands in front of (each must stay put,
    none may have a line to a route cell); ``lined``: T1s that may move (the deep verdict's acting
    ones, the gate reads their approach) but may have no line to a route cell either; ``crowd``:
    the awake hostiles shown are read as well (``_crowd_refuses``)."""
    found = piles(policy, snapshot)
    if not found:
        return None
    memory = _visit(policy, snapshot)
    if memory["stopped"] is not None:
        return None
    if hunt_items.walk_memory(policy, snapshot)["decisions"] >= hunt_items.WALK_DECISIONS_MAX:
        _declined(memory, snapshot, "budget")
        return None
    if hostiles is None:
        hostiles = policy._strategic_hostiles(snapshot)
    why = step_refusal(policy, snapshot, hostiles, leaving)
    if why is not None:
        _declined(memory, snapshot, why)
        return None
    avoid = frozenset()
    if snapshot.player.position not in found:
        route, avoid = safe_route(policy, snapshot, hostiles, found & policy._loot_candidates(snapshot),
                              (*leaving, *lined), max_path_distance)
        if not route:
            mapped = _map_key(policy, snapshot) if max_path_distance is None else None
            _declined(memory, snapshot, "no-route")
            return mapped
        if crowd and _crowd_refuses(policy, snapshot, route):
            _declined(memory, snapshot, "crowd")
            return None
    answer = hunt_items.walk_key(policy, snapshot, hostiles, max_path_distance=max_path_distance,
                                 reason=reason, kill_drops_too=False, only=found, avoid=avoid)
    if answer is None:
        _declined(memory, snapshot, "no-walk")
        return None
    memory["why"] = ""
    memory["steps"] += 1
    return answer


def _cast_scene(memory) -> dict:
    """``before_cast``'s part of the visit's memory: "open" the piles the held use would delete
    (None: no use is held), "turn" the last held decision's game turn, "place" the committed cell
    of a step off, "ended" the reason the visit's holds are over, "saved" the piles held for,
    "fetch" / "move" the held decisions by their answer, "scenes"."""
    return memory.setdefault("cast", {"open": None, "turn": None, "place": None, "ended": None,
                                      "saved": set(), "fetch": 0, "move": 0, "scenes": 0})


def before_cast(policy, snapshot, leaving, *, use=True, closing=()) -> str | None:
    """The answer in place of a *Destruction* that waits for no blow (the module docstring's 4):
    the fetch of a hunted item its circle would delete, else the step to a cell that spares it,
    else None and the caller's use or walk goes on.

    ``leaving``: the use's monsters; ``use`` False: no use is due (the remembered approach with no
    target shown); ``closing``: the awake T1s with the player inside their sensing radius (the
    11-08 leave's, each must stay put).  A hold begins only where the use is due with a hunted pile
    in its worst circle.  Begun, it goes on while no use is due, so the approach does not step back
    toward its T1 between two steps of the fetch; where the use is due again with every hunted
    pile out of its circle, the use is made.  Any other end closes the holds of the floor visit
    (destruction_loot ``HUNT_DECISIONS_MAX``, the gate, no route and no cell left), so a hold is
    not begun again."""
    from hengbot import (angband_finale, destruction_loot, destruction_use, recall_wait_reach,
                         t1_spell_range)

    found = piles(policy, snapshot)
    if not found or snapshot.floor_key[2] or angband_finale.on_finale_floor(snapshot):
        return None
    scene = _cast_scene(_visit(policy, snapshot))
    if scene["ended"] is not None:
        return None
    if scene["open"] is not None and not scene["open"] & found:
        scene["open"] = scene["place"] = None  # picked up, or given up by the hunt's walk
    leaving = list(leaving or ())
    here = snapshot.player.position
    if use and destruction_use.usable(policy, snapshot, leaving=leaving):
        radius = destruction_use.worst_radius(policy, snapshot, leaving)
        exposed = frozenset(pile for pile in found if game_distance(here, pile) <= radius)
        if not exposed:
            scene["open"] = scene["place"] = None
            return None
    elif scene["open"] is None:
        return None
    else:
        exposed = scene["open"] & found
    if (scene["fetch"] + scene["move"] >= destruction_loot.HUNT_DECISIONS_MAX
            and scene["turn"] != snapshot.turn):
        scene["open"], scene["ended"] = None, "bound"
        return None
    reach = (recall_wait_reach.max_path_distance(policy, snapshot)
             if snapshot.player.recalling else None)
    how = "fetch"
    answer = key(policy, snapshot, leaving=tuple(closing),
                 lined=tuple(t1_spell_range.acting_t1s(policy, snapshot)),
                 max_path_distance=reach, reason=CAST_REASON, crowd=True)
    if answer is None:
        how = "move"
        answer = _cast_move(policy, snapshot, scene, leaving, exposed, closing)
    if answer is None:
        if scene["open"] is not None:
            scene["open"], scene["ended"] = None, _visit(policy, snapshot)["why"] or "no-cell"
        return None
    if scene["open"] is None:
        scene["scenes"] += 1
    if scene["turn"] != snapshot.turn:
        scene[how] += 1
    scene["open"] = (scene["open"] or frozenset()) | exposed
    scene["saved"] |= exposed
    scene["turn"] = snapshot.turn
    return answer


def _cast_move(policy, snapshot, scene, leaving, exposed, closing) -> str | None:
    """The step toward a cell from which the use reaches a monster of ``leaving`` and spares the
    ``exposed`` piles (dropper_spare ``spare_step``), with no awake hostile in view and the gate
    clear; None with none."""
    from hengbot import dropper_spare

    if (any(monster.hostile and not monster.asleep for monster in snapshot.visible_monsters)
            or refusal(policy, snapshot, closing) is not None):
        return None
    scene["place"], step = dropper_spare.spare_step(policy, snapshot, leaving, exposed,
                                                    scene["place"])
    if step is None:
        return None
    policy.last_reason = CAST_MOVE_REASON
    return policy._step_toward(snapshot, step)


def stuck_goals(policy, snapshot) -> frozenset:
    """The hunted piles the stuck ladder may head for (deep_teleport ``_stuck_goals``): none while
    the gate refuses, the bound is spent, the fetch stopped, or this board's ask declined (no
    route clear of the refused cells, the loot owner's block)."""
    found = piles(policy, snapshot)
    if not found:
        return frozenset()
    memory = _visit(policy, snapshot)
    if (memory["stopped"] is not None
            or hunt_items.walk_memory(policy, snapshot)["decisions"] >= hunt_items.WALK_DECISIONS_MAX
            or memory.get("declined", (None,))[0] == snapshot.turn
            or refusal(policy, snapshot) is not None):
        return frozenset()
    return found


def report(policy, snapshot) -> dict | None:
    """The arrival record's counts of this floor visit (arrival_record ``note_hunted``): ``kn``
    the hunted piles known, ``fe`` fetched, ``ab`` known and not fetched, ``why`` the reason the
    last ask declined ("" when it was walking or never declined); ``er`` of ``ab`` erased by the
    bot's own *Destruction* (``ep`` of them by the powered use, ``eb`` with a monster beside the
    pile), ``vn`` gone from the found items otherwise (a monster's pickup or an element; the
    erased and vanished ones are no longer left at the leave).  Once ``before_cast`` held a use:
    ``cs`` the piles held for, ``cf`` of them fetched, ``ce`` of them erased after all, ``ch`` /
    ``cm`` the decisions held by a fetch step / a step off, ``cw`` why the visit's holds ended."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key) or not memory["known"]:
        return None
    known, fetched = len(memory["known"]), len(memory["fetched"])
    erased = memory["erased"] - memory["fetched"]
    out = {"kn": known, "fe": fetched, "ab": known - fetched,
           "why": memory["stopped"] or memory["why"], "er": len(erased),
           "ep": len(erased & memory["powered"]), "eb": len(erased & memory["beside"]),
           "vn": len(memory["vanished"] - memory["fetched"] - erased)}
    scene = memory.get("cast")
    if scene is not None and scene["saved"]:
        saved = scene["saved"]
        out |= {"cs": len(saved), "cf": len(saved & memory["fetched"]), "ce": len(saved & erased),
                "ch": scene["fetch"], "cm": scene["move"]}
        if scene["ended"] is not None:
            out["cw"] = scene["ended"]
    return out
