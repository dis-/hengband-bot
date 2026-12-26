"""Keep equipment plan admission consistent with the town mutation budget."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import replace

from hengbot import equipment_target
from hengbot.equipment_transaction_planner import plan_equipment_transactions as _plan
from hengbot import town_pack_budget as budget


# A swap that closes a depth ability the worn kit lacks for the departure may use the pack's
# departure reserve down to its last slot (``survival_room``; town_pack_budget
# ``transaction_capacity``).  Read only when the plan is admitted.
_SURVIVAL_ROOM: ContextVar[bool] = ContextVar("equipment_survival_room", default=False)


@contextmanager
def survival_room(active: bool = True):
    """Plan this decision's swaps with the reserve open for a depth-ability recovery.

    The reserve (MIN_TERMINAL_FREE_PACK_SLOTS) keeps slots for the dive's loot; a swap that wears a
    missing depth ability holds a slot only between its withdrawal and its wear.  n1-a life-546
    2026-12-02 00:55: 19 of 23 slots, the 240/240 Home refusing a deposit-first order, and the
    swap that wears the 尊厳の宝冠 {r毒} and the 反射のドラゴン・シールド {r毒} from the Home stayed
    pack-space-required:1-2 while resist_pois was missing; the town end stopped on
    town:blocked:survival:depth_abilities."""
    token = _SURVIVAL_ROOM.set(bool(active))
    try:
        yield
    finally:
        _SURVIVAL_ROOM.reset(token)


def plan_equipment_transactions(*args, **kwargs):
    """Reserve expedition slots before admitting a physical equipment plan, and record on the
    admitted plan the reserve its steps may fill (town_pack_budget ``transaction_room``: the one
    answer the executor, the Home withdrawal and the release read)."""
    plan = _plan(*args, **kwargs)
    if not any(action.kind in {'takeoff', 'withdraw'} for action in plan.actions):
        # Empty plans and capacity relief remain legal above the budget.
        return plan
    # A recovery swap keeps each worn depth piece on until its replacement is carried
    # (equipment_transaction_planner ``guard_worn_depth``).
    recovery = _SURVIVAL_ROOM.get()
    reserved = _plan(*args, pack_capacity=budget.transaction_capacity(False),
                     home_swap_reserve=1, guard_worn_depth=recovery, **kwargs)
    if (recovery
            and any(blocker.startswith('pack-space-required:') for blocker in reserved.blockers)):
        reserved = _plan(*args, pack_capacity=budget.transaction_capacity(True),
                         home_swap_reserve=1, guard_worn_depth=True, **kwargs)
    return replace(reserved, reserve_use=budget.transaction_room(reserved))


def probe_board(policy, snapshot) -> bool:
    """``snapshot`` is this decision's board with a stack more in the pack: a question about an item
    (policy_home ``_home_full_sale_candidate`` asks the sale gates of every Home piece so), not an
    observation of the pack."""
    board = getattr(policy, "_equipment_mutation_counted_board", None)
    return (board is not None and board is not snapshot and board.turn == snapshot.turn
            and len(snapshot.inventory) > len(board.inventory))


def release_unaffordable_session(policy, snapshot):
    """Replan an unposted takeoff after inventory outgrows its admission.

    No item failed and no movement failed. Keep restoration debt and posted
    operations with their existing owner; only debt-free work can yield here.
    The admission is the executor's own (town_pack_budget ``transaction_step_fits``: the room
    the plan recorded), so a takeoff the executor would compose is never dropped here and one it
    refuses is never kept waiting.
    """
    session = policy._equipment_transaction_session
    action = getattr(session, 'current_action', None)
    if (not snapshot.in_town or action is None or action.kind != 'takeoff'
            or not session.executable
            or session.pending_action is not None
            or policy._equipment_transaction_owned_items):
        return
    item = next((item for item in snapshot.equipment
                 if item.slot == action.target_slot), None)
    if item is None:
        return
    slots = budget.incoming_slots(snapshot, item, item.count)
    if budget.transaction_step_fits(policy, snapshot, item, slots):
        return
    _drop_unstarted_session(policy, 'equipment-capacity-replan')


def _drop_unstarted_session(policy, reason):
    """Drop a session that moved nothing yet: no failure is remembered, the next search plans
    again (the release above, and the departure's close below)."""
    policy._release_claim_goal(reason, owners=('equipment-txn',))
    if (policy._store_visit is not None
            and policy._store_visit.owner == 'equipment-transaction'):
        policy._close_store_visit(reason)
    policy._set_equipment_transaction_session(None)
    equipment_target.invalidate_loadout_search(policy)


def close_for_departure(policy, snapshot):
    """Close the swap the town end found open with no step to give (departure_rescues
    ``equipment-transfer``).  One that moved nothing yet is dropped like an unaffordable one (the
    next visit plans again); one that moved pieces is abandoned the way a blocked one is
    (``_abandon_blocked_equipment_transaction``: its pieces return through the restoration).  A
    posted action still awaiting its confirmation is left to it."""
    session = policy._equipment_transaction_session
    if session is None or session.pending_action is not None:
        return
    if (not policy._equipment_transaction_owned_items
            and not session.started):
        _drop_unstarted_session(policy, 'equipment-transfer-departure-close')
        return
    policy._abandon_blocked_equipment_transaction(snapshot)


def lost_ability_rewear(policy, snapshot, *, on_store_page: bool = False):
    """(item, slot) of a carried piece that gives a depth ability the worn kit lacks for the
    departure (deep_climb ``departure_gaps``), wearable without losing another worn depth
    ability, or None.  No swap may be running (it owns the pieces).  The wear is made outside;
    ``on_store_page``: asked on a store page (its exit comes first)."""
    from hengbot import ability_sources, deep_climb
    from hengbot.equipment_optimizer import slot_for
    from hengbot.model import TVAL_SHIELD
    if (policy._equipment_transaction_session is not None
            or (snapshot.store is not None) != on_store_page
            or not (snapshot.in_town or on_store_page)):
        return None
    try:
        depth = policy._equipment_departure_destination_depth(snapshot)
    except (AttributeError, TypeError, ValueError):
        return None
    if not depth or depth < 1:
        return None
    gaps = deep_climb.departure_gaps(policy, snapshot, depth)
    # The flags of the landing's rows: a wear may displace a depth ability needed only deeper.
    from hengbot.policy_constants import required_depth_gates
    depth_flags = frozenset(ability_sources.ability_flags(
        ability_sources._depth_abilities() & required_depth_gates(depth)))
    for ability in sorted(gaps):
        flag = ability_sources.ability_flag(ability)
        if flag is None:
            continue
        for item in snapshot.inventory:
            if not (item.is_equipment and flag in item.known_flags
                    and ability_sources.gives_row(ability, item)
                    and ability_sources._usable_source(item)):
                continue
            slot = "sub_hand" if item.tval == TVAL_SHIELD else slot_for(item)
            if slot is None:
                continue
            displaced = next((worn for worn in snapshot.equipment if worn.slot == slot), None)
            if displaced is not None:
                others = frozenset(flag for worn in snapshot.equipment if worn is not displaced
                                   for flag in worn.known_flags)
                lost = (frozenset(displaced.known_flags) & depth_flags) - others
                if lost - frozenset(item.known_flags) or displaced.is_cursed:
                    continue
            return item, slot
    return None


def abort_rewear_key(policy, snapshot):
    """The closing step of an equipment swap that ended without its wear: wear the carried piece
    of a missing depth ability (``lost_ability_rewear``) before the visit names a stop or
    departs (supervisor 2026-12-02, equip-atomic-1201: no depth ability the swap's pieces give
    is lost to an abandoned swap).  n1-a life-546 2026-12-02 03:01 (build bot-34ac38f76): the
    swap was dropped with the 尊厳の宝冠 {r毒} withdrawn and unworn."""
    found = lost_ability_rewear(policy, snapshot)
    if found is None:
        return None
    item, slot = found
    # The swap's end returns the slot through the one return exit (slot_lending).
    from hengbot import slot_lending
    key = slot_lending.wield_back(policy, snapshot, "equipment-abort-rewear", item, slot)
    if key is not None:
        policy.last_reason = "equipment-transaction:abort-rewear"
    return key
