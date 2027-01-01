"""Small dependency-free constants shared by policy and its executors."""

import math
from enum import Enum

from hengbot import reasons, torch_release
from hengbot.town_visit_plan import CYCLE_BREAK_REASON, STAGE_DEADLINE_STOP_PREFIX
from hengbot.approach_answer import WAIT_STOP_PREFIX as APPROACH_WAIT_STOP_PREFIX
from hengbot.equipment_visit_journal import BANNED_STUCK_PREFIX as BANNED_GEAR_STUCK_STOP_PREFIX
from hengbot.model import (
    Position, SV_SCROLL_TELEPORT, TVAL_ARROW, TVAL_BOLT, TVAL_SHOT,
    STORE_ALCHEMIST,
    STORE_ARMOURY,
    STORE_BLACK,
    STORE_GENERAL,
    STORE_HOME,
    STORE_MAGIC,
    STORE_TEMPLE,
    STORE_WEAPON,
    SPELLBOOK_TVALS,
    SV_POTION_ENLIGHTENMENT,
    SV_POTION_HEALING,
    SV_POTION_LIFE,
    SV_POTION_RESIST_COLD,
    SV_POTION_RESTORE_EXP,
    SV_POTION_RESTORE_STR,
    SV_POTION_SLEEP,
    SV_POTION_STAR_HEALING,
    SV_SCROLL_BLESSING,
    SV_SCROLL_DETECT_DOOR,
    SV_SCROLL_DETECT_INVISIBLE,
    SV_SCROLL_DETECT_ITEM,
    SV_SCROLL_DETECT_TRAP,
    SV_SCROLL_HOLY_CHANT,
    SV_SCROLL_LIGHT,
    TVAL_AMULET,
    TVAL_BOOTS,
    TVAL_BOTTLE,
    TVAL_BOW,
    TVAL_CAPTURE,
    TVAL_CARD,
    TVAL_CLOAK,
    TVAL_CROWN,
    TVAL_CRUSADE_BOOK,
    TVAL_DIGGING,
    TVAL_DRAG_ARMOR,
    TVAL_FIGURINE,
    TVAL_FLASK,
    TVAL_FOOD,
    TVAL_GLOVES,
    TVAL_HAFTED,
    TVAL_HARD_ARMOR,
    TVAL_HELM,
    TVAL_HISSATSU_BOOK,
    TVAL_LIFE_BOOK,
    TVAL_LITE,
    TVAL_POLEARM,
    TVAL_POTION,
    TVAL_RING,
    TVAL_ROD,
    TVAL_SCROLL,
    TVAL_SHIELD,
    TVAL_SOFT_ARMOR,
    TVAL_SPIKE,
    TVAL_STAFF,
    TVAL_STATUE,
    TVAL_SWORD,
    TVAL_WAND,
    TVAL_WHISTLE,
)

# When the character dies, Hengband leaves the command loop for the tombstone,
# death-info, and high-score shutdown chain and emits no more snapshots. Escape
# nudges cannot revive it, so eight fruitless observations trigger recovery.
#
# The terminal sender owns the measured eight-observation recovery allowance.
# Derived consumers are enumerated here: equipment-mutation release and the
# restore/mining wield ladders deliberately mirror that observation bound.
# Mining mark bumps use the same derived retry budget.  Threat-free readiness
# is a separate literal allowance in policy.py.
TERMINAL_NUDGE_LIMIT = 8

# Native travel symbols indexed by store number.  Kept here so policy and the
# emit-time ownership check share one definition without an import cycle.
# The travel command's point selector (target/grid-selector.cpp:100-113, the
# tgt_pt_symbol_call_back table) jumps to the store whose terrain symbol is
# '1'..'9' on the keys ! " # $ % & ' ( ); the terrain symbols are those of
# lib/edit/TerrainDefinitions.jsonc (GENERAL_STORE '1' .. HOME '8', BOOKSTORE
# '9').  The Museum's '0' is selected only under the roguelike keyset
# (grid-selector.cpp:256-262; the original keyset's '0' selects the cursor), so
# it has no entry and is walked to.  Read only through
# ``town_travel_store_symbol`` (scripts/store_travel_symbol_lint.py): a store
# number without a symbol answers None, never an IndexError (n1-a life-546
# 2026-12-01 14:33:51, the weight relief's travel to the Bookstore).
TOWN_TRAVEL_STORE_SYMBOLS = ("!", '"', "#", "$", "%", "&", "'", "(", ")")


def town_travel_store_symbol(store_type) -> str | None:
    """The native travel selector key of ``store_type``, or None when the game's
    travel cannot select that store (the caller walks)."""
    if isinstance(store_type, int) and 0 <= store_type < len(TOWN_TRAVEL_STORE_SYMBOLS):
        return TOWN_TRAVEL_STORE_SYMBOLS[store_type]
    return None


def town_travel_store_key(store_type) -> str | None:
    """The native travel command to ``store_type``'s entrance, or None (walk).

    A leading Escape dismisses a lingering -more- or prompt before the
    backtick opens native travel; ``n`` declines the travel-continuation
    prompt (cmd-travel.cpp decide_travel_goal) and ``.`` selects the point.
    """
    symbol = town_travel_store_symbol(store_type)
    return None if symbol is None else f"\x1b`n{symbol}."


EQUIPMENT_MUTATION_RELEASE_LIMIT = TERMINAL_NUDGE_LIMIT

WAIT_KEY = "5"
LEAVE_STORE_KEY = "\x1b"
PACK_CAPACITY = 23
FOOD_TYPE_RATION = 0
FOOD_TYPE_MANA = 4
# Food states at which starvation outranks a one-shot quest's exit lock
# (the starvation gate leaves by the exit stairs).
STARVING_FOOD_STATES = frozenset({"weak", "fainting"})
HEAVY_CURSE_TAG = "HEAVY_CURSE"
UP_STAIRS_KEY = "<"
DOWN_STAIRS_KEY = ">"
# The down staircase underfoot taken in place of a WAIT (owner 2026-11-07).
DOWN_STAIRS_LAST_RESORT_REASON = "emergency:stairs-down"
# The up staircase underfoot back to a floor an escape left (fled_floor_stairs), taken in place of a
# WAIT when nothing else is left (upstairs-one-answer-1218: every other rung refuses it).
UP_STAIRS_BACK_LAST_RESORT_REASON = "emergency:stairs-back"
SELL_KEY = "d"
BUY_KEY = "p"
BUY_CONFIRM_SUFFIX = "\r"
FOOD_MIN_SVAL = 32
STORE_STUCK_LIMIT = 8
SELL_ATTEMPT_LIMIT = 3
SHOP_APPROACH_STUCK_LIMIT = 12
HOME_VISIT_LIMIT = 300
# Historical import compatibility; no calibration visit is created.
CALIBRATION_HOME_VISIT_LIMIT = HOME_VISIT_LIMIT
UNUSED_DIVE_LIMIT = 3
AMMO_CARRY_TARGET = 99
TORCH_THROW_TARGET = 10
EMERGENCY_POTION_CARRY_TARGET = 10
# Source: player-status-table.cpp adj_str_wgt. Values become internal
# decipounds after multiplication by 50 in calc_weight_limit().
ADJ_STR_WEIGHT_LIMIT = (
    10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25,
    26, 27, 28, 29, 30, 31, 31, 32, 32, 33, 33, 34, 34, 35, 35, 36,
    36, 37, 37, 38, 38, 39,
)
PLAYER_CLASS_BERSERKER = 23
DESTROY_COMMAND = "k"
CHARACTER_DUMP_MACRO = "Cf\ry\x1b\x1b"
HOME_CHARACTER_DUMP_MACRO = "Cf\ry\x1b"
HOME_KNOWLEDGE_MACRO = "~9\x1b"
# Protocol 3: the two-weapon / shield skill_exp are printed only by the
# knowledge skill list (cmd-knowledge.cpp case 'f'), whose JSON the emitter
# publishes before the file viewer opens.  Closed like ``~9``.
SKILL_KNOWLEDGE_MACRO = "~f\x1b"
EQUIPMENT_TRANSACTION_CONFIRMATION_LIMIT = STORE_STUCK_LIMIT

LOW_VALUE_POTION_SVALS = frozenset({28, 34})

SPEED_ENERGY_90 = (
    3, 3, 3, 3, 3, 4, 4, 4, 4, 4,
    5, 5, 5, 5, 6, 6, 7, 7, 8, 9,
    10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
    20, 21, 22, 23, 24, 25, 26, 27, 28, 29,
    30, 31, 32, 33, 34, 35, 36, 36, 37, 37,
    38, 38, 39, 39, 40, 40, 40, 41, 41, 41,
    42, 42, 42, 43, 43, 43, 44, 44, 44, 44,
    45, 45, 45, 45, 45, 46, 46, 46, 46, 46,
    47, 47, 47, 47, 47, 48, 48, 48, 48, 48,
    49, 49, 49, 49, 49, 49, 49, 49, 49, 49,
    49, 49, 49, 49, 49, 49, 49, 49, 49, 49,
)


def speed_energy(speed: int) -> int:
    """Hengband core/speed-table.cpp extract_energy, including slow actors."""
    if speed < 70:
        return 1
    if speed < 88:
        return 2
    if speed < 90:
        return 3
    if speed >= 200:
        return 49
    return SPEED_ENERGY_90[speed - 90]


# Most energy one 100-energy player action can cost: core/speed-table.h
# ENERGY_NEED() is randnor(100, 25), and term/z-rand.cpp randnor sums twelve
# 16-bit uniforms, so it is truncated at mean +/- 6 sigma (100 + 150).
PLAYER_ACTION_ENERGY_MAX = 100 + 6 * 25

