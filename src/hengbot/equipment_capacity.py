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
    reserved = _plan(*args, pack_capacity=budget.PACK_CAPACITY - budget.MIN_TERMINAL_FREE_PACK_SLOTS,
                     home_swap_reserve=1, **kwargs)
    if (_SURVIVAL_ROOM.get()
            and any(blocker.startswith('pack-space-required:') for blocker in reserved.blockers)):
        return _plan(*args, pack_capacity=budget.PACK_CAPACITY - SURVIVAL_FREE_SLOTS,
                     home_swap_reserve=1, **kwargs)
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
    if item is None or budget.permits(snapshot, budget.incoming_slots(snapshot, item, item.count),
                                      reserve_used=budget.reserve_swap_slot(item)):
        return
    policy._release_claim_goal('equipment-capacity-replan', owners=('equipment-txn',))
    if (policy._store_visit is not None
            and policy._store_visit.owner == 'equipment-transaction'):
        policy._close_store_visit('equipment-capacity-replan')
    policy._set_equipment_transaction_session(None)
    equipment_target.invalidate_loadout_search(policy)
