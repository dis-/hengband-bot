"""A KILL_ALL floor walked room by room: ``engagement_plan.room_sweep``.

The data (QUEST_25 gives the reasons of its cells):

 * ``stands``: the cells walked in order; ``meet_turns`` waits there for what comes;
   ``read_light`` lights the room from there, once a round, enemy or none, unless the board
   shows it lit already (quest_room_light);
 * ``last_targets``: what is left until every stand has been walked, each with its
   ``race``, ``cell``, the ``stand`` it is shot from and the closed ``door``, if any, that
   the stand opens first;
 * ``left_alone_races``: last targets that are no target at all until the walk reaches their
   first stop: seen, they get no shot, no walk, no wait, and rest goes on.  From that stop on,
   one seen before and out of sight now is walked to where it was last seen (owner 2026-11-05
   「プレイヤーを移動させられた場合は最後に見えた場所へ移動。モンスターが移動した場合は歩いて探す」):
   the walk's own stops wait until that cell is in the light and in line.  Standing there with
   nothing on it, the monster has moved (or died), and the stops are walked one by one;
 * ``line_races``: never-moving casters whose direct line every walk crosses as little
   as it can, and on which nobody rests or waits by choice (Q18's first fights, 2026-11-04:
   n1-a died standing on a cell under fire);
 * ``enemy_wait_turns``: the far bound on a coming enemy that stays in view without a
   shot or a blow; ``rest_below_ratio``: rest below this on a quiet floor;
 * ``max_rounds``: full walks with the quest still open before the plan gives the quest up
   (quest_sweep_end, 2026-12-01; it stopped by name before);
 * ``unseen_attacker``: "cover_or_close", see below;
 * ``light_dark_room``, ``opening_quaff``: quest_room_light;
 * ``exit_when_out_of_healing``: see below;
 * ``alignment_split`` (QUEST_33): no walk enters a cell where a GOOD and an EVIL summoner would
   both act, a stop on one waits, and a stop's ``after_races_dead`` waits for those races
   (quest_alignment_split); a plan naming ``facing_casts_to_abort`` gives the quest up once the
   sides summon at each other that often (QUEST_33 does not);
 * ``lure_approach`` (QUEST_33 段2, owner 2026-11-19 「ガチャピンを先に女王アリの範囲外まで誘導して処理。
   終わったら森側からなるべく射線を通さないように女王アリに近づいて処理。壁を溶かすことも考慮に入れること。」):
   the lure of one side's summoners out of the other's range, then the approach, ahead of the stops
   (quest_lure_approach);
 * ``summon_answer`` (QUEST_33, owner 2026-11-19 「召喚を何度受けても放棄しない」): each summon received
   is answered ahead of the plan's 即死 rung -- teleport on 即死, else the action that kills the
   summoner, else disengage -- and the floor is never left for summons (quest_summon_answer).  After
   the disengage the plan's fight and walk give way to its steps (``after_key``): what acts on the
   player is fought, summoners first; when safe, a rest; then the summoner and its summons are lured
   out a few at a time until they are gone;
 * ``alignment_split.when_mixed`` (QUEST_33, owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」):
   the sides seen already mixed and summoning at each other, the haste and the assault on the EVIL side
   under the survival rungs, ahead of the plan's fight, lure and walk (quest_mixed_assault).

Q25 owner 2026-11-04.  「手のドルジは最後に回して戻って撃つ」: everything else first, then the
door and the shot; teleported away, the same stand is walked back to with no limit on
attempts (a stand ends only when reached).  「テレポートで立て直すだけ」: below the line
(``abort_conditions.hp_ratio``) Recall is not read: Teleportation, then a potion after a
teleport that still left an enemy on the player.  ``abort_conditions.recall_below_teleports``:
below that many scrolls, with an enemy about, Recall is read and the fight goes on
(once_quest_recall.below_scroll_floor, which keeps every other recall rung held too).  QUEST_33
names 0 (owner 2026-11-19 「Q33内ではテレポートの巻物の不足による帰還は却下する」): no recall for the
scrolls; with none left, a potion below the line, else the fight goes on.  Cure
Critical Wounds is no HP recovery (owner 2026-11-03).  A quiet floor is rested on at any HP
(owner 2026-11-03).

The stair leaves and fails the quest (quest.cpp leave_quest_check).  Owner 2026-11-04
「薬を使い切っていたら踏んで良い」: taken only at PANIC_HP_RATIO or below (the ladder's own
life-threat line) with an enemy about, no Healing left, and a walk of at most
ITEM_DESTROYING_BREEDER_STAIR_DISTANCE steps (the ladder's distance for a stair under threat).

Owner 2026-11-04 「光の巻物を読む」: the floor is dark, so the hall is lit from its mouth to
be shot from afar.

Game facts this rests on (C:/hengband/src).  TELE_AWAY and TELE_TO need the caster's direct
line to the player's own cell (mspell-attack.cpp check_thrown_mspell lists both as aimed-off
refusals; decide_lite_projection): quest_exposure's ``pull`` map is that line.  The player's
shot needs the player's line and a monster he sees (target_able).  ``quest_exposure`` shows
no cell on Q25 that has the player's line to a quylthulg without its line back, so the quyls
are shot from in their line, and every walk crosses the fewest lines.  Owner 2026-11-05
「クイルスルグは放置しても問題ないし、簡単には倒せないので最後ドルジの前に処理する」.

A cell a monster's weapon warning refused (warning.cpp process_warning; the latch is the
policy's) is no step while a movement scroll remains (owner: 物資が全て尽きている場合のみ徒歩強行を
許す).  Every walk here goes round it, and a stop reached only over it is passed for this round.
A trap's warning is no refusal (trap_warning, owner 2026-11-05 「罠があるので対応する」): the walk
keeps its way and ``_step_toward`` searches, disarms and crosses.  No walk here weighs traps.

``unseen_attacker``, owner 2026-11-05 「まず暗くて照らせるなら照らす。遮蔽が近ければ遮蔽をとって待ち伏せ。
遮蔽がないか遠ければ想定方向に距離を詰める」: hit by what cannot be seen, with nothing in view to answer,
and after the survival rungs and the light (quest_room_light).  "Near" is one step, by the owner's
earlier 「一歩で遮蔽が取れないなら距離を詰めたほうが良い」.  No message says where the attacker is (何か,
monster-describer.cpp); what is read is today's reading of the retreat (``_recent_reverse_direction``):
it stands ahead of the player's last step.  It needs the player's own line and no light on it, so it
is on a cell ahead with a line to the player, out of the player's light.  One step to a cell none of
those cells has a line to, and out of every ``line_races`` line, is cover.  Else the walk closes on the
nearest of them.  No last step (a teleport's landing), or no such cell, is an unknown direction: the
owner's words do not settle it, and the plan's walk goes on.  A blow is struck back and a blind player
answers by the shared rungs, as before.

On the cover the player holds in ambush: it has answered that hit, so the floor is quiet again and its
own rungs (the potions, the rest) still go first; the shared ladders do not walk him off it.  The hold
ends when an enemy comes into view (the fight rungs answer it, and it is the one expected), when he is
hit again or moved, in a ``line_races`` line, or after ``enemy_wait_turns`` holds.  Blind or confused
he does not hold (the shared rungs cure it) and the hold goes on afterwards.  A cell stepped out of
once for cover is not left the same way again, or the hold, the walk back and the hit would go on for
ever: the next hit there closes.

``key`` runs before the shared survival ladders while an enemy is about: they walk away and
read Recall, which is what this plan refuses.  An enemy is one in view, the unseen's hit, or one
known by telepathy or detection only that fires at the player from where it stands
(quest_plan_base ``Board.firing``, n1-c life-220 2026-11-22: two 船幽霊 out of view held for to
death); the plan's survival rungs answer each.  A quiet board stays with them (food, light,
the unseen) and reaches ``walk_key`` through the navigator.  A leave already decided (a
breeder stalemate, starvation) leaves the board to them.
"""

