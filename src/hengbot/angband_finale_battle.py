"""The Magic-Eater's battle on Angband 99F (Oberon) and 100F (the Serpent of Chaos).

Owner 2026-11-20 (verbatim, the directive this module carries out line by line):
「降りたらフロアを破壊しながら一巡し、対象以外のモンスターを極力減らす。この作業時のみ対象を巻き込んでも良い。
加速し耐性の薬を飲み、なるべく距離をとって相対するように岩石溶解を使って射線を通す。可能なら相手の移動後に射線が
通るようにして、先手を取ること。
コストを払った後にHPが800ポイント残ることを確認して強力発動ロケットで攻撃する。
攻撃を受けてHPが400を下回った時は*体力回復*の薬で回復する。
召喚または攻撃を受けてHPが800を下回ったとき、または対象が距離2より近づいたときテレポートの巻物で離脱する。
対象が破壊範囲内にいないとき、対象以外のあらゆるモンスターを破壊で排除する。必要なら強力発動で範囲を広げる。
破壊を使用した後は周辺感知で地形把握する。
テレポートによる離脱後、安全が確保できたらHPや取り込み魔法道具回数を必要に応じて回復。
回復できたら最後に対象をみた座標に向かって移動。場所を把握できたら岩石溶解を使うところから繰り返し。
帰還による離脱は成功時と魔力復活の薬を予定の倍以上使ったときのみ。」

The game (C:/hengband/src):
* *Destruction* (spell-kind/spells-floor.cpp destroy_area) deletes every monster in its circle but
  a QUESTOR, which is healed to full and teleported away; Oberon and the Serpent are the floors'
  QUESTORs.  Hence the sweep may take the target in (it is unhurt then) and the battle's
  *Destruction* waits for the target to be outside the circle.  The staff's radius is
  13 + randint0(5), the Powerful Activation's 18 + randint0(5) (cmd-item/cmd-usestaff.cpp:282):
  destruction_use.GUARANTEED_RADIUS / WORST_RADIUS and ``POWERED_SURE`` / ``POWERED_WORST`` here.
* The Rocket (cmd-item/cmd-zapwand.cpp:56-57, :301-303) through Powerful Activation: a radius-3
  ball of 250 + 2 x level x 3 (me_device_attacks ``powered``); Powerful Activation costs
  10 + (level - 10) / 2 hit points at worst (racial/class-racial-switcher.cpp:229-235, a
  Magic-Eater has no mana: me_powerful_activation ``cost``), paid on a failure too.
* *Healing* (quaff-effects.cpp) heals 1000; Teleportation (read-execution) moves 100 grids.

The owner's answers to the report's questions (2026-11-20, verbatim): Q1 「召喚されたら HP に
関係なく離れる」 (an attack still only below 800); Q2 「距離2以下（2マス先に来たら離れる）」; Q3
「テレポート後の回復に使う。ただし取り込んだ体力回復の方が優先度は上。」 (the Potions of Healing);
Q4 「99F・100Fでは指示の条件だけで撃つ」 (amberite_curse's gate is not asked here); Q10
「フロア全体を回る」 (the arrival sweep covers the whole floor with circles that overlap little).
And (2026-11-20, verbatim) 「ターゲットとターゲット以外が同時に射線に入っているときは召喚直後でなくとも
離脱する。」 (``crowded``).

The per-board order (``key``), the first that answers wins:
 1. the recall: on success (the floor's quest no longer TAKEN), with twice the Restore Mana
    target used (angband_finale ``restore_mana_overspent``), with the teleports down to the
    reserve kept for the recall's countdown (``teleports_out``: scrolls plus absorbed Staff of
    Teleportation charges at ``LEAVE_TELEPORT_RESERVE`` or fewer; owner 2026-11-21, the reserve
    coordinator 2026-12-17), with no Potion of Healing or *Healing* and no absorbed Healing left
    (``heals_out``, supervisor 2026-12-31),
    or hungry with nothing to eat (``starving_out``, owner 2026-11-21 「空腹で死ぬ前に帰還する
    ように修正」), or with no way to the target's last-seen cell out of a strong non-target's
    lines of fire after the wait out of them (``shut_out``, coordinator 2026-12-12), and nowhere
    else; after the escapes below, a hungry character eats
    (``_eat_key``), with every food wand drained reads a Scroll of Recharging on one and eats it
    (finale_recharge_food, owner 2026-11-26; ``starving_out`` waits for it), and a MANA race below
    full eats a food wand's charge ahead (``_bank_food_key``: a monster's UN_POWER blow drains a
    pack stack, never the stomach);
    while a leave's recall counts down (``leaving``), the board is ``_leave_key``'s after the
    *Healing*, the teleport and the eat below: no walk to the target, no stand, no attack;
 2. *Healing* below 400 HP after a hit;
 3. the Teleportation scroll (none left: the absorbed Staff of Teleportation): on a summon, below 800 HP after a hit (kept
    until the HP is back at 800, a *Healing* between included: ``Battle.hit_below``), the target within
    distance 2, or the target and another monster both in the line of fire (``crowded``) -- in the
    SPELL style the last two only where the cast does not take the board (``_storm_takes_board``,
    supervisor 2027-01-02) --; the next boards recover (``RECOVER``);
    but a summon, the HP below 800 after a hit or ``crowded`` off the 即死 board (deep_teleport
    ``instant_death_in_fire``) with the target not within distance 2 is answered by the ordinary
    *Destruction* on the others where ``_clear_key`` allows it (``_escape_destruction_key``,
    owner 2026-11-14 「当てはまらない時は破壊または近寄って破壊を試みる」), and the next boards
    recover as after the teleport;
 4. the arrival sweep (``SWEEP``): *Destruction* over the whole floor, the target allowed: cast on
    a known floor cell no circle covers yet, at least ``SWEEP_SPACING`` from every earlier circle
    while one is left (then on the gaps), walking to the nearest such cell; the map after each use
    (周辺感知) shows the floor further;
 5. the recovery after a teleport: once no awake hostile is in view, Restore Mana while the
    rocket can take a potion's refill, then the heal to the full HP (``_heal``: the absorbed
    Healing, else a Potion of Healing, for any deficit; owner 2026-11-26
    「満タンにしてから行動するべき」), never a rest (owner 2026-11-21 「99F 100Fでの休憩は
    許可していない」); then on to the last-seen cell;
 6. the battle: the ordinary *Destruction* on the other monsters while the target is shown
    nowhere (owner 2026-11-23 「テレパシーに映らなければ破壊を使って良い」「普通の *破壊* だけにする」); haste and the Resistance potion; the powered Rocket when
    a line projects and HP - cost >= 800 (the SPELL style: Mana Storm with the MP for it, down a
    line the board shows, ``_shot_key``); else the stand on one of the eight rays of the target
    (one ``STAND_SAFE_DISTANCE`` or farther first, then its row or column, then the fewest steps,
    then the farthest the Rocket reaches; drawn again when the target moves on the way, the walk
    never within its teleport distance: owner 2026-11-26 「縦または横でサーペントとラインを合わせる」),
    opened with Stone to Mud; a wall
    whose melting would open the line on the target where it stands is never melted: it is kept
    (``LAST_WALL_HOLD``) so that the target's own move opens a line and the hasted player fires
    first, then the stand is given up (owner 2026-11-21, LOCKED 「溶かした時に先手を取られて何も
    出来ず離脱している場面が問題」).

Owner 2026-11-21 (verbatim, LOCKED) 「感知で回る・作り直した階でも一巡する」: past the sweep, a target
shown nowhere with no last-seen cell kept (``lost``: the sweep's *Destruction* teleports the
QUESTOR away, n1-c life-217 2026-11-21 12:29:03) is searched for by the quest search's lap with its
detections, the absorbed ones first (quest_target_search ``finale_searching``); the floor is
regenerated by its stairs (policy ``_start_kill_quest_regeneration``) only after that lap covered
the whole floor once without showing it (``finale_swept``); a regenerated level is a new floor
(floor_visit_memory) and its arrival sweep runs again.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from hengbot import angband_finale, destruction_use, finale_style, me_capability, me_device_attacks
from hengbot.model import Position, RESTORE_POTION_SVAL_BY_STAT, TVAL_POTION, game_distance

REASON = "angband-finale"
RECALL_REASON = f"{REASON}:recall"
STAR_HEAL_REASON = f"{REASON}:star-healing"
HEAL_REASON = f"{REASON}:healing"
# The absorbed Healing's cast is owned by me_device_attacks_input (the reason ends with
# me_absorbed_substitutes.CAST_SUFFIX): a rod the list shows still charging closes its prompt with
# ESC.  n1-c life-217 (Angband 100F, 2026-11-21 14:24:00-01): the bare reason left the prompt
# unowned; the remembered rod list (shown before the last cast) read the Rod of Healing ready
# after its tenth cast, the game refused it (「その魔法はまだ充填している最中だ。」) and the bot stopped
# on the open prompt (stuck-prompt).
ABSORBED_HEAL_REASON = f"{REASON}:absorbed-healing:absorbed-power"
TELEPORT_REASON = f"{REASON}:teleport"
EAT_REASON = f"{REASON}:eat"
# The eat below full of a MANA race (``_bank_food_key``).
BANK_FOOD_REASON = f"{REASON}:eat-ahead"
# Owner 2026-11-21 (LOCKED) 「99F100Fでテレポートの巻物が尽きた時は取り込んだテレポートの杖を使用することを
# 許可する」: the absorbed Staff of Teleportation once no scroll is left; the absorbed-power suffix
# makes me_device_attacks_input own its prompt (an empty staff closes it with ESC).
TELEPORT_STAFF_REASON = f"{REASON}:teleport:absorbed-power"
SWEEP_SUFFIX = f":{REASON}-sweep"
# The *Destruction* with the target in the circle when it is shut in permanent rock
# (``_stalemate_destruction_key``) and the walk into its sure radius.
STALEMATE_SUFFIX = f":{REASON}-stalemate"
STALEMATE_WALK_REASON = f"{REASON}:stalemate-walk"
CLEAR_SUFFIX = f":{REASON}-clear"
# The ordinary *Destruction* on the others in the teleport's place (``_escape_destruction_key``).
ESCAPE_SUFFIX = f":{REASON}-instead-of-teleport"
# The same blast on the 即死 board by a *Destruction* that cannot fail (owner 2026-12-19).
SURE_SUFFIX = f":{REASON}-sure-instead-of-teleport"
# The ordinary *Destruction* at the player that opens a sealed pocket with no melt left
# (``pocket_key``).
POCKET_SUFFIX = f":{REASON}-sealed-pocket"
SWEEP_WALK_REASON = f"{REASON}:sweep-walk"
MAP_REASON = f"{REASON}:map"
HASTE_REASON = f"{REASON}:haste"
RESIST_REASON = f"{REASON}:resistance"
RESTORE_MANA_REASON = f"{REASON}:restore-mana"
# No longer emitted (owner 2026-11-21 「99F 100Fでの休憩は許可していない」, ``_recover_key``); the
# driver's loop window exempts its rest by the command (cli REST_MACRO), not by this name.
REST_REASON = f"{REASON}:rest"
RESTORE_STATS_REASON = f"{REASON}:restore-stats"  # the drained stats after a teleport (2026-11-21)
APPROACH_REASON = f"{REASON}:approach"
# Owner 2026-11-23 「着いた所で全感知し見えなければ最後の位置へ歩く」: the full detection on landing
# after a teleport and on reaching the last-seen cell (``_detect_key``).
DETECT_REASON = f"{REASON}:detect"
STAND_WALK_REASON = f"{REASON}:stand-walk"
# The walk to the exit side of the target's permanent-rock enclosure (``_outflank_key``).
OUTFLANK_REASON = f"{REASON}:outflank-walk"
# The step out of a strong non-target's line of fire (``_out_of_line_key``).
OUT_OF_LINE_REASON = f"{REASON}:out-of-line"
MELT_REASON = f"{REASON}:melt"
HOLD_REASON = f"{REASON}:hold"  # also the wait out of a strong non-target's line (``_out_of_line_key``)
RECALL_TRIGGER = "angband-finale"
AFTER_DESTRUCTION = "after-destruction"  # me_powers' trigger of the map after a *Destruction*

# Owner 2026-11-20's lines.
FIRE_HP_AFTER_COST = 800
STAR_HEAL_BELOW = 400
TELEPORT_BELOW = 800
TELEPORT_WITHIN = 2
# The Rocket's reach: get_max_range() 18 (angband-system.cpp:45-48); the stand is at least
# TELEPORT_WITHIN + 1 away so that standing there is no teleport.
ROCKET_RANGE = 18
STAND_MIN_DISTANCE = TELEPORT_WITHIN + 1
# Q10: the sweep's circles (sure radius 13) at least this far apart overlap at most six cells
# deep; the gaps between them are swept last.
SWEEP_SPACING = 20
# The sweep ends after this many refused uses in a row (a damaged target in the circle, a
# failed cast's fallback).
SWEEP_REFUSALS = 3
ROCKET = ("wand", 29)
# Powerful Activation's *Destruction* radius 18 + randint0(5): no rung of the battle casts it at
# the other monsters any more (``_clear_key``, owner 2026-11-23 「普通の *破壊* だけにする」).
POWERED_SURE = 18
POWERED_WORST = 22
# Telepathy's reach: MAX_PLAYER_SIGHT 20 (monster-update.cpp:433; halved only in a DARKNESS
# dungeon, which Angband is not).
TELEPATHY_RANGE = 20
# The boards a wall whose melting would open the line on the target is kept (the target's own move
# opens it); past them the stand is given up, never opened (``_stand_key``).
LAST_WALL_HOLD = 10
# Owner 2026-11-26 「距離を詰めすぎてテレポートで離れる動きがもったいない」: a stand nearer than this to
# the target is taken only when no farther one is reached, before the row or column
# (``_choose_stand``).  n1-c life-222 (Angband 100F, 2026-11-26 03:11:03, turn 10185946): the stand
# (10,127) on the Serpent's row 3 cells beyond it at (10,124) was taken before every diagonal.  The Serpent of Chaos
# (speed +45: energy 43, speed-table.cpp) acts about twice for each action of the hasted player
# (+20: 30) and each move closes up to 1.5 of the game distance (a diagonal step); from 6 it is
# still beyond TELEPORT_WITHIN after the player's next action.
STAND_SAFE_DISTANCE = 6
# The boards a fully open stand waits for the target to cross its ray before a new stand.
OPEN_STAND_WAIT = 20
# The stands tried for a route, best first (each one BFS).
STAND_ROUTE_TRIES = 6
# Owner 2026-11-24 「射線を通さないように近づくないし待つ」: the boards held out of a strong
# non-target's line of fire before the full detection is asked again (``_out_of_line_key``).
SHUN_DETECT_EVERY = 10
# The game turns after which the absorbed Stone to Mud's shown count is read again while the battle
# waits for want of a melt (``_melt_reread_key``).  The count is read only from the wand list the
# game last showed (me_capability ``charges``), and the list is shown only when a power is cast or
# browsed, while the charges come back with game time (hpmp/hp-mp-regenerator.cpp regenmagic, one
# step per TURNS_PER_TICK = 10 game turns, gamevalue.h:13).  At the slowest, out of a rest
# (PY_REGEN_NORMAL 197, mult 30, one wand: (197 * 30 * 14) / 240 = 344 of EATER_CHARGE 0x10000 a
# step) one charge takes about 1900 game turns; the browse costs no game time
# (me_powers_refresh), so ten steps apart reads the charge within a tenth of that.
# n1-e life-022 (Angband 99F, 2026-12-21 19:55-20:03): the list last showed 0 at turn 6385876,
# Oberon was shown 20 cells away with every stand behind a wall, and the battle held 1000 game
# turns on (12,87) reading 0 until the stationary bound stopped it, twice.
MELT_REREAD_GAME_TURNS = 100
# The battle's 周辺感知 with no stand shown (``_resurvey_key``) is cast once per area: not again
# within this many cells of an earlier one, half the map's radius (DETECT_RAD_MAP 30,
# spells-floor.cpp map_area), so that the next one maps mostly new ground.
RESURVEY_SPACING = 15
# ... unless the board shows less than this fraction (numerator, denominator) of the cells it knew
# around the earlier one when it was cast.
RESURVEY_LOST = (3, 4)
# Owner 2026-11-24 (the chosen answer) 「離れて出口側へ回って待つ」: the boards the target is shown on one
# cell with no stand on any of its rays (``_candidates`` empty: permanent rock on every ray) before
# the battle leaves for the exit side of its enclosure (``_outflank_key``).  The Serpent of Chaos
# (speed +35) moves several times a board when it can; ten boards still is a stalemate, and far
# inside the stationary bound of the hold (stationary_bounds ``FINALE_HOLD_MAX_DECISIONS``).
STALEMATE_BOARDS = 10
# The wait on the outflank's wait cell, in game turns, before the stalemate's *Destruction*
# (``_outflank_key``).  The Serpent of Chaos (speed +35: 40 energy a game turn, speed-table.cpp)
# walks the about 20 cells of a vault's way out in about 50 game turns; four times that.  It does
# not take that way of itself (KILL_WALL: straight at the player, monster-sweep-grid.cpp), so the
# wait is short.
OUTFLANK_WAIT_GAME_TURNS = 200
# Word of Recall's countdown: randint0(21) + 15 = 15..35 (object-use/read/scroll-read-executor.cpp
# :154), one off every TURNS_PER_TICK = 10 game turns (world/world-turn-processor.cpp:100
# execute_recall, world/world-movement-processor.cpp:68): at most 350 game turns from the read.
RECALL_LONGEST_GAME_TURNS = 350
# The teleports kept for that countdown (``teleports_out``; coordinator 2026-12-17,
# finale-leave-reserve-1217): the recorded rate of the fight's teleports over the longest
# countdown, rounded up.  n1-e life-013's 100F (every decision kept, 2026-12-17): 253 teleports
# (40 scrolls, 213 absorbed staff casts that moved the player) in 13649 game turns, 6.49 per 350;
# its 99F 11 in 946 (4.07 per 350).  The records of the won fights (finale-fights.jsonl ``uses``)
# count the scrolls only, so how many staff charges they won with is not known.
RECORDED_FIGHT_TELEPORTS = 253
RECORDED_FIGHT_GAME_TURNS = 13649
LEAVE_TELEPORT_RESERVE = math.ceil(
    RECALL_LONGEST_GAME_TURNS * RECORDED_FIGHT_TELEPORTS / RECORDED_FIGHT_GAME_TURNS)  # 7
# How far the leave's step out of the lines looks (``_leave_step``, which bounds its search): the
# Serpent of Chaos (speed +45, 43 energy a game turn, speed-table.cpp) moves at least as often as
# n1-e life-013 hasted (+26 +10, 40), so a cell farther off is reached only after its lines moved.
LEAVE_STEP_REACH = 10
DIRECTIONS = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))

SWEEP, BATTLE, RECOVER = "sweep", "battle", "recover"
MEMORY = "_angband_finale_battle"


@dataclass
class Stand:
    cell: tuple[int, int]
    aim: tuple[int, int]              # the target's cell the ray was drawn from
    step: tuple[int, int]             # the ray's direction from the aim toward the stand
    distance: int
    held: int = 0                     # boards the last wall was kept / the open ray waited


@dataclass(frozen=True)
class LastSeen:
    """The target where it was last shown (``Battle.last_seen``), for the stand walk while it is
    shown nowhere: the stand's rules read only its cell."""
    position: Position


