"""The Rod of Detection (全感知のロッド) carried and zapped by every character on 50F+.

Owner 2026-11-26 (verbatim): 「50F以降は全感知のロッドを持つ」.  n1-a life-537 (Warrior Lv48, HP
1145, Angband 50F, 2026-11-26 02:04) stepped from (38,14) onto the unvisited (39,15) ('3',
explore) and was surrounded by a dragon pack (ヘル・ワイアーム, 古代万色ドラゴン, 『メガ・フレイム・
ドラゴン』...) never sensed before; it died from full HP before its next turn.  Not one trap
detection was made on that floor (the board's ``unsafe_rows``: (39,15) still CAVE_UNSAFE), and the
most likely cause is a hidden trap: the curse trap (grid/trap.cpp TrapType::TY_CURSE summons with
PM_ALLOW_GROUP | PM_ALLOW_UNIQUE) or a teleport trap.  It overrides, for 50F+, the 2026-10-23 rule
「トラップ感知は努力目標。巻物は非効率なのでロッドを拾えた場合は使用。」 (trap-detect-rod-only).

Game (C:/hengband/src): the Rod of Detection is BaseitemDefinitions.jsonc id 375 (tval 66 ROD,
sval 6 SV_ROD_DETECTION, level 30, cost 5000, pval 99: the recharge, the timeout a zap adds).
cmd-zaprod.cpp:107 zaps detect_all(detect_rad): DETECT_RAD_DEFAULT 30 (spell/spells-util.h), 3/2
through Powerful Activation (cmd-zaprod.cpp:50).  detect_all runs detect_traps(range, known=true):
detect_feat_flag (spells-detection.cpp) clears CAVE_UNSAFE on every grid within the range (a
third in a DARKNESS dungeon) and discloses the hidden traps there; it also detects doors, stairs,
gold, objects and every monster.  No ordinary shop stocks it (store/articles-on-sale.cpp: the
Magic shop sells no rod but the Pesticide's General store row); the Black Market may.

The rule (``applies``: the deepest recall depth of the character's dungeons, or the floor it
stands on, is 50F or deeper):

* own one: ``CARRY_RODS`` carried rods are never shelved, sold or destroyed (``retained_count``,
  the retention authority's ``RETENTION_BRANCH``; the rods past them are surplus); with none carried, a Home rod is taken out (``home_missing``,
  the Home catalogue binder, as teleport_away_carry); with none carried or at Home, a shelved rod
  is bought first (bm_destruction_fund's "detection-rod" row of PRIORITY_WARES, rung
  "priority-ware:detection-rod"), only from the gold above the departure resupply: no Home spare
  is sold for it (the owner did not ask 「売ってでも」).  A Magic-Eater's absorbed Rod of Detection
  (me_capability.count) is the rod owned.
* use it on 50F+ (``key``, the objectives layer's rung after deep_fall_guard): whenever a walkable
  neighbour of the player is not trap-detected yet (the board's ``unsafe_rows``; without them the
  trap detections of door_detect_cover), so on arriving at a floor and before every step out of
  the area the last detection covered.  A charged carried rod is zapped; a Magic-Eater's absorbed
  one is cast by me_powers (the rod row's "deep-undetected-step" trigger, the floor occasion of the
  safe-now layer; its new-floor cast is the Detect Evil row's preferred rod, as before).  An
  absorbed Detect Traps staff serves the same trigger when the rod has no use (its row in me_powers
  after the rod's): its detect_traps clears CAVE_UNSAFE as the rod's does.
* wait only for the real recharge (n1-c life-224, 2026-11-28 16:45, Angband 95F: the absorbed rod
  read from a list shown at or before the last cast, turn 7557556, stayed "4 of 4 charging" for
  the bot while the game had it ready, and it rested 1360 game turns until the stationary bound
  stopped it, its 44 absorbed Detect Traps charges unused).  With no trap detection to use now
  the player rests in place (``WAIT_REASON``) from the first rest on the cell at most the rod's
  real recharge (``wait_deadline``, rod_recharge: a carried rod's ``pval`` ticks, an absorbed
  rod's full recharge at the unrested rate from its count, the INT and the food state), never more
  than ``MAX_WAIT_TICKS``.  An absorbed rod's list is shown again (me_device_attacks
  ``mark_stale``: me_powers_refresh browses it turn-free) once the rested rate from the list last
  shown says it is ready, so a use back is read from the game, not from the old list.  Past the bound, or with no bound
  (a fainting character, nothing shed), the cell is given up: the step goes on undetected (the
  last resort, ``GIVE_UP_EVENT`` on stderr).
* wait only while the rest goes on (n1-e life-003, zombie Magic-Eater CL47, Angband 85F,
  2026-12-06 15:30, stall:deep-detection-rod:wait-recharge): its absorbed rod charging, it rested
  ``R10`` on (39,83) 170+ times from turn 4253411, each rest ending after one player turn (2-4
  game turns at speed +25..+35, of the 25-29 an uninterrupted ``R10`` lasts), until the server
  watchdog stopped it (50 identical decisions).  19 awake チロン・ローカスト (a breeder, level 68,
  speed +20), 勇者『イケタ』 and a 巨大タコ were sensed by telepathy only, 9-15 cells off, of races
  never killed (the board's level null, bot-json-output.cpp:400): each move of one disturbs
  (monster-floor/monster-move.cpp:458-464, ``disturb_unknown``, on by default; core/disturbance.cpp:54
  ends the rest), so the rod sheds at the unrested rate and the wait is one decision a player
  turn.  The rest each wait decision sends is measured from the game time the next board shows
  (``_rests_interrupted``): ``INTERRUPTED_REST_LIMIT`` rests in a row that gained under half their
  player turns give the wait up as at the deadline (the floor's ``given_up``, until a detection
  lands), and the ladder below answers the board (the sensed pack's own rules, the walk with the
  step gate's detections).

The step gate (``step_key``, 2026-12-01): every walk of a 50F+ floor, whichever layer answers it,
detects before the step it is about to take onto a cell not trap-detected, when a detection can be
used now.  The rung above (``key``, objectives layer) is reached only where no rung above it answered,
and the safe-now layer's deep_t1_verdict LEAVE walk (deep_teleport ``stuck_key``) and the survival
layer's walks answer first: n1-c life-227 (Zombie Magic-Eater Lv48, HP 994, Angband 89F,
2026-12-01) took 233 ``stuck:deep-walk`` decisions (turns 12956616-12957797) under LEAVE for a
remembered 『ペロロジラ』, 103 of them steps onto a cell still CAVE_UNSAFE (``unsafe_rows``, the first
at turn 12957196), with the absorbed Rod of Detection and 95 Detect Traps charges unused.  Its last
step (17,58) -> (16,59) entered a hidden evil rune (grid/trap.cpp hit_trap TrapType::TY_CURSE, one
of the 18 normal traps of FloorType::select_random_trap at any depth): 2 + 1d3 summons with
PM_ALLOW_UNIQUE (『八岐大蛇』 and a パワー・ワイアーム), then at 89F 88% of the time
(89 > randint1(100)) activate_ty_curse (spells-random.cpp: the mana portal, the space warp, the
statue: mod_paralysis(randint1(3)) with free action unless randint1(125) < skill_sav), and it died
paralysed.  policy_navigation ``_step_toward`` asks ``step_key`` beside its
other pre-step gates (deep_fall_guard, the trap disarm, the warning search), so no mover bypasses it
(scripts/step_gate_lint.py: the gate must ask it, and its census counts every raw direction key
composed past the gate; the three allowed ones are policy ``_town_holder_wait_key`` (town),
``_break_livelock`` (the rejected-move breakout) and policy_fundraising ``_mining_tunnel_key``).
The game's own warning (TR_WARNING, object/warning.cpp process_warning) is answered n by the
executor for every owner, and its cell is latched for every walk (trap_warning): it asks only
12 times in 13 on a hidden trap (:522), and that is what the step gate covers.

Nothing refuses 50F+ without the rod (not decided: the owner was not asked).

Every monster shown (supervisor 2026-11-29, owner 「危険なモンスターを事前に破壊で排除できなかったこと
に問題があると思う。」): the same rule and wait hold while no all-monster detection landed on the
floor visit within me_powers ``DEEP_REDETECT_WALK`` of the player (me_powers
``all_monster_detection_due``: the rod's detect_all, a caster's detect-monsters spell; Detect Evil
shows the EVIL kinds only).  n1-b life-423 arrived on Angband 90F with its absorbed rod charging, cast
the Detect Evil staff in its place and explored; せっかくだから『コンバット越前』 (GOOD) was first known
by telepathy at 16 cells.  The absorbed rod is cast by me_powers' "deep-monsters-undetected"
trigger, a carried one zapped here; with neither ready the player rests up to the real recharge
(``wait_deadline``) before the first step, as for the traps.  No shop sells an all-monster
detection (the Scroll of Detect Invisible shows the invisible ones only, scroll-read-executor.cpp:281),
so nothing is added to the town's supplies.

A wall-digging sound (wall_digger_sound, coordinator 2026-12-19, n1-b life-461 88F: 『破壊スル者』,
EMPTY_MIND and not EVIL, dug unseen to the explorer and killed it from full HP in one player turn):
a sound heard after the floor's latest landed all-monster detection, with no awake hostile shown,
asks for the same detection and the same wait at any distance walked (me_powers
``digger_detection_due``; the zap is ``wall_digger_sound.ZAP_REASON``, the wait
``wall_digger_sound.WAIT_REASON``).  A sound after a give-up re-opens the wait (``_reopened_by_sound``:
on 88F the wait given up at 4845952, its rests cut short by a door basher, was reset by nothing
after it -- the absorbed rod cast at 4846653 by the layer above does not reset it -- when the five
sounds came); the cell keeps its first rest, so the wait ends by the same deadline.
"""