from __future__ import annotations

import functools

from hengbot import (
    combat_answer,
    left_cells,
    once_quest_recall,
    quest_alignment_split,
    quest_detect_remaining,
    quest_exposure,
    quest_give_up,
    quest_lure_approach,
    quest_mixed_assault,
    quest_plan_base,
    quest_room_light,
    quest_summon_answer,
    quest_supply_leave,
    quest_sweep_end,
    quest_wait_placement,
    resist_potion,
    summon_response,
    threat_tiers,
    unseen_strike,
)
from hengbot.model import Position
from hengbot.policy_constants import (
    ITEM_DESTROYING_BREEDER_STAIR_DISTANCE,
    PANIC_HP_RATIO,
    UP_STAIRS_KEY,
    WAIT_KEY,
)
# The scaffolding shared with quest_find_exit and quest25_battle; the names stay importable here.
from hengbot.quest_plan_base import (  # noqa: F401 -- re-exported
    HOLD_REASON,
    MELEE_REASON,
    RECALL_REASON,
    RESTORE_REASON,
    TELEPORT_REASON,
    _aligned,
    _below_line,
    _cell,
    _door_is_closed,
    _give_up,
    _healing_potion,
    _navigator,
    _never_moves,
    _open_doors,
    _open_terrain,
    _quaff_recovery,
    _restore,
    _RESTORES,
    _shot,
    _path_step as _step,
    _terrain_of,
)

WALK_REASON = "quest-strategy:sweep-walk"
OPEN_REASON = "quest-strategy:sweep-open-door"
APPROACH_REASON = "quest-strategy:sweep-approach"
HUNT_REASON = "quest-strategy:sweep-hunt"
SPLIT_BLOCKED_REASON = "quest:blocked:sweep-split"
LIGHT_REASON = quest_room_light.LIGHT_REASON
EXIT_WALK_REASON = "quest-strategy:sweep-exit-walk"
EXIT_REASON = "quest-strategy:sweep-exit"
COVER_REASON = "quest-strategy:sweep-cover"
CLOSE_REASON = "quest-strategy:sweep-close"
UNSEEN_ATTACK_SIGHT = 20  # MAX_SIGHT, the reach of a monster's spell


def _plan(policy, snapshot) -> dict | None:
    """The plan of the TAKEN quest on this floor; a completed one has left it.  A floor the
    phase battle runs (quest25_battle, Q25's revised plan) is not walked room by room."""
    from hengbot import quest25_battle  # it reads this module's walk helpers

    quest_id = policy._active_fixed_quest_id(snapshot)
    profile = None if quest_id is None else policy.approved_quest_strategy(quest_id)
    if profile is None or quest25_battle.applies(policy, snapshot):
        return None
    return profile.engagement_plan.get("room_sweep")


def walks_over_traps(policy, snapshot) -> bool:
    """This floor's walks do not go round a trap: the stops lie behind them (2026-10-23).
    The phase battle answers its traps itself (quest25_battle)."""
    from hengbot import quest25_battle

    return _plan(policy, snapshot) is not None or quest25_battle.walks_over_traps(policy, snapshot)


def holds(policy, snapshot) -> bool:
    """This board's wait is the plan's own hold: under fire it still holds."""
    return policy.last_reason == HOLD_REASON and _plan(policy, snapshot) is not None


def planned_step(policy, snapshot) -> bool:
    """This board's step is the plan's own: the low-HP walk gate does not rewrite it.  The steps
    toward a shot at what fires at the player, or out of its line (quest_summon_answer
    ``fire_answer_key``), are the plan's answer to that fire; its heal line (50% on QUEST_33) and
    withdrawal line answer the HP on the way."""
    return (policy.last_reason in {WALK_REASON, HUNT_REASON, EXIT_WALK_REASON, COVER_REASON, CLOSE_REASON,
                                   quest_sweep_end.WAKE_WALK_REASON,
                                   quest_summon_answer.FIRE_APPROACH_REASON,
                                   quest_summon_answer.FIRE_WALK_REASON}
            and _plan(policy, snapshot) is not None)


def _left_alone_races(navigator, plan) -> frozenset:
    """The ``left_alone_races`` whose first stop the walk has not reached yet."""
    reached = {stop.get("race") for stop in _stops(plan)[:navigator.sweep_stage + 1]}
    return frozenset(plan.get("left_alone_races", ())) - reached


class _Board(quest_plan_base.Board):
    """The enemies of one board, as this plan weighs them: what it leaves alone yet is no target."""

    def __init__(self, policy, snapshot, profile, navigator, plan):
        super().__init__(policy, snapshot, profile, _left_alone_races(navigator, plan))
        self.contract = contract(plan)


def contract(plan) -> quest_plan_base.Contract:
    """The room sweep's contract: its stops' stands, no cell refused outright (the walks keep off
    the cells an owner left while a way off them leads on), the plan's ``rest_below_ratio``."""
    stands = frozenset(tuple(stop.get("stand", stop.get("cell"))) for stop in _stops(plan)
                       if stop.get("stand", stop.get("cell")) is not None)
    return quest_plan_base.Contract(stand_cells=stands,
                                    recovery_line=quest_plan_base.recovery_line_of(plan))


# -- the way: terrain, lines, walks --------------------------------------------------


_EXPOSURES: dict[tuple, quest_exposure.Exposure] = {}


def _door_is_closed_on_map(navigator, snapshot, cell: tuple[int, int]) -> bool:
    return navigator.battlefield.terrain.get(cell) == "door" and _door_is_closed(snapshot, cell)


def _lines(navigator, plan, snapshot) -> quest_exposure.Exposure:
    """Where the living ``line_races`` reach, through the doors as the board shows them."""
    battlefield = navigator.battlefield
    races = frozenset(plan.get("line_races", ()))
    casters = tuple(sorted(cell for cell, race in battlefield.monster_placements
                           if race in races and cell not in navigator.sweep_gone))
    key = (navigator.quest_id, casters, _open_doors(navigator, snapshot))
    if key not in _EXPOSURES:
        _EXPOSURES[key] = quest_exposure.exposure_map(_open_terrain(navigator, snapshot), casters)
    return _EXPOSURES[key]


def _in_light_and_line(navigator, snapshot, here: tuple[int, int], cell: tuple[int, int]) -> bool:
    """A monster on ``cell`` would be seen from ``here``."""
    return (quest_exposure.game_distance(here, cell) <= max(1, snapshot.light_radius or 1)
            and quest_exposure.projectable(navigator.battlefield.terrain, here, cell))


def _note_gone(policy, snapshot, navigator, plan) -> None:
    """A placed caster's cell in the player's light and line with nothing on it."""
    here = _cell(snapshot.player.position)
    occupied = {_cell(monster.position) for monster in snapshot.visible_monsters}
    for cell, race in navigator.battlefield.monster_placements:
        if (race in plan.get("line_races", ()) and cell not in navigator.sweep_gone
                and cell not in occupied and _in_light_and_line(navigator, snapshot, here, cell)):
            navigator.sweep_gone = navigator.sweep_gone | {cell}


