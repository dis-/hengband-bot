"""Free every safely releasable town stack before acquiring more inventory.

The slot budget remains a floor. Selection uses the existing retention,
identification, Home and store executors, including their refusal bounds.
"""

from hengbot.model import STORE_HOME, TVAL_CAPTURE, TVAL_ROD
from hengbot.policy_constants import FOOD_TYPE_MANA

# The reason fragment of the town's pack-room stop (town:blocked:<this>).  Since 2026-11-30 only
# town_quest_reward's held reward names it; a departure purchase the pack alone refuses is no stop
# (``waive_pack_refused_leaf``).
PACK_FULL_NO_ROOM = "pack-full-no-room"


def _unneeded(policy, snapshot, item):
    """A whole surplus consumable/device no owner works on (``preservable`` less the departure's need).

    A scroll the launcher enchant read consumes this visit is not surplus:
    the read comes first (q2-launcher-damage-buy-ammo-decision-20261102)."""
    from hengbot.town_terminal import launcher_enchant_scroll
    return bool(
        snapshot is not None and snapshot.in_town
        and item.known and item.aware and not item.is_equipment
        and not item.is_bounty and not item.is_cursed
        and (item.is_potion or item.is_scroll or item.is_wand_staff
             or item.tval in {TVAL_ROD, TVAL_CAPTURE})
        and policy._entire_stack_is_surplus(snapshot, item)
        and policy._item_signature(item) not in policy._town_visit_purchases
        and not policy._identification_flow_owns(item)
        and not policy._disposal_protected_by_identification(item)
        and policy._junk_class(snapshot, item) is None
        and not launcher_enchant_scroll(policy, snapshot, item)
    )


def preservable(policy, snapshot, item):
    """A whole unneeded consumable/device, independent of current free slots."""
    return (_unneeded(policy, snapshot, item)
            and policy._carried_disposal_preserves_departure(snapshot, item, item.count))


def _without_least_identify_staff(policy, snapshot, item):
    """``snapshot`` without the Identify staff stack ``item``, or None unless it is the carried one
    with the fewest charges and the charges left are the departure's least reserve
    (``_identify_staff_adequate``)."""
    from dataclasses import replace
    if not _unneeded(policy, snapshot, item):
        return None
    staves = [staff for staff in policy._carried_identify_staves(snapshot) if staff.charges > 0]
    if item is not min(staves, default=None,
                       key=lambda staff: (staff.charges * staff.count, staff.slot)):
        return None
    left = replace(snapshot, inventory=tuple(i for i in snapshot.inventory if i is not item))
    return left if policy._identify_staff_adequate(left, cache_fixed_quest_head=False) else None


def dive_does_without(policy, snapshot, item):
    """Whether this dive can do without the Identify staff ``item`` (departure_shed): another
    carried one identifies (coordinator 2026-12-28).  The 20-charge target gives way for the visit
    that shed it (departure_shed ``identify_target_gives_way``)."""
    left = _without_least_identify_staff(policy, snapshot, item)
    return left is not None and any(
        staff.charges > 0 for staff in policy._carried_identify_staves(left))