from __future__ import annotations

import sys

from hengbot import (door_detect_cover, fundraising_route, game_messages, me_capability, rod_recharge,
                    wall_digger_sound)
from hengbot.action_count import ENERGY_NEED_MEAN
from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.ladder_rest import FUTILE_REST_LIMIT
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.model import SV_ROD_DETECTION, TVAL_ROD
from hengbot.policy_constants import speed_energy

REASON = "deep-detection-rod"
ZAP_REASON = f"{REASON}:zap"
WAIT_REASON = f"{REASON}:wait-recharge"
RETENTION_BRANCH = "deep-detection-rod"
# The carried rods the retention keeps (supervisor 2026-12-11, DECISIONS.md, under the owner's
# 2026-11-26 permission; the owner's 「持つ」 gave no count).  A stack of N rods zaps N times a
# recharge (inventory/recharge-processor.cpp:81-100: each charging rod takes one off the stack's
# timeout a turn), one rod's recharge being DETECTION_ROD_PVAL ticks (990 game turns).  n1-a
# life-546's 50F+ dives in its incident captures 2026-12-01..05 (about 5,500 decisions, 8-9 rods
# carried) zapped 11 times and never waited; the most zaps within one recharge were 3 (2026-12-03
# 08:21, 791 game turns apart: gaps 471 and 320), so 3 rods cover the rate measured.  Keeping
# every rod picked up was a hoard: 17 (25.5 lb) on 2026-12-11 at 332.4 lb of a 185.0 lb limit.
CARRY_RODS = 3
MEMORY = "_deep_detection_rod"
FAILURES_PER_PLACE = 3
# The owner's 「50F以降」: the rule's depth (as the other 50F+ rules read it, not the admission).
DEPTH = DEEP_FLOOR_DEPTH
# One rest per decision while the rod recharges: player turns (the rod's 99 at most).
WAIT_PLAYER_TURNS = 10
# The longest wait on one cell: a carried rod's full recharge (rod_recharge.DETECTION_ROD_PVAL
# ticks, 990 game turns), the wait the 2026-11-26 rule was made with.  An absorbed rod of n1-c
# life-224 (4 rods, INT index 16: adj_mag_mana 11) sheds 19 a tick unrested, 38 resting, of the
# 1584 a cast adds: 84 and 42 ticks.
MAX_WAIT_TICKS = rod_recharge.DETECTION_ROD_PVAL
GIVE_UP_EVENT = f"{REASON}:wait-given-up"
# The rests in a row the game cut short before the wait is given up (n1-e life-003, the module
# docstring's "interrupted"): ladder_rest's futile-rest count, the same allowance for a rest
# disturbed before its first regeneration tick.
INTERRUPTED_REST_LIMIT = FUTILE_REST_LIMIT
# me_powers' trigger of the trap detections cast before a step out of the detected area.
TRIGGER = "deep-undetected-step"
FAILED = frozenset({"うまくロッドを使えなかった。", "You failed to use the rod properly."})


