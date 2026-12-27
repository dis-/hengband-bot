"""50F+: the player's own teleport only on 即死 by the monsters with a line of fire.

Owner 2026-11-14 (verbatim): 「50F以降のテレポートの条件を厳しくする。深い階層のテレポートには
即死抽選があるためである。射線の通っている敵の合計予測被害95%が現在HPを上回るとき=即死のとき
のみ。当てはまらない時は破壊または近寄って破壊を試みる。」

``allows``: on a dungeon floor of depth ``policy_constants.DEEP_FLOOR_DEPTH`` or deeper where the
tiers act (threat_tiers.acts_here: not on an approved quest plan's floor, whose own order stands, nor in
town, a store, the arena or the wilderness), the self-teleport -- Teleportation and Phase Door
scrolls, the Staff of Teleportation, the absorbed Teleportation; anything that moves the player
to a random cell (spells-teleport.cpp teleport_player) -- is allowed only when the summed
one-turn p95 of the monsters that have a line of fire to the player (line_of_fire, the game's
projectable at range 18) reaches the current HP.  It is the 即死 test's sum (instant_death: the
next action's operational p95 of the engagement, each monster at its adjusted speed, plus the
observed unseen loss, ``>=`` the HP as there) with every monster without a line of fire left out
(an unseen attacker whose damage reached the player has one: ``fire_p95``).  Not covered (owner's
reading of 2026-11-14): Teleport Away (it moves the monster), Teleport Level, Word of Recall,
stairs.

``substitute``: where a rung would read or cast that teleport and ``allows`` refuses it, the
answer is *Destruction* -- destruction_use's ``key`` with the concerned monsters as the hostiles
it leaves (its sure radius 13, cmd-usestaff.cpp:282 and scroll-read-executor.cpp:342 13 +
randint0(5); its gates: a clear head, a reliable means with a charge, a floor the game destroys,
no guardian or hurt quest target in its worst radius; any concerned monster within the sure
radius, owner 2026-11-17 Q1; with none in it but one within 18 and nothing spared within 22, the
absorbed power through Powerful Activation, destruction_use ``_powered_scene``, owner 2026-12-12
「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険なモンスターを消す」) -- else
the walk toward the most dangerous concerned monster from
contact (destruction_use ``reach_subject``) until one is within the sure radius (threat_tiers.approach_key for monsters known by detection alone; the
same walk for one in view).  The concerned monsters are the hostiles of the engagement, awake or
asleep, that hurt from contact (``threat_prediction(contact=True)``, as the tiers judge a far
monster), but those *Destruction* spares (destruction_use ``spares``: the active quest's target,
and the floor's guardian unless it is T1 alone, owner 2026-11-17 Q3):
the rungs that read the teleport leave sleeping monsters too (a summoner asleep may summon on
its next move, policy_combat ``_summoner_may_summon_next_turn``; owner 2026-11-07 「強い敵からは
離れる」 asleep or not; destruction_use ``_threat_in_reach``, owner 2026-11-09 B, awake or asleep).
Until 2026-11-16 only the awake counted, so a teleport read for a sleeping summoner found no
concerned monster and read Recall: n1-c life-216 (64F, HP 784/784, the absorbed *Destruction*
at 22 charges) read it on the first board after the town's Recall, a sleeping ミッド・タイタン at 15.  Every rung that reads a relocation scroll passes ``_read_key`` or
``_issue_emergency_consumable`` (or composes the read beside ``_anti_teleport_takeoff_key``), and
the staff and absorbed casts pass ``threat_escape.blind_teleport_key`` or
``teleport_follower.device_teleport_key``: the substitute is asked there.

No teleport off the 即死 board (``_refused_key``).  With no concerned monster, or none
*Destruction* can be used on now and no walk toward one (confused, the means spent or
unreliable, the guardian in the circle, a failed use's fallback, no known way), the floor is
left by Word of Recall (``RECALL_REASON``), not by the teleport: the owner's rule names the
即死 board as the only one the teleport is read on, and 2026-11-14 「50F以降で破壊手段なしの探索
は許可しない。敵への対処以前に手段が尽きた時点で帰還させる。」  Until 2026-11-15 this branch read the
teleport as before; n1-b life-397 (Angband 79F, 10:48) read Teleportation so at full HP with no
monster in view (the sum with a line of fire 0), landed beside a dragon pit and died before its
next turn, and the life had read twenty such teleports in three hours on 64F, 79F and 80F.
Recall is not read on a quest floor (it fails the quest), nor while it is already counting
down (a second read cancels it), nor blind or confused.

No means (``no_means``, ``NO_MEANS_BRANCH``): no Recall, and no concerned monster or none
*Destruction* answers (no use on it, no walk toward one).  The owner's rule has no teleport here
either, so the self-teleport is not offered at all: the finders of the Teleportation and Phase Door scrolls
(policy ``_find_teleport_scroll``, ``_find_phase_scroll``), the blind and the follower ladders'
staff and absorbed Teleportation (threat_escape ``blind_teleport_means``, teleport_follower
``pack_teleport_means``) and the breeders' read answer none, and the combat and survival ladder
acts as it does without a teleport (the heal, the Speed dose, the fight, the choke).  The
decision record carries ``{"branch": "deep-teleport:no-means-fight"}`` (``report``).  Until
2026-11-15 the teleport was read there as the last means; no other answer is given in its
place.  A read that still reaches ``substitute`` there is refused with a search
turn under ``HOLD_REASON``.  But when the sum with the casters whose balls and breaths reach a
grid beside the player from where they stand (``offset_fire_p95``, the damage estimate's own
reading, owner 2026-11-15 Q5) reaches the HP there, the teleport is offered and allowed
(``lethal_without_means``, 2026-12-12, n1-c life-236).

The movement teleports (``movement_refused``): the stuck and livelock escapes, the
*Destruction* circle's leave and the veto enclosure's leave read a teleport with no monster
prompting it, so their askers do not reach the read on 50F+ off the 即死 board.  Owner
2026-11-15, asked how the stuck escape leaves without it: 「岩石溶解で掘る・だめなら帰還」.
``stuck_key`` answers in their place: the walk to the nearest known staircase the floor may
be left by or the nearest frontier when one is reachable after all (``STUCK_WALK_REASON``),
else Stone to Mud along the route that melts the fewest walls to one (retreat_enclosure's
route, the absorbed power before a carried wand; ``STUCK_MELT_REASON``), else Recall
(``STUCK_RECALL_REASON``).  The walk and the melt hold the stuck count, so the escape goes on
until the player stands on a goal; there the count restarts and the floor's own ladder (the
explore, the stairs) takes over, and that goal is not walked to again on the floor visit.  Where
the explore is over (explored_floor ``spent``) nothing takes over on a frontier, so none is a
goal: the staircases alone are, by the walk, the crossing and the melt, then Recall
(``_explore_takes_over``, 2026-12-24).
A wall the beam left me_powers.FAILURES_PER_PLACE times is no route (retreat_enclosure
``meltable``), so a dig that does not get out ends in Recall.  Inside the player's own
*Destruction* circle, whose grids the map forgot, the walk may cross them before the melt
(``_crossing_key``, destroyed_ground ``crossing_step``, 2026-12-14): the stairs first, the
frontiers beyond the circle next, under the leave the circle's far edge (destroyed_ground
``edge``) last.

Stairs first under the leave (2026-12-01, the owner's 2026-11-26 leave to change in-game choices
on numbers; the 2026-11-15 order "the nearest of the stairs and the frontiers" is replaced while
deep_t1_verdict answers ``LEAVE``).  The 50F+ decision rows of n1-a life-546, n1-b life-424 and
n1-c life-227 (2026-12-01 08:39-13:18): ``stuck:deep-walk`` was 17%, 36% and 33% of the 50F+
decisions; of 529 LEAVE stretches with a stuck walk, 479 knew a staircase at the start (the
nearest a median 14-15 steps off in a straight line) and only 99 ended by leaving the floor;
the stretches took a median 41-63 walk decisions (p90 232-293).  Under ``LEAVE``: a staircase
the floor may be left by (an up staircase, or a downstairs the direct descent admits: ladder_descent ``direct_descent_admitted``,
the gate deep_t1_verdict ``_down_stairs_key`` takes it on) is walked to before any frontier;
with no known way to one (the rod's detect_all shows stairs, not the floor between), the
frontiers nearer a staircase than the player first (``_toward_stairs``); after
``LEAVE_FRONTIER_STEPS`` steps toward a frontier on the floor visit Recall is read in place of
the next one.  The frontier picked is kept while it is still one with a route (2026-12-02,
``_tour_step``: the "nearer a staircase than the player" set moves with the player).
Elsewhere (the stuck and livelock escapes with no T1 to leave) the order stays.

One answer (2026-12-01, MAINTAINABILITY 3): the two other last resorts of a floor the player
cannot move on from, the idle ladder's last Recall (policy ``_town_idle_key``) and the
navigation livelock's valve (``livelock_key``), ask ``stuck_key`` too on a
``movement_refused`` floor.  n1-c life-227 (Angband 77-90F, 2026-11-30 23:26 - 2026-12-01
00:20) read Recall there 14 times at full HP with no hostile in view, stairs known.

The landing in fire.  Owner 2026-11-14 (n1-c life-207, 金鉱80F, a small cave floor: five
Teleportation scrolls each landed within the ストーム・ワイアーム's line of fire, spells-teleport.cpp
teleport_player_aux picking among the farther half of the floor's few cells), verbatim
「前の着地が射線内なら次は *破壊*」: on the 即死 board, when the previous Teleportation on this floor
(scroll, staff or absorbed power; not Phase Door, whose short hop lands in sight by design) landed
with a monster that had a line of fire before it still having one on the landing board, and that
monster is now within *Destruction*'s sure radius and *Destruction* can be used on it, ``allows``
refuses the next teleport and ``substitute`` answers with *Destruction* leaving those monsters.
The first teleport keeps the 11-13 order (the scroll before *Destruction*).  ``note_teleport``
remembers each Teleportation ``substitute`` lets through; ``observe`` settles it on the next board
of the floor (a board where the player has not moved forgets it: the read was not taken).
"""

