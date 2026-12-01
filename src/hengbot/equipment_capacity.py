"""Keep equipment plan admission consistent with the town mutation budget."""

from contextlib import contextmanager
from contextvars import ContextVar

from hengbot import equipment_target
from hengbot.equipment_transaction_planner import plan_equipment_transactions as _plan
from hengbot import town_pack_budget as budget


# A swap that closes a depth ability the worn kit lacks for the departure may use the pack's
# departure reserve down to its last slot (``survival_room``).
_SURVIVAL_ROOM: ContextVar[bool] = ContextVar("equipment_survival_room", default=False)
# The slot the forced departure keeps free in any case (departure_leaf_classes TOP_UP
# free_pack_slots_ready's line: one slot).
SURVIVAL_FREE_SLOTS = 1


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
    """Reserve expedition slots before admitting a physical equipment plan."""
    plan = _plan(*args, **kwargs)
    if not any(action.kind in {'takeoff', 'withdraw'} for action in plan.actions):
        # Empty plans and capacity relief remain legal above the budget.
        return plan
    # A recovery swap keeps each worn depth piece on until its replacement is carried
    # (equipment_transaction_planner ``guard_worn_depth``).
    recovery = _SURVIVAL_ROOM.get()
    reserved = _plan(*args, pack_capacity=budget.PACK_CAPACITY - budget.MIN_TERMINAL_FREE_PACK_SLOTS,
                     home_swap_reserve=1, guard_worn_depth=recovery, **kwargs)
    if (recovery
            and any(blocker.startswith('pack-space-required:') for blocker in reserved.blockers)):
        return _plan(*args, pack_capacity=budget.PACK_CAPACITY - SURVIVAL_FREE_SLOTS,
                     home_swap_reserve=1, guard_worn_depth=True, **kwargs)
    return reserved


def release_unaffordable_session(policy, snapshot):
    """Replan an unposted takeoff after inventory outgrows its admission.

    No item failed and no movement failed. Keep restoration debt and posted
    operations with their existing owner; only debt-free work can yield here.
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
    if budget.permits(snapshot, slots, reserve_used=budget.reserve_swap_slot(item)):
        return
    if (session.started and budget.free_slots(snapshot) >= slots
            and policy._equipment_survival_room(snapshot)):
        # A swap under way that wears a missing depth ability (the planner's survival room)
        # holds the Home and the pack until it is worn (supervisor 2026-12-02,
        # equip-atomic-1201): dropped here, its withdrawn piece was carried unworn and the next
        # plan shelved it again.  n1-a life-546 2026-12-02 03:01 (build bot-34ac38f76): 21 of 23
        # slots, the 尊厳の宝冠 {r毒} withdrawn, the helm's takeoff refused by the reserve; the
        # next plan deposited the crown for the shield and the visit ended on livelock-exhausted.
        return
    policy._release_claim_goal('equipment-capacity-replan', owners=('equipment-txn',))
    if (policy._store_visit is not None
            and policy._store_visit.owner == 'equipment-transaction'):
        policy._close_store_visit('equipment-capacity-replan')
    policy._set_equipment_transaction_session(None)
    equipment_target.invalidate_loadout_search(policy)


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