@dataclass
class Battle:
    floor: tuple | None = None
    phase: str = SWEEP
    last_seen: tuple[int, int] | None = None
    prev_hp: int | None = None
    attacked: bool = False
    summoned: bool = False
    # The monster indices on the previous board (``_observe``): a hostile not among them after our
    # own chaotic effect is its summon (``chaotic_summons``).  A class default.
    prior_monsters: frozenset = frozenset()
    stand: Stand | None = None
    sweep_refusals: int = 0           # the sweep's refused uses in a row
    restoration_read: int | None = None  # the game turn the rod list was last browsed for Restoration
    # The floor's quest was already done when this floor was first seen (``applies``).
    done_on_arrival: bool = False
    # (stand cell, target cell) given up because the stand's wall would open the line on the target
    # first (``_stand_key``): skipped while the target stays on that cell; cleared by a teleport.
    refused: set = field(default_factory=set)
    # Owner 2026-11-23 「着いた所で全感知し見えなければ最後の位置へ歩く」: the full detection is due here
    # (set by a teleport and by reaching the last-seen cell; ``_detect_key``).  A class default:
    # restored checkpoints predate it.
    detect_due: bool = False
    # (game turn, last-seen cell, why) of the last last-seen cell given up because no step of
    # ``_line_key`` was left (``_approach_key``); the decision record reports it.  A class default.
    dropped: tuple | None = None
    # The cells the walk to ``trail_goal`` (the last-seen cell) has stood on (``_approach_key``):
    # no step of that walk enters one again.  Class defaults.
    trail_goal: tuple | None = None
    trail: set = field(default_factory=set)
    # The nearest the close-in has stood to ``close_goal`` (the target's cell) (``_close_bound``):
    # its walk goes only to a cell nearer than that.  Class defaults.
    close_goal: tuple | None = None
    close_best: int | None = None
    # 「攻撃を受けてHPが800を下回ったとき」 still holds (``_observe``): an attack took the HP below
    # TELEPORT_BELOW and no board since showed it at TELEPORT_BELOW or more; cleared by the teleport.
    # A class default: restored checkpoints predate it.
    hit_below: bool = False
    # The boards held out of a strong non-target's line of fire in a row (``_out_of_line_key``);
    # every ``SHUN_DETECT_EVERY``-th asks the full detection again.  A class default.
    shun_held: int = 0
    # For the decision record only (``report``): the strong non-targets of the last board
    # (name, y, x) and why the last stand search found none.  Class defaults.
    shunned_seen: tuple = ()
    no_stand: str | None = None
    # For the decision record only (``report``): (game turn, stand cell, reason) of the last stand
    # ``_stand_key`` gave up, the reason a short fixed string per refusing check (``_give_up``);
    # the refusal of the way around's first move (``_around_move``) on this board; and the Stone
    # to Mud charges the battle read on its last board (sealed_pocket ``melt_charges``).  Class
    # defaults: restored checkpoints predate them.
    stand_given_up: tuple | None = None
    around_refused: str | None = None
    melt_charges_seen: int | None = None
    # The 周辺感知 of ``_resurvey_key`` on this floor: (y, x, the board's known cells then) each,
    # once per area (``RESURVEY_SPACING``).  A class default: restored checkpoints predate it.
    surveys: tuple = ()
    # Owner 2026-11-24 「離れて出口側へ回って待つ」 (``_outflank_key``): (target cell, boards) the
    # target has stayed on that cell with no stand on any of its rays, and the plan drawn after
    # STALEMATE_BOARDS of them: (wait cell, exit cell, the target cell it was drawn for, whether
    # the way is opened with Stone to Mud -- 「岩石溶解で道を開けて待つマスへ行く」).  Class
    # defaults: restored checkpoints predate them (a plan of three is a walk).
    still: tuple | None = None
    outflank: tuple | None = None
    # The game turn the player reached the outflank's wait cell, and the stalemate declared (the
    # wait ran OUTFLANK_WAIT_GAME_TURNS, or no plan was found): the *Destruction* with the target
    # in the circle is due (``_stalemate_destruction_key``).  Class defaults.
    waited_since: int | None = None
    blast: bool = False
    # (game turn, boards, the target's cell the count began on) of the stalemate's holds in a row (``_hurt_hold_key``):
    # the *Destruction* refused, the outflank's melt held back, or the target lost with no search left
    # (the player's own cell then); at STALEMATE_BOARDS the teleport.
    # Cleared with the stalemate (``_end_stalemate``), by a step (the search's too), melt or close-in, and when the
    # target moves on.  A class default: restored checkpoints predate it.
    hurt_holds: tuple | None = None
    # The battle's last melt, (game turn, (y, x) aimed at), and the cells a melt was aimed at that
    # the next board showed unchanged with no wall melted (``_observe``): never aimed at again on
    # this floor (``_battle_melt``).  Class defaults.
    melt_aim: tuple | None = None
    dud_melts: set = field(default_factory=set)
    # For the decision record only (``report``): why the battle's last teleport and its recall were
    # read (``_escape_record``, ``_recall_record``).  The efficiency audit of n1-c life-222's 100F
    # (2026-11-26, finale-efficiency-1126) could not tell 14 of the 33 escapes on 「同時に射線」 from
    # the log.  Class defaults: restored checkpoints predate them.
    escape: dict | None = None
    recall_why: tuple = ()
    # The boards in a row the walk to the last-seen cell found no way out of the strong
    # non-targets' lines of fire, the way around with Stone to Mud included (``_approach_key``);
    # past ``SHUN_DETECT_EVERY`` the leave is decided (``shut_out``: Word of Recall,
    # ``recall_permitted``).  Any other answer of the battle -- a step or melt toward the cell, the
    # target shown, a teleport, the stand's or the exit side's walk -- starts it again.  A class
    # default: restored checkpoints predate it.
    shut_boards: int = 0
    # The game turns of the wand lists read while the battle waited for a melt that showed the
    # absorbed Stone to Mud at 0 (``_melt_reread_key``); two of them ``MELT_REREAD_GAME_TURNS``
    # apart decide the leave (``melt_out``: Word of Recall, ``recall_permitted``).  A class
    # default: restored checkpoints predate it.
    melt_zero_reads: tuple = ()
    # The melee style's floor memory (melee_finale_battle ``Melee``: the fight started, the
    # *Healing* and Life used, the covered wait).  A class default: restored checkpoints predate it.
    melee: object | None = None


def battle(policy, snapshot) -> Battle:
    held = getattr(policy, MEMORY, None)
    if held is None or held.floor != snapshot.floor_key:
        held = Battle(floor=snapshot.floor_key, prev_hp=snapshot.player.hp,
                      done_on_arrival=angband_finale.quest_done(snapshot))
        setattr(policy, MEMORY, held)
    return held


def applies(policy, snapshot) -> bool:
    """The battle owns this board: a 99F/100F floor of the finale's expedition whose quest was
    still TAKEN when the floor was first seen.  A floor whose quest was already done on arrival
    has nothing to fight and is no success to recall on: the expedition goes on down (n1-b
    life-411 2026-11-21 14:25:30 and 14:36:55: Oberon already killed, every arrival on 99F read
    the success recall at once and the 100F was never reached)."""
    if not (finale_style.active(snapshot) and angband_finale.lifted(policy)
            and angband_finale.on_finale_floor(snapshot)):
        return False
    return not battle(policy, snapshot).done_on_arrival


def keeps_scrolls(policy, snapshot) -> bool:
    """A floor whose Teleportation scrolls are the battle's alone: one the battle holds
    (``applies``), or the relay floor above it while the stairs regenerate it (policy
    ``_quest_regen_phase``, the 98F above 99F and the 99F above 100F).  The owner's 2026-11-20
    directive reads the scroll on its own cases only (「召喚または攻撃を受けてHPが800を下回ったとき、
    または対象が距離2より近づいたとき」), and 2026-11-21 「巻物が尽きたら取り込んだテレポートの杖、杖も
    尽きたら帰還して補給」: the generic stuck escapes (sealed_pocket ``destroyed_leave_key``, policy
    ``_stuck_escape_key``) read none here.  n1-b life-416 (Angband 99F, 2026-11-23 18:30-18:46):
    11 stuck:destroyed-circle-teleport and 4 stuck:teleport-escape reads of the 39 scrolls; the
    empty pack recalled the character with Oberon alive."""
    if applies(policy, snapshot):
        return True
    return (not snapshot.in_town and finale_style.active(snapshot)
            and angband_finale.lifted(policy)
            and snapshot.floor_key[0] == angband_finale.DUNGEON_ANGBAND
            and snapshot.dungeon_level + 1 in angband_finale.FINALE
            and getattr(policy, "_quest_regen_phase", None) in ("ascend", "descend"))


def report(policy) -> dict | None:
    """The decision record's ``angband_finale`` field: the finale's state (angband_finale
    ``describe``: finale_prep's step, ``lifted`` and ``stopped`` among it) and this battle's
    (phase, last-seen cell, the stand, the last given-up last-seen cell); None before the finale.
    Record only: no decision reads it."""
    finale = angband_finale.describe(policy)
    held = getattr(policy, MEMORY, None)
    if finale is None and held is None:
        return None
    entry = {"finale": finale}
    if held is not None:
        entry["battle"] = {
            "floor": list(held.floor) if held.floor is not None else None,
            "phase": held.phase,
            "last_seen": list(held.last_seen) if held.last_seen is not None else None,
            "stand": list(held.stand.cell) if held.stand is not None else None,
            "detect_due": held.detect_due,
            "dropped": list(held.dropped) if held.dropped is not None else None,
            "shunned": [list(entry) for entry in held.shunned_seen],
            "no_stand": held.no_stand,
            "outflank": ([list(cell) if isinstance(cell, tuple) else cell
                          for cell in held.outflank]
                         if getattr(held, "outflank", None) is not None else None),
            "waited_since": getattr(held, "waited_since", None),
            "blast": getattr(held, "blast", False),
            "hurt_holds": (list(held.hurt_holds) if getattr(held, "hurt_holds", None) is not None
                           else None),
            "escape": getattr(held, "escape", None),
            "recall_why": list(getattr(held, "recall_why", ())),
            "shut": getattr(held, "shut_boards", 0),
            "stand_given_up": (list(held.stand_given_up)
                               if getattr(held, "stand_given_up", None) is not None else None),
            "melt_charges": getattr(held, "melt_charges_seen", None),
        }
    return entry


def _give_up(snapshot, held: Battle, cell: tuple, reason: str | None) -> None:
    """Note for the decision record (``report``) why ``_stand_key`` gives up the stand on
    ``cell`` on this board.  Record only: no decision reads it."""
    held.stand_given_up = (snapshot.turn, list(cell), reason or "unknown")


def _known_hostiles(snapshot) -> list:
    seen = {}
    for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters):
        if monster.hostile and monster.index not in seen:
            seen[monster.index] = monster
    return list(seen.values())


def target_monster(snapshot):
    race = angband_finale.target_race(snapshot)
    return next((monster for monster in _known_hostiles(snapshot) if monster.race_id == race), None)


def others(snapshot) -> list:
    race = angband_finale.target_race(snapshot)
    return [monster for monster in _known_hostiles(snapshot) if monster.race_id != race]


def crowded(policy, snapshot, target) -> bool:
    """「ターゲットとターゲット以外が同時に射線に入っているとき」: a line projects from the player to
    the target and to another known monster on this board (line_of_fire ``player_reaches``: to a
    monster in view, a wall only the map memory keeps does not stop it)."""
    return bool(crowding(policy, snapshot, target, first=True))


def crowding(policy, snapshot, target, *, first: bool = False) -> list:
    """The other known monsters a line projects to while one projects to the target (``crowded``);
    ``first``: the first one only.  Empty when no line projects to the target."""
    from hengbot import line_of_fire
    if target is None or not line_of_fire.player_reaches(policy, snapshot, target):
        return []
    found = []
    for monster in others(snapshot):
        if line_of_fire.player_reaches(policy, snapshot, monster):
            found.append(monster)
            if first:
                break
    return found


# -- the strong non-targets' lines of fire -------------------------------------------------

def shunned(policy, snapshot) -> list:
    """The non-target monsters whose line of fire no walk or melt of the battle enters.

    Owner 2026-11-24 (verbatim) 「射線を通す近づき方をしたのが悪い。射線を通さないように近づくないし待つ
    のがただしい」 and 「サーペントには射線を通さなければならない。混同しないように注意」: the monsters
    other than the floor's target by race (``others``: Oberon on 99F, the Serpent on 100F are never
    in it; the target's line is the tactic's own, 先手 and the stand), known by sight, telepathy or
    detection, with a ranged attack or a summon (what a line of fire carries), strong alone from
    contact (threat_tiers ``strong_from_contact``: T1, T2 -- beaten only with supplies --, or a tier
    left undecided for its cost that cannot be won, owner 2026-11-08 「勝てないと分かれば離脱」).

    n1-d life-028 (Angband 100F, 2026-12-29 03:20:52-53): Morgoth alone read no tier ("cost") on
    all his boards and was never in it; the stand (38,24) was drawn on his own column beside the
    Serpent, the walk entered both lines at (42,20), and his spells and a breath killed."""
    from hengbot import threat_tiers
    from hengbot.item_reservation import decision_memo

    def compute():
        found = []
        for monster in others(snapshot):
            if monster.max_ranged_damage <= 0 and not monster.can_summon:
                continue
            if threat_tiers.strong_from_contact(policy, snapshot, monster, thrifty=False):
                found.append(monster)
        return tuple(found)
    return list(decision_memo(policy, "angband_finale_battle.shunned", snapshot, None, compute))


def _exposed(policy, snapshot, cell: Position, opened: tuple = ()) -> bool:
    """A monster of ``shunned`` would have a line of fire to the player on ``cell``
    (line_of_fire ``cell_exposed``)."""
    from hengbot import line_of_fire
    from hengbot.item_reservation import decision_memo
    memo = decision_memo(policy, "angband_finale_battle.exposed", snapshot, None, dict)
    key = (cell, opened)
    if key not in memo:
        memo[key] = any(line_of_fire.cell_exposed(policy, snapshot, monster, cell, opened)
                        for monster in shunned(policy, snapshot))
    return memo[key]


def _battle_veto(policy, snapshot) -> frozenset:
    """The cells the battle's own walks keep off: every walker's veto (policy ``_walk_veto``,
    walk_vetoes.walk) without its strong-monster ranges.

    Owner 2026-11-24 (verbatim, the chosen answer) 「強敵の範囲だけ外し床の害や罠は避ける — 決戦の
    歩きでは、強い敵の周りの範囲は使わず、標的以外の強敵は射線の決まりで扱う。害のある床・罠・溶岩などの
    避けるマスは今までどおり避ける。」  The parts of ``_walk_veto``:

    * ``_engagement_avoid_cells`` -- the engagement retreats' own cells: a strong-monster range,
      left out;
    * ``left_cells.refused`` -- the cells an owner left (against walking back and forth): kept;
    * ``_engagement_route_veto`` -- the engagement danger areas near the strong monsters (owner
      2026-11-07 「眠っている敵でも強い敵からは離れる」) with a kept-away disenchanter's area: the
      strong-monster ranges, left out (the target's would keep the battle off the monster it must
      give a line to, 「サーペントには射線を通さなければならない」; the others' are their line of fire,
      ``_exposed``);
    * ``_unseen_attack_area_veto`` -- an unseen attacker's area: kept;
    * the cells a weapon warning was refused on (policy ``_warning_step_refused``): kept, else the
      walk chose one again and ``_step_toward`` answered its wait (warning:blocked-step).

    The ground's own harm (damaging terrain, traps, lava) is the walk's step test
    (``_walkable_neighbors`` with ``allow_damaging=False``), not this veto, and is unchanged.
    n1-c life-221 (Angband 100F, 2026-11-24 08:51): the 1156 vetoed cells left no way from
    (29,60) to the three stands south of the Serpent at (29,48); the battle held 120 boards and
    stopped (stationary:exhausted)."""
    from hengbot import left_cells
    from hengbot.item_reservation import decision_memo
    warned = decision_memo(
        policy, "angband_finale_battle.warned", snapshot, None,
        lambda: frozenset(cell for cell in snapshot.grids
                          if policy._warning_step_refused(snapshot, cell)))
    return (frozenset(left_cells.refused(policy, snapshot))
            | frozenset(policy._unseen_attack_area_veto(snapshot)) | warned)


def _safe_step(policy, snapshot, is_goal, *, avoid=frozenset()) -> Position | None:
    """The first step of the shortest walk to a cell ``is_goal`` accepts that enters no cell a
    strong non-target has a line of fire to (``_exposed``), nor a cell of every walker's veto
    (policy ``_walk_veto``) or of ``avoid``; None when no such walk exists."""
    from collections import deque
    start = snapshot.player.position
    veto = _battle_veto(policy, snapshot)
    parent = {start: None}
    queue = deque([start])
    while queue:
        position = queue.popleft()
        if position != start and is_goal(position):
            while parent[position] != start:
                position = parent[position]
            return position
        for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
            if (neighbour in parent or neighbour in veto or neighbour in avoid
                    or _exposed(policy, snapshot, neighbour)):
                continue
            parent[neighbour] = position
            queue.append(neighbour)
    return None


def _route_step(policy, snapshot, is_goal, *, avoid=frozenset()) -> Position | None:
    """The battle's walks' first step to a cell ``is_goal`` (a Position predicate) accepts: with a
    strong non-target known (``shunned``), the walk out of their lines of fire (``_safe_step``),
    else the policy's goal walk as before, a step into ``avoid`` refused."""
    if shunned(policy, snapshot):
        return _safe_step(policy, snapshot, is_goal, avoid=avoid)
    step = policy._nearest_goal_step(snapshot, lambda grid: is_goal(grid.position))
    return None if step is None or step in avoid else step


def _melt_exposes(policy, snapshot, wall: Position) -> bool:
    """Melting ``wall`` would open a strong non-target's line of fire to where the player stands."""
    return bool(shunned(policy, snapshot)) and _exposed(
        policy, snapshot, snapshot.player.position, (wall,))


def _out_of_line_key(policy, snapshot, held: Battle, *, bound: str | None = None) -> str | None:
    """No walk or melt is left that keeps out of the strong non-targets' lines of fire: step out
    of their lines when standing in one, else wait where no line reaches (never a rest, owner
    2026-11-21 「99F 100Fでの休憩は許可していない」), the full detection asked again every
    ``SHUN_DETECT_EVERY`` boards.  None while no such monster is known (the walks' own answers
    stand).  ``bound``: the caller's end of the wait (``_hold_key``)."""
    if not shunned(policy, snapshot):
        return None
    here = snapshot.player.position
    if _exposed(policy, snapshot, here):
        from collections import deque
        veto = _battle_veto(policy, snapshot)
        parent = {here: None}
        queue = deque([here])
        while queue:
            position = queue.popleft()
            if position != here and not _exposed(policy, snapshot, position):
                while parent[position] != here:
                    position = parent[position]
                held.shun_held = 0
                policy.last_reason = OUT_OF_LINE_REASON
                return policy._step_toward(snapshot, position)
            for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
                if neighbour not in parent and neighbour not in veto:
                    parent[neighbour] = position
                    queue.append(neighbour)
        return None
    return _wait_key(policy, snapshot, held, bound=bound)


AROUND_MELT_COST = 3  # a wall to melt (or an unknown grid) on the way around, against a step's 1
# The outflank's way (``_melt_costs``): a grid the board does not show, between a step and a melt.
OUTFLANK_UNSHOWN_COST = 2


def _around_way(policy, snapshot, goals, *, avoid=frozenset()) -> tuple | None:
    """(goal, first cell) of the cheapest way to one of ``goals`` (Positions) over the floor: a
    step costs 1, a wall Stone to Mud melts (or a grid the board does not know)
    ``AROUND_MELT_COST``; a permanent wall, which no melt opens (effect-feature.cpp KILL_WALL: STONE
    terrain only), and the outer wall are never crossed, nor (with a strong non-target known) a
    cell in its line of fire, nor a cell of ``avoid``.  None when no way is left.

    Owner 2026-11-24 (verbatim) 「周辺感知で状況を確認する。今回の場合は永久岩に阻まれていたので回り
    込む必要があった。」: n1-c life-221 (Angband 100F, 2026-11-24 07:18) stood inside a vault of
    permanent rock, the Serpent 3 cells west beyond its wall; every stand of its rays lay outside,
    no walk reached one, and the battle answered None."""
    import heapq
    here = snapshot.player.position
    goals = set(goals)
    if not goals or here in goals:
        return None
    guarded = bool(shunned(policy, snapshot))
    veto = _battle_veto(policy, snapshot) | frozenset(avoid)
    held = battle(policy, snapshot)
    walkable = set(policy._walkable_neighbors(snapshot, here, allow_damaging=False))
    best = {here: 0}
    parent = {}
    heap = [(0, here.y, here.x)]
    while heap:
        cost, y, x = heapq.heappop(heap)
        position = Position(y, x)
        if cost > best.get(position, cost):
            continue
        if position in goals:
            first = position
            while parent[first] != here:
                first = parent[first]
            return position, first
        for dy, dx in DIRECTIONS:
            cell = Position(y + dy, x + dx)
            if (cell in veto or not 0 < cell.y < snapshot.height - 1
                    or not 0 < cell.x < snapshot.width - 1):
                continue  # the outer wall is permanent
            step, _refusal = _around_entry(policy, snapshot, held, cell,
                                           walkable if position == here else None)
            if step is None:
                continue
            if guarded and _exposed(policy, snapshot, cell):
                continue
            if cost + step < best.get(cell, cost + step + 1):
                best[cell] = cost + step
                parent[cell] = position
                heapq.heappush(heap, (cost + step, cell.y, cell.x))
    return None


def _around_entry(policy, snapshot, held: Battle, cell: Position, walkable) -> tuple:
    """The one answer to "the way around may enter ``cell``": (cost, None), else (None, the
    refusal).  The planner (``_around_way``) and the mover of its first move (``_around_move``)
    both read it, so no way is planned through a cell the mover refuses.  ``walkable``: the cells
    the walk enters from where the player stands, for a cell next to the player (the first
    move), else None.

    A step costs 1, a wall Stone to Mud melts (or a grid the board does not know)
    ``AROUND_MELT_COST``.  Refused: a permanent wall; on the first move an open cell no walk
    enters (a monster, a refused step: a beam aimed at it flies on to the first wall beyond,
    which may be the one the 先手 rule keeps); a cell an earlier melt left unchanged
    (``Battle.dud_melts``, never aimed at again by ``_battle_melt``); a wall no melt opens.
    n1-d life-013 (Angband 99F, 2026-12-19 04:32, loop-detected; stand_given_up
    'around-melt-dud' on every board at (21,61)): the way around to the stand (14,60) went
    through the dud (20,61); from (22,60) its first move was the step to (21,61), from (21,61)
    the melt of the dud, refused -- the stand was given up there and drawn again at (22,60)."""
    from hengbot import retreat_enclosure  # import cycle
    grid = snapshot.grids.get(cell)
    if grid is not None and grid.known and getattr(grid, "permanent", False):
        return None, "around-permanent"
    if walkable is not None and cell in walkable:
        return 1, None
    if grid is not None and _open(grid):
        if walkable is not None:
            return None, "around-open-unwalkable"
        return 1, None
    if grid is None or not grid.known or retreat_enclosure.meltable(policy, snapshot, grid):
        if cell in _duds(held):
            return None, "around-melt-dud"
        return AROUND_MELT_COST, None
    return None, "around-not-meltable"


