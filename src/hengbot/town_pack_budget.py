"""Town inventory capacity: reserve expedition slots before emitting an action.

Credits are observed inventory removals, never a promise to sell later. A
zero-cost operation may repair an already over-budget pack.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from hengbot.policy_constants import (HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS,
                                     MIN_TERMINAL_FREE_PACK_SLOTS, PACK_CAPACITY)
from hengbot.model import Position, STORE_HOME, SV_POTION_RESTORE_EXP, SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE, SV_STAFF_IDENTIFY, TVAL_CAPTURE, TVAL_GOLD, TVAL_ROD, TVAL_STAFF, TVAL_WAND, TVAL_FOOD, TVAL_POTION, TVAL_SCROLL


_ROOM_ASSUMED = ContextVar("town_pack_room_assumed", default=False)


@contextmanager
def assuming_room():
    """Ask a purchase question as if the pack had room for it.

    Only town_pack_headroom.pack_full_no_room asks it, to tell a purchase the
    pack alone refuses from one the shelf, the price or the need refuses
    (town_pack_headroom.room_shortage_key then waives its leaf for the visit).
    """
    token = _ROOM_ASSUMED.set(True)
    try:
        yield
    finally:
        _ROOM_ASSUMED.reset(token)


def room_assumed() -> bool:
    return _ROOM_ASSUMED.get()


_EXPLICIT_PICKUP_CELLS: ContextVar[frozenset] = ContextVar(
    "town_explicit_pickup_cells", default=frozenset())


@contextmanager
def explicit_pickup_cells(cells):
    """Let a walk end on cells whose objects the caller picks up on purpose.

    The floor-step budget is for implicit pickups (walking over a pile in
    town picks it up); a mandatory pickup's own cell is not one.
    town_quest_reward asks it for its allowlisted reward cells, and the town
    map route (policy_town ``_town_map_goal_route_search``) for the refused
    piles when no way to its target avoids them (``admit_route_piles``).
    """
    token = _EXPLICIT_PICKUP_CELLS.set(frozenset(cells))
    try:
        yield
    finally:
        _EXPLICIT_PICKUP_CELLS.reset(token)


def explicit_pickup_cells_now() -> frozenset:
    """The cells ``explicit_pickup_cells`` admits now: the one context ``floor_step_fits`` reads."""
    return _EXPLICIT_PICKUP_CELLS.get()


# Home takes that are used at once, so one slot of the reserve may hold
# them (owner 2026-11-03 「取り置きを使ってよい」: the *Remove Curse* read on
# the next board; nothing is sold or shelved to make room for it).
USED_AT_ONCE_TAKES = frozenset({
    (TVAL_SCROLL, SV_SCROLL_REMOVE_CURSE),
    (TVAL_SCROLL, SV_SCROLL_STAR_REMOVE_CURSE),
})


def used_at_once(item) -> bool:
    """Whether a Home take of ``item`` is used at once (``USED_AT_ONCE_TAKES``)."""
    return (item.tval, item.sval) in USED_AT_ONCE_TAKES


# Home takes drunk on the next calm board and gone from the pack (policy_shop
# ``_experience_potion_quaff_key``), so they may use the whole reserve: the slot is free again
# before any other use of it.  Supervisor 2026-12-20 (n1a-550-unlock-1220): n1-a life-550, drained
# Lv48 -> Lv40 with a Restore Life Levels at Home, left town four times (01:34-08:35) with 3 free
# slots against the reserve's 4, the Home take refused here and the Temple purchase not wanted
# while the Home held one; the drained level made Word of Destruction unreliable and the 50F+
# landings were refused (the Orc cave 23F).
DRUNK_AT_ONCE_TAKES = frozenset({(TVAL_POTION, SV_POTION_RESTORE_EXP)})


def drunk_at_once(item) -> bool:
    """Whether a Home take of ``item`` is drunk at once (``DRUNK_AT_ONCE_TAKES``)."""
    return (item.tval, item.sval) in DRUNK_AT_ONCE_TAKES


def drunk_at_once_purchase(snapshot, item) -> bool:
    """A store's aware Restore potion of a drained stat, or of a drained experience, the pack has
    none of: the town's ``_stat_restore_quaff_key`` / ``_experience_potion_quaff_key`` (policy_shop)
    drinks it on the next calm board, so, like ``DRUNK_AT_ONCE_TAKES``, it may use the whole reserve
    and keeps no weight.

    Coordinator 2026-12-21 (n1a-550-restore-stats-1221): n1-a life-550 with all six stats drained
    stood on the Alchemist's page (turn 13530722) with 4 free slots against the reserve's 4 and
    every Restore refused ``full-pack-nonstacking``; the drained STR had also lowered its weight
    limit (adj_str_wgt 31 for 35, player-status-table.cpp).  n1-b life-472 2026-12-27 11:25-12:51:
    31% of its experience drained, 1 or 2 free slots, the Temple's Restore Life Levels (470-501
    gold, 50,000 and more in the purse) wanted and refused so on every page."""
    from hengbot.model import RESTORE_POTION_SVAL_BY_STAT
    if getattr(item, "tval", None) != TVAL_POTION or not getattr(item, "aware", True):
        return False
    stats = [stat for stat in snapshot.player.drained_stats
             if RESTORE_POTION_SVAL_BY_STAT.get(stat) == item.sval]
    drained = bool(stats) or (drunk_at_once(item) and bool(snapshot.player.exp_drained))
    return drained and not any(
        carried.tval == TVAL_POTION and carried.sval == item.sval and getattr(carried, "aware", True)
        for carried in snapshot.inventory)


def drunk_next(snapshot) -> list:
    """The pack's potions restoring a drained stat: the next calm town boards drink one of each
    (policy_shop ``_stat_restore_quaff_key``)."""
    from hengbot.model import RESTORE_POTION_SVAL_BY_STAT
    restoring = {RESTORE_POTION_SVAL_BY_STAT.get(stat) for stat in snapshot.player.drained_stats}
    return [item for item in snapshot.inventory
            if item.tval == TVAL_POTION and item.aware and item.sval in restoring]


def drunk_next_slots(snapshot) -> int:
    """The pack slots ``drunk_next`` frees: the last potion of a stack."""
    return sum(1 for item in drunk_next(snapshot) if item.count == 1)


# ---- The room an equipment transaction may use: the one answer (2026-12-02) ----
#
# "May this step of an equipment swap use pack slot N" is decided once, when the plan is
# admitted (equipment_capacity ``plan_equipment_transactions`` records ``transaction_room`` on
# the plan as ``reserve_use``).  The swap's takeoffs and wears (equipment_mutation), its Home
# withdrawals (``home_take_fits``) and the release of an unaffordable swap
# (equipment_capacity ``release_unaffordable_session``) read that recorded value through
# ``transaction_step_fits`` / ``transaction_reserve_use`` and add no exception of their own
# (scripts/transaction_room_lint.py).  Before it, the four answered with different exceptions
# (the planner's survival room, the executor's one-slot reserve swap, the withdrawal's depth gap,
# the release's started recovery): the plan admitted a step the executor refused, the unstarted
# swap was dropped and planned again on every decision (n1-a life-546 2026-12-02 01:55, 03:01,
# 10:45 town:blocked:stage-deadline:equipment after 18 equipment-mutation:busy).

# The slot the forced departure keeps free in any case (departure_leaf_classes TOP_UP
# free_pack_slots_ready's line: one slot): a swap that recovers a missing depth ability may fill
# the departure's reserve down to it (supervisor 2026-12-01, n1-a life-546 00:55).
SURVIVAL_FREE_SLOTS = 1
# The pack count an ordinary swap's plan may reach: the departure's reserve kept.
TRANSACTION_PACK_CAPACITY = PACK_CAPACITY - MIN_TERMINAL_FREE_PACK_SLOTS


def transaction_capacity(recovery: bool) -> int:
    """The pack count an equipment transaction's plan may reach (the planner's
    ``pack_capacity``): the departure's reserve kept, or, for a swap that recovers a missing depth
    ability (equipment_capacity ``survival_room``), all but ``SURVIVAL_FREE_SLOTS``."""
    return PACK_CAPACITY - SURVIVAL_FREE_SLOTS if recovery else TRANSACTION_PACK_CAPACITY


def transaction_room(plan) -> int:
    """The reserve slots the steps of the admitted ``plan`` may fill: how far its simulated peak
    (``peak_pack_items``, the planner's own count of every withdrawal, takeoff, wear and deposit)
    rises above ``TRANSACTION_PACK_CAPACITY``.  Recorded on the plan once (``reserve_use``); the
    owner 2026-11-04 「自宅の中だけ割ってよい」 one-for-one swap (``reserve_swap``) reaches one
    slot, a recovery swap up to the forced departure's last one."""
    if plan is None or not getattr(plan, "executable", False):
        return 0
    peak = int(getattr(plan, "peak_pack_items", 0) or 0)
    return max(0, min(MIN_TERMINAL_FREE_PACK_SLOTS, peak - TRANSACTION_PACK_CAPACITY))


def transaction_reserve_use(policy, item) -> int:
    """The reserve slots a step of the open equipment session that moves ``item`` may fill: the
    room its plan recorded (``reserve_use``), for a piece a remaining step of that plan names;
    none for anything else."""
    session = getattr(policy, "_equipment_transaction_session", None)
    plan = getattr(session, "plan", None)
    room = int(getattr(plan, "reserve_use", 0) or 0)
    if room <= 0:
        return 0
    return room if transaction_moves(policy, item) else 0


def transaction_moves(policy, item) -> bool:
    """Whether a remaining step of the open equipment session (not a deposit) moves ``item``."""
    session = getattr(policy, "_equipment_transaction_session", None)
    plan = getattr(session, "plan", None)
    if plan is None or not getattr(item, "is_equipment", False):
        return False
    from hengbot.equipment_optimizer import equipment_identity, equipment_move_identity
    identity, move = equipment_identity(item), equipment_move_identity(item)
    remaining = plan.actions[max(0, int(getattr(session, "index", 0) or 0)):]
    return any(action.kind != "deposit"
               and (action.item_identity == identity
                    or (action.move_identity and action.move_identity == move))
               for action in remaining)


def rearm_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots the takeoff of the main-hand digger ``item`` may fill when the game then
    moves the off hand's combat weapon into the main hand (mining_loadout
    ``off_hand_weapon_beside_digger``): the re-arm answers the departure minimum's
    combat_weapon_ready (departure_leaf_classes MUST_HAVE), like the minimum's other leaves
    (MINIMUM_LEAF_RESERVE_USE).  n1-a life-546 2026-12-05 03:12: 21 of 23 slots, the takeoff of
    the ドワーフのつるはし refused against the four-slot reserve, and the town end stopped on
    town:blocked:survival:combat_weapon_ready."""
    if policy is None or not getattr(item, "is_digging_tool", False):
        return 0
    from hengbot import mining_loadout
    main = mining_loadout.worn_in_slot(snapshot, "main_hand")
    if main is not item or mining_loadout.off_hand_weapon_beside_digger(policy, snapshot) is None:
        return 0
    return MINIMUM_LEAF_RESERVE_USE


def suppression_recovery_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots the Home take of ``item`` for its random-teleport inscription may fill
    when ``item`` gives an ability the worn kit lacks at the landing (suppression_take
    ``recovers_depth_gap``): the recovery swap's room (``transaction_capacity(True)``), as the swap
    that wears it would.  Only the take the producer armed (policy
    ``_home_random_teleport_withdrawal``); none for anything else.  n1-a life-550 2026-12-17
    01:55: 20 of 23 slots, the Home's ウルクの汚れたボロ服 recovering resist_elec and resist_fire."""
    if policy is None or not getattr(item, "is_equipment", False):
        return 0
    latched = getattr(policy, "_home_random_teleport_withdrawal", None)
    if latched is None or policy._item_signature(item) != latched:
        return 0
    return recovery_take_reserve(policy, snapshot, item)