from __future__ import annotations

from weakref import WeakKeyDictionary

from dataclasses import dataclass

from hengbot import return_start
from hengbot import cross_rules, deep_recall_loot, line_of_fire, no_ac_recall, recall_wait_teleport, ring_band, search_ban
from hengbot.item_reservation import decision_memo
from hengbot.model import SV_SCROLL_PHASE_DOOR, SV_SCROLL_TELEPORT, TVAL_SCROLL, game_distance
from hengbot.policy_constants import DEEP_FLOOR_DEPTH

SCROLL_SVALS = frozenset({SV_SCROLL_TELEPORT, SV_SCROLL_PHASE_DOOR})
DESTRUCTION_SUFFIX = ":deep-teleport"
LANDED_SUFFIX = ":teleport-landed-in-fire"
MEMORY = "_deep_teleport_landing"
RECALL_REASON = "deep-teleport:recall"
HOLD_REASON = "deep-teleport:hold"
STUCK_WALK_REASON = "stuck:deep-walk"
STUCK_MELT_REASON = "stuck:deep-stone-to-mud"
STUCK_RECALL_REASON = "stuck:deep-recall"
CAST_SUFFIX = ":absorbed-power"  # me_absorbed_substitutes.CAST_SUFFIX (import cycle)
# The stuck escape's steps on the way to a goal: the stuck count holds (policy_observation).
STUCK_HELD_REASONS = frozenset({STUCK_WALK_REASON, STUCK_MELT_REASON, STUCK_MELT_REASON + CAST_SUFFIX})
STUCK_MEMORY = "_deep_stuck_reached"  # (floor_key, frozenset of the goals reached)
# Under the deep_t1_verdict LEAVE, the steps of the floor visit's stuck walk toward a frontier (no
# staircase walked to) before Recall is read in place of the next one (2026-12-01, the 50F+
# decision rows of n1-a life-546, n1-b life-424 and n1-c life-227, 2026-12-01 08:39-13:18: of the
# 99 LEAVE stretches with a stuck walk that ended by leaving the floor, 90% took at most 298 walk
# decisions (p50 20, p75 95, the most 599); a frontier is never stood on -- it is seen and stops
# being one as the walk comes near -- so the reached goals (``STUCK_MEMORY``) count none of them).
LEAVE_FRONTIER_STEPS = 298
# (floor_key, the frontier steps walked under LEAVE, the game turn of the last one counted, the
# goal the stuck walk heads for (``_tour_step``: the leave's frontier 2026-12-02, the walk outside
# the leave too 2026-12-11))
LEAVE_TOUR_MEMORY = "_deep_leave_tour"
# (floor_key, spent): this floor's navigation livelock was handed to ``stuck_key``
# (``livelock_key``); spent: a later trip of the floor reads Recall.
VALVE_MEMORY = "_deep_livelock_valve"
NO_MEANS_BRANCH = "deep-teleport:no-means-fight"
NO_MEANS_NOTE = "_deep_teleport_no_means"    # the turn the finders held the teleport back on
_NO_MEANS_BUSY = "_deep_teleport_no_means_busy"  # the predicate is being computed (re-entry)


@dataclass
class Landing:
    """``pending``: (floor, turn, position, indices with a line of fire) of the Teleportation let
    through; ``landed``: (floor, indices still with one on its landing board)."""
    pending: tuple | None = None
    landed: tuple | None = None


def _memory(policy) -> Landing:
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        memory = Landing()
        setattr(policy, MEMORY, memory)
    return memory