# USER DECISION 2026-11-10 (n1-a life-506, 「確率が一定以上の時だけ」, verbatim):
# 「次の手番までに盲目・混乱を受ける確率（魔法防御・耐性を入れて計算）が10%以上の
# 時だけ、1ターン失う分を被害に足して逃げを考える。今回なら戦い続ける。」
# The scroll-lock escape (_ranged_scroll_lock_escape_needed) charges the lost
# cure turn only when that probability reaches this value.
SCROLL_LOCK_ESCAPE_PROBABILITY = 0.10

# A monster's spell range and projection length: AngbandSystem::
# get_max_range() is 18 outside the monster arena (angband-system.cpp:45-48);
# make_attack_spell gives up beyond it without a counter-attack target
# (mspell-attack.cpp:318-321) and projectable() walks at most that far
# (projection-path-calculator.cpp:262-270).
MONSTER_SPELL_MAX_RANGE = 18


# The unseen attacker's reverse-choke retreat (policy_supply._unseen_retreat_key).
UNSEEN_REVERSE_REASON = "unseen:reverse-choke"

DIRECTION_KEYS: dict[tuple[int, int], str] = {
    (-1, -1): "7",
    (-1, 0): "8",
    (-1, 1): "9",
    (0, -1): "4",
    (0, 1): "6",
    (1, -1): "1",
    (1, 0): "2",
    (1, 1): "3",
}
NEIGHBOR_OFFSETS = tuple(DIRECTION_KEYS.keys())
# The (dy, dx) a direction command steps by.
DIRECTION_DELTAS: dict[str, tuple[int, int]] = {key: offset for offset, key in DIRECTION_KEYS.items()}
CARDINAL_OFFSETS = ((-1, 0), (0, -1), (0, 1), (1, 0))
STORE_RESTOCK_WAIT_TURNS = 1000
STORE_RESTOCK_REST_GAME_TURNS = 3000
STORE_RETRY_TURNS = 5000
# Game fact, not a tunable: a store restocks only on the player's own entry
# once (game_turn - last_visit) / (TURNS_PER_TICK * STORE_TICKS) >= 1
# (store/cmd-store.cpp:93-101; gamevalue.h TURNS_PER_TICK 10, store.h
# STORE_TICKS 1000).  SOL-DESIGN-store-reentry-20261003 3.3.2.
STORE_MAINTENANCE_INTERVAL_TURNS = 10 * 1000
# In-store shop operations (SOL-DESIGN-store-reentry-20261003 3.1/3.2).
IN_STORE_BUY_REASON = "shop:in-store-buy"
IN_STORE_SELL_REASON = "shop:in-store-sell"
IN_STORE_INSCRIBE_REASON = "shop:in-store-inscribe"
IN_STORE_DONE_REASON = "shop:in-store-done"
IN_STORE_OPERATION_REASONS = frozenset({
    IN_STORE_BUY_REASON, IN_STORE_SELL_REASON, IN_STORE_INSCRIBE_REASON,
})
IN_STORE_BREAKER_REASON_PREFIX = "store:in-store-breaker:"
IN_STORE_BREAKER_FILE_NAME = "in-store-breaker.json"
PROBE_LIMIT = 2
READ_KEY = "r"
RANGED_MAX_DISTANCE = 10
CHEST_DROP_KEY = "d"
CHEST_SEARCH_KEY = "s"
CHEST_DISARM_KEY = "D"
CHEST_OPEN_KEY = "o"
# Owner 2026-11-26 (n1-a life-538, Anti-magic cave 47F: six searches at skill_srh 16 missed a
# large iron chest's summon trap, a 35% chance, and its opening summoned the crowd that killed
# the warrior): 「探す回数を増やし、外せない罠は開けない」, every depth and every chest kind.
# search() finds an adjacent chest's trap at skill_srh% a press (player-move.cpp search ->
# discover_hidden_things), a tenth of it blind, unlit or hallucinating; the chest is searched
# until the chance its trap is still hidden is about CHEST_SEARCH_MISS_TARGET (20 presses at 16).
CHEST_SEARCH_MISS_TARGET = 0.03
# The floor of the skill the presses are computed from (an unreported skill counts as this):
# it is also what bounds the presses, CHEST_SEARCH_BUDGET.
CHEST_SEARCH_MIN_SKILL = 5


def chest_search_presses(search_skill: int | None) -> int:
    """Searches that leave a chest trap hidden about CHEST_SEARCH_MISS_TARGET of the time."""
    skill = CHEST_SEARCH_MIN_SKILL if search_skill is None else search_skill
    chance = min(max(skill, CHEST_SEARCH_MIN_SKILL), 99) / 100
    return max(1, round(math.log(CHEST_SEARCH_MISS_TARGET) / math.log(1 - chance)))


CHEST_SEARCH_BUDGET = chest_search_presses(None)
CHEST_DISARM_BUDGET = 2
CHEST_OPEN_BUDGET = 8
CHEST_COLLECT_BUDGET = 32
# A chest trap can hurt: a floor chest is waited for, and a carried chest left
# shut, below this share of max HP (policy_identification's chest processing).
CHEST_OPEN_MIN_HP_RATIO = 0.8
USE_STAFF_KEY = "u"
ZAP_ROD_KEY = "z"
FULL_IDENTIFY_DISMISS_SUFFIX = LEAVE_STORE_KEY * 8
# Inside a building an Escape leaves it (cmd-building.cpp), so a batch of
# Library *Identify* operations dismisses screen_object's pages and the
# message -more- with spaces: the building loop ignores a key that is not one
# of its action letters (D34 morivant-full-identify:library).
BUILDING_IDENTIFY_DISMISS_SUFFIX = " " * 8
LOOT_THREAT_DAMAGE_RATIO = 0.25
LOOT_DEFER_BLOCKERS = frozenset(
    {"summoner-visible", "multiplier-visible", "material-threat", "paralyzer-ring"}
)
IDENTIFY_PRESSURE_FREE_SLOTS = 3
IDENTIFY_FAIL_LIMIT = 3
IDENTIFY_PURCHASE_MAX = 5
DETECTION_SCROLL_BUFFER = 5
# The owner's one displayed success rate for a device or an absorbed power, in
# percent as the game lists it (cmd-magiceat.cpp prints the fail percent):
# 2026-10-31 「*破壊*の杖のみ、成功率が80%以上なら取り込んだ魔力を要求に数える」,
# 2026-11-01 「スピードの杖の取り込み後、成功率が80%以上なら…」, 2026-11-05
# 「体力回復の杖/ロッドが成功率80%を超えている場合は使用を選択肢に入れる」 and the
# carried Staff of Identify's floor.  me_capability.RELIABLE_MIN_SUCCESS and
# arena_odds.HEALING_MIN_SUCCESS are this number.
RELIABLE_MIN_SUCCESS_PERCENT = 80
# The same floor as a fraction, for the modelled rates (``_identify_staff_success_rate``).
STAFF_IDENTIFY_MIN_SUCCESS = RELIABLE_MIN_SUCCESS_PERCENT / 100
FUNDRAISING_GOLD_TARGET = 15000
FUNDRAISING_KIT_RESERVE = 100
CROSS_TOWN_SHOPPING_RESERVE = 1000
HOME_BATCH_RESERVED_SLOTS = 3

STORE_RESTOCK_REASON_NAMES = {
    STORE_HOME: "home",
    STORE_GENERAL: "general",
    STORE_WEAPON: "weapon",
    STORE_TEMPLE: "temple",
    STORE_ALCHEMIST: "alchemist",
    STORE_MAGIC: "magic",
    STORE_BLACK: "black-market",
    STORE_ARMOURY: "armoury",
}

STORE_ACCEPTED_TVALS = {
    STORE_GENERAL: frozenset(
        {
            TVAL_WHISTLE, TVAL_FOOD, TVAL_LITE, TVAL_FLASK, TVAL_SPIKE,
            TVAL_SHOT, TVAL_ARROW, TVAL_BOLT, TVAL_DIGGING, TVAL_CLOAK,
            TVAL_BOTTLE, TVAL_FIGURINE, TVAL_STATUE, TVAL_CAPTURE, TVAL_CARD,
        }
    ),
    STORE_ARMOURY: frozenset(
        {
            TVAL_BOOTS, TVAL_GLOVES, TVAL_CROWN, TVAL_HELM, TVAL_SHIELD,
            TVAL_CLOAK, TVAL_SOFT_ARMOR, TVAL_HARD_ARMOR, TVAL_DRAG_ARMOR,
        }
    ),
    STORE_WEAPON: frozenset(
        {
            TVAL_SHOT, TVAL_ARROW, TVAL_BOLT, TVAL_BOW, TVAL_DIGGING,
            TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD, TVAL_HISSATSU_BOOK,
        }
    ),
    STORE_TEMPLE: frozenset(
        {TVAL_LIFE_BOOK, TVAL_CRUSADE_BOOK, TVAL_SCROLL, TVAL_POTION, TVAL_HAFTED}
    ),
    STORE_ALCHEMIST: frozenset({TVAL_SCROLL, TVAL_POTION}),
    STORE_MAGIC: frozenset(
        (SPELLBOOK_TVALS - {TVAL_LIFE_BOOK, TVAL_CRUSADE_BOOK, TVAL_HISSATSU_BOOK})
        | {TVAL_AMULET, TVAL_RING, TVAL_STAFF, TVAL_WAND, TVAL_ROD,
           TVAL_SCROLL, TVAL_POTION, TVAL_FIGURINE}
    ),
}

TOWN_TRAVEL_STALL_LIMIT = 8
TOWN_TRAVEL_TURN_STALL_LIMIT = 12
TOWN_STOP_PASS_LIMIT = 3
TOWN_CYCLE_BREAK_LIMIT = 2  # second cycle in one town visit -> visible stop
STAIR_OBSERVATION_WAIT_LIMIT = TOWN_TRAVEL_STALL_LIMIT

