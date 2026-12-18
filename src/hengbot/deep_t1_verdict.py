"""One answer to "a T1 is known on this 50F+ floor: what now" (coordinator 2026-12-01).

The Magic-Eater's deaths since 2026-11-20 (21 finished lives, 5 wins, 16 deaths) are 7 bursts at
76-95F; the death levels (36-47) overlap the winners' level on first entering 80F (38-47), so no
level gate separates them, the behaviour after a T1 is known does.  The three latest:

- n1-c life-226 (Lv38, 84F, グレート・ヘル・ワイアーム): the all-detect showed 13 T1s, no known way
  led within *Destruction*'s radius, the explore went on and took two breaths;
- n1-c life-224 (Lv47, 95F, 巨大戦艦『グレート・シング』): about 38 decisions of fetching items
  before the *Destruction* while the sleeper the player had come within 13 of (its vision 14)
  woke unseen;
- n1-b life-423 (Lv42, 90F, 4 rockets): *Destruction* failed, Recall was read, it died waiting.

The rules were spread over threat_tiers (the sensed T1 leave and its approach), destruction_use
(the use and its loot first), deep_recall_loot, t1_spell_range and deep_teleport.  ``verdict``
answers once a decision, from one danger reading (t1_spell_range ``acting_t1s`` / ``danger_at``:
which T1s can act, their casts within the spell range, summed against the HP), one of:

(a) ``INSTANT_DEATH``: the summed p95 of the monsters with a line to the player reaches the HP
    (instant_death, the 11-14 order): the emergency rungs above answer it; nothing here changes.
(b) ``DESTROY``: the means are held (destruction_use ``approach_gates``) and a T1 that can act is
    in the sure radius 13 with the use not refused, or the walk to a use cell exists
    (destruction_use ``walk_step``, whose route keeps off the zone: no step into a cell whose
    danger reaches the HP).  The use or the walk answers, before any floor work, fetch or explore
    (``key``), and no item is fetched first (destruction_use ``loot_then_use`` asks
    ``loot_first``).  Owner 2026-11-17 (no awake and no detection-range filter on what
    *Destruction* removes) stands: the use's ``leaving`` is every acting T1.
(b') ``PENDING`` (supervisor 2026-12-03): the means are held and no such use or walk exists yet,
    but no T1 that can act threatens the player now (``threatens_now``: none whose casts of one
    player turn reach the HP, none with casts within its spell range and one player turn of its
    moves, none that may be beside the player before the player's next action).  The rungs below
    answer as before 2026-12-01 (owner 2026-11-10 「積極的に*破壊*で消しにいく」, supervisor
    2026-11-22 approach-pending: the sensed approach walks toward the T1 or the explore maps toward
    it, every walk kept off the zone); no item is fetched first (``loot_first``), and the verdict
    is asked again on every board, so a T1 come close or within reach turns it to ``LEAVE`` or
    ``DESTROY``.  n1-c life-228 (Angband 80-90F, 2026-12-03 03:06-06:25): 154 of 266 floor visits
    ended under ``LEAVE`` within their first 3-5 decisions, its awake T1s mostly 25-55 cells off
    with no cast reaching the HP (アンバーの強者『ジェラード』 0 at 35, 金色の怪人『ワッハマン』 0 at 25,
    『シアエガ』 412 at 55 against HP 1023-1028).
(c) ``LEAVE``: a T1 can act and no such use or walk exists: the floor is left by the deep ladder
    (deep_teleport ``stuck_key``, owner 2026-11-15 「岩石溶解で掘る・だめなら帰還」: the walk to a known
    staircase -- before any frontier since 2026-12-01, taken on arrival (``_down_stairs_key``
    for a downstairs) -- or a frontier under the zone, Stone to Mud toward one, Recall last) and, while the Recall counts down, the wait stays put, or steps
    off a dangerous cell, instead of exploring or fetching.
    A leave chosen on the floor visit is held against a later walk to a use while the same T1s can
    act and the HP has not fallen (``_committed``; a T1 come within reach of the use still gets it).
(d) ``CARRY_ON``: the T1s known are all asleep (shown asleep, or remembered asleep while their
    sleep holds, t1_spell_range ``sleep_holds``): the ladder goes on as before (the 11-10 / 11-17
    approach to a sleeping T1 included), and the verdict is asked again on every board.  With an
    approach committed, the use it reaches waits for the wanted piles its circle would delete
    (``deferrable``, destruction_loot ``deferred``, 2026-12-15).

Not here (unchanged): the 99F/100F finale's floors (angband_finale ``on_finale_floor``), the
quest floors and the floors the tiers do not decide leaving (threat_tiers
``leave_decided_here``), the breeders, the RES_ALL and amberite rules, and the deep teleport rule
itself.  No depth, level or HP gate.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from hengbot import (angband_finale, deep_teleport, destruction_use, immobile_threat_memory, search_ban,
                     t1_spell_range, threat_tiers)
from hengbot.action_count import ENERGY_NEED_MEAN
from hengbot.item_reservation import decision_memo
from hengbot.model import game_distance
from hengbot.policy_constants import DOWN_STAIRS_KEY
from hengbot.threat_projection import adjusted_speed

INSTANT_DEATH = "instant-death"
DESTROY = "destroy"
LEAVE = "leave"
PENDING = "approach-pending"
CARRY_ON = "carry-on"
KINDS = (INSTANT_DEATH, DESTROY, LEAVE, PENDING, CARRY_ON)
PREFIX = "deep-t1:"
WAIT_REASON = PREFIX + "recall-wait"
WAIT_WALK_REASON = PREFIX + "recall-wait-walk"
# The detection cast before a leave read only from remembered T1s' assumed approach (``_redetect``).
REDETECT_REASON = PREFIX + "redetect"
# (turn, kind, reason, the acting T1s) of the last verdict asked, for the decision row (``report``).
MEMORY = "_deep_t1_verdict"
# (floor_key, kind, the known T1s' keys, HP, the approach's (subject key, cell)) of the floor visit's
# committed verdict (``_committed``) and approach (``approach_commit``).
COMMIT = "_deep_t1_commit"
_busy = False


@dataclass(frozen=True)
class Verdict:
    kind: str
    reason: str
    acting: tuple = ()
    targets: tuple = ()


def in_scope(policy, snapshot) -> bool:
    """50F+ where the tiers act (deep_teleport ``applies``, the deep ladder's own reading) and
    decide leaving, off the finale's floors."""
    if not deep_teleport.applies(policy, snapshot):
        return False
    return (threat_tiers.leave_decided_here(policy, snapshot)
            and not angband_finale.on_finale_floor(snapshot))


def verdict(policy, snapshot) -> Verdict | None:
    """The one verdict of this board (the module's docstring), None where it does not apply or
    no T1 is known."""
    global _busy
    if _busy:
        return None
    _busy = True
    try:
        found = decision_memo(policy, "deep_t1_verdict", snapshot, None,
                              lambda: _verdict(policy, snapshot))
    finally:
        _busy = False
    if found is not None:
        setattr(policy, MEMORY, (snapshot.turn, found.kind, found.reason, found.acting))
    return found


def _verdict(policy, snapshot) -> Verdict | None:
    if not in_scope(policy, snapshot):
        return None
    known = t1_spell_range.known_t1s(policy, snapshot)
    if not known:
        # A T1 of the floor visit only shown now, and read on this board as no T1 alone (n1-a
        # life-546 76F, ``_committed``): the committed leave holds.
        return _leave_held(policy, snapshot)
    if threat_tiers.instant_death(policy, snapshot).holds:
        return Verdict(INSTANT_DEATH, PREFIX + INSTANT_DEATH)
    acting = tuple(monster for monster in known if t1_spell_range.can_act(policy, snapshot, monster))
    if not acting:
        return _committed(policy, snapshot, Verdict(CARRY_ON, PREFIX + "asleep"))
    walk_spared = destruction_use.walk_spared_race(policy, snapshot)
    targets = tuple(monster for monster in acting
                    if not destruction_use.spares(policy, snapshot, monster)
                    and monster.race_id != walk_spared)
    if targets and destruction_use.approach_gates(policy, snapshot):
        # ``usable`` asks the use's reach itself: a target in the sure radius, or within the
        # powered one with nothing spared in its worst radius (destruction_use ``_powered_scene``,
        # owner 2026-12-12).
        if destruction_use.usable(policy, snapshot, leaving=list(targets)):
            return _committed(policy, snapshot, Verdict(DESTROY, PREFIX + "destroy-in-reach", acting, targets))
        if deep_teleport._walk_step(policy, snapshot, list(targets)) is not None:
            return _committed(policy, snapshot, Verdict(DESTROY, PREFIX + "destroy-walk", acting, targets))
        threatening = [monster for monster in acting if threatens_now(policy, snapshot, monster)]
        if not threatening:
            return _committed(policy, snapshot, Verdict(PENDING, PREFIX + PENDING, acting, targets))
        if _redetect(policy, snapshot, threatening):
            return _committed(policy, snapshot, Verdict(PENDING, REDETECT_REASON, acting, targets))
    return _committed(policy, snapshot, Verdict(LEAVE, PREFIX + (
        "leave-no-means" if not targets or not destruction_use.approach_gates(policy, snapshot)
        else "leave-no-safe-approach"), acting, targets))


def threatens_now(policy, snapshot, monster) -> bool:
    """``monster``, a T1 that can act, threatens the player before a walk could answer it
    (``PENDING``): its casts of one player turn reach the HP (t1_spell_range ``cast_sum``, the
    zone's own reading: n1-c life-226's wyrm, 544 x 2 = 1088 against HP 843), or it has any spell
    and stands within the spell range (``SPELL_RANGE`` 18, angband-system.cpp:45-48) plus its moves
    of one player turn (n1-b life-423: せっかくだから『コンバット越前』 16 off, rockets 250 x 2 against
    HP 757, each turn of a walk under them; a spell without damage counts too: a summons, a
    teleport-to, a time stop or a mana drain is cast from inside that range), or it may stand
    beside the player before the player's next action (its moves of one player turn).  Beyond the
    range a monster casts nothing at the player (mspell-attack.cpp:320) unless the player struck it
    from afar, and then only its indirect spells (mspell-lite.cpp:183-186,
    RF_ABILITY_INDIRECT_MASK: summons, shriek, haste, heal, blink, time stop, teleport self); the
    player's bolts and shots stop at the same 18 cells.  The distance is the least it can be now: a
    remembered one (``DEEP_T1``) may have come one cell nearer for every action it took since it
    was last shown, unless the board proves it farther: beyond the telepathy's reach or outside a
    detection cast since (``nearest_reading``, coordinator 2026-12-08).  One that stays put
    (``stays_put``: a NEVER_MOVE race shown as itself, no spell of its own that moves it) adds no
    moves: its reach is the spell range, or the cell beside it.

    A caster whose casts of one player turn reach the HP threatens where it can bring that sum to
    the player before the player's next action (``_lethal_reach``), not anywhere on the floor:
    until 2026-12-18 it threatened at any distance, so a lethal caster the telepathy proved 21 or
    more off read ``LEAVE`` and Recall (n1-b life-460 and n1-e life-017, Angband 80-90F: 15 of the
    24 ``stuck:deep-recall`` reads of 2026-12-18 were such leaves at 96-100% HP)."""
    actions = policy._monster_actions(adjusted_speed(monster), snapshot.player.speed, 1)
    nearest = _nearest_distance(policy, snapshot, monster)
    if _lethal_reach(policy, snapshot, monster, nearest, actions):
        return True
    if stays_put(policy, monster):
        actions = 0  # it closes no distance (``stays_put``, coordinator 2026-12-08)
    if _has_spells(policy, monster) and nearest <= t1_spell_range.SPELL_RANGE + actions:
        return True
    return nearest <= actions + 1


def _lethal_reach(policy, snapshot, monster, nearest: int, actions: int) -> bool:
    """``monster``'s casts of one player turn reach the HP (t1_spell_range ``cast_sum``: its
    ``actions`` each a cast at its p95, the zone's reading) and it can cast enough of them before
    the player's next action from ``nearest``, the least distance it can be now.

    The margin (coordinator 2026-12-18, from the game): a monster casts at the player only within
    the spell range (``SPELL_RANGE`` 18, mspell-attack.cpp:320, the game distance), so the lethal
    sum needs ``needed`` = ceil(HP / p95) of its actions cast from within 18; the others
    (``actions - needed``) may be moves.  Before those casts the player takes this board's step,
    and every step, the player's or the monster's, closes at most ``STEP_CLOSES`` (2) of the game
    distance.  So it can reach the HP before the next board only from within
    SPELL_RANGE + STEP_CLOSES x (actions - needed + 1); one that stays put (``stays_put``) moves
    none of its actions.  Farther out it is read again on the next board: within the telepathy's
    20 it is shown (``_telepathy_bound``), within that margin it threatens (``LEAVE``, or the
    use the moment it is within the powered or sure radius: ``destroy-in-reach`` is asked
    first), and with a line the 即死 sum answers above the verdict (owner 2026-11-14 and
    2026-11-16: *Destruction* before the teleport).  n1-c life-226's wyrm (two breaths 544,
    1088 against HP 843: needed 2 of 2, shown 19 off on the death board) is within 18 + 2 = 20."""
    casts = t1_spell_range.cast_sum(policy, snapshot, monster)
    hp = snapshot.player.hp
    if casts < hp:
        return False
    per_cast = t1_spell_range.cast_p95(policy, snapshot, monster)
    needed = -(-hp // per_cast) if per_cast > 0 else actions
    moves = 0 if stays_put(policy, monster) else max(0, actions - needed)
    return nearest <= t1_spell_range.SPELL_RANGE + STEP_CLOSES * (moves + 1)


def _redetect(policy, snapshot, threatening) -> bool:
    """Before a leave (``LEAVE`` "leave-no-safe-approach") whose threatening T1s (``threatens_now``)
    are all remembered, not shown, and threaten only through the distance assumed since their last
    shown cell (a lethal caster too since 2026-12-18: its threat is read from that distance,
    ``_lethal_reach``, so a detection that shows it farther turns the leave): a monster detection is usable now
    (the absorbed Rod of Detection, me_powers ``detection_ready``, or a carried one ready,
    deep_detection_rod ``zap_ready``; never a wait for a recharge) and none landed since any of
    them was last shown.  The fresh board decides (``nearest_reading``'s ``DETECTION`` bound);
    one cast per such T1 sighting, so the next board answers by the same rules.

    Coordinator 2026-12-08 (owner 2026-11-10 「積極的に*破壊*で消しにいく」 and its P1, after the
    own *Destruction* the exploration goes on; owner 2026-12-08 「強敵を破壊で消したら探索を続行して
    よいルールにしたはずだが守られているか？」): n1-d life-004 (Angband 92-95F, 40 min on
    bot-94cd9e79d) made 175 *Destruction* uses, 61 followed by a LEAVE within 80 decisions, 47 of
    them with every threatening T1 remembered only (recorded distances median 25)."""
    from hengbot import deep_detection_rod, me_powers, monster_memory  # import cycle

    remembered = monster_memory.entries(policy, snapshot, t1_spell_range.DEEP_T1)
    turns = []
    for monster in threatening:
        reading = nearest_reading(policy, snapshot, monster)[1]
        entry = remembered.get((monster.index, monster.race_id))
        if reading in (SHOWN, UNKNOWN, NEVER_MOVE) or entry is None:
            return False
        turns.append(entry[1])
    if not (me_powers.detection_ready(policy, snapshot) or deep_detection_rod.zap_ready(snapshot)):
        return False
    landed = [turn for _centre, _radius, turn in (
        *me_powers.revealing_casts(policy, snapshot, UNKNOWN_RACE_FLAGS),
        *deep_detection_rod.landed_casts(policy, snapshot))]
    return not any(turn >= min(turns) for turn in landed)


def _redetect_key(policy, snapshot) -> str | None:
    """The detection ``_redetect`` asked for, else None (the leave's ladder answers the board)."""
    from hengbot import deep_detection_rod, me_powers  # import cycle

    key = me_powers.power_key(policy, snapshot, me_powers.DEEP_T1_REDETECT)
    return key if key is not None else deep_detection_rod.zap_now_key(policy, snapshot)


def _has_spells(policy, monster) -> bool:
    """``monster``'s race has any spell known (``threatens_now``; unknown counts as having one)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return knowledge is None or bool(knowledge.abilities)


def _nearest_distance(policy, snapshot, monster) -> int:
    """The least game distance ``monster`` can be from the player now (``threatens_now``), the
    distance of ``nearest_reading``."""
    return nearest_reading(policy, snapshot, monster)[0]


# What bounded ``nearest_reading``: shown on this board; the approach since the last shown cell;
# out of the telepathy's reach; outside a monster detection cast since; no memory of it at all.
SHOWN, APPROACH, TELEPATHY, DETECTION, UNKNOWN = "shown", "approach", "telepathy", "detection", "unknown"
# Remembered and ``stays_put``: at its last shown cell.
NEVER_MOVE = "never-move"
# Telepathy's reach (monster-update.cpp:433 decide_sight_invisible_monster: MAX_PLAYER_SIGHT 20,
# system/gamevalue.h:20; MAX_PLAYER_SIGHT / 4 in a DARKNESS dungeon without see_nocto, :437).
TELEPATHY_RANGE = 20
# The game distance (Grid::calc_distance) one step can close (a diagonal: (3, 2) is 4, (2, 1) is 2)
# and the most it exceeds the sum of two legs (measured over every cell pair within 40).
STEP_CLOSES = 2
TRIANGLE_SLACK = 1
# The flags read for a monster whose race the board does not show (a shadower, read as the worst
# race of the depth: hidden_race): only Detect All reveals every race (hunt_target ``REVEALS``:
# Detect Evil needs EVIL, Detect Monsters no INVISIBLE).
UNKNOWN_RACE_FLAGS = frozenset({"INVISIBLE"})


def nearest_reading(policy, snapshot, monster) -> tuple:
    """(the least game distance ``monster`` can be from the player now, what bounded it).

    Shown on this board: its distance.  Remembered (``DEEP_T1``): the greatest of the bounds the
    board proves (coordinator 2026-12-08):

    - ``APPROACH``: its last shown cell's distance less one cell for each of its actions since
      (the game gives it speed_to_energy a game turn and an action costs ENERGY_NEED()
      ``randnor(100, 25)``, monster-processor.cpp:675-681, core/speed-table.h:6: over the game
      turns since, the mean need, rounded up, and one action more);
    - ``TELEPATHY`` (``_telepathy_bound``): beyond the telepathy's reach, since it is not shown;
    - ``DETECTION`` (``_detection_bound``): outside a monster detection cast since it was last
      shown, less what it can have closed since.

    Remembered and ``stays_put``: its last shown cell's distance (``NEVER_MOVE``).  No memory of
    it: 0."""
    from hengbot import monster_memory  # import cycle
    distance = game_distance(monster.position, snapshot.player.position)
    if (monster.index, monster.race_id) in {(shown.index, shown.race_id) for shown in
                                            monster_memory.shown_by_index(snapshot).values()}:
        return distance, SHOWN
    entry = monster_memory.entries(policy, snapshot, t1_spell_range.DEEP_T1).get(
        (monster.index, monster.race_id))
    if entry is None:
        return 0, UNKNOWN
    if stays_put(policy, monster):
        return distance, NEVER_MOVE
    elapsed = max(0, snapshot.turn - entry[1])
    moved = -(-elapsed * policy._speed_energy(adjusted_speed(monster)) // ENERGY_NEED_MEAN) + 1
    readings = [(max(0, distance - moved), APPROACH),
                (_telepathy_bound(policy, snapshot, monster), TELEPATHY),
                (_detection_bound(policy, snapshot, monster, entry[1]), DETECTION)]
    return max(readings, key=lambda reading: reading[0])


def cell_disproved(policy, snapshot, monster) -> bool:
    """``monster`` is remembered, not shown, and the board proves it farther than its last shown
    cell (``nearest_reading``: the telepathy's or a detection's bound above that cell's distance):
    it has left that cell, so no walk goes to a use cell of it (deep_teleport ``_walk_step``).
    The use asks only a shown monster (destruction_use ``_threat_in_reach``), so a walk to that cell
    ended where the use refused it and the floor's own ladder walked back (n1-c life-239, 90F,
    2026-12-16).  Its threat is read as before (``threatens_now`` reads the same bound).

    Once disproved, the cell stays disproved until the monster is shown again (``DISPROVED``: the
    last shown turn of the memory entry it was disproved for).  The proof holds only while the
    player stands within the bound of the cell; with the powered circle's 18 the walk ends 18 off
    (destruction_use ``approach_cell``), where the telepathy's 21 disproves an empty cell, and a
    step of the explore back past 21 would make the cell a goal again (the walk and the explore
    alternating, as n1-c life-239 did between 13 and 14, coordinator 2026-12-18)."""
    least, bound = nearest_reading(policy, snapshot, monster)
    if bound in (SHOWN, UNKNOWN):
        return False
    from hengbot import monster_memory  # import cycle
    key = (monster.index, monster.race_id)
    entry = monster_memory.entries(policy, snapshot, t1_spell_range.DEEP_T1).get(key)
    if entry is None:
        return False
    marks = _disproved(policy, snapshot)
    if bound in (TELEPATHY, DETECTION) and least > game_distance(monster.position, snapshot.player.position):
        if marks.get(key) != entry[1]:
            setattr(policy, DISPROVED, (snapshot.floor_key, {**marks, key: entry[1]}))
        return True
    return marks.get(key) == entry[1]


# (floor_key, {(index, race): the DEEP_T1 entry's last shown turn}) of the remembered T1s whose
# last shown cell the floor visit proved empty (``cell_disproved``).
DISPROVED = "_deep_t1_disproved"


def _disproved(policy, snapshot) -> dict:
    memory = getattr(policy, DISPROVED, None)  # restored checkpoints may predate it
    return memory[1] if memory is not None and memory[0] == snapshot.floor_key else {}


def stays_put(policy, monster) -> bool:
    """``monster``'s own race is shown (``_race_shown``: not a shadower) and closes no distance by
    its own actions (immobile_threat_memory ``stays_put``: NEVER_MOVE, no spell that moves it).

    Coordinator 2026-12-08 (owner approved): n1-d life-004 (bot-0ca4c1336, Angband 80-98F), 4 of
    the 9 LEAVEs after *Destruction* were read from ★シヴァの化身の軟革ブーツ (race 1264, a mimic:
    NEVER_MOVE, EMPTY_MIND, speed +20, HOLD and breaths) remembered 20 cells off, read 19 by the
    detection bound's assumed moves and inside the spell range plus its actions."""
    return _race_shown(policy, monster) and immobile_threat_memory.stays_put(policy, monster)


def _race_shown(policy, monster) -> bool:
    """The board names ``monster``'s own race: its name is the race's (a shadower's 『あやしい影』 is
    read as another race, hidden_race ``reading_race``)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return knowledge is not None and monster.name in knowledge.names


def _telepathy_bound(policy, snapshot, monster) -> int:
    """TELEPATHY_RANGE + 1 when the board proves ``monster``, not shown, stands beyond the
    telepathy's reach, else 0.  The game marks every monster within MAX_PLAYER_SIGHT of a
    telepathic player ``ml`` (monster-update.cpp:425-439 and update_telepathy_sight :244-280) unless
    its race is EMPTY_MIND (never) or WEIRD_MIND (one game turn in ten, :222-242), and the board
    lists every ``ml`` monster (bot-json-output.cpp make_detected_monsters_json, the visible list
    its in-view part).  So it holds only with telepathy now, not hallucinating (the board does not
    name what it shows), on a dungeon known not DARKNESS (the reach is a quarter there without
    see_nocto, which the board does not report), and for a monster whose own race is shown with a
    mind (a shadower's real race is not known)."""
    from hengbot import ability_sources  # import cycle

    player = snapshot.player
    if not ability_sources.has_ability(player, "telepathy") or player.hallucinated:
        return 0
    info = getattr(policy, "_dungeon_knowledge", {}).get(snapshot.floor_key[0])
    if info is None or "DARKNESS" in info.flags or not _race_shown(policy, monster):
        return 0
    flags = policy._monrace_knowledge[monster.race_id].flags
    if "EMPTY_MIND" in flags or "WEIRD_MIND" in flags:
        return 0
    return TELEPATHY_RANGE + 1


def _detection_bound(policy, snapshot, monster, last_shown: int) -> int:
    """The least distance ``monster`` can be now when a monster detection that would have shown it
    landed at or after the board it was last shown on (``last_shown``) and did not show it, else
    0.  detect_monsters_if (spells-detection.cpp:116-143) marks every monster of its kind within
    the range of the caster's cell, and the next board lists it (``ml``), so at the cast it stood
    beyond the radius; since then it may have closed STEP_CLOSES a step for each of its actions,
    and the legs from the cast's cell add TRIANGLE_SLACK.  The casts: me_powers
    ``revealing_casts`` (the absorbed powers' and a caster's landed uses, their radius) and
    deep_detection_rod ``landed_casts`` (a carried Rod of Detection's zaps)."""
    from hengbot import deep_detection_rod, me_powers  # import cycle

    if getattr(policy, "_dungeon_knowledge", {}).get(snapshot.floor_key[0]) is None:
        return 0  # me_powers reads an unknown dungeon's radius whole (not a DARKNESS third)
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    flags = knowledge.flags if knowledge is not None and _race_shown(policy, monster) else UNKNOWN_RACE_FLAGS
    casts = [*me_powers.revealing_casts(policy, snapshot, flags),
             *deep_detection_rod.landed_casts(policy, snapshot)]
    here = snapshot.player.position
    speed = policy._speed_energy(adjusted_speed(monster))
    best = 0
    for centre, radius, turn in casts:
        if turn < last_shown:
            continue
        actions = -(-max(0, snapshot.turn - turn) * speed // ENERGY_NEED_MEAN) + 1
        best = max(best, radius + 1 - game_distance(centre, here) - TRIANGLE_SLACK
                   - STEP_CLOSES * actions)
    return best


def _facts(policy, snapshot) -> frozenset:
    """The T1s of the floor visit by identity: the known ones (t1_spell_range ``known_t1s``: the
    shown ones read T1 now and the remembered ones at their last shown cell) and every one the
    floor's deep T1 memory still holds (monster_memory ``DEEP_T1``), whatever the telepathy
    shows now and however a shown one reads on this board: a T1 passing out of the telepathy's
    range one step away is no change of facts (coordinator 2026-12-01, n1-b life-424 66F), nor
    is one shown again and then read as no T1 alone (``alone_t1`` judges the shown monster with
    its company, n1-a life-546 76F: index 25, race 789, a remembered T1, shown asleep at
    (16,14) from (20,32) and read no T1 there)."""
    from hengbot import monster_memory  # import cycle

    remembered = monster_memory.entries(policy, snapshot, monster_memory.DEEP_T1)
    return frozenset({(monster.index, monster.race_id)
                      for monster in t1_spell_range.known_t1s(policy, snapshot)} | set(remembered))


def _evidence(policy, snapshot) -> bool:
    """This board says something new of a known T1: one is shown awake, or a line may have woken
    one (t1_spell_range ``_noise_heard``: its name, a shriek, a stirring)."""
    shown = {(monster.index, monster.race_id): monster
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    for monster in t1_spell_range.known_t1s(policy, snapshot):
        now = shown.get((monster.index, monster.race_id))
        if now is not None and not now.asleep:
            return True
        if t1_spell_range._noise_heard(snapshot, monster):
            return True
    return False


def _committed(policy, snapshot, found: Verdict) -> Verdict:
    """``found`` held to the floor visit's committed plan (``COMMIT``: the kind, the known T1s by
    identity, the HP it was chosen at).  The plan changes only when the facts do: another known T1
    (``_facts``), a board that says something new of one (``_evidence``), the HP under the
    committed HP, or the committed walk without a step.

    - a committed ``LEAVE`` is not given up for the walk to a use, for ``CARRY_ON`` or for a
      board that knows no T1 (``_leave_held``) until the floor is left, a T1 comes within reach of
      a use not refused (``destroy-in-reach``: it is used on), the HP falls under the committed
      HP, or a T1 identity it was not chosen for is learned (``_leave_holds``) -- not for a known
      one shown awake (``_evidence`` is no reason to give a leave up) nor for one shown and read
      no T1 alone there (n1-c life-224 95F 9050725-9050878: the walk away and the walk toward
      flipped 5 times; n1-a life-546 76F 2026-12-01 18:46:07, loop-detected: the leave committed
      at (20,37) gave way at (20,32), where the remembered T1 race 789 was shown and the facts or
      ``_evidence`` changed, and the approach walked five cells east, the leave's stairs walk the
      same five back, four laps);
    - a committed ``CARRY_ON`` with an approach under way (threat_tiers ``approach_committed``) is
      not given up for ``LEAVE`` or ``DESTROY`` (n1-b life-424 66F 7611637-7611809: プラネター shown
      asleep at (33,121) read CARRY_ON and the approach stepped north; one step south it was out
      of the telepathy, remembered inside its sensing radius, read awake, and the leave's stuck
      walk stepped back, 20 times until the oscillation guard); only while that approach has a
      step on this board (threat_tiers ``approach_has_step``): held without one, the rungs below
      answered the board and stepped back to where the T1 is shown asleep (n1-b life-424 90F
      2026-12-01 13:40:04, (26,136) <-> (27,135), 40 decisions), so the leave answers and is
      committed, and ``leave-held`` keeps it on the cell the approach came from;
    - a ``DESTROY`` is given up for the leave only with no step left (``_verdict``).
    Asked once a decision (``verdict``'s memo)."""
    facts = _facts(policy, snapshot)
    memory = _memory(policy, snapshot)
    hp = snapshot.player.hp
    if (memory is not None and memory[1] == LEAVE and found.kind != LEAVE
            and found.reason != PREFIX + "destroy-in-reach" and _leave_holds(memory, facts, hp)):
        return Verdict(LEAVE, PREFIX + "leave-held", found.acting, found.targets)
    if (memory is not None and memory[1] == CARRY_ON and found.kind in (LEAVE, DESTROY)
            and memory[2] == facts and hp >= memory[3] and not _evidence(policy, snapshot)
            and threat_tiers.approach_has_step(policy, snapshot)):
        return Verdict(CARRY_ON, PREFIX + "approach-held", found.acting, found.targets)
    if memory is not None and memory[1] == LEAVE and found.kind == LEAVE:
        # The leave keeps every T1 identity it was held for (one forgotten and met again is none
        # new) and the HP of the last board that read the leave itself: the HP falling since is
        # the drop that gives it up (``_leave_holds``), not a regeneration short of the HP it was
        # first chosen at (n1-a life-546 76F: 1129, 1117 at (20,37), 1123 back at (20,32)).
        facts = memory[2] | facts
        if hp != memory[3]:
            setattr(policy, COMMIT, (snapshot.floor_key, LEAVE, facts, hp, memory[4]))
            return found
    if memory is None or memory[1] != found.kind or memory[2] != facts:
        setattr(policy, COMMIT, (snapshot.floor_key, found.kind, facts, hp,
                                 approach_commit(policy, snapshot)))
    return found


def forget_destroyed(policy, keys) -> None:
    """The player's own *Destruction* deleted ``keys`` ((index, race), monster_memory
    ``DESTRUCTION_FORGETS``): a committed plan made for one of them is dropped, and the next board
    judges the T1s left afresh (owner 2026-11-10 「積極的に*破壊*で消しにいく」 and 2026-12-08
    「強敵を破壊で消したら探索を続行してよいルールにしたはずだが守られているか？」).  Until 2026-12-18 a
    ``LEAVE`` committed before the use held after it while the T1s left were a subset of its facts
    (``_leave_holds``), so the use was followed by the leave's stairs walk and Recall."""
    memory = getattr(policy, COMMIT, None)
    if memory is None or not memory[2]:
        return
    if set(keys) & set(memory[2]):
        setattr(policy, COMMIT, None)


def _memory(policy, snapshot):
    """The floor visit's ``COMMIT``, else None."""
    memory = getattr(policy, COMMIT, None)
    return memory if memory is not None and memory[0] == snapshot.floor_key else None


def _leave_holds(memory, facts, hp) -> bool:
    """A committed ``LEAVE`` (``memory``) holds on this board: no T1 identity the leave was not
    chosen for (``facts`` within the committed ones) and the HP not under the HP of the last board
    that read the leave itself.  A
    T1 of those shown awake, in and out of view, is no new fact (coordinator 2026-12-01: the plan
    changes at most once between the approach and the leave on a floor visit)."""
    return facts <= memory[2] and hp >= memory[3]


def _leave_held(policy, snapshot) -> Verdict | None:
    """The committed ``LEAVE`` on a board with no T1 known by ``known_t1s`` but one the floor
    visit's facts still hold (``_facts``: a remembered one shown now and read as no T1 alone),
    else None (no verdict: no T1 known)."""
    memory = _memory(policy, snapshot)
    if memory is None or memory[1] != LEAVE:
        return None
    facts = _facts(policy, snapshot)
    if not facts or not _leave_holds(memory, facts, snapshot.player.hp):
        return None
    return Verdict(LEAVE, PREFIX + "leave-held")


def approach_commit(policy, snapshot):
    """(the key (index, race) of the T1 the approach to a *Destruction* committed to on this floor
    visit, the cell the player stood on when it was last walked to), else None (``COMMIT``;
    threat_tiers ``approach_subject`` keeps it)."""
    memory = getattr(policy, COMMIT, None)
    if memory is None or memory[0] != snapshot.floor_key or len(memory) < 5:
        return None
    return memory[4]


def set_approach_commit(policy, snapshot, subject) -> None:
    """Keep the approach's ``subject`` ((key, cell) or None) for the floor visit."""
    memory = getattr(policy, COMMIT, None)
    if memory is None or memory[0] != snapshot.floor_key:
        memory = (snapshot.floor_key, None, None, snapshot.player.hp)
    setattr(policy, COMMIT, (*memory[:4], subject))


def loot_first(policy, snapshot) -> bool:
    """Whether any fetch or loot walk may come before the use or the walk to it (destruction_use
    ``loot_then_use``, destruction_loot ``continue_fetch``, threat_tiers' loot walk first): not
    while a T1 that can act is known (``DESTROY``, ``PENDING`` or ``LEAVE``), nor while an approach to a
    *Destruction* is committed on the floor visit (threat_tiers ``approach_committed``: the
    order (b) before any loot, and (d) loot only with no approach under way; coordinator
    2026-12-01, n1-b life-424 77F: at the use cell (41,21) the fetch toward a frontier 20 cells
    off stepped '8' to (40,21), out of reach, where the approach stepped '2' back, 59 + 35
    decisions until the loop detector)."""
    found = verdict(policy, snapshot)
    if found is not None and found.kind in (DESTROY, LEAVE, PENDING):
        return False
    return not threat_tiers.approach_committed(policy, snapshot)


def deferrable(policy, snapshot) -> bool:
    """Whether ``loot_first`` refuses the fetch before a use only for the committed approach to a
    *Destruction* (threat_tiers ``approach_committed``): no T1 can act by this module's reading --
    no verdict (no T1 known, or below 50F) or ``CARRY_ON`` (every known T1 asleep, a remembered
    one only while t1_spell_range ``sleep_holds``, and not 即死: ``instant_death`` counts the
    sleepers, owner 2026-12-07).  Under ``DESTROY``, ``LEAVE``, ``PENDING`` and ``INSTANT_DEATH``
    nothing is fetched first as before.

    The approach was put before every loot for its loop (n1-b life-424 77F: the fetch toward a
    frontier 20 off stepped out of reach and the approach stepped back), not for a danger the
    sleeping T1 poses; the fetch that waits on this (destruction_loot ``deferred``, owner
    2026-12-14/15 「アイテムの回収率を高めなければならない」) walks only to piles from which the use
    is still due, by a known way.  Asked on every board: a T1 that wakes, or a remembered one
    whose sleep no longer holds, turns the verdict and ends the wait."""
    found = verdict(policy, snapshot)
    if found is not None and found.kind != CARRY_ON:
        return False
    return threat_tiers.approach_committed(policy, snapshot)


def walk_on(policy, snapshot, hostiles) -> bool:
    """The one 50F+ answer to "walk on, or hold a choke here" for the melee-pack choke owners
    (policy ``_detected_threat_preparation_key``, policy_combat ``_melee_swarm_combat_key`` and
    ``_choke_engagement_key``): True when no choke is held -- the verdict moves the character
    (``LEAVE`` or ``DESTROY``), or ``hostiles`` are an engagement the free attacks win
    (threat_tiers ``free_win``: ``tier_of`` T3, the engagement's own reading, its decided side
    held with the tiers' margin, the reading the decision row records).  Then
    the walk goes on and the fight is met where the walk meets the pack; a T2 pack (only the
    supplies win it) still gets its choke, and below 50F, on quest floors and on the finale's
    floors nothing changes (``in_scope``).  Not the summoner's choke or the anaguma pocket: a
    summoner's pack grows, which the tier of the board does not see.

    n1-a life-546 (Rogue Lv50, HP 1129, permanent speed +26, Angband 90F, 2026-12-04 05:46:47,
    turn 12422487, loop-detected): 12-16 awake シャウラス・リーパー (race 1234, L33, speed +5, two
    3d13 blows, FRIENDS) at the mouth of the tunnel the pocket had dug; from its end (38,9) one was
    in view, the detected choke handed the board to the visible channel (one converging melee
    monster, no swarm), and the walk (seek-loot, then the stuck walk) stepped '9' to (37,10), out
    of its sight, where the detected choke stepped '1' back: 30 times each way in 82 decisions, to
    the loop guard.  The tier was T3 throughout (free margin 516-931 over the reserve 113), and
    pack animals keep out of a corridor while the player's HP is high (policy_combat
    ``_choke_stall_released_for``), so the choke waited for a pack that came one at a time."""
    if not hostiles or not in_scope(policy, snapshot):
        return False
    found = verdict(policy, snapshot)
    if found is not None and found.kind in (LEAVE, DESTROY):
        return True
    return threat_tiers.free_win(policy, snapshot, hostiles)


def committed_walk_key(policy, snapshot) -> str | None:
    """The step of the walk the floor visit committed to for a known T1, else None: the begun
    fetch of destruction_loot (only where ``loot_first`` lets it go on), else the committed
    approach to a *Destruction* (threat_tiers ``remembered_approach_key``).  None under the
    ``LEAVE`` and ``INSTANT_DEATH`` verdicts.  Asked by deep_teleport ``stuck_key`` first: the
    stuck escape's walk is not taken while a committed walk has a step (n1-b life-424: the
    navigation livelock's valve and the ping-pong guard answered stuck:deep-walk between the
    approach's and the fetch's steps)."""
    from hengbot import destruction_loot  # import cycle

    found = verdict(policy, snapshot)
    if found is None or found.kind in (LEAVE, INSTANT_DEATH):
        return None
    if destruction_loot.fetch_committed(policy, snapshot):
        fetched = destruction_loot.continue_fetch(policy, snapshot)
        if fetched is not None:
            return fetched
    if threat_tiers.approach_committed(policy, snapshot):
        return threat_tiers.remembered_approach_key(policy, snapshot)
    return None


def oscillation_key(policy, snapshot) -> str | None:
    """The oscillation breaker's answer at 50F+ (policy_navigation ``_break_positional_oscillation``)
    while a verdict holds: the committed walk (``committed_walk_key``), else under ``LEAVE`` the
    stuck escape (deep_teleport ``stuck_key``); None and the breaker steps as before."""
    found = verdict(policy, snapshot)
    if found is None or found.kind == INSTANT_DEATH:
        return None
    if found.kind == LEAVE:
        return None if snapshot.player.recalling else deep_teleport.stuck_key(policy, snapshot)
    return committed_walk_key(policy, snapshot)


def key(policy, snapshot) -> str | None:
    """The safe-now layer's rung (dungeon_ladder): the ``DESTROY`` use or walk, the ``LEAVE``
    ladder, else None and the layers below answer."""
    found = verdict(policy, snapshot)
    if found is None:
        return None
    if found.kind == DESTROY:
        answer = destruction_use.loot_then_use(policy, snapshot, list(found.targets), loot=False)
        if answer.key is not None:
            return answer.key
        step = deep_teleport._walk_step(policy, snapshot, list(found.targets))
        if step is not None:
            policy.last_reason = threat_tiers.APPROACH_REASON
            return policy._step_toward(snapshot, step)
        return committed_walk_key(policy, snapshot)
    if found.reason == REDETECT_REASON:
        detected = _redetect_key(policy, snapshot)
        if detected is not None:
            return detected
        found = replace(found, kind=LEAVE)
    if found.kind in (CARRY_ON, PENDING):
        # The approach under way, before the floor work, the loot, the descent and the explore
        # below (n1-b life-424 66F: seek-downstairs and the approach alternated).
        return committed_walk_key(policy, snapshot)
    if found.kind != LEAVE:
        return None
    if snapshot.player.recalling:
        return _recall_wait_key(policy, snapshot)
    # Supervisor 2026-12-15 (hunted_fetch): a hunted item still fetchable while no acting T1
    # threatens, comes nearer or has a line to the route, before the stairs and the stuck ladder.
    from hengbot import hunted_fetch  # import cycle
    held = hunted_fetch.key(policy, snapshot, lined=tuple(found.acting),
                            reason=hunted_fetch.VERDICT_REASON)
    if held is not None:
        return held
    stairs = policy._escape_by_stairs(snapshot) or _down_stairs_key(policy, snapshot)
    if stairs is not None:
        policy.last_reason = threat_tiers.SENSED_LEAVE_PREFIX + "stairs"
        return stairs
    return deep_teleport.stuck_key(policy, snapshot)


def _down_stairs_key(policy, snapshot) -> str | None:
    """Under ``LEAVE``, the downstairs under the player the direct descent takes now
    (ladder_descent ``direct_descent_admitted``, the gate deep_teleport ``_stuck_goals`` chose it
    by), else None.  Until 2026-12-01 a reached downstairs was only marked reached (``stuck_key``
    answers None on a goal) and the next board walked on to the next goal before the descent
    layer below took it (n1-c life-227 89F replayed with the player stood on the downstairs
    (54,88): 'stuck:deep-walk' '6' off it on every board)."""
    from hengbot import fled_floor_stairs, ladder_descent  # import cycle

    if policy._floor_navigation_exit_locked(snapshot):
        return None
    here = snapshot.grid_at(snapshot.player.position)
    if here is None or not here.is_descent:
        return None
    reason = policy.last_reason
    admitted = ladder_descent.direct_descent_admitted(policy, snapshot, here)[0]
    policy.last_reason = reason
    if not admitted:
        return None
    # The up stair it lands on does not lead back here (as the escape by the down stairs,
    # policy ``_down_stairs_underfoot_key``).
    fled_floor_stairs.note_flight(policy, snapshot)
    return DOWN_STAIRS_KEY


def zone_exit_step(policy, snapshot):
    """The first step of the shortest walk off the zone, when the player stands on a cell whose
    danger reaches the HP (t1_spell_range ``danger_at``), else None.  The one answer to "I stand
    inside the zone: which way out" (the Recall's countdown below, and deep_teleport ``stuck_key``
    before its Stone to Mud and Recall), where the verdict applies (``in_scope``: not the
    99F/100F battle's floors).

    The walk may cross the zone's own cells (every one of them is kept off by the walk veto,
    t1_spell_range ``refresh_zone``, so from inside the zone no walk had a step: the goal walks,
    the countdown's walk and the leave's tour all answered nothing) but no other vetoed cell; its
    goal is the nearest known passable cell outside the zone.  Until 2026-12-05 the walk kept off
    the zone too, so a player whose every neighbour was in it stood still: n1-c life-231 (Angband
    87-90F, 2026-12-04 22:55 - 2026-12-05 01:32, build 9ca3dec0d / 13fcd21a2) read 19 of its 38
    ``stuck:deep-recall`` on such a cell (the danger 734-1632 against HP 725-940, the T1 15-17
    cells off out of its line of fire, every neighbour in the zone), and the countdown then waited
    on that cell 15-35 player turns."""
    if not in_scope(policy, snapshot):
        return None
    here = snapshot.player.position
    found = t1_spell_range.threats(policy, snapshot)
    if not found or t1_spell_range.danger_at(policy, snapshot, here, found) < snapshot.player.hp:
        return None
    zone = t1_spell_range.zone(policy, snapshot)
    veto = policy._walk_veto(snapshot) - zone
    seen = {here}
    queue = deque([(here, None)])
    while queue:
        position, first = queue.popleft()
        if position != here and position not in zone:
            return first
        for neighbour in policy._walkable_neighbors(snapshot, position):
            if neighbour in seen or neighbour in veto:
                continue
            seen.add(neighbour)
            queue.append((neighbour, neighbour if first is None else first))
    return None


def _recall_wait_key(policy, snapshot) -> str | None:
    """The Recall's countdown under ``LEAVE``: off a cell whose danger reaches the HP, the step
    off the zone (``zone_exit_step``); else one turn in place (no explore, no fetch)."""
    step = zone_exit_step(policy, snapshot)
    if step is not None:
        policy.last_reason = WAIT_WALK_REASON
        return policy._step_toward(snapshot, step)
    # Supervisor 2026-12-15 (hunted_fetch): within the countdown's reach (recall_wait_reach), with
    # no hostile in view (owner 2026-11-23 「眠っていても止める」, as deep_recall_loot), the hunted
    # item over unmapped cells instead of the wait.
    from hengbot import hunted_fetch, recall_wait_reach  # import cycle
    if not any(monster.hostile for monster in snapshot.visible_monsters):
        found = verdict(policy, snapshot)
        held = hunted_fetch.key(policy, snapshot, lined=tuple(found.acting) if found is not None else (),
                                max_path_distance=recall_wait_reach.max_path_distance(policy, snapshot),
                                reason=hunted_fetch.COUNTDOWN_REASON)
        if held is not None:
            return held
    policy.last_reason = WAIT_REASON
    return search_ban.wait_key(snapshot)


# The most T1s the decision row lists (``report``).
REPORT_T1S = 5


def report(policy, snapshot) -> dict:
    """The decision row's view of this board's verdict ({} when none was asked): its kind and
    reason, and ``t1s``, the T1s it was read from (``_reported_t1s``)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory[0] != snapshot.turn:
        return {}
    found = {"kind": memory[1], "reason": memory[2]}
    t1s = _reported_t1s(policy, snapshot, memory[3] if len(memory) > 3 else ())
    if t1s:
        found["t1s"] = t1s
    return found


def _reported_t1s(policy, snapshot, acting) -> list:
    """The T1s of the verdict for the decision row (coordinator 2026-12-08): the acting ones it
    was read from, else the known ones (``CARRY_ON``: all asleep), else the floor visit's
    remembered ones (``leave-held`` on a board that shows none).  At most REPORT_T1S, the most
    dangerous first: race, name, game distance, awake, shown on this board or remembered, the
    casts of one player turn (t1_spell_range ``cast_sum``), the nearest distance ``threatens_now``
    read and what bounded it (``nearest_reading``, coordinator 2026-12-08) and, for an awake one,
    ``threatens_now``.  Log only.

    n1-d life-004 and n1-c life-232 (Angband 80-95F, 2026-12-08): 126 of 140 and 115 of 142 floor
    visits left under ``LEAVE`` with no decided T1 in the row's ``threat_tiers.monsters`` (the
    monsters shown now), so the row could not say which T1 the floor was left for."""
    from hengbot import monster_memory  # import cycle

    monsters = list(acting) or t1_spell_range.known_t1s(policy, snapshot)
    if not monsters:
        monsters = [monster for monster, _turn in monster_memory.entries(
            policy, snapshot, monster_memory.DEEP_T1).values()]
    if not monsters:
        return []
    shown = {(monster.index, monster.race_id) for monster in monster_memory.shown_by_index(snapshot).values()}
    here = snapshot.player.position
    rows = []
    for monster in monsters:
        row = {"race": monster.race_id, "name": monster.name,
               "distance": game_distance(monster.position, here), "awake": not monster.asleep,
               "shown": (monster.index, monster.race_id) in shown,
               "casts": t1_spell_range.cast_sum(policy, snapshot, monster)}
        row["nearest"], row["bound"] = nearest_reading(policy, snapshot, monster)
        if not monster.asleep:
            row["threatens"] = threatens_now(policy, snapshot, monster)
        rows.append(row)
    rows.sort(key=lambda row: (not row.get("threatens", False), -row["casts"], row["distance"]))
    return rows[:REPORT_T1S]