def applies(policy, snapshot) -> bool:
    """A 50F+ floor where the tiers act, but the 99F/100F battle's (angband_finale_battle): the
    owner's 2026-11-20 directive names its own Teleportation there (「召喚または攻撃を受けてHPが
    800を下回ったとき、または対象が距離2より近づいたときテレポートの巻物で離脱する」)."""
    from hengbot import angband_finale_battle, deep_climb, destruction_use, threat_tiers  # noqa: F401 -- import cycle

    # Owner 2026-11-22 「上りの間は即死以外でもテレポートを許す」: the Castle's climb off 50F+
    # (deep_climb) reads the teleport as above 50F.
    return (snapshot.dungeon_level >= DEEP_FLOOR_DEPTH and threat_tiers.acts_here(policy, snapshot)
            and not angband_finale_battle.applies(policy, snapshot)
            and not deep_climb.on_floor(policy, snapshot))


def fire_p95(policy, snapshot) -> int:
    """The next action's p95 of the engagement's monsters with a line of fire, read as the
    damage estimate reads it (line_of_fire ``danger``: owner 2026-11-15,
    maintainability review Q5 「被害の見積りと同じにする」; it read line_of_fire.counting, which
    takes an unknown grid for a wall, before).

    Plus the observed unseen loss, the correction the 即死 test adds (threat_projection
    ``unseen_correction``, instant_death's own reader): damage that reached the player is proof
    of a line of fire (line_of_fire ``note(proof=True)``), so an unseen attacker is not a monster
    "without a line of fire".  n1-c life-216 (Angband 80F, 2026-11-18): while Recall counted
    down an unseen はぐれメタル took 369 and then 228 per board; 即死 held (HP 261, 133), but this
    sum read 0, so no teleport was offered (``no_means``) and the character died waiting."""
    return fire_reading(policy, snapshot)[0]


def fire_reading(policy, snapshot) -> tuple:
    """(``fire_p95``, the engagement's monsters, at their adjusted speed, with a line of fire to
    the player): one computation per decision (``decision_memo``).  The in-fire monsters are also
    the deep exposure record's reading of a board (deep_exposure ``board_facts``, record only)."""
    from hengbot import destruction_use, threat_tiers  # noqa: F401 -- import cycle

    from hengbot.threat_projection import _with_adjusted_speed, unseen_correction

    def compute():
        hostiles = [_with_adjusted_speed(monster)
                    for monster in threat_tiers.engagement(policy, snapshot)]
        if not hostiles:
            return 0, ()
        rows = in_fire_p95(policy, snapshot, hostiles)
        in_fire = sum(p95 for _monster, p95 in rows)
        return (in_fire + unseen_correction(policy, snapshot, hostiles),
                tuple(monster for monster, _p95 in rows))
    return decision_memo(policy, "deep_teleport.fire_p95", snapshot, None, compute)


def lethal(fire: int, hp: int) -> bool:
    """The owner's 2026-11-14 comparison: the summed p95 of the monsters with a line of fire
    (``fire_p95``) reaches the current HP -- the 即死 board the 50F+ teleport is read on."""
    return fire >= hp


def instant_death_in_fire(policy, snapshot) -> bool:
    """This board is the 50F+ teleport's 即死 board (``lethal`` on ``fire_p95``)."""
    return lethal(fire_p95(policy, snapshot), snapshot.player.hp)


def in_fire_p95(policy, snapshot, hostiles) -> list:
    """(monster, its next action's operational p95) of each of ``hostiles`` (at their adjusted
    speed) with a line of fire to the player (line_of_fire ``danger``): ``fire_p95``'s terms,
    also the unseen retreat's reading of a monster that came into view (policy_supply
    ``_unseen_retreat_key``)."""
    if not hostiles:
        return []
    rows = policy.threat_prediction(snapshot, hostiles, 1).get("monsters", ())
    # The row's count of actions is the p95 of the game's energy law (policy._monster_actions,
    # action_count; supervisor 2026-11-29, n1-b life-423: 3 rockets of 250 at HP 507 before the
    # player's next action, the cap's 2 had read 500).
    return [(monster, row.get("operational_contribution", 0))
            for monster, row in zip(hostiles, rows)
            if line_of_fire.danger(policy, snapshot, monster)]


def _offset_from_here(policy, snapshot, monster) -> bool:
    """An awake caster without a line to the player's grid whose balls and breaths reach the
    player from where it stands: the game aims them at a grid beside the player that is
    projectable from the monster (mspell-lite.cpp:208-230 decide_lite_projection,
    adjacent_grid_check; check_thrown_mspell, mspell-attack.cpp:211-262, keeps the balls and
    breaths), and the damage estimate counts that cast (policy ``_offset_spell_reach`` with no
    move first).  A cast after the monster's own walk (``moves`` above 0) is not counted."""
    if monster.asleep or monster.max_ranged_damage <= 0:
        return False
    reach = policy._offset_spell_reach(snapshot, monster)
    return reach is not None and reach[0] == 0


def offset_fire_p95(policy, snapshot) -> int:
    """``fire_p95`` with the casters ``_offset_from_here`` counted too: the line of fire read
    as the damage estimate reads it (owner 2026-11-15 maintainability review Q5 「被害の見積りと
    同じにする」).  Asked only where ``fire_p95`` leaves no means (``lethal_without_means``)."""
    from hengbot import threat_tiers  # noqa: F401 -- import cycle

    from hengbot.threat_projection import _with_adjusted_speed, unseen_correction

    def compute():
        hostiles = [_with_adjusted_speed(monster)
                    for monster in threat_tiers.engagement(policy, snapshot)]
        if not hostiles:
            return 0
        rows = policy.threat_prediction(snapshot, hostiles, 1).get("monsters", ())
        in_fire = sum(row.get("operational_contribution", 0)
                      for monster, row in zip(hostiles, rows)
                      if line_of_fire.danger(policy, snapshot, monster)
                      or _offset_from_here(policy, snapshot, monster))
        return in_fire + unseen_correction(policy, snapshot, hostiles)
    return decision_memo(policy, "deep_teleport.offset_fire_p95", snapshot, None, compute)


def _destruction_answers(policy, snapshot) -> bool:
    """A concerned monster *Destruction* is used on now or walked toward: the answer off the
    即死 board (``no_means``, ``lethal_without_means``)."""
    from hengbot import destruction_use

    targets = concerned(policy, snapshot)
    return bool(targets) and (destruction_use.usable(policy, snapshot, leaving=targets)
                              or _walk_available(policy, snapshot, targets))


def lethal_without_means(policy, snapshot) -> bool:
    """Off ``fire_p95``'s 即死 board with no Recall to read and nothing *Destruction* answers
    (``no_means``), the sum with the casters that reach a grid beside the player from where
    they stand (``offset_fire_p95``) reaches the HP: the self-teleport is offered there.

    The owner's 2026-11-14 order stands wherever *Destruction* or Recall answers (the board is
    not the 即死 board of the monsters with a line to the player's grid); without either the
    ladder waited in place under the breath the damage estimate counts.  n1-c life-236 (鉄獄
    64F, 2026-12-12 10:09, HP 555/556, Recall counting down): 『八岐大蛇』 at 16 in the dark, no
    line to the player's corridor cell but one to a grid beside it, out of the sure radius 13
    with no known way toward it; the tiers' 即死 held (next action's p95 1294), ``fire_p95``
    read 0, 'emergency:wait', and its fire and disenchantment breaths took 1044."""
    if _recall_available(policy, snapshot) or _destruction_answers(policy, snapshot):
        return False
    return lethal(offset_fire_p95(policy, snapshot), snapshot.player.hp)


