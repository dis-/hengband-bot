"""The floor items a non-urgent *Destruction* would delete: a clean place first, else the valuables.

Owner 2026-11-17 (the 50F+ efficiency study's 第2位, answer 「価値の高い品は先に拾ってから撃つ」):
the uses that wait for no blow -- the approach to a T1 known only by detection and the use on a
sleeping or out-of-radius T1 (threat_tiers), the sealers of a route veto (retreat_enclosure) --
are made from a cell none of the remembered floor items lies within the circle of; where there
is none, the potions, scrolls, magic devices, rings and amulets inside it are picked up first
while no hostile is in view, then the use is made.  The instant-death and emergency uses are
unchanged (they never ask this).

The study (C:/hengband-backups/pdca/deep-efficiency-1117/REPORT.md 4.3): n1-c life-216's 1,645
uses at 50F+ deleted 2,771 remembered floor items, 652 of them worth taking (Healing, Speed,
Resistance potions, Stone to Mud wands).

Game (C:/hengband/src): spell-kind/spells-floor.cpp destroy_area deletes every item in its
circle, of radius 13 + randint0(5) for the staff and the absorbed power (cmd-usestaff.cpp:282),
so an item 17 or nearer may go (destruction_use ``in_worst_radius``); 22 or nearer where the use
goes through Powerful Activation, 18 + randint0(5) (destruction_use ``worst_radius``: the given-up
quest target beyond the sure radius, owner 2026-11-22; until 2026-11-23 this read 17 there too).  The remembered items are the loot memory and the
game's found items (``remembered_piles``: the detected piles too, n1-b life-411's 64F use at
turn 5161935 had sixteen of them within 17 and no known grid under any); a pile's classes are
the found items' (grid_map ``found_items``: y, x, count, tval...).

The order, asked where the use is due (``key``, before destruction_use ``key``):

1. A committed place (``MEMORY``) is walked to while it still has a monster the use leaves within
   the sure radius and no remembered item within the worst one; on it, None: the use is made.
2. Else the nearest such place within ``PLACE_MAX_DISTANCE`` of the player, with no awake hostile
   in view: committed and walked to.
3. Else, with no hostile in view, the nearest valuable pile (``VALUABLE_TVALS``) inside the worst
   radius: walked to and picked up, the cell committed (``MEMORY`` "fetch").  A pile no known way
   leads to (shown by detection on a floor the map does not hold) is walked toward by the
   reachable remembered frontier nearest it (``_frontier_step``, 2026-11-23; until then the use
   was made at once, and such piles were most of the valuables the non-urgent uses deleted).
4. Else None: the use is made as before.

The fetch goes on where the use is not due as well (``_committed``): the piles a use at the
committed cell may delete are fetched one after another while a hostile the use leaves is still
shown, the approach's gates hold and no hostile is in view.  n1-c life-216 (Glass castle 59F,
2026-11-17 18:40-18:41, loop-detected): at (37,37) the sensed ブルー・デイドラゴン (35,49) was 13
off, the use due, and the fetch stepped west toward the potions at (42,24); at (37,36) it was 14
off, the use not due, and the approach stepped back east: 40 alternations until the loop detector.
A target the remembered approach still goes to while detection has lost it (threat_tiers
``remembered_approach_key``, n1-b life-377) held the commitment as a shown one does (since Q3,
below, every begun fetch holds without either).  n1-b life-411 (Angband 80F, 2026-11-18
01:51-01:52, loop-detected): the fetch began at (8,102), the use due on the sleeping T1 (race 1306) at (12,90), and walked
east toward the staff, potion and ring at (8,110)-(10,111); at (8,109) the T1 was 21 off
(monster-update.cpp: telepathy within MAX_PLAYER_SIGHT 20), no longer shown, the commitment was
not asked and the remembered approach stepped back west, until the loop detector (40 decisions).

A hostile in view the walk does not survive (``survivable``; until 2026-11-28 any hostile in
view) ends the fetch for the scene (``MEMORY`` "withheld", until the flash): the owner's words
pick up first only 「見える敵がいなければ」, so once one is seen the use goes first and a later
board out of its sight does not start the fetch again.  n1-c life-216 (Angband 80F,
2026-11-18 03:11-03:12, loop-detected): at (26,74) the use was due and the fetch walked toward
the potion at (39,80) by (27,75), (26,76), (25,77); at (25,77) a sleeping hostile (race 423) at
(5,76) came into view, the fetch dropped, and the approach stepped back out of its sight to
(26,76), (27,75), (26,74), where the use was due again and the fetch began afresh, until the
loop detector.

Every scene is bounded: ``DECISIONS_MAX`` decisions of this module per floor between two flashes
(a flash resets it), and a pile the pickup did not take is not gone to again on the floor; past
the bound the use is made as before, so no walk here can hold a use back for good.

Owner 2026-11-18 (maintainability Q3 「命の危険が無ければ取り終える」): a begun fetch is walked to its
end whoever asks (loot_walk, the one loot walk commitment): it no longer needs a hostile the use
leaves to be shown or remembered, only no life danger (loot_walk ``life_danger``), the approach's
gates and the bound above; the ordinary loot walk asked meanwhile continues it
(loot_walk ``normal_yield_key``).  The one entry of the non-urgent uses is
destruction_use ``loot_then_use`` (the maintainability review 1118 (a)-6).

Supervisor 2026-11-28 (the hunt items, hunt_items ``hunt_pile``; its numbers are there): of the
356 uses n1-b life-419 made on Angband 80F in the decision log's window (42 floors, 2026-11-28
01:29-05:11), 201 had no hostile in view: 194 were the sensed T1 rule's (threat_tiers
``sensed_t1_destruction_key`` 144, ``remembered_approach_key`` 50: a T1 asleep or out of the
player's sight, known by telepathy or detection, owner 2026-11-10 「積極的に*破壊*で消しにいく」),
no emergency.  The uses that deleted what the bot knew of had declined the fetch for the scene's
bound (``DECISIONS_MAX``: the 02:17:48 use deleted a 破壊のアミュレット 13 off), for a hostile in
view (``withheld``: on 02:18:35 a sleeping ドラウグル・ウォーカー 16 off withheld the fetch, and the
use deleted a Ring of Speed 13 off with 21 other items) or were asked with ``loot`` False (the
11-08 leave).  So, unless the board is 即死 (threat_tiers ``instant_death``, ``urgent``):

* the hunt piles in the circle are fetched first, nearest first, under their own bound
  (``HUNT_DECISIONS_MAX``, which the ordinary fetch's walks do not spend), for the 11-08 leave's
  use too (``key``'s ``hunt_only``);
* a hostile in view withholds a fetch only when the walk is not survivable (``survivable``: the
  awake shown hostiles' predicted damage over the steps to the pile, plus the plan's reserve,
  threat_projection ``plan_reserve``, reaches the HP); this replaces the 2026-11-18 reading that
  any hostile in view withholds it (n1-c life-216), the ``withheld`` latch kept;
* a hunt pile no way reaches holds the use (``holds``): the caller's answers that erase nothing
  (the stairs, a teleport, the walk; threat_tiers) come first, the use only past the hunt bound.

Supervisor 2026-11-28 (n1-c life-224, the danger bound, ``worsened``): a walk the use waits for is
judged on the board it began on (``MEMORY`` "baseline": the awake hostiles shown and the haste),
and on every later board the scene ends -- the use is made, the begun fetch dropped, no fetch
until the flash (the ``withheld`` latch) -- as soon as the floor is worse than that: a hostile
shown awake that was not (one woke, or an awake one came into the detection), the haste of the
beginning ended (haste_read ``hasted``), or a monster the player does not see acted (an unseen
spell or blow, policy ``_is_unseen_attack_message``; a line an unseen monster speaks, which the
game prints only for an awake monster on a projectable line, monster-move.cpp:596-600 「それ」; a
door or glass burst open, monster-move.cpp:164-167, an awake monster moving out of sight).
n1-c life-224 (Magic-Eater CL47, permanent +26, Angband 95F, 2026-11-28 21:11:32-21:11:37): the use
on the sensed hound pack was due at (29,77) on turn 9050827 with 13 awake hostiles shown; the
fetch walked 37 decisions (99 game turns) to a ring the pick rules destroyed and a Rod of
Disarming while a hellhound came awake into the telepathy on the next board (9050830), 「目を
覚ました」 followed on 9050832, three doors burst open, the haste ended (9050864) and 「それIS
APPROACHING FAST.」 (9050916) was printed; on 9050926 an unseen 巨大戦艦『グレート・シング』 cast a
mana bolt for 280, the use failed (4%) and its rocket (800, mspell-damage-calculator.cpp:81-83)
killed the player.  Measured against the motivation (n1-b life-419's 80F decision window
13909122-13910138, 13 fetch scenes before the use: 0 pickups, so the bound costs none there), the
bound would have ended 10 of the 13 scenes (9 on a new awake hostile, 4 on an unseen actor) and
this one on its second decision.

Supervisor 2026-11-29 (the kill drops, kill_drops; owner 2026-11-29 「…効率化のためにはどちらかを
良くする改良が必要である。」, the killing side chosen): the drops of the bot's own kills that the loot
owner keeps (kill_drops ``kept_piles``: policy ``_loot_candidates``, so the pick rules' junk and the
corpses are not) join the valuables of step 3, nearest first, within the same bound and the same
danger line (``worsened``, ``survivable``).  The measured sample (n1-c life-225 / n1-b life-423,
the measurement's windows, the decision log's ``destruction`` field joined to the fates of the
kill drops that are no corpse, chest, statue or junk): a use erased 57 / 80; 15 / 7 were asked
here and declined "no-valuable" (a weapon, an armour, a book: kinds outside ``VALUABLE_TVALS``),
the ones this answers; 14 / 23 were "worsened" and stay so (the danger line); 0 / 5 were
"nothing-exposed" (no remembered pile in the circle when it was asked); the 11-08 leave's use
(``loot`` False, an awake T1 sensing the player) erased 7 / 2 and is unchanged (a leave, not a
use that waits); 16 / 39 were the immediate-survival uses that never ask this (the emergency
ladder ``_emergency_item``, me_powers' *Destruction* before a Teleport Away, the flee rung
ladder_combat, summon_response's leave: each with an awake hostile in view able to project at
the player) and 5 / 4 had no use record.

Supervisor 2026-11-29 (the awake target, ``target_closes``; owner 2026-11-29 「危険なモンスターを事前
に破壊で排除できなかったことに問題があると思う。」): every walk of a scene -- the clean place, the fetch
and its frontier walk, the hunt piles' -- is made only while no hostile the use leaves is shown
awake within reach: its actions over the walk and the cast (policy ``_monster_actions``) would not
bring the player into its spells' range.  Otherwise the use is made now (``AWAKE_TARGET_CAUSE``,
the ``withheld`` latch to the flash).  The danger line above judges a floor worse than the walk's
first board, so a target awake on that board already ended nothing: n1-a life-545 (Amberite Rogue
CL42, Angband 90F, 2026-11-28 22:51) walked toward the frontier nearest a detected pile on
8584539-8584548 with せっかくだから『コンバット越前』 (speed +60, awake from its first board) sensed 12
off, then 6 off after its blink, and died to two of its rockets (500) on 8584552-8584556.  The
frontier walk (2026-11-23, ``_frontier_step``: the piles the detection showed on floor the map
does not hold) stays for a sleeping target and ends by the same rule.  The measured sample (n1-c
life-225 / n1-b life-423's destruction-loot decisions, the scene's targets the next use's
``leaving``): 41 / 55 of 73 / 126 scenes would end at once, 235 / 432 of 584 / 1,248 walk
decisions saved, 6 / 8 of 15 / 23 pickups not made.

2026-12-15 (owner 2026-12-14/15, ``deferred``): the one verdict (deep_t1_verdict ``loot_first``,
coordinator 2026-12-01) let no item be fetched while an approach to a *Destruction* was committed,
for the approach's loop (n1-b life-424 77F), though no T1 could act.  There (deep_t1_verdict
``deferrable``) the use now waits for the nearest wanted pile it would delete from which it is
still due, by a known way, while ``survivable`` holds over the walk, the pickup and the cast;
asked on every board with the verdict, and the first board either fails after a wait ends the
scene's walks (``URGENT_CAUSE``) and the use is made.  Under ``DESTROY`` (a T1 that can act) the
use stays urgent: ``target_closes`` already refuses every walk while an awake target within the
use's reach (13, or the powered 18) can close into the spell range (18) before the cast.  The uses
that never come through ``loot_then_use`` (the emergency ladder, Teleport Away's, the flee and
threat rungs, the Recall wait's big hit) are not asked and are unchanged.
"""