def _around_move(policy, snapshot, first: Position, target, *,
                 reason: str = STAND_WALK_REASON) -> str | None:
    """The first move of a way around (``_around_way``): the step onto ``first`` (named
    ``reason``), else the melt of it -- never a move ``_around_entry`` refuses, nor one that
    would open the target's line where it stands (``_opens_line``, 先手) or a strong
    non-target's line on the player (``_melt_exposes``)."""
    here = snapshot.player.position
    held = battle(policy, snapshot)
    walkable = set(policy._walkable_neighbors(snapshot, here, allow_damaging=False))
    _cost, refusal = _around_entry(policy, snapshot, held, first, walkable)
    if refusal is not None:
        held.around_refused = refusal
        return None
    if first in walkable:
        policy.last_reason = reason
        return policy._step_toward(snapshot, first)
    if _opens_line(policy, snapshot, here, first, target.position):
        held.around_refused = "around-melt-opens-line"
        return None
    if _melt_exposes(policy, snapshot, first):
        held.around_refused = "around-melt-exposes"
        return None
    melted = _battle_melt(policy, snapshot, first)
    if melted is None:
        held.around_refused = "around-melt-unavailable"
    return melted


def _survey_key(policy, snapshot) -> str | None:
    """周辺感知 (area_mapping ``sealed_key``: the absorbed map power, else a carried staff, rod or
    Scroll of Magic Mapping) where no map of this floor covers the player; None when one does or
    none is in hand.  The map (spells-floor.cpp map_area, radius 30) marks every REMEMBER grid,
    the permanent walls among them, which Stone to Mud never melts (effect-feature.cpp KILL_WALL:
    only STONE terrain)."""
    from hengbot import area_mapping
    return area_mapping.sealed_key(policy, snapshot)


def _known_cells(snapshot, centre: Position) -> int:
    """The board's known cells within ``RESURVEY_SPACING`` of ``centre``."""
    return sum(1 for position, grid in snapshot.grids.items()
               if grid.known and game_distance(position, centre) < RESURVEY_SPACING)


def _resurvey_key(policy, snapshot, held: Battle, target) -> str | None:
    """周辺感知 once per area when the board shows no stand on any of the target's rays,
    whatever this floor's maps cover (area_mapping ``survey_key``), before the way to an unshown
    stand is taken (owner 2026-11-24 「周辺感知で状況を確認する」).

    Once per area, not per cell: no earlier one of this floor within ``RESURVEY_SPACING`` of the
    player, unless the board has since lost much of what it knew around that one (``RESURVEY_LOST``
    of the known cells there when it was cast: a restart's lost map memory, a *Destruction* over
    it; a far *Destruction* forgetting its edge is not that).  Owner 2026-11-23 (verbatim) 「長期戦になる99F 100Fにおいて
    無駄な行動は許されない」: n1-c life-221 (Angband 100F, 2026-11-24 11:02:37-55) cast the map on
    every cell of the close-in walk from (59,53) to (42,48), 46 maps alternating with the steps, the
    Serpent in permanent rock with no stand on its rays before or after any of them."""
    from hengbot import area_mapping
    # A map of this floor covers the player, but the board shows no stand on any of the target's
    # rays (the map memory a restart does not keep: n1-c life-221 Angband 100F 2026-11-24 09:55,
    # rays=0 reach=4 at (29,60), 213 holds): map once more where the player stands.
    if target is None or _surveyed_near(snapshot, held):
        return None
    if _candidates(policy, snapshot, (target.position.y, target.position.x)):
        return None
    key = area_mapping.survey_key(policy, snapshot)
    if key is not None:
        _note_survey(snapshot, held)
    return key


def _surveyed_near(snapshot, held: Battle) -> bool:
    """A 周辺感知 of the battle (``Battle.surveys``) was cast within ``RESURVEY_SPACING`` of the
    player and the board still knows most of what it knew around it then (``RESURVEY_LOST``)."""
    here = snapshot.player.position
    return any(game_distance(here, Position(y, x)) < RESURVEY_SPACING
               and (_known_cells(snapshot, Position(y, x)) * RESURVEY_LOST[1]
                    >= known * RESURVEY_LOST[0])
               for y, x, known in held.surveys)


def _note_survey(snapshot, held: Battle) -> None:
    """A 周辺感知 of the battle cast where the player stands, noted in ``Battle.surveys``."""
    here = snapshot.player.position
    held.surveys = (*held.surveys, (here.y, here.x, _known_cells(snapshot, here)))


def _hold_key(policy, snapshot, held: Battle, *, bound: str | None = None) -> str:
    """The one place the battle answers its hold (``HOLD_REASON``): every such board is counted by
    the stalemate's count (``_count_hold``), whatever led to it, and at ``STALEMATE_BOARDS`` the
    answers of a stalemate come in their order -- the *Destruction* with the target in the circle
    where its rules allow it (``_stalemate_destruction_key``, the target shown), else the battle's
    Teleportation (``_hurt_hold_key``).  The hold goes on only where neither can be used.

    ``bound`` names the caller's own end of the wait instead (not counted): the last wall kept
    (``LAST_WALL_HOLD``), an open stand (``OPEN_STAND_WAIT``), the exit side's wait cell
    (``OUTFLANK_WAIT_GAME_TURNS``), the stalemate before its answer (``Battle.still``, the same number of
    boards), the way shut by strong non-targets (``shut_out``) and the leave's
    Word of Recall counting down.

    Coordinator 2026-12-28 (one count for every hold, not one path at a time).  n1-a life-550 (Angband
    99F, 18:17:39-18:17:55, stationary:exhausted:angband-finale:hold, the third form of the day): at
    (9,97) Oberon was shown by telepathy at (9,78), unhurt, 19 away; the stand (9,75) beyond him
    was drawn on every board for a way around that needs a melt, and given up on the same board with
    no Stone to Mud left ("around-melt-unavailable").  ``_stalemate_key`` read the stand drawn as
    no stalemate, so neither count was made on 120 boards.  The stand was remembered floor the board did
    not show (the policy state at the stop): with it unknown, the stalemate's own count runs."""
    from hengbot.policy_constants import WAIT_KEY
    if bound is None:
        target = target_monster(snapshot)
        if _count_hold(snapshot, held, target):
            if target is not None:
                held.blast = True  # the stalemate declared (kept through the walk to the circle)
                left = _stalemate_destruction_key(policy, snapshot, held, target)
            else:
                left = _hurt_hold_key(policy, snapshot, held, None)
            if left is not None:
                return left
    policy.last_reason = HOLD_REASON
    return WAIT_KEY


def _wait_key(policy, snapshot, held: Battle, *, bound: str | None = None) -> str:
    """The battle keeps the board when none of its moves answers: a wait (never a rest, owner
    2026-11-21 「99F 100Fでの休憩は許可していない」), the full detection asked again every
    ``SHUN_DETECT_EVERY`` boards while the target is shown nowhere.  The tactic's own rules (the
    teleport within distance 2 or below 800 after a hit, the Rocket once a line opens) answer
    above it on every board, so the wait lasts until the target's or another's move changes the
    board (owner 2026-11-21 「可能なら相手の移動後に射線が通るようにして、先手を取ること」).

    Never handed to the generic explore, search or wander (owner 2026-11-23 「99F 100Fはサーチ禁止」,
    「長期戦になる99F 100Fにおいて無駄な行動は許されない」).  n1-c life-221 (Angband 100F,
    2026-11-24 07:18, owner-halt loop-detected): the Serpent shown by telepathy 3 cells away
    fighting Yog-Sothoth, no stand open and no nearer cell to close in to (STAND_MIN_DISTANCE),
    the battle answered None; the generic explore, breakout:seek-frontier and
    livelock:stone-to-mud answered and alternated with the battle's own approach between (40,52)
    and (41,51) until the loop detector stopped the run.

    The wait itself is ``_hold_key``'s, counted there unless ``bound`` names its end."""
    reread = _melt_reread_key(policy, snapshot)
    if reread is not None:
        return reread
    held.shun_held += 1
    if held.shun_held % SHUN_DETECT_EVERY == 0 and target_monster(snapshot) is None:
        held.detect_due = True
        detected = _detect_key(policy, snapshot, held)
        if detected is not None:
            return detected
    return _hold_key(policy, snapshot, held, bound=bound)


def _melt_reread_key(policy, snapshot) -> str | None:
    """The browse of the absorbed wand list (me_powers_refresh ``resume_read_key``, no game time)
    when the battle is about to wait or give up a cell for want of a melt, an absorbed Stone to
    Mud is held, and the list that showed its count is ``MELT_REREAD_GAME_TURNS`` or more game
    turns old (or not shown); else None.  The shown count is what ``sealed_pocket.can_melt``
    reads, and only a shown list changes it: without the browse the wait reads 0 for ever
    though the charges come back with game time.  The read board's count answers: a charge back
    is melted by the stand, the way around or the line on the next board; still 0, the wait goes
    on and the next read is ``MELT_REREAD_GAME_TURNS`` later; each such read is noted
    (``Battle.melt_zero_reads``), and the second decides the leave (``melt_out``)."""
    from hengbot import me_capability, me_device_attacks, me_powers_refresh, sealed_pocket
    from hengbot.model import SV_WAND_STONE_TO_MUD
    held = battle(policy, snapshot)
    if sealed_pocket.can_melt(policy, snapshot):
        held.melt_zero_reads = ()
        return None
    if me_capability.count(policy, snapshot, "wand", SV_WAND_STONE_TO_MUD) <= 0:
        return None
    shown = (getattr(policy, "_me_device_lists", None) or {}).get("wand")
    if shown is not None and snapshot.turn - shown[0] < MELT_REREAD_GAME_TURNS:
        # A list shown at 0 while the battle waits for a melt: noted once per read, the reads
        # ``MELT_REREAD_GAME_TURNS`` apart (``melt_out`` decides the leave on the second).
        reads = getattr(held, "melt_zero_reads", ())
        if not reads or shown[0] - reads[-1] >= MELT_REREAD_GAME_TURNS:
            held.melt_zero_reads = (*reads, shown[0])
        return None
    me_device_attacks.mark_stale(policy, {"wand"})
    return me_powers_refresh.resume_read_key(policy, snapshot)


# cmd-spell.cpp:1123: a failed Chaos-book cast's wild_magic (spells-random.cpp:253), whose rolls
# 34-38 summon groups, activate_hi_summon and Cyberdemons with no monster's summon message.
CHAOTIC_EFFECT = ("カオス的な効果を発生した！", "You produce a chaotic effect!")


def _monster_indices(snapshot):
    return {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}


def chaotic_summons(snapshot, held: Battle) -> bool:
    """Our own chaotic effect on this board with a monster not on the previous board: its summons,
    answered as a monster's summon (``summoned``: the teleport)."""
    if not any(effect in message for message in snapshot.messages for effect in CHAOTIC_EFFECT):
        return False
    return bool(_monster_indices(snapshot) - held.prior_monsters)


def _observe(policy, snapshot, held: Battle) -> None:
    from hengbot import me_powerful_activation, summon_response  # import cycle
    hp = snapshot.player.hp
    # The Powerful Activation's own HP cost is no hit (me_powerful_activation ``own_cost``).
    held.attacked = (held.prev_hp is not None and hp < held.prev_hp
                     and not me_powerful_activation.own_cost(policy, snapshot))
    held.prev_hp = hp
    # 「攻撃を受けてHPが800を下回ったとき」 is a state, not one board's HP drop: a *Healing* quaffed
    # below 400 (the rule above it) raises the HP on the next board while the same turn's breaths
    # take it down again, and that board reads no drop.  n1-b life-416 (Angband 100F, 2026-11-24
    # 05:24:27-28, turns 4781299-4781302): HP 210 after the breaths, *Healing*, then 537 with the
    # Tarrasque's cold breath in that turn's messages; ``attacked`` read False (210 -> 537), no
    # teleport, Stone to Mud, and the next breaths killed.  Kept until the HP is back at 800.
    if hp >= TELEPORT_BELOW:
        held.hit_below = False
    elif held.attacked:
        held.hit_below = True
    held.summoned = (any(summon_response.summons_of(message) for message in snapshot.messages)
                     or chaotic_summons(snapshot, held))
    held.prior_monsters = frozenset(_monster_indices(snapshot))
    from hengbot import sealed_pocket  # import cycle
    held.melt_charges_seen = sealed_pocket.melt_charges(policy, snapshot)
    _note_dud_melt(snapshot, held)
    held.shunned_seen = tuple((monster.name, monster.position.y, monster.position.x)
                              for monster in shunned(policy, snapshot))
    target = target_monster(snapshot)
    if target is not None:
        held.last_seen = (target.position.y, target.position.x)
        # 「感知で回る」 counts a lap only after the target is lost (quest_target_search
        # ``restart_finale_lap``): the coverage made before this sighting is spent.
        from hengbot import quest_target_search  # import cycle
        quest_target_search.restart_finale_lap(policy, snapshot)
    elif held.last_seen is not None and snapshot.player.position == Position(*held.last_seen):
        # 「最後に対象をみた座標に向かって移動」 done and the target not there: detect again here
        # (owner 2026-11-23 「着いた所で全感知し見えなければ最後の位置へ歩く」), then it is lost, and
        # the floor is searched by detection (quest_target_search ``finale_searching``).
        held.last_seen = None
        held.detect_due = True


def lost(policy, snapshot) -> bool:
    """「感知で回る」: past the arrival sweep the target is shown nowhere and no last-seen cell is
    kept (quest_target_search searches the floor for it then)."""
    held = getattr(policy, MEMORY, None)
    return (applies(policy, snapshot) and held is not None and held.floor == snapshot.floor_key
            and held.phase != SWEEP and held.last_seen is None
            and target_monster(snapshot) is None)


# -- the items ---------------------------------------------------------------------------

def _carried(snapshot, kind):
    return next((item for item in snapshot.inventory
                 if (item.tval, item.sval) == kind and item.aware and item.count > 0), None)


def _quaff(policy, snapshot, kind, reason) -> str | None:
    from hengbot.item_reservation import reserved_item_command
    potion = _carried(snapshot, kind)
    if potion is None:
        return None
    policy.last_reason = reason
    return reserved_item_command(policy, snapshot, "quaff", potion)


def _teleport(policy, snapshot) -> str | None:
    """The Teleportation scroll, else (owner 2026-11-21) the absorbed Staff of Teleportation."""
    from hengbot.me_absorbed_substitutes import TELEPORTATION, cast
    scroll = _carried(snapshot, angband_finale.TELEPORT)
    if scroll is not None:
        if not policy._can_read_scrolls(snapshot):
            return None
        policy.last_reason = TELEPORT_REASON
        return policy._read_key(snapshot, scroll)
    return cast(policy, snapshot, TELEPORTATION, TELEPORT_REASON)  # TELEPORT_STAFF_REASON


def teleports_left(policy, snapshot) -> int | None:
    """The teleports in hand: the Teleportation scrolls carried plus the absorbed Staff of
    Teleportation's charges on its list.  None while a Restore Mana made the staff list stale
    (its charges are there until me_powers_refresh reads it again)."""
    from hengbot.me_absorbed_substitutes import TELEPORTATION
    if "staff" in me_device_attacks.stale_kinds(policy):
        return None
    scrolls = sum(item.count for item in snapshot.inventory
                  if (item.tval, item.sval) == angband_finale.TELEPORT and item.aware)
    charges = (max(0, me_capability.charges(policy, snapshot, *TELEPORTATION))
               if me_capability.has(policy, snapshot, *TELEPORTATION) else 0)
    return scrolls + charges


def teleports_out(policy, snapshot) -> bool:
    """The leave for want of teleports (owner 2026-11-21 「テレポートの巻物が尽きたら帰還して補給」,
    with the staff allowed first: 「尽きた時は取り込んだテレポートの杖を使用することを許可する」):
    ``teleports_left`` is down to ``LEAVE_TELEPORT_RESERVE``, kept for Word of Recall's countdown
    (coordinator 2026-12-17: the leave starts with a reserve, not at zero).  A staff list a
    Restore Mana made stale counts as plenty until it is read again."""
    left = teleports_left(policy, snapshot)
    return left is not None and left <= LEAVE_TELEPORT_RESERVE


def heals_out(policy, snapshot) -> bool:
    """The leave for want of heals (supervisor 2026-12-31, the battle floor's half of the owner's
    2026-11-25 (b)-5 「回復の薬が尽きたら帰還する」): no Potion of Healing and no *Healing* carried
    (finale_descent ``healing_spent``, the descent's and the relay floor's own line), and no charge
    left of the absorbed Healing that ``_heal`` casts before them.  A list a Restore Mana made
    stale counts as charges until it is read again, as in ``teleports_out``.

    n1-e life-035 (Angband 100F, 2026-12-31): the last *Healing* was drunk at turn 7055319; the
    battle teleported and walked back with nothing to heal by until the death at 7056354."""
    from hengbot import finale_descent  # import cycle
    if not finale_descent.healing_spent(snapshot):
        return False
    stale = me_device_attacks.stale_kinds(policy)
    return not any(row.power[0] in stale or me_capability.charges(policy, snapshot, *row.power) > 0
                   for row in me_capability.cast_rows(policy, snapshot, angband_finale.HEALING))


def _recall(policy, snapshot) -> str | None:
    """Word of Recall under the directive's two cases (once_quest_recall.read_key, deliberate:
    this rule decided the leave)."""
    from hengbot import once_quest_recall, return_start
    if snapshot.player.recalling:
        return None
    if not policy._returning_to_town or policy._last_return_trigger != RECALL_TRIGGER:
        return_start.start(policy, RECALL_TRIGGER)
    return once_quest_recall.read_key(policy, snapshot, RECALL_REASON, deliberate=True)


def leaving(policy, snapshot) -> bool:
    """The one answer to 「この階を離れる途中か」: Word of Recall counts down on a floor the battle
    holds whose quest is still TAKEN (a recall of ``recall_permitted`` other than the success;
    after a win nothing is left to fight).  ``key`` hands such a board to ``_leave_key``."""
    return (applies(policy, snapshot) and snapshot.player.recalling
            and not angband_finale.quest_done(snapshot))


def _leave_key(policy, snapshot, held: Battle, target, *, cornered: bool) -> str:
    """The battle while the leave's Word of Recall counts down (coordinator 2026-12-17,
    finale-leave-reserve-1217): no walk to the target or its last-seen cell, no stand and no
    attack -- the recall ends the fight, and every board beside or in a line of the target only
    spends HP.  The teleport's own rules (a summon, below 800 after a hit, the target within
    ``TELEPORT_WITHIN``, a crowded line) answer above this in ``key`` with the teleports
    ``LEAVE_TELEPORT_RESERVE`` kept.

    ``cornered``: one of those rules held and no teleport could be used.  Then *Destruction*
    on the known hostiles within its sure radius, the target among them (spells-floor.cpp
    destroy_area: every monster in the circle is deleted, uniques too, but a QUESTOR -- the
    Serpent, Oberon -- is healed to full and teleported away, which costs nothing on a leave),
    else the absorbed Staff of Teleportation (``_teleport`` reads a scroll first and stops at an
    unreadable one), else the heal.  Otherwise: the step out of the target's line of fire and
    the strong non-targets' (``_leave_step``), the heal to the full HP (``_heal``), the
    ordinary *Destruction* on the others where the battle's rule allows it (``_clear_key``),
    and the hold.

    n1-e life-013 (Angband 100F, 2026-12-17, turn 5216504): the recall was read with no teleport
    left, the battle then walked to the Serpent's last-seen cell, fired Rockets and drank
    *Healing* beside it until it died at 5216592, 88 game turns after the read."""
    from hengbot.me_absorbed_substitutes import TELEPORTATION, cast
    player = snapshot.player
    held.stand = None
    if cornered:
        near = _within(snapshot, _known_hostiles(snapshot), destruction_use.GUARANTEED_RADIUS)
        if near:
            used = _destroy(policy, snapshot, near, CLEAR_SUFFIX)
            if used is not None:
                if target is not None and any(monster.index == target.index for monster in near):
                    held.last_seen = None  # healed and teleported away by the circle
                return used
        absorbed = cast(policy, snapshot, TELEPORTATION, TELEPORT_STAFF_REASON)
        if absorbed is not None:
            return absorbed
        if player.hp < player.max_hp:
            healed = _heal(policy, snapshot)
            if healed is not None:
                return healed
    step = _leave_step(policy, snapshot, target)
    if step is not None:
        key = policy._step_toward(snapshot, step)
        policy.last_reason = OUT_OF_LINE_REASON
        return key
    if player.hp < player.max_hp:
        healed = _heal(policy, snapshot)
        if healed is not None:
            return healed
    cleared = _clear_key(policy, snapshot, held)
    if cleared is not None:
        return cleared
    return _hold_key(policy, snapshot, held, bound="recall: the countdown")


def _leave_step(policy, snapshot, target) -> Position | None:
    """The first step of the shortest walk from a cell the target or a strong non-target
    (``shunned``) has a line of fire to (line_of_fire ``cell_exposed``) to one none has, never
    within ``TELEPORT_WITHIN`` of the target; None when the player's cell is out of every line
    or no such walk exists."""
    from collections import deque

    def exposed(cell) -> bool:
        return _leave_exposed(policy, snapshot, target, cell)
    here = snapshot.player.position
    if not exposed(here):
        return None
    avoid = _near_target(target.position) if target is not None else frozenset()
    veto = _battle_veto(policy, snapshot)
    parent = {here: None}
    queue = deque([here])
    while queue:
        position = queue.popleft()
        if position != here and not exposed(position):
            while parent[position] != here:
                position = parent[position]
            return position
        for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
            if (neighbour not in parent and neighbour not in veto and neighbour not in avoid
                    and game_distance(here, neighbour) <= LEAVE_STEP_REACH):
                parent[neighbour] = position
                queue.append(neighbour)
    return None


