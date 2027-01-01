"""The Home's cap of 200 stacks and the tidy that keeps it (Home root fix stage 2).

Owner 2026-11-19 「自宅の満杯問題で問題を起こしすぎなので根本解決すること」, on the
PROPOSAL (C:\\hengband-backups\\pdca\\home-full-root-1119, 3-2 and 3-6 stage 2):

1. 「200件（空き40）」: the Home keeps at most ``home_ledger.HOME_KEEP_CAP`` stacks; the 40
   above it (powerup_home's 240, store.cpp store_get_stock_capacity) stay free for deposits.
2. 「安い順に売ってよい」: past the sellable stock, the room ranks go, cheapest first; each slot's
   top ``item_fate.KEPT_RANKS`` always stay (owner 2026-11-21 「部位ごとに残す数を5位までに減らす」:
   five, ranks 6-20 for room; it was ten, ranks 11-20).
3. 「一気に片づける」: one town visit clears the Home down to the cap (no per-visit bound).
4. 「上限を置かない」: supplies' spares are not sold to meet the cap -- refined by the supervisor
   2026-12-07 for a nearly full Home: from 230 of 240 rows the tidy also sells the supply rows
   past their kind's keep until the Home is under 220 (home_supply_cap).

What leaves is what ``item_fate.fate`` moves (``sheds``: destroy, sell, room-sale, and the supply
surplus of a nearly full Home); everything
the fate keeps stays, and a Home of only kept stock stays over the cap without a stop.  The tidy
is the full-Home relief (policy_home ``_home_full_relief_key``) with ``cap`` set: it takes no
deposits, frees ``remaining`` stacks (the count over the cap), and takes its wares in batches:
each observed take outside the Home is put on ``carried`` and the next ware is taken while the
pack keeps its reserve (``batch_grows``; a pack at its reserve floor takes a batch of one, carried
to the next store, 2026-12-01), then the batch is sold store by store (``drain``) before the next
take.  The tidy ends (``end``) when the Home is at the cap and the batch is
sold, when nothing more is to shed, or when its store cannot be reached; it does not begin
again in the same town visit (``STATE``) unless the Home stays nearly full with rows to shed
(``_reopens``, 2026-12-08).  A Home seen over the cap on an earlier visit asks
for one census per visit (``census_wanted``) so the tidy can begin.
"""
from __future__ import annotations

from typing import Any

from hengbot import home_supply_cap, item_fate, town_pack_budget
from hengbot.home_full_relief import SALE_DESTROY_FIELDS, HomeFullRelief, relief_of
from hengbot.home_ledger import HOME_DEPOSIT_ROOM, HOME_KEEP_CAP, SHED_ORDER
from hengbot.item_identity import same_memory
from hengbot.model import STORE_HOME
from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS

# powerup_home's Home (store.cpp store_get_stock_capacity, STORE_INVEN_MAX * 10).
HOME_CAPACITY = HOME_KEEP_CAP + HOME_DEPOSIT_ROOM
# The policy attribute: {"ended": the town visit epoch whose tidy ended, "count": the Home's
# stack count last seen (it outlives a stale census), "census": the visit a census was asked in,
# "reopened": (the visit, the begins after an end in it, ``_reopens``)}.
STATE = "_home_cap_tidy"
# The begins after an end in one town visit of a nearly full Home (``_reopens``).
REOPEN_LIMIT = 3
# Owner 2026-11-19 「12件を超えたら先に鑑定」: past this many unidentified Home stacks the tidy
# identifies what a carried means identifies now before it sells.
IDENTIFY_FIRST = 12
# The Home errand purposes of the relief's takes (policy_home ``_home_full_relief_key``).
RELIEF_PURPOSES = frozenset({"full-home-sale", "full-home-discard"})
SHED_FATES = frozenset(SHED_ORDER)
# ``shed_rank``'s group of the supply surplus (home_supply_cap), after the fates' groups.
SUPPLY_RANK = len(SHED_ORDER)