def allows(policy, snapshot) -> bool:
    """The self-teleport may be read or cast on this board.  While Recall counts down the owner's
    2026-11-15 rule (recall_wait_teleport) holds too, at every depth.  A worn NO_AC piece with a
    melee hostile closing lets it through (no_ac_recall, owner 2026-11-21 「打撃の届く敵を寄せない」)."""
    if no_ac_recall.teleport_due(policy, snapshot):
        return True
    # Supervisor 2026-12-03: an unseen attacker's hit of a fifth of the maximum HP, standing for the
    # following player turns, is the line of fire's proof (recall_wait_teleport ``big_unseen_hit``).
    if recall_wait_teleport.big_unseen_hit(policy, snapshot):
        return True
    if recall_wait_teleport.withheld(policy, snapshot):
        return False
    if not applies(policy, snapshot):
        return True
    return ((instant_death_in_fire(policy, snapshot) or lethal_without_means(policy, snapshot))
            and not landed_threats(policy, snapshot))


def _monsters(snapshot) -> list:
    return [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
            if monster.hostile]


def note_teleport(policy, snapshot) -> None:
    """A Teleportation is let through on this board: remember who has a line of fire now."""
    if not applies(policy, snapshot):
        return
    in_fire = frozenset(monster.index for monster in _monsters(snapshot)
                        if line_of_fire.counting(policy, snapshot, monster))
    _memory(policy).pending = (snapshot.floor_key, snapshot.turn, snapshot.player.position, in_fire)


def observe(policy, snapshot) -> None:
    """Every decision: settle the Teleportation let through on the previous board."""
    setattr(policy, NO_MEANS_NOTE, None)
    recall_wait_teleport.observe(policy, snapshot)
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        return
    if memory.landed is not None and memory.landed[0] != snapshot.floor_key:
        memory.landed = None
    if memory.pending is None or snapshot.turn <= memory.pending[1]:
        return
    floor, _turn, position, in_fire = memory.pending
    memory.pending = None
    if snapshot.floor_key != floor or snapshot.player.position == position:
        return
    still = frozenset(monster.index for monster in _monsters(snapshot)
                      if monster.index in in_fire and line_of_fire.counting(policy, snapshot, monster))
    memory.landed = (floor, still) if still else None


def landed_threats(policy, snapshot) -> list:
    """The engagement's monsters the previous Teleportation on this floor landed in the line of
    fire of, now within *Destruction*'s sure radius, when *Destruction* can be used on them."""
    from hengbot import destruction_use, threat_tiers  # noqa: F401 -- import cycle

    memory = getattr(policy, MEMORY, None)
    landed = None if memory is None else memory.landed
    if landed is None or landed[0] != snapshot.floor_key:
        return []
    threats = [monster for monster in threat_tiers.engagement(policy, snapshot)
               if monster.index in landed[1]
               and destruction_use.in_sure_radius(snapshot, monster)]
    if not threats or not destruction_use.usable(policy, snapshot, leaving=threats):
        return []
    return threats


def concerned(policy, snapshot) -> list:
    """The engagement hostiles, awake or asleep, that hurt from contact, but those
    *Destruction* spares (the module docstring)."""
    from hengbot import destruction_use, threat_tiers  # noqa: F401 -- import cycle

    hostiles = [monster for monster in threat_tiers.engagement(policy, snapshot)
                if not destruction_use.spares(policy, snapshot, monster)]
    if not hostiles:
        return []
    rows = policy.threat_prediction(snapshot, hostiles, 1, contact=True).get("monsters", ())
    return [monster for monster, row in zip(hostiles, rows)
            if row.get("operational_contribution", 0) > 0]


def is_self_teleport_scroll(item) -> bool:
    return item is not None and item.tval == TVAL_SCROLL and item.sval in SCROLL_SVALS


def _walk_step(policy, snapshot, targets):
    """The step toward the nearest use cell of the walk's subject (destruction_use
    ``approach_cell``: within the sure radius, or the powered circle's 18 where the powered use is
    available, 2026-12-18)
    (destruction_use ``reach_subject``: the most dangerous of ``targets`` from contact), else
    None: under the approach's gates (threat_tiers._approach_targets but its in-view refusal),
    and none when that monster is in reach already (only the use answers there, and its gates
    refused it).  A nearer, weaker target inside the radius is no reason to stop short (n1-c
    life-216, 64F 2026-11-16: the sleeping 白衣の高位修行僧 at 10 held the walk while the use
    waited for the sleeping ミッド・タイタン at 15, and Recall was read in its place); since owner
    2026-11-17 Q1 (「脅威のどれか1体が半径13以内なら使う」) the use itself answers there first
    (``usable(leaving=targets)``: any of them in the radius), so the walk is asked only when the
    use's other gates refuse it.

    No subject whose remembered cell the board disproves (deep_t1_verdict ``cell_disproved``,
    2026-12-16): n1-c life-239 (Angband 90F, 2026-12-16 02:34, turns 6519953-6519971) walked
    toward 『八岐大蛇』 remembered at (32,78), 14 off, while the telepathy proved it 21 or more
    away; on the use cell 13 off the use refused it (not shown: ``_threat_in_reach``), the verdict
    read ``PENDING``, the explore stepped back to 14, the walk stepped in again, and the
    oscillation ended in ``stuck:deep-recall`` at full HP."""
    from hengbot import deep_t1_verdict, destruction_use, threat_tiers  # import cycle

    if not destruction_use.approach_gates(policy, snapshot):
        return None
    # A remembered T1 the board proves gone from its last shown cell is no subject: the walk to a
    # use cell of that cell ends where the use refuses it (deep_t1_verdict ``cell_disproved``).
    targets = [monster for monster in targets
               if not deep_t1_verdict.cell_disproved(policy, snapshot, monster)]
    if not targets:
        return None
    # The approach's subject committed for the floor visit (deep_t1_verdict ``approach_commit``,
    # n1-b life-424 81F 2026-12-01): the same subject on every board.
    committed = deep_t1_verdict.approach_commit(policy, snapshot)
    subject = (threat_tiers._known_subject(policy, snapshot, committed[0], list(targets))
               if committed is not None and committed[0] is not None else None)
    if subject is None:
        # The quest's target is never walked to (destruction_use ``walk_spared_race``, owner
        # 2026-11-22 「近づかず」).
        subject = destruction_use.reach_subject(
            policy, snapshot, targets, destruction_use.walk_spared_race(policy, snapshot))
    return destruction_use.walk_step(policy, snapshot, subject)