def recovery_take_reserve(policy, snapshot, item) -> int:
    """The reserve a take that recovers a missing depth ability may fill (0 for any other)."""
    from hengbot import suppression_take
    if not suppression_take.recovers_depth_gap(policy, snapshot, item):
        return 0
    return MIN_TERMINAL_FREE_PACK_SLOTS - SURVIVAL_FREE_SLOTS


def recovery_take_fits(policy, snapshot, item) -> bool:
    """Whether the take of one ``item`` that recovers a missing depth ability fits the pack
    (``recovery_take_reserve``) and departs under the weight limit (``take_weight_departs``)."""
    return (take_weight_departs(policy, snapshot, item, 1)
            and permits(snapshot, incoming_slots(snapshot, item, 1),
                        reserve_used=recovery_take_reserve(policy, snapshot, item)))


def transaction_step_fits(policy, snapshot, item, slots: int) -> bool:
    """Whether a takeoff or wear of ``item`` adding ``slots`` new stacks fits the pack: the
    terminal reserve, less the room the open session's plan recorded for it
    (``transaction_reserve_use``) or the re-arm's (``rearm_reserve_use``).  The executor's
    (equipment_mutation) and the release's (equipment_capacity ``release_unaffordable_session``)
    one admission."""
    return permits(snapshot, slots, reserve_used=max(
        transaction_reserve_use(policy, item), rearm_reserve_use(policy, snapshot, item)))