OPEN_KEY = "o"
# do_cmd_close (cmd-open-close.cpp); with easy_open it takes the direction itself when one
# open door is around (observed_input EASY_DIRECTION_COMMANDS).
CLOSE_KEY = "c"
# The commands whose direction the game may take itself (easy_open / easy_disarm, both on):
# open, close and disarm (CHEST_DISARM_KEY), cmd-open-close.cpp.  observed_input sends the
# command alone and releases the direction only at the observed direction question.
EASY_DIRECTION_COMMANDS = OPEN_KEY + CLOSE_KEY + CHEST_DISARM_KEY
# do_cmd_alter (input-key-processor.cpp '+'): attacks a monster in the
# direction, seen or not (cmd-others.cpp exe_alter).
ALTER_KEY = "+"
VISIT_PENALTY = 4
BACKTRACK_PENALTY = 30
DOOR_OPEN_LIMIT = 3
# exe_open's answer for a door terrain without the OPEN flag ("%sはがっちりと
# 閉じられているようだ。"): unlike a lock, no later 'o' can open it.
STUCK_DOOR_MESSAGE_FRAGMENTS = ("がっちりと閉じられている", "appears to be stuck")
# exe_open's answer to a failed pick of a door that has the OPEN flag and a
# lock (open-close-execution.cpp exe_open).  Its chance is floored at 2%
# ("if (j < 2) j = 2"), so every pick answered this way is progress.
LOCK_PICK_FAILED_MESSAGE_FRAGMENTS = ("鍵をはずせなかった", "failed to pick the lock")
# 2026-10-11 live Lv1 opening: the Q34 lock was picked after about 20 tries.
# The Q34 bounds count only picks the game did not answer with
# LOCK_PICK_FAILED_MESSAGE_FRAGMENTS: at the 2% floor (a Zombie Magic-Eater's
# disarm skill) 200 answered picks still fail 1.8% of the time per door
# (D33, 2026-10-30 n1-c lives 030 and 039).
Q34_OPENING_DOOR_ATTEMPT_LIMIT = 200
# The final door [4,14] is LOCKED_GLASS_DOOR_7, the same lock power as the
# opening door; the 2026-10-29 Lv6 Magic-Eater needed more than 60 picks.
Q34_FINAL_DOOR_ATTEMPT_LIMIT = Q34_OPENING_DOOR_ATTEMPT_LIMIT
# The sequence doors [4,15]/[4,16] are the same LOCKED_GLASS_DOOR_7.
Q34_SEQUENCE_DOOR_ATTEMPT_LIMIT = Q34_FINAL_DOOR_ATTEMPT_LIMIT
# D19 (2026-10-30 n1-c, Yeek cave 1F): a fundraising return whose only way to a
# known up staircase leaves the remembered map through a closed door keeps
# picking that door past DOOR_OPEN_LIMIT.  Dungeon locks are LOCKED_DOOR_1..7
# (the same powers as the Q34 locks), so the Q34 bound applies per door.
FUNDRAISING_UPSTAIRS_DOOR_ATTEMPT_LIMIT = Q34_OPENING_DOOR_ATTEMPT_LIMIT
# n1-b life-348 (Angband 50F, RANDOM quest 40, 2026-11-08): the random quest search picks a
# written-off lock that hides the rest of its held floor (locked_doors.pick_key); the Q34
# bound, counted as Q34 counts it (picks not answered "failed to pick the lock").
QUEST_SEARCH_DOOR_PICK_LIMIT = Q34_OPENING_DOOR_ATTEMPT_LIMIT
# Gold is collected by walking onto it; 'g' is only a bounded fallback.
POST_CLEAR_PICKUP_ATTEMPT_LIMIT = 3
# A dig the game refuses without a turn (an unmarked or gone wall, cmd-tunnel.cpp) three times on
# one game turn is given up; a dig that takes turns is bounded by tunnel_feasibility.not_dug.
RUBBLE_REJECT_LIMIT = 3
NAV_ESCAPE_STEP_LIMIT = 200
STUCK_WINDOW = 10
EXTENDED_STUCK_WINDOW = 24

# The fruitless-combat disengage's budget of decisions under threat (policy._fruitless_disengage_key;
# kept below cli's MULTIPLIER_COMBAT_LOOP_WINDOW, see policy).
FRUITLESS_DISENGAGE_LIMIT = 100
# The unprofitable-unique disengage (policy._unprofitable_unique_disengage_key) that spent that
# budget: its named final stop (POLICY_FINAL_STOP_REASONS) in place of combat:fruitless, which the
# driver reports as loop-detected (owner 2026-11-23 (b)-1).
UNPROFITABLE_UNIQUE_FRUITLESS_REASON = 'combat:avoid-unprofitable-unique-fruitless'

# The equipment transaction's one named final stop: a piece the session took off is owed back and
# neither the pack nor the known Home holds it (a worn slot left empty).  The repeated Home route
# failure is no stop: it closes the visit's transaction (HOME_ROUTE_REPEAT_CLOSURE, 2026-12-01).
EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS = frozenset(
    {
        "equipment-transaction:restore-blocked-terminal",
    }
)
# The visit closure's reason (policy_equipment ``_close_equipment_route_repeat``) when the same
# Home route failure of the transaction recurred on an unchanged board: the swap waits for the
# next visit and the town plan goes on (n1-a life-546 2026-12-01 17:37:31).
HOME_ROUTE_REPEAT_CLOSURE = "home-route-repeat"
# The visit closure's reason (policy_equipment ``_close_equipment_home_full_route``) when the
# visit's full-Home record (the equipment deposit tombstone) refuses a swap's route to its deposit:
# the swap ends for the visit instead of waiting on a refusal its abandonment regenerates; the
# record's release (a Home page with room, a new visit) reopens it (n1-a life-546 2026-12-05).
HOME_FULL_ROUTE_CLOSURE = "home-full-route"
# The town's named stop (town:blocked:<this>) of an equipment exchange the Angband gate waits for
# (the target wears an ability the gate refused at the Angband landing) that the pack's room alone
# refuses with the Home full and nothing the retention rules release: the carried stacks are
# recorded for the owner's decision (policy_equipment ``_angband_exchange_departure_key``,
# n1-a life-546 2026-12-11, coordinator: never a silent departure to the alternate dungeon).
ANGBAND_EXCHANGE_PACK_RETAINED = "angband-exchange-pack-retained"
# The town end's stop when a mandatory leaf's purchase is refused by the load the retention rules
# keep (the weight's forced step or the pack's slots), the wares on the shelf: the refusals and the
# carried stacks are recorded for the owner (town_terminal ``supply_load_retained``, n1-a life-546
# 2026-12-12 02:40, coordinator: a stop names its real blocker).
SUPPLY_LOAD_RETAINED = "supply-load-retained"
TOWN_END_SUPPLY_LOAD_STOP_PREFIX = f"town:blocked:{SUPPLY_LOAD_RETAINED}:"

# Reasons on which the driver stops instead of deciding again.  It lives here,
# not in cli.py, so a reader of recorded rows can name a
# policy-declared final stop without importing the driver.  cli.py re-exports
# it and owns the operator banner for each entry.
POLICY_FINAL_STOP_REASONS = EQUIPMENT_TRANSACTION_FINAL_STOP_REASONS | frozenset(
    {
        'dark:locomotion-exhausted',
        'quest:blocked:fixed-target-not-visible',
        'quest:blocked:q34-opening-door-locked',
        'quest:blocked:q34-final-door-locked',
        'quest:blocked:q34-sequence-door-locked',
        'quest:blocked:opening-route',
        'quest:blocked:q34-recovery-no-progress',
        'quest:blocked:q34-throw-point-unreachable',
        'quest:blocked:q2-breach-tool',
        'quest:blocked:q2-tower-recharge',
        'quest:blocked:me-staff',
        'quest:blocked:quest-patrol-rounds',
        'quest:blocked:quest25-sealed-pocket-no-line',
        'town:blocked:departure-unsatisfiable',
        f'town:blocked:{ANGBAND_EXCHANGE_PACK_RETAINED}',
        'town:blocked:destruction-means-spent-loop',
        'town:blocked:guardian-bounce-no-alternate',
        'town:blocked:home-known-empty-withdrawal',
        'town:blocked:home-withdraw-failed-stock-present',
        'town:blocked:pack-full-no-room',
        'town:blocked:quest-reward-first',
        'town:blocked:overweight-home-unreachable',
        'town:blocked:overweight-surplus-destroy-unobserved',
        'town:blocked:overweight-retained-only',
        'town:blocked:overweight-surplus-rebuy-loop',
        'town:blocked:owner-retired',
        'town:blocked:owner-retired-burst',
        'town:blocked:procurement-home-unavailable',
        'town:blocked:procurement-home-unroutable',
        'town:blocked:shop-required-operation-uncomposable',
        'town:blocked:recall-readiness-contradiction',
        'town:blocked:survival-mana-no-charges',
        'town:blocked:walk-in-entrance-unavailable',
        'town:blocked:outpost-fare-no-sale',
        'town:blocked:outpost-fare-return-route-unavailable',
        'town:blocked:outpost-fare-recall-active',
        'wilderness:no-safe-route',
        'dungeon:blocked:deep-arrival-without-destruction',
        UNPROFITABLE_UNIQUE_FRUITLESS_REASON,
        *torch_release.HALT_REASONS,
    }
)

# A town visit that no owner can continue ends at the town end resolver
# (town_terminal.town_end_key).  When its mining cycle cannot leave, an unmet
# departure-minimum leaf stops it under ``town:blocked:survival:<leaf>`` and
# another unmet departure condition under ``town:blocked:unmet:<name>``.
TOWN_END_SURVIVAL_STOP_PREFIX = 'town:blocked:survival:'
TOWN_END_UNMET_STOP_PREFIX = 'town:blocked:unmet:'