def identify_top_up_gives_way(policy, snapshot, item):
    """The carried Identify staff stack ``item`` is only the top-up above the departure's floor, and
    a dive supply on this visit's shelves needs the slot it holds.

    An Identify staff has no retention row (item_fate reads it "home"); what keeps it in the pack
    is the 20-charge target (policy_home ``_carried_disposal_preserves_departure``).  The departure
    itself needs the least reserve (``_identify_staff_adequate``), while a supply below its own
    adequacy (departure_leaf_classes ``TOP_UP``) stops the visit, so the supply comes first
    (coordinator 2026-12-26).  Only the stack with the fewest charges gives way, only while the
    charges left are adequate, and only until the supply fits: a pack that takes the supply
    already, or that would refuse it without the stack too, keeps it.  It goes Home
    (``find_deposit``), never to a store: a later visit takes it back for the top-up.

    n1-a life-550 2026-12-26 14:02:35 (Lv50, 943,994 gold, pack 22 of 23, 14 Slime Molds: 8 of the
    11 Rations' worth one trip eats): staves of 18 and 17 charges held two slots, neither could be
    shelved or sold (either leaves less than 20), the General Store's 91 Rations at 1.0 lb were
    refused as a new stack, and the visit stopped town:blocked:supply-load-retained:food_ready.
    """
    from hengbot.town_pack_budget import refuses_new_stack
    if not refuses_new_stack(snapshot):
        return False
    left = _without_least_identify_staff(policy, snapshot, item)
    if left is None:
        return False
    kinds = _dive_supplies_below_adequacy(policy, snapshot)
    return bool(kinds) and any(
        policy._supply_ware(snapshot, kind, store_type, ware)
        and not policy._shelf_row_composable(snapshot, ware)
        and policy._shelf_row_composable(left, ware)
        for store_type, page in policy._visit_supplier_pages(snapshot).items()
        for ware in page.items for kind in kinds)


def _dive_supplies_below_adequacy(policy, snapshot):
    """The ledger kinds of the mandatory supply leaves whose adequacy (``TOP_UP``) is unmet."""
    from hengbot.departure_leaf_classes import TOP_UP
    from hengbot.departure_readiness import readiness_table
    from hengbot.town_pack_budget import MANDATORY_PURCHASE_LEAVES
    table = readiness_table(policy, snapshot, pure=True)
    return {row.kind for leaf in MANDATORY_PURCHASE_LEAVES
            if not TOP_UP[leaf](policy, snapshot)
            for row in table.leaves[leaf].items if row.kind is not None and row.short}


def food_comes_first(policy, snapshot):
    """Hungry with nothing edible carried: no pack-room deposit is made until the food is bought.

    The one answer of the pass (``eligible``) and of the deposit the other town owners yield to
    (policy_town ``_town_space_deposit_actionable``).
    """
    return bool(snapshot.player.hungry and policy._find_edible(snapshot) is None
                # A mana eater's Home device is its food: making room for
                # that take is the survival work (owner rule 2026-10-31).
                and not (snapshot.player.food_type == FOOD_TYPE_MANA
                         and policy._home_mana_food_candidate() is not None))


def eligible(policy, snapshot):
    """Never interrupt a survival departure, equipment mutation or quest return."""
    return bool(
        snapshot.in_town and not snapshot.player.recalling
        and not food_comes_first(policy, snapshot)
        and policy._equipment_mutation.state.name == "IDLE"
        and policy._equipment_transaction_session is None
        and policy._home_atomic_deposit_pending is None
        and policy._home_atomic_withdraw_pending is None
        and not policy._fixed_quest_prepare_return_required(snapshot)
        and not _merging_home_take(policy, snapshot)
    )


def _merging_home_take(policy, snapshot):
    """Finish a selected zero-slot merge without changing its shelf address."""
    from hengbot.town_pack_budget import incoming_slots
    signature = policy._home_pending_item
    if signature is None or not policy._home_knowledge_current:
        return False
    quantity = policy._home_pending_quantities.get(signature,
        policy._home_pending_quantity or 1)
    return any(policy._item_signature(item) == signature
               and incoming_slots(snapshot, item, quantity) == 0
               for item in policy._home_knowledge_items)


def _mana_food_take_fits(policy, snapshot):
    """The hungry mana eater's Home food take fits the pack now.

    The pass was started for that take (``organizing_for_mana_food_take``); once the
    shelving made the room, the rest of the pass (a junk scroll to destroy) does not
    hold the food: the survival owner keeps the board, so the destruction the wait
    expects never comes and the town stops at town:blocked:survival-mana-no-charges.
    """
    if not (snapshot.player.food_type == FOOD_TYPE_MANA and snapshot.player.hungry
            and policy._find_edible(snapshot) is None):
        return False
    from hengbot.town_pack_budget import home_take_fits
    device = policy._home_mana_food_candidate()
    return device is not None and home_take_fits(snapshot, device, 1, policy=policy)