def free_slots(snapshot) -> int:
    """The pack's free slots (gold takes none): the one count the town's pack questions read."""
    return PACK_CAPACITY - len(snapshot.inventory)


def permits(snapshot, slots: int, *, reserve_used: int = 0) -> bool:
    return (not getattr(snapshot, "in_town", False) or slots <= 0
            or free_slots(snapshot) - slots
            >= MIN_TERMINAL_FREE_PACK_SLOTS - reserve_used)


def at_reserve_floor(snapshot) -> bool:
    """Exactly the terminal reserve is free: nothing is over the budget, and the reserve refuses
    every new stack that may not use it (``permits``)."""
    return free_slots(snapshot) == MIN_TERMINAL_FREE_PACK_SLOTS


def refuses_new_stack(snapshot) -> bool:
    """Whether the reserve refuses a one-slot acquisition that may not use it (``permits``)."""
    return not permits(snapshot, 1)


def home_take_fits(snapshot, item, quantity: int, *, policy, batch_slots: int | None = None) -> bool:
    """The Home take admission the outside composer applies (store_item_key).

    Owners that bind or hand off a Home withdrawal ask the same question, so a
    take the composer will refuse is never left pending across a Home exit.
    The full-Home relief's clearly useless ware is taken only to be sold at
    once (item_fate.relief_round_trip): it needs a pack slot, not the reserve.
    ``batch_slots``: the new stacks of a batch that ends with ``item`` (policy_home
    ``_queue_home_catalogue_shortages``), instead of ``item``'s own.
    """
    from hengbot import item_fate
    slots = incoming_slots(snapshot, item, quantity) if batch_slots is None else batch_slots
    if drunk_at_once(item):
        # Gone on the next calm board: neither its weight nor the reserve is kept.
        return permits(snapshot, slots, reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)
    if not take_weight_departs(policy, snapshot, item, quantity):
        return False
    if item_fate.relief_round_trip(policy, item):
        return permits(snapshot, slots, reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)
    from hengbot import finale_prep, home_identify_backlog
    if home_identify_backlog.home_missing(policy, snapshot, item) > 0:
        # The full Home's *Identify* working stack is read in town on the Home's own backlog,
        # whose sales give the room back (n1-a life-550 2026-12-21): a pack slot, not the reserve.
        return permits(snapshot, slots, reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)
    return permits(snapshot, slots,
                   reserve_used=max(int(used_at_once(item)),
                                    transaction_reserve_use(policy, item),
                                    suppression_recovery_reserve_use(policy, snapshot, item),
                                    finale_prep.reserve_use(policy, snapshot, item),
                                    leaf_reserve_use(policy, snapshot, item)))


# The departure supply leaves whose ledger rows are the visit's mandatory purchases (departure_readiness
# SUPPLY_LEAVES less the Identify staff charges, a top-up with no ledger kind).
MANDATORY_PURCHASE_LEAVES = ("recall_departure_ready", "food_ready", "light_ready", "teleport_ready",
                             "cure_critical_ready", "remove_curse_ready")


def pending_purchases(policy, snapshot) -> tuple[int, int] | None:
    """(new pack slots, weight) the visit's mandatory supply purchases still to make would add: every
    short departure supply row with an actionable source (departure_readiness ``readiness_table``)
    counts one new slot (a shop's ware rarely piles on the carried stack: the discount differs) and
    its missing units at the carried stack's weight.  (0, 0) when none is pending; None when a
    pending row's weight is unknown (nothing of the kind carried, or a mana eater's charges)."""
    from hengbot.departure_readiness import readiness_table
    from hengbot.policy_constants import FOOD_TYPE_MANA

    table = readiness_table(policy, snapshot)
    slots = weight = 0
    for leaf in MANDATORY_PURCHASE_LEAVES:
        for row in table.leaves[leaf].items:
            if row.kind is None or not row.short or not row.obtainable:
                continue
            if row.kind == "food" and snapshot.player.food_type == FOOD_TYPE_MANA:
                return None
            unit = next((item.weight for item in snapshot.inventory
                         if item.tval != TVAL_ROD and policy._store_item_is_supply(item, row.kind)),
                        None)
            if unit is None:
                return None
            slots += 1
            weight += unit * (row.need - row.have)
    return slots, weight


def _limit_restore_row(policy, snapshot):
    """The shelf row of the Restore Strength that ends a drained strength's lowered weight limit
    (``_inventory_weight_limit`` reads the strength index): one of this town's pages the visit saw,
    else one remembered in its restock window (policy_instore ``_shelf_evidence``); None when the
    strength is not drained, a restore is carried, or no page offers one."""
    from hengbot.model import RESTORE_POTION_SVAL_BY_STAT
    if "str" not in snapshot.player.drained_stats or policy._carried_restore_potion(snapshot, "str"):
        return None
    sval = RESTORE_POTION_SVAL_BY_STAT["str"]
    pages = list(policy._visit_supplier_pages(snapshot).values())
    town = policy._effective_town_id(snapshot)
    for (record_town, _store), record in policy._in_store_attribute("_shelf_evidence").get(
            "pages", {}).items():
        if record_town == town and policy._shelf_evidence_valid(record, snapshot.turn):
            pages.append(policy._shelf_page_after_trades(record))
    return next((item for page in pages for item in page.items
                 if item.tval == TVAL_POTION and item.sval == sval and item.count > 0), None)


def forced_step_claims(policy, snapshot) -> list[tuple[str, int]]:
    """The order in which a load the forced give-way departs with spends its slowdown step
    (overweight_departure ``forced_step_admits``), as (kind, weight) claims, first first:

    1. the Restore Strength that lifts the limit (``_limit_restore_row``): it ends the overload;
    2. each mandatory supply row (``MANDATORY_PURCHASE_LEAVES``, ``pending_purchases``' rows) up to
       its adequacy count (departure_leaf_classes ``adequate_count``), below which the town end
       cannot waive the leaf;
    3. the same rows on to their departure targets, in the leaves' order (Word of Recall first).

    A row whose carried unit weight is unknown claims nothing (``pending_purchases`` answers None
    for it).  Coordinator 2026-12-11, n1-b life-450 01:35: the step's 8.0 lb went to the Home's
    oil, 12 Teleportation and a ration before the Temple's Word of Recall."""
    from hengbot.departure_leaf_classes import adequate_count
    from hengbot.departure_readiness import readiness_table

    claims: list[tuple[str, int]] = []
    restore = _limit_restore_row(policy, snapshot)
    if restore is not None:
        claims.append(("stat-restore:str", max(0, restore.weight)))
    table = readiness_table(policy, snapshot)
    rows = []
    for leaf in MANDATORY_PURCHASE_LEAVES:
        for row in table.leaves[leaf].items:
            if row.kind is None or not row.short or not row.obtainable:
                continue
            unit = next((item.weight for item in snapshot.inventory
                         if item.tval != TVAL_ROD and policy._store_item_is_supply(item, row.kind)),
                        None)
            if unit is not None:
                rows.append((row, unit, adequate_count(policy, snapshot, row.kind)))
    for row, unit, line in rows:
        if line is not None and row.have < line:
            claims.append((row.kind, unit * (min(line, row.need) - row.have)))
    for row, unit, line in rows:
        start = row.have if line is None else max(row.have, min(line, row.need))
        if row.need > start:
            claims.append((row.kind, unit * (row.need - start)))
    return claims