from __future__ import annotations

from hengbot import destruction_use, full_pack_exchange, game_messages, home_full_dive, hunt_items, kill_drops, loot_frontier
from hengbot.unwanted_kinds import UNWANTED_TVALS
from hengbot.model import (
    Position, TVAL_AMULET, TVAL_POTION, TVAL_RING, TVAL_ROD, TVAL_SCROLL, TVAL_STAFF, TVAL_WAND,
    game_distance,
)

PLACE_REASON = "destruction-loot:place"
FETCH_REASON = "destruction-loot:fetch"
FRONTIER_REASON = "destruction-loot:fetch-frontier"
PICKUP_REASON = "destruction-loot:pickup"
TRIGGER_REASON = "destruction-loot:trigger-autodestroy"
# Owner 2026-11-17 「薬・巻物・魔法道具・指輪・首飾り」.
VALUABLE_TVALS = frozenset({TVAL_POTION, TVAL_SCROLL, TVAL_STAFF, TVAL_WAND, TVAL_ROD,
                            TVAL_RING, TVAL_AMULET})
# The classes no pile is kept for (policy_helpers ``_floor_pile_is_junk``: skeletons, bottles,
# junk, statues, figurines, capture balls).
JUNK_TVALS = UNWANTED_TVALS | {1, 3, 10}
# The farthest (in game distance) a clean place is looked for: a short move beside the T1, not a
# second approach.
PLACE_MAX_DISTANCE = 8
# This module's decisions on a floor between two flashes before the use goes ahead regardless.
DECISIONS_MAX = 40
# The hunt piles' own decisions between two flashes (their fetches and the holds of the use): the
# scene's 40, counted apart so the ordinary fetch's walks do not spend them (supervisor
# 2026-11-28: the 02:17:48 use deleted a 破壊のアミュレット past the spent scene bound).
HUNT_DECISIONS_MAX = DECISIONS_MAX
HELD_CAUSE = "hunt-held"
WORSENED_CAUSE = "worsened"
AWAKE_TARGET_CAUSE = "awake-target"
# The player's actions after the walk before the use lands: the cast itself (``target_closes``).
CAST_ACTIONS = 1
# The pickup's own command before a deferred use (``deferred``): one game command, one player turn.
PICKUP_ACTIONS = 1
# The sounds of a monster out of sight (src/monster-floor/monster-move.cpp:164-167, a door or a
# glass wall burst open by a moving monster) and the actor an unseen monster's line names
# (monster-move.cpp:600, 「それ」 / "It", printed only for an awake monster whose grid is in line of
# sight and projectable to the player, :596).
UNSEEN_SOUNDS = frozenset({"ドアを叩き開ける音がした！", "ガラスが砕ける音がした！",
                           "You hear a door burst open!", "You hear glass breaking!"})