def acquisition_waits(policy, snapshot):
    """An unstarted purchase yields to observed, actionable slot recovery."""
    return bool(organizing(policy, snapshot) and eligible(policy, snapshot)
                and not _mana_food_take_fits(policy, snapshot) and (
        policy._town_space_deposit_actionable(snapshot)
        or find_sale(policy, snapshot) is not None
        or policy._find_worthless_junk(snapshot) is not None))


def key(policy, snapshot):
    """Use beneficial supplies, preserve surplus, sell, then destroy junk."""
    from hengbot.town_pack_budget import below_floor
    if not eligible(policy, snapshot):
        return None
    if policy._random_teleport_inscription_comes_first(snapshot):
        return None
    if policy._home_knowledge_scan_inflight:
        # Optional work can continue beside a census, but an actual overflow
        # must await that census rather than declaring preserving relief absent.
        if below_floor(snapshot):
            return policy._town_producer_entry("_home_full_knowledge_key",
                lambda: policy._home_full_knowledge_key(snapshot, leave_foreign_store=True),
                family="home-scan", board=snapshot)
        return None
    result = _use_key(policy, snapshot)
    if result is not None:
        return result
    # The approved four-staff cap sells its weakest release before shelving.
    # The sale is walked to only when the in-store sale (_find_device_sale) would sell it.
    release = policy._find_surplus_identify_staff(snapshot)
    if release is not None and not policy._identify_staff_release_breaks_reserve(snapshot, release):
        outlet = policy._town_organization_sale_store(snapshot, release)
        if outlet is not None:
            result = _relief_route(policy, snapshot, outlet, release)
            if result is not None:
                return result
    if (not policy._home_knowledge_current and policy._home_available(snapshot)
            and not policy._home_deposit_abandoned
            and not policy._home_knowledge_scan_inflight
            and policy._home_knowledge_scan_epoch is None
            and any(preservable(policy, snapshot, item) for item in snapshot.inventory)):
        result = policy._town_producer_entry("_home_full_knowledge_key",
            lambda: policy._home_full_knowledge_key(snapshot, leave_foreign_store=True),
            family="home-scan", board=snapshot)
        if result is not None:
            return result
    deposit = policy._find_home_deposit(snapshot)
    if (deposit is not None and policy._home_available(snapshot)
            and not policy._home_is_full(snapshot)):
        result = _relief_route(policy, snapshot, STORE_HOME, deposit)
        if result is not None:
            return result
    sale = policy._find_town_organization_surplus(snapshot)
    if sale is not None:
        store = policy._town_organization_sale_store(snapshot, sale)
        if store is not None:
            result = _relief_route(policy, snapshot, store, sale)
            if result is not None:
                return result
    if snapshot.store is None:
        return policy._town_producer_entry("_worthless_junk_destroy_key",
            lambda: policy._worthless_junk_destroy_key(snapshot), family="shop-sell")
    return None


def find_deposit(policy, snapshot):
    if (not selection_enabled(policy, snapshot) or not eligible(policy, snapshot)
            or not policy._home_knowledge_current
            or policy._home_is_full(snapshot)):
        return None
    return next((item for item in snapshot.inventory
                 if (preservable(policy, snapshot, item)
                     or identify_top_up_gives_way(policy, snapshot, item))
                 and policy._item_signature(item) not in policy._home_rejected_deposits
                 and policy._item_signature(item) not in policy._home_pending_batch
                 and item.slot not in {policy._home_pending_slot,
                                       policy._pending_disposal_slot}), None)


def find_sale(policy, snapshot):
    """File an ordinary organization sale after Home relief is unavailable."""
    if (not selection_enabled(policy, snapshot) or not eligible(policy, snapshot)
            or policy._home_knowledge_scan_inflight):
        return None
    home_open = (policy._home_available(snapshot) and not policy._home_is_full(snapshot)
                 and not policy._home_deposit_abandoned
                 and not policy._town_store_blocked_under_applicable_bound(STORE_HOME))
    return next((item for item in snapshot.inventory
                 if preservable(policy, snapshot, item)
                 and (not home_open or policy._item_signature(item)
                      in policy._home_rejected_deposits)
                 and policy._town_organization_sale_store(snapshot, item) is not None), None)