def forced_step_reserve(policy, snapshot, item, added: int) -> int:
    """The weight an acquisition of ``added`` tenths of a pound of ``item`` leaves free in the forced
    slowdown step: the other kinds' claims (``forced_step_claims``) ahead of where its own weight
    ends, its own kind's claims taking it in their order.  An item no claim names (an optional
    supply, or no item known) leaves room for every claim, and so does weight beyond its own claims
    (12 Teleportation fill the teleport adequacy claim with one scroll; the other eleven wait behind
    Word of Recall's target)."""
    from hengbot.model import RESTORE_POTION_SVAL_BY_STAT
    claims = forced_step_claims(policy, snapshot)
    kinds = set()
    if item is not None:
        if (getattr(item, "tval", None) == TVAL_POTION
                and getattr(item, "sval", None) == RESTORE_POTION_SVAL_BY_STAT["str"]):
            kinds.add("stat-restore:str")
        kinds |= {kind for kind, _weight in claims
                  if kind != "stat-restore:str" and policy._store_item_is_supply(item, kind)}
    left, reserve = added, 0
    for kind, weight in claims:
        if kind in kinds:
            if left <= 0:
                continue
            left -= weight
        else:
            reserve += weight if left > 0 else 0
    return reserve


def take_leaves_purchase_room(policy, snapshot, item, quantity: int) -> bool:
    """Whether a Home take of ``quantity`` of ``item`` that waits for nothing (the empty *Destruction*
    staves a recharge trip fills, destruction_means ``home_recharge_take_now``) leaves the room the
    visit's mandatory purchases still need (``pending_purchases``): the take's slots and theirs within
    the terminal reserve (``permits``), and the take's weight and theirs through the one weight answer
    (``weight_departs``'s overweight_departure ``addition_departs``).  With no purchase pending only
    the take's own admission (``home_take_fits``, at the take) answers; an unknown purchase proves
    nothing (False).
    Supervisor 2026-12-03, n1-a life-546 2026-12-02 20:39: four empty staves (20.0 lb) came out of the
    Home before the Word of Recall and Cure Critical Wounds were bought."""
    pending = pending_purchases(policy, snapshot)
    if pending is None:
        return False
    slots, weight = pending
    if not slots:
        return True
    from hengbot import overweight_departure
    return (permits(snapshot, incoming_slots(snapshot, item, quantity) + slots)
            and overweight_departure.addition_departs(
                policy, snapshot, max(0, getattr(item, "weight", 0) or 0) * max(1, quantity) + weight))


def weight_departs(policy, snapshot, item, quantity: int) -> bool:
    """The acquisition's weight (``quantity`` of ``item``) through the one weight answer
    (overweight_departure ``addition_departs``): the load after it still departs by the relief's
    ladder.  Every purchase and Home take admission asks it (scripts/weight_halt_lint.py)."""
    from hengbot import overweight_departure
    if policy is None:
        return True
    added = max(0, getattr(item, "weight", 0) or 0) * max(1, quantity)
    return (overweight_departure.addition_departs(policy, snapshot, added, item=item)
            or destruction_staff_step_admits(policy, snapshot, item, added))


def destruction_staff_step_admits(policy, snapshot, item, added: int) -> bool:
    """The 50F+ gate's missing *Destruction* staff (``destruction_staff_reserve_use``) departs with
    an overweight load when the load after it stays in the slowdown step the load already costs
    (overweight_departure ``waiver_weight``, player-speed.cpp:43-51 counts only the step), leaving
    the forced step's claims their weight (``forced_step_reserve``): the staff costs no speed the
    departure does not already lose, whether or not the relief can shed the rest
    (``forced_step_admits`` asks nothing to be sheddable).

    Owner 2026-12-11 「杖を最優先で買います」.  n1-a life-546 2026-12-11 17:21 (tests/
    test_n1a_546_staff_acquire_1211_recorded.py): 242.8 lb of a 185.0 lb limit (step 1, top
    258.9 lb), eight retained artifacts the full Home could not take; a 5.0 lb staff on the Black
    Market's shelf was refused by the weight (the relief named sheddable rows it could not shed)."""
    if added <= 0 or not destruction_staff_reserve_use(policy, snapshot, item):
        return False
    from hengbot.overweight_departure import tolerated_weight, waiver_weight
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return False
    weight = policy._inventory_weight(snapshot)
    if weight <= tolerated_weight(raw):
        return False
    return weight + added + forced_step_reserve(policy, snapshot, item, added) <= waiver_weight(
        raw, weight)


def take_weight_departs(policy, snapshot, item, quantity: int) -> bool:
    """A Home take's weight (``quantity`` of ``item``): overweight_departure ``take_departs`` -- the
    load after it departs with only what the relief composes shed -- or, for a withdrawal a remaining
    step of the open equipment swap names (``transaction_moves``), ``weight_departs`` (the swap's
    weight was answered before its first step, equipment_swap_weight).  Every Home withdrawal path
    reaches it through ``home_take_fits`` (scripts/weight_halt_lint.py)."""
    from hengbot import overweight_departure
    if policy is None:
        return True
    if transaction_moves(policy, item):
        return weight_departs(policy, snapshot, item, quantity)
    return overweight_departure.take_departs(
        policy, snapshot, max(0, getattr(item, "weight", 0) or 0) * max(1, quantity),
        item=item, quantity=quantity)


def room_above(snapshot, reserve: int) -> bool:
    """The pack holds one more stack and still keeps ``reserve`` slots free."""
    return free_slots(snapshot) > reserve


def round_trip_fits(snapshot, item, quantity: int) -> bool:
    """A take that leaves the pack again at the next store fits in any free pack slot.

    The terminal reserve is kept for the departure; a ware taken out of the Home and
    sold on the same errand leaves the pack as it found it (n1-a life-530 2026-11-18
    03:06: 20 of 23 slots carried, the full-Home relief could not take a stack of the
    surplus bolts owner 2026-11-17 named to be sold).
    """
    return permits(snapshot, incoming_slots(snapshot, item, quantity),
                   reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)