UNSEEN_SPEAKER_PREFIXES = ("それ", "It ")
# {"floor": floor_key, "place": Position | None, "fetch": Position | None (the cell the fetch
#  began on, where the use was due), "withheld": bool (a hostile was in view: no fetch until the
#  flash), "decisions": int, "tried": set of Position, "radius": int (the worst radius of the use
#  due, destruction_use ``worst_radius``), "frontier": Position | None (the frontier the fetch walks
#  to, ``_frontier_step``), "frontiers": set of Position (the ones reached or given up),
#  "declined": (game turn, cause) record only (``declined``), "hunt_decisions": int (the hunt
#  piles' decisions, ``HUNT_DECISIONS_MAX``), "held": the game turn the use was held for a hunt
#  pile no way reaches (``holds``), or None, "baseline": (frozenset of the awake shown hostiles'
#  (index, race), hasted) of the scene's first board a walk could begin on, ``WORSENED_CAUSE``
#  once the floor was worse than it, or None (``worsened``), "targets": frozenset of the indices
#  and "subjects": tuple of the cells of the monsters the use due leaves, "deferred": the game turn
#  ``deferred`` granted the wait on, "granted": a wait was granted in this scene, "cancelled": int
#  and "cancel_turn": the waits urgency ended on this floor and the last one's turn (``record``)}
MEMORY = "_destruction_loot_memory"