def _use_key(policy, snapshot):
    if snapshot.store is not None:
        return None
    hostiles = policy._physical_hostiles(snapshot)
    for consume in (
            lambda: policy._town_producer_entry("_stat_restore_quaff_key",
                lambda: policy._stat_restore_quaff_key(snapshot, hostiles), board=snapshot),
            lambda: policy._town_producer_entry("_experience_potion_quaff_key",
                lambda: policy._experience_potion_quaff_key(snapshot, hostiles), board=snapshot),
            lambda: policy._town_producer_entry("_stat_gain_quaff_key",
                lambda: policy._stat_gain_quaff_key(snapshot, hostiles), board=snapshot)):
        key = consume()
        if key is not None:
            return key
    return None


def _relief_route(policy, snapshot, store, item):
    family = "home-visit" if store == STORE_HOME else "shop-sell"
    if snapshot.store is not None:
        if snapshot.store.store_type != store:
            return None
        if store == STORE_HOME:
            return policy._town_producer_entry("_open_home_deposit_key",
                lambda: policy._open_home_deposit_key(snapshot), family=family, board=snapshot)
        return policy._store_sale_entry_key(snapshot, item, "shop:batch-sell")
    if policy._town_store_blocked_under_applicable_bound(store):
        return None
    step = policy._shopping_approach_step(snapshot, store, requester=family)
    if step is None:
        return None
    return policy._town_producer_entry(
        "_shopping_approach_key",
        lambda: policy._shopping_approach_key(snapshot, step, "shop:travel"),
        family=family)


def organizing(policy, snapshot):
    """Continue only the inventory pass admitted after ordinary town errands."""
    return (snapshot.in_town and getattr(policy, "_pack_headroom_visit", None)
            == (policy._town_visit_epoch, policy._effective_town_id(snapshot)))


def selection_enabled(policy, snapshot):
    from hengbot.town_pack_budget import below_floor
    return below_floor(snapshot) or organizing(policy, snapshot) or may_begin(policy, snapshot)


def may_begin(policy, snapshot):
    """Recover blocked acquisition room without seizing a live town errand."""
    from hengbot.town_pack_budget import at_reserve_floor
    plan = policy._town_errand_plan
    return bool(
        snapshot.in_town
        and at_reserve_floor(snapshot)
        and policy._home_knowledge_current
        and not policy._home_knowledge_scan_inflight
        and policy._home_pending_item is None and not policy._home_pending_batch
        and policy._home_visit.request is None
        and (snapshot.store is None or snapshot.store.store_type == STORE_HOME)
        and (plan is None or plan.index >= len(plan.stops))
        and eligible(policy, snapshot)
        and any(preservable(policy, snapshot, item) for item in snapshot.inventory))


def begin_key(policy, snapshot):
    """The terminal seam starts a pass; free-slot recovery never ends it early."""
    if not eligible(policy, snapshot):
        return None
    begin(policy, snapshot)
    return key(policy, snapshot)


def make_room_for_home_take(policy, snapshot):
    """Shelve unneeded stacks first when a Home take does not fit the budget.

    Owner rule (2026-10-31): 「自宅にいるなら先に不要物を仕舞う」.  The admitted
    pass is the same one may_begin starts; it is only started here, beside
    the refused take, because may_begin never seizes bound work.
    """
    if (not organizing(policy, snapshot) and eligible(policy, snapshot)
            and any(preservable(policy, snapshot, item) for item in snapshot.inventory)):
        begin(policy, snapshot)