def _note_last_seen(snapshot, navigator, plan) -> None:
    """Where each ``left_alone_races`` monster was last seen on this floor; a cell looked at
    with nothing on it is forgotten (a blind player looks at nothing)."""
    races = plan.get("left_alone_races", ())
    known = [monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and monster.race_id in races]
    here = _cell(snapshot.player.position)
    now = {index: entry for index, entry in navigator.sweep_last_seen.items()
           if snapshot.player.blind or not _in_light_and_line(navigator, snapshot, here, entry[1])}
    now.update({monster.index: (monster.race_id, _cell(monster.position)) for monster in known})
    navigator.sweep_last_seen = now


def _sought_cells(snapshot, navigator, plan) -> dict[int, tuple[int, int]]:
    """The last-seen cells to go to: out of sight now, and past the walk's leaving them alone."""
    left_alone = _left_alone_races(navigator, plan)
    in_sight = {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    return {index: cell for index, (race, cell) in navigator.sweep_last_seen.items()
            if race not in left_alone and index not in in_sight}


def _to_last_seen(policy, snapshot, navigator, plan, blocked=()) -> str | None:
    """The step toward the nearest place a sought cell is looked at from: ground only, where
    there is any.  With no way there the record is dropped and the stops go on."""
    sought = _sought_cells(snapshot, navigator, plan)
    if not sought:
        return None
    terrain = _terrain_of(navigator, snapshot, water=False)
    goals = {Position(*spot) for spot, kind in terrain.items() if kind in quest_exposure.STAND_KINDS
             and any(_in_light_and_line(navigator, snapshot, spot, cell) for cell in sought.values())}
    stepped = _step(policy, snapshot, _path(policy, navigator, plan, snapshot, goals, blocked), WALK_REASON)
    if stepped is None:
        navigator.sweep_last_seen = {index: entry for index, entry in navigator.sweep_last_seen.items()
                                     if index not in sought}
    return stepped


def _refused_cells(policy, snapshot, navigator) -> list[Position]:
    """The cells of the map the weapon warning refused and that may not be stepped on now (the
    gate's own predicate: the all-supplies-exhausted forced walk may take them)."""
    cells = (Position(*cell) for cell in navigator.battlefield.terrain)
    return [cell for cell in cells if policy._warning_step_refused(snapshot, cell)]


def _path(policy, navigator, plan, snapshot, goals, blocked=(), *, split=True) -> list[Position]:
    """The walk with the fewest cells in a caster's line, then the fewest steps; through
    deep water only from where no dry walk leads (a teleport can land on a shore); never
    over a cell the warning refused, nor a cell an owner left (left_cells), nor, unless
    ``split`` is False (the exit walk), a cell where both sides' summoners would act
    (quest_alignment_split)."""
    start = _cell(snapshot.player.position)
    goals = {_cell(goal) for goal in goals}
    taken = (frozenset(_cell(cell) for cell in (*blocked, *_refused_cells(policy, snapshot, navigator)))
             | left_cells.refused_yx(policy, snapshot))
    if split:
        taken |= quest_alignment_split.refused_cells(policy, snapshot, navigator, plan)
    lines = _lines(navigator, plan, snapshot)
    path = quest_plan_base._least_exposed_walk(navigator, snapshot, lines, start, goals, taken)
    return [Position(*cell) for cell in path]


def _in_line(navigator, plan, snapshot) -> bool:
    return _cell(snapshot.player.position) in _lines(navigator, plan, snapshot).pull


def _out_of_line(policy, snapshot, navigator, plan) -> str | None:
    """Hurt on a quiet board in a living caster's line: to the nearest cell out of them."""
    if (snapshot.player.hp_ratio >= float(plan["rest_below_ratio"])
            or not _in_line(navigator, plan, snapshot)):
        return None
    lines = _lines(navigator, plan, snapshot).pull
    walkable = _terrain_of(navigator, snapshot, water=False)
    free = {Position(*cell) for cell, kind in walkable.items()
            if kind in quest_exposure.STAND_KINDS and cell not in lines}
    return _step(policy, snapshot, _path(policy, navigator, plan, snapshot, free), WALK_REASON)


# -- the walk ------------------------------------------------------------------------


def _stops(plan) -> list[dict]:
    return [*plan["stands"], *plan["last_targets"]]


def _next_stop(navigator, plan) -> None:
    navigator.sweep_stage += 1
    navigator.sweep_meet_turns = 0
    navigator.wait_goal = None
    if navigator.sweep_stage >= len(_stops(plan)):
        navigator.sweep_stage = 0
        navigator.sweep_round += 1
        # A round in which the plan answered no hostile (``_note_contact``): the stops find nothing
        # more (n1-c life-217, Quest 33, 2026-11-20 00:45-01:22: [20,39] and the two last targets
        # walked round 12 times; n1-a life-537, 2026-11-25: 100 rounds past two cave spiders).
        navigator.sweep_found_nothing = not navigator.sweep_round_contact
        navigator.sweep_round_contact = False


# The walk's own answers: on a board with a hostile known they leave it be (``_note_contact``).
_WALK_REASONS = frozenset({WALK_REASON, LIGHT_REASON, OPEN_REASON, SPLIT_BLOCKED_REASON,
                           quest_sweep_end.WAKE_WALK_REASON, quest_sweep_end.WAKE_HOLD_REASON})


def _walk_mark(navigator) -> tuple:
    """Where the walk stands before a decision: a stop's own wait moves it (``_hold_key``)."""
    return navigator.sweep_stage, navigator.sweep_round, navigator.sweep_meet_turns


def _note_contact(policy, snapshot, navigator, answered, *, enemy, mark: tuple) -> None:
    """The round met a hostile only when the plan answered one: a blow, a shot, a wait for what
    comes, a summon's answer, the shared ladders' fight (``answered`` None with an enemy on the
    board), anything but the walk's own steps (``_WALK_REASONS``, a stop's own wait).

    n1-a life-537 (Quest 33, 2026-11-25 19:51-20:21, Zombie warrior Lv48 with telepathy and no bolts):
    two 洞窟蜘蛛 (race 60: level 2, vision 8, WEIRD_MIND), random monsters of the map's ``5``, wandered
    the trees at [18,47..51] and the west room's [20,3..4].  The telepathy showed one on a few boards
    of every round, no shot reached it (no bolts) and no walk went to it (the plan closes only on
    what never moves, owner 2026-11-25 (b)-1), yet each board counted as the round's contact, so no
    round was found empty and kill_all_patrol was never asked: the stops were walked 100 times and the
    plan stopped by name (``NOTHING_LEFT_REASON``, 20:21:45) with the quest open.  Owner 2026-11-13
    「全滅クエストで作戦を終えても終わらない時は周回して探す・感知があれば感知して探す」: a round in which
    the plan answered nothing is a round that found nothing, and the patrol hunts what is known.

    The survival stage's own answers (the cure, the Healing, the haste: quest_plan_base
    ``survival_stage_answer``) care for the player and answer no hostile either.  n1-c life-235 (Quest 33,
    2026-12-11 11:20-11:45, Zombie Magic-Eater Lv47, HP full, every tracked summoner dead): the hiding
    巨大火アリ (race 548) left of the Queens' summons stood across the lava rows at (10..11,9..12) and
    (10..11,58..61), in view from the bottom corridor's ends [26,18] and [27,66] at 15-17 cells, beyond
    the shot's reach (RANGED_MAX_DISTANCE 10), never coming and never closed on (owner 2026-11-25 (b)-1).
    The always-hasted row's dose came due on those boards about once a round, each counted the round's
    contact, so no round was found empty and kill_all_patrol (the detection and the hunt of what is
    known) was never asked: the rounds were walked from 89 on, about 12,000 steps, until the floor-dwell
    stop at 11:45:46."""
    if not any(monster.hostile for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)):
        return
    if answered is None:
        engaged = enemy()
    elif policy.last_reason == HOLD_REASON:
        engaged = _walk_mark(navigator) == mark
    else:
        engaged = (policy.last_reason not in _WALK_REASONS
                   and not quest_plan_base.survival_stage_answer(policy.last_reason))
    if engaged:
        navigator.sweep_round_contact = True