def _memory(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        memory = {"floor": snapshot.floor_key, "place": None, "fetch": None, "withheld": False,
                  "decisions": 0, "tried": set(), "radius": destruction_use.WORST_RADIUS,
                  "frontier": None, "frontiers": set(), "declined": (None, None),
                  "hunt_decisions": 0, "held": None, "baseline": None, "targets": frozenset(),
                  "subjects": (), "deferred": None, "granted": False, "cancelled": 0,
                  "cancel_turn": None}
        setattr(policy, MEMORY, memory)
    return memory


def observe(policy, snapshot) -> None:
    """A flash ends the scene: the next use starts with a fresh bound."""
    memory = getattr(policy, MEMORY, None)
    if memory is not None and game_messages.shows(snapshot.messages, destruction_use.FLASH):
        memory["place"] = None
        memory["fetch"] = None
        memory["withheld"] = False
        memory["decisions"] = 0
        memory["hunt_decisions"] = 0
        memory["frontier"] = None
        memory["baseline"] = None
        memory["deferred"] = None
        memory["granted"] = False


def _awake_shown(snapshot) -> frozenset:
    return frozenset((monster.index, monster.race_id)
                     for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
                     if monster.hostile and not monster.asleep)


def _unseen_actor(policy, snapshot) -> bool:
    """A monster the player does not see acted on this board (the module docstring's danger
    bound): an unseen spell or blow, a line an unseen monster spoke, a door or glass burst open."""
    from hengbot.unseen_strike import message_text  # import cycle
    for message in snapshot.messages:
        line = message_text(message)
        if (line in UNSEEN_SOUNDS or line.startswith(UNSEEN_SPEAKER_PREFIXES)
                or policy._is_unseen_attack_message(line)):
            return True
    return False


def _baseline(policy, snapshot) -> tuple:
    from hengbot import haste_read  # import cycle
    return (_awake_shown(snapshot), haste_read.hasted(policy, snapshot))


def worsened(policy, snapshot) -> bool:
    """The floor is worse than on the board the scene's walk began on (``MEMORY`` "baseline",
    recorded here on the first board asked): a hostile shown awake that was not, the haste of
    the beginning ended, or an unseen monster acted (the module docstring's danger bound).  A
    worse floor ends the scene's walks until the flash (``withheld``)."""
    from hengbot import haste_read  # import cycle
    memory = _memory(policy, snapshot)
    baseline = memory.get("baseline")
    if baseline == WORSENED_CAUSE and memory.get("withheld"):
        _decline(memory, snapshot, WORSENED_CAUSE)
        return True
    if baseline is None or baseline == WORSENED_CAUSE or (
            memory.get("fetch") is None and memory.get("place") is None):
        # No walk begun: this board is the one a walk would begin on.
        memory["baseline"] = _baseline(policy, snapshot)
        return False
    awake, hasted = baseline
    if not (_awake_shown(snapshot) - awake
            or (hasted and not haste_read.hasted(policy, snapshot))
            or _unseen_actor(policy, snapshot)):
        return False
    memory["baseline"] = WORSENED_CAUSE
    memory["withheld"] = True
    memory["fetch"] = None
    memory["place"] = None
    _decline(memory, snapshot, WORSENED_CAUSE)
    return True


def target_closes(policy, snapshot, centre=None) -> bool:
    """A hostile the use due leaves (``MEMORY`` "targets", the indices ``key`` was asked with) is
    shown awake -- seen, or sensed with the telepathy's awake state -- and its actions over the
    walk could bring the player into its spells' range before the use lands (supervisor
    2026-11-29, n1-a life-545, the module docstring): the walk is the game distance to the nearest
    untried remembered pile the use at ``centre`` may delete (at least one step) and the cast
    (``CAST_ACTIONS``); the target's actions over those player turns are policy
    ``_monster_actions`` (the p95 of the game's energy law, action_count); one move closes one
    cell, and its spells reach ``MONSTER_SPELL_MAX_RANGE`` (angband-system.cpp:45-48).  A sleeping
    target spends its turns sleeping (monster-processor.cpp:198-200) and closes nothing."""
    from hengbot.policy_constants import MONSTER_SPELL_MAX_RANGE  # import cycle
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key or not memory.get("targets"):
        return False
    here = snapshot.player.position
    awake = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and not monster.asleep and monster.index in memory["targets"]]
    if not awake:
        return False
    piles = [position for position in exposed(policy, snapshot, centre)
             if position not in memory["tried"]]
    walk = max(1, min((game_distance(here, position) for position in piles), default=1))
    turns = walk + CAST_ACTIONS
    speed = snapshot.player.speed
    return any(game_distance(here, monster.position)
               - policy._monster_actions(monster.speed, speed, turns) <= MONSTER_SPELL_MAX_RANGE
               for monster in awake)


def _end_for_awake_target(memory, snapshot) -> None:
    """``target_closes`` held: the scene's walks end until the flash (the ``withheld`` latch)."""
    memory["withheld"] = True
    memory["fetch"] = None
    memory["place"] = None
    memory["frontier"] = None
    _decline(memory, snapshot, AWAKE_TARGET_CAUSE)


def remembered_piles(policy, snapshot) -> set:
    """The remembered floor piles: the loot memory (``_known_loot``, the non-junk piles of known
    grids) and the game's found items (grid_map ``found_items``: the detected ones too, whose
    grids the map may not show) that are not junk only (``JUNK_TVALS``)."""
    piles = set(getattr(policy, "_known_loot", ()))
    piles.update(Position(row[0], row[1]) for row in snapshot.found_items or ()
                 if any(tval not in JUNK_TVALS for tval in row[3:]))
    return piles


def exposed(policy, snapshot, centre=None, radius=None) -> list:
    """The remembered floor piles a use made at ``centre`` (the player's cell) may delete:
    within ``radius`` (by default the worst radius of the use due, ``MEMORY`` "radius", 17 or the
    powered 22)."""
    if radius is None:
        memory = getattr(policy, MEMORY, None)
        radius = (memory.get("radius", destruction_use.WORST_RADIUS)
                  if memory is not None and memory.get("floor") == snapshot.floor_key
                  else destruction_use.WORST_RADIUS)
    return [position for position in remembered_piles(policy, snapshot)
            if destruction_use.in_worst_radius(snapshot, position, centre=centre, radius=radius)]


def _valuable(snapshot, position) -> bool:
    row = next((row for row in snapshot.found_items or ()
                if row[0] == position.y and row[1] == position.x), None)
    return row is not None and any(tval in VALUABLE_TVALS for tval in row[3:])


def _shown_leaving(snapshot, leaving) -> list:
    shown = {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile}
    return [monster for monster in leaving if monster.index in shown]


def _place(policy, snapshot, centre, shown) -> bool:
    return (any(destruction_use.in_sure_radius(snapshot, monster, centre=centre) for monster in shown)
            and not exposed(policy, snapshot, centre))


def _in_view(snapshot, *, awake_only: bool) -> bool:
    return any(monster.hostile and not (awake_only and monster.asleep)
               for monster in snapshot.visible_monsters)


def urgent(policy, snapshot) -> bool:
    """The board is 即死 (threat_tiers ``instant_death``: the one-action projection reaches the
    HP): no hunt pile holds or delays a use."""
    from hengbot import threat_tiers  # import cycle
    return threat_tiers.instant_death(policy, snapshot).holds


def survivable(policy, snapshot, pile, *, extra_turns=0) -> bool:
    """The walk to ``pile`` survives the awake hostiles shown (seen or sensed): their predicted
    damage over the steps to it (game distance, at least one; policy ``_predicted_damage``) and
    ``extra_turns`` more player turns (``deferred``: the pickup and the cast), and the plan's
    reserve (threat_projection ``plan_reserve``: a tenth of the maximum HP or the next action's
    damage) stay below the HP.  No awake hostile shown: survivable."""
    from hengbot.threat_projection import plan_reserve  # import cycle
    awake = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and not monster.asleep]
    if not awake:
        return True
    steps = max(1, game_distance(snapshot.player.position, pile)) + extra_turns
    player = snapshot.player
    reserve = plan_reserve(player.max_hp, policy._predicted_damage(snapshot, awake, turns=1))
    return policy._predicted_damage(snapshot, awake, turns=steps) + reserve < player.hp


def holds(policy, snapshot) -> bool:
    """``key`` held the use on this board for a hunt pile no way reaches: the caller answers
    without it (destruction_use ``loot_then_use``)."""
    memory = getattr(policy, MEMORY, None)
    return (memory is not None and memory.get("floor") == snapshot.floor_key
            and memory.get("held") == snapshot.turn)