def _leave_exposed(policy, snapshot, target, cell: Position) -> bool:
    """``cell`` is in the target's line of fire or a strong non-target's (``_exposed``) while the
    leave's recall counts down: unlike the fight's walks, the target's own line is shunned too."""
    from hengbot import line_of_fire
    return ((target is not None and line_of_fire.cell_exposed(policy, snapshot, target, cell))
            or _exposed(policy, snapshot, cell))


def recall_permitted(policy, snapshot) -> bool:
    """The directive's recall cases on this floor (policy ``_quest_floor_exit_locked`` lets
    them through)."""
    return applies(policy, snapshot) and (
        angband_finale.quest_done(snapshot)
        or angband_finale.restore_mana_overspent(policy, snapshot)
        # Owner 2026-11-21 (LOCKED) 「100Fへ降りる前に巻物を補給する」 and its addition: with no
        # scroll and no absorbed staff charge left, recall and resupply (finale_prep in town).
        or teleports_out(policy, snapshot)
        # Supervisor 2026-12-31: no healing potion of either kind left (``heals_out``).
        or heals_out(policy, snapshot)
        # Owner 2026-11-21 (LOCKED) 「空腹で死ぬ前に帰還するように修正」: hungry with nothing to eat.
        or starving_out(policy, snapshot)
        # Coordinator 2026-12-12: no way to the target out of the strong non-targets' lines
        # (``_shut_out_key``).
        or shut_out(policy, snapshot)
        # Coordinator 2026-12-17 (stage b part 5): the Mana Storm finale with no cast left.
        or spell_out(policy, snapshot)
        # Coordinator 2026-12-21 (n1e-022-finale-hold-1221): the wait for a melt with the
        # absorbed Stone to Mud read at 0 twice (``melt_out``).
        or melt_out(policy, snapshot)
        or _melee_abort(policy, snapshot))


def melt_out(policy, snapshot) -> bool:
    """The battle waited for a melt (``_melt_reread_key``) and two wand lists read
    ``MELT_REREAD_GAME_TURNS`` or more game turns apart showed the absorbed Stone to Mud at 0,
    with no melt in hand now (a charged Stone to Mud wand in the pack is a melt: sealed_pocket
    ``can_melt``): the expedition recalls (Word of Recall, ``recall_permitted``), the absorbed
    charges come back off 99F/100F (the town's rest, me_inn_refill), and the finale's descent
    comes back.  The '5' wait is no rest (owner 2026-11-21 「99F 100Fでの休憩は許可していない」),
    and one charge takes up to about 1900 game turns out of a rest, past the hold's stationary
    bound (``FINALE_HOLD_MAX_DECISIONS``)."""
    from hengbot import sealed_pocket  # import cycle
    held = getattr(policy, MEMORY, None)
    return bool(held is not None and held.floor == snapshot.floor_key
                and len(getattr(held, "melt_zero_reads", ())) >= 2
                and not sealed_pocket.can_melt(policy, snapshot))


def spell_out(policy, snapshot) -> bool:
    """The SPELL style's MP short of one Mana Storm with no Restore Mana carried: no attack is
    left on this floor (the DEVICE's empty Rockets restore the same way), so the expedition
    recalls and resupplies (``recall_permitted``) and ``_storm_key`` teleports off the line."""
    if finale_style.finale_style(snapshot) != finale_style.SPELL:
        return False
    from hengbot import spell_finale  # import cycle
    return (spell_finale.mana_short(policy, snapshot)
            and _carried(snapshot, angband_finale.RESTORE_MANA) is None)


def _melee_abort(policy, snapshot) -> bool:
    """The melee style's abort lines (supervisor 2026-12-05, melee_finale_battle ``abort_due``)."""
    from hengbot import melee_finale_battle  # import cycle
    return melee_finale_battle.abort_due(policy, snapshot)


def starving_out(policy, snapshot) -> bool:
    """Hungry (the game's 「お腹が空いてきた」, before weak) with nothing the race can eat carried
    (policy ``_find_edible``: food, or for a MANA race a charged wand or staff), and no food wand
    to recharge or eat recharged (finale_recharge_food ``relief``, owner 2026-11-26 「魔力充填の
    巻物を10巻持っていき、空腹かつ3本とも空の場合のみ充填して食料とする」)."""
    from hengbot import finale_recharge_food
    return (snapshot.player.hungry and policy._find_edible(snapshot) is None
            and not finale_recharge_food.relief(policy, snapshot))


def _eat_key(policy, snapshot) -> str | None:
    """Hungry with something edible: eat, unless a hostile is within four cells while merely
    hungry (the starvation gate's rule, policy ``_starvation_near_hostiles``); weak or worse eats
    at once.  The battle answers above the survival ladder, so its gate's eat waited for a board
    the battle let pass: n1-b life-411 (Angband 100F, 2026-11-21 15:38-15:40) went hungry at turn
    11463702 and ate only at weak, 11464571."""
    from hengbot.item_reservation import reserved_item_command
    from hengbot.policy_constants import STARVING_FOOD_STATES
    player = snapshot.player
    if not player.hungry:
        return None
    food = policy._find_edible(snapshot)
    if food is None:
        return None
    if (player.food_state not in STARVING_FOOD_STATES
            and policy._starvation_near_hostiles(policy._physical_hostiles(snapshot))):
        return None
    policy.last_reason = EAT_REASON
    return reserved_item_command(policy, snapshot, "eat", food)


def _bank_food_key(policy, snapshot) -> str | None:
    """A MANA race (the Zombie: a wand or staff charge is +5000 food, cmd-item/cmd-eat.cpp
    exe_eat_charge_of_magic_device) below full eats a charge of a carried Wand of Wonder
    (finale_prep's food wands, magic_eater_devices ``is_staple_food``) while no hostile is within
    four cells: the food is kept in the stomach, where no monster's blow takes it.  Below full is
    under PY_FOOD_FULL (10000), so a charge never gorges (PY_FOOD_MAX 15000,
    player/digestion-processor.h).

    n1-c life-222 (Angband 100F, 2026-11-26 10:00-10:04, turns 12320309-12325001): the three food
    wands (24+24+23 charges) left the pack as 0 charges each to UN_POWER blows (「ザックからエネルギーが
    吸い取られた！」: 竜殺しの始祖『ミラーク』 at turn 12320596, ワープ・デーモン at 12324020, and at
    12324520), one meal of the 71 charges eaten; hungry at 12325001 with nothing to eat, the
    battle recalled (``starving_out``) with the Serpent last shown almost dead.  The character
    digested 5000 food in 4447 game turns (eaten 12320554, hungry again 12325001)."""
    from hengbot.item_reservation import reserved_item_command
    from hengbot.magic_eater_devices import is_staple_food
    from hengbot.policy_constants import FOOD_TYPE_MANA
    player = snapshot.player
    if player.food_type != FOOD_TYPE_MANA or player.food_state != "normal":
        return None
    from hengbot.finale_recharge_food import recharged
    # A wand the Scroll of Recharging refilled shows no charges (unidentified): food too.
    stacks = ([item for item in snapshot.inventory if is_staple_food(item) and item.charges > 0]
              or recharged(snapshot))
    if not stacks or policy._starvation_near_hostiles(policy._physical_hostiles(snapshot)):
        return None
    food = max(stacks, key=lambda item: item.charges)
    key = reserved_item_command(policy, snapshot, "eat", food)
    if key is not None:
        policy.last_reason = BANK_FOOD_REASON
    return key


# -- the rocket -------------------------------------------------------------------------

def _rocket_power(policy):
    return next((power for power, _row in me_device_attacks.held_powers(policy)
                 if power.ident == ROCKET), None)


def rocket_charges(policy, snapshot) -> int:
    return max(0, me_capability.charges(policy, snapshot, *ROCKET))


def fire_hp_holds(snapshot) -> bool:
    """「コストを払った後にHPが800ポイント残る」: the worst cost of the Powerful Activation."""
    from hengbot import me_powerful_activation
    player = snapshot.player
    return player.hp - me_powerful_activation.cost(player.level) >= FIRE_HP_AFTER_COST


def _rocket(policy, snapshot, target) -> str | None:
    power = _rocket_power(policy)
    if (power is None or rocket_charges(policy, snapshot) <= 0
            or not me_device_attacks.can_use_powers(snapshot)):
        return None
    return me_device_attacks.device_target_key(
        policy, me_device_attacks.powered(power), target.position, snapshot)


def _refill_worth(policy, snapshot) -> bool:
    """A Restore Mana's rocket refill lands whole (spells-status.cpp restore_mana: a power
    gains count / 3, 3 below ten, never past its count)."""
    from hengbot import restore_mana_target
    count = me_capability.count(policy, snapshot, *ROCKET)
    if count <= 0:
        return False
    return rocket_charges(policy, snapshot) <= count - restore_mana_target.uses_per_potion(count)


def _heal(policy, snapshot) -> str | None:
    """Owner 2026-11-20 Q3 「取り込んだ体力回復の方が優先度は上」: the absorbed Healing (a reliable
    staff or rod, me_absorbed_substitutes), else a carried Potion of Healing, else (coordinator
    2026-12-27: no Healing left is not no healing potion) a carried *Healing*."""
    from hengbot.me_absorbed_substitutes import item_cast_key
    key = item_cast_key(policy, snapshot, angband_finale.HEALING)
    if key is not None:
        policy.last_reason = ABSORBED_HEAL_REASON
        return key
    return (_quaff(policy, snapshot, angband_finale.HEALING, HEAL_REASON)
            or _quaff(policy, snapshot, angband_finale.STAR_HEALING, STAR_HEAL_REASON))


def _rod_list_fresh(policy, snapshot) -> bool:
    """The rod list was displayed on this game turn and no Restore Mana came after it
    (``rocket_list_fresh``'s mark): its rows are the rods' charges now."""
    entry = (getattr(policy, "_me_device_lists", None) or {}).get("rod")
    return (entry is not None and entry[0] == snapshot.turn
            and "rod" not in me_device_attacks.stale_kinds(policy))


def _restore_stats(policy, snapshot, held: Battle) -> str | None:
    """Owner 2026-11-21 「テレポート後の回復タイミングで能力値が減っていれば食べる。ただし取り込んだ全復活が
    残っている場合はそちらを優先する」: the absorbed Restoration with a charge, else a carried Mushroom
    of Restoring, else a carried Restore potion of a drained stat (``_restore_potion``).

    The charge is read from a rod list of this game turn: a remembered list is stale once time
    passes (n1-b life-411's 99F board, turn 7814111, held the rod list of 7813454), charging rows
    recharge and a cast spends one.  An older list is browsed first (``bC``, no game time:
    me_powers_refresh), once per turn, so a browse whose list never arrives falls to the mushroom."""
    from hengbot import me_capability, me_powers_refresh
    from hengbot.item_reservation import reserved_item_command
    from hengbot.me_absorbed_substitutes import RESTORATION, cast
    if (me_capability.has(policy, snapshot, *RESTORATION) and not _rod_list_fresh(policy, snapshot)
            and held.restoration_read != snapshot.turn and not snapshot.player.confused):
        held.restoration_read = snapshot.turn
        browse = "b" + me_powers_refresh.KIND_LETTER["rod"]
        policy.last_reason = me_powers_refresh.REFRESH_REASON
        policy._offer_execution(
            browse, producer="bookkeeping", work_id="finale-restoration-read",
            next_step="magic-eater.browse.send", arguments=("rod",),
            expected_effect="magic-eater-power-list-observed")
        return browse
    key = cast(policy, snapshot, RESTORATION, RESTORE_STATS_REASON) if _rod_list_fresh(
        policy, snapshot) else None
    if key is not None:
        return key
    mushroom = _carried(snapshot, angband_finale.RESTORING)
    if mushroom is not None:
        policy.last_reason = RESTORE_STATS_REASON
        return reserved_item_command(policy, snapshot, "eat", mushroom)
    return _restore_potion(policy, snapshot)


# The drained stats a carried Restore potion answers first: INT sets the Rocket's fail chance
# (cmd-magiceat.cpp: 3 points of fail per step of adj_mag_stat), CON the max HP.
RESTORE_POTION_FIRST = ("int", "con")


def _restore_potion(policy, snapshot) -> str | None:
    """The carried Restore potion of a drained stat, INT and CON first, when neither the absorbed
    Restoration nor a Mushroom of Restoring answers (as melee_finale_battle ``_restore_key``).

    n1-e life-013 (Angband 100F, 2026-12-17 11:04, death): INT drained 19 times over the fight
    (stat_use 146 at the start, 66 on 5216423, 18 at the death), 64 of its 226 Rockets failed
    against the 85% the fight began with; no Restoration rod and no mushroom, and the pack's
    Potion of Restore Intelligence was never drunk, since this recovery looked only at the rod
    and the mushroom."""
    from hengbot import casting_stat_drain  # import cycle
    # A drain that leaves INT's or CON's table index changes no figure: the potion waits for one that
    # lowers it (casting_stat_drain ``index_row``, supervisor 2026-12-27).
    player = snapshot.player
    drained = [stat for stat in player.drained_stats if stat not in RESTORE_POTION_FIRST
               or not casting_stat_drain.index_row(player, stat)["ready"]]
    order = [stat for stat in RESTORE_POTION_FIRST if stat in drained]
    order += [stat for stat in drained if stat not in RESTORE_POTION_FIRST]
    for stat in order:
        sval = RESTORE_POTION_SVAL_BY_STAT.get(stat)
        drink = None if sval is None else _quaff(
            policy, snapshot, (TVAL_POTION, sval), RESTORE_STATS_REASON)
        if drink is not None:
            return drink
    return None


def rocket_list_fresh(policy) -> bool:
    """The wand list the Rocket's uses are read from was shown since the last Restore Mana
    (me_device_attacks ``stale_kinds``).  n1-c life-217 (Angband 99F, 2026-11-21 12:59:06-08):
    the list was not read again after a Restore Mana, the Rocket kept reading short, and the
    recovery drank 22 of the owner's 「絶対に売ってはならない」 potions on consecutive boards."""
    return "wand" not in me_device_attacks.stale_kinds(policy)


def _restore_mana(policy, snapshot, *, empty: bool = False) -> str | None:
    """A Restore Mana when the fresh wand list shows the Rocket empty (``empty``, the fight's
    call) or short of a whole refill (``_refill_worth``); never on a list a quaff made stale.
    SPELL: one when the MP is below one Mana Storm (the board's MP needs no list)."""
    if finale_style.finale_style(snapshot) == finale_style.SPELL:
        from hengbot import spell_finale  # import cycle
        if not spell_finale.mana_short(policy, snapshot):
            return None
        return _quaff(policy, snapshot, angband_finale.RESTORE_MANA, RESTORE_MANA_REASON)
    if not rocket_list_fresh(policy):
        return None
    if not (empty or _refill_worth(policy, snapshot)):
        return None
    return _quaff(policy, snapshot, angband_finale.RESTORE_MANA, RESTORE_MANA_REASON)


# -- *Destruction* and the map --------------------------------------------------------

def _map_key(policy, snapshot) -> str | None:
    """「破壊を使用した後は周辺感知で地形把握する」: the absorbed map power's FLOOR occasion
    (me_powers, the after-destruction trigger), else a carried device (area_mapping)."""
    from hengbot import area_mapping, me_powers
    if not area_mapping.mapping_due(policy, snapshot):
        return None
    key = me_powers.power_key(policy, snapshot, me_powers.FLOOR, only=AFTER_DESTRUCTION)
    if key is None:
        key = area_mapping.after_destruction_key(policy, snapshot)
    return key


def _within(snapshot, monsters, radius) -> list:
    here = snapshot.player.position
    return [monster for monster in monsters if game_distance(here, monster.position) <= radius]


def _destroy(policy, snapshot, subjects, suffix, *, powerful=False, sure=False,
             retry=False, scroll=True) -> str | None:
    """destruction_use's use on ``subjects`` (its gates: a clear head, a floor it touches);
    ``sure``: destruction_use ``key``'s means that cannot fail this turn, the device's battle's
    scroll included (owner 2026-12-19 「破壊の巻物を決戦に持ち込み」); ``retry``: asked again after a
    failed cast (destruction_use ``retry_key``); ``scroll`` False: no scroll is a means."""
    subject_list = list(subjects)

    def in_range(_policy, _snapshot, _target):
        return bool(subject_list)
    # The melee finale's table carries *Destruction* scrolls (melee_finale_table SUPPLIES): read
    # one where no staff or absorbed power answers.  The device's battle reads none, as before.
    asked = dict(in_range=in_range, suffix=suffix, powerful=powerful,
                 scroll=scroll and not finale_style.device(snapshot), sure=sure)
    used = destruction_use.key(policy, snapshot, **asked)
    if used is None and retry:
        used = destruction_use.retry_key(policy, snapshot, **asked)
    return used


def uncovered(policy, snapshot) -> set:
    """The known floor cells no circle of the player's *Destruction* on this floor covers
    (area_mapping's record of the flashes, the sure radius)."""
    from hengbot import area_mapping
    centres = [centre for centre, _worst, _sure in area_mapping.circles(policy, snapshot)]
    return {position for position, grid in snapshot.grids.items()
            if grid.known and grid.passable
            and not any(destruction_use.in_sure_radius(snapshot, position, centre=centre)
                        for centre in centres)}


def sweep_goals(policy, snapshot, left=None) -> set:
    """The cells the next circle of the sweep goes to: the uncovered ones at least
    ``SWEEP_SPACING`` from every circle (Q10 「範囲をなるべく重ねない」), else every uncovered one
    (the gaps between the circles)."""
    from hengbot import area_mapping
    left = uncovered(policy, snapshot) if left is None else left
    centres = [centre for centre, _worst, _sure in area_mapping.circles(policy, snapshot)]
    spaced = {position for position in left
              if all(game_distance(position, centre) >= SWEEP_SPACING for centre in centres)}
    return spaced or set(left)


def _sweep_key(policy, snapshot, held: Battle) -> str | None:
    """The arrival sweep over the whole floor (owner 2026-11-20 Q10 「フロア全体を回る」), the
    target allowed in the circles."""
    mapped = _map_key(policy, snapshot)
    if mapped is not None:
        return mapped
    left = uncovered(policy, snapshot)
    if not left or not destruction_use.means_in_hand(
            policy, snapshot, scroll=not finale_style.device(snapshot)):
        held.phase = BATTLE
        return None
    goals = sweep_goals(policy, snapshot, left)

    def goal(position) -> bool:
        return position in goals
    here = snapshot.player.position
    if goal(here):
        used = _destroy(policy, snapshot, [here], SWEEP_SUFFIX)
        if used is not None:
            held.sweep_refusals = 0
            return used
        held.sweep_refusals += 1
        if held.sweep_refusals >= SWEEP_REFUSALS:
            held.phase = BATTLE
        return None
    step = policy._nearest_goal_step(snapshot, lambda grid: goal(grid.position))
    if step is None:
        held.phase = BATTLE
        return None
    key = policy._step_toward(snapshot, step)
    policy.last_reason = SWEEP_WALK_REASON
    return key


def _clear_key(policy, snapshot, held: Battle, *, suffix: str = CLEAR_SUFFIX) -> str | None:
    """「対象が破壊範囲内にいないとき、対象以外のあらゆるモンスターを破壊で排除する。」 under the owner's
    2026-11-23 answers (verbatim): 「テレパシーに映らなければ破壊を使って良い」 and 「普通の *破壊* だけ
    にする — 標的がテレパシーに映らない時は普通の *破壊* だけを撃ち、強力発動は使わない。即死の時の逃げは
    今までどおり。」

    The target within telepathy's reach on this board (shown, ``TELEPATHY_RANGE`` or nearer: what
    telepathy or sight shows): no *Destruction* at the others.  Otherwise (shown nowhere, or only by
    a detection farther than that): the ordinary *Destruction* only, radius 13 + randint0(5) <= 17
    (cmd-usestaff.cpp:282), inside telepathy's 20 (MAX_PLAYER_SIGHT, monster-update.cpp:433;
    Angband has no DARKNESS flag), so the target cannot be in the circle (a QUESTOR in it is healed
    to full and teleported away, spells-floor.cpp:284-287).  Never Powerful Activation's
    18 + randint0(5) <= 22 here: n1-b life-416 (Angband 99F, 2026-11-23) cast it 66 times with Oberon
    unshown, three of them with Oberon shown 21-22 cells from the cast within the next 15 boards.
    The 即死 escapes (threat_tiers, deep_teleport) are not this rung and are unchanged; the blast
    in the teleport's place has its own target test (``_escape_destruction_key``) and shares the
    rest (``_blast_others``)."""
    target = target_monster(snapshot)
    if target is not None and game_distance(snapshot.player.position, target.position) <= TELEPATHY_RANGE:
        return None
    return _blast_others(policy, snapshot, suffix)


def _blast_others(policy, snapshot, suffix: str, *, sure: bool = False) -> str | None:
    """The ordinary *Destruction* centred on the player when another monster than the target is
    within the sure radius (``_destroy``: destruction_use's means and gates), else None; the
    target's own test is the caller's.  ``sure``: only a *Destruction* that cannot fail this turn."""
    near = _within(snapshot, others(snapshot), destruction_use.GUARANTEED_RADIUS)
    if near:
        return _destroy(policy, snapshot, near, suffix, sure=sure)
    return None


# -- the stand (Stone to Mud) ------------------------------------------------------------

def _grid(snapshot, cell):
    return snapshot.grid_at(Position(*cell))


def _open(grid) -> bool:
    return grid is not None and grid.known and grid.passable and not grid.wall