# --- the Home's one gate for the visit's equipment work (supervisor 2026-12-02) ------------------
# While the visit's equipment transaction is open (``equipment_work_open``) no other owner takes
# from, puts into or reorders the Home: the town entry of each of these rungs (policy
# ``_town_producer_entry``) waits on ``holds_home``.  The catalogue shortage, filed outside a rung
# (policy_home ``_queue_home_catalogue_shortages``), reads ``equipment_work_open`` itself; the ware
# a plan that cannot start does not hold back is ``shortage_waits``' answer.
HOME_GATED_RUNGS = frozenset({
    "_home_full_relief_key",          # the cap tidy and the full-Home relief: takes and sales
    "_home_disposal_processing_key",  # the Home's disposal: takes to sell or destroy
    "home-full-identification",       # the full Home's identification: takes to identify
    "_open_home_deposit_key",         # the open page's deposits (loot, weight)
    "_town_space_deposit_key",        # the pack-space deposits
})
# The Home rungs that do not wait, and why (tests/test_home_equipment_gate.py reads both lists).
HOME_GATE_EXEMPT = {
    "home-atomic-withdraw": "the execution of a take its owner filed (a gated owner, or the swap)",
    "home-atomic-deposit": "the execution of a deposit its owner filed (a gated owner, or the swap)",
    "_home_rearm_key": "the lent hands' return of the target's weapon: equipment work itself",
    "_defer_home_full_deposit": "a full Home's deferral of a deposit: moves nothing",
    "_home_full_skip_key": "the relief's skip of a ware: clears its selection, moves nothing",
    "_equipment_transaction_home_key": "the equipment transaction itself",
    "_home_catalogue_work_key": "a read-only Home catalogue",
    "_home_full_knowledge_key": "a read-only Home census",
    "home-full-knowledge": "a read-only Home census",
    "home-knowledge-after-exit": "a read-only Home census",
    "home-errand-knowledge": "a read-only Home census",
}


def _state(policy: Any) -> dict:
    state = getattr(policy, STATE, None)
    if state is None:
        state = {"ended": None, "count": None, "census": None}
        setattr(policy, STATE, state)
    return state


def stock_count(policy: Any, snapshot: Any) -> int | None:
    """The Home's stack count: the open Home page, the current census, the last page seen."""
    store = snapshot.store
    if store is not None and store.store_type == STORE_HOME and isinstance(store.stock_num, int):
        return store.stock_num
    if policy._home_knowledge_current:
        return len(policy._home_knowledge_items)
    fact = policy._home_capacity_fact()
    return None if fact is None else fact[0]


def at_cap(policy: Any, snapshot: Any) -> bool:
    """The Home holds the cap or more, short of full: a deposit would leave it over the cap.

    A full Home (``HOME_CAPACITY``) is the full-Home relief's, which sells the room ranks (6-20) for room
    on its own order (item_fate.relief_order); the cap reads the stacks below it.
    """
    count = stock_count(policy, snapshot)
    return count is not None and HOME_KEEP_CAP <= count < HOME_CAPACITY


def deposit_needs_entry(policy: Any, snapshot: Any, item: Any, quantity: int | None = None) -> bool:
    """Whether depositing ``quantity`` of ``item`` takes a new Home entry (the one answer).

    The game asks for a stack to join before it asks for a free entry: store_check_num
    (store/store.cpp:111-149) answers -1 (combine) whenever a Home stack ``is_similar`` (the same
    rules as the pack, item-entity.cpp:1003-1008 and is_similar_part 1015-1156: total <= 99), and
    only then reads the free space; home_carry (store/home.cpp:31-76) absorbs into that stack.  So
    a deposit that joins a stack is accepted by a full Home.  The answer reads the current Home
    census with the pack's similarity estimate (town_pack_budget ``incoming_slots``); without a
    current census every deposit needs an entry (the conservative answer).  Before 2026-12-01 the
    full-Home relief began on any deposit into a full Home (policy_home ``_home_full_relief_begins``
    read only ``_home_is_full``), so a few potions that would have joined a Home pile freed a slot.
    """
    if not policy._home_knowledge_current:
        return True
    count = getattr(item, "count", 1) if quantity is None else quantity
    return town_pack_budget.incoming_slots(
        snapshot, item, count, stacks=tuple(policy._home_knowledge_items)) > 0