# The owner-retired burst whose last retirement came on a typed town:blocked:* wait
# is named after that wait: ``town:blocked:owner-retired-burst:after:<the wait's reason>``
# (the former cli._owner_retired_burst_reason).  A diagnostic name only; the stop
# was the burst's.  Since town rebuild stage 3-5 no burst stops a visit (the stage
# deadlines do); the name stays for the records that hold it.
OWNER_RETIRED_BURST_AFTER_PREFIX = 'town:blocked:owner-retired-burst:after:'

# Reason families on which the driver stops, beside the exact set above.
# APPROACH_WAIT_STOP_PREFIX: a store approach that kept yielding to the town's holder past
# approach_answer.WAIT_LIMIT boards (owner 2026-11-18 Q2), named after the holder.
# STATIONARY_EXHAUSTED_STOP_PREFIX: a stationary wait taken out of the loop guard held one cell past
# its bound (stationary_bounds, owner 2026-11-23 (b)-1), named after the wait's reason.
STATIONARY_EXHAUSTED_STOP_PREFIX = 'stationary:exhausted:'
# PLAN_GENERIC_REFUSED_STOP_PREFIX: on a quest plan's floor a generic walk, pickup or exploration the
# plan does not name (plan_generic_gate, owner 2026-11-23 (b)-3), named after the generic reason.
PLAN_GENERIC_REFUSED_STOP_PREFIX = 'quest-plan:generic-refused:'
# FINALE_BM_CLOSED_STOP_PREFIX: the 99F/100F Restore Mana circuit of the Black Markets closed (an
# inn the walk cannot reach, a leg refused, no town to visit; finale_bm_tour), named after why.  A
# stop for the owner, not a wait: n1-b life-416 2026-11-24 00:49 repeated its funds stop until the
# loop detector.
FINALE_BM_CLOSED_STOP_PREFIX = 'town:blocked:finale-bm-tour-closed:'
# FINALE_NOT_IN_TOWN_STOP_PREFIX: a 99F/100F finale supply short that neither a town store nor the
# Black Markets' circuit can buy (finale_hold ``town_key``: the absorbed Stone to Mud), named after
# the rows.  A stop for the owner, not a wait: n1-c life-221 2026-11-24 03:01:20 repeated
# ``finale-not-in-town:healing`` on '5' until the loop detector (the Healing is the circuit's
# since then).
FINALE_NOT_IN_TOWN_STOP_PREFIX = 'town:blocked:finale-not-in-town:'
# FINALE_FUNDS_NO_DIVE_STOP: short of the finale's Black Market gold with Angband's recall refused
# for its 96F+ depth, no other dungeon's landing fits the dive for it (owner 2026-11-25, policy_town
# ``_finale_funds_dive_key``; never a 1F mining run).  A stop for the owner, not a wait.
FINALE_FUNDS_NO_DIVE_STOP = 'town:blocked:finale-funds-no-dive-destination'
POLICY_FINAL_STOP_PREFIXES = (TOWN_END_SURVIVAL_STOP_PREFIX, TOWN_END_UNMET_STOP_PREFIX,
                              TOWN_END_SUPPLY_LOAD_STOP_PREFIX,
                              OWNER_RETIRED_BURST_AFTER_PREFIX, STAGE_DEADLINE_STOP_PREFIX,
                              APPROACH_WAIT_STOP_PREFIX,
                              BANNED_GEAR_STUCK_STOP_PREFIX, STATIONARY_EXHAUSTED_STOP_PREFIX,
                              PLAN_GENERIC_REFUSED_STOP_PREFIX, FINALE_BM_CLOSED_STOP_PREFIX,
                              FINALE_NOT_IN_TOWN_STOP_PREFIX, FINALE_FUNDS_NO_DIVE_STOP)

TUNNEL_KEY = "T"

SEARCH_KEY = "s"

SEARCH_LIMIT = 8


def secret_search_limit(search_skill: int | None) -> int:
    """Search rounds spent on a wall (and at a spot) before its secret door counts as absent.

    The same search finds an adjacent secret door as a chest trap (player-move.cpp search ->
    discover_hidden_things at skill_srh% a direction), so a reported skill searches until the
    door is missed about CHEST_SEARCH_MISS_TARGET of the time (chest_search_presses), never
    fewer than SEARCH_LIMIT; an unreported skill keeps SEARCH_LIMIT.  n1-b life-433 (2026-12-07,
    Yeek cave 2F, skill_srh 19): eight rounds left a corridor stub's secret door hidden 18% of the
    time (0.81^8); every wall at the limit, the up-stairs walk wandered a sealed room to
    loop-detected.  Seventeen rounds leave 3%.
    """
    if search_skill is None:
        return SEARCH_LIMIT
    return max(SEARCH_LIMIT, chest_search_presses(search_skill))

STUCK_ESCAPE_LIMIT = 60

EAT_KEY = "E"

REFILL_KEY = "\\F"  # bypass keymaps, then refill from the selected pack slot

DIGGER_WIELD_LIMIT = TERMINAL_NUDGE_LIMIT

MINING_COMBAT_CONTACT_LIMIT = 2

MINING_THREAT_FREE_LIMIT = 8

MINING_STALL_LIMIT = 150

BARREN_FLOOR_SKIP_THRESHOLD = 10

MINING_SWEEP_NO_PROGRESS_LIMIT = 24

MINING_SWEEP_HARD_LIMIT = 600

MINING_ROUTE_REVISIT_LIMIT = 4

MINING_NAVIGATION_REVISIT_LIMIT = 8

MINING_OSCILLATION_RETARGET_LIMIT = 3

# Owner 2026-10-31: 「採掘中に『グレーター・ヘル=ビースト』に出会ったら採掘を
# 切り上げて地上に戻る。序盤の攻撃力では倒せないし非効率。」  Race ids
# (lib/edit/MonraceDefinitions.jsonc) whose sighting ends a mining run.
MINING_ABORT_UNIQUE_RACE_IDS = frozenset({39})
# The reason prefix of that aborted run's exit (policy_fundraising
# _mining_unbeatable_unique_abort_key / _mining_abort_exit_key).
MINING_ABORT_REASON_PREFIX = "fundraise:abort-unbeatable-unique"

RECALL_MIN_DEPTH = 5

FUNDRAISING_DIGGER_BASE_PRICE = 20

FUNDRAISING_DETECTION_BASE_PRICE = 15

FUNDRAISING_KIT_MARGIN = (
    FUNDRAISING_KIT_RESERVE
    - FUNDRAISING_DIGGER_BASE_PRICE
    - FUNDRAISING_DETECTION_BASE_PRICE
)

MINING_DETECTION_RADIUS = 30

QUEST_STATUS_UNTAKEN = 0
BREEDER_CONTAINMENT_WINDOW = 60
# User decision 2026-09-20: blind choke holds end after 50 player turns,
# measured in the snapshot's game-turn clock from the start of the hold.
DETECTED_THREAT_HOLD_MAX_GAME_TURNS = 50 * 10
SUMMONER_CHOKE_NEIGHBORS = 3
LANTERN_REFILL_FUEL = 1000
# gamevalue.h FUEL_LAMP: cmd-refill.cpp clamps a refilled lantern here.
LANTERN_FULL_FUEL = 15000
LANTERN_DIM_WARNING_FUEL = 100
TORCH_REFILL_FUEL = 500
OIL_TARGET = 5
FOOD_STOCK_TARGET = 5
MANA_FOOD_CHARGE_TARGET = 15
MANA_FOOD_DEVICE_TARGET = 2
IDENTIFY_CHARGE_FLOOR = 5
TELEPORT_REQUIRED_DEPTH = 2
# Deep runs head back to restock once Teleportation is drawn down to this low
# reserve (the supply ledger's return threshold; retreat_enclosure's Recall).
TELEPORT_RETURN_THRESHOLD = 3
CURE_CRITICAL_REQUIRED_DEPTH = 2
STAFF_IDENTIFY_MIN_DEPTH = 10
SUPPLY_STORES: dict[str, tuple[int, ...]] = {
    "recall": (STORE_TEMPLE, STORE_ALCHEMIST),
    "teleport": (STORE_ALCHEMIST,),
    "cure": (STORE_TEMPLE, STORE_ALCHEMIST),
    "oil": (STORE_GENERAL,),
    "food": (STORE_GENERAL,),  # MANA races are replaced with Magic in ledger.
}
STAFF_IDENTIFY_MIN_CHARGES = 20
# User 2026-10-03 「鑑定の杖の所持数を4本以内にしたい」: at most four carried
# Identify staves (a stack of N counts N).  Staves above the cap are released
# fewest-charges first even below 20 charges; below 20 charges at the cap the
# fewest-charges staff is swapped for a fuller store staff.
STAFF_IDENTIFY_MAX_COUNT = 4
IDENTIFY_STAFF_LEVEL = 10
USE_DEVICE_MIN = 3

class ExplorationPathOutcome(str, Enum):
    PAUSE = "pause"
    INVALIDATE = "invalidate"
    SUCCESS = "success"
    ABANDON = "abandon"