def _walls_between(snapshot, stand: Stand, duds=frozenset()) -> list | None:
    """The cells between the stand and the aim that stop the Rocket (a wall, an unknown grid),
    nearest the stand first; None when one of them cannot be melted (a permanent wall, or one of
    ``duds``: a cell an earlier melt left unchanged, ``Battle.dud_melts``, which ``_battle_melt``
    never aims at again -- the same answer as the way around's ``_around_entry``)."""
    walls = []
    for k in range(stand.distance - 1, 0, -1):
        cell = (stand.aim[0] + stand.step[0] * k, stand.aim[1] + stand.step[1] * k)
        grid = _grid(snapshot, cell)
        if grid is not None and grid.known and getattr(grid, "permanent", False):
            return None
        if Position(*cell) in duds:
            return None
        if not _open(grid):
            walls.append(cell)
    return walls


def _stand_cell(policy, snapshot, cell: tuple, *, unshown: bool) -> bool:
    """The one test "a stand may be on ``cell``": an open cell the board shows; with ``unshown``
    also a cell the board does not show inside the outer wall, or a wall Stone to Mud melts (the
    way around, ``_around_way``, opens it on arrival).  ``_candidates`` draws stands by it and
    ``_stand_key`` keeps a held stand by it (``unshown``: a stand drawn so stays one until
    reached)."""
    from hengbot import retreat_enclosure  # import cycle
    grid = _grid(snapshot, cell)
    if _open(grid):
        return True
    if not unshown:
        return False
    if grid is None or not grid.known:
        return 0 < cell[0] < snapshot.height - 1 and 0 < cell[1] < snapshot.width - 1
    return retreat_enclosure.meltable(policy, snapshot, grid)


def _candidates(policy, snapshot, aim, *, unshown: bool = False) -> list:
    """The stands on the target's eight rays (an open cell the board shows).  ``unshown``: a cell
    the board does not show (or a wall Stone to Mud melts) may be one too -- the way around
    (``_around_way``) opens it on arrival -- for a board that shows no stand at all."""
    from hengbot import sealed_pocket  # import cycle
    charges = sealed_pocket.melt_charges(policy, snapshot)
    found = []
    for step in DIRECTIONS:
        for distance in range(ROCKET_RANGE, STAND_MIN_DISTANCE - 1, -1):
            cell = (aim[0] + step[0] * distance, aim[1] + step[1] * distance)
            if not _stand_cell(policy, snapshot, cell, unshown=unshown):
                continue
            stand = Stand(cell, aim, step, distance)
            walls = _walls_between(snapshot, stand, _duds(battle(policy, snapshot)))
            if walls is None or len(walls) > charges:
                continue
            # Owner 2026-11-21 (verbatim, an allowed simplification) 「必要なら問題の単純化のため、対象と
            # x軸かy軸を合わせて待ち、対象の動きを予測しやすくすると良い」: the target's row or column
            # first; then 「なるべく距離をとって」: the farthest, then the fewest walls.
            diagonal = step[0] != 0 and step[1] != 0
            found.append(((diagonal, -distance, len(walls)), stand))
    found.sort(key=lambda pair: pair[0])
    return [stand for _, stand in found]


def _choose_stand(policy, snapshot, aim) -> Stand | None:
    here = (snapshot.player.position.y, snapshot.player.position.x)
    held = battle(policy, snapshot)
    rays = _candidates(policy, snapshot, aim)
    candidates = [stand for stand in rays if (stand.cell, aim) not in held.refused]
    refused = len(rays) - len(candidates)
    if shunned(policy, snapshot):
        # Owner 2026-11-24 「射線を通さないように近づく」: no stand in a strong non-target's line.
        candidates = [stand for stand in candidates
                      if not _exposed(policy, snapshot, Position(*stand.cell))]
    exposed = len(rays) - refused - len(candidates)
    # Every candidate the walk reaches, best first: one search of the reachable cells, not a route
    # per candidate.  Owner 2026-11-24 (verbatim) 「周辺感知で状況を確認する。今回の場合は永久岩に
    # 阻まれていたので回り込む必要があった。」: the best rays may run into permanent rock (no melt
    # opens it, ``_walls_between``) or stand behind it; a stand around it is taken (n1-c life-221
    # Angband 100F 2026-11-24 07:18: only the six best were tried, none reached, and the battle
    # answered None beside the Serpent).
    # Owner 2026-11-26 (verbatim) 「距離を詰めすぎてテレポートで離れる動きがもったいない。位置関係が斜め
    # の時に頻発していたように見えるので、縦または横でサーペントとラインを合わせる動きを徹底することで
    # 改善しそう。」: of the stands the walk reaches, one at least ``STAND_SAFE_DISTANCE`` away first
    # (a nearer one is the 詰めすぎ itself), then the target's row or column, then the fewest steps
    # (the target closes in while the player walks), then the farthest.  The walk keeps out of the target's teleport distance
    # (``_reach_steps``).  n1-c life-222 (Angband 100F, 2026-11-26 03:11:04, turn 10185957-64): at
    # (2,113) the stand (10,127) beyond the Serpent at (6,119) was walked to; at (1,116), the
    # Serpent at (3,117), the teleport.  26 of the floor's 151 teleports were within distance 2.
    steps = _reach_steps(policy, snapshot, aim)
    reached = [stand for stand in candidates
               if stand.cell == here or Position(*stand.cell) in steps]
    if reached:
        def rank(stand):
            diagonal = stand.step[0] != 0 and stand.step[1] != 0
            return (stand.distance < STAND_SAFE_DISTANCE, diagonal,
                    steps.get(Position(*stand.cell), 0), -stand.distance)
        return min(reached, key=rank)
    reach = steps
    # None a walk reaches: the stand the cheapest way around reaches (``_around_way``).
    by_cell = {Position(*stand.cell): stand for stand in candidates}
    if not rays:
        # The board shows no stand on any ray (n1-c life-221 Angband 100F 2026-11-24 09:55: after
        # a restart the map memory was gone, the ground west of the vault unshown): the rays'
        # unshown cells and meltable walls are stands to reach and open (owner 2026-11-24
        # 「周辺感知で状況を確認する。…回り込む必要があった。」, the map first: ``_survey_key``).
        by_cell = {Position(*stand.cell): stand
                   for stand in _candidates(policy, snapshot, aim, unshown=True)
                   if not (shunned(policy, snapshot)
                           and _exposed(policy, snapshot, Position(*stand.cell)))}
    way = _around_way(policy, snapshot, by_cell)
    if way is not None:
        return by_cell[way[0]]
    # For the decision record: why no stand (the rays' cells within reach of the melts, those the
    # 先手 rule gave up, those in a strong non-target's line, and none of the rest reached).
    held.no_stand = (f"rays={len(rays)} refused={refused} exposed={exposed} "
                     f"unreached={len(candidates)} reach={len(reach)}")
    return None


def _reach_steps(policy, snapshot, aim) -> dict:
    """The steps of the battle's walk (``_stand_step``: every walker's veto, and with a strong
    non-target known no cell in its line of fire) to each cell it reaches on this board, keeping
    off the cells within ``TELEPORT_WITHIN`` of the target at ``aim`` (``_near_target``: standing on
    one is the teleport)."""
    from collections import deque
    from hengbot.item_reservation import decision_memo

    def compute():
        start = snapshot.player.position
        veto = _battle_veto(policy, snapshot) | _near_target(Position(*aim))
        guarded = bool(shunned(policy, snapshot))
        steps = {start: 0}
        queue = deque([start])
        while queue:
            position = queue.popleft()
            for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
                if (neighbour in steps or neighbour in veto
                        or (guarded and _exposed(policy, snapshot, neighbour))):
                    continue
                steps[neighbour] = steps[position] + 1
                queue.append(neighbour)
        return steps
    return decision_memo(policy, "angband_finale_battle.reach_steps", snapshot, tuple(aim), compute)


def _opens_line(policy, snapshot, stand: Position, wall: Position, target: Position) -> bool:
    """Melting ``wall`` would leave a line of fire from ``stand`` to the target where it is.

    The player's projection path (line_of_fire.player_projectable, project_path) with ``wall``
    read as open, within the spells' 18 grids (get_max_range).  The Rocket is aimed at the
    target's cell ('@y,x', me_device_attacks.device_target_key), so the line is any angle, not
    only the stand's ray; the target's spells see the player down the same path."""
    from hengbot import line_of_fire
    return line_of_fire.player_projectable(policy, snapshot, stand, target, opened=(wall,))


def _ray(cell: tuple, aim: tuple) -> tuple | None:
    """(step, distance) of the target's ray from ``aim`` through ``cell`` -- its row, column or
    diagonal, ``STAND_MIN_DISTANCE`` to ``ROCKET_RANGE`` away -- else None."""
    dy, dx = cell[0] - aim[0], cell[1] - aim[1]
    distance = max(abs(dy), abs(dx))
    if not (dy == 0 or dx == 0 or abs(dy) == abs(dx)):
        return None
    if not STAND_MIN_DISTANCE <= distance <= ROCKET_RANGE:
        return None
    return ((dy > 0) - (dy < 0), (dx > 0) - (dx < 0)), distance


def _battle_melt(policy, snapshot, cell: Position) -> str | None:
    """The battle's Stone to Mud aimed at ``cell`` (sealed_pocket ``melt_at_key``), noted for
    ``_note_dud_melt``; None for a cell an earlier melt left unchanged (``Battle.dud_melts``):
    a melt that did not change the board is never made again (a grid the board does not show,
    floor the beam crosses, or a wall it does not reach).

    A grid the board does not show is aimed at too (``unshown``): the battle's plans count such
    a grid as a wall to melt (the stand's ``_walls_between``, the way around ``_around_way``, the
    outflank's ``_melt_costs``), so the melt answers for the same grids.  n1-b life-427 (Angband
    99F, 2026-12-04 18:08, loop-detected): on the stand (10,25) on Oberon's row at (10,14), the
    stand's first wall (10,19) was a grid the dark room did not show; the melt was refused
    there and the stand was never opened."""
    from hengbot import sealed_pocket  # import cycle
    held = battle(policy, snapshot)
    if cell in _duds(held):
        return None
    key = sealed_pocket.melt_at_key(policy, snapshot, cell, MELT_REASON, unshown=True)
    if key is not None:
        held.melt_aim = (snapshot.turn, (cell.y, cell.x))
    return key


def _duds(held: Battle) -> set:
    """``Battle.dud_melts`` (a battle restored from an older checkpoint has none yet)."""
    return held.__dict__.setdefault("dud_melts", set())


def _note_dud_melt(snapshot, held: Battle) -> None:
    """The board after a battle melt (``Battle.melt_aim``): no wall melted (sealed_pocket
    MELTED_MESSAGES) and the aimed cell still not open -- the melt changed nothing, and that
    cell is a dud (``Battle.dud_melts``)."""
    from hengbot import sealed_pocket  # import cycle
    aim = getattr(held, "melt_aim", None)
    if aim is None or snapshot.turn <= aim[0]:
        return
    held.melt_aim = None
    cell = Position(*aim[1])
    melted = any(text in message for message in snapshot.messages
                 for text in sealed_pocket.MELTED_MESSAGES)
    if not melted and not _open(snapshot.grids.get(cell)):
        _duds(held).add(cell)


def _stand_step(policy, snapshot, goal: Position, aim) -> Position | None:
    """The first step of the walk to the stand ``goal`` that enters no cell within
    ``TELEPORT_WITHIN`` of the target at ``aim`` (``_reach_steps``'s walk), else None."""
    near = _near_target(Position(*aim))
    if goal in near:
        return None
    return _safe_step(policy, snapshot, lambda position: position == goal, avoid=near)


def _stand_key(policy, snapshot, held: Battle, target) -> str | None:
    """「なるべく距離をとって相対するように岩石溶解を使って射線を通す。可能なら相手の移動後に射線が通る
    ようにして、先手を取ること。」

    The stand is the one owner of the battle's destination while it is held: this answers a key
    for it, or drops it (``held.stand`` None) before answering None, so no later rung (the
    close-in, the approach) walks the player away from a stand this walks back to."""
    aim = (target.position.y, target.position.x)
    here = (snapshot.player.position.y, snapshot.player.position.x)
    stand = held.stand
    # Owner 2026-11-26 「縦または横でサーペントとラインを合わせる動きを徹底する」: on the way to a stand
    # the target shown elsewhere than the stand was drawn for (it closes in while the player walks)
    # keeps the stand while it is still on one of the target's rays ``STAND_SAFE_DISTANCE`` or
    # farther from it (re-aimed), else draws the stand again for where it is now.  n1-c life-222
    # (Angband 100F, 2026-11-26 03:09:27, turns 10183954-72): the stand (10,130) drawn for the
    # Serpent at (10,138) was walked to while it came to (10,132); the step onto the stand was
    # beside it, and the teleport.
    if (stand is not None and here != stand.cell and stand.aim != aim
            and not isinstance(target, LastSeen)):
        ray = _ray(stand.cell, aim)
        if ray is not None and ray[1] >= STAND_SAFE_DISTANCE:
            stand = held.stand = Stand(stand.cell, aim, ray[0], ray[1], stand.held)
        else:
            _give_up(snapshot, held, stand.cell, "off-ray")
            stand = held.stand = None
    # A held stand is kept while its cell may still be a stand (``_stand_cell``, the test that drew
    # it: a stand the way around reaches is an unshown cell or a meltable wall until the player
    # opens it).  n1-d life-013 (Angband 99F, 2026-12-18 11:23:36, loop-detected): the stand
    # (18,47) drawn on an unshown cell for Oberon at (18,29) was redrawn on every board because it
    # was not open; Oberon paced (18,29)<->(18,30), the redraw gave (18,47) and (18,48) in turn,
    # and the way around to each began with the other's step ('9'/'6' at (12,27)/(11,28)).
    if stand is None or not _stand_cell(policy, snapshot, stand.cell, unshown=True):
        if stand is not None:
            _give_up(snapshot, held, stand.cell, "not-a-stand-cell")
        held.no_stand = None
        stand = held.stand = _choose_stand(policy, snapshot, aim)
    if stand is None:
        return None
    if here != stand.cell:
        goal = Position(*stand.cell)
        step = _stand_step(policy, snapshot, goal, aim)
        if step is None:
            # No walk reaches the stand: the way around it (permanent rock never crossed).
            way = _around_way(policy, snapshot, {goal})
            held.around_refused = None
            moved = _around_move(policy, snapshot, way[1], target) if way is not None else None
            if moved is None:
                _give_up(snapshot, held, stand.cell,
                         held.around_refused if way is not None else "no-way-around")
                held.stand = None
            return moved
        key = policy._step_toward(snapshot, step)
        policy.last_reason = STAND_WALK_REASON
        return key
    ray = _ray(stand.cell, aim) if stand.aim != aim else None
    if ray is not None:
        # The target moved onto another ray of this stand: the walls are read toward it where it
        # stands.  n1-c life-221 (Angband 100F, 2026-11-24 14:47:05-11, loop-detected): on the
        # stand (26,55) drawn for (10,55), the Serpent shown at (26,50) 5 west, the walls toward
        # (10,55) were melted: Stone to Mud north at (22,55), a grid the board did not show, 47
        # times with nothing melted.  Off every ray the stand keeps its aim (the owner's 先手:
        # the last wall is melted while the target is off the ray, ``_stand_key`` below), and a
        # melt that changed nothing gives the stand up (``_battle_melt``).
        stand = held.stand = Stand(stand.cell, aim, ray[0], ray[1], stand.held)
    walls = _walls_between(snapshot, stand, _duds(held))
    if walls is None:
        _give_up(snapshot, held, stand.cell, "wall-not-meltable")
        held.stand = None
        return None
    if walls:
        if _opens_line(policy, snapshot, Position(*here), Position(*walls[0]), target.position):
            # 「可能なら相手の移動後に射線が通るようにして、先手を取ること」 (owner 2026-11-21, LOCKED:
            # 「溶かした時に先手を取られて何も出来ず離脱している場面が問題」): this melt would open the
            # line on the target where it stands, and the melt spends the turn -- the target acts
            # first on the open line.  The wall is kept while the target's own move may open a line
            # (then the hasted player fires first), and past LAST_WALL_HOLD the stand is given up,
            # never opened.
            if stand.held < LAST_WALL_HOLD:
                stand.held += 1
                return _hold_key(policy, snapshot, held, bound="last wall: LAST_WALL_HOLD boards")
            held.refused.add((stand.cell, aim))
            _give_up(snapshot, held, stand.cell, "last-wall-opens-line")
            held.stand = None
            return _stand_key(policy, snapshot, held, target)
        if _melt_exposes(policy, snapshot, Position(*walls[0])):
            # Owner 2026-11-24 「射線を通さないように」: this melt opens a strong non-target's line.
            held.refused.add((stand.cell, aim))
            _give_up(snapshot, held, stand.cell, "wall-melt-exposes")
            held.stand = None
            return _stand_key(policy, snapshot, held, target)
        stand.held = 0
        melted = _battle_melt(policy, snapshot, Position(*walls[0]))
        if melted is None:
            # No melt opens this wall from here (it did not change under an earlier melt, or no
            # beam reaches it): the stand is given up, never kept unanswered.  The stand owns
            # the walk while it is held (``_stand_key`` answers for it or drops it): kept here
            # with None, the close-in below stepped off it and the stand walk stepped back on
            # the next board.  n1-b life-427 (Angband 99F, 2026-12-04 18:08, loop-detected): at
            # the stand (10,25) the melt of its unshown first wall (10,19) was refused, the
            # close-in stepped '7' to (9,24) and the stand walk '3' back, 39 times broken by the
            # livelock's teleport (all 39 of the floor's Teleportation scrolls).
            held.refused.add((stand.cell, aim))
            _give_up(snapshot, held, stand.cell, "wall-melt-refused")
            held.stand = None
            return _stand_key(policy, snapshot, held, target)
        return melted
    if stand.held >= OPEN_STAND_WAIT:
        # Not drawn again for the target on this cell: the wait's bound would start over there.
        held.refused.add((stand.cell, aim))
        _give_up(snapshot, held, stand.cell, "open-wait-limit")
        held.stand = None
        return None
    stand.held += 1
    return _hold_key(policy, snapshot, held, bound="open stand: OPEN_STAND_WAIT boards")


# -- the board ------------------------------------------------------------------------------

def _safe(policy, snapshot) -> bool:
    """「安全が確保できたら」: no awake hostile in view."""
    return not any(monster.hostile and not monster.asleep for monster in snapshot.visible_monsters)


def _recover_key(policy, snapshot, held: Battle) -> str | None:
    """The recovery after a teleport: Restore Mana, the heal, the drained stats -- never a rest.

    Owner 2026-11-21 (verbatim, LOCKED) 「99F 100Fでの休憩は許可していない。薬や取り込んだ体力回復の杖
    などで回復する指示である。」 and 2026-11-26 「満タンにしてから行動するべき」: any deficit takes the
    absorbed Healing, else a Potion of Healing, else a *Healing* (``_heal``); with none left it goes
    on at once (no rest: the LOCKED line above).
    The rests it replaced were cut short by every telepathy-sensed monster's move (n1-b life-411
    Angband 99F 2026-11-21 13:59: 29 rests, 1041 -> 1111 HP, then loop-detected)."""
    if not _safe(policy, snapshot):
        return None
    restored = _restore_mana(policy, snapshot)
    if restored is not None:
        return restored
    player = snapshot.player
    if player.hp < player.max_hp:
        # Owner 2026-11-26 (verbatim) 「テレポート離脱後、HP800以上の時は回復せずに次の行動に移っている
        # のが気になる。取り込んだ体力回復などを使用して満タンにしてから行動するべき。攻撃機会の損失に
        # 繋がっている。」: the absorbed Healing, else a Potion of Healing, for any deficit, up to the
        # full HP.  n1-c life-222 (Angband 100F, 2026-11-26 03:09:27, turn 10183975): landed at
        # 1011/1103 HP, the battle went on at once; 67 of the floor's recoveries went on between
        # 800 and 50 short of full.
        # A potion heals 300 (quaff-effects.cpp hp_player(300)): a smaller deficit wastes part of
        # it, but the full HP comes first (the line above) when the absorbed Healing is charging.
        # n1-b life-460 (Angband 99F, 2026-12-19 05:05:05-08, turns 5774263-5774285): the Rod of
        # Healing (max 1) charging, 823-835 of 1020 HP, the battle walked on and died 05:05:23.
        healed = _heal(policy, snapshot)
        if healed is not None:
            return healed
    if player.drained_stats:
        restored_stats = _restore_stats(policy, snapshot, held)
        if restored_stats is not None:
            return restored_stats
    held.phase = BATTLE
    held.stand = None
    return None


def forbids_rest(policy, snapshot) -> bool:
    """Owner 2026-11-21 (LOCKED) 「99F 100Fでの休憩は許可していない」: no rest of any owner on a floor
    the battle holds (the dungeon ladder's rest and the emergency rest ask this)."""
    return applies(policy, snapshot)