def sheds(policy: Any, snapshot: Any, item: Any) -> bool:
    """A Home stack the cap tidy moves out: its fate is destroy, sell or room-sale, or it is a
    supply row past its kind's keep while the Home is nearly full (home_supply_cap ``sheds``,
    supervisor 2026-12-07)."""
    return (item_fate.fate(policy, snapshot, item, item_fate.SHELF) in SHED_FATES
            or home_supply_cap.sheds(policy, snapshot, item))


def shed_count(policy: Any, snapshot: Any) -> int:
    """The current Home census's stacks the cap tidy may move out (``sheds``); 0 without one."""
    if not policy._home_knowledge_current:
        return 0
    return sum(1 for item in policy._home_knowledge_items if sheds(policy, snapshot, item))


def begin_for_full_home(policy: Any, snapshot: Any, needed: int) -> bool:
    """A full Home's deposits need ``needed`` new entries: tidy to the cap first, not one by one.

    The full-Home relief frees one entry per blocked deposit (``remaining`` = the deposits), so
    a Home held at its last entries pays a relief on almost every visit: n1-a life-546
    2026-12-01 13:19-17:37, 39 town visits with the Home at 237-240 of 240, a relief in 16 of
    them, deposits of 0-8 operations a visit, and three stops at the Home (11:22, 14:33,
    17:37).  When the Home's own fates already release at least the entries the deposits
    need (``shed_count``), the cap tidy runs instead: it sheds by the fates' order down to the
    cap (``HOME_KEEP_CAP``, owner 2026-11-19 「200件（空き40）」, 「一気に片づける」), which is
    the head-room of about five visits' deposits, and the deposits go in afterwards on the
    Home's free entries.  Else the relief answers as before.  True when the tidy began.
    """
    return needed > 0 and shed_count(policy, snapshot) >= needed and begin(policy, snapshot)


def shed_rank(policy: Any, snapshot: Any, item: Any) -> tuple:
    """The cap's order of fates: destroy, sell, then the room ranks (6-20) (owner 2026-11-19 「安い順に
    売ってよい」: the room ranks (6-20) only once the sellable stock is gone); then the supply
    surplus, the kinds that free the most rows first (home_supply_cap ``shed_rank``)."""
    fate = item_fate.fate(policy, snapshot, item, item_fate.SHELF)
    if fate in SHED_ORDER:
        return (SHED_ORDER.index(fate), 0)
    return (SUPPLY_RANK, home_supply_cap.shed_rank(policy, snapshot, item))


def one_supply_kind(policy: Any, snapshot: Any, planned: list) -> list:
    """The tidy's planned ``(candidate, item)`` entries, sorted by ``shed_rank``: when the supply
    surplus comes first, only its first kind's (supervisor 2026-12-07: the kinds that free the
    most rows go first).  The take then picks the last of them on the shelf (policy_home
    ``_home_full_relief_key``), never a row of a kind that frees fewer rows."""
    first = shed_rank(policy, snapshot, planned[0][1])
    if first[0] != SUPPLY_RANK:
        return planned
    return [entry for entry in planned if shed_rank(policy, snapshot, entry[1]) == first]