SUMMONER_RANGED_KILL_SHOTS = 3
SUMMONER_EXPOSED_NEIGHBORS = 4
FLEE_HP_RATIO = 0.40  # below this, break off and run from any hostile
SWARM_COUNT = 3  # a swarm starts at this many adjacent hostiles...
SWARM_LOOKAHEAD = 3  # turns of incoming damage to sum for the swarm check
COMBAT_OUTCOME_WINDOW = 300
COMBAT_REASON_PREFIXES = ("melee", "ranged:", "hunt", "flee")
# The Magic-Eater's absorbed Magic Missile (magic_eater.MISSILE_REASON).
MAGIC_MISSILE_REASON = "quest-strategy:ranged-fire:magic-eater"
# Attacks the town arbiter treats as survival (owner 2026-10-31
# 「生存の扱いにして数えない」): no errand budget, no owner retirement.
TOWN_COMBAT_REASON_PREFIXES = ("melee", "ranged:", MAGIC_MISSILE_REASON)
# The ranged rung's projectile reasons (launcher shots, thrown torches and oil): the ones a
# caller may rename; a device answer keeps the reason its executor runs by.
PROJECTILE_REASON_PREFIXES = ("ranged:fire", "ranged:throw-torch", "ranged:throw-oil")
# No game flag: a board's abilities with one more layer of the five elements' opposition, as
# resist_potion asks what the fight would be after the drink (one layer: (per + 2) / 3).
OPPOSITION_ABILITY = "oppose_elements"
OPPOSITION_FLAG = -1
RESIST_FLAG_BY_ABILITY = {
    "free_action": 46,
    "resist_acid": 48,
    "resist_elec": 49,
    "resist_fire": 50,
    "resist_cold": 51,
    "resist_pois": 52,
    "resist_fear": 53,
    "resist_lite": 54,
    "resist_dark": 55,
    "resist_blind": 56,
    "resist_conf": 57,
    "resist_sound": 58,
    "resist_shard": 59,
    "resist_neth": 60,
    "resist_nexus": 61,
    "resist_chaos": 62,
    "resist_disen": 63,
    "see_invisible": 78,
    "telepathy": 79,
    OPPOSITION_ABILITY: OPPOSITION_FLAG,
}
THREAT_PREDICTION_MEMO_LIMIT = 8
# The no-progress cycle record (policy_helpers._refuse_no_progress_cycle) keeps one row per
# observed state (floor, cell, store, pack and worn projections, about 7.5 KB each).  Nothing
# dropped them: n1-c life-244's town-arrival checkpoints (2026-12-20) held 5430 rows after 8478
# decisions (40.6 MB), 1467 after 1881 and 1951 after 2581, about 0.7 new rows a decision, which
# is the 5 MB per 1,000 decisions (90-150 MB an hour) the viewing bots' RSS grew.  A row can refuse
# again only while the game turns since it stay below the decisions since it, and that surplus
# falls by at most one a decision (a turn-free one), so a row is dropped once its surplus reaches
# this many game turns: refusing through it would first take 10,000 turn-free decisions in a row,
# over half an hour of store and menu decisions without a game turn, which the town stall reports
# and the stall watch stop long before.  The life gained about 5 turns of surplus a decision
# (09:41-10:18: 60,691 turns, 9,925 decisions), so a row lives about 2,000 decisions (1,400 rows,
# 10 MB).
EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT = 10_000
# The record is swept each time its row count reaches a multiple of this (every new row adds one,
# so each multiple is met): about once every 1,500 decisions at 0.7 new rows a decision, each
# sweep reading at most a few thousand rows.
EMISSION_OCCURRENCE_SWEEP_ROWS = 1024
HUNT_HP_RATIO = 0.60
HUNT_MAX_HOSTILES = 2
HUNT_RANGE = 8
QUAFF_KEY = "q"
FIRE_KEY = "f"
THROW_KEY = "v"
RANGED_TARGET_FAILURE_LIMIT = 3
RANGED_SLEEPER_MAX_DISTANCE = 4
TORCH_THROW_MAX_DEPTH = 10
HEAL_HP_RATIO = 0.40  # quaff a healing potion below this
# Descending / healing. Dive only when healthy, and recover between fights so we
# are never caught deep and weak (the classic too-fast-dive death).
DESCEND_MIN_HP_RATIO = 0.85  # only take downstairs at/above this HP
REST_TARGET_HP_RATIO = 0.90  # rest to recover up to here when no enemy is in sight
# USER DECISION 2026-10-03 04:0x (low-hp-no-unchecked-walk): below
# max(max_hp * 0.5, max_hp - 300) no walking move that has not been checked
# for danger; heal -> teleport/recall -> fight instead.  The one definition.
LOW_HP_WALK_RATIO = 0.5
LOW_HP_WALK_MARGIN = 300
# Fixed quests have no ordinary retreat/recovery loop.  Preserve the scarce
# healing stock until HP is below 30%; lethal prediction and status cures still
# run first and are unaffected by this lower routine-healing threshold.
FIXED_QUEST_HEAL_HP_RATIO = 0.30
# A successful emergency relocation is not itself expedition-ending. Reassess
# the landing and return only when recovery is genuinely unsafe or this is the
# second forced escape of the dive.
EMERGENCY_RETURN_HP_RATIO = 0.50
EMERGENCY_RETURN_COUNT = 2
ENGAGEMENT_AVOID_DAMAGE_RATIO = 0.50
# User decision 2026-09-21: threats below 10% of current HP do not justify
# starting or maintaining a melee choke engagement.
CHOKE_ENGAGEMENT_MIN_DAMAGE_RATIO = 0.10
# User decision 2026-09-21/22 (esp-threat-rest, 「この仕様で発注」): when the
# player wants to rest (HP below REST_TARGET_HP_RATIO, the user's 90%), awake
# monsters known only by telepathy/detection are tiered by the sum of their
# per-action maximum damage divided by CURRENT HP: below 10% WEAK (go and kill
# them, then rest), 10-50% MEDIUM (no rest, keep exploring), 50% and above
# STRONG (kill if feasible with permitted supplies, else leave the floor).
# Feasibility may spend Healing and Speed potions but always keeps two of each
# (「緊急用に2本残して使う（推奨）」).  Specification values, not tuning knobs.
ESP_THREAT_WEAK_RATIO = 0.10
ESP_THREAT_STRONG_RATIO = 0.50
ESP_THREAT_POTION_RESERVE = 2
# USER DECISION 2026-10-03 06:2x (speed potion at a strong fight's start):
# 「強敵との戦闘開始時に飲む」 with the ratio 「HP の5割 (Recommended)」 --
# quaff when the 3-turn predicted damage is at least half the current HP.
STRONG_FIGHT_SPEED_HP_RATIO = 0.5
UNIQUE_COMBAT_HP_RESERVE_RATIO = 0.10
# The potions that recover HP: Healing, *Healing*, Life (sv-potion-types.h 37-39).
# Owner 2026-11-03 「致命傷の治癒は HP の回復の手段に数えない」 and 2026-11-07
# (threat tiers OQ-7): Cure Light and Cure Serious Wounds are not HP recovery
# either.  The one exception is a quest strategy whose heal potion is Cure
# Critical Wounds (QUEST_14, owner 2026-10-31 「致命傷の治癒でよい」), added on
# that floor by policy._quest_floor_heal_svals.  Cheapest first: the order the
# supply fight drinks them (supply_fight) and a blind cure tries them (status_cure).
HEAL_ORDER = (SV_POTION_HEALING, SV_POTION_STAR_HEALING, SV_POTION_LIFE)
HEAL_POTION_SVALS = frozenset(HEAL_ORDER)

QUEST_STATUS_TAKEN = 1

QUEST_STATUS_COMPLETED = 2

QUEST_STATUS_REWARDED = 3

QUEST_STATUS_FINISHED = 4

# QuestStatusType (system/dungeon/quest-definition.h): a FAILED quest stays
# with its building until the character enters it and selects it
# (market/building-quest.cpp castle_quest: FAILED -> FAILED_DONE and the town
# is rebuilt); the town maps keep the building on the failed quest while it is
# 5 and move it on to the chain's next quest at 6 (lib/edit/towns, e.g.
# 01_Outpost_Full.jsonc "Quest 18 failed, wait for the player to enter the
# castle").
QUEST_STATUS_FAILED = 5

QUEST_STATUS_FAILED_DONE = 6

# The reason of the FAILED quest's report at its building (policy_quest
# ``_fixed_quest_report_failed_key``); its approach is REPORT_FAILED_REASON +
# ":approach", the reason ``_fixed_quest_building_key`` composes.
REPORT_FAILED_REASON = "fixedquest:report-failed"

QUEST_ID_THIEF = 1

WIN_QUEST_IDS = frozenset({8, 9})

FIXED_QUEST_ALLOWLIST = frozenset({QUEST_ID_THIEF, 2, 14, 18, 22, 25, 28, 31, 32, 33, 34})

EXECUTABLE_QUEST_STRATEGY_IDS = frozenset({1, 2, 14, 18, 22, 25, 31, 32, 33, 34})

FIXED_QUEST_TOWNS = {2: 1, 22: 3, 31: 0}

FIXED_QUEST_ALWAYS_OFFERED = frozenset({QUEST_ID_THIEF, *FIXED_QUEST_TOWNS})

MORIVANT_TOWN_ID = 2

# The Outpost: the only town whose map carries the Yeek Cave entrance, so the
# only town a mining/scavenge walk-in can start from (_is_descent_target).
OUTPOST_TOWN_ID = 0

MORIVANT_LIBRARY_BUILDING_TYPE = 0

MORIVANT_FULL_IDENTIFY_COST = 1300

TOWN_TELEPORT_COST = 500

MORIVANT_FULL_IDENTIFY_THRESHOLD = 2

FIXED_QUEST_SIMULTANEOUS_MONSTERS = 8

FIXED_QUEST_THREAT_TURNS = 3

FIXED_QUEST_MAX_DAMAGE_RATIO = 0.50

FIXED_QUEST_TOUGHEST_KILL_TURNS = 10