def survival_food_fits(snapshot, item, quantity: int) -> bool:
    """A hungry character's food purchase may use the terminal reserve.

    The reserve keeps pack slots for the departure; a character starving in
    town has no departure without food.  n1-a life-544 (2026-11-26 23:42-23:45,
    Amberite rogue, 7310 gold, 19 of 23 pack slots used) observed the General
    Store's 99 Rations at 4 gold, the composer refused the new stack against
    the 4-slot reserve, and the character stepped off and on the entrance until
    it fainted to death.  Only ordinary food (TVAL_FOOD) is admitted here: a
    mana eater's device purchase keeps the reserve as before.
    """
    if item.tval != TVAL_FOOD:
        return permits(snapshot, incoming_slots(snapshot, item, quantity))
    return permits(snapshot, incoming_slots(snapshot, item, quantity),
                   reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)


# The reserve slots a take or purchase that answers a leaf of the forced departure's minimum below
# its adequacy may fill: all but the one the minimum keeps (free_pack_slots_ready, policy_town
# ``_departure_minimum``).  Food below one trip's food and an Identify staff below
# IDENTIFY_CHARGE_FLOOR use it.
MINIMUM_LEAF_RESERVE_USE = MIN_TERMINAL_FREE_PACK_SLOTS - 1
BELOW_TRIP_FOOD_RESERVE_USE = MINIMUM_LEAF_RESERVE_USE


def identify_floor_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots a take or purchase of the Identify staff ``item`` may fill.

    Below IDENTIFY_CHARGE_FLOOR the staff is a leaf of the forced departure's minimum
    (departure_leaf_classes ``TOP_UP``: ``_identify_staff_adequate``), the dive's own need like
    food below one trip: it may fill MINIMUM_LEAF_RESERVE_USE.  At or above the floor (the top-up
    to STAFF_IDENTIFY_MIN_CHARGES) it fills none.  n1-a life-546 (2026-11-30 01:01, Amberite
    rogue CL43): no staff carried, 19 of 23 slots used; the Magic shop's staves (740 and 632 gold,
    13323 gold carried) were refused as a new stack against the four-slot reserve, Home's (21, 10,
    7 and 4 charges) asked six free slots, and the visit stopped
    town:blocked:survival:identify_staff_ready.
    """
    if (policy is None or getattr(item, "tval", None) != TVAL_STAFF
            or item.sval != SV_STAFF_IDENTIFY or not item.charges):
        return 0
    if policy._identify_staff_adequate(snapshot, cache_fixed_quest_head=False):
        return 0
    return MINIMUM_LEAF_RESERVE_USE


# The fundraising modes whose run digs (policy_fundraising: ``scavenge`` walks 1F without a digger).
DIGGING_MINING_MODES = frozenset({"prepare", "mine"})
# The reserve slots the first digger of an open mining set may fill: the kit of the run the visit
# is about to make, like the minimum's leaves (MINIMUM_LEAF_RESERVE_USE).
MINING_KIT_RESERVE_USE = MINIMUM_LEAF_RESERVE_USE


def mining_kit_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots a take or purchase of the digger or the Treasure Detection ``item`` may
    fill.

    While a digging mining set is open (``DIGGING_MINING_MODES``) and no usable digger is carried,
    the digger is the set's own need, and the run returns it Home afterwards: it may fill
    MINING_KIT_RESERVE_USE.  A second digger, or one outside such a set, fills none.  n1-a life-546
    (2026-11-30 01:01, Amberite rogue CL43): the ``prepare`` set had no digger; Home's 穴掘りの
    ドワーフのシャベル and the General Store's シャベル (74 gold, 13374 carried) each needed a new
    slot with 20 and 19 of 23 used, both were refused against the four-slot reserve, and the town end
    found the mining could not start (fundraising-no-digging-tool, mining_set_open).

    The set's preparation never takes the room the visit's mandatory purchases still need
    (``take_leaves_purchase_room``, coordinator 2026-12-03 (a)): with a departure supply short and
    obtainable, the digger keeps out of the reserve.  n1-a life-546 2026-12-03 17:14: the town-end
    set's ドワーフのつるはし (20 lb) came out of the Home into the reserve with Cure Critical Wounds at
    0 of 10 and the Temple's two on the shelf.
    """
    if policy is not None and getattr(item, "is_treasure_detection_scroll", False):
        return _mining_detection_reserve_use(policy, snapshot, item)
    if (policy is None or not getattr(item, "is_digging_tool", False)
            or policy._fundraising_mode not in DIGGING_MINING_MODES
            or policy._has_digging_tool(snapshot)
            or policy._equip_blocked_by_identification(item)
            or not take_leaves_purchase_room(policy, snapshot, item, 1)):
        return 0
    return MINING_KIT_RESERVE_USE


def _mining_detection_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots the open digging set's Treasure Detection ``item`` may fill: the set's
    other piece (town_terminal gather_fundraising ``missing_detection``) once its digger is
    carried, bought from a store when the Home holds none, with no mandatory purchase still
    needing the room (``take_leaves_purchase_room``, the digger's narrowing of coordinator
    2026-12-03 (a)): the slot the digger took and its own (two).  A Home take of the scroll keeps
    the four slots of the atomic withdrawal (the Home's take waits for a deposit,
    tests/test_town_pack_budget.py).  n1-a life-546 2026-12-04 02:23: the digger came out of the
    Home into the reserve (row 158, 20 of 23 used), the Alchemist's Treasure Detection could not
    follow, the set ended on fundraise:fallback-exhausted-plan and the visit stopped."""
    if (policy._fundraising_mode not in DIGGING_MINING_MODES
            or policy._count_treasure_detection_scrolls(snapshot)
            >= policy._mining_detection_scroll_target(snapshot)
            or not policy._has_digging_tool(snapshot)
            or any(getattr(home, "is_treasure_detection_scroll", False)
                   for home in getattr(policy, "_home_knowledge_items", ()) or ())
            or not take_leaves_purchase_room(policy, snapshot, item, 1)):
        return 0
    return MINING_KIT_RESERVE_USE + 1


def supply_floor_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots a take or purchase of a departure supply below its departure count may
    fill: the supply ledger's rows (``_supply_ledger``: recall, teleport, Cure Critical Wounds,
    remove curse, light fuel, food) that ``departure_block`` reports as the supply leaves.

    A supply short of its departure count is the dive's own need, like food below one trip
    (``purchase_reserve_use``) and the Identify staff below its floor: it may fill
    MINIMUM_LEAF_RESERVE_USE.  At or above the count it fills none.  n1-a life-546
    2026-12-03 17:14 (Amberite Rogue Lv50, 930922 gold, 19 of 23 slots used after the Home's
    restore potions came out): the Temple's two Cure Critical Wounds (114 gold) were refused as a
    new stack against the four-slot reserve with the potions at 0 of 10, the shelf read
    not-on-shelf for the town plan, and the visit stopped town:blocked:survival:cure_critical_ready.
    """
    if policy is None or not getattr(snapshot, "in_town", False):
        return 0
    ledger = policy._supply_ledger(snapshot, policy._planned_depth())
    if any(status.count < status.required_departure and policy._store_item_is_supply(item, status.kind)
           for status in ledger.values()):
        return MINIMUM_LEAF_RESERVE_USE
    return 0