def _hunt_exposed(policy, snapshot, memory) -> set:
    """The untried hunt piles (hunt_items ``hunt_piles``) the use due may delete."""
    hunted = hunt_items.hunt_piles(policy, snapshot)
    piles = {position for position in exposed(policy, snapshot)
             if position in hunted and position not in memory["tried"]}
    # A deferred use (``deferred``) waits for the use cells only (``_wanted``): a hunt pile
    # outside them neither is fetched nor holds the use.
    return _use_cells(policy, snapshot, memory, piles) if piles and _deferring(policy, memory, snapshot) else piles


def _hunt_key(policy, snapshot, memory, leaving, *, hunt_only) -> str | None:
    """The hunt piles first (supervisor 2026-11-28, the module docstring): their fetch, else --
    none reachable -- a clean place (``_new_place``, not for ``hunt_only``), else the use held
    (``holds``); within ``HUNT_DECISIONS_MAX``.  None: no hunt pile asks (the 即死 board, none
    exposed, the bound spent, or the walk not survivable: the use or the ordinary fetch as
    before)."""
    # A fetch begun here is walked on by ``continue_fetch`` within ``DECISIONS_MAX`` only: past it
    # the begun fetch would take one step and be dropped on the next board, where the approach or
    # the descent walks back (n1-b life-424 77F 2026-12-01: fetch-frontier '7'/'8' from the use
    # cell (41,21), the walk back the next board, until the loop detector).
    if (urgent(policy, snapshot) or memory["hunt_decisions"] >= HUNT_DECISIONS_MAX
            or memory["decisions"] >= DECISIONS_MAX):
        return None
    deferring = _deferring(policy, memory, snapshot)
    fetchable = _hunt_exposed(policy, snapshot, memory)
    if not fetchable and not (deferring and _unfetched_hunt(policy, snapshot, memory)):
        return None
    answer = _fetch_kept(policy, snapshot, begin=True, hunt_only=True) if fetchable else None
    if answer is None and memory["withheld"]:
        # A hostile in view the walk does not survive: the use as before (``survivable``).
        return None
    if answer is None and deferring and not _quiet(policy, snapshot):
        # A deferred use holds for a hunted pile it cannot fetch only while every hostile shown
        # sleeps out of view (supervisor 2026-12-15, ``_quiet``): else the use as before.
        return None
    if answer is None and not hunt_only and not deferring:
        answer = _new_place(policy, snapshot, leaving)
    memory["hunt_decisions"] += 1
    if answer is None:
        memory["held"] = snapshot.turn
        _decline(memory, snapshot, HELD_CAUSE)
    return answer


def key(policy, snapshot, leaving, *, hunt_only=False) -> str | None:
    """A step or a pickup before the use that leaves ``leaving``, else None (the use is made, or
    -- ``holds`` -- held for an unreachable hunt pile).  Asked through destruction_use
    ``loot_then_use``.  ``hunt_only``: the hunt piles alone (the use the 11-08 leave makes, whose
    ordinary items stay as they were).  None on the finale expedition's way down (owner
    2026-11-24 「寄り道は不要。」, finale_descent): the use is made."""
    from hengbot import finale_descent  # import cycle
    if finale_descent.applies(policy, snapshot):
        return None
    leaving = list(leaving or ())
    if not leaving or not destruction_use.usable(policy, snapshot, leaving=leaving):
        # A deferred fetch (``deferred``) is walked on where a step left the use undue for a
        # moment, whoever asks (the 11-08 leave's ``hunt_only`` too): else that caller's walk or
        # leave would answer between the fetch's steps.
        if hunt_only and not _deferring(policy, _memory(policy, snapshot), snapshot):
            return None
        return _committed(policy, snapshot, leaving)
    # The real circle of the use due (the powered one reaches 22, owner 2026-11-23 loot yield).
    memory = _memory(policy, snapshot)
    memory["radius"] = destruction_use.worst_radius(policy, snapshot, leaving)
    memory["targets"] = frozenset(monster.index for monster in leaving)
    memory["subjects"] = tuple(monster.position for monster in leaving)
    memory["declined"] = (snapshot.turn, None)
    if not exposed(policy, snapshot):
        memory["place"] = None
        _decline(memory, snapshot, "nothing-exposed")
        return None
    # The danger bound (the module docstring, n1-c life-224): a floor worse than the walk's first
    # board makes the use now.
    if worsened(policy, snapshot):
        return None
    # An awake target that can reach the player before the walk ends (supervisor 2026-11-29,
    # n1-a life-545): the use now, no walk, no hold.
    if target_closes(policy, snapshot):
        _end_for_awake_target(memory, snapshot)
        return None
    hunted = _hunt_key(policy, snapshot, memory, leaving, hunt_only=hunt_only)
    if hunted is not None or holds(policy, snapshot) or hunt_only:
        return hunted
    if memory["decisions"] >= DECISIONS_MAX:
        _decline(memory, snapshot, "bound")
        return None
    # A committed fetch's step counts itself (``continue_fetch``, which the ordinary walk asks
    # too): counted once here it went to the bound at half its decisions.  The committed place's
    # walk is counted as before.
    fetching = memory.get("place") is None
    answer = _committed(policy, snapshot, leaving)
    if answer is not None and fetching:
        return answer
    if answer is None and not _deferring(policy, memory, snapshot):
        # The clean place's walk is no fetch: ``deferred`` measured the walk to a pile only.
        answer = _new_place(policy, snapshot, leaving)
    if answer is None:
        answer = _fetch_kept(policy, snapshot, begin=True)
    if answer is not None:
        memory["decisions"] += 1
    return answer


def _decline(memory, snapshot, cause) -> None:
    """Record only: why no step or pickup came before the use on this board (``declined``)."""
    turn, earlier = memory.get("declined") or (None, None)
    if turn != snapshot.turn or earlier is None:
        memory["declined"] = (snapshot.turn, cause)