def is_rod(item) -> bool:
    """An identified Rod of Detection."""
    return (getattr(item, "tval", None) == TVAL_ROD and item.sval == SV_ROD_DETECTION
            and getattr(item, "aware", False) and getattr(item, "count", 0) > 0)


def applies(snapshot) -> bool:
    """The character's recall depth, or the floor it stands on, is 50F or deeper."""
    if fundraising_route.recall_depth(snapshot) >= DEPTH:
        return True
    return not snapshot.in_town and snapshot.dungeon_level >= DEPTH


def absorbed(policy, snapshot) -> bool:
    """A Magic-Eater's absorbed Rod of Detection."""
    return (snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
            and me_capability.count(policy, snapshot, "rod", SV_ROD_DETECTION) > 0)


def carried(snapshot):
    """The pack's first Rod of Detection stack, or None."""
    return next((item for item in snapshot.inventory if is_rod(item)), None)


def owned(policy, snapshot) -> bool:
    """A rod carried, at Home or absorbed."""
    home = getattr(policy, "_home_knowledge_items", ()) or ()
    return (carried(snapshot) is not None or absorbed(policy, snapshot)
            or any(is_rod(item) for item in home))


def purchase_wanted(policy, snapshot) -> bool:
    """bm_destruction_fund's "detection-rod" row: 50F+ and no rod owned."""
    return applies(snapshot) and not owned(policy, snapshot)