def _approach_key(policy, snapshot, held: Battle) -> str | None:
    """「最後に対象をみた座標に向かって移動」.  A last-seen cell no walk reaches: toward the nearest
    exploration frontier closer to it than the player (a cell the board no longer shows, as after a
    *Destruction* forgot it: n1-b life-416 Angband 99F 2026-11-23 18:3x, Oberon last seen at
    (11,106) and the teleport's landing (6,46) on the far side of forgotten ground), else opened
    toward (the openers: the digger's route, else Stone to Mud, retreat_enclosure
    ``open_toward_key``), else along the line by walking and Stone to Mud (``_line_key``); only
    with none of these is it given up (the target is then ``lost`` and the floor searched)."""
    if held.last_seen is None:
        return None
    goal = Position(*held.last_seen)
    here = snapshot.player.position
    if here == goal:
        return None
    left = _left_cells(held, here)
    # Owner 2026-11-24 (verbatim) 「射線を通す近づき方をしたのが悪い。射線を通さないように近づくないし
    # 待つのがただしい」: with a strong non-target known (``shunned``) no step or melt of this walk
    # enters its line of fire; standing in one, the walk first steps out of it.  n1-b life-416
    # (Angband 100F, 05:24:27, seq 1214): at (9,25) the Serpent unseen (last seen (9,54)), the
    # Tarrasque in view at (9,40), the walk stepped '6' along row 9 into its line; its cold and
    # disenchantment breaths took 999 HP to 83.
    guarded = bool(shunned(policy, snapshot))
    if guarded and _exposed(policy, snapshot, here):
        out = _out_of_line_key(policy, snapshot, held)
        if out is not None:
            return out
    step = _route_step(policy, snapshot, lambda position: position == goal, avoid=left)
    if step is not None:
        held.shut_boards = 0
        key = policy._step_toward(snapshot, step)
        policy.last_reason = APPROACH_REASON
        return key
    distance = game_distance(here, goal)

    def frontier(position) -> bool:
        grid = snapshot.grids.get(position)
        return (grid is not None and game_distance(position, goal) < distance
                and policy._is_frontier(snapshot, grid))
    if guarded:
        first = _safe_step(policy, snapshot, frontier, avoid=left)
    else:
        route = policy._nearest_goal_route(
            snapshot, lambda grid: game_distance(grid.position, goal) < distance
            and policy._is_frontier(snapshot, grid))
        first = route.first_step if route is not None and route.first_step not in left else None
    if first is not None:
        held.shut_boards = 0
        key = policy._step_toward(snapshot, first)
        policy.last_reason = APPROACH_REASON
        return key
    from hengbot import quest_target_search, retreat_enclosure  # import cycle
    # The openers walk and melt by routes of their own, which no line of fire is asked of: with
    # a strong non-target known they are not asked (the line below asks each step and melt).
    opened = None if guarded else retreat_enclosure.open_toward_key(
        policy, snapshot, quest_target_search.walkable_cells(policy, snapshot), {goal})
    if opened is not None:
        return opened
    # The openers' routes run over known grids only; a last-seen cell in forgotten ground is
    # reached along the line instead (``_line_key``; owner 2026-11-21 「岩石溶解の消費量は問題では
    # ない」).  n1-b life-416 (Angband 99F, 2026-11-23 21:08, seq 204): at (3,62), Oberon last seen
    # at (11,120) beyond ground the *Destruction*s had forgotten, the cell was dropped and the floor
    # searched from x 16-63 until it was regenerated without him.
    line = _line_key(policy, snapshot, goal, avoid=left)
    if line is not None:
        held.shut_boards = 0
        return line
    if guarded:
        # The way around the strong non-targets' lines with Stone to Mud (``_around_way``: a melt
        # costs more than a step, no cell in their lines, no permanent rock), the walk's left cells
        # kept off.  n1-d life-008 (Angband 99F, 2026-12-12 00:07:12-00:09:45, stationary
        # :exhausted:angband-finale:hold): after the escape from Oberon's summoned dragons the
        # walk east of Fiona's line of fire stopped at (9,107), Oberon last seen at (11,67) beyond
        # her; the greedy line (``_line_key``) steps only nearer, every nearer cell was in her
        # line, and the battle held 1290 boards.
        way = _around_way(policy, snapshot, {goal}, avoid=left)
        moved = (_around_move(policy, snapshot, way[1], LastSeen(goal), reason=APPROACH_REASON)
                 if way is not None else None)
        if moved is not None:
            held.shut_boards = 0
            return moved
        return _shut_out_key(policy, snapshot, held)
    # Only with no way at all (no melt in hand, blind or confused, every nearer neighbour a
    # permanent or worn-out wall) is the cell given up; the case is kept for the decision record.
    # A melt read as none from an old wand list is read again first (``_melt_reread_key``): n1-e
    # life-022 (Angband 99F, 2026-12-21 19:55) dropped (9,116) as "no-melt" and lapped the floor.
    reread = _melt_reread_key(policy, snapshot)
    if reread is not None:
        return reread
    held.dropped =(snapshot.turn, held.last_seen, _line_refusal(policy, snapshot))
    held.last_seen = None
    return None


def _shut_out_key(policy, snapshot, held: Battle) -> str | None:
    """No way to the last-seen cell keeps out of the strong non-targets' lines of fire, the way
    around with Stone to Mud included: wait out of their lines (``_out_of_line_key``, the full
    detection asked again every ``SHUN_DETECT_EVERY`` boards), and once more than
    ``SHUN_DETECT_EVERY`` such boards ran in a row -- one detection asked again in them, with no
    way shown -- the leave is decided: Word of Recall (``shut_out`` in ``recall_permitted``),
    never a hold without end.

    Coordinator 2026-12-12 (the finale loop 「テレポートで離脱して繰り返す」: after the escape the
    battle re-engages or takes another owned action; when none is possible a decided leave, not a
    hold).  The target is not coming: a QUESTOR the player cannot see does not seek a player
    across the floor in a line, and the strong non-target's lines are its own to keep (owner
    2026-11-24 「射線を通さないように近づくないし待つ」).  n1-d life-008 (Angband 99F, 2026-12-12
    00:07:12-00:09:45): Fiona stayed on (1,92)/(2,91) for 3700 game turns, 129 detections changed
    nothing, Oberon never came, and the stationary bound stopped the run."""
    held.shut_boards += 1
    if shut_out(policy, snapshot):
        if recall_permitted(policy, snapshot):
            recall = _recall(policy, snapshot)
            if recall is not None:
                held.recall_why = _recall_record(policy, snapshot)
                return recall
    # The count above ends this wait; past it, with no recall read, the hold is counted.
    bound = None if shut_out(policy, snapshot) else "shut-out: SHUN_DETECT_EVERY boards"
    out = _out_of_line_key(policy, snapshot, held, bound=bound)
    return out if out is not None else _wait_key(policy, snapshot, held, bound=bound)


def shut_out(policy, snapshot) -> bool:
    """The leave ``_shut_out_key`` decided on this floor: more than ``SHUN_DETECT_EVERY`` boards
    in a row with no way out of the strong non-targets' lines (``Battle.shut_boards``), and the
    target still shown nowhere (shown, the fight answers and the count starts again)."""
    held = getattr(policy, MEMORY, None)
    return bool(held is not None and held.floor == snapshot.floor_key
                and getattr(held, "shut_boards", 0) > SHUN_DETECT_EVERY
                and target_monster(snapshot) is None)


def _left_cells(held: Battle, here: Position) -> frozenset:
    """The cells the walk to the last-seen cell has stood on and left (``Battle.trail``), with
    ``here`` noted; a new last-seen cell starts a new trail.

    Owner 2026-11-13 「交互に逆へ歩くループは根から防ぐ」: the walk's rungs disagree from one cell to
    the next -- the frontier walk's route is drawn anew on each board under the walk vetoes of
    that board, and ``_line_key`` steps only nearer -- so no step of the walk enters a cell it
    left.  Every step enters a new cell, so the walk cannot cycle.  n1-b life-416 (Angband 100F,
    2026-11-24 04:34:47-59, seq 4979-4987, loop-detected): at (10,27), 65 from the Serpent's
    last-seen (10,92), the frontier route to (13,55) stepped '1' to (11,26); there no route was
    drawn and the line stepped '9' back to (10,27), eight times."""
    cell = (here.y, here.x)
    if held.trail_goal != held.last_seen:
        held.trail_goal, held.trail = held.last_seen, set()
    held.trail.add(cell)
    return frozenset(Position(y, x) for y, x in held.trail if (y, x) != cell)


def _line_refusal(policy, snapshot) -> str:
    """Why ``_line_key`` found no step (the decision record's ``dropped``)."""
    from hengbot import sealed_pocket  # import cycle
    player = snapshot.player
    if player.blind or player.confused:
        return "blind-or-confused"
    if not sealed_pocket.can_melt(policy, snapshot):
        return "no-melt"
    return "no-nearer-cell"


def _line_key(policy, snapshot, goal: Position, *, keep: int = 0, target=None,
              avoid=frozenset()) -> str | None:
    """One step along the line toward ``goal`` where no walk reaches it: the walkable neighbour
    nearest to it, else Stone to Mud aimed at the nearest known wall (a beam melts the adjacent
    wall), each strictly nearer to ``goal`` than the player and no nearer than ``keep`` (the
    target's teleport distance stays outside it).  With ``target``, a melt that would open the line
    of fire on it where it stands is not made (``_opens_line``, owner 2026-11-21 LOCKED
    「溶かした時に先手を取られて何も出来ず離脱している場面が問題」).  Every step is nearer, so the
    approach never turns back on itself; None when no neighbour qualifies."""
    from hengbot import retreat_enclosure  # import cycle
    here = snapshot.player.position
    distance = game_distance(here, goal)
    if distance <= keep:
        return None
    walkable = set(policy._walkable_neighbors(snapshot, here, allow_damaging=False))
    guarded = bool(shunned(policy, snapshot))
    options = []
    for dy, dx in DIRECTIONS:
        cell = Position(here.y + dy, here.x + dx)
        nearer = game_distance(cell, goal)
        if nearer >= distance or nearer < keep:
            continue
        # Equal game distances (its halved minor axis) are told apart by the straight line.
        line = (goal.y - cell.y) ** 2 + (goal.x - cell.x) ** 2
        if cell in walkable:
            # A cell the walk left (``_left_cells``), one a weapon warning was refused on, or one in
            # a strong non-target's line of fire (``_exposed``, owner 2026-11-24
            # 「射線を通さないように近づく」).
            if (cell not in avoid and not policy._warning_step_refused(snapshot, cell)
                    and not (guarded and _exposed(policy, snapshot, cell))):
                options.append((nearer, line, 0, cell.y, cell.x))
            continue
        grid = snapshot.grids.get(cell)
        if grid is not None and grid.known and retreat_enclosure.meltable(policy, snapshot, grid):
            options.append((nearer, line, 1, cell.y, cell.x))
    for _nearer, _line, melt, y, x in sorted(options):
        cell = Position(y, x)
        if not melt:
            policy.last_reason = APPROACH_REASON
            return policy._step_toward(snapshot, cell)
        if target is not None and _opens_line(policy, snapshot, here, cell, target.position):
            continue
        if guarded and _melt_exposes(policy, snapshot, cell):
            continue
        key = _battle_melt(policy, snapshot, cell)
        if key is not None:
            return key
    return None


def _detect_key(policy, snapshot, held: Battle) -> str | None:
    """Owner 2026-11-23 「着いた所で全感知し見えなければ最後の位置へ歩く」: once where a teleport landed
    and once on reaching the last-seen cell, the full detection while the target is shown nowhere:
    the absorbed Detection (else Detect Evil for an EVIL target), else a carried Rod of Detection or
    Staff of Detect Evil.  With none to use the walk goes on."""
    from hengbot import area_mapping, hunt_target, quest_target_search  # import cycle
    from hengbot.item_reservation import reserved_item_command
    from hengbot.me_absorbed_substitutes import DETECTION, cast
    held.detect_due = False
    race = angband_finale.target_race(snapshot)
    flags = hunt_target.race_flags(policy, race) if race is not None else frozenset()
    for ident, effect in zip(DETECTION, ("detect-all", "detect-evil")):
        if not hunt_target.REVEALS[effect](flags):
            continue
        key = cast(policy, snapshot, ident, DETECT_REASON)
        if key is not None:
            return key
    if not area_mapping.device_usable_now(policy, snapshot):
        return None
    for (tval, sval), (kind, effect) in quest_target_search.CARRIED_DETECTION.items():
        item = next((each for each in snapshot.inventory
                     if (each.tval, each.sval) == (tval, sval)), None)
        if (item is None or not hunt_target.REVEALS[effect](flags)
                or not area_mapping.device_ready(item, kind)):
            continue
        key = reserved_item_command(policy, snapshot, kind, item)
        if key is not None:
            policy.last_reason = DETECT_REASON
            return key
    return None


def _lost_key(policy, snapshot) -> str | None:
    """「感知で回る」 (owner 2026-11-21) inside the battle: the target shown nowhere and no last-seen
    cell kept, the quest search's lap with its detections (their spacing or a cast stop, me_powers
    ``hunt-target-unseen``; a carried one, quest_target_search ``detection_key``), and once that lap
    covered the floor without the target, the stairs that regenerate it.  Never the generic
    exploration, search or wander (owner 2026-11-23, the 99F waste: 89% of the floor's time)."""
    from hengbot import me_powers, quest_target_search  # import cycle
    if not lost(policy, snapshot):
        return None
    if quest_target_search.finale_swept(policy, snapshot):
        return policy._town_producer_entry(
            "_start_kill_quest_regeneration", lambda: policy._start_kill_quest_regeneration(snapshot))
    power = me_powers.power_key(policy, snapshot, me_powers.FLOOR, only="hunt-target-unseen")
    if power is not None:
        return power
    carried = quest_target_search.detection_key(policy, snapshot)
    if carried is not None:
        return carried
    looped = quest_target_search.loop_key(policy, snapshot)
    if looped is not None:
        battle(policy, snapshot).hurt_holds = None  # the search goes on: no hold in a row
    return looped if looped is not None else pocket_key(policy, snapshot, melts_answer=False)


def pocket_key(policy, snapshot, *, melts_answer: bool = True) -> str | None:
    """The way out of a region no walk leaves (sealed_pocket ``sealed_region``, or below) with no Stone to
    Mud left, else None.

    Coordinator 2026-12-27 (decision A): the ordinary *Destruction* at the player, by the battle's
    own means and order but the scroll (``_destroy``) -- destroy_area (spells-floor.cpp) turns about half of the
    circle's grids to floor, and permanent rock stays -- so the fight goes on with the Teleportation
    kept for its escapes (the owner's order 「*破壊*>テレポートアウェイ>戦闘」); a failed cast is cast
    again (destruction_use ``retry_key``).  With no such means usable, or the target shown inside
    the circle (``_escape_destruction_key``'s test, within ``WORST_RADIUS``), the battle's own
    Teleportation (owner 2026-11-05 「*破壊*後全方位壁なら岩石溶解で脱出」, the teleport where it
    cannot): the one case a sealed pocket reads the battle's scroll (``keeps_scrolls``).

    ``melts_answer``: a Stone to Mud charge in hand leaves the board to the battle's melts; False
    for an asker whose melts already answered None.  An absorbed list that may have charged again
    is read first (``_melt_reread_key``).

    n1-a life-550 (Angband 99F, 2026-12-27 20:16-20:20, loop-detected twice): the teleport landed
    in the five-cell pocket (1,51) (1,52) (2,52) (2,53) (3,51) with five empty Wands of Stone to
    Mud, 20 staff charges of *Destruction* and the realm spell; the last-seen cell was dropped
    ("no-melt") and the search lap circled the pocket until the loop detector stopped the run.

    A region is closed too where the search has proved it by walking: the target shown nowhere and
    a whole lap ended with part of the floor out of its reach (quest_target_search
    ``closed_by_walking``).  n1-a life-550 (Angband 99F, 2026-12-28 07:19:16-07:19:23, loop-detected): the battle's own
    *Destruction* at (3,43) left eight floor cells the lap walked and a ninth, (8,43), beside
    (8,44), (9,42) and (9,43), which the flash had forgotten.  Unknown ground leads on for
    ``sealed_region``, but no walk of this floor goes to it (the lap walks known floor only, and
    the generic exploration is not asked here, ``_lost_key``), so the lap went round again and
    again.  The unknown ground alone is no test: every *Destruction* forgets the ground round the
    player's light, and that test would cast again on each flash board."""
    from hengbot import quest_target_search, sealed_pocket  # import cycle
    target = target_monster(snapshot)
    if (not applies(policy, snapshot) or snapshot.player.recalling
            or (melts_answer and sealed_pocket.melt_charges(policy, snapshot) > 0)
            or not (sealed_pocket.sealed_region(policy, snapshot) is not None
                    or target is None and quest_target_search.closed_by_walking(policy, snapshot))):
        return None
    reread = _melt_reread_key(policy, snapshot)
    if reread is not None:
        return reread
    held, here = battle(policy, snapshot), snapshot.player.position
    out = None
    if target is None or game_distance(here, target.position) > destruction_use.WORST_RADIUS:
        out = _destroy(policy, snapshot, [here], POCKET_SUFFIX, retry=True, scroll=False)
    if out is None:
        out = _teleport_away(policy, snapshot, held, target, rule="sealed-pocket")
    if out is not None:
        # This is the leave: the guard's escalation asks no second one on this board
        # (pingpong_guard ``after_ladder``), as sealed_pocket ``_spend_melt``.
        policy._nav_exhausted = False
        policy._nav_stall_count = 0
    return out


def _fight_key(policy, snapshot, held: Battle, target) -> str | None:
    from hengbot import haste_read, line_of_fire, resist_potion, speed_dose
    if not haste_read.hasted(policy, snapshot):
        dose = speed_dose.key(policy, snapshot, HASTE_REASON)
        if dose is not None:
            return dose
    if not resist_potion.covered_against_shown(policy, snapshot):
        drink = resist_potion.quaff_key(policy, snapshot, RESIST_REASON)
        if drink is not None:
            return drink
    # Mana Storm only down a line the board shows (coordinator 2026-12-27; ``player_line_shown``):
    # else the stand, the close-in and the wait below, which bring the line's grids into the board.
    # No Restore Mana is drunk for a cast not made (``_storm_key``).
    if (line_of_fire.player_reaches(policy, snapshot, target)
            and (finale_style.finale_style(snapshot) != finale_style.SPELL
                 or line_of_fire.player_line_shown(policy, snapshot, target))):
        return _shot_key(policy, snapshot, held, target)
    # The target's own line is the tactic's (the stand, 先手); a strong non-target's is never
    # entered (owner 2026-11-24 「射線を通さないように近づくないし待つ」, 「サーペントには射線を通さなければ
    # ならない。混同しないように注意」): standing in one, step out of it first.
    guarded = bool(shunned(policy, snapshot))
    if guarded and _exposed(policy, snapshot, snapshot.player.position):
        out = _out_of_line_key(policy, snapshot, held)
        if out is not None:
            return out
    if held.stand is None:
        resurveyed = _resurvey_key(policy, snapshot, held, target)
        if resurveyed is not None:
            return resurveyed
    stood = _stand_key(policy, snapshot, held, target)
    if stood is not None:
        _end_stalemate(held)
        return stood
    # Owner 2026-11-24 「離れて出口側へ回って待つ」: a plan drawn answers before the close-in, which
    # would walk back toward the enclosed target.
    if held.blast:
        blasted = _stalemate_destruction_key(policy, snapshot, held, target)
        if blasted is not None:
            return blasted
    if held.outflank is not None:
        flanked = _outflank_key(policy, snapshot, held, target)
        if flanked is not None:
            return flanked
    pocket = pocket_key(policy, snapshot)
    if pocket is not None:
        return pocket
    closed = _close_in_key(policy, snapshot, target)
    if closed is not None:
        held.still = held.hurt_holds = None
        return closed
    # Owner 2026-11-24 「周辺感知で状況を確認する」: no stand and no nearer cell -- map the ground
    # around (the absorbed map, else a carried device or scroll) where no map of this floor covers
    # the player yet; the stand is chosen again on the mapped board.
    # Not again where the battle's own map was cast (``_surveyed_near``): n1-c life-221 (Angband
    # 100F, 2026-11-24 11:02:55) mapped at (42,48) after the map at (41,48).
    surveyed = None if _surveyed_near(snapshot, held) else _survey_key(policy, snapshot)
    if surveyed is not None:
        _note_survey(snapshot, held)
        return surveyed
    flanked = _stalemate_key(policy, snapshot, held, target)
    if flanked is not None:
        return flanked
    # The stalemate's own count bounds its boards up to its answer (``Battle.still``); the refusals
    # after it are the hold's (``_hurt_hold_key``: "The count starts at the refusal").
    bound = ("stalemate: STALEMATE_BOARDS boards"
             if held.still is not None and not held.blast else None)
    if guarded:
        out = _out_of_line_key(policy, snapshot, held, bound=bound)
        if out is not None:
            return out
    return _wait_key(policy, snapshot, held, bound=bound)


def _shot_key(policy, snapshot, held: Battle, target) -> str | None:
    """The attack where the player's line reaches the target: the style's provider (the one seam
    of the attack; the stand, the lines, the distances and the retreat are the battle's own).
    DEVICE: the powered Rocket (Restore Mana when it is empty, the heal to 800 + its HP cost
    first); SPELL: Mana Storm (``_storm_key``)."""
    if finale_style.finale_style(snapshot) == finale_style.SPELL:
        return _storm_key(policy, snapshot, held, target)
    if rocket_charges(policy, snapshot) <= 0:
        return _restore_mana(policy, snapshot, empty=True)
    if not fire_hp_holds(snapshot):
        # Owner 2026-11-20 Q3: the heal outside the *Healing* rule (absorbed first) raises the
        # HP to the shot's 800 + cost.
        return _heal(policy, snapshot)
    held.stand = None
    _end_stalemate(held)
    return _rocket(policy, snapshot, target)