def organizing_for_mana_food_take(policy, snapshot):
    """On an open Home page, start the shelving the mana eater's Home food take needs.

    Owner rule (2026-10-31): 「自宅にいるなら先に不要物を仕舞う」.  The take itself is
    composed outside (policy_home ``_atomic_home_withdraw_dispatch_key``), so the
    Home page's survival recovery used to leave before any shelving began; with the
    entry settlement (policy_shop ``_note_home_entry``) the second entry at the same
    pack then settled the Home and the town stopped at
    town:blocked:survival-mana-no-charges (tests.test_town_followups_recorded).
    Returns whether the pass is running, so the page stays for it.
    """
    from hengbot.town_pack_budget import home_take_fits
    device = policy._home_mana_food_candidate()
    if device is not None and not home_take_fits(snapshot, device, 1, policy=policy):
        make_room_for_home_take(policy, snapshot)
    return organizing(policy, snapshot)


def purchase_needing_room(policy, snapshot):
    """The remembered supplier whose departure-blocking buy waits only on slots.

    The pack budget refuses a non-stacking departure purchase at exactly the
    reserve floor (n1-b lives 274 and 276, 2026-10-31: an affordable Identify
    staff on the Magic shop shelf, four free slots).  The supplier counts only
    when the same remembered page would sell that purchase once the stacks
    this pass may shelve or sell are gone.
    """
    from dataclasses import replace
    from hengbot.town_pack_budget import at_reserve_floor
    if (not snapshot.in_town
            or not at_reserve_floor(snapshot)
            or not eligible(policy, snapshot)
            # A carried item the identification flow owns finishes first: the
            # pass's Home deposit would shelve the item just taken out for it.
            or any(policy._identification_flow_owns(item) for item in snapshot.inventory)):
        return None
    kept = tuple(item for item in snapshot.inventory
                 if not preservable(policy, snapshot, item))
    if len(kept) == len(snapshot.inventory):
        return None
    for store_type, stock in getattr(policy, "_town_supplier_stock", {}).items():
        if store_type == STORE_HOME:
            continue
        page = replace(snapshot, store=stock)
        if (policy._departure_blocking_page_purchase(page) is None
                and policy._departure_blocking_page_purchase(
                    replace(page, inventory=kept)) is not None):
            return store_type
    return None


def make_room_for_purchase(policy, snapshot):
    """Start the pass for a refused departure purchase; the supplier is re-armed.

    The same pass as make_room_for_home_take (owner rule 2026-10-31 「自宅
    にいるなら先に不要物を仕舞う」), started for a purchase instead of a take.
    """
    if organizing(policy, snapshot):
        return None
    store_type = purchase_needing_room(policy, snapshot)
    if store_type is None:
        return None
    begin(policy, snapshot)
    policy._rearm_town_store_for_new_work(store_type, release_visit_bound=True)
    return key(policy, snapshot)


def make_room_for_refused_purchase(policy, snapshot):
    """Start the pass for a wanted buy the shop page refused only for a slot.

    The same pass as make_room_for_purchase, started from the page's own
    refusal (``_next_purchase`` full-pack-nonstacking) for a buy that is not
    a departure claim (the dark street's light, a quest's carry).  Without
    room to make nothing starts, and the refusal stands as before.
    """
    if (organizing(policy, snapshot) or not eligible(policy, snapshot)
            or not room_can_be_made(policy, snapshot)):
        return
    begin(policy, snapshot)


def room_can_be_made(policy, snapshot):
    """Whether this pass, or the identification it waits for, can free a slot."""
    return (any(preservable(policy, snapshot, item)
                or policy._identification_flow_owns(item) for item in snapshot.inventory)
            or policy._find_home_deposit(snapshot) is not None
            or policy._find_town_organization_surplus(snapshot) is not None
            or policy._find_worthless_junk(snapshot) is not None)