def retained_count(snapshot, item) -> int:
    """``CARRY_RODS`` of the carried rods are kept (never shelved, sold or destroyed) while the
    rule applies; the rods past them are surplus (the weight relief sells them)."""
    return min(item.count, CARRY_RODS) if is_rod(item) and applies(snapshot) else 0


def home_missing(policy, snapshot, item) -> int:
    """1 when ``item`` is the Home rod to take out: the rule applies, none is carried or absorbed."""
    if not is_rod(item) or not applies(snapshot):
        return 0
    home = [stock for stock in (getattr(policy, "_home_knowledge_items", ()) or ()) if is_rod(stock)]
    if not home or item is not home[0]:
        return 0
    return int(carried(snapshot) is None and not absorbed(policy, snapshot))


def _ready(item) -> int:
    """The rods of the stack not charging."""
    charging = (item.charging_count if item.charging_count is not None
                else (item.count if item.charging else 0))
    return max(0, item.count - charging)


def _unsafe(snapshot, position) -> bool | None:
    """The board's CAVE_UNSAFE of ``position`` (not trap-detected), None without the rows."""
    rows = snapshot.unsafe_rows
    if rows is None or snapshot.unsafe_rows_malformed:
        return None
    if not (0 <= position.y < len(rows)) or not (0 <= position.x < len(rows[position.y])):
        return True
    return bool(rows[position.y][position.x])