def destruction_staff_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots a take or purchase of a Staff of *Destruction* may fill while the character
    holds no *Destruction* means (destruction_use.holds_means: no reliable charged staff carried or
    at Home, no absorbed power): the whole reserve, so the staff needs one free pack slot only (as
    the full-Home relief's round trip, ``home_take_fits``).

    Owner 2026-12-11, verbatim: 「11-04 の決定は変えません。杖が無い間は町に戻るたびに闇市を全部見回り、
    杖を最優先で買います。」  Without the means the 50F+ gate refuses Angband (owner 2026-11-04,
    2026-11-18), and the staff is the one thing the character waits for; the reserve keeps slots
    for the dive's loot, a dive that never reaches the floors the staff opens.  n1-a life-546
    (Rogue Lv50, 14.7M gold) lost its last staff on 2026-12-06 and held 22-23 of 23 slots at every
    visit after (tests/test_n1a_546_staff_acquire_1211_recorded.py): a staff shelved at the Black
    Market was refused against the four-slot reserve (``purchase_fits``).  The Home's book of the
    *Destruction* spell none is carried of (destruction_means ``home_book_take``) is the same
    missing means: the 50F+ departure waits for its take."""
    if policy is None:
        return 0
    from hengbot import destruction_means, destruction_use
    if destruction_means.Means(policy, snapshot).home_book_take(item):
        return MIN_TERMINAL_FREE_PACK_SLOTS
    if getattr(item, "tval", None) != TVAL_STAFF:
        return 0
    if not destruction_means.is_staff(item) or destruction_use.holds_means(policy, snapshot):
        return 0
    return MIN_TERMINAL_FREE_PACK_SLOTS


def leaf_reserve_use(policy, snapshot, item) -> int:
    """The reserve slots a take or purchase that answers a departure leaf or the open mining set's
    kit may fill (``identify_floor_reserve_use``, ``supply_floor_reserve_use``,
    ``mining_kit_reserve_use``), or the 50F+ gate's missing *Destruction* staff
    (``destruction_staff_reserve_use``).  An equipment swap's own withdrawal reads its plan's room
    instead (``transaction_reserve_use``)."""
    return max(identify_floor_reserve_use(policy, snapshot, item),
               supply_floor_reserve_use(policy, snapshot, item),
               mining_kit_reserve_use(policy, snapshot, item),
               destruction_staff_reserve_use(policy, snapshot, item))


def identify_staff_take_room(policy, snapshot, item) -> bool:
    """Whether the pack has room to take the Home Identify staff ``item`` (one staff).

    The one answer for the Home staff's filers (policy ``_home_store_key``'s queue and terminal,
    policy_shop's Home page withdrawal).  A staff below the floor asks the take's own admission
    (``home_take_fits`` with ``identify_floor_reserve_use``); so does a top-up the Magic shop's
    purchase would be admitted for (``permits``: the same slot, and the gold kept) once the purse
    is over the gold line (home_cash_sale ``under_line``: below it the Home's sale needs the slots
    first); a surplus staff keeps the Home batch reserve (HOME_BATCH_RESERVED_SLOTS,
    MIN_FREE_PACK_SLOTS).  n1-b life-476 2027-01-01 (the simulated visit of
    tests/test_n1b_476_gold_drain_0101_recorded.py): five slots free, some 300 Identify staffs at
    Home, and one bought for 709 of its 3,801 gold.
    """
    from hengbot import home_cash_sale  # import cycle
    if (identify_floor_reserve_use(policy, snapshot, item)
            or (policy is not None and not home_cash_sale.under_line(policy, snapshot)
                and not policy._identify_staff_ready(snapshot))):
        return home_take_fits(snapshot, item, 1, policy=policy)
    return (free_slots(snapshot)
            > max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS))


def purchase_reserve_use(snapshot, item) -> int:
    """The reserve slots a store purchase of ``item`` may fill (0 for every other purchase).

    The reserve keeps slots for the dive's loot; food short of one planned trip
    (food_supply ``below_trip``) is the dive itself.  Owner 2026-11-26 let a hungry character
    use the reserve (``survival_food_fits``); since 2026-11-28 a character below one trip's food
    may use it too, so food short of the trip is bought wherever a shelf sells it and the gold
    pays (n1-a life-545: 19 of 23 slots used; a Ration stack needs a new slot).
    """
    from hengbot import food_supply
    if item.tval != TVAL_FOOD or not food_supply.below_trip(snapshot.player, snapshot.inventory):
        return 0
    return BELOW_TRIP_FOOD_RESERVE_USE


def purchase_fits(snapshot, item, quantity: int, *, policy=None) -> bool:
    """The pack admission of a store purchase: the reserve, less ``purchase_reserve_use`` (or,
    with ``policy``, ``leaf_reserve_use``), and with ``policy`` the weight (``weight_departs``).
    A drained stat's Restore potion (``drunk_at_once_purchase``) is admitted as a drunk-at-once
    Home take is: the whole reserve, no weight kept."""
    if drunk_at_once_purchase(snapshot, item):
        return permits(snapshot, incoming_slots(snapshot, item, quantity),
                       reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)
    return (weight_departs(policy, snapshot, item, quantity)
            and permits(snapshot, incoming_slots(snapshot, item, quantity),
                        reserve_used=max(purchase_reserve_use(snapshot, item),
                                         leaf_reserve_use(policy, snapshot, item))))


def below_floor(snapshot) -> bool:
    """Distinguish an actual reserve deficit from a refused additional slot."""
    return (snapshot.in_town
            and free_slots(snapshot) < MIN_TERMINAL_FREE_PACK_SLOTS)


def pile_slots(grid, snapshot=None) -> int:
    """Pack slots a walk over ``grid`` can fill: gold goes to the purse.

    With ``snapshot``, an object that joins a carried stack fills none
    (``stacking_pile_objects``).
    """
    slots = max(0, grid.object_count - sum(tval == TVAL_GOLD for tval in grid.object_tvals))
    if snapshot is None or slots == 0:
        return slots
    return max(0, slots - stacking_pile_objects(snapshot, grid))


def stacking_pile_objects(snapshot, grid) -> int:
    """Objects of ``grid``'s pile that a pickup puts on a carried stack.

    An object whose look name is a known carried stack's own inventory name
    is that stack's kind with the same visible state (a light's fuel, an
    inscription, known bonuses), so the game stacks it there and the pickup
    fills no slot.  An unknown or unaware carried item proves nothing
    (``incoming_slots``).  n1-b life-364 2026-11-10 10:18: the torch the
    character threw at a scruffy dog in the Outpost's one-cell east gate lay there
    as 松明(1700ターンの寿命) {明, @v0=g}, the name of the two carried, and
    19 carried items made the one-slot estimate refuse the gate: the walk to
    the Magic shop went round the outside of the town wall until
    owner-retired-burst.
    """
    names = (getattr(snapshot, "found_item_names", None) or {}).get(grid.position)
    if not names:
        return 0
    room = {item.name: 99 - item.count for item in snapshot.inventory
            if item.known and item.aware}
    stacking = 0
    for name in names:
        if name is not None and room.get(name, 0) > 0:
            room[name] -= 1
            stacking += 1
    return stacking


PILE_MEMORY = "_town_pile_memory"


def observe_piles(policy, snapshot) -> None:
    """Remember the town piles seen on this visit until their cell is seen empty.

    A town board carries a pile only while its cell is in view, so the budget
    read from the board alone answered by visibility.  n1-a life-550
    (2026-12-16 20:27-20:36, town 0, inn leg town:cross-town-bm-tour:travel-1,
    19 of 23 slots used): worthless piles lay on (22,93) and (22,94) in the
    row-22 passage.  From (22,92) the pile was in view and refused, so the
    route went round by (23,91); from (23,91) it was out of view and passed,
    so the route came back by (22,92): '9' and '1' for 1500 decisions until
    loop-detected.  The pile's slots are kept, not the verdict, so the
    reserve is asked again on every board (``pile_fits``): the pack getting
    room admits it.  A new floor key (leaving town) starts an empty memory.
    The policy's loot memory (``_known_loot``) is not this one: it drops junk
    piles, and junk is exactly what the budget refuses to pick up here.
    """
    if not getattr(snapshot, "in_town", False):
        setattr(policy, PILE_MEMORY, None)
        return
    piles = _visit_memory(policy, snapshot)["piles"]
    for grid in snapshot.grids.values():
        if not _seen_now(grid):
            continue
        if grid.object_count > 0:
            piles[grid.position] = pile_slots(grid, snapshot)
        else:
            piles.pop(grid.position, None)


def _visit_memory(policy, snapshot) -> dict:
    """This town visit's memory, a new one on a new floor key."""
    floor = tuple(snapshot.floor_key)
    memory = getattr(policy, PILE_MEMORY, None)
    if memory is None or memory["floor"] != floor:
        memory = {"floor": floor, "piles": {}}
        setattr(policy, PILE_MEMORY, memory)
    return memory