def declined(policy, snapshot) -> str | None:
    """Record only (destruction_use ``use_report``): why ``key`` answered None on this board --
    "nothing-exposed", "bound" (``DECISIONS_MAX``), "withheld" (a hostile in view), "worsened"
    (the danger bound, ``worsened``), "awake-target" (``target_closes``), "no-valuable"
    (no untried valuable pile or kept kill drop in the circle), "no-way" (none reachable, no
    frontier toward them), "urgent" (a deferral ``deferred`` granted ended)
    -- else None."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return None
    turn, cause = memory.get("declined") or (None, None)
    return cause if turn == snapshot.turn else None


def _committed(policy, snapshot, leaving) -> str | None:
    """The walk to the committed place, while it still serves (``MEMORY``); else the walk to the
    committed pile and its pickup (``continue_fetch``)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return None
    if memory.get("place") is None:
        return continue_fetch(policy, snapshot)
    place = memory["place"]
    shown = _shown_leaving(snapshot, leaving)
    if (memory["decisions"] >= DECISIONS_MAX or not shown or not _place(policy, snapshot, place, shown)
            or worsened(policy, snapshot)
            or target_closes(policy, snapshot, place)
            or not destruction_use.approach_gates(policy, snapshot)
            or snapshot.player.position == place):
        memory["place"] = None
        return None
    found = policy._nearest_goal_and_step(snapshot, lambda grid: grid.position == place)
    if found is None:
        memory["place"] = None
        return None
    step = found[1]
    memory["decisions"] += 1
    policy.last_reason = PLACE_REASON
    return policy._step_toward(snapshot, step)


def _new_place(policy, snapshot, leaving) -> str | None:
    if _in_view(snapshot, awake_only=True):
        return None
    shown = _shown_leaving(snapshot, leaving)
    here = snapshot.player.position
    found = policy._nearest_goal_and_step(snapshot, lambda grid: (
        game_distance(here, grid.position) <= PLACE_MAX_DISTANCE
        and _place(policy, snapshot, grid.position, shown)))
    if found is None:
        return None
    held = _yield_to_walk(policy, snapshot)
    if held is not None:
        return held
    place, step = found
    _memory(policy, snapshot)["place"] = place
    policy.last_reason = PLACE_REASON
    return policy._step_toward(snapshot, step)


def fetch_committed(policy, snapshot) -> bool:
    """A fetch is committed on this floor (``MEMORY`` "fetch")."""
    memory = getattr(policy, MEMORY, None)
    return (memory is not None and memory.get("floor") == snapshot.floor_key
            and memory.get("fetch") is not None)


def continue_fetch(policy, snapshot) -> str | None:
    """The committed fetch on a board where no use asks (``key``'s first test) or where another
    loot walk asks (loot_walk ``normal_yield_key``): the piles a use at the committed cell
    (``MEMORY`` "fetch", where the use was due when the fetch began) may delete are walked to and
    picked up one after another, until none is left, ``DECISIONS_MAX``, the approach's gates
    failing, life danger (owner 2026-11-18 Q3 「命の危険が無ければ取り終える」, loot_walk) or a floor
    worse than the walk's first board (``worsened``, supervisor 2026-11-28); then
    the commitment is dropped and None.  Before Q3 it also ended once no hostile the use leaves
    was shown (n1-c life-216 1117) or remembered by the approach (n1-b life-411 1118), and the
    ordinary loot walk took the board over (n1-b life-411 1119, loot_walk)."""
    from hengbot import deep_t1_verdict, loot_walk  # import cycle

    if not fetch_committed(policy, snapshot):
        return None
    memory = getattr(policy, MEMORY)
    # 50F+: the one verdict's order (deep_t1_verdict ``loot_first``, coordinator 2026-12-01), or
    # the use a T1 that cannot act lets wait for this fetch (``deferred``, 2026-12-15).
    if not (deep_t1_verdict.loot_first(policy, snapshot) or deferred(policy, snapshot)):
        memory["fetch"] = None
        return None
    if (memory["decisions"] >= DECISIONS_MAX
            or worsened(policy, snapshot)
            or not destruction_use.approach_gates(policy, snapshot)
            or loot_walk.life_danger(policy, snapshot)):
        memory["fetch"] = None
        return None
    if target_closes(policy, snapshot, memory["fetch"]):
        _end_for_awake_target(memory, snapshot)
        return None
    answer = _fetch_kept(policy, snapshot, memory["fetch"])
    if answer is not None:
        memory["decisions"] += 1
    return answer


def walk_held(policy, snapshot) -> str | None:
    """The ordinary loot walk in progress, continued in place of the approach's own step
    (loot_walk ``approach_yield_key``) within this module's bound: counted as a decision of the
    scene, so past ``DECISIONS_MAX`` the approach walks on (owner 2026-11-18 Q3 「上限40回は残す」)."""
    memory = _memory(policy, snapshot)
    if memory["decisions"] >= DECISIONS_MAX:
        return None
    held = _yield_to_walk(policy, snapshot)
    if held is not None:
        memory["decisions"] += 1
    return held


def _yield_to_walk(policy, snapshot) -> str | None:
    """Owner 2026-11-18 Q3: a place or a fetch about to begin leaves the board to the ordinary
    loot walk in progress (loot_walk ``fetch_yield_key``); asked only once one would begin, so a
    use with nothing to begin is made as before."""
    from hengbot import loot_walk  # import cycle

    return loot_walk.fetch_yield_key(policy, snapshot)


def _wanted(policy, snapshot, memory, centre, *, hunt_only=False) -> tuple:
    """(the untried piles the fetch walks to, the hunt piles): of the remembered piles a use at
    ``centre`` may delete, the hunt piles (hunt_items ``hunt_piles``, not on the 即死 board) and,
    with none and not ``hunt_only``, the valuables (``VALUABLE_TVALS``) and the kill drops the
    loot owner keeps (kill_drops ``kept_piles``, supervisor 2026-11-29).  The one choice of what
    is worth a walk before a use (``_fetch`` and ``deferred``).  While a use is deferred
    (``_deferring``) only the piles from which the use is still due are kept: a subject the use
    leaves (``MEMORY`` "subjects") in the sure radius and nothing spared in the worst one
    (destruction_use ``use_cell``), so the pickup ends where the cast is made."""
    untried = {position for position in exposed(policy, snapshot, centre)
               if position not in memory["tried"]
               # The full Home's dive fetches no pile it would leave (home_full_dive, coordinator
               # 2026-12-22 decision A).
               and not home_full_dive.kept_out(policy, snapshot, position)}
    if untried and _deferring(policy, memory, snapshot):
        untried = _use_cells(policy, snapshot, memory, untried)
    hunted = frozenset() if urgent(policy, snapshot) else hunt_items.hunt_piles(policy, snapshot)
    piles = untried & hunted
    if not piles and not hunt_only:
        # The kill drops the loot owner keeps join the valuables (kill_drops, supervisor
        # 2026-11-29): the nearest of either is walked to first.
        drops = kill_drops.kept_piles(policy, snapshot)
        piles = {position for position in untried
                 if _valuable(snapshot, position) or position in drops}
    return piles, hunted