def equipment_work_open(policy: Any, snapshot: Any = None) -> bool:
    """The visit's equipment work still owns the Home: the tidy waits for it.

    The equipment transaction is one plan over several sessions (deposits, then withdrawals and
    wears); between them no session is installed, and a tidy begun there takes Home wares out
    and destroys or sells them, so the plan's Home addresses shift and its withdrawals end as
    home:atomic-withdraw-target-unobserved.  n1-a life-546 2026-12-01 23:47-23:48 (build
    ce70b04e7): the arrival's tidy took a 薙刀 {並} out while the swap to the (聖戦者)カオス・ブレード
    and the 尊厳の宝冠 {r毒} deposited the 反射のドラゴン・シールド {r毒}; the withdrawals never
    came and the visit stopped on town:blocked:depth-gate:destination-79:missing-destruction,
    resist_pois.  Open work: a session in flight, or the visit's target holds a transaction not yet
    applied and the visit has not closed it (``_equipment_transaction_visit_closure``).

    With ``snapshot``: also while a digger holds the main hand and the target's weapon is carried
    (slot_lending ``return_item``): its return comes first and the target is read after it.
    n1-a life-546 2026-12-02 03:01 (build bot-34ac38f76): the arrival's tidy began with the
    digger in hand, before the target held its swap, and its take was still filed while the swap
    ran."""
    if policy._equipment_transaction_session is not None:
        return True
    from hengbot import equipment_target, slot_lending
    preparation = equipment_target.loadout_target(policy)
    transaction = getattr(preparation, "transaction", None)
    closure = getattr(policy, "_equipment_transaction_visit_closure", None)
    if closure is not None and closure.get("epoch") == policy._town_visit_epoch:
        return False
    if (transaction is not None and getattr(transaction, "actions", ())
            and not policy._optimization_already_applied(preparation)):
        return True
    if snapshot is None or not getattr(snapshot, "in_town", False):
        return False
    hand = next((item for item in snapshot.equipment if item.slot == slot_lending.MAIN_HAND), None)
    return bool(hand is not None and hand.is_digging_tool
                and slot_lending.return_item(policy, snapshot, slot_lending.MAIN_HAND) is not None)


def relief_free(policy: Any, snapshot: Any) -> bool:
    """The relief may act on this town board as far as the player and the open store work go; the
    hostiles in view are the caller's question (``ware_goes_on``, policy ``_decide``)."""
    player = snapshot.player
    return (snapshot.in_town and not player.recalling
            and player.hp >= player.max_hp
            and not (player.poisoned or player.cut or player.confused or player.blind)
            and player.food_state in {"normal", "full", "gorged"}
            and policy._home_atomic_deposit_pending is None
            and policy._home_atomic_withdraw_pending is None
            and policy._store_buy_inflight is None
            and policy._batch_sell_pending is None)


def ware_goes_on(policy: Any, snapshot: Any) -> bool:
    """The relief is walking a ware it chose in this town: its errand finishes before the trips out
    of the town start, whether or not a hostile is in view.

    The relief's own rung (policy ``_decide``) asks for a board without hostiles and stands above
    the class sequences that leave the town, so a monster the hunt cannot reach gave each side its
    own boards: n1-c life-259 2027-01-01 18:55:13-18:57:34, a sleeping ガラガラヘビ 19 cells off, seen
    from one row of cells only, and 168 steps between the Magic shop and the inn until
    quest:blocked:me-staff.  The trips read this answer (policy_quest ``_opening_q34_town_key``); with
    a hostile in view the hunt and the combat rungs answer first, then the relief is asked again
    (ladder_objectives)."""
    relief = relief_of(policy)
    return (relief is not None and snapshot.store is None
            and (relief.sale is not None or bool(relief.carried))
            and not relief.awaiting_identification_source
            and relief.town == policy._effective_town_id(snapshot)
            and not (relief.cap and equipment_work_open(policy))
            and relief_free(policy, snapshot))


def shortage_waits(policy: Any, snapshot: Any, item: Any) -> bool:
    """While the visit's swap is planned and no session runs (``equipment_work_open``), the Home's
    ``item`` waits for it as a catalogue shortage: every ware, but the book of the realm's
    *Destruction* spell (destruction_means ``spell_books``) only while the plan can start.

    The departure waits for that book, and a plan with a blocker stays open for the whole visit:
    n1-a life-550 2027-01-01 07:50-07:51, the last copy burned at 79F, entered the Home twice with
    52 copies there and its swap at pack-space-required:2-4, took an Identify staff, and stopped on
    town:blocked:unmet:destruction_carried.  A plan without one runs first: the book's slot would
    be the one its takeoff needs."""
    from hengbot import destruction_means, equipment_target
    return (not equipment_target.loadout_target_blockers(policy)
            or not destruction_means.spell_books(policy, snapshot, (item,)))