def _walk_offered(policy, snapshot, targets):
    """``_walk_step``, but None against the one verdict's leave (deep_t1_verdict, coordinator
    2026-12-01): the one reading of the walk ``_walk_key`` takes and ``no_means`` foresees
    (``_walk_available``).

    Until 2026-12-23 only the walk itself asked the leave.  n1-c life-248 (Angband 56F, a quest
    floor, no Recall there, 2026-12-23 18:21): the awake quest target 『八岐大蛇』 90 cells off read
    LEAVE, ``no_means`` foresaw a walk to a sleeping summoner in view, so the emergency ladder was
    offered its Teleportation; ``substitute`` refused the read, the walk refused itself, and the
    search turn (``HOLD_REASON``) stood on (4,32) for 34 decisions until the loop guard."""
    from hengbot import threat_tiers  # import cycle

    if threat_tiers._verdict_leaves(policy, snapshot):
        return None
    return _walk_step(policy, snapshot, targets)


def _walk_key(policy, snapshot, targets) -> str | None:
    """A step of ``_walk_step`` the leave does not refuse (``_walk_offered``), else None."""
    from hengbot import threat_tiers  # import cycle

    step = _walk_offered(policy, snapshot, targets)
    if step is None:
        return None
    policy.last_reason = threat_tiers.APPROACH_REASON
    return policy._step_toward(snapshot, step)


def movement_refused(policy, snapshot) -> bool:
    """A teleport no monster prompts (the stuck and livelock escapes) is not read here: 50F+
    where the tiers act, off the 即死 board (the module docstring)."""
    return applies(policy, snapshot) and not instant_death_in_fire(policy, snapshot)


def _recall_key(policy, snapshot, reason: str) -> str | None:
    """Word of Recall in the teleport's place under ``reason``, else None: not on a quest floor,
    not while it counts down, and only when a scroll can be read."""
    player = snapshot.player
    if (snapshot.floor_key[2] != 0 or player.recalling or player.blind or player.confused
            or not policy._can_read_scrolls(snapshot)):
        return None
    recall = policy._find_recall_scroll(snapshot)
    if recall is None:
        return None
    policy.last_reason = reason  # before the read: the absorbed rod's cast adds its suffix
    key = policy._read_dungeon_recall_scroll_key(snapshot, recall)
    if key is None:
        return None
    policy._stuck_escape_streak = 0
    return_start.start(policy)
    if reason == RECALL_REASON:
        # Owner 2026-11-23 「帰還を読んでから待つ間に拾う」: the wait's pickup (deep_recall_loot).
        deep_recall_loot.note_read(policy, snapshot)
    return key


def _recall_available(policy, snapshot) -> bool:
    """``_recall_key`` would read Recall here (no state is changed)."""
    player = snapshot.player
    return (snapshot.floor_key[2] == 0 and not player.recalling and not player.blind
            and not player.confused and policy._can_read_scrolls(snapshot)
            and policy._find_recall_scroll(snapshot) is not None)


def _walk_available(policy, snapshot, targets) -> bool:
    """``_walk_key`` would step here (no state)."""
    return _walk_offered(policy, snapshot, targets) is not None


def no_means(policy, snapshot) -> bool:
    """50F+ off the 即死 board with no Recall, and no concerned monster or no *Destruction* use on
    the concerned ones and no walk toward one: the self-teleport is not offered (the module
    docstring).  Pure, memoised for the decision; False while it is being computed (a finder
    asked from inside).

    The one predicate every finder of the self-teleport asks, so the owner's 2026-11-15 rule
    while Recall counts down (recall_wait_teleport, at every depth) withholds it here too; a worn
    NO_AC piece with a melee hostile closing offers it (no_ac_recall, owner 2026-11-21)."""
    if no_ac_recall.teleport_due(policy, snapshot):
        return False
    if recall_wait_teleport.big_unseen_hit(policy, snapshot):
        return False  # supervisor 2026-12-03 (``allows``)
    if recall_wait_teleport.withheld(policy, snapshot):
        return True
    if getattr(policy, _NO_MEANS_BUSY, False) or not applies(policy, snapshot):
        return False

    def compute():
        capture = policy.__dict__.pop("_claim_target_capture", None)
        setattr(policy, _NO_MEANS_BUSY, True)
        try:
            if instant_death_in_fire(policy, snapshot):
                return False
            if _recall_available(policy, snapshot):
                return False
            # The breath at a grid beside the player (``lethal_without_means``, 2026-12-12).
            return (not _destruction_answers(policy, snapshot)
                    and not lethal(offset_fire_p95(policy, snapshot), snapshot.player.hp))
        finally:
            setattr(policy, _NO_MEANS_BUSY, False)
            if capture is not None:
                policy._claim_target_capture = capture
    held = decision_memo(policy, "deep_teleport.no_means", snapshot, None, compute)
    if held:
        setattr(policy, NO_MEANS_NOTE, snapshot.turn)
    return held


def report(policy) -> dict | None:
    """The decision record's field: the branch, when the finders held the teleport back."""
    turn = getattr(policy, NO_MEANS_NOTE, None)
    if turn is None:
        return recall_wait_teleport.report(policy)
    return {"branch": NO_MEANS_BRANCH, "turn": turn}


def _refused_key(policy, snapshot) -> str | None:
    """Off the 即死 board, nothing *Destruction* answers: Recall, else a search turn (nothing is
    read).  Without Recall the finders hold the teleport back first (``no_means``), so this
    search only answers a read that bypassed them (a read whose *Destruction* answer
    ``no_means`` foresaw and the use then refused)."""
    recall = _recall_key(policy, snapshot, RECALL_REASON)
    if recall is not None:
        return recall
    setattr(policy, NO_MEANS_NOTE, snapshot.turn)
    policy.last_reason = HOLD_REASON
    return search_ban.wait_key(snapshot)


def _stuck_goals(policy, snapshot, *, explore: bool = True) -> tuple[set, set]:
    """(the known staircases the floor may be left by (the idle ladder's stair goal: an up
    staircase, or a down staircase while the descent is not blocked and its gates admit it),
    the frontiers (the unexplored ground; not without ``explore``, ``_explore_takes_over``) and
    the hunted items).  A downstairs is a staircase here only where the
    direct descent would take it once stood on (ladder_descent ``direct_descent_admitted``: the
    descent's gates, the depth's abilities, the fall guard), so no walk heads for a stair that
    is then not taken."""
    from hengbot import ladder_descent  # import cycle

    locked = policy._floor_navigation_exit_locked(snapshot)
    descent = not locked and not policy._descent_is_blocked(snapshot)
    reason = policy.last_reason  # the destination gate names its refusal; nothing is refused here
    stairs, downs, frontiers = set(), set(), set()
    for grid in snapshot.grids.values():
        if not locked and policy._is_upstairs_target(snapshot, grid):
            stairs.add(grid.position)
        elif (not locked and descent and grid.is_descent
              and ladder_descent.direct_descent_admitted(policy, snapshot, grid)[0]):
            stairs.add(grid.position)
            downs.add(grid.position)
        elif explore and policy._is_frontier(snapshot, grid):
            frontiers.add(grid.position)
    policy.last_reason = reason
    # Supervisor 2026-12-15: a hunted item the gate lets the walk go to is a goal too
    # (hunted_fetch ``stuck_goals``), so the melt toward the goals reaches it before Recall.
    from hengbot import hunted_fetch  # import cycle
    frontiers |= hunted_fetch.stuck_goals(policy, snapshot)
    # Below the Ring of Speed hunt's band the leave heads for a down staircase when one is
    # known (ring_band ``leave_stairs``, supervisor 2026-12-03); the others are no goal then.
    return ring_band.leave_stairs(policy, snapshot, stairs, downs), frontiers