def _storm_key(policy, snapshot, held: Battle, target) -> str | None:
    """The SPELL provider (owner 2026-12-16 「最終戦を魔力の嵐で戦う」): Mana Storm from the fourth
    book at the target's cell (fire_ball to a grid, as the Rocket's).  The cast command is
    refused while blind, without light or confused (cmd-spell.cpp:948, :959): a Potion of
    Healing cures blindness and confusion (spells-status.cpp cure_critical_wounds).  Never cast
    with less MP than the cost: a Restore Mana first.  No HP cost, so no 800 + cost heal."""
    from hengbot import realm_spells, spell_finale  # import cycle
    if realm_spells.cast_blocked(policy, snapshot):
        return _heal(policy, snapshot)
    if spell_finale.mana_short(policy, snapshot):
        restored = _quaff(policy, snapshot, angband_finale.RESTORE_MANA, RESTORE_MANA_REASON)
        if restored is not None:
            return restored
        # No Restore Mana left (``spell_out``): the leave is decided (Word of Recall in
        # ``recall_permitted``); this board is in the target's line with no attack, so the
        # battle's teleport leaves it while the recall counts down.
        return _teleport(policy, snapshot)
    key = spell_finale.storm_key(policy, snapshot, target.position)
    if key is None:
        return None
    held.stand = None
    _end_stalemate(held)
    policy.last_reason = spell_finale.STORM_REASON
    return key


def _near_target(aim: Position) -> frozenset:
    """The cells within ``TELEPORT_WITHIN`` of ``aim``: standing on one is the teleport's
    「対象が距離2より近づいたとき」, so no walk of the outflank enters one."""
    span = TELEPORT_WITHIN + 1
    cells = (Position(aim.y + dy, aim.x + dx)
             for dy in range(-span, span + 1) for dx in range(-span, span + 1))
    return frozenset(cell for cell in cells if game_distance(cell, aim) <= TELEPORT_WITHIN)


def _ground(policy, snapshot, avoid: frozenset) -> frozenset:
    """The cells the battle's walks reach (``_reach``) keeping off ``avoid`` on the way."""
    from collections import deque
    start = snapshot.player.position
    veto = _battle_veto(policy, snapshot)
    guarded = bool(shunned(policy, snapshot))
    seen = {start}
    queue = deque([start])
    while queue:
        position = queue.popleft()
        for neighbour in policy._walkable_neighbors(snapshot, position, allow_damaging=False):
            if (neighbour in seen or neighbour in veto or neighbour in avoid
                    or (guarded and _exposed(policy, snapshot, neighbour))):
                continue
            seen.add(neighbour)
            queue.append(neighbour)
    return frozenset(seen)


def _enclosure_flood(snapshot, aim: Position) -> dict:
    """The target's way out: its steps from ``aim`` to each cell, over every cell but a known
    permanent wall and the outer wall.  The Serpent of Chaos is KILL_WALL (MonraceDefinitions id
    862): a granite wall or a grid the board does not show is on its way; no monster crosses
    permanent rock (monster-move.cpp: KILL_WALL breaks no PERMANENT wall)."""
    from collections import deque
    steps = {aim: 0}
    queue = deque([aim])
    while queue:
        position = queue.popleft()
        for dy, dx in DIRECTIONS:
            cell = Position(position.y + dy, position.x + dx)
            if (cell in steps or not 0 < cell.y < snapshot.height - 1
                    or not 0 < cell.x < snapshot.width - 1):
                continue
            grid = snapshot.grids.get(cell)
            if grid is not None and grid.known and getattr(grid, "permanent", False):
                continue
            steps[cell] = steps[position] + 1
            queue.append(cell)
    return steps


def _enclosure_box(snapshot, aim: Position) -> tuple | None:
    """(top, left, bottom, right) of the permanent rock around the target: the bounds of the
    8-connected permanent walls (the floor's outer wall left out) that touch ``aim`` or a cell next
    to it; None when none does.  A vault's permanent walls are one such piece."""
    from collections import deque
    def permanent(cell) -> bool:
        grid = snapshot.grids.get(cell)
        return (grid is not None and grid.known and getattr(grid, "permanent", False)
                and 0 < cell.y < snapshot.height - 1 and 0 < cell.x < snapshot.width - 1)
    seeds = [Position(aim.y + dy, aim.x + dx) for dy, dx in DIRECTIONS]
    seen = {cell for cell in seeds if permanent(cell)}
    if not seen:
        return None
    queue = deque(seen)
    while queue:
        position = queue.popleft()
        for dy, dx in DIRECTIONS:
            cell = Position(position.y + dy, position.x + dx)
            if cell not in seen and permanent(cell):
                seen.add(cell)
                queue.append(cell)
    return (min(cell.y for cell in seen), min(cell.x for cell in seen),
            max(cell.y for cell in seen), max(cell.x for cell in seen))


def _inside(box, cell: Position) -> bool:
    return box is not None and box[0] <= cell.y <= box[2] and box[1] <= cell.x <= box[3]


def _enclosure_exit(snapshot, aim: Position, ground: frozenset, steps: dict) -> Position | None:
    """Where the target comes out: on its shortest way to the player (``_enclosure_flood``'s
    steps, back from the player), the first cell from the target that is on the player's ground
    (``_ground``) or outside the permanent rock around it (``_enclosure_box``).

    The box: n1-c life-221 (Angband 100F, 2026-11-24 13:02, after the restart) knew only the ten
    floor cells around the player -- the map (map_area) remembers walls, not floors, and the
    restart kept no memory of the floors walked before -- so the vault's south corridor (58,55)
    was no ground cell, and the first ground cell of the way was (43,47) beside the player."""
    here = snapshot.player.position
    if here not in steps:
        return None
    way = [here]
    while steps[way[-1]] > 0:
        cell = way[-1]
        before = [Position(cell.y + dy, cell.x + dx) for dy, dx in DIRECTIONS]
        before = [each for each in before if steps.get(each) == steps[cell] - 1]
        way.append(min(before, key=lambda each: (each.y, each.x)))
    box = _enclosure_box(snapshot, aim)
    for cell in reversed(way[:-1]):
        if cell in ground or (box is not None and not _inside(box, cell)):
            return cell
    return None


def _melt_costs(policy, snapshot, avoid: frozenset) -> tuple[dict, dict]:
    """(cost, parent) of the cheapest way from the player to each cell, as ``_around_way`` counts
    it -- a step 1, a wall Stone to Mud melts ``AROUND_MELT_COST`` -- but a grid the board does not
    show ``OUTFLANK_UNSHOWN_COST``: after the map (map_area remembers the walls, not the floors) an
    unshown grid beside the remembered walls is floor, walked, not melted; never a permanent wall, the outer wall, a cell of every walker's veto
    or of ``avoid``, nor (with a strong non-target known) a cell in its line of fire."""
    import heapq
    from hengbot import retreat_enclosure  # import cycle
    here = snapshot.player.position
    guarded = bool(shunned(policy, snapshot))
    veto = _battle_veto(policy, snapshot)
    walkable = {}
    best = {here: 0}
    parent = {}
    heap = [(0, here.y, here.x)]
    while heap:
        cost, y, x = heapq.heappop(heap)
        position = Position(y, x)
        if cost > best.get(position, cost):
            continue
        if position not in walkable:
            walkable[position] = set(policy._walkable_neighbors(snapshot, position,
                                                                allow_damaging=False))
        for dy, dx in DIRECTIONS:
            cell = Position(y + dy, x + dx)
            if (cell in veto or cell in avoid or not 0 < cell.y < snapshot.height - 1
                    or not 0 < cell.x < snapshot.width - 1):
                continue
            grid = snapshot.grids.get(cell)
            if grid is not None and grid.known and getattr(grid, "permanent", False):
                continue
            if cell in walkable[position]:
                step = 1
            elif grid is not None and _open(grid):
                continue  # an open cell no walk enters (a monster, damaging ground)
            elif grid is None or not grid.known:
                step = OUTFLANK_UNSHOWN_COST
            elif retreat_enclosure.meltable(policy, snapshot, grid):
                step = AROUND_MELT_COST
            else:
                continue
            if guarded and _exposed(policy, snapshot, cell):
                continue
            if cost + step < best.get(cell, cost + step + 1):
                best[cell] = cost + step
                parent[cell] = position
                heapq.heappush(heap, (cost + step, cell.y, cell.x))
    return best, parent


def _wait_cell_fits(policy, snapshot, cell: Position, aim: Position, exit_cell: Position,
                    steps: dict, box) -> bool:
    """The wait cell's conditions: beyond the exit on the target's way, outside the permanent
    rock around it, at least ``STAND_MIN_DISTANCE`` from the exit and from the target, within
    ``TELEPATHY_RANGE`` of the target, and a line of fire onto the exit."""
    from hengbot import line_of_fire
    return (cell in steps and steps[cell] > steps[exit_cell] and not _inside(box, cell)
            and game_distance(cell, exit_cell) >= STAND_MIN_DISTANCE
            and STAND_MIN_DISTANCE <= game_distance(cell, aim) <= TELEPATHY_RANGE
            and line_of_fire.player_projectable(policy, snapshot, cell, exit_cell))


def _outflank_plan(policy, snapshot, aim: Position) -> tuple | None:
    """(wait cell, exit cell, melt) for the target enclosed on ``aim``; None with the reason added
    to ``Battle.no_stand`` (the decision record) when none is found.

    The exit: ``_enclosure_exit``.  The wait cell (``_wait_cell_fits``): first one of the player's
    ground (``_ground``, never within ``TELEPORT_WITHIN`` of the target, off the strong
    non-targets' lines and every walker's veto), the farthest from the exit first
    (「なるべく距離をとって」), then the nearest to the player; else (owner 2026-11-24, the chosen
    answer, verbatim: 「岩石溶解で道を開けて待つマスへ行く — 届く10マスの周りの溶かせる壁を溶かして、出口から
    距離3以上で射線が通るマスへの道を作る。」) one the way with Stone to Mud reaches (``_melt_costs``,
    under the same exclusions), the cheapest first, then the farthest from the exit (``melt``
    True).

    The game does not lead the target out (monster-sweep-grid.cpp): a monster with a ranged
    attack within get_max_range() + 1 of the player moves only to a neighbouring grid from which it
    projects onto the player (RangedAttackMoveGridDecider, ``projectable(pos_neighbor, p_pos)``),
    and a KILL_WALL monster follows no noise or scent flow (``should_go_straight``): it steps
    straight toward the player and stops on the permanent rock.  n1-c life-221 (Angband 100F,
    2026-11-24 13:39:27-40): with the player on the wait cell (59,45), the Serpent of Chaos moved
    from (44,50) to (45,51), toward the player, and stayed there for 400 game turns."""
    held = battle(policy, snapshot)
    near = _near_target(aim)
    ground = _ground(policy, snapshot, near)
    steps = _enclosure_flood(snapshot, aim)
    here = snapshot.player.position
    exit_cell = _enclosure_exit(snapshot, aim, ground, steps)
    if exit_cell is None:
        held.no_stand = f"{held.no_stand or ''} outflank=no-exit".strip()
        return None
    box = _enclosure_box(snapshot, aim)
    found = sorted(((-game_distance(cell, exit_cell), game_distance(cell, here), cell.y, cell.x),
                    cell) for cell in ground
                   if _wait_cell_fits(policy, snapshot, cell, aim, exit_cell, steps, box))
    if found:
        return found[0][1], exit_cell, False
    costs, _parent = _melt_costs(policy, snapshot, near)
    found = sorted(((cost, -game_distance(cell, exit_cell), cell.y, cell.x), cell)
                   for cell, cost in costs.items()
                   if _wait_cell_fits(policy, snapshot, cell, aim, exit_cell, steps, box))
    if found:
        return found[0][1], exit_cell, True
    held.no_stand = (f"{held.no_stand or ''} outflank=no-cell "
                     f"exit=({exit_cell.y},{exit_cell.x})").strip()
    return None


def _stalemate_key(policy, snapshot, held: Battle, target) -> str | None:
    """「離れて出口側へ回って待つ」 (owner 2026-11-24, the chosen answer, verbatim: 「標的から離れ、
    永久岩の囲みから出てくる道の先の、射線が取れる所へ回って待つ。相手が動いて出てきた所で先手を取る。」),
    asked where the battle would otherwise hold: no stand, no nearer cell, no map to cast.

    The target shown with no stand on any of its rays (``_candidates`` empty: permanent rock on
    each) and on one cell for ``STALEMATE_BOARDS`` such boards in a row (お互いに動かない): the plan
    of ``_outflank_plan`` is drawn and taken (``_outflank_key``).  A board the target moved on, or
    the battle had a stand or a step to close in, starts the count again.  None before the bound,
    and when no plan is found (the hold below answers, as before; ``Battle.no_stand`` says why).

    n1-c life-221 (Angband 100F, 2026-11-24 11:02:55-11:04:40, stationary:exhausted:angband-finale
    :hold): at (42,48) the Serpent of Chaos was shown by telepathy at (44,50), 3 away, inside a
    vault's permanent rock (no_stand "rays=0 ... reach=520"); neither moved, and the battle held
    until the bound stopped the run.  The vault's way out is its south corridor (58,55).

    Coordinator 2026-12-12 (the owner's stalemate *Destruction* of 2026-11-24, and the owner's
    2026-12-12 request to use *Destruction* when nothing must be spared): the stalemate also holds when stands are
    shown on the rays but none is usable (``_choose_stand`` None: each one in a strong
    non-target's line of fire, refused, or reached by no walk and no way around), and the target
    stays within one cell of where the count began (a KILL_WALL target pressing against
    permanent rock steps back and forth; a target that moves on starts the count again).  The
    *Destruction*'s own rules are unchanged (unhurt: cast; hurt: refused, the hold below).
    n1-e life-010 (Angband 100F, 2026-12-12 14:10-14:13, stall:angband-finale:hold): in a two-cell
    pocket at (33,43) under the permanent rock of row 32, the Serpent of Chaos shown by telepathy
    at (25,42)/(25,43) against that rock, Draugluin (a summoner) beside it kept every stand in his
    line (no_stand "rays=9 refused=0 exposed=8 unreached=1 reach=2"), and the battle held about
    1000 boards until the server halted it."""
    aim = (target.position.y, target.position.x)
    if _candidates(policy, snapshot, aim) and _choose_stand(policy, snapshot, aim) is not None:
        held.still = None  # the hold's own count goes on (``_hold_key``): the stand may be given up
        return None
    anchor = held.still[0] if held.still is not None else None
    if anchor is not None and max(abs(aim[0] - anchor[0]), abs(aim[1] - anchor[1])) <= 1:
        boards = held.still[1] + 1
    else:
        anchor, boards = aim, 1
    held.still = (anchor, boards)
    if boards < STALEMATE_BOARDS:
        return None
    plan = _outflank_plan(policy, snapshot, target.position)
    if plan is None:
        # No wait cell: the stalemate's *Destruction* at once (owner 2026-11-24).
        held.blast = True
        return _stalemate_destruction_key(policy, snapshot, held, target)
    held.outflank = ((plan[0].y, plan[0].x), (plan[1].y, plan[1].x), aim, plan[2])
    flanked = _outflank_key(policy, snapshot, held, target)
    if flanked is not None:
        return flanked
    # No move of the plan can be made: as with no wait cell.
    held.blast = True
    return _stalemate_destruction_key(policy, snapshot, held, target)


def _outflank_key(policy, snapshot, held: Battle, target) -> str | None:
    """The plan ``Battle.outflank`` (``_stalemate_key``): walk away from the target to the wait
    cell (never within ``TELEPORT_WITHIN`` of it, off the strong non-targets' lines: ``_safe_step``,
    or for a plan opened with Stone to Mud ``_melt_move``) and wait there (``_wait_key``, never a
    rest).  The Rocket fires once the target's move opens the line (``_fight_key``'s first rung,
    先手), and the teleport's triggers are asked above this on every board (``key``).  The plan
    holds while the target moves (it comes out along the way) until the Rocket, a stand
    (``_stand_key``) or a teleport ends it; with the target shown nowhere (``target`` None: out of
    telepathy on the way) the walk goes on, and at the wait cell the plan is dropped (the
    last-seen walk takes over), as it is when no way reaches the wait cell."""
    here = snapshot.player.position
    wait, _exit, aim = held.outflank[:3]
    melt = len(held.outflank) > 3 and held.outflank[3]
    goal = Position(*wait)
    if here == goal:
        if target is None:
            _end_stalemate(held)
            return None
        if held.waited_since is None:
            held.waited_since = snapshot.turn
        if snapshot.turn - held.waited_since >= OUTFLANK_WAIT_GAME_TURNS:
            # The target did not come out: the stalemate's *Destruction* (owner 2026-11-24).
            held.blast = True
            blasted = _stalemate_destruction_key(policy, snapshot, held, target)
            if blasted is not None:
                return blasted
        return _wait_key(policy, snapshot, held, bound=(
            None if held.blast else "wait cell: OUTFLANK_WAIT_GAME_TURNS"))
    held.waited_since = None
    centre = target.position if target is not None else Position(*aim)
    if melt:
        moved = _melt_move(policy, snapshot, held, goal, centre, target)
        if moved is None:
            _end_stalemate(held)
        return moved
    step = _safe_step(policy, snapshot, lambda position: position == goal,
                      avoid=_near_target(centre))
    if step is None:
        _end_stalemate(held)
        return None
    held.hurt_holds = None
    key = policy._step_toward(snapshot, step)
    policy.last_reason = OUTFLANK_REASON
    return key


def _end_stalemate(held: Battle) -> None:
    """The stalemate's count, plan, wait and *Destruction* are over (a Rocket, a stand, a
    teleport, the target lost, the *Destruction* cast)."""
    held.still = held.outflank = held.waited_since = held.hurt_holds = None
    held.blast = False


def _stalemate_destruction_key(policy, snapshot, held: Battle, target) -> str | None:
    """「サーペントを巻き込んで *破壊* で飛ばす」 (owner 2026-11-24, the chosen answer, verbatim:
    「サーペントを範囲に入れて *破壊* を使う。クエストの標的は消えず、全回復して階のどこかへ飛ばされる
    ので、囲みの外へ出る見込みが高い。全回復するのは、まだ被害を与えていない今なら損が無い。飛ばした後は
    着いた所で全感知して探す。」).

    The one exception to the battle's rule that keeps the target out of its *Destruction* past
    the arrival sweep (``_clear_key``), for the stalemate only (``Battle.blast``: the target shown
    with permanent rock on every ray and still for ``STALEMATE_BOARDS`` boards, and then no wait
    cell found or the wait on it past ``OUTFLANK_WAIT_GAME_TURNS``).  The game: destroy_area
    deletes no QUESTOR but heals it to full and teleports it (spells-floor.cpp), so the target
    lands somewhere on the floor, likely out of the rock.  Only while the target is unhurt
    (「まだ被害を与えていない今なら損が無い」: its health band unhurt, ``hp == max_hp``); a hurt one
    is refused (``Battle.no_stand`` says so).  A refusal -- the hurt target, a cast that cannot be
    made, or an unhurt target out of the cast's reach with no walk to it (n1-c life-251, Angband 99F,
    2026-12-27: Oberon behind a vault's permanent rock, 19 away) -- is the hold below, bounded by
    ``_hurt_hold_key`` (the teleport after ``STALEMATE_BOARDS`` refused boards in a row).

    The target within the staff's sure radius (destruction_use.GUARANTEED_RADIUS): the ordinary
    *Destruction*; within Powerful Activation's sure radius (``POWERED_SURE``): the powered one;
    else (or with no powered cast) the walk to a cell within the sure radius, never within
    ``TELEPORT_WITHIN`` of the target (the teleport's triggers stay above this in ``key``).  On
    the cast the target's last-seen cell is dropped and the full detection made due
    (``Battle.detect_due``, 「着いた所で全感知して探す」); the map after a *Destruction* is
    me_powers' own (owner 2026-11-20 「破壊を使用した後は周辺感知で地形把握する」)."""
    if target is None:
        return None
    if target.hp < target.max_hp:
        if "destruction=hurt" not in (held.no_stand or ""):
            held.no_stand = f"{held.no_stand or ''} destruction=hurt".strip()
        return _hurt_hold_key(policy, snapshot, held, target)
    here = snapshot.player.position
    distance = game_distance(here, target.position)
    used = None
    sure = destruction_use.in_sure_radius(snapshot, target)
    if sure:
        used = _destroy(policy, snapshot, [target], STALEMATE_SUFFIX)
    elif distance <= POWERED_SURE:
        used = _destroy(policy, snapshot, [target], STALEMATE_SUFFIX, powerful=True)
    if used is not None:
        _end_stalemate(held)
        held.stand = None
        held.last_seen = None
        held.detect_due = True
        held.trail_goal = held.close_goal = None
        return used
    if sure:
        # The cast refused here (no charge, a confused head).
        return _hurt_hold_key(policy, snapshot, held, target)
    aim = target.position
    step = _safe_step(policy, snapshot,
                      lambda position: game_distance(position, aim) >= STAND_MIN_DISTANCE
                      and destruction_use.in_sure_radius(snapshot, aim, centre=position),
                      avoid=_near_target(aim))
    if step is None:
        return _hurt_hold_key(policy, snapshot, held, target)
    held.hurt_holds = None
    key = policy._step_toward(snapshot, step)
    policy.last_reason = STALEMATE_WALK_REASON
    return key


def _count_hold(snapshot, held: Battle, target) -> bool:
    """Count this board in ``Battle.hurt_holds`` (once a game turn): the holds in a row with the target
    within one cell of where the count began (the player's own cell while it is shown nowhere).
    True at ``STALEMATE_BOARDS`` of them."""
    aim = ((target.position.y, target.position.x) if target is not None
           else (snapshot.player.position.y, snapshot.player.position.x))
    turn, boards, anchor = held.hurt_holds if held.hurt_holds is not None else (None, 0, aim)
    if max(abs(aim[0] - anchor[0]), abs(aim[1] - anchor[1])) > 1:
        boards, anchor = 1, aim
    elif turn != snapshot.turn:
        boards += 1
    held.hurt_holds = (snapshot.turn, boards, anchor)
    return boards >= STALEMATE_BOARDS