def undetected_step(policy, snapshot) -> bool:
    """A walkable neighbour of the player is not trap-detected: the board's ``unsafe_rows``, else
    outside every trap detection door_detect_cover noted on this floor visit."""
    for cell in policy._walkable_neighbors(snapshot, snapshot.player.position):
        unsafe = _unsafe(snapshot, cell)
        if unsafe is None:
            unsafe = not door_detect_cover.trap_covered(policy, (cell.y, cell.x))
        if unsafe:
            return True
    return False


def _memory(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        memory = {"floor": snapshot.floor_key, "pending": None, "failed": {}}
        setattr(policy, MEMORY, memory)
    # The running wait (first rest's turn, cell, last decision sequence) and the given-up cells
    # (a record pickled before 2026-11-28 lacks them).
    memory.setdefault("wait", None)
    memory.setdefault("given_up", set())
    # The last rest's measure (``_rests_interrupted``; a record pickled before 2026-12-07 lacks it).
    memory.setdefault("rest", None)
    return memory


def observe(policy, snapshot) -> None:
    """Every decision: settle the last zap (a failure counts at its place; a zap that landed is an
    all-monster detection there, ``landed_places``)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key or memory["pending"] is None:
        return
    turn, position = memory["pending"]
    if snapshot.turn == turn:
        return
    memory["pending"] = None
    if game_messages.shows(snapshot.messages, FAILED):
        memory["failed"][position] = memory["failed"].get(position, 0) + 1
    else:
        memory.setdefault("landed", []).append(position)
        memory.setdefault("landed_at", []).append((position, turn))


def landed_places(policy, snapshot) -> tuple:
    """Where a carried rod's zap landed on this floor visit."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return ()
    return tuple(memory.get("landed", ()))


def landed_casts(policy, snapshot) -> tuple:
    """(cell, radius, turn) of each carried rod's zap that landed on this floor visit (a record
    pickled before 2026-12-08 has no turns: none).  detect_all's radius is DETECT_RAD_DEFAULT
    (cmd-zaprod.cpp:107; a zap is never powerful here), a third in a DARKNESS dungeon or one not
    known (the smaller circle is the safe reading of what it covered)."""
    from hengbot import me_powers  # import cycle

    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != snapshot.floor_key:
        return ()
    info = getattr(policy, "_dungeon_knowledge", {}).get(snapshot.floor_key[0])
    radius = me_powers.DETECT_RAD // 3 if info is None or "DARKNESS" in info.flags else me_powers.DETECT_RAD
    return tuple((position, radius, turn) for position, turn in memory.get("landed_at", ()))


def landed_turns(policy, snapshot) -> tuple:
    """The game turns of the carried rod's zaps that landed on this floor visit (``landed_casts``)."""
    return tuple(turn for _position, _radius, turn in landed_casts(policy, snapshot))


def _monsters_undetected(policy, snapshot) -> bool:
    from hengbot import me_powers  # import cycle
    return me_powers.all_monster_detection_due(policy, snapshot, landed_places(policy, snapshot))


def _digger_undetected(policy, snapshot) -> bool:
    """A wall-digging sound no detection answered yet (me_powers ``digger_detection_due``)."""
    from hengbot import me_powers  # import cycle
    return me_powers.digger_detection_due(policy, snapshot, landed_turns(policy, snapshot))


def _reopened_by_sound(policy, snapshot, memory) -> bool:
    """The floor's given-up wait is open again: a wall-digging sound came after the give-up
    (coordinator 2026-12-19, n1-b life-461 88F: the wait given up at 4845952 on rests cut short by a
    door basher was still given up when the five sounds of 4847026-4847346 came).  The re-opened wait keeps the
    cell's first rest (``_give_up``), so it ends by the same deadline."""
    if not memory["given_up"] or not wall_digger_sound.heard_since(
            policy, snapshot, memory.get("given_up_turn")):
        return False
    memory["given_up"] = False
    memory["rest"] = None
    return True


def _deep_floor(snapshot) -> bool:
    return (not snapshot.in_town and snapshot.dungeon_level >= DEPTH
            and snapshot.store is None and not getattr(snapshot, "inside_arena", False))


def _trap_detection_ready(policy, snapshot) -> bool:
    """An absorbed power of me_powers' ``TRIGGER`` rows with a use: the Rod of Detection, else the
    Detect Traps staff (me_powers casts the first by its priority on the floor occasion)."""
    from hengbot import me_powers
    return any(TRIGGER in power.triggers and me_capability.charges(policy, snapshot, *power.ident) > 0
               for power in me_powers.POWERS)


def _absorbed_recharge(policy, snapshot):
    """(the most ticks a wait for the absorbed rod can take: a full recharge from a cast, the turn
    its list should show a use again at the rested rate), from the list last shown and the board
    (rod_recharge); None when the board does not give them."""
    from hengbot.me_power_success import int_index
    entry = (getattr(policy, "_me_device_lists", None) or {}).get("rod")
    row = me_capability.observed_row(policy, "rod", SV_ROD_DETECTION)
    index = int_index(snapshot.player)
    unrested = rod_recharge.regen_amount(snapshot.player.food_state, resting=False)
    rested = rod_recharge.regen_amount(snapshot.player.food_state, resting=True)
    if entry is None or row is None or index is None or unrested is None:
        return None
    count, charging = row.get("max"), row.get("charging")
    if not isinstance(count, int) or not isinstance(charging, int):
        return None
    longest = rod_recharge.absorbed_ready_ticks(count, count, index, unrested)
    soonest = rod_recharge.absorbed_ready_ticks(count, charging, index, rested)
    if longest is None or soonest is None:
        return None
    return longest, entry[0] + rod_recharge.game_turns(soonest)


def wait_deadline(policy, snapshot, memory, rod, recharge):
    """The last turn the wait on this cell may rest to, or None when the recharge cannot be
    bounded (no wait); ``recharge`` is the absorbed rod's ``_absorbed_recharge``.

    The wait lasts at most the real recharge of the rod held from the first rest on the cell: a
    carried rod's pval ticks, an absorbed rod's full recharge at the unrested rate; with both, the
    sooner; never more than ``MAX_WAIT_TICKS``."""
    if rod_recharge.regen_amount(snapshot.player.food_state, resting=False) is None:
        return None  # fainting: the regeneration may be 0 (starving), nothing recharges
    here = snapshot.player.position
    wait = memory["wait"]
    longest = rod_recharge.game_turns(MAX_WAIT_TICKS)
    if wait is None or wait[1] != here or snapshot.turn - wait[2] > longest:
        wait = (snapshot.turn, here, snapshot.turn)
    memory["wait"] = (wait[0], here, snapshot.turn)
    ticks = [MAX_WAIT_TICKS]
    if rod is not None:
        ticks.append(rod_recharge.carried_ready_ticks())
    if recharge is not None:
        ticks.append(recharge[0])
    return wait[0] + rod_recharge.game_turns(min(ticks))


def _rest_game_turns(snapshot) -> int:
    """The game turns one uninterrupted ``R{WAIT_PLAYER_TURNS}`` rest lasts at the board's speed
    (a player turn is ENERGY_NEED 100 energy, gained extract_energy[speed] a game turn)."""
    energy = max(1, speed_energy(snapshot.player.speed))
    return -(-WAIT_PLAYER_TURNS * ENERGY_NEED_MEAN // energy)


def _rests_interrupted(policy, snapshot, memory) -> int:
    """The consecutive rests of this wait the game cut short, this decision's rest counted from
    the game time the previous one gained.  The previous decision must be this wait's rest on
    this cell (the policy's decision sequence; a policy without one measures nothing); a rest
    that gained less than half its player turns was interrupted, a longer one resets the count.
    The record is ``memory["rest"]``: (decision sequence, turn, cell, interrupted)."""
    sequence = getattr(policy, "_decision_sequence", None)
    here = snapshot.player.position
    last = memory.get("rest")
    interrupted = 0
    if (isinstance(sequence, int) and last is not None and last[0] == sequence - 1
            and last[2] == here):
        gained = snapshot.turn - last[1]
        interrupted = last[3] + 1 if 2 * gained < _rest_game_turns(snapshot) else 0
    memory["rest"] = (sequence, snapshot.turn, here, interrupted)
    return interrupted


def _give_up(memory, snapshot, deadline, cause="deadline") -> None:
    """Give the wait up on this floor: the step goes on undetected.  The running wait's record
    (first rest, cell) is kept, so a wait re-opened on the same cell by a later wall-digging sound
    (``key``) ends at the same deadline: one cell never rests past one real recharge."""
    memory["given_up"] = True
    memory["given_up_turn"] = snapshot.turn
    memory["rest"] = None
    position = snapshot.player.position
    why = (f"{INTERRUPTED_REST_LIMIT} rests in a row ended by the game before half their turns"
           if cause == "interrupted" else f"the rod held was not ready by turn {deadline}")
    print(f"<{GIVE_UP_EVENT}> turn {snapshot.turn} at ({position.y},{position.x}): {why}; "
          "stepping on undetected", file=sys.stderr)


def _zap_key(policy, snapshot, rod, memory, reason: str = ZAP_REASON) -> str | None:
    """The zap of the carried rod ``rod`` when one of its rods is ready, else None."""
    from hengbot.item_reservation import reserved_item_command

    if rod is None or _ready(rod) <= 0:
        return None
    zap = reserved_item_command(policy, snapshot, "rod", rod)
    if zap is None:
        return None
    memory["pending"] = (snapshot.turn, snapshot.player.position)
    memory["wait"], memory["given_up"] = None, False
    policy.last_reason = reason
    return zap


def zap_ready(snapshot) -> bool:
    """A carried rod is ready on a 50F+ floor (deep_t1_verdict's re-detection)."""
    rod = carried(snapshot)
    return _deep_floor(snapshot) and rod is not None and _ready(rod) > 0


def zap_now_key(policy, snapshot) -> str | None:
    """The carried rod's zap now (deep_t1_verdict's re-detection), else None; it lands as every
    zap of ``key`` does (``observe``)."""
    if not zap_ready(snapshot):
        return None
    return _zap_key(policy, snapshot, carried(snapshot), _memory(policy, snapshot))


def step_key(policy, snapshot, step) -> str | None:
    """The trap detection in place of a 50F+ step onto ``step`` not trap-detected yet, else None
    (the step is taken).  Asked by policy_navigation ``_step_toward``, the one walk every mover
    composes, so no rung of any layer steps out of the detected area while a detection can be used
    now (n1-c life-227, the module docstring's ``STEP_GATE``): the carried rod's zap, else the
    absorbed powers (or a caster's spells) of me_powers' ``TRIGGER`` -- their own gates hold (the
    hostile rule, the failures at the place).  A rod only recharging, a refused cast or no means:
    None, the step (the wait for the recharge stays the objectives layer's ``key``).  Below the
    low-HP walk line the step is left to the walk's own low-HP gate (policy ``_low_hp_walk_gate``:
    the heal, the escape read), which answers walk keys only; the next walk detects.  Not on the
    99F/100F battle's floors (angband_finale ``on_finale_floor``, as deep_t1_verdict leaves them to
    their own plan): the battle's *Destruction* laps and sweep walks (owner 2026-11-20) keep their
    order, and its circles are trap-free once destroyed (destroy_area clears CAVE_UNSAFE in its
    radius, spell-kind/spells-floor.cpp:258-260)."""
    from hengbot import angband_finale, me_powers

    if (not _deep_floor(snapshot) or step == snapshot.player.position
            or angband_finale.on_finale_floor(snapshot)):
        return None
    player = snapshot.player
    if player.blind or player.confused or player.hallucinated:
        return None
    if policy._low_hp_walk_gate_active(snapshot)[1]:
        return None
    unsafe = _unsafe(snapshot, step)
    if unsafe is None:
        unsafe = not door_detect_cover.trap_covered(policy, (step.y, step.x))
    if not unsafe:
        return None
    rod = carried(snapshot)
    if rod is not None and me_powers.utility_device_permitted(policy, snapshot):
        memory = _memory(policy, snapshot)
        if memory["failed"].get(player.position, 0) < FAILURES_PER_PLACE:
            zap = _zap_key(policy, snapshot, rod, memory)
            if zap is not None:
                return zap
    return me_powers.power_key(policy, snapshot, me_powers.FLOOR, only=TRIGGER)


def key(policy, snapshot) -> str | None:
    """On 50F+, before a step out of the trap-detected area: zap the carried rod, else leave an
    absorbed trap detection with a use to me_powers, else wait for the rod held (carried or
    absorbed) to recharge, at most its real recharge (``wait_deadline``).  A wall-digging sound no
    detection answered asks the same (``_digger_undetected``, the module docstring)."""
    from hengbot import me_device_attacks, me_powers

    if not _deep_floor(snapshot):
        return None
    player = snapshot.player
    if player.blind or player.confused or player.hallucinated:
        return None
    rod = carried(snapshot)
    eaten = absorbed(policy, snapshot)
    if rod is None and not eaten:
        return None
    if not me_powers.utility_device_permitted(policy, snapshot):
        return None
    traps = undetected_step(policy, snapshot)
    digger = _digger_undetected(policy, snapshot)
    monsters = digger or _monsters_undetected(policy, snapshot)
    if not traps and not monsters:
        return None
    memory = _memory(policy, snapshot)
    here = player.position
    if memory["failed"].get(here, 0) >= FAILURES_PER_PLACE:
        return None
    zap = _zap_key(policy, snapshot, rod, memory,
                   wall_digger_sound.ZAP_REASON if digger else ZAP_REASON)
    if zap is not None:
        return zap
    if monsters and eaten and me_capability.charges(policy, snapshot, "rod", SV_ROD_DETECTION) > 0:
        # me_powers' "deep-monsters-undetected" (or, for a sound, "deep-digger-heard") casts it
        # (safe-now layer), as the trap trigger.
        memory["wait"], memory["given_up"] = None, False
        return None
    if not monsters and _trap_detection_ready(policy, snapshot):
        # Cast by me_powers' floor occasion (safe-now layer); declined there (its hostile rule,
        # its failures), it is not waited for either.
        memory["wait"], memory["given_up"] = None, False
        return None
    recharge = _absorbed_recharge(policy, snapshot) if eaten else None
    if recharge is not None and snapshot.turn >= recharge[1]:
        # The rested rate has the absorbed rod ready: the game shows its list again before the
        # next decision (me_powers_refresh.resume_read_key, no game time).
        me_device_attacks.mark_stale(policy, {"rod"})
    if digger:
        _reopened_by_sound(policy, snapshot, memory)
    if player.recalling or policy._physical_hostiles(snapshot) or memory["given_up"]:
        return None
    deadline = wait_deadline(policy, snapshot, memory, rod, recharge)
    if deadline is None or snapshot.turn > deadline:
        _give_up(memory, snapshot, deadline)
        return None
    if _rests_interrupted(policy, snapshot, memory) >= INTERRUPTED_REST_LIMIT:
        _give_up(memory, snapshot, deadline, cause="interrupted")
        return None
    # The rod recharges: rest in place (a monster coming into view cuts the rest short, and the
    # ladder above answers it).
    policy._nav_exhausted = False
    policy._nav_stall_count = 0
    policy._recent.clear()  # the rest's standing still must not read as an oscillation
    policy.last_reason = wall_digger_sound.WAIT_REASON if digger else WAIT_REASON
    return f"R{WAIT_PLAYER_TURNS}\r"