def _use_cells(policy, snapshot, memory, piles) -> set:
    """The ``piles`` a use made on them still reaches a subject of (``_wanted``)."""
    # The powered use due (``MEMORY`` "radius" its worst radius 22) reaches its subjects from 18.
    powered = memory.get("radius") == destruction_use.POWERED_WORST_RADIUS
    return destruction_use.use_cells(policy, snapshot, memory.get("subjects") or (), piles,
                                     powered=powered)


# Why ``deferred`` refused a deferral it had granted in this scene (``declined``).
URGENT_CAUSE = "urgent"


def _deferring(policy, memory, snapshot) -> bool:
    """``deferred`` granted the wait on this board, and ``loot_first`` (asked again: an approach
    forgotten later in the decision lets the ordinary fetch answer) still refuses."""
    from hengbot import deep_t1_verdict  # import cycle
    return (memory.get("deferred") == snapshot.turn
            and not deep_t1_verdict.loot_first(policy, snapshot))


def _quiet(policy, snapshot) -> bool:
    """No hostile in view, every shown hostile asleep, and the hunted fetch's own safety gate
    (hunted_fetch ``refusal``) finds nothing: a use now would be pre-emptive only (``deferred``'s
    hold for a hunted pile it cannot fetch yet, supervisor 2026-12-15)."""
    from hengbot import hunted_fetch  # import cycle
    return (not any(monster.hostile for monster in snapshot.visible_monsters)
            and not any(monster.hostile and not monster.asleep
                        for monster in snapshot.detected_monsters)
            and hunted_fetch.refusal(policy, snapshot) is None)


def _unfetched_hunt(policy, snapshot, memory) -> set:
    """The hunted piles (hunted_fetch ``piles``: hunt_items ``hunted_piles``, the Ring of Speed
    while the speed row is missed, the one definition) the use due may delete and no fetch here
    has tried, use cells or not (``_hunt_key``'s hold)."""
    from hengbot import hunted_fetch  # import cycle
    hunted = hunted_fetch.piles(policy, snapshot)
    if not hunted:
        return set()
    return {position for position in exposed(policy, snapshot)
            if position in hunted and position not in memory["tried"]}


def deferred(policy, snapshot, leaving=None) -> bool:
    """Where the one verdict (deep_t1_verdict ``loot_first``) lets no item be fetched first only
    for the committed approach to a *Destruction* (deep_t1_verdict ``deferrable``: no T1 can act):
    whether the use may wait for the fetch of a wanted pile it would delete (``_wanted``), from
    which it is still due (``_use_cells``), by a known way.

    Owner 2026-12-14 (verbatim) 「…80F以降探索の効率化を進める必要がある。安全を損なわないことが
    前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければ
    ならない。」 and 2026-12-15 「3キャラクターも十時間以上の単位でタイムが悪化しているので運だけで
    済ますわけにはいかない。効率化を進める必要がある。」.  n1-e life-011 (93-95F): of 87 floor items
    seen, 31 picked up and 31 erased by its own *Destruction* (4 of 8 rings, one an unidentified Ring
    of Speed), about 4.9 uses a floor.

    The bound of the wait is the fetch's own survival reading (``survivable``) over the walk to the
    nearest such pile, the pickup (``PICKUP_ACTIONS``) and the cast (``CAST_ACTIONS``), asked
    again on every board with the verdict.  The first board either fails after a wait was granted
    ends the scene's walks until the flash (``URGENT_CAUSE``, the ``withheld`` latch: no walk starts
    again) and the use is made as before.  The fetch's other gates (``worsened``,
    ``target_closes``, the scene's bounds) still hold over it; no frontier is walked and no clean
    place is begun.  ``leaving``: the use's subjects (the caller's set), else the scene's
    (``MEMORY`` "subjects").  With no such pile, a hunted pile (hunted_fetch ``piles``) the use
    would delete and no known way reaches still holds the use while ``_quiet``, through
    ``_hunt_key``'s hold and its bound ``HUNT_DECISIONS_MAX`` (40 decisions).  Supervisor
    2026-12-15 under the owner's 2026-12-15 delegation 「ゲームに関する決定は君が判断してよい」: this
    narrows owner 2026-11-17 「両方の条件を外して直して」 (a sleeping T1 in the radius is used on)
    for that state only."""
    from hengbot import deep_t1_verdict  # import cycle

    memory = _memory(policy, snapshot)
    if memory.get("deferred") == snapshot.turn:
        return True
    if (not deep_t1_verdict.deferrable(policy, snapshot) or memory.get("withheld")
            or urgent(policy, snapshot)):
        _cancel(memory, snapshot)
        return False
    if leaving:
        leaving = list(leaving)
        memory["subjects"] = tuple(monster.position for monster in leaving)
        memory["radius"] = destruction_use.worst_radius(policy, snapshot, leaving)
    here = snapshot.player.position
    memory["deferred"] = snapshot.turn  # ``_wanted`` keeps the use cells only
    piles, _hunted = _wanted(policy, snapshot, memory, memory.get("fetch") or here)
    if not piles:
        if _quiet(policy, snapshot) and _unfetched_hunt(policy, snapshot, memory):
            # A hunted pile the use would delete and no walk reaches here, every hostile shown
            # asleep out of view: the use is held by the hunt's own bound (``_hunt_key``,
            # ``holds``, ``HUNT_DECISIONS_MAX`` 40 decisions; supervisor 2026-12-15 under the
            # owner's delegation, narrowing owner 2026-11-17 「両方の条件を外して直して」 for this
            # state only).
            memory["granted"] = True
            return True
        # Nothing left to wait for: the wait ends without urgency and the use is made.
        memory["deferred"] = None
        memory["granted"] = False
        return False
    nearest = min(piles, key=lambda position: game_distance(here, position))
    if survivable(policy, snapshot, nearest, extra_turns=PICKUP_ACTIONS + CAST_ACTIONS):
        memory["granted"] = True
        return True
    memory["deferred"] = None
    _cancel(memory, snapshot)
    return False