def _seen_now(grid) -> bool:
    """Whether the board shows the cell's objects now.

    A cell the wire board carries shows the objects the game's map shows
    there; a cell merged from the policy's remembered map
    (``currently_observed`` false) carries no objects at all.  ``in_view`` is
    not a test: the protocol-4 board of n1-a life-550 had it false on every
    cell, the player's own included.
    """
    return grid.currently_observed


def remembered_piles(policy, snapshot) -> dict:
    """This town visit's remembered piles (``observe_piles``): position -> pack slots."""
    memory = getattr(policy, PILE_MEMORY, None) if policy is not None else None
    if memory is None or memory["floor"] != tuple(snapshot.floor_key):
        return {}
    return memory["piles"]


def _step_slots(policy, snapshot, position) -> int:
    """Pack slots a step onto ``position`` fills: the pile shown now, else the remembered one."""
    grid = snapshot.grids.get(position)
    if grid is not None and grid.object_count > 0:
        return pile_slots(grid, snapshot)
    return remembered_piles(policy, snapshot).get(position, 0)


def floor_step_fits(policy, snapshot, position) -> bool:
    """The one answer to "may a town walk step onto ``position``" for the pack budget.

    A refused pile is still a step when it is a sealed pocket's way out
    (``sealed_pile_exits``) or when this board's town route found no way to
    its target without the refused piles (``admit_route_piles``).
    """
    if pile_fits(policy, snapshot, position):
        return True
    return (position in sealed_pile_exits(policy, snapshot)
            or position in _route_admitted(policy, snapshot))


def admit_route_piles(policy, snapshot, cells) -> None:
    """Let this board's walk cross refused piles: no route to the target avoids them.

    Only the town map route (policy_town ``_town_map_goal_route_search``)
    calls it, after its search without them failed: a remembered pile must
    not leave the only way to a target without a path.  The pickup is the
    cost, as for a sealed pocket's way out.  Kept for the board's turn only.
    """
    _visit_memory(policy, snapshot)["route_admitted"] = (snapshot.turn, frozenset(cells))


def _route_admitted(policy, snapshot) -> frozenset:
    memory = getattr(policy, PILE_MEMORY, None) if policy is not None else None
    if memory is None or memory["floor"] != tuple(snapshot.floor_key):
        return frozenset()
    turn, cells = memory.get("route_admitted") or (None, frozenset())
    return cells if turn == snapshot.turn else frozenset()


def pile_fits(policy, snapshot, position) -> bool:
    """The budget alone: a walk onto ``position`` keeps the terminal reserve.

    The pile is the one the board shows, else the one this visit remembers
    there (``observe_piles``), so the answer does not depend on whether the
    cell is in view.
    """
    if not getattr(snapshot, "in_town", False) or position in _EXPLICIT_PICKUP_CELLS.get():
        return True
    return permits(snapshot, _step_slots(policy, snapshot, position))


def refused_piles(policy, snapshot) -> frozenset:
    """Every shown or remembered town pile the budget refuses a step onto (``pile_fits``)."""
    if not getattr(snapshot, "in_town", False):
        return frozenset()
    cells = {grid.position for grid in snapshot.grids.values() if grid.object_count > 0}
    cells.update(remembered_piles(policy, snapshot))
    return frozenset(cell for cell in cells if not pile_fits(policy, snapshot, cell))


_SEALED_CACHE: list = [None, None, frozenset()]