FIXED_QUEST_REWARD_POSITIONS = {
    QUEST_ID_THIEF: (0, frozenset({Position(27, 98)})),
    2: (1, frozenset({Position(22, 42)})),
    # Rewarding Outpost castle quests share this `!` floor square. Quest 28
    # explicitly has no floor reward and therefore needs no latch/coordinate.
    14: (0, frozenset({Position(27, 98)})),
    18: (0, frozenset({Position(27, 98)})),
    25: (0, frozenset({Position(27, 98)})),
    # Dump Witness: the parsed town map carries a second reward glyph at
    # (36,119), directly beside the quest-34 building at (37,119). Without
    # this entry the reward pickup silently no-ops (user-caught 2026-07-17).
    34: (0, frozenset({Position(36, 119)})),
    22: (3, frozenset({Position(31, 99)})),
    31: (0, frozenset({Position(36, 119)})),
    # Dark Elven Lords: the same `@` square, the Phial at $QUEST32 3 (01_Outpost_Full.jsonc).
    32: (0, frozenset({Position(36, 119)})),
    # The Cloning Pits: the same `@` square, the boots (artifact 63) at $QUEST33 3.
    33: (0, frozenset({Position(36, 119)})),
}
# The tval of the object each reward cell's ``[EQU $QUESTn 3]`` rule places (lib/edit/towns
# 01_Outpost_Full.jsonc, 02_Telmora.jsonc, 04_Angwil.jsonc; the kinds from
# BaseitemDefinitions.jsonc, the artifacts' bases from ArtifactDefinitions.jsonc).  Quest 1's
# reward depends on the class (several rules), so it has no row: any object there is its reward.
FIXED_QUEST_REWARD_TVALS = {
    2: 39,    # object 582, the Feanorian lamp
    14: 19,   # object 75, a Light Crossbow
    18: 75,   # object 244, a Potion of Experience
    22: 35,   # object 90, an Elven Cloak
    25: 40,   # object 587, an Amulet of Telepathy
    31: 45,   # object 430, a Ring of Resist Confusion
    32: 39,   # artifact 1, the Phial of Galadriel
    33: 30,   # artifact 63, the boots of Shiva's Avatar (シヴァの化身のソフトレザーブーツ)
    34: 45,   # object 618, a Ring of Warning
}

REST_MACRO = "R&\r"
# Rest interrupted by each poison or cut tick on a held ONCE quest floor
# (once_quest_recall): it holds one cell, and ends with the effect or the player.
ONCE_QUEST_TICK_REST_REASON = "once-quest:recover"

# The walking return's bounded stationary holds: the wall search for a hidden
# up staircase (bounded per wall by _wall_search_counts) and the Word of Recall
# countdown, and the walk-out dig (walkout_dig; one cell is tunnelled over
# several decisions, ended by the navigation ledger).  The CLI cell guard
# exempts them, so an owner that relabels the return (fixedquest:claim:return)
# keeps these labels.
RETURN_DIG_UPSTAIRS_REASON = "return:dig-to-upstairs"
RETURN_DIG_FRONTIER_REASON = "return:dig-to-frontier"
RETURN_STATIONARY_REASONS = frozenset({
    "return:search-upstairs", "return:wait-recall",
    RETURN_DIG_UPSTAIRS_REASON, RETURN_DIG_FRONTIER_REASON,
})
# The ESP-threat leave runs the return above and relabels its reason
# return:X -> esp-threat:leave-X (policy_combat._esp_threat_leave_key).
ESP_THREAT_LEAVE_PREFIX = "esp-threat:leave-"
# The absorbed heal in place of the rest the ESP threat interrupts (owner 2026-11-22
# 「休息が難しいときに取り込んだ回復の力を使うことは許可する」; status_cure.absorbed_heal_key adds the
# cast suffix).
ESP_THREAT_HEAL_REASON = "esp-threat:heal"

AIM_WAND_KEY = "a"

EQUIPMENT_SLOT_KEY = {
    "main_hand": "a",
    "sub_hand": "b",
    "bow": "c",
    "main_ring": "d",
    "sub_ring": "e",
    "neck": "f",
    "light": "g",
    "body": "h",
    "outer": "i",
    "head": "j",
    "arms": "k",
    "feet": "l",
}

PANIC_HP_RATIO = 0.20

# How far a stair is worth walking to under threat (the breeder ladder's, and
# quest_room_sweep's exit).
ITEM_DESTROYING_BREEDER_STAIR_DISTANCE = 5

MIN_FREE_PACK_SLOTS = 5

UNIQUE_COMBAT_MAX_ATTACKS = 20

HEALING_POTION_HP = 300

SPEED_POTION_BONUS = 10

FIXED_QUEST_CURE_CRITICAL_HP = 27

QUEST_AMMO_TVALS = {
    "shot": TVAL_SHOT,
    "arrow": TVAL_ARROW,
    "bolt": TVAL_BOLT,
}

QUEST_SCROLL_SVALS = {
    "light": SV_SCROLL_LIGHT,
    "teleport": SV_SCROLL_TELEPORT,
}

# required_force.required_potions names (QUEST_25: 「経験値復活の薬と腕力復活の薬を2本ずつ持参」).
QUEST_POTION_SVALS = {
    "restore_exp": SV_POTION_RESTORE_EXP,
    "restore_str": SV_POTION_RESTORE_STR,
    # Owner 2026-11-05: engagement_plan.room_sweep.opening_quaff; no required carry.
    "enlightenment": SV_POTION_ENLIGHTENMENT,
}

Q2_BREEDER_RACES = frozenset({86, 153, 202, 252, 213})

Q2_RESIDUAL_SWEEP_RACES = (202, 213, 252, 153, 86)

Q2_WERERAT_RACE = 270

Q2_WHITE_CROCODILE_RACE = 1044

Q2_BREACH_POSITION = Position(11, 47)

Q2_BREACH_STANDING = Position(6, 47)

Q2_BREACH_CORRIDOR = tuple(
    Position(y, Q2_BREACH_POSITION.x)
    for y in range(Q2_BREACH_STANDING.y + 1, Q2_BREACH_POSITION.y + 1)
)

Q2_BLUE_CONFIRM_POSITION = Position(13, 47)
Q2_BLUE_RECOVERY_CELLS = frozenset(
    Position(y, x) for y in range(7, 14) for x in range(45, 50)
)

Q2_POST_BLUE_SEQUENCE = (
    # Formation P4: the worms come before the spiders (P6) and the puddles (P7).
    ("nether-worm", 213, (Position(11, 60),)),
    ("down-puddle", 885, (Position(18, 46),)),
    ("spiders", 175, tuple(Position(21, x) for x in range(50, 56))),
    ("lower-right-puddle", 885, (Position(20, 62),)),
    ("upper-puddle", 944, (Position(12, 64),)),
    ("upper-left-puddle", 944, (Position(8, 55),)),
)

Q2_BREACH_MIN_DIGGING = 3
# Stone to Mud dissolves one wall per cast (the first wall in the direction),
# so a wand breaches the route only with one charge per corridor wall.  Of the
# corridor's five cells only [7,47] and [8,47] are walls; [9..11,47] are deep
# water (lib/edit/quests/002_TheSewer.jsonc).  Owner 2026-11-05 「2回に下げる」.
Q2_BREACH_WALL_COUNT = 2

Q2_BREACH_ATTEMPT_LIMIT = 20

# USER DECISION 2026-11-04 「要求は深くなるごとにAND条件で厳しくする想定。」
# Each row is (first floor, what that floor adds); a floor requires every row
# at or above its first floor, so a deeper band never asks for less.  This is
# the one table: the policy's depth gates read it through _required_abilities_for_depth, every
# equipment reader through equipment_rules (DEPTH_ABILITY_REQUIREMENTS,
# required_abilities_for_depth), the one table of the owner's equipment rules.
# Shard resistance from 80F (owner 2026-11-28 「特に理由がなければ80Fのゲートに破片耐性をつけるとよいだろう。
# 理由があれば変えて良い」; owner 2026-11-29 「70Fのゲートでかなり長時間停滞してない？」「一部の強敵に合わせて
# ゲートを作ると全体の進行が遅れるので天秤にかけること。」).  From 2026-11-28 to 11-29 it started at 70F
# (the first 800 rocket, 巨大戦艦『グレート・シング』 L70: min(hp/4, 800), mspell-damage-calculator.cpp:81-83,
# halved by shard resistance, player-status-resist.cpp:399-409); that held n1-c life-225 (CL41,
# permanent +3, Speed doses sustained) on Angband 69F for about 4 hours (2026-11-29 03:59-07:59): its
# Home's ドラゴン・ブーツ {r酸破} meets the row, but the loadout search reads the 70F speed row on the
# permanent speed only (equipment_optimizer ``divable_depth``), so no set of a band from 70F exists and
# the shard piece is never worn.  Both rocket deaths behind the row were on 90F and 95F.
SHARD_RESIST_DEPTH = 80
# The abilities a depth row asks of the non-ring slots only (owner 2026-11-28, on the shard row,
# verbatim 「今のまま。貴重な指輪枠を使うべきではない。」: the ring slots are for speed).  A ring that
# gives one of them does not meet the row: the row is read on the set without its ring slots
# (equipment_optimizer ``loadout_abilities``, ability_sources ``missing_abilities``), and the
# ring is no hunt item, no gate ware and no kept source of it.
RING_EXCLUDED_ABILITIES = frozenset({"resist_shard"})
DEPTH_ABILITY_REQUIREMENTS = (
    (20, frozenset({"free_action", "resist_fire"})),
    (21, frozenset({"resist_conf"})),
    # See invisible (2026-11-26, owner 「ゾンビでない種族を扱うならば、毒耐性と地獄耐性の評価をちゃんと
    # した方が良い」「あと、透明視認も」): every character before was a Zombie (SEE_INVIS innate,
    # race-info-table.cpp), so no row named it.  From 24-26F the invisible ones drain and hit
    # (バンシー L24 EXP_20, ディスプレイサー・ビースト L26 melee 46, それ L26) and from 34F the
    # EMPTY_MIND ones telepathy does not show (ナイトストーカー L34 speed +20, トラッパー L36
    # paralysis); the Ring of See Invisible (BaseitemDefinitions id 155, depth 30, rarity 1) is in
    # the Black Market's level band (store.cpp: 25 + level/4 + 0..24) and the dungeon's by then.
    (26, frozenset({"resist_pois", "resist_cold", "resist_elec", "resist_acid", "see_invisible"})),
    (31, frozenset({"resist_chaos"})),
    # Nether from 36F (supervisor 2026-11-26, from 40F): the first nether bolts are 34F
    # (マスター・ヴァンパイア L34 BO_NETH, 1_IN_6) and the first nether breather 37F (ボーン・ドラゴン
    # L37, 120d10 HP), MonraceDefinitions.jsonc.
    (36, frozenset({"resist_neth"})),
    (50, frozenset({"telepathy"})),
    (SHARD_RESIST_DEPTH, frozenset({"resist_shard"})),
)