def holds_home(policy: Any, rung_name: str, board: Any = None) -> bool:
    """The town entry of ``rung_name`` waits for the visit's equipment work (the gate).

    The cap tidy waits while the visit's equipment work is open (``equipment_work_open``; one that
    has taken nothing yields, ``yield_to_equipment``); the Home's other owners wait while a swap
    is in flight (a session installed), so a visit whose swap is only planned keeps its recorded
    order (n1-a life-546 2026-11-30's closed-transaction guard).  A full-Home relief that is not
    the cap tidy passes: it frees the entry a blocked deposit -- the swap's own too -- waits for."""
    if rung_name not in HOME_GATED_RUNGS:
        return False
    if rung_name == "_home_full_relief_key":
        relief = relief_of(policy)
        if relief is not None and not relief.cap:
            return False
        if not equipment_work_open(policy):
            return False
        if relief is not None and not relief.carried and not relief.withdrawn:
            yield_to_equipment(policy)
        return True
    return policy._equipment_transaction_session is not None


def begin(policy: Any, snapshot: Any) -> bool:
    """Begin the cap tidy when the Home stands over its cap; True when it began."""
    count = stock_count(policy, snapshot)
    if (count is None or count <= HOME_KEEP_CAP
            or not snapshot.in_town or snapshot.player.recalling
            or not policy._home_knowledge_current
            or not policy._home_available(snapshot)
            or relief_of(policy) is not None
            or getattr(policy, "_home_full_retry_deposits", None) is not None
            or policy._home_errand.active
            or policy._home_pending_item is not None
            or policy._home_pending_batch
            or equipment_work_open(policy, snapshot)
            or policy._physical_hostiles(snapshot)
            or policy._inventory_overweight(snapshot)
            or not town_pack_budget.permits(snapshot, 1, reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)
            or policy._town_store_blocked_under_applicable_bound(STORE_HOME)
            # The Home settled for now (policy_shop ``_store_settled_for_visit``: two entries
            # at one gold, pack and listing): the tidy's take could not walk back in, and the
            # route's end (``end``, home:cap-tidy-store-unreachable) would close the tidy for
            # the whole visit although a later purchase releases the settlement.  n1-a
            # life-546 2026-12-05 (the melee finale fixture's visit): the tidy began on the
            # General Store's page right after the equipment catalogue's two Home entries and
            # ended there, so the visit kept its 240 of 240 Home stacks.
            or policy._store_settled_for_visit(STORE_HOME, snapshot)
            or not _reopens(policy, snapshot, count)):
        return False
    policy._home_full_relief = HomeFullRelief(
        remaining=count - HOME_KEEP_CAP, town=policy._effective_town_id(snapshot), cap=True,
        supply=home_supply_cap.begins_with(policy, snapshot))
    return True


def batch_grows(policy: Any, snapshot: Any, relief: Any) -> bool:
    """Another ware may be taken before the batch is sold.

    A pack at the reserve floor still takes a batch of one: the ware leaves at the next store
    (the round trip, town_pack_budget.round_trip_fits), so it needs a free slot, not the reserve.
    """
    room = (not item_fate.home_take_blocked(snapshot)
            or (not relief.carried
                and town_pack_budget.permits(snapshot, 1, reserve_used=MIN_TERMINAL_FREE_PACK_SLOTS)))
    return bool(relief.remaining > 0 and room and not policy._inventory_overweight(snapshot))