def _explore_takes_over(policy, snapshot, *, recall: bool, leaving: bool) -> bool:
    """A frontier is a goal of the stuck walk: the explore goes on from it.  Not where the
    exploration is over (explored_floor ``spent``, owner 2026-11-17 「探索が済んだら帰還する」):
    the walk to one there leads to an explore that declines the floor (n1-d life-019, Angband 94F,
    2026-12-24).  It stays one under the deep T1 verdict's leave (a way to look for a
    staircase, bounded by ``LEAVE_FRONTIER_STEPS``) and where no Recall ends the escape."""
    from hengbot import explored_floor  # import cycle
    return (leaving or not (recall and _recall_available(policy, snapshot))
            or not explored_floor.spent(policy, snapshot))


def _acting(deep_t1_verdict, policy, snapshot) -> tuple:
    """The acting T1s of this board's deep verdict (none without one)."""
    found = deep_t1_verdict.verdict(policy, snapshot)
    return tuple(found.acting) if found is not None else ()


def _stairs_distance(cell, stairs) -> int:
    """The game's distance from ``cell`` to the nearest of ``stairs``."""
    return min(game_distance(cell, stair) for stair in stairs)


def _toward_stairs(here, stairs, frontiers) -> set:
    """The ``frontiers`` nearer (the game's distance) one of ``stairs`` than ``here``: each one
    arrived at is nearer a staircase than the last, so the tour heads for the stairs a detection
    showed with no known way to them (the rod's detect_all shows stairs, not the floor between)."""
    limit = _stairs_distance(here, stairs)
    return {cell for cell in frontiers if _stairs_distance(cell, stairs) < limit}


def _tour_step(policy, snapshot, target, cells) -> tuple:
    """(the first step, the frontier it heads for) of the leave's frontier tour, else (None, None).
    With ``target`` (the frontier the tour picked on an earlier board): the walk to it while it is
    still one of ``cells`` and has a route.  Without: the walk to the nearest of ``cells``, and the
    one it picked.

    The pick is kept (2026-12-02): the set ``_toward_stairs`` gives is measured from the player, so
    a frontier as far from a staircase as the player is out of it on one cell and in it on the
    next.  It is kept until it is reached, stops being a goal or has no route: no test measured
    from the player's cell drops it (until the second change of 2026-12-02 the kept frontier was
    dropped once the player stood nearer a staircase than it, and a route whose cells bend toward
    the staircase dropped its own frontier on the way: n1-c life-228 Angband 76F, 2026-12-02
    22:07:15 - 22:07:29, turns 34202409 - 34202429, the frontier (51,106) east, 32 from the
    staircase (23,97), was dropped at (48,84) (31) and (49,80) west (34) picked, dropped again at
    (49,82) (33) for (51,106), until deep_turnback refused the second lap and read Recall; 8 of the
    9 ``stuck:deep-recall`` reads of the first 0.54 hours of build 825a13bcc were such short
    back-and-forths).  n1-c life-228 (Angband 83F, 2026-12-02 17:21:58 - 17:24:13, turns 31656251 - 31656360):
    from (15,96) (20 from the staircase at (33,104)) the frontier (19,90) (also 20) was not nearer
    and the walk went '9' for (11,96); from (14,97) (21) it was, and the walk went '1' for it, 32
    times until the loop detector stopped the floor.  The 23 ``livelock:recall-escape`` reads of
    the 3.3 hours before (6.9 an hour, 29% of the forced Recalls) each followed the same '9'/'1'
    style back-and-forth of ``stuck:deep-walk``."""
    from hengbot import goal_route  # import cycle

    if target is not None:
        if target not in cells:
            return None, None
        step = policy._nearest_goal_step(snapshot, lambda grid: grid.position == target)
        return (step, target) if step is not None else (None, None)
    predicate = lambda grid: grid.position in cells  # noqa: E731 -- the goal kind of the route
    step = policy._nearest_goal_step(snapshot, predicate)
    if step is None:
        return None, None
    path = goal_route.committed_path(policy, predicate)
    return step, (path[-1] if path else None)