def _light_key(policy, snapshot, navigator, plan) -> str | None:
    """On a ``read_light`` stand, once a round, when the room is dark."""
    here = [snapshot.player.position.y, snapshot.player.position.x]
    if (navigator.sweep_round in navigator.sweep_lit_rounds
            or not any(stop["cell"] == here and stop.get("read_light") for stop in plan["stands"])):
        return None
    key = quest_room_light.light_room_key(
        policy, snapshot, navigator, _open_terrain(navigator, snapshot), LIGHT_REASON)
    if key is not None:
        navigator.sweep_lit_rounds = navigator.sweep_lit_rounds | {navigator.sweep_round}
    return key


def _last_target_key(policy, snapshot, navigator, plan, stop) -> str | None:
    """On its stand: open the door; with the door open and nothing on the cell, it is done."""
    door = tuple(stop["door"])
    if _door_is_closed(snapshot, door):
        return quest_plan_base.plan_door(policy, snapshot, door, OPEN_REASON)
    _next_stop(navigator, plan)
    return None


def _tracked_living(policy, snapshot, navigator, plan) -> bool:
    split = quest_alignment_split.split_of(plan)
    return bool(split) and any(quest_alignment_split.living(policy, snapshot, navigator, plan, race) > 0
                               for race in split["tracked_races"])


def _light_due(policy, snapshot, navigator, plan, stop) -> bool:
    """A ``read_light`` stop whose room is dark and not lit this round (quest_room_light's own
    reading: a floor cell drawn lit, or the room read and not yet seen lit)."""
    if not stop.get("read_light") or navigator.sweep_round in navigator.sweep_lit_rounds:
        return False
    terrain = _open_terrain(navigator, snapshot)
    room = quest_room_light.room_of(terrain, tuple(stop["cell"]))
    if room in navigator.sweep_light_read:
        return False
    return not any(quest_room_light.drawn_lit(snapshot, cell) for cell in room if terrain.get(cell) == "floor")


def _wait_choice(policy, snapshot, navigator, plan, stop):
    """Where this stop's ``meet_turns`` are waited (quest_wait_placement): kept while monsters still
    come there, else chosen again; None when nothing comes to any cell around the stop."""
    left_alone = _left_alone_races(navigator, plan)
    held = navigator.wait_goal
    if held is not None and held[:2] == (navigator.sweep_stage, navigator.sweep_round):
        choice = held[2]
        if choice is not None and quest_wait_placement.still_comes(
                policy, snapshot, navigator, plan, choice, left_alone):
            return choice
    choice = quest_wait_placement.choose(policy, snapshot, navigator, plan, tuple(stop["cell"]), left_alone)
    navigator.wait_goal = (navigator.sweep_stage, navigator.sweep_round, choice)
    return choice


def _skipped(policy, snapshot, navigator, plan, stop) -> bool:
    """Owner 2026-11-19 「地形と敵の位置、敵のアルゴリズムを確認して有効な場所で待つ」: a stop held only to
    wait (``meet_turns``) where nothing will come, and a stop walked only to light (``read_light``,
    no ``meet_turns``) whose room needs no light, are passed.  A door, a last target and a plain
    visit are walked as before."""
    if "door" in stop or "race" in stop:
        return False
    if int(stop.get("meet_turns", 0)) > 0:
        return (not _light_due(policy, snapshot, navigator, plan, stop)
                and _wait_choice(policy, snapshot, navigator, plan, stop) is None)
    return bool(stop.get("read_light")) and not _light_due(policy, snapshot, navigator, plan, stop)


def _hold_key(policy, snapshot, navigator, plan, stop) -> str | None:
    """On the stop: walk to its waiting cell and hold there while monsters come; a wait run out
    with nothing come is spent (quest_wait_placement.spend); None passes to the next stop."""
    meet = int(stop.get("meet_turns", 0))
    left_alone = _left_alone_races(navigator, plan)
    if navigator.sweep_meet_turns >= meet:
        held = navigator.wait_goal
        if meet and held is not None and held[2] is not None:
            quest_wait_placement.spend(policy, snapshot, navigator, plan, held[2], left_alone)
        return None
    choice = _wait_choice(policy, snapshot, navigator, plan, stop)
    if choice is None:
        return None  # nothing comes now: the wait ends early
    if _cell(snapshot.player.position) != choice.cell:
        return _step(policy, snapshot, _path(policy, navigator, plan, snapshot, {Position(*choice.cell)}), WALK_REASON)
    navigator.sweep_meet_turns += 1
    policy.last_reason = HOLD_REASON
    return WAIT_KEY


def _idle(policy, snapshot, navigator, plan) -> tuple:
    """What a pass with nothing to do is read against: the kills and the spent waits so far, and the
    races left asleep out of reach (quest_alignment_split ``dormant_races``): one of them shown awake
    acts, and the stops wait for it again (supervisor 2026-12-03, n1-b life-424).  With none dormant
    the pair alone, as a plan record written before them holds it."""
    idle = (tuple(sorted(navigator.split_kills.items())), navigator.wait_spent)
    dormant = tuple(sorted(quest_alignment_split.dormant_races(policy, snapshot, navigator, plan)))
    return (*idle, dormant) if dormant else idle


def _nothing_comes(policy, snapshot, navigator, plan) -> bool:
    """A full pass of the stops found none to walk or hold (every one waits for its phase or has
    nothing that will come, ``_skipped``), and no kill or spent wait since, nor a sleeper the sweep
    held for shown awake (quest_sweep_end ``woken``: it may come to a stop now, read once): the stops
    have nothing more to do until something changes."""
    if navigator.wait_idle is None or navigator.wait_idle != _idle(policy, snapshot, navigator, plan):
        return False
    if quest_sweep_end.woken(snapshot, navigator):
        navigator.wait_idle = None   # the next full pass reads the stops again
        return False
    return True


def _walk_over(policy, snapshot, navigator, plan) -> bool:
    """The last round answered no hostile, or the rounds' bound is walked, or a pass of the stops
    found nothing to do (``_nothing_comes``), and no tracked summoner lives (the split refuses no
    cell): the plan's walk is over and the patrol's is next.  With a tracked summoner alive the same
    verdict hunts it (``_hunt_key``).

    The bound counts too: n1-a life-537 (Quest 33) was stopped by name at 20:21:45 on its 100th
    round, and the process resumed at 22:48:21 with the fix of the round's contact restored the
    plan record of the stop (quest_plan_record: round 100, the last round not found empty, as the
    old count had left it) and stopped by name again on its first decision.  With the summoners
    dead, a plan whose rounds are spent and whose quest is open has ended unwon (owner 2026-11-13
    「全滅クエストで作戦を終えても終わらない時は周回して探す・感知があれば感知して探す」)."""
    return ((navigator.sweep_found_nothing or navigator.sweep_round >= int(plan["max_rounds"])
             or _nothing_comes(policy, snapshot, navigator, plan))
            and not _tracked_living(policy, snapshot, navigator, plan))


def _hunted_races(policy, snapshot, navigator, plan) -> frozenset:
    """The tracked races the hunt goes after: alive, not left alone, and not the lure phase's own
    (``lure_approach``'s lured and approached races are drawn out and closed on by
    quest_lure_approach, owner 2026-11-19 「ガチャピンを先に女王アリの範囲外まで誘導して処理」)."""
    split = quest_alignment_split.split_of(plan)
    if not split:
        return frozenset()
    lure = quest_lure_approach.config(plan) or {}
    held = {*lure.get("lure_races", ()), *lure.get("approach_races", ()), *_left_alone_races(navigator, plan)}
    return frozenset(race for race in split["tracked_races"] if race not in held
                     and quest_alignment_split.living(policy, snapshot, navigator, plan, race) > 0)