def _cancel(memory, snapshot) -> None:
    """A deferral granted earlier in the scene (``MEMORY`` "granted") ends: no walk until the
    flash, the use as before; counted (``record``)."""
    memory["deferred"] = None
    if not memory.get("granted"):
        return
    memory["granted"] = False
    memory["withheld"] = True
    memory["fetch"] = None
    memory["place"] = None
    memory["frontier"] = None
    memory["cancelled"] = memory.get("cancelled", 0) + 1
    memory["cancel_turn"] = snapshot.turn
    _decline(memory, snapshot, URGENT_CAUSE)


def record(policy, snapshot) -> dict | None:
    """Record only (life_records, arrival_record ``lo``): this floor's deferral facts --
    ``deferred`` the game turn the wait was last granted, ``cancel_turn`` the last one urgency
    ended it on -- else None."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return None
    return {"deferred": memory.get("deferred"), "cancel_turn": memory.get("cancel_turn")}


def _fetch_kept(policy, snapshot, centre=None, *, begin=False, hunt_only=False) -> str | None:
    """``_fetch``; a deferred use (``deferred``) that finds nothing to walk to leaves the
    fetch begun before it (``MEMORY`` "fetch", "frontier") as it was, so ``continue_fetch`` goes
    on with it once ``loot_first`` allows (the n1-b life-411 6265530 fetch, the 1118 test)."""
    memory = _memory(policy, snapshot)
    kept = ((memory["fetch"], memory.get("frontier"))
            if _deferring(policy, memory, snapshot) else None)
    answer = _fetch(policy, snapshot, centre, begin=begin, hunt_only=hunt_only)
    if answer is None and kept is not None and not memory.get("withheld"):
        memory["fetch"], memory["frontier"] = kept
    return answer


def _fetch(policy, snapshot, centre=None, *, begin=False, hunt_only=False) -> str | None:
    """The step toward (or the pickup of) the nearest untried valuable pile a use at ``centre``
    (the player's cell by default, where the use is due) may delete, the hunt piles (hunt_items
    ``hunt_piles``) before the others and, with ``hunt_only``, alone (supervisor 2026-11-28; not
    on the 即死 board, ``urgent``); ``centre`` is committed (``MEMORY`` "fetch") while such a
    pile is left, else dropped and None.  A hostile in view the walk does not survive
    (``survivable``) withholds the fetch until the flash (``MEMORY`` "withheld", n1-c life-216
    1118).  A fetch to ``begin`` continues the ordinary loot walk in progress instead (loot_walk
    ``fetch_yield_key``, owner 2026-11-18 Q3)."""
    memory = _memory(policy, snapshot)
    here = snapshot.player.position
    centre = here if centre is None else centre
    memory["fetch"] = None
    if memory.get("withheld"):
        _decline(memory, snapshot, "withheld")
        return None
    piles, hunted = _wanted(policy, snapshot, memory, centre, hunt_only=hunt_only)
    if piles and _in_view(snapshot, awake_only=False) and not survivable(
            policy, snapshot, min(piles, key=lambda position: game_distance(here, position))):
        memory["withheld"] = True
        _decline(memory, snapshot, "withheld")
        return None
    if not piles:
        _decline(memory, snapshot, "no-valuable")
        return None
    if here in piles:
        if begin and not _deferring(policy, memory, snapshot):
            held = _yield_to_walk(policy, snapshot)
            if held is not None:
                return held
        # A full pack makes room for a hunt pile by its cheapest spare (full_pack_exchange,
        # supervisor 2026-11-28 rule 4); the pickup follows on the next board.
        pickup = (full_pack_exchange.key(policy, snapshot, policy._strategic_hostiles(snapshot),
                                         only=frozenset({here}))
                  if here in hunted else None)
        if pickup is not None:
            memory["fetch"] = centre
            return pickup
        pickup = policy._current_floor_item_key(
            snapshot, pickup_reason=PICKUP_REASON, trigger_reason=TRIGGER_REASON)
        if pickup is None or policy.last_reason == PICKUP_REASON:
            # Taken now, or refused (a full pack, a pile the budget refuses): not gone to again.
            memory["tried"].add(here)
        if pickup is not None:
            memory["fetch"] = centre
            return pickup
        piles.discard(here)
        if not piles:
            _decline(memory, snapshot, "no-valuable")
            return None
    found = policy._nearest_goal_and_step(snapshot, lambda grid: grid.position in piles)
    reason = FETCH_REASON
    if found is not None:
        step = found[1]
        memory["frontier"] = None
    else:
        # A deferred use (``deferred``) waits for a known way only: a frontier walk is longer
        # than the steps it was measured for.
        step = None if _deferring(policy, memory, snapshot) else _frontier_step(policy, snapshot, piles, memory)
        reason = FRONTIER_REASON
        if step is None:
            _decline(memory, snapshot, "no-way")
            return None
    if begin and not _deferring(policy, memory, snapshot):
        held = _yield_to_walk(policy, snapshot)
        if held is not None:
            return held
    memory["fetch"] = centre
    policy.last_reason = reason
    return policy._step_toward(snapshot, step)


def _frontier_step(policy, snapshot, piles, memory):
    """No known way leads to the ``piles``: the step toward the reachable remembered frontier
    nearest them (loot_frontier ``frontier_path``, owner 2026-11-13 「その品の方へ探索を寄せる」),
    kept as ``MEMORY`` "frontier" until it is stood on (then spent, ``MEMORY`` "frontiers") or
    no longer reachable; None with none.  Within the scene's bound (``DECISIONS_MAX``).

    The 2026-11-23 loot yield study (C:/hengband-backups/pdca/loot-yield-1123): of the uses with no
    hostile in view in the scene that deleted valuables known to the bot, every one replayed had
    refused the fetch here for want of a known way (the piles the absorbed detection showed in a
    room whose floor the map did not hold): n1-c life-221 (Angband 80F, turn 4392698) at (49,88),
    the potions and scrolls six cells west on unknown floor; n1-b life-416 (Angband 95F, turn
    4038441) at (20,11), two Speed rings and a potion in a walled room five cells off."""
    here = snapshot.player.position
    spent = memory["frontiers"]
    goal = memory.get("frontier")
    if goal == here:
        spent.add(goal)
        goal = None
    path = []
    if goal is not None and goal not in spent:
        path = loot_frontier.frontier_path(policy, snapshot, [goal], spent=spent)
        if not path or path[-1] != goal:
            spent.add(goal)
            path = []
    if not path:
        path = loot_frontier.frontier_path(policy, snapshot, piles, spent=spent)
    if not path:
        memory["frontier"] = None
        return None
    memory["frontier"] = path[-1]
    return path[0]