def _required_abilities_for_depth(depth: int) -> frozenset:
    return frozenset().union(
        *(adds for first_floor, adds in DEPTH_ABILITY_REQUIREMENTS if depth >= first_floor)
    )

# The first of the deep floors, 50F (the owner's 「50F以降」).  Every rule keyed on "50F+"
# reads this one constant (before 2026-11-17 it had three names: DESTRUCTION_GATE_DEPTH here,
# deep_teleport.DEPTH and me_powers.DEEP_FLOOR_MIN_DEPTH):
# - owner 2026-11-04 「使える手段がある時だけ解く」 and 2026-11-14 「50F以降で破壊手段なしの探索は
#   許可しない」: the *Destruction* gate below (destruction_dive_permitted, destruction_use);
# - owner 2026-11-14 「50F以降のテレポートの条件を厳しくする」: deep_teleport;
# - PLAN-50F section 4, owner 2026-11-11 C6 「2 3 5を入れる」: me_powers' deep-floor rows.
# Not this constant: the 50 of DEPTH_ABILITY_REQUIREMENTS (the telepathy row of the depth table,
# its own owner rule) and the 49 band of equipment_optimizer (a row boundary of that table).
# Defined in deep_admission (review 2026-11-23 K2), the one module that compares a depth with it.
from hengbot import deep_admission  # noqa: E402
from hengbot.deep_admission import DEEP_FLOOR_DEPTH  # noqa: E402

DESTRUCTION_GATE_LABEL = "destruction"

# USER DECISION 2026-11-04 (after 69 live uses): 「使える手段がある時だけ解く」.
# 50F+ is reached only by a character holding a means destruction_use can use
# (``destruction_use.holds_means``: a staff or an absorbed power at 80%+, with a
# charge); scrolls do not count.  Everyone else's deepest permitted arrival or
# descent is DEEP_FLOOR_DEPTH - 1 (49F).  Owner 2026-11-14 「50F以降で破壊手段
# なしの探索は許可しない。」: a character whose means ran out on 51F returns at once
# (destruction_use.gap_here / means_spent_recall_key; a quest floor excepted).  The
# two functions below are the whole surface of the arrival and descent rule;
# ``holds_means`` is a callable, asked only for a depth at the gate.

def destruction_dive_permitted(depth: int, holds_means) -> bool:
    """Whether ``depth`` may be reached at all under the 50F+ rule (deep_admission's
    ``intent``)."""
    return deep_admission.verdict(None, depth, "intent", holds_means).admitted

def permitted_dive_depth(depth: int, holds_means) -> int:
    """Clamp an INTENDED depth to the deepest floor the bot may reach.

    The ban refuses the arrival; on its own that left the rest of the policy
    still believing in the forbidden objective.  Measured 2026-09-23 22:49
    (incident 20260923-224927-town-blocked-owner-retired): the *Destruction*
    requirement, keyed on the objective's unclamped arrival depth of 50, still
    published 5 missing uses, so the town walked to a shop for a ware no fixed
    shelf can stock, found nothing wanted, wandered and retired.  Clamping the
    intent here keeps every consumer of it consistent with what the gate will
    actually permit.
    """
    return (depth if destruction_dive_permitted(depth, holds_means)
            else deep_admission.DEEPEST_WITHOUT_MEANS)

DESTRUCTION_USES_PER_STEP = 5

DESTRUCTION_USES_STEP_DEPTH = 10

def required_destruction_uses(depth: int) -> int:
    """*Destruction* uses required to dive at ``depth`` (user 2026-09-23).

    「50Fで5回、60Fで10回、70Fで15回とする」, and beyond 70F the same step
    continues: +5 per 10 levels (80F -> 20).  Shallower than the 50F gate
    depth there is no requirement at all.  A "use" is one Scroll of
    *Destruction* or one remaining charge of a Staff of *Destruction*.
    """
    if depth < DEEP_FLOOR_DEPTH:
        return 0
    steps = (depth - DEEP_FLOOR_DEPTH) // DESTRUCTION_USES_STEP_DEPTH
    return DESTRUCTION_USES_PER_STEP * (1 + steps)

# Owner 2026-11-28 (verbatim) 「80Fから90Fまでは危険度に大きな変化はない。80Fで足りなければもう少し深く
# 潜っても良い。」: the permanent +25 row starts at 91F (81F before).  80-90F take the 70F row's +10
# (permanent or sustained, haste_sustain); a character short of +25 is held at 90F (angband_cap).
SPEED_GATE_DEPTH = 91

SPEED_GATE_LABEL = "speed+25"

SPEED_GATE_MINIMUM = 135  # +25 over the 110 base

# Supervisor decision 2026-11-26 (from the owner's 「n1-cはこのままゾンビ魔道具術師で勝率と時間効率
# 改善を進める。…いずれも、ゲーム内選択に関して私の以前の指示を破ることを許可する。」): 70F-80F
# ask a permanent speed of +10.  Of the seven deaths at 76-80F before it, five had +9 or less
# (CL 36-47).  It replaces the 2026-11-22 answer 「50〜80FにCLとHPの下限を足さない」 only by
# this speed floor (no CL or HP floor; from 80F the max HP row MAX_HP_GATE_DEPTH, 2026-12-20).  91F+
# keeps its own +25, which includes it.
# Supervisor 2026-11-27 (owner 「70Fより上で加速+10を得るのはそれなりに困難である。」): the row is
# also met by Speed doses sustained for the dive, the upkeep keeping the haste up on those floors
# (haste_sustain ``row_met``, the one reader with policy_observation and angband_cap).
MID_SPEED_GATE_DEPTH = 70

MID_SPEED_GATE_LABEL = "speed+10"

MID_SPEED_GATE_MINIMUM = 120  # +10 over the 110 base

# The depth speed rows, deepest first: (first floor, label, permanent speed).
SPEED_GATES = (
    (SPEED_GATE_DEPTH, SPEED_GATE_LABEL, SPEED_GATE_MINIMUM),
    (MID_SPEED_GATE_DEPTH, MID_SPEED_GATE_LABEL, MID_SPEED_GATE_MINIMUM),
)

SPEED_GATE_LABELS = frozenset(label for _depth, label, _speed in SPEED_GATES)

# Every permanent speed a depth gate asks (the single-slot loadout search completes a set that
# reaches one by several swaps, warrior_loadout_search.SpeedGate).
SPEED_GATE_MINIMA = tuple(speed for _depth, _label, speed in SPEED_GATES)

# The max HP row (supervisor 2026-12-20, under the owner's decision of that day 「80階以降の門に、
# レベルか最大HPの下限を足す」, the kind and the value left to the supervisor's measurement):
# descending or recalling to Angband 80F or deeper asks a permanent max HP (permanent_max_hp: the
# timed Heroism/Berserk/tsuyoshi additions left out) of 800.  Measured
# (C:\hengband-backups\pdca\gate80-measure-1220\, lives 2026-11-26..12-20, 54 lives that reached
# Angband 80F): deaths per 100 h on 80-98F were 27 below a max HP of 750 against 1.1 at 850 or more,
# and the level's difference vanished once split by the max HP; 800 blocks 10 of the 18 deaths at
# 80-98F (7 where more HP plausibly changes the outcome) and delays 9 of 28 winners by 24 h in all
# (about 0.9 h a win), where a level floor cost 2-4x the delay for the same deaths.  One value for
# every depth from 80F (no step at 90F: the two deaths at 91-98F had 990 and 998).  No level floor.
# A held character works Angband 70-79F (max_hp_gate ``ceiling``, the floor above the row, held as
# angband_cap's ceiling), where the measured characters gained about +22 max HP an hour and the
# most experience (20.4万/h; 80-89F 16.7万/h) with no death in the window.  From 80F it replaces
# the 2026-11-22 answer 「50〜80FにCLとHPの下限を足さない」 (MID_SPEED_GATE_DEPTH's note).
MAX_HP_GATE_DEPTH = 80

MAX_HP_GATE_LABEL = "max_hp800"

MAX_HP_GATE_MINIMUM = 800

# The level row of Angband 45-49F (supervisor 2026-12-20, second measurement
# C:\hengband-backups\pdca\deaths-49f-1220\gate45\hazard45b.txt, window 2026-12-01..12-20): a
# character below Lv37 whose 50F row (the *Destruction* means, telepathy) is unmet may not stand on
# Angband 45-49F.  Lv<=36 on Angband 45-49F: 44 deaths per 100 h (13.6 h, 6 deaths); in the other
# dungeons' 30-49F 11.7 (42.6 h, 5 deaths); Angband 30-39F 0 (32 h); Lv37-39 on Angband 45-49F
# 25.7 h, 0 deaths.  The 50F row holds those characters at 48-49F and they shuttle town<->49F
# (n1-b life-463: 27 round trips in 24 minutes); 4 of the 6 deaths were teleport landings or
# break-aways no single fix prevents.  Cost: 10 of 25 winners about 6 h in all (0.4-0.75 h a
# winner, 1-2% of the time to win).  A character that meets the 50F row is not held (it goes on to
# 50F+).  Held, Angband's cap is 44F (level_gate ``ceiling``, angband_cap ``board_ceiling``); the
# destination choice then weighs Angband 44F against the other dungeons as for any gate.
LEVEL_GATE_DEPTH = 45

LEVEL_GATE_LABEL = "level37"