def take_done(policy: Any, relief: Any, signature: Any, store_type: int) -> None:
    """An observed take outside the Home joins the batch: its shelf slot is freed."""
    relief.carried = (*relief.carried, (signature, store_type, relief.useless == signature))
    relief.remaining -= 1
    taken = relief.consume("taken")
    if taken is not None and taken[0] == signature and relief.stock_count is not None:
        # As after a sale: a later census tells a put-back from the take.
        relief.settled_home_counts[signature] = max(0, relief.stock_count - taken[1])
    relief.end_sale(*SALE_DESTROY_FIELDS)
    relief.reset("stock_count", "pack_only")
    policy._home_errand.finish()


def drain(policy: Any, snapshot: Any, relief: Any) -> bool:
    """Make the next carried ware of the batch the relief's sale; False when none is left.

    A ware no longer carried (another owner sold or used it) is dropped.  The sale is a pack
    sale (``pack_only``): its shelf slot was counted at the take.
    """
    relief.draining = True
    while relief.carried:
        (signature, store_type, useless), relief.carried = relief.carried[0], relief.carried[1:]
        identity = policy._sale_signature_identity(signature)
        stacks = [item for item in snapshot.inventory
                  if policy._sale_item_identity(item) == identity]
        if not stacks:
            continue
        count = sum(item.count for item in stacks)
        relief.sale = (signature, store_type, count - stacks[0].count)
        relief.withdrawn = True
        relief.pack_only = True
        relief.mode = "sale"
        relief.rank_released = signature
        relief.useless = signature if useless else None
        return True
    relief.draining = False
    return False


def yield_to_equipment(policy: Any) -> None:
    """Drop a tidy that has taken nothing yet, for the visit's equipment work
    (``equipment_work_open``): its filed take is withdrawn and the visit is not marked ended, so
    the tidy begins again once the equipment work is done."""
    _drop(policy)


def _drop(policy: Any) -> None:
    """Drop the tidy (``yield_to_equipment``, ``end``): its pending take and its errand go."""
    relief = relief_of(policy)
    if (relief is not None and relief.sale is not None
            and same_memory(policy._home_pending_item, relief.sale[0])):
        policy._home_pending_item = None
        policy._home_pending_quantity = None
    policy._home_full_relief = None
    _withdraw_take(policy)


def _withdraw_take(policy: Any) -> None:
    """Withdraw the dropped tidy's Home take: a done or failed take is settled (``finish``) and a
    take filed but not posted is withdrawn (``cancel_unposted``).  Only the tidy's own take:
    another owner's errand is not this tidy's to end.

    ``finish`` alone settles only a done or failed take: n1-a life-546 2026-12-02 03:01 the
    yielded tidy's take stayed filed and its step-off home:atomic-withdraw-target-unobserved ran
    inside the swap; until 2026-12-08 ``end`` left its filed take active, so no tidy could begin
    again in the visit (``begin`` refuses on an active errand) and the take was left to the
    visit's other owners (home:leave-for-pending-withdraw,
    tests/test_n1a_546_home_cap_live2_1208_recorded.py)."""
    request = policy._home_errand.request
    if (policy._home_errand.active and request is not None
            and request.purpose in RELIEF_PURPOSES):
        policy._home_errand.cancel_unposted()
        policy._home_errand.finish()


def _reopens(policy: Any, snapshot: Any, count: int) -> bool:
    """The tidy may begin: it has not ended this town visit, or it ended while the Home stays
    nearly full (home_supply_cap ``BEGIN_MARGIN``) with a row it sheds (``shed_count``), at most
    ``REOPEN_LIMIT`` times a visit.

    A nearly full Home leaves the visit only after the tidy ran (supervisor 2026-12-08: a visit
    that ends at 230 rows or more without one shed while shed rows exist is the defect; the town
    end does not halt, owner 2026-11-30, so the tidy runs instead).  n1-a life-546 2026-12-08
    02:10 (build bot-cf1e6a8e6): the tidy's take of a shield was filed on a Home of 238 rows; the
    departure's purchases (food, Teleportation, Word of Recall) went first, a Home-first take of
    a ration replaced the shield's (home-visit:legacy-withdrawal:superseded-before-operation), no
    tidy key followed, a weight deposit made 239 rows and the visit left for the dungeon.  The
    records hold no board, so the end itself is not seen (its reason is overwritten by the same
    decision's next producer); an ended tidy never began again in the visit on any later board.
    A tidy that ends again on an unchanged board takes nothing, so the limit bounds the begins."""
    state = _state(policy)
    epoch = policy._town_visit_epoch
    if state["ended"] != epoch:
        return True
    if not _may_reopen(policy, count) or shed_count(policy, snapshot) <= 0:
        return False
    reopened = state.get("reopened") or (None, 0)
    state["reopened"] = (epoch, (reopened[1] if reopened[0] == epoch else 0) + 1)
    state["ended"] = None
    return True