def stuck_key(policy, snapshot, *, recall: bool = True) -> str | None:
    """In place of a movement teleport ``movement_refused`` refuses (the module docstring): the
    walk to a goal, else the walk off a T1's zone the player stands in (deep_t1_verdict
    ``zone_exit_step``), else Stone to Mud toward a goal, else Recall (not with ``recall`` False: the
    99F/100F battle's floors, angband_finale_battle ``keeps_scrolls``); None on a goal (the
    floor's own ladder goes on) or with no means left."""
    from hengbot import deep_t1_verdict, retreat_enclosure  # import cycle

    if snapshot.player.recalling:
        return None
    # A walk committed for a known T1 (an approach to *Destruction*, a begun fetch) with a step is
    # walked, not the stuck escape's (deep_t1_verdict ``committed_walk_key``, 2026-12-01).
    committed = deep_t1_verdict.committed_walk_key(policy, snapshot)
    if committed is not None:
        return committed
    # Supervisor 2026-12-15 (hunted_fetch): a hunted item still fetchable is walked to before
    # the goals, the melt and Recall, within the hunt walker's bound.
    from hengbot import hunted_fetch  # import cycle
    held = hunted_fetch.key(policy, snapshot, lined=_acting(deep_t1_verdict, policy, snapshot),
                            reason=hunted_fetch.STUCK_REASON)
    if held is not None:
        return held
    here = snapshot.player.position
    memory = getattr(policy, STUCK_MEMORY, None)
    reached = memory[1] if memory is not None and memory[0] == snapshot.floor_key else frozenset()
    found = deep_t1_verdict.verdict(policy, snapshot)
    leaving = found is not None and found.kind == deep_t1_verdict.LEAVE
    stairs, frontiers = _stuck_goals(policy, snapshot, explore=_explore_takes_over(
        policy, snapshot, recall=recall, leaving=leaving))
    stairs -= reached
    goals = (stairs | frontiers) - reached
    if here in goals:
        setattr(policy, STUCK_MEMORY, (snapshot.floor_key, reached | {here}))
        policy._stuck_escape_streak = 0
        return None
    if goals:
        walk = None
        if leaving and stairs:
            # Stairs first under the verdict's leave (the module docstring): a nearer frontier
            # is not toured while a staircase the floor may be left by is reachable.
            walk = policy._nearest_goal_step(snapshot, lambda grid: grid.position in stairs)
        if walk is None and leaving:
            # A frontier step: with no known way to a staircase the frontiers nearer one than the
            # player first; past the tour's bound (``LEAVE_FRONTIER_STEPS``) Recall, the last rung,
            # in place of the next step (without one the tour goes on).
            memory = getattr(policy, LEAVE_TOUR_MEMORY, None)
            if memory is None or memory[0] != snapshot.floor_key:
                memory = (snapshot.floor_key, 0, None, None)
            toured = memory[1]
            if recall and toured >= LEAVE_FRONTIER_STEPS:
                read = _recall_key(policy, snapshot, STUCK_RECALL_REASON)
                if read is not None:
                    _note_exit_facts(policy, snapshot, stairs, frontiers, {"tour": "bound"})
                    return read
            # The frontier the tour walks to is kept while it is still a goal with a route
            # (``_tour_step``): the "nearer a staircase than the player" set moves with the
            # player, and a fresh pick on each board walked n1-c life-228 83F back and forth.
            target = memory[3] if len(memory) > 3 else None
            if target is not None:
                walk, target = _tour_step(policy, snapshot, target, goals - stairs)
            if walk is None:
                toward = _toward_stairs(here, stairs, goals - stairs) if stairs else set()
                if toward:
                    walk, target = _tour_step(policy, snapshot, None, toward)
            if walk is None:
                walk, target = _tour_step(policy, snapshot, None, goals)
            if walk is not None:
                # One step a game turn (the oscillation breaker asks this walk again on a board).
                counted = toured + 1 if memory[2] != snapshot.turn else toured
                setattr(policy, LEAVE_TOUR_MEMORY, (snapshot.floor_key, counted, snapshot.turn, target))
        if walk is None and not leaving:
            # The goal walked to is kept here too (``_tour_step``, 2026-12-11): a fresh nearest
            # pick on each board turned the walk around whenever another goal came nearer on
            # the way (owner 2026-12-11 「同じ領域を無駄に何往復もすること」).  No step is counted
            # toward the leave's bound outside the leave.
            memory = getattr(policy, LEAVE_TOUR_MEMORY, None)
            if memory is None or memory[0] != snapshot.floor_key:
                memory = (snapshot.floor_key, 0, None, None)
            target = memory[3] if len(memory) > 3 else None
            if target is not None:
                walk, target = _tour_step(policy, snapshot, target, goals)
            if walk is None:
                walk, target = _tour_step(policy, snapshot, None, goals)
            if walk is not None:
                setattr(policy, LEAVE_TOUR_MEMORY, (snapshot.floor_key, memory[1], memory[2], target))
        if walk is not None:
            policy.last_reason = STUCK_WALK_REASON
            return policy._step_toward(snapshot, walk)
    # Inside the zone every walk above is kept off its cells: first the walk off it (one answer,
    # deep_t1_verdict ``zone_exit_step``), then the goals again from outside, Stone to Mud and
    # Recall only where no way off is known (2026-12-05, n1-c life-231: half the
    # ``stuck:deep-recall`` reads stood on such a cell).
    exit_step = deep_t1_verdict.zone_exit_step(policy, snapshot)
    if exit_step is not None:
        policy.last_reason = STUCK_WALK_REASON
        return policy._step_toward(snapshot, exit_step)
    crossing = _crossing_key(policy, snapshot, stairs, goals, edges=leaving)
    if crossing is not None:
        return crossing
    if goals:
        melt = retreat_enclosure.melt_toward_key(
            policy, snapshot, frozenset(), goals, STUCK_MELT_REASON, power_first=True)
        if melt is not None:
            return melt
    if not recall:
        return None
    read = _recall_key(policy, snapshot, STUCK_RECALL_REASON)
    if read is not None:
        from hengbot import destroyed_ground  # import cycle
        _note_exit_facts(policy, snapshot, stairs, frontiers, {
            "tour": "no-step" if goals else "no-goal",
            "zone": "no-exit",
            "cross": destroyed_ground.crossing_blocker(policy, snapshot, goals, edges=leaving),
            "melt": retreat_enclosure.melt_blocker(policy, snapshot, goals)})
    return read


# The facts of the last stuck Recall each policy read (``exit_facts``), record only: the arrival
# line's ``rd`` ``sk`` (arrival_record, coordinator 2026-12-20 deep-recall-capture-1220).  Kept
# beside the policy, never in it: no decision reads it and no checkpoint carries it.
_EXIT_FACTS: WeakKeyDictionary = WeakKeyDictionary()


def _note_exit_facts(policy, snapshot, stairs, frontiers, why: dict) -> None:
    """Record why the stuck ladder ended in Recall on ``snapshot`` (``exit_facts``)."""
    try:
        _EXIT_FACTS[policy] = {"t": snapshot.turn, "st": len(stairs), "fr": len(frontiers),
                               "why": why}
    except TypeError:
        pass


def exit_facts(policy) -> dict | None:
    """The facts of the last stuck Recall ``policy`` read: ``t`` its board's turn, ``st`` / ``fr``
    the known stairs and frontiers (the goals), ``why`` each rung's empty answer -- ``tour`` the
    walk (``no-step``, ``no-goal``, ``bound`` past LEAVE_FRONTIER_STEPS), ``zone`` the zone exit,
    ``cross`` the walk across the own circle (destroyed_ground ``crossing_blocker``), ``melt``
    the Stone to Mud route (retreat_enclosure ``melt_blocker``)."""
    return _EXIT_FACTS.get(policy)