def pack_full_no_room(policy, snapshot):
    """The remembered supplier's departure buy (a PurchaseSelection) only the pack refuses, with
    no room to make: no stack can be shelved at Home, sold or destroyed, and a restock never
    changes the refusal (n1-b lives 274 and 276 waited town:wait-restock:magic)."""
    from dataclasses import replace
    from hengbot.town_pack_budget import assuming_room, refuses_new_stack
    if (not snapshot.in_town or snapshot.store is not None
            or not refuses_new_stack(snapshot)
            or organizing(policy, snapshot) or not eligible(policy, snapshot)
            or room_can_be_made(policy, snapshot)):
        return None
    for store_type, stock in getattr(policy, "_town_supplier_stock", {}).items():
        if store_type == STORE_HOME:
            continue
        page = replace(snapshot, store=stock)
        if policy._departure_blocking_page_purchase(page) is not None:
            continue
        with assuming_room():
            refused = policy._departure_blocking_page_purchase(page)
        if refused is not None:
            return refused
    return None


def waive_pack_refused_leaf(policy, snapshot):
    """The one answer to a departure purchase only the pack refuses (MAINTAINABILITY.md rule 2).

    The relief comes first: the pass that shelves, sells or destroys a stack
    (``make_room_for_purchase``) and Home's deposit of the space owner answer before this is asked
    (``pack_full_no_room`` finds no room to make).  Then the purchase is given up for this visit,
    never a stop: the leaf it supplies is waived for the visit when the town end may depart
    without it (``departure_leaf_classes.departs_when_spent``: an adequate top-up, optional work,
    or a non-mandatory provision such as the Identify staff), and a mandatory leaf keeps the town
    end's own path (its rescues, the mining cycle).  It returns the waived leaf; the caller sends
    no key for it and the ordinary flow goes on.

    Before 2026-11-30 this was the named stop town:blocked:pack-full-no-room (owner 2026-10-31
    「名前付きで止まる」).  n1-a life-546 2026-11-30 07:14 (Rogue CL44, 47832 gold): 19 of 23 slots,
    every stack retained; the Magic shop's Identify staff (20 charges, 707 gold) was the top-up
    of a carried 6-charge staff (adequate from IDENTIFY_CHARGE_FLOOR), refused as a new stack
    against the four-slot reserve, and the visit stopped.
    """
    from hengbot import departure_leaf_classes
    from hengbot.departure_rescues import leaf_of_category
    refused = pack_full_no_room(policy, snapshot)
    if refused is None:
        return None
    leaf = leaf_of_category(policy, snapshot, refused.match.category)
    if (leaf is None or leaf in departure_leaf_classes.waived_for_visit(policy)
            or leaf not in departure_leaf_classes.departs_when_spent(policy, snapshot, (leaf,))):
        return None
    departure_leaf_classes.waive_for_visit(policy, (leaf,))
    print(f"<pack-room-waiver> {leaf}: {refused.match.category} from store {refused.supplier} "
          f"refused only by the pack, waived for this town visit", flush=True)
    return leaf


def begin(policy, snapshot):
    """Remember the admitted inventory pass across observed transfers."""
    policy._pack_headroom_visit = (policy._town_visit_epoch, policy._effective_town_id(snapshot))


def early_key(policy, snapshot):
    """Resume admitted cleanup, otherwise preserve the existing shortage owner."""
    if organizing(policy, snapshot):
        return key(policy, snapshot)
    if may_begin(policy, snapshot):
        return begin_key(policy, snapshot)
    room = make_room_for_purchase(policy, snapshot)
    if room is not None:
        return room
    waive_pack_refused_leaf(policy, snapshot)
    if not policy._town_space_deposit_actionable(snapshot):
        return None
    from hengbot.town_pack_budget import free_slots
    if (free_slots(snapshot) > 0
            and policy._town_order_step4_pending(snapshot)):
        return None
    policy._town_claims_active(snapshot)
    step = policy._shopping_approach_step(snapshot, requester="home-visit")
    if step is None or policy._shopping_approach_store_type != STORE_HOME:
        return None
    policy.last_reason = "shop:approach"
    return policy._town_producer_entry("_shopping_approach_key",
        lambda: policy._shopping_approach_key(snapshot, step, "shop:travel"),
        family="home-visit")