def sealed_pile_exits(policy, snapshot) -> frozenset:
    """Refused piles that are the only way out of the player's cell or into an entrance.

    The budget keeps a walk off a pile whose pickup would eat the terminal
    reserve; it must not wall the player or a shop in.  n1-b life-370
    (2026-11-12 02:19, Outpost Home): with 19 of 23 slots used, the town
    chest pass dropped a carried chest on the Home entrance (an entrance
    holds no object, so it landed on the cell beside it) and opened it
    there; its two items scattered onto the entrance's other two approach
    cells.  Every way out of the Home pocket now carried a refused pile: the
    entrance step-off had no step (no-key-exhausted) and, after the restart,
    the inn route had no path (quest:blocked:me-staff
    travel-morivant-unavailable).  Where every passable non-entrance
    neighbour of the player's cell, or of a town entrance, is such a pile,
    those piles are walkable: the pickup is the cost, and the town's own
    disposal and deposit flows restore the reserve afterwards.  The refused
    piles are the shown and the remembered ones (``refused_piles``).
    """
    if not getattr(snapshot, "in_town", False):
        return frozenset()
    cached_board, cached_policy, cached = _SEALED_CACHE
    if cached_board is snapshot and cached_policy is policy:
        return cached
    grids = snapshot.grids
    refused = refused_piles(policy, snapshot)
    exits: set = set()
    if refused:
        centres = {snapshot.player.position}
        for position in refused:
            for dy, dx in _OFFSETS:
                around = grids.get(Position(position.y + dy, position.x + dx))
                if around is not None and _entrance(around):
                    centres.add(around.position)
        for centre in centres:
            ways = []
            for dy, dx in _OFFSETS:
                cell = grids.get(Position(centre.y + dy, centre.x + dx))
                if (cell is None or not (cell.passable or cell.is_door)
                        or _entrance(cell)):
                    continue
                ways.append(cell.position)
            if ways and all(way in refused for way in ways):
                exits.update(ways)
    result = frozenset(exits)
    _SEALED_CACHE[0], _SEALED_CACHE[1], _SEALED_CACHE[2] = snapshot, policy, result
    return result


_OFFSETS = tuple((dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)


def _entrance(grid) -> bool:
    """A cell whose step enters a shop, building or dungeon rather than leading on."""
    return grid.store_number >= 0 or grid.building_special >= 0 or grid.has_entrance


def native_travel_fits(policy, snapshot) -> bool:
    """Whether native travel may run: it can cross several piles before the next board.

    The piles are the shown and the remembered ones (``_step_slots``).
    """
    if not getattr(snapshot, "in_town", False):
        return True
    cells = {grid.position for grid in snapshot.grids.values() if grid.object_count > 0}
    cells.update(remembered_piles(policy, snapshot))
    return permits(snapshot, sum(_step_slots(policy, snapshot, cell) for cell in cells))


def incoming_slots(snapshot, item, quantity: int, stacks=None) -> int:
    """Conservative carry estimate using the shared exported similarity fields.

    Partial wand transfers can change per-stack charges. Unknown objects
    cannot prove similarity. Leave those one slot.  ``stacks`` are the entries
    the item would join (default the pack; the Home census for a deposit,
    home_cap ``deposit_needs_entry``).
    """
    if not item.known or not item.aware or (
            item.tval == TVAL_WAND and quantity < item.count):
        return 1
    consumable = item.tval in CONSUMABLE_TVALS
    fields = _CONSUMABLE_SIMILARITY_FIELDS if consumable else _SIMILARITY_FIELDS
    return int(not any(
        carried.count + quantity <= 99
        # Consumables have no recharge state. Home protocol-2 catalogues
        # export 0 where protocol-3 pack observations omit it (None).
        and (consumable or carried.timeout == item.timeout)
        and all(getattr(carried, field, 0) == getattr(item, field, 0)
                for field in fields)
        and inscriptions_pile(carried, item)
        for carried in (snapshot.inventory if stacks is None else stacks)
    ))


def inscriptions_pile(first, second) -> bool:
    """Two stacks' player inscriptions let them pile: equal, or one of them uninscribed.

    system/item/item-entity.cpp:1146-1152 is_similar_part: two different inscriptions never
    pile; with stack_force_notes on (its default, game-option/option-types-table.cpp:189, and
    lib/pref/pref-opt.prf:81 ``Y:stack_force_notes``) an uninscribed stack joins an inscribed
    one.  n1-a life-546 2026-12-01 20:44: the General Store's Elvish Waybread would join the
    carried 7 {@0}, but the estimate asked a new slot, the pack's 4-slot reserve refused it, the
    store was entered twice with nothing bought, and the restock stopped the bot.
    """
    a, b = getattr(first, "inscription", "") or "", getattr(second, "inscription", "") or ""
    return a == b or not a or not b


# Food, potions and scrolls stack whatever their identification
# (src/system/item/item-entity.cpp:1042-1045 ItemEntity::is_similar_part: no is_known check for
# them; only the base item, art/curse flags, BROKEN, inscription and discount at 1134-1156).
CONSUMABLE_TVALS = frozenset({TVAL_FOOD, TVAL_POTION, TVAL_SCROLL})
_SIMILARITY_FIELDS = (
    "tval", "sval", "aware", "known", "fully_known", "pval", "fuel",
    "is_ego", "is_artifact", "is_cursed", "is_broken",
    "to_h", "to_d", "to_a", "ac", "damage_dice_num", "damage_dice_sides",
    "known_flags",
)
# n1-a life-545 (2026-11-28 04:01, Amberite rogue): the store's Elvish Waybread (*identified*, as
# every store ware) would join the carried, uninspected four, but fully_known differed, so the
# one-slot estimate refused it against the four-slot reserve and the visit stopped on food 8 of 9.
_CONSUMABLE_SIMILARITY_FIELDS = tuple(
    field for field in _SIMILARITY_FIELDS if field != "fully_known")


def pressure_deposit(policy, snapshot, item) -> bool:
    """Preserve a whole surplus consumable/device instead of declaring overflow.

    Equipment still belongs to its optimizer. Identification, mining, carry
    reservations and purpose purchases keep their existing authorities.
    """
    from hengbot.town_pack_headroom import preservable
    return bool(snapshot is not None and below_floor(snapshot)
                and preservable(policy, snapshot, item))


def relief_key(policy, snapshot):
    """Terminal overflow delegates to the same proactive town owner."""
    from hengbot.town_pack_headroom import begin_key
    if not below_floor(snapshot):
        return None
    disposable = policy._overflow_disposal_item(snapshot)
    if disposable is not None and policy._junk_class(snapshot, disposable) is not None:
        return None  # The existing overflow destroy primitive owns its reason.
    return begin_key(policy, snapshot)