def _may_reopen(policy: Any, count: int | None) -> bool:
    """An ended tidy of this visit may begin again on a Home of ``count`` stacks (``_reopens``):
    the Home stays nearly full and the visit's begins after an end are under the limit."""
    if count is None or count < HOME_CAPACITY - home_supply_cap.BEGIN_MARGIN:
        return False
    reopened = _state(policy).get("reopened") or (None, 0)
    return reopened[0] != policy._town_visit_epoch or reopened[1] < REOPEN_LIMIT


def end(policy: Any) -> None:
    """End the cap tidy for this town visit (``_reopens``: a nearly full Home's tidy with rows to
    shed begins again)."""
    _drop(policy)
    _state(policy)["ended"] = policy._town_visit_epoch


def observe(policy: Any, snapshot: Any) -> None:
    """Remember the Home's stack count whenever a page or a current census shows it.

    Only a sighting on this board counts: the open Home page, or the current census (which the
    observed takes keep up to date, policy_home ``_remove_taken_from_home_catalogue``).  The last
    page seen (``stock_count``'s fallback) is older than both: a relief's take is posted inside one
    key and its page is never seen, so re-reading that page put back a count from before the
    takes (n1-d life-015 2026-12-20 19:58, 202 read again as 199 after the sweep's sale).
    """
    if not snapshot.in_town:
        return
    store = snapshot.store
    if store is not None and store.store_type == STORE_HOME and isinstance(store.stock_num, int):
        _state(policy)["count"] = store.stock_num
    elif policy._home_knowledge_current:
        _state(policy)["count"] = len(policy._home_knowledge_items)


def last_seen_count(policy: Any) -> int | None:
    """The Home's stack count at its last sighting (``observe``), None before any.

    The town arbiter's progress vector reads it (policy_town ``_town_arbiter_progress_vector``):
    a census read after a round trip that sold a Home ware sees a smaller Home than the read
    before it, which is progress; a take put back returns the count, which is not.
    """
    return _state(policy)["count"]


def census_wanted(policy: Any, snapshot: Any) -> bool:
    """The Home stood over its cap when last seen and no current census shows it now: one
    census per town visit lets the tidy begin."""
    state = _state(policy)
    epoch = policy._town_visit_epoch
    return bool(snapshot.store is None and snapshot.in_town and epoch is not None
                and not policy._home_knowledge_current
                and not getattr(policy, "_home_knowledge_scan_inflight", False)
                and (state["count"] or 0) > HOME_KEEP_CAP
                and (state["ended"] != epoch or _may_reopen(policy, state["count"]))
                and state["census"] != epoch
                and policy._home_available(snapshot)
                and not policy._town_store_blocked_under_applicable_bound(STORE_HOME)
                # Only when the tidy could begin on it: the census never goes before a
                # weight deposit or another owner's Home work.
                and not policy._inventory_overweight(snapshot)
                and not item_fate.home_take_blocked(snapshot)
                and not policy._home_errand.active
                and policy._home_pending_item is None
                and not policy._home_pending_batch
                and not equipment_work_open(policy, snapshot)
                and getattr(policy, "_home_full_retry_deposits", None) is None
                and policy._find_home_deposit(snapshot) is None)


def census_requested(policy: Any) -> None:
    _state(policy)["census"] = policy._town_visit_epoch