def _hunt_targets(policy, snapshot, navigator, plan, races) -> dict[int, tuple[int, int]]:
    """index -> cell of the hunted races' members: on the board, else where a board last showed them
    (quest_detect_remaining's ``remain_seen``, kept at any age: a member asleep in its room stays).
    A kept cell in the player's light and line with nothing on it is forgotten: the member has moved
    or died, and the detection looks for it again (quest_detect_remaining ``missing``)."""
    shown = {monster.index: _cell(monster.position)
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile and monster.race_id in races}
    here = _cell(snapshot.player.position)
    gone = {index for index, (race, cell, _turn) in navigator.remain_seen.items()
            if index not in shown and not snapshot.player.blind
            and _in_light_and_line(navigator, snapshot, here, cell)}
    if gone:
        navigator.remain_seen = {index: entry for index, entry in navigator.remain_seen.items()
                                 if index not in gone}
    kept = {index: cell for index, (race, cell, _turn) in navigator.remain_seen.items()
            if race in races and index not in shown}
    return {**kept, **shown}


def _hunt_key(policy, snapshot, navigator, plan, blocked=()) -> str | None:
    """The stops have nothing to do (``_nothing_comes``) and a tracked summoner lives: the walk to
    the nearest known member of a hunted race (``_hunted_races``), beside it, by the plan's own walk
    (no cell where both sides act, the fewest cells in a caster's line).  In view, the plan's fight
    shoots it (``_fight``); beside, the blow.

    n1-b life-419 (Quest 33, 2026-11-26 08:07-08:09, Zombie Magic-Eater Lv41): the Its and the Dagons
    were killed and two of the three Bokrugs (sweep-kills); the third (race 489, vision 20, asleep)
    stayed in the west room at [20,7], where the detection of 08:08 showed it.  No stand of 段1 had
    anything coming, 段2's lure waits for every Bokrug dead (``lure_approach.after_races_dead``) and
    段3's stands for the Queens: the pass stopped by name on [15,39], quest:blocked:sweep-nothing-comes.
    Owner 2026-11-13 「全滅クエストで作戦を終えても終わらない時は周回して探す・感知があれば感知して探す」:
    the plan whose stops have ended goes to what its detection found, on the plan's walk; the patrol
    (kill_all_patrol) is the same verdict once no tracked summoner lives (``_walk_over``)."""
    races = _hunted_races(policy, snapshot, navigator, plan)
    if not races:
        return None
    here = _cell(snapshot.player.position)
    targets = _hunt_targets(policy, snapshot, navigator, plan, races)
    ground = _terrain_of(navigator, snapshot, water=False)
    taken = {_cell(cell) for cell in blocked}
    for _index, cell in sorted(targets.items(), key=lambda item: quest_exposure.game_distance(here, item[1])):
        beside = {Position(cell[0] + dy, cell[1] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                  if (dy or dx) and ground.get((cell[0] + dy, cell[1] + dx)) in quest_exposure.STAND_KINDS
                  and (cell[0] + dy, cell[1] + dx) not in taken}
        if here in {_cell(spot) for spot in beside}:
            continue  # beside it already: the fight's rungs answer what the board shows
        stepped = _step(policy, snapshot, _path(policy, navigator, plan, snapshot, beside, blocked), HUNT_REASON)
        if stepped is not None:
            return stepped
    return None


def _advance(policy, snapshot, navigator, plan, blocked=()) -> str | None:
    """The next step of the walk; at a stop, what that stop asks, then the next."""
    here = snapshot.player.position
    # Owner 2026-11-13 「全滅クエストで作戦を終えても終わらない時は周回して探す・感知があれば感知して探す」
    # and 2026-11-20 「残りの敵を探す時は感知を使うこと」: a round of the stops answered no hostile, the quest
    # is open and no tracked summoner lives (the split no longer refuses a cell): the plan's walk is
    # over and kill_all_patrol detects, hunts what it shows and patrols (its own rounds); with those
    # spent the quest is given up (quest_sweep_end).  Asked here: a None from this plan would fall to the
    # fixed quest's hold.
    if _walk_over(policy, snapshot, navigator, plan):
        return _walk_end_key(policy, snapshot)
    # QUEST_33 (owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」): the sides mixed, the assault
    # on the side to kill where it is known (quest_mixed_assault).
    mixed = quest_mixed_assault.active(policy, snapshot, navigator, plan)
    if mixed and (assault := quest_mixed_assault.key(
            policy, snapshot, navigator, plan,
            _Board(policy, snapshot, policy.approved_quest_strategy(navigator.quest_id), navigator, plan),
            quiet=True)) is not None:
        return assault
    # Owner 2026-11-20 「残りの敵を探す時は感知を使うこと」: a tracked race's members not known, the
    # detection before the plan chooses where to wait or where to go (quest_detect_remaining).
    if (detected := quest_detect_remaining.key(policy, snapshot, navigator, plan)) is not None:
        return detected
    # The stops have nothing to do and a tracked summoner lives: to what the detection found (owner
    # 2026-11-13 「全滅クエストで作戦を終えても終わらない時は周回して探す・感知があれば感知して探す」), ahead of the
    # walk to the next cast's cell, which would draw the player back from it each step.
    if (_nothing_comes(policy, snapshot, navigator, plan)
            and (hunted := _hunt_key(policy, snapshot, navigator, plan, blocked)) is not None):
        return hunted
    if (walked := quest_detect_remaining.walk_key(policy, snapshot, navigator, plan)) is not None:
        return walked
    # QUEST_33 段2 (owner 2026-11-19 「ガチャピンを先に女王アリの範囲外まで誘導して処理。終わったら森側から
    # なるべく射線を通さないように女王アリに近づいて処理。」): the lure, then the approach, ahead of the stops
    # and of the walk out of the cells where both sides act (the lure starts on one, 「射線の外なら許す」).
    if (phase := quest_lure_approach.key(policy, snapshot, navigator, plan,
                                         _Board(policy, snapshot, policy.approved_quest_strategy(
                                             navigator.quest_id), navigator, plan))) is not None:
        return phase
    # Standing where both sides' summoners act (a teleport's landing): out of it first, by the
    # shortest way out, over the cells where both act if they are all round him (n1-c life-221,
    # Quest 33, 2026-11-23 12:59:54: landed on [7,72] inside such a pocket, every walk refused its
    # cells and the sweep stopped by name, quest:blocked:sweep-nothing-comes).
    # Mixed, both sides act everywhere about them: no walk out (quest_mixed_assault).
    if not mixed and (out := quest_alignment_split.leave_goals(policy, snapshot, navigator, plan)):
        stepped = _step(policy, snapshot, _path(policy, navigator, plan, snapshot, out, blocked, split=False),
                        WALK_REASON)
        if stepped is not None:
            return stepped
    if (sought := _to_last_seen(policy, snapshot, navigator, plan, blocked)) is not None:
        return sought
    refused = quest_alignment_split.refused_cells(policy, snapshot, navigator, plan)

    def waits(stop) -> bool:
        """Both sides would act on its cell, or its phase's races are not dead yet."""
        return (_cell(Position(*stop.get("stand", stop.get("cell")))) in refused
                or quest_alignment_split.stop_waits(policy, snapshot, navigator, plan, stop))

    if quest_alignment_split.split_of(plan) is not None and all(waits(stop) for stop in _stops(plan)):
        # Every stop waits: no round is spent, and the wait is named.
        policy.last_reason = SPLIT_BLOCKED_REASON
        return WAIT_KEY
    if _nothing_comes(policy, snapshot, navigator, plan):
        # A full pass found no stop to walk or hold (below), no kill, spent wait or waking since, and
        # no known member to hunt nor detection to make (above): the sleepers the hunt may not walk up
        # to are woken from where the plan's walk reaches, else the quest is given up (quest_sweep_end;
        # n1-b life-424, 2026-12-01: three Dagons asleep in a room inside the Queens' vision).
        return quest_sweep_end.key(policy, snapshot, navigator, plan, blocked)
    navigator.wait_idle = None
    passed = 0
    for _ in range(2 * len(_stops(plan)) + 1):
        if _walk_over(policy, snapshot, navigator, plan):
            # The round that ended on this board answered nothing: the patrol now, before the
            # rounds' bound (n1-a life-537: its 100th round ended so and stopped by name).
            return _advance(policy, snapshot, navigator, plan, blocked)
        if navigator.sweep_round >= int(plan["max_rounds"]):
            # The rounds' bound walked with the quest open: given up (quest_sweep_end).
            return quest_sweep_end.give_up_key(policy, snapshot)
        if passed >= len(_stops(plan)):
            # Every stop waits for its phase or is passed for nothing to do there (_skipped): the
            # stops have no next step (``_nothing_comes``).  The patrol with no tracked summoner
            # alive, else the hunt of what is known, else the wake or the give-up (above).
            navigator.wait_idle = _idle(policy, snapshot, navigator, plan)
            return _advance(policy, snapshot, navigator, plan, blocked)
        stop = _stops(plan)[navigator.sweep_stage]
        goal = Position(*stop.get("stand", stop.get("cell")))
        if waits(stop) or _skipped(policy, snapshot, navigator, plan, stop):
            # This stop waits for a later round (one side dead), or nothing is there to do.
            _next_stop(navigator, plan)
            passed += 1
            continue
        passed = 0
        light = _light_due(policy, snapshot, navigator, plan, stop)
        if not light and "door" not in stop and int(stop.get("meet_turns", 0)) > 0:
            # No light to read first: straight to where the wait is held.
            held = _hold_key(policy, snapshot, navigator, plan, stop)
            if held is not None:
                return held
            _next_stop(navigator, plan)
            continue
        if here != goal:
            stepped = _step(policy, snapshot, _path(policy, navigator, plan, snapshot, {goal}, blocked), WALK_REASON)
            if stepped is not None or not _refused_cells(policy, snapshot, navigator):
                return stepped
            # Only over a refused cell: this stop waits for the next round.
            _next_stop(navigator, plan)
            continue
        if (lit := _light_key(policy, snapshot, navigator, plan)) is not None:
            return lit
        if light:
            # No light could be read here: this round's light is done all the same.
            navigator.sweep_lit_rounds = navigator.sweep_lit_rounds | {navigator.sweep_round}
        if "door" in stop:
            opened = _last_target_key(policy, snapshot, navigator, plan, stop)
            if opened is not None:
                return opened
            continue
        if int(stop.get("meet_turns", 0)) > 0:
            held = _hold_key(policy, snapshot, navigator, plan, stop)
            if held is not None:
                return held
        _next_stop(navigator, plan)
    return None


def _walk_end_key(policy, snapshot) -> str | None:
    """The plan's walk is over: the KILL_ALL patrol (its detection, hunt and rounds), and with its
    rounds spent (or no patrol applying) the quest given up (quest_sweep_end, owner 2026-11-17
    「固定クエストの失敗処理（諦めて帰還）はそんなに手厚くしなくていい」)."""
    from hengbot import kill_all_patrol  # it reads the navigator, which imports this module

    patrolled = kill_all_patrol.key(policy, snapshot)
    if patrolled is not None and policy.last_reason != kill_all_patrol.STOP_REASON:
        return patrolled
    return quest_sweep_end.give_up_key(policy, snapshot)


def walk_key(policy, snapshot) -> str | None:
    """A quiet board on such a floor, through the navigator: walk on.

    A None (``_advance`` gave no step) leaves the board to the general plan's other answers (its fire,
    its blow); when none takes it, the general plan reaches its hold and asks ``no_walk_key``: the plan's
    walk is over for this visit (``sweep_walk_ended``) and its own end answers from then on
    (``_walk_end_key``), as the floor is this plan's (quest_hold_owner).  That hold once answered with
    the general plan's retake of QUEST_33's ``hold_position`` and its wait there, which nothing on the
    floor ends.  n1-b life-460 (Golem Magic-Eater Lv46, HP 926/926,
    Quest 33, 2026-12-18 10:19:43): after the summons' fight and nine boards of sweep-walk the stops
    gave none, ``quest-strategy:retake-hold`` walked 46 steps back to the entry stair [13,39] and
    ``quest-strategy:hold`` waited there 2,000 boards with nothing in view, until the navigator's hold
    budget named it ``quest:blocked:hold`` (10:26:01) and the watcher stopped the bot.  The end is
    latched, not read again each board, so a cell the walk cannot leave and a cell the patrol steps to
    do not alternate: the patrol's rounds are bounded (kill_all_patrol ``ROUNDS``), then the leave."""
    plan = _plan(policy, snapshot)
    if plan is None:
        return None
    if quest_give_up.given_up(policy, snapshot):
        # The floor given up (quest_sweep_end): the leave, not the plan's walk.
        return quest_sweep_end.give_up_key(policy, snapshot)
    navigator = _navigator(policy, snapshot, snapshot.floor_key[2])
    quest_alignment_split.observe(policy, snapshot, navigator, plan)
    quest_detect_remaining.observe(policy, snapshot, navigator, plan)
    quest_mixed_assault.observe(policy, snapshot, navigator, plan)
    _note_gone(policy, snapshot, navigator, plan)
    if navigator.sweep_walk_ended:
        return _walk_end_key(policy, snapshot)
    mark = _walk_mark(navigator)
    walked = _advance(policy, snapshot, navigator, plan)
    _note_contact(policy, snapshot, navigator, walked, enemy=lambda: False, mark=mark)
    return walked


def no_walk_key(policy, snapshot) -> str | None:
    """The general plan reached its hold on this floor: the stops gave no step (``walk_key`` None) and
    no other answer of the general plan took the board.  The plan's walk is over for the visit
    (``sweep_walk_ended``, latched) and its own end answers (``_walk_end_key``), not the hold."""
    navigator = _navigator(policy, snapshot, snapshot.floor_key[2])
    navigator.sweep_walk_ended = True
    return _walk_end_key(policy, snapshot)


def owns_floor(policy, snapshot) -> bool:
    """This floor's plan is a room sweep: its walk and its end own movement (quest_hold_owner)."""
    return _plan(policy, snapshot) is not None


# -- the attacker no one sees ----------------------------------------------------------


def _unseen_attacker_cells(policy, snapshot, navigator) -> set[tuple[int, int]]:
    """Where it can stand: ahead of the last step, with a line to the player, out of his light."""
    here = _cell(snapshot.player.position)
    behind = policy._recent_reverse_direction(snapshot.player.position)
    if behind is None:
        return set()
    return {cell for cell, kind in _open_terrain(navigator, snapshot).items()
            if kind in quest_exposure.PROJECTING_KINDS
            and (cell[0] - here[0]) * behind[0] + (cell[1] - here[1]) * behind[1] < 0
            and not _in_light_and_line(navigator, snapshot, here, cell)
            and not quest_room_light.drawn_lit(snapshot, cell)
            and quest_exposure.game_distance(here, cell) <= UNSEEN_ATTACK_SIGHT
            and quest_exposure.projectable(_open_terrain(navigator, snapshot), cell, here)}


def _cover_step(snapshot, navigator, plan, cells, board) -> Position | None:
    """A free neighbour no cell of ``cells`` has a line to, where it may be held."""
    here = snapshot.player.position
    terrain = _open_terrain(navigator, snapshot)
    walkable = _terrain_of(navigator, snapshot, water=False)
    lines = _lines(navigator, plan, snapshot).pull
    around = (Position(here.y + dy, here.x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    for step in around:
        spot = _cell(step)
        if (walkable.get(spot) in quest_exposure.STAND_KINDS and not _door_is_closed_on_map(navigator, snapshot, spot)
                and step not in board.occupied and spot not in lines
                and not any(quest_exposure.projectable(terrain, cell, spot) for cell in cells)):
            return step
    return None


def _unseen_answer(policy, snapshot, navigator, plan, board) -> str | None:
    """Cover in one step, else closer; None when the direction is unknown."""
    cells = _unseen_attacker_cells(policy, snapshot, navigator)
    if not cells:
        return None
    here = _cell(snapshot.player.position)
    if here not in navigator.sweep_cover_taken:
        step = _cover_step(snapshot, navigator, plan, cells, board)
        if step is not None:
            navigator.sweep_cover_taken = navigator.sweep_cover_taken | {here}
            navigator.sweep_ambush = _cell(step)
            navigator.sweep_ambush_turns = 0
            policy._unseen_hit_pending_floor = None  # answered, as the shared retreat consumes it
            return quest_plan_base.plan_walk(policy, snapshot, step, COVER_REASON, reach=step)
    goals = {Position(*cell) for cell in cells}
    return _step(policy, snapshot, _path(policy, navigator, plan, snapshot, goals, board.occupied), CLOSE_REASON)


def _note_ambush(policy, snapshot, navigator, plan, board) -> None:
    """Every board: what ends the hold on the cover (module docstring)."""
    if navigator.sweep_ambush is None:
        return
    hit_now = policy._unseen_attack_evidence is not None or policy._unexplained_damage_streak >= 2
    if (navigator.sweep_ambush != _cell(snapshot.player.position) or board.in_view or hit_now
            or _in_line(navigator, plan, snapshot)
            or navigator.sweep_ambush_turns >= int(plan["enemy_wait_turns"])):
        navigator.sweep_ambush = None


def _ambush_key(policy, snapshot, navigator) -> str | None:
    """On the cover with nothing to answer: wait for what is expected."""
    if navigator.sweep_ambush is None or snapshot.player.blind or snapshot.player.confused:
        return None
    navigator.sweep_ambush_turns += 1
    policy.last_reason = HOLD_REASON
    return WAIT_KEY


def _unseen_key(policy, snapshot, navigator, plan, board) -> str | None:
    """The plan's own answer, or its walk; the shared rungs keep a blow and blindness."""
    if (plan.get("unseen_attacker") != "cover_or_close" or snapshot.player.blind
            or unseen_strike.hit_in_melee(policy, snapshot)):
        return None
    return (_unseen_answer(policy, snapshot, navigator, plan, board)
            or _advance(policy, snapshot, navigator, plan, board.occupied))


# -- the fight -----------------------------------------------------------------------


def _fight(policy, snapshot, profile, navigator, plan, board) -> str | None:
    """Beside the player, the blow; else a shot in the plan's order; else wait for what
    comes; else on, by way of what stands immobile in view and has no shot."""
    if board.beside:
        struck = summon_response.named_casters_first(policy, board.beside)[:1]
        answer = combat_answer.adjacent_attack(policy, snapshot, struck, MELEE_REASON)
        if answer is not None and answer.key is not None:
            return answer.key
    # A monster known by telepathy that fires at the player from out of view is shot as one in view
    # (target-preparation.cpp target_able: ``ml`` and projectable; quest_plan_base ``Board.firing``).
    # A summoner asleep that the shot would wake into contact is not shot (quest_alignment_split
    # ``wakes_into_contact``, supervisor 2026-12-03): asleep it does not act.
    for target in (*board.in_view, *board.firing):
        if target in board.beside or quest_alignment_split.wakes_into_contact(policy, snapshot, navigator, plan, target):
            continue
        if (shot := _shot(policy, snapshot, target)) is not None:
            navigator.sweep_enemy_turns = 0
            return shot
    # Supervisor 2026-12-03 (n1-a life-546): a breeder of a kill-all floor is closed on before any wait.
    if (hunting := quest_summon_answer.breeder_hunt_key(policy, snapshot, navigator, plan, board)) is not None:
        navigator.sweep_enemy_turns = 0
        return hunting
    # Owner 2026-11-19 「有効な場所で待つ」: only for what will come here (quest_wait_placement).
    coming = [monster for monster in board.mobile
              if quest_wait_placement.comes_here(policy, snapshot, navigator, plan, monster)]
    if (coming and not _in_line(navigator, plan, snapshot)
            and navigator.sweep_enemy_turns < int(plan["enemy_wait_turns"])):
        navigator.sweep_enemy_turns += 1
        policy.last_reason = HOLD_REASON
        return WAIT_KEY
    # What fires at the player from out of view and no shot above reached (it stays and casts,
    # quest_wait_placement): closed on to be shot, or left (owner 2026-11-19 「有効な場所で待つ」).
    if board.firing and (answered := quest_summon_answer.fire_answer_key(
            policy, snapshot, navigator, plan, board, board.firing)) is not None:
        return answered
    if not board.in_view and (unseen := _unseen_key(policy, snapshot, navigator, plan, board)) is not None:
        return unseen
    if not board.in_view and not board.left_alone:
        return None  # hit by the unseen: unseen_strike and the shared ladders answer it
    occupied = board.occupied
    # The one gate on the walks that close on a monster to melee it (quest_summon_answer.melee_approach);
    # a Magic-Eater it sends to rest first rests out of the lines (owner 2026-11-25 (b)-2).
    still = None
    for monster in board.in_view:
        verdict = quest_summon_answer.melee_approach(policy, snapshot, monster, site=quest_summon_answer.SWEEP_SITE)
        if verdict == quest_summon_answer.REST_FIRST and (rested := quest_summon_answer.recharge_rest_key(
                policy, snapshot, navigator, plan, board, {monster.race_id})) is not None:
            return rested
        if verdict == quest_summon_answer.MELEE:
            still = monster
            break
    if still is not None:
        around = {Position(still.position.y + dy, still.position.x + dx)
                  for dy in (-1, 0, 1) for dx in (-1, 0, 1)} - occupied
        approached = _step(policy, snapshot, _path(policy, navigator, plan, snapshot, around, occupied), APPROACH_REASON)
        if approached is not None:
            return approached
    return _advance(policy, snapshot, navigator, plan, occupied)


# -- survival ------------------------------------------------------------------------


def _leave_by_exit(policy, snapshot, navigator, plan, board) -> str | None:
    """Life-threatened with the Healing used up and the stair a few steps off."""
    if (not plan.get("exit_when_out_of_healing")
            or snapshot.player.hp_ratio > PANIC_HP_RATIO
            or _healing_potion(policy, snapshot) is not None):
        return None
    goal = Position(*navigator.battlefield.exit)
    if snapshot.player.position == goal:
        policy.last_reason = EXIT_REASON
        return UP_STAIRS_KEY
    path = _path(policy, navigator, plan, snapshot, {goal}, board.occupied, split=False)
    if len(path) - 1 > ITEM_DESTROYING_BREEDER_STAIR_DISTANCE:
        return None
    return _step(policy, snapshot, path, EXIT_WALK_REASON)


def _unseen_light(policy, snapshot, navigator, plan, board) -> str | None:
    return quest_room_light.unseen_light_key(
        policy, snapshot, navigator, plan, _open_terrain(navigator, snapshot), board.hit_by_unseen)


def _noting_contact(decide):
    """``key`` with the round's contact noted from its answer (``_note_contact``): with none, the
    board's enemy is left to the shared ladders, which fight it."""

    @functools.wraps(decide)
    def noted(policy, snapshot):
        plan = _plan(policy, snapshot)
        if plan is None:
            return decide(policy, snapshot)
        navigator = _navigator(policy, snapshot, snapshot.floor_key[2])
        mark = _walk_mark(navigator)
        answered = decide(policy, snapshot)
        _note_contact(policy, snapshot, navigator, answered, mark=mark, enemy=lambda: _Board(
            policy, snapshot, policy.approved_quest_strategy(navigator.quest_id), navigator, plan).enemy)
        return answered

    return noted


@_noting_contact
def key(policy, snapshot) -> str | None:
    """The board with an enemy about, or to recover on; None leaves it shared."""
    plan = _plan(policy, snapshot)
    if plan is None or quest_plan_base.steps_aside_for_food(policy, snapshot):
        return None
    quest_id = snapshot.floor_key[2]
    if quest_supply_leave.counting_down(policy, snapshot):
        # The floor given up for its spent supplies: no walk, sweep or assault while Recall counts down.
        return quest_supply_leave.countdown_key(
            policy, snapshot, policy.approved_quest_strategy(quest_id), _navigator(policy, snapshot, quest_id),
            [monster for monster in snapshot.visible_monsters if monster.hostile and not monster.asleep])
    if once_quest_recall._deliberate_leave(policy, snapshot):
        return None
    profile = policy.approved_quest_strategy(quest_id)
    navigator = _navigator(policy, snapshot, quest_id)
    quest_alignment_split.observe(policy, snapshot, navigator, plan)
    quest_detect_remaining.observe(policy, snapshot, navigator, plan)
    quest_mixed_assault.observe(policy, snapshot, navigator, plan)
    _note_gone(policy, snapshot, navigator, plan)
    _note_last_seen(snapshot, navigator, plan)
    quest_room_light.note_floor_potion(policy, snapshot, navigator, plan)
    board = _Board(policy, snapshot, profile, navigator, plan)
    _note_ambush(policy, snapshot, navigator, plan, board)
    quest_summon_answer.observe(policy, snapshot, navigator, plan)
    if not board.enemy:
        navigator.sweep_enemy_turns = 0
        return (
            # The Healing and the teleports spent: Recall read while a reserve is left (quest_supply_leave).
            quest_supply_leave.leave_key(policy, snapshot)
            or quest_room_light.floor_potion_key(policy, snapshot, navigator, plan, quiet=True)
            or _unseen_light(policy, snapshot, navigator, plan, board)
            # QUEST_33 (owner 2026-11-19): the sides have begun summoning at each other.
            or quest_alignment_split.abort_key(policy, snapshot, plan)
            or summon_response.key(policy, snapshot)
            or resist_potion.key(policy, snapshot)
            # The shared survival stage of a quiet board: the drained abilities' restore.
            or quest_plan_base.survival_stage(policy, snapshot, profile, board)
            or quest_plan_base.floor_restore_key(policy, snapshot)
            or _out_of_line(policy, snapshot, navigator, plan)
            # QUEST_33 (owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」): the sides mixed, the
            # assault (the rest first below the plan's ratio).
            or quest_mixed_assault.key(policy, snapshot, navigator, plan, board, quiet=True)
            # QUEST_33 (owner 2026-11-19 「安全になったら休息してから…少しずつ釣りだして数を減らす」):
            # after a disengage, the rest and the lure in the plan's walk's place.
            # Supervisor 2026-12-03 (n1-a life-546): a sensed breeder of a kill-all floor before the
            # steps' holds, the rest and the stands' waits.
            or quest_summon_answer.breeder_hunt_key(policy, snapshot, navigator, plan, board)
            or quest_summon_answer.after_key(policy, snapshot, navigator, plan, board)
            or quest_plan_base._rest(policy, snapshot, plan, board)
            or _ambush_key(policy, snapshot, navigator)
            # The shared ladders below would fight what is seen: the walk answers it here.
            or (_advance(policy, snapshot, navigator, plan, board.occupied) if board.left_alone else None)
        )
    return (
        # No Healing left on an 即死 board: Recall read in the teleport's place (quest_supply_leave).
        quest_supply_leave.instant_death_leave_key(policy, snapshot)
        # QUEST_33 (owner 2026-11-19): a summon received is answered first -- teleport on 即死,
        # else the killing action, else disengage.
        or quest_summon_answer.key(policy, snapshot, navigator, plan, board)
        # Owner 2026-11-07 「作戦が先・即死だけ例外」: only the 1-turn 即死 pre-empts the plan.
        or threat_tiers.instant_death_key(policy, snapshot, lambda: quest_plan_base._below_line(
            policy, snapshot, profile, navigator, line=False))
        # The Healing and the teleports spent: Recall read while a reserve is left (quest_supply_leave).
        or quest_supply_leave.leave_key(policy, snapshot)
        or quest_plan_base._cure(policy, snapshot)
        or _leave_by_exit(policy, snapshot, navigator, plan, board)
        or quest_plan_base._give_up(policy, snapshot, profile)
        # Below the line with no potion to lift it and nothing acting on the player: rest, not teleport.
        or quest_plan_base.quiet_rest_key(policy, snapshot, profile, plan, board)
        or quest_plan_base._below_line(policy, snapshot, profile, navigator)
        # The shared survival stage: the cure (asked above already), the Healing, the haste.
        or quest_plan_base.survival_stage(policy, snapshot, profile, board)
        # QUEST_33 (owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」): the sides mixed and summoning
        # at each other, the EVIL side killed by force under the survival rungs (quest_mixed_assault).
        or quest_mixed_assault.key(policy, snapshot, navigator, plan, board)
        # QUEST_33 (owner 2026-11-19 「予測被害が小さいうちは召還主の撃破を優先する」): the summoner gone
        # after on the boards after its summon, under the survival rungs.
        or quest_summon_answer.chase_key(policy, snapshot, navigator, plan, board)
        or quest_room_light.floor_potion_key(policy, snapshot, navigator, plan, quiet=False)
        # Before the unseen rule and the summons: the light may show them their caster.
        or _unseen_light(policy, snapshot, navigator, plan, board)
        # QUEST_33 (owner 2026-11-19): the sides have begun summoning at each other.
        or quest_alignment_split.abort_key(policy, snapshot, plan)
        # QUEST_33 (owner 2026-11-19): the walk out of the summoner's lines, under the survival rungs.
        or quest_summon_answer.walk_key(policy, snapshot, navigator, plan, board)
        # Owner 2026-11-04: the answer to the summons, ahead of the plan's own order.
        or summon_response.key(policy, snapshot)
        or resist_potion.key(policy, snapshot)
        or _light_key(policy, snapshot, navigator, plan)
        # QUEST_33 (owner 2026-11-19 「召還持ちを優先して周辺のモンスターを倒す」): after a disengage,
        # what acts on the player, summoners first, then the rest and the lure.
        or quest_summon_answer.after_key(policy, snapshot, navigator, plan, board)
        # QUEST_33 段2 (owner 2026-11-19): a Gachapin seen in the Queens' range, the step back first.
        or quest_lure_approach.key(policy, snapshot, navigator, plan, board)
        or _fight(policy, snapshot, profile, navigator, plan, board)
    )