def _crossing_key(policy, snapshot, stairs, goals, *, edges: bool) -> str | None:
    """The stuck walk across the player's own *Destruction* circle (destroyed_ground
    ``crossing_step``: its grids the map forgot, which the explore plans through too), to a
    staircase first, else to a frontier beyond it, else (``edges``) to the circle's far edge; None
    without a route.
    Under the verdict's leave a frontier step counts toward ``LEAVE_FRONTIER_STEPS`` as the known
    walk's does.

    destroy_area forgets every grid of the circle (spell-kind/spells-floor.cpp), and since the
    2026-12-14 change (destroyed_ground) the floor cells beside them are no frontier: from the
    centre of a fresh circle the goals (the stairs and frontiers outside it) had no route over
    known grids, nor a melt (retreat_enclosure ``meltable``: known walls only), and Recall was
    read.  n1-c life-237 (Angband 89F, 2026-12-14 16:03:00, turn 7142003): the flash at (26,90)
    under the verdict's leave, the next board read ``stuck:deep-recall`` with the up staircase
    (18,92) 8 cells off and three down staircases 23-33 off, HP 842/1078, nothing in view.

    The far edge (destroyed_ground ``edge``) is the explore's frontier there since 2026-12-17: the
    ring past the proven radius is unknown and no crossing, so no known goal beyond it has a
    route.  This walk asked for the known goals alone until 2026-12-25: all 10
    ``stuck:deep-recall`` reads the ladder's last rung made on the kept floors that replay (n1-a
    life-550 three, n1-c life-249 seven, 2026-12-24..25) had such an edge 4-15 steps off, under
    the leave, at 64-100% HP with no hostile in view.  The edge picked is kept while it is still
    one with a route, as the tour's frontier is (``_tour_step``).

    ``edges`` is the verdict's leave (coordinator 2026-12-25), where ``LEAVE_FRONTIER_STEPS`` bounds
    the walk (read here: ``stuck_key`` reads it only with a known goal and a Recall).  Outside it
    the edge is no goal, kept or new: nothing there bounds a walk from edge to edge, and the
    explore's own plan reaches the same edges.  So an edge is never a goal where no frontier is one
    (``_explore_takes_over`` holds under every leave)."""
    from hengbot import deep_t1_verdict, destroyed_ground  # import cycle

    memory = getattr(policy, LEAVE_TOUR_MEMORY, None)
    if memory is None or memory[0] != snapshot.floor_key:
        memory = (snapshot.floor_key, 0, None, None)
    toured, counted = memory[1:3]
    kept = memory[3] if len(memory) > 3 else None
    edges = edges and toured < LEAVE_FRONTIER_STEPS
    step, goal = destroyed_ground.crossing_step(policy, snapshot, stairs) if stairs else (None, None)
    if step is None and edges and kept is not None and destroyed_ground.edge(policy, snapshot, kept):
        step, goal = destroyed_ground.crossing_step(policy, snapshot, {kept})
    if step is None and goals:
        step, goal = destroyed_ground.crossing_step(policy, snapshot, goals)
    if step is None and edges:
        step, goal = destroyed_ground.crossing_step(policy, snapshot, (), edges=True)
        kept = goal
    if step is None:
        return None
    if goal not in stairs:
        found = deep_t1_verdict.verdict(policy, snapshot)
        if found is not None and found.kind == deep_t1_verdict.LEAVE:
            if counted != snapshot.turn:
                toured, counted = toured + 1, snapshot.turn
        setattr(policy, LEAVE_TOUR_MEMORY, (snapshot.floor_key, toured, counted, kept))
    policy.last_reason = STUCK_WALK_REASON
    return policy._step_toward(snapshot, step)


def livelock_key(policy, snapshot, *, last: bool) -> str | None:
    """The navigation livelock's valve (policy_navigation ``_navigation_livelock_key``) on a
    ``movement_refused`` floor: ``stuck_key`` without its Recall, else None and the valve reads
    Recall as below 50F.  One answer for "I cannot move on" (MAINTAINABILITY 3): the valve read
    Recall at once while the stuck escape walked to a known stair or melted toward one.

    It still ends: one hand-over per floor visit (``VALVE_MEMORY``).  The trip whose previous
    decision was the stuck escape's own step (``STUCK_HELD_REASONS``: it is the oscillation),
    the valve's last escape step (``last``: NAV_ESCAPE_STEP_LIMIT), and a ``stuck_key`` with no
    walk or melt answer None (the Recall).  On a goal the floor's own ladder goes on: the
    livelock's counts restart, and the floor's next trip reads Recall."""
    floor = snapshot.floor_key
    memory = getattr(policy, VALVE_MEMORY, None)
    if memory is not None and memory[0] != floor:
        memory = None
    if memory is not None and memory[1]:
        return None
    if memory is None and getattr(policy, "_decision_entry_reason", None) in STUCK_HELD_REASONS:
        setattr(policy, VALVE_MEMORY, (floor, True))
        return None
    if last:
        setattr(policy, VALVE_MEMORY, (floor, True))
        return None
    setattr(policy, VALVE_MEMORY, (floor, False))
    key = stuck_key(policy, snapshot, recall=False)
    if key is not None:
        return key
    setattr(policy, VALVE_MEMORY, (floor, True))
    reached = getattr(policy, STUCK_MEMORY, None)
    if (reached is not None and reached[0] == floor and snapshot.player.position in reached[1]
            and not snapshot.player.recalling):
        policy._nav_exhausted = False
        policy._nav_stall_count = 0
        policy._nav_escape_steps = 0
    return None


def substitute(policy, snapshot, *, teleportation: bool = True) -> str | None:
    """The key in place of a self-teleport ``allows`` refuses here, else None (read it).
    ``teleportation``: the teleport is a Teleportation (not Phase Door); one let through is
    remembered for its landing (``note_teleport``)."""
    cross_rules.consult(policy, cross_rules.DEEP_TELEPORT)
    instead = _substitute(policy, snapshot)
    if instead is None and teleportation:
        note_teleport(policy, snapshot)
    return instead


def _substitute(policy, snapshot) -> str | None:
    from hengbot import destruction_use, threat_tiers  # noqa: F401 -- import cycle

    if allows(policy, snapshot):
        return None
    if recall_wait_teleport.withheld(policy, snapshot):
        # While Recall counts down nothing is read in the refused teleport's place.
        policy.last_reason = recall_wait_teleport.HOLD_REASON
        return search_ban.wait_key(snapshot)
    if instant_death_in_fire(policy, snapshot):
        # The 即死 board refused only for the landing in fire: *Destruction*, else the teleport.
        return destruction_use.key(policy, snapshot, leaving=landed_threats(policy, snapshot),
                                   suffix=LANDED_SUFFIX)
    targets = concerned(policy, snapshot)
    if not targets:
        return _refused_key(policy, snapshot)
    if destruction_use.usable(policy, snapshot, leaving=targets):
        used = destruction_use.key(policy, snapshot, leaving=targets, suffix=DESTRUCTION_SUFFIX)
        if used is not None:
            return used
    # A failed cast is no spent means: the use again while its scene holds (destruction_use
    # ``retry_key``), before the Recall below.
    retried = destruction_use.retry_key(policy, snapshot, leaving=targets, suffix=DESTRUCTION_SUFFIX)
    if retried is not None:
        return retried
    approach = threat_tiers.approach_key(policy, snapshot, targets)
    if approach is not None:
        return approach
    walk = _walk_key(policy, snapshot, targets)
    if walk is not None:
        return walk
    return _refused_key(policy, snapshot)


def scroll_substitute(policy, snapshot, item) -> str | None:
    """``substitute`` for a read of ``item`` (only Teleportation and Phase Door)."""
    if not is_self_teleport_scroll(item):
        return None
    return substitute(policy, snapshot, teleportation=item.sval == SV_SCROLL_TELEPORT)


def forget_destroyed(policy, keys) -> None:
    """The monsters a *Destruction* deleted (``keys``: (index, race)) leave this memory
    (owner 2026-11-15, maintainability review Q6 「全部から消す」; monster_memory
    ``DESTRUCTION_FORGETS``)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        return
    indices = {index for index, _race in keys}
    if memory.pending is not None:
        floor, turn, position, in_fire = memory.pending
        memory.pending = (floor, turn, position, frozenset(in_fire) - indices)
    if memory.landed is not None:
        floor, still = memory.landed
        kept = frozenset(still) - indices
        memory.landed = (floor, kept) if kept else None