LEVEL_GATE_MINIMUM = 37


def speed_gate(depth: int) -> tuple[str, int] | None:
    """The speed row of ``depth``: (its label, the permanent speed it asks), or None."""
    for first, label, speed in SPEED_GATES:
        if depth >= first:
            return label, speed
    return None


def required_speed(depth: int) -> int:
    """The permanent speed ``depth`` asks (0: none)."""
    row = speed_gate(depth)
    return 0 if row is None else row[1]


def required_depth_gates(depth: int) -> frozenset:
    """Every mandatory gate for a depth: the resistance/telepathy table plus the
    *Destruction* (50F+), the speed (+10 at 70-90F, +25 at 91F+) and the permanent max HP
    (800 from 80F, max_hp_gate) requirements."""
    gates = set(_required_abilities_for_depth(depth))
    if depth >= DEEP_FLOOR_DEPTH:
        gates.add(DESTRUCTION_GATE_LABEL)
    row = speed_gate(depth)
    if row is not None:
        gates.add(row[0])
    if depth >= MAX_HP_GATE_DEPTH:
        gates.add(MAX_HP_GATE_LABEL)
    return frozenset(gates)


WEAPON_BLOCK_LIMIT = 400

FUNDRAISING_START_GOLD = 3000

TOWN_IDS_WITH_HOME = frozenset({0, 1, 2, 3})

ZUL_TOWN_ID = 4

TOWN_TRAVEL_MIN_DISTANCE = 3

RESTOCK_WAIT_MACRO = "R300\r"

TOWN_TELEPORT_BUILDING_TYPES = {0: 0, 1: 4, 2: 4, 3: 4}

# The towns the cross-town trips choose among (the Word of Recall stock-out's
# circuit, recall_stockout_travel; the Black Market tour, bm_tour; the other
# expeditions through _cross_town_candidate_order).  Owner 2026-11-17
# 「念のため。すべての町にズルは含まない。」: Zul is never one of them (its trips for a
# mutation cure are zul_trip's own, owner 2026-11-07).
CROSS_TOWN_TOWN_IDS = frozenset(TOWN_TELEPORT_BUILDING_TYPES) - {ZUL_TOWN_ID}
# The departure supplies whose cross-town trip starts once this town's suppliers and Home cannot
# complete the departure count (policy_town ``_cross_town_local_shortfall``; coordinator
# 2026-12-03, extending the owner's 2026-11-17 「他の町に買いに行く。」 from Word of Recall to the
# required supplies).  The other categories start it only when no local ware is affordable.
CROSS_TOWN_SHORTFALL_CATEGORIES = frozenset({"cure-critical", "teleport", "remove-curse",
                                             "star-remove-curse"})
# The departure consumables the Temple, the Alchemist and the General Store restock: the Black
# Market's are bought only once those are asked (policy_shop ``_black_market_supply_waits``).
BLACK_MARKET_WAITS = frozenset({"recall", "teleport", "cure-critical"})

ENTER_DUNGEON_MACRO = ">\ry"

# The departure reasons that walk into a dungeon from town by its entrance (the
# ordinary descent and the repetition remedy's entry, policy_town).  One reader
# each: the entrance's first-visit question (cli) and the walk-in that opens a
# fundraising run's purpose (FundraisingMixin._post_fundraising_departure).
WALK_IN_DEPARTURE_REASONS = frozenset({"descend", "town:repetition-depart:enter"})

TOWN_CYCLE_WINDOW = 48

TOWN_CYCLE_MAX_DISTINCT = 8

TOWN_FAST_TRAVEL_WINDOW = 12

TOWN_FAST_TRAVEL_MIN_ROWS = 8

TOWN_FAST_TRAVEL_MAX_POSITIONS = 3

MOVE_REASONS = frozenset(
    {
        "explore",
        "seek-downstairs",
        "approach-descent",
        "breakout:seek-frontier",
        "clear-descent",
        "hunt",
        "town:kill-mob-approach",
        "stuck:seek-stairs",
        "seek-secret-wall",
        "stuck:wander",
        "breakout",
        "pickup",
        "probe",
        "summoner:retreat",
        "return:explore",
        "return:flee",
        "return:seek-upstairs",
        "return:wander",
        "livelock:seek-upstairs",
        "survival:seek-exit",
        "fundraise:probe",
        "fundraise:seek-upstairs",
        "fundraise:seek-upstairs-explore",
        "fundraise:seek-upstairs-wander",
        "fundraise:seek-secret-wall",
        "fundraise:seek-upstairs-door",
        "fundraise:seek-loot",
        "fundraise:trigger-autodestroy",
        "paralyzer-guard:approach-range",
        "seek-loot",
        "trigger-autodestroy",
        "victory:trigger-autodestroy",
        "shop:approach",
    }
)

TOWN_CLAIM_ADVANCING_MOVE_REASONS = frozenset(
    reason
    for reason in MOVE_REASONS
    if reason != "stuck:wander" and not reason.startswith("breakout")
)

INSCRIBE_KEY = "{"

LANTERN_MIN_GOLD = 1

MIN_TERMINAL_FREE_PACK_SLOTS = 4

RECALL_ISSUE_CONFIRM_TURNS = 10

WALK_OUT_MAX_DEPTH = RECALL_MIN_DEPTH - 1

# The kinds of the secret-wall exit ladder's answer (policy_fundraising ``_secret_wall_exit``).
SECRET_WALL_DETECT, SECRET_WALL_SEARCH, SECRET_WALL_WALK = "detect", "search", "walk"

MINING_RUNS_PER_SET = 5

INN_BUILDING_TYPE = 0

RUMOR_KEY = "u"

RUMOR_COST = 10

RUMOR_READ_KEY = RUMOR_KEY + "\r"  # pick the rumor action, dismiss its -more-

RUMOR_READS_PER_VISIT = 40

RUMOR_GOLD_RESERVE = 300

# The per-dive escape count's two kinds (policy_observation): counted at the read, and counted
# once the relocation is observed (a new position or floor).  The rows, their producers and
# the owner rules (user 2026-10-02 「逃走も緊急脱出に数える」, owner 2026-11-09 「全部の逃げを
# 数える」 with its exclusions) are in hengbot.reasons; scripts/reason_registry_lint.py fails
# on an escape-shaped reason the registry does not know.
EMERGENCY_ESCAPE_REASONS = reasons.reasons_of(reasons.EMERGENCY)

RELOCATING_ESCAPE_REASONS = reasons.reasons_of(reasons.RELOCATING)

EMPTY_DIVE_LIMIT = 3  # consecutive over-extended dives before switching dungeons

HOME_PLAN_OWNED_PROCESSING_REASONS = {
    "home:processing-complete",
}

NO_DEPTH_PROGRESS_DIVE_LIMIT = 5

OVEREXTEND_EMERGENCY_MIN = 2  # ...paired with at least this many emergency escapes

OVEREXTEND_LOOT_MAX = 4  # "almost nothing": at most this many pickups on the dive

PICKUP_REASONS = frozenset({"pickup", "victory:pickup", "conquest:pickup"})

STUCK_FAMILY_REASONS = frozenset(
    {
        "stuck:wander",
        "search",
        "seek-secret-wall",
        "breakout:least-visited",
        "breakout:seek-frontier",
        "breakout:dig-to-stairs",
        "probe",
        # Leaving a fundraising floor toward up-stairs it cannot reach loops the
        # same way (a walled-off ascent), so those reasons count too.
        "fundraise:seek-upstairs",
        "fundraise:seek-upstairs-explore",
        "fundraise:seek-upstairs-wander",
        # A latched general return can exhaust every known exit and fall back
        # to least-visited wandering. Count that same bounded escape work so a
        # carried Recall scroll reaches the existing stuck escape before the
        # broader navigation no-progress detector.  Its wall search is the same
        # work: without these labels the count restarted and the bound never
        # came (n1-c life-139, 8 minutes along Angband 2F with Recall carried).
        "return:wander",
        "return:search-upstairs",
        "return:seek-secret-wall",
        "fundraise:probe",
        "fundraise:search",
        "fundraise:seek-secret-wall",
        "paralyzer-guard:approach-range",
    }
)

STUCK_NEUTRAL_REASONS = frozenset(
    {
        "rest", ONCE_QUEST_TICK_REST_REASON, "refill-light", "wield-light", "eat", "item:eat",
        # The breeder breakthrough's walk out (to a remembered up-stairs, else
        # a frontier) is the exit a stalled kill-quest floor's released lock
        # allows (_quest_floor_exit_locked: streak >= STUCK_ESCAPE_LIMIT).
        # Resetting the streak on its first step re-locked the floor, so it
        # moved one step per 61 decisions (#47 D60, n1-c life-098).
        "breeder-breakthrough:seek-upstairs",
        "breeder-breakthrough:seek-frontier",
        # One step the oscillation breaker forces out of a confined walk is no
        # progress on the floor: resetting here restarted the count at 42 of 60
        # and the loop guard stopped the bot first (n1-a life-474).
        "nav:break-oscillation",
        # A walk along a route to a known stair is no dead end: on a wide floor
        # the count read a Recall 60 steps into it (n1-c life-139, Angband 5F).
        "stuck:seek-stairs",
    }
)

TOWN_CYCLE_IGNORED_REASONS = frozenset(
    {
        "town:wait-recall",
        "return:wait-recall",
        CYCLE_BREAK_REASON,
        # This long locomotion leg is independently bounded by both native-
        # travel progress leashes.  Counting its duplicate input-latency rows
        # as transaction/wander no-progress falsely blocks a productive walk
        # across town before it can reach the entrance.
        "town:travel-entrance",
    }
)

TOWN_NO_PROGRESS_LIMIT = 96

TOWN_WANDER_LIMIT = 60

TOWN_WANDER_REASONS = frozenset({"stuck:wander", "breakout:least-visited"})