def _hurt_hold_key(policy, snapshot, held: Battle, target) -> str | None:
    """A hold of the stalemate that would wait without end: the stalemate's
    *Destruction* refused (``_stalemate_destruction_key``: no wait cell, or the wait cell's
    ``OUTFLANK_WAIT_GAME_TURNS`` past), or a hold counted out (``_hold_key``).  Each game
    turn's board counts once (``Battle.hurt_holds``), and a target more than one cell from where the
    count began starts it again (the stalemate's own measure, ``_stalemate_key``); at
    ``STALEMATE_BOARDS`` of them in a row the
    owner's 「テレポートで離脱して繰り返す」 (2026-11-20) answers (``_teleport_away``: the recovery to
    the full HP and the full detection where it lands, 2026-11-26), and the fight starts again from
    there.  None below the bound and when no teleport can be used (the hold, as before; with no
    teleport left at all ``teleports_out`` reads the recall above the battle).

    The count starts at the refusal, not at the stalemate's first board: a target hurt by a little
    regenerates to unhurt and the stalemate's *Destruction* (no loss then) is cast instead.  n1-c
    life-221 (Angband 100F, 2026-11-24): the Serpent at 29700/30000 refused at 6261099 and
    6261102, regenerated and was taken in at 6261103.  n1-e life-010 (Angband 100F, 2026-12-12,
    stall:angband-finale:hold) is the hold this bounds with the Serpent hurt.

    An unhurt target too (coordinator 2026-12-27, decision B): n1-c life-251 (Angband 99F, 2026-12-27
    20:11-20:22) held on 796 boards with Oberon unhurt, shown by telepathy 19 away behind a vault's
    permanent rock, past the powered cast's sure radius and with no walk nearer; a hold without end is
    the rest the owner forbade there (2026-11-21 「99F 100Fでの休憩は許可していない」).

    ``target`` None: the target lost (``lost``) and the search with nothing to answer (``_wait_key``;
    coordinator 2026-12-28), counted on the player's own cell.  n1-a life-550 (Angband 99F, 2026-12-28
    10:57:42-10:58:47): the teleport landed at (5,193), the last-seen cell (6,99) was dropped
    ("no-melt"), and the search drew no lap (one stop covers the ground a walk reaches, quest_target_search
    ``loop_key``) in a region that is not sealed (unmapped ground beside it), so neither the lap nor
    ``pocket_key`` answered on 501 boards.  Where the teleport lands the full detection is cast and
    the search draws its lap on other ground."""
    if not _count_hold(snapshot, held, target):
        return None
    rule = ("stalemate-unseen" if target is None
            else "stalemate-hurt" if target.hp < target.max_hp else "stalemate-hold")
    return _teleport_away(policy, snapshot, held, target, rule=rule)


def _melt_move(policy, snapshot, held: Battle, goal: Position, centre: Position,
               target=None) -> str | None:
    """One move of the way with Stone to Mud to the wait cell (``_melt_costs``, drawn again on
    each board): the step onto a cell the walk enters or the board does not show (the map
    remembers walls, not floors: an unshown cell beside them is floor; a wall the step finds is
    melted on the next board), else the melt of the wall.  A melt that would open the target's
    line on the player where it stands is not made before the wait cell is reached (先手, owner
    2026-11-21 LOCKED 「溶かした時に先手を取られて何も出来ず離脱している場面が問題」), nor one that
    opens a strong non-target's line (``_melt_exposes``): the battle holds instead (counted,
    ``_hold_key``).  None when no way is left or no melt can be cast."""
    here = snapshot.player.position
    _costs, parent = _melt_costs(policy, snapshot, _near_target(centre))
    if goal not in parent:
        return None
    first = goal
    while parent[first] != here:
        first = parent[first]
    grid = snapshot.grids.get(first)
    if (first in set(policy._walkable_neighbors(snapshot, here, allow_damaging=False))
            or grid is None or not grid.known):
        held.hurt_holds = None
        key = policy._step_toward(snapshot, first)
        policy.last_reason = OUTFLANK_REASON
        return key
    if (_opens_line(policy, snapshot, here, first, centre)
            or _melt_exposes(policy, snapshot, first)):
        return _wait_key(policy, snapshot, held)
    melted = _battle_melt(policy, snapshot, first)
    if melted is not None:
        held.hurt_holds = None
    return melted


def _close_in_key(policy, snapshot, target) -> str | None:
    """No stand on the target's rays is open or reachable yet (the rays run through ground the
    board does not know): the battle closes in itself, never nearer than ``STAND_MIN_DISTANCE``,
    so that the rays' cells come into the board and ``_stand_key`` takes over -- the walk to a
    nearer cell, else along the line by walking and Stone to Mud (``_line_key``, a melt that would
    open the line on the target where it stands not made).  n1-b life-416 (Angband 99F,
    2026-11-23 21:08, seq 160-176): Oberon detected 19 cells away with every ray in forgotten
    ground, the stand answered None and the generic hunt walked the player beside him; at
    distance 1 the battle had to teleport (seq 177).  None only when neither has a step; the
    ladder below answers then.

    The walk's goal is a cell nearer than the nearest the close-in has stood to the target's cell
    (``_close_bound``), not nearer than this board's cell: the walk to it may step away first (the
    way around a strong non-target's line of fire), and "nearer than here" then names the cell
    just left.  Standing farther than that nearest, the greedy line (``_line_key``, nearer than
    here) is not asked -- it would step back.  Owner 2026-11-13 「交互に逆へ歩くループは根から防ぐ」.
    n1-c life-255 (Angband 100F, 2026-12-29 23:27, turns 4759694-4759715, livelock-exhausted): the
    Serpent shown at (12,81) beside Jormungand (12,80, shunned); at (10,70), 12 away, the nearer
    cell was (9,71), 11 away; at (9,71) the walk to a cell under 11 began through (10,70) or
    (8,70), where (9,71) was the nearer cell again: eleven boards on the three cells."""
    here = snapshot.player.position
    aim = target.position
    distance = game_distance(here, aim)
    bound = _close_bound(battle(policy, snapshot), aim, distance)
    def nearer(position) -> bool:
        grid = snapshot.grids.get(position)
        return (grid is not None and grid.known and grid.passable
                and STAND_MIN_DISTANCE <= game_distance(position, aim) < bound)
    step = _route_step(policy, snapshot, nearer)
    if step is not None:
        key = policy._step_toward(snapshot, step)
        policy.last_reason = APPROACH_REASON
        return key
    if distance > bound:
        return None
    return _line_key(policy, snapshot, aim, keep=STAND_MIN_DISTANCE, target=target)


def _close_bound(held: Battle, aim: Position, distance: int) -> int:
    """The distance the close-in's next cell must be under: the nearest it has stood to ``aim``
    (``Battle.close_best``), this board's ``distance`` noted; a target on another cell starts
    anew."""
    cell = (aim.y, aim.x)
    if held.close_goal != cell or held.close_best is None:
        held.close_goal, held.close_best = cell, distance
    held.close_best = min(held.close_best, distance)
    return held.close_best


def _storm_takes_board(policy, snapshot, target) -> bool:
    """The Mana Storm battle's turn is the cast's (SPELL style only; supervisor 2027-01-02): the HP
    at ``TELEPORT_BELOW`` or more, the cast available (the line shown, the MP, the book), the recall
    not counting down and the board not the 即死 board (deep_teleport ``instant_death_in_fire``: the
    actions of every monster with a line of fire, the target's blows with its spells).  On such a
    board neither the target's distance (coordinator 2026-12-29, the reading of the owner's
    2026-11-20 「対象が距離2より近づいたとき」) nor another monster in the line with it (``crowded``,
    the owner's 2026-11-20 「ターゲットとターゲット以外が同時に射線に入っているとき」) is a teleport, and
    no sweep, *Destruction*, map, walk or hold comes before the cast.  A summon and the HP below 800
    teleport as before (``key``), at any distance.

    n1-a life-550 (Angband 100F, 2026-12-30 22:41-22:43, turns 38010411-38012669): the Serpent was in
    a shown line on 66 of 1004 boards; four of them teleported on ``crowded`` with no summon, HP 899
    to 1086 and the MP of a cast (38010481, 38010507, 38011505, 38011932).

    n1-a life-550 (Angband 100F, 2026-12-29 19:58-20:02): 22 of 35 teleports were for the Serpent of
    Chaos (speed +45, KILL_WALL) within 2 cells, for 25 casts in the whole battle.

    With the MP below a cast and a Restore Mana carried the stay holds too (coordinator 2026-12-30;
    ``_storm_key`` quaffs it there, then casts): n1-a life-550 (100F, 2026-12-30 12:30-12:32) cast
    2 to 4 times on each arrival, then with the MP out teleported for the distance alone (17 of 36
    teleports named ``too-close``, 15 of them nothing else) and walked back: 21 casts and 4
    Restore Mana in 920 actions, less than the Serpent regenerated."""
    from hengbot import deep_teleport, line_of_fire, spell_finale  # import cycle
    return (target is not None and finale_style.finale_style(snapshot) == finale_style.SPELL
            and snapshot.player.hp >= TELEPORT_BELOW
            and not leaving(policy, snapshot)
            and line_of_fire.player_line_shown(policy, snapshot, target)
            and (spell_finale.storm_key(policy, snapshot, target.position) is not None
                 or spell_finale.storm_after_refill(policy, snapshot))
            and not deep_teleport.instant_death_in_fire(policy, snapshot))


def key(policy, snapshot) -> str | None:
    """The finale's answer on this board, else None (the ladder below)."""
    small = _small_floor(policy, snapshot)
    if small is not None:
        return small
    if not applies(policy, snapshot):
        return None
    held = battle(policy, snapshot)
    _observe(policy, snapshot, held)
    if finale_style.finale_style(snapshot) == finale_style.MELEE:
        # The melee style's battle (supervisor 2026-12-05, stage S4): its own order, the recall
        # among it after its *Healing* line.
        from hengbot import melee_finale_battle  # import cycle
        return melee_finale_battle.key(policy, snapshot, held)
    player = snapshot.player
    if recall_permitted(policy, snapshot):
        recall = _recall(policy, snapshot)
        if recall is not None:
            held.recall_why = _recall_record(policy, snapshot)
            return recall
    target = target_monster(snapshot)
    distance = game_distance(player.position, target.position) if target is not None else None
    if held.attacked and player.hp < STAR_HEAL_BELOW:
        healed = _quaff(policy, snapshot, angband_finale.STAR_HEALING, STAR_HEAL_REASON)
        if healed is not None:
            return healed
    near = distance is not None and distance <= TELEPORT_WITHIN
    storm = _storm_takes_board(policy, snapshot, target)
    escape_due = (held.summoned
                  or (player.hp < TELEPORT_BELOW and (held.attacked or held.hit_below))
                  or (not storm and (near or crowded(policy, snapshot, target))))
    if escape_due:
        blast = _escape_destruction_key(policy, snapshot, held, target, distance)
        if blast is not None:
            return blast
        away = _teleport_away(policy, snapshot, held, target)
        if away is not None:
            return away
    eaten = _eat_key(policy, snapshot)
    if eaten is not None:
        return eaten
    if leaving(policy, snapshot):
        return _leave_key(policy, snapshot, held, target, cornered=escape_due)
    # Owner 2026-11-26 「空腹かつ3本とも空の場合のみ充填して食料とする」: hungry with every food wand
    # drained, a Scroll of Recharging on one of them, then the recharged wand eaten.
    from hengbot import finale_recharge_food
    recharge = finale_recharge_food.key(policy, snapshot)
    if recharge is not None:
        return recharge
    # The eat ahead (``_bank_food_key``) after the recovery's Restore Mana and heal, which come
    # first after a teleport (owner 2026-11-26 「満タンにしてから行動するべき」).
    if held.phase != RECOVER:
        banked = _bank_food_key(policy, snapshot)
        if banked is not None:
            return banked
    if held.phase == SWEEP and not storm:
        swept = _sweep_key(policy, snapshot, held)
        if swept is not None:
            return swept
    if held.phase == RECOVER:
        recovered = _recover_key(policy, snapshot, held)
        if recovered is not None:
            return recovered
        banked = _bank_food_key(policy, snapshot)
        if banked is not None:
            return banked
    if storm:  # no sweep, map or other blast with the target in the line: the cast
        held.shut_boards = 0
        return _fight_key(policy, snapshot, held, target)
    # The full detection where the teleport landed (after the recovery's heal, which the
    # owner's 2026-11-20 line puts first) and on the last-seen cell (owner 2026-11-23).
    if held.detect_due and target is None and held.phase != SWEEP:
        detected = _detect_key(policy, snapshot, held)
        if detected is not None:
            return detected
    mapped = _map_key(policy, snapshot)
    if mapped is not None:
        return mapped
    cleared = _clear_key(policy, snapshot, held)
    if cleared is not None:
        return cleared
    if target is not None:
        held.shut_boards = 0  # the target shown: no leave for want of a way (``_shut_out_key``)
        return _fight_key(policy, snapshot, held, target)
    # A stand chosen on a board that showed the target owns the walk while the target is shown
    # nowhere, toward the target's last-seen cell (``LastSeen``): the stand walk and the walk to
    # the last-seen cell have different goals and must not take turns.  n1-c life-221 (Angband
    # 100F, 2026-11-24 10:30, loop-detected): with the stand (35,52), at (26,32) the Serpent
    # (26,52) was shown by telepathy 20 cells away and the stand walk stepped '1' to (27,31); there
    # it was 21 away, beyond telepathy (TELEPATHY_RANGE), and the walk to the last-seen cell
    # stepped '9' back, over and over.
    # The walk to the exit side goes on while the target drops out of telepathy on the way
    # (``_outflank_key``); at the wait cell with the target shown nowhere the plan is dropped.
    if held.outflank is not None:
        flanked = _outflank_key(policy, snapshot, held, None)
        if flanked is not None:
            held.shut_boards = 0
            return flanked
    if held.stand is not None and held.last_seen is not None:
        stood = _stand_key(policy, snapshot, held, LastSeen(Position(*held.last_seen)))
        if stood is not None:
            held.shut_boards = 0
            return stood
    # Before the approach, which would give the last-seen cell up for want of a melt.
    pocket = pocket_key(policy, snapshot)
    if pocket is not None:
        return pocket
    approach = _approach_key(policy, snapshot, held)
    if approach is not None:
        return approach
    searched = _lost_key(policy, snapshot)
    if searched is not None:
        return searched
    # The battle keeps the board (``_wait_key``): no generic rung answers on its floor.
    return _wait_key(policy, snapshot, held)


def _escape_destruction_key(policy, snapshot, held: Battle, target, distance) -> str | None:
    """The ordinary *Destruction* on the others in the teleport's place, else None (the teleport).

    Owner 2026-11-14 (verbatim) 「50F以降のテレポートの条件を厳しくする。深い階層のテレポートには即死
    抽選があるためである。射線の通っている敵の合計予測被害95%が現在HPを上回るとき=即死のときのみ。
    当てはまらない時は破壊または近寄って破壊を試みる。」 with 2026-11-20 「対象が破壊範囲内にいないとき、
    対象以外のあらゆるモンスターを破壊で排除する。」, confirmed for the finale floors by the owner on
    2026-12-19 (coordinator, finale-crowd-destruction-1219): of the teleport's own triggers in
    ``key`` (a summon, below 800 after a hit, ``crowded``), the ones off the 即死 board are answered
    by the blast.  The teleport stays when the target is shown inside the circle (within
    destruction_use ``WORST_RADIUS``, 13 + randint0(5) <= 17 for the staff, the absorbed power
    and the scroll alike, scroll-read-executor.cpp:342 and cmd-usestaff.cpp:282; it covers
    ``TELEPORT_WITHIN``): 「対象が破壊範囲内にいないとき」 is the target outside the circle, so a
    target shown farther, or not shown, lets the blast fire (``_clear_key``'s telepathy rule,
    owner 2026-11-23, is the battle's own blast's).  Otherwise the blast needs another monster
    within the sure radius and a usable *Destruction* (``_blast_others``; the ordinary one only,
    owner 2026-11-23 「普通の *破壊* だけにする」).  The battle then starts again from the
    recovery, as after the teleport (``_restart``), on the same cell: no detection is asked for
    the landing (the map after the blast is me_powers' AFTER_DESTRUCTION).

    On the 即死 board, owner 2026-12-19 (verbatim) 「破壊の巻物を決戦に持ち込み、「標的が破壊の円の外に
    いて即死のときテレポートよりも成功率100%の破壊を優先する」決まりを追加」 and (verbatim) 「ほとんど
    正しい解釈だが、取り込んだ破壊が成功率100%の場合だけ違う」: the same blast goes before the teleport
    only by a *Destruction* that cannot fail this turn (``sure``: destruction_use ``key``'s absorbed
    power at success 100, else a readable *Destruction* scroll, unstunned), ``SURE_SUFFIX``.

    n1-b life-460 (Angband 99F, 2026-12-19 05:03:22-05:05:18): every teleport landed among 32-159
    visible hostiles and the character died on the fifth landing."""
    from hengbot import deep_teleport
    if target is not None and game_distance(
            snapshot.player.position, target.position) <= destruction_use.WORST_RADIUS:
        return None
    sure = deep_teleport.instant_death_in_fire(policy, snapshot)
    used = _blast_others(policy, snapshot, SURE_SUFFIX if sure else ESCAPE_SUFFIX, sure=sure)
    if used is None:
        return None
    held.escape = _escape_record(policy, snapshot, held, target, distance)
    _restart(held)
    return used


def _restart(held: Battle) -> None:
    """After an escape (the teleport, or the blast in its place): the battle starts again from the
    recovery (``RECOVER``: 「満タンにしてから行動するべき」, owner 2026-11-26)."""
    held.phase, held.stand = RECOVER, None
    held.hit_below = False
    held.refused.clear()
    held.trail_goal = None  # the walk from here starts a new trail (``_left_cells``)
    held.close_goal = None  # and the close-in a new nearest (``_close_bound``)
    held.shut_boards = 0
    _end_stalemate(held)


def _teleport_away(policy, snapshot, held: Battle, target, *, rule: str | None = None) -> str | None:
    """「テレポートで離脱して繰り返す」 (owner 2026-11-20): the teleport (``_teleport``), and the
    battle starts again from the recovery (``RECOVER``: 「満タンにしてから行動するべき」, owner
    2026-11-26) and the full detection where it lands.  ``rule`` names a reason of the escape the
    board's own rules do not show (the decision record only).  None when no teleport can be used
    (the caller's next rung answers)."""
    away = _teleport(policy, snapshot)
    if away is None:
        return None
    distance = (game_distance(snapshot.player.position, target.position)
                if target is not None else None)
    held.escape = _escape_record(policy, snapshot, held, target, distance)
    if rule is not None:
        held.escape["rules"].append(rule)
    _restart(held)
    held.detect_due = True  # the full detection where it lands
    return away


def _escape_record(policy, snapshot, held: Battle, target, distance) -> dict:
    """For the decision record (``Battle.escape``): every rule of the teleport that holds on this
    board, and the monsters it read -- 「召喚」 (``summon``: the casters the messages name),
    「攻撃を受けてHPが800を下回った」 (``hp-below-800``, ``hit_below`` when the hit was on an earlier
    board), 「距離2」 (``too-close``) and 「同時に射線」 (``crowded``: the other monsters in a line
    with the target).  Record only: no decision reads it."""
    from hengbot import summon_response  # import cycle
    player = snapshot.player
    rules = []
    summoners = []
    if held.summoned:
        rules.append("summon")
        summoners = sorted({summon.caster for message in snapshot.messages
                            for summon in summon_response.summons_of(message)})
    if player.hp < TELEPORT_BELOW and held.attacked:
        rules.append("hp-below-800")
    elif player.hp < TELEPORT_BELOW and held.hit_below:
        rules.append("hp-below-800:hit-before")
    if distance is not None and distance <= TELEPORT_WITHIN:
        rules.append("too-close")
    crowd = crowding(policy, snapshot, target)
    if crowd:
        rules.append("crowded")
    return {
        "turn": snapshot.turn,
        "rules": rules,
        "hp": player.hp,
        "max_hp": player.max_hp,
        "player": [player.position.y, player.position.x],
        "target": ([target.position.y, target.position.x] if target is not None else None),
        "distance": distance,
        "summoners": summoners,
        "crowd": [[monster.name, monster.position.y, monster.position.x] for monster in crowd],
        "means": policy.last_reason,
    }


def _recall_record(policy, snapshot) -> tuple:
    """For the decision record (``Battle.recall_why``): the recall cases of ``recall_permitted``
    that hold on this board.  Record only."""
    cases = (("quest-done", angband_finale.quest_done(snapshot)),
             ("restore-mana-overspent", angband_finale.restore_mana_overspent(policy, snapshot)),
             ("teleports-out", teleports_out(policy, snapshot)),
             ("heals-out", heals_out(policy, snapshot)),
             ("starving-out", starving_out(policy, snapshot)),
             ("shut-out", shut_out(policy, snapshot)),
             ("spell-out", spell_out(policy, snapshot)),
             ("melt-out", melt_out(policy, snapshot)))
    from hengbot import melee_finale_battle  # import cycle
    return (tuple(name for name, holds in cases if holds)
            + melee_finale_battle.abort_cases(policy, snapshot))


def _small_floor(policy, snapshot) -> str | None:
    """The option before the descent: on an Angband floor of the 95F exploration or deeper,
    short of 99F (angband_finale ``small_floor_key``)."""
    from hengbot.model import DUNGEON_ANGBAND
    if (snapshot.in_town or snapshot.floor_key[0] != DUNGEON_ANGBAND
            or snapshot.dungeon_level < angband_finale.PREPARE_DEPTH):
        return None
    return angband_finale.small_floor_key(policy, snapshot)
