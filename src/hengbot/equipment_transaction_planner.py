"""Pure transaction planning from one complete loadout to another."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from hengbot.equipment_optimizer import (
    Loadout,
    OwnedEquipment,
    SLOT_MAIN_HAND,
    SLOT_MAIN_RING,
    SLOT_LIGHT,
    SLOT_SUB_HAND,
    SLOT_SUB_RING,
    equipment_identity,
    equipment_move_identity,
)


PHASE_HOME_PREPARE = "home_prepare"
PHASE_EQUIP = "equip"
PHASE_HOME_FINALIZE = "home_finalize"


@dataclass(frozen=True)
class EquipmentTransaction:
    phase: str
    kind: str
    item_id: str
    target_slot: str | None = None
    item_identity: str = ""
    move_identity: str = ""
    # A Home withdrawal takes the entry's last piece and so frees the entry (``needs_new_home_row``);
    # a withdrawal of one piece of a Home stack (5 テレパシーのアミュレット in one entry) frees none.
    opens_home_row: bool = True


@dataclass(frozen=True)
class EquipmentTransactionPlan:
    actions: tuple[EquipmentTransaction, ...]
    blockers: tuple[str, ...]
    peak_pack_items: int
    # One one-for-one Home swap dips into the pack reserve (``_one_for_one_home_swap``).
    reserve_swap: bool = False
    # The reserve slots the plan's steps may fill, decided once when the plan is admitted
    # (town_pack_budget ``transaction_room``, recorded by equipment_capacity); every step's
    # admission reads it (town_pack_budget ``transaction_reserve_use``).
    reserve_use: int = 0

    @property
    def executable(self) -> bool:
        return not self.blockers

    def phase(self, name: str) -> tuple[EquipmentTransaction, ...]:
        return tuple(action for action in self.actions if action.phase == name)


_EQUIP_ORDER = {
    "bow": 10,
    "neck": 20,
    "light": 30,
    "body": 40,
    "outer": 50,
    "head": 60,
    "arms": 70,
    "feet": 80,
    SLOT_MAIN_RING: 90,
    SLOT_SUB_RING: 100,
    SLOT_MAIN_HAND: 110,
    SLOT_SUB_HAND: 120,
}


def _slots(loadout: Loadout) -> dict[str, OwnedEquipment]:
    return dict(loadout.slots)


# BaseitemKey::is_melee_weapon: TV_DIGGING, TV_HAFTED, TV_POLEARM, TV_SWORD.
_MELEE_WEAPON_TVALS = frozenset({20, 21, 22, 23})


def _main_takeoff_shifts_sub_hand(
    current_slots: dict[str, OwnedEquipment],
    target_slots: dict[str, OwnedEquipment],
    curse_pinned_item_ids: frozenset[str],
) -> bool:
    """Whether taking off the main hand would pull the sub-hand weapon into it.

    do_cmd_takeoff ends with verify_equip_slot(INVEN_MAIN_HAND): an uncursed
    melee weapon in the sub hand is moved into the emptied main hand
    (action/weapon-shield.cpp).  A plan that takes the main hand off first
    then finds the sub hand empty: n1-b life-411 2026-11-20 22:31, the
    bastard sword moved to the main hand, the war hammer's wield replaced it
    into the pack, and its planned sub-hand takeoff read the slot empty
    (stale-identity-invalidated:takeoff:missing).  The sub hand is taken off
    first, and re-wielded when the target keeps it.
    """
    main = current_slots.get(SLOT_MAIN_HAND)
    sub = current_slots.get(SLOT_SUB_HAND)
    target_main = target_slots.get(SLOT_MAIN_HAND)
    return bool(
        main is not None
        and (target_main is None or target_main.id != main.id)
        and sub is not None
        and sub.item.tval in _MELEE_WEAPON_TVALS
        and not sub.item.is_cursed
        and sub.id not in curse_pinned_item_ids
    )


def _refused_hand_step(
    actions: Iterable[EquipmentTransaction],
    worn: dict[str, OwnedEquipment],
    catalog: dict[str, OwnedEquipment],
) -> EquipmentTransaction | None:
    """The first step of ``actions`` the game refuses for the hands, starting from ``worn``.

    ``wield_slot`` (object/object-info.cpp) puts a melee weapon in the main hand when it
    is empty, and do_cmd_wield asks no hand while both hands are empty: a sub-hand wield
    of a melee weapon with both hands empty cannot be typed (equipment_mutation
    ``request_wield`` refuses it as sub-hand-requires-main-hand).  The main hand's takeoff
    moves an uncursed sub-hand weapon into it (verify_equip_slot).  n1-a life-546
    2026-12-04 02:23 (build bot-9279c5c02): a staged plan kept the batch "take the war
    hammer off the main hand, wield it in the sub hand" without the whip's main-hand
    batch, which did not fit; the wield was refused and the visit stopped.
    ``worn`` is updated in place with the steps before the refused one.
    """
    for action in actions:
        if action.kind == "takeoff" and action.target_slot is not None:
            worn.pop(action.target_slot, None)
            sub = worn.get(SLOT_SUB_HAND)
            if (action.target_slot == SLOT_MAIN_HAND and sub is not None
                    and sub.item.tval in _MELEE_WEAPON_TVALS and not sub.item.is_cursed):
                worn[SLOT_MAIN_HAND] = worn.pop(SLOT_SUB_HAND)
        elif action.kind in {"equip", "reposition"} and action.target_slot is not None:
            item = catalog.get(action.item_id)
            if item is None:
                continue
            if (action.target_slot == SLOT_SUB_HAND
                    and item.item.tval in _MELEE_WEAPON_TVALS
                    and worn.get(SLOT_MAIN_HAND) is None
                    and worn.get(SLOT_SUB_HAND) is None):
                return action
            for slot, worn_item in list(worn.items()):
                if worn_item.id == item.id:
                    del worn[slot]
            worn[action.target_slot] = item
    return None


# equipment_optimizer ``_is_weapon``: a combat weapon is a melee weapon that is no digging tool.
_COMBAT_WEAPON_TVALS = frozenset({21, 22, 23})


def _unarms_main_hand(
    group: Iterable[EquipmentTransaction],
    worn: dict[str, OwnedEquipment],
    catalog: dict[str, OwnedEquipment],
    target_main: OwnedEquipment | None,
) -> bool:
    """A staged batch that moves a hand and ends with no combat weapon in the main hand while the
    target puts one there (equipment_optimizer ``holds_combat_weapon``, the town's departure leaf
    ``combat_weapon_ready``).  The hands are one unit: the batch that arms the main hand goes
    first, and without room for it no hand moves, so the town re-arm (policy_equipment
    ``_town_restore_weapon_key``) still finds the carried weapon.

    n1-a life-546 2026-12-05 03:12 (build bot-310fb1e20): back from the mining run with the
    ドワーフのつるはし in the main hand and the war hammer carried (21 of 23 slots), the target's
    main-hand batch (withdraw the Home's quarterstaff, take the pick off) did not fit the pack's
    reserve; its sub-hand batch alone wielded the hammer ('wuy': do_cmd_wield asks 「二刀流で
    戦いますか？」 beside the pick) and the town end stopped on
    town:blocked:survival:combat_weapon_ready with the pick in the main hand."""
    if target_main is None or target_main.item.tval not in _COMBAT_WEAPON_TVALS:
        return False
    if not any(action.kind in {"takeoff", "equip", "reposition"}
               and action.target_slot in {SLOT_MAIN_HAND, SLOT_SUB_HAND} for action in group):
        return False
    after = dict(worn)
    _refused_hand_step(group, after, catalog)
    main = after.get(SLOT_MAIN_HAND)
    return main is None or main.item.tval not in _COMBAT_WEAPON_TVALS


def _depth_flags() -> frozenset[int]:
    """The object flags of the depth table's abilities (ability_sources ``_depth_abilities``)."""
    from hengbot.ability_sources import _depth_abilities, ability_flags
    return frozenset(ability_flags(_depth_abilities()))


def _protected(item: OwnedEquipment | None, slot: str | None = None) -> bool:
    """Shelving ``item`` (worn in ``slot``, or carried) may cost the character a depth ability:
    it gives a depth-table ability (its known flags).  A hand's piece without one keeps the
    deposit-first order of a full pack (owner 2026-11-04 「自宅の中だけ割ってよい」): a weapon
    swap at 21 of 23 slots has no other order.

    Such a piece leaves only after its replacement is worn (``plan_equipment_transactions``):
    n1-a life-546 2026-12-02 03:01 (build bot-34ac38f76), the swap to the 尊厳の宝冠 {r毒}
    deposited the carried 反射のドラゴン・シールド {r毒} first; the swap was dropped after the crown's
    withdrawal, the next plan shelved the crown for the shield, and the visit ended on
    livelock-exhausted without resist_pois."""
    if item is None:
        return False
    flags = frozenset(getattr(item.item, "known_flags", ()) or ())
    return bool(flags & _depth_flags())


def _one_for_one_home_swap(group: list[EquipmentTransaction]) -> bool:
    """Take off, shelve, take and wear, in that order: the pack ends where it began.

    Every piece taken off is shelved before the next step, so the pack holds one slot more than
    it began with at most, however many pieces the wear displaces: the main hand's batch takes
    the off hand's weapon off first (``_main_takeoff_shifts_sub_hand``), two takeoffs for one
    wear.  n1-b life-472 (2026-12-25 09:50:42, bot-9fbec5a0e, 19 of 23 slots): the target was the
    great axe alone; the visit changed the body armour, the cloak and the ring by this swap, but
    the worn rapier and katana stayed pack-space-required:1 because the shape named one takeoff
    only.  The character left with two swords under the axe's cloak and ring, both hands hitting
    5% (attack-accuracy.cpp hit_chance), until stall:melee."""
    pairs, last = group[:-2], [action.kind for action in group[-2:]]
    return (
        last == ["withdraw", "equip"] and bool(pairs) and len(pairs) % 2 == 0
        and all(off.kind == "takeoff" and shelved.kind == "deposit"
                and off.item_id == shelved.item_id
                for off, shelved in zip(pairs[::2], pairs[1::2])))


def _into_open_rows(actions, deposits) -> tuple:
    """The ``deposits`` a full Home still takes after ``actions``: one per entry the actions'
    withdrawals freed and their deposits did not take (``needs_new_home_row``)."""
    rows = sum(1 for action in actions if action.kind == "withdraw" and action.opens_home_row) - sum(
        1 for action in actions if action.kind == "deposit")
    return tuple(deposits)[:max(0, rows)]


def _full_home_deposits(actions) -> tuple:
    """A full Home's plan with each deposit kept only into an entry a withdrawal before it freed
    (``needs_new_home_row``); a displaced piece with no freed entry stays in the pack.

    n1-a life-546 2026-12-11 (tests/test_n1a_546_full_swap_1211_recorded.py): the band-91 target
    took one of the Home's 5 テレパシーのアミュレット (one entry, still there after the take) and
    the plan shelved the worn ★ファラミアのアミュレット into the 240/240 Home; the deposit was
    refused and the visit stopped town:blocked:repetition."""
    rows, kept = 0, []
    for action in actions:
        if action.kind == "withdraw" and action.opens_home_row:
            rows += 1
        elif action.kind == "deposit":
            if rows <= 0:
                continue
            rows -= 1
        kept.append(action)
    return tuple(kept)


def needs_new_home_row(actions: Iterable[EquipmentTransaction]) -> bool:
    """Whether a plan's Home moves, in order, ever hold more entries than the Home held before it.

    A withdrawal frees the entry of the piece it takes when it takes the entry's last piece
    (``opens_home_row``; a piece of a Home stack frees none); a deposit takes one (an equipment
    deposit is counted as a new entry).  A plan that never exceeds its start (each deposit after a
    withdrawal that freed its entry: the net-zero exchange) fits a full Home."""
    rows = 0
    for action in actions:
        if action.kind == "withdraw":
            rows -= 1 if action.opens_home_row else 0
        elif action.kind == "deposit":
            rows += 1
            if rows > 0:
                return True
    return False


def plan_equipment_transactions(
    items: Iterable[OwnedEquipment],
    current: Loadout,
    target: Loadout,
    *,
    current_pack_items: int,
    home_scan_complete: bool,
    pack_capacity: int = 23,
    preserve_pack_item_ids: frozenset[str] = frozenset(),
    retain_item_identities: frozenset[str] = frozenset(),
    preserve_worn_light: bool = False,
    home_deposit_available: bool = True,
    home_swap_reserve: int = 0,
    curse_pinned_item_ids: frozenset[str] = frozenset(),
    physical_capacity: int = 23,
    guard_worn_depth: bool = False,
) -> EquipmentTransactionPlan:
    """Build a batched, fail-closed Home/equipment transaction plan.

    ``curse_pinned_item_ids``: worn items the player saw cursed though the
    board's ``is_cursed`` is unset (unidentified); they block like known ones.

    Order (supervisor 2026-12-02, equip-atomic-1201), with ``guard_worn_depth``
    (a swap that recovers a missing depth ability: equipment_capacity's survival
    room): a carried piece whose shelving may cost a depth ability
    (``_protected``) is deposited last, after the replacements are withdrawn and
    worn, and a worn one is never taken off and shelved before its replacement
    is in the pack (no deposit-first batch for it); such a batch may fill the pack
    up to ``physical_capacity`` (the pack's own slots: the batch ends on the
    count it began with, so the departure's reserve is free again before the
    walk out).  A healthy kit keeps the recorded orders: the carried deposits
    first and the deposit-first batch of a full pack
    (owner 2026-11-04 「自宅の中だけ割ってよい」; its abandonment wears the piece
    again when the Home refuses it).
    """
    catalog = {item.id: item for item in items}
    current_slots = _slots(current)
    target_slots = _slots(target)
    # Restoration-owned worn items are loadout members, not Home surplus.  A
    # temporarily incomplete optimizer view must not turn them into an
    # implicit takeoff-and-shelve transaction while restoration still owns
    # their physical identity.
    for slot, item in current_slots.items():
        if item.id in preserve_pack_item_ids:
            target_slots.setdefault(slot, item)
    # An excluded refuel candidate is absent from the optimizer pool, but that
    # must never turn the worn source into an implicit takeoff transaction.
    if (
        preserve_worn_light
        and SLOT_LIGHT not in target_slots
        and SLOT_LIGHT in current_slots
    ):
        target_slots[SLOT_LIGHT] = current_slots[SLOT_LIGHT]
    current_ids = current.item_ids
    target_ids = frozenset(item.id for item in target_slots.values())
    blockers: list[str] = []

    missing = sorted(target_ids.difference(catalog))
    blockers.extend(f"missing-item:{item_id}" for item_id in missing)
    retained_in_place = {
        item.id
        for slot, item in current_slots.items()
        if target_slots.get(slot) is not None and target_slots[slot].id == item.id
    }
    for item_id in sorted(target_ids.intersection(catalog)):
        if item_id not in retained_in_place and not catalog[item_id].exploration_legal:
            blockers.append(f"illegal-target:{item_id}")

    target_home = sorted(
        (
            catalog[item_id]
            for item_id in target_ids.intersection(catalog)
            if catalog[item_id].origin == "home"
        ),
        key=lambda item: item.id,
    )
    if target_home and not home_scan_complete:
        blockers.append("home-scan-incomplete")

    changed_current = {
        item.id
        for slot, item in current_slots.items()
        if target_slots.get(slot) is None
        or target_slots[slot].id != item.id
    }
    for item_id in sorted(changed_current):
        item = catalog.get(item_id)
        if item is not None and (item.item.is_cursed or item_id in curse_pinned_item_ids):
            blockers.append(f"cursed-equipped:{item_id}")

    carried_deposits = sorted(
        (
            item
            for item in catalog.values()
            if item.origin == "pack"
            and item.id not in target_ids
            and item.id not in preserve_pack_item_ids
        ),
        key=lambda item: item.id,
    )
    prepare_deposits = [item for item in carried_deposits
                         if not (guard_worn_depth and _protected(item))]
    # A full Home takes no carried piece before a withdrawal of this plan frees an entry
    # (``needs_new_home_row``): the staged builder below shelves them only into the entries the
    # plan's withdrawals open, as the pack needs the slots.  n1-a life-546 2026-12-11 17:21: the
    # visit's first plan put eight carried pieces into the 240/240 Home first; the first was
    # refused and the visit's failed-deposit record closed every later plan.
    row_deposits = list(prepare_deposits) if not home_deposit_available else []
    if row_deposits:
        prepare_deposits = []
    # A carried piece of a depth ability goes to the Home after the swap's wears.
    deferred_deposits = tuple(
        EquipmentTransaction(
            PHASE_HOME_FINALIZE,
            "deposit",
            item.id,
            item_identity=equipment_identity(item.item),
            move_identity=equipment_move_identity(item.item),
        )
        for item in carried_deposits
        if guard_worn_depth and _protected(item)
    )
    actions: list[EquipmentTransaction] = []
    actions.extend(
        EquipmentTransaction(
            PHASE_HOME_PREPARE,
            "deposit",
            item.id,
            item_identity=equipment_identity(item.item),
            move_identity=equipment_move_identity(item.item),
        )
        for item in prepare_deposits
    )
    actions.extend(
        EquipmentTransaction(
            PHASE_HOME_PREPARE,
            "withdraw",
            item.id,
            item_identity=equipment_identity(item.item),
            move_identity=equipment_move_identity(item.item),
            opens_home_row=getattr(item.item, "count", 1) <= 1,
        )
        for item in target_home
    )

    current_positions = {item.id: slot for slot, item in current_slots.items()}
    hand_shift = _main_takeoff_shifts_sub_hand(
        current_slots, target_slots, curse_pinned_item_ids
    )
    # The kept sub-hand weapon is taken off before the main hand and worn again.
    rewield_sub = bool(
        hand_shift
        and target_slots.get(SLOT_SUB_HAND) is not None
        and target_slots[SLOT_SUB_HAND].id == current_slots[SLOT_SUB_HAND].id
    )

    changed_slots = frozenset(
        slot for slot in set(current_slots) | set(target_slots)
        if current_slots.get(slot) is None
        or target_slots.get(slot) is None
        or current_slots[slot].id != target_slots[slot].id
        or (slot == SLOT_SUB_HAND and hand_shift)
    )

    # Sorted in reverse: the sub hand (120) comes off before the main hand (110).
    takeoffs = sorted(
        (
            (slot, item)
            for slot, item in current_slots.items()
            if slot in changed_slots
        ),
        key=lambda entry: (_EQUIP_ORDER.get(entry[0], 1_000), entry[1].id),
        reverse=True,
    )
    # All explicit takeoffs run before any wield command.  They temporarily add
    # one pack item each, which is the true high-water mark for shield removal,
    # ring repositioning, and deliberately empty target slots.
    peak_pack_items = (
        current_pack_items
        - (len(prepare_deposits) if home_deposit_available else 0)
        + len(target_home)
        + len(takeoffs)
    )
    actions.extend(
        EquipmentTransaction(
            PHASE_EQUIP,
            "takeoff",
            item.id,
            slot,
            equipment_identity(item.item),
            equipment_move_identity(item.item),
        )
        for slot, item in takeoffs
    )
    equip_changes = sorted(
        (
            (slot, item)
            for slot, item in target_slots.items()
            if slot in changed_slots
        ),
        key=lambda entry: (_EQUIP_ORDER.get(entry[0], 1_000), entry[1].id),
    )
    for slot, item in equip_changes:
        kind = "reposition" if item.id in current_positions else "equip"
        actions.append(
            EquipmentTransaction(
                PHASE_EQUIP,
                kind,
                item.id,
                slot,
                equipment_identity(item.item),
                equipment_move_identity(item.item),
            )
        )

    displaced = sorted(
        (
            catalog[item_id]
            for item_id in current_ids.difference(target_ids)
            if item_id in catalog
        ),
        key=lambda item: item.id,
    )
    actions.extend(
        EquipmentTransaction(
            PHASE_HOME_FINALIZE,
            "deposit",
            item.id,
            item_identity=equipment_identity(item.item),
            move_identity=equipment_move_identity(item.item),
        )
        for item in displaced
        if equipment_identity(item.item) not in retain_item_identities
    )
    actions.extend(deferred_deposits if home_deposit_available
                   else _into_open_rows(actions, deferred_deposits))
    if peak_pack_items > pack_capacity:
        # Keep the all-at-once plan above when it fits. Otherwise build one
        # capacity-safe batch from complete slot changes; each rebuilt batch
        # must include at least one observable slot change.  A full Home never
        # removes a planned deposit (its refusal is the step-1.5a record); it
        # only stops the deposit from being counted as freed pack space.
        deposit_credit = 1 if home_deposit_available else 0
        # A full Home's entries this plan's withdrawals have opened and no deposit has taken:
        # a deposit into one of them is accepted (store_check_num reads the free space,
        # store/store.cpp), so it frees its pack slot like a deposit into a Home with room.
        open_rows = 0
        shelve_later = [
            EquipmentTransaction(
                PHASE_HOME_PREPARE,
                "deposit",
                item.id,
                item_identity=equipment_identity(item.item),
                move_identity=equipment_move_identity(item.item),
            )
            for item in row_deposits
        ]
        pack = current_pack_items
        staged = []
        for action in actions:
            if action.phase == PHASE_HOME_PREPARE and action.kind == "deposit":
                staged.append(action)
                pack -= deposit_credit
        emitted_deferred = set(deferred_deposits)
        original = {
            (action.kind, action.target_slot or action.item_id): action
            for action in actions
        }
        emitted = set(staged)
        changed = sorted(
            changed_slots,
            key=lambda slot: (_EQUIP_ORDER.get(slot, 1_000), slot),
        )
        completed_slots = set()
        staged_peak = pack
        staged_worn = dict(current_slots)
        minimum_shortfall = None
        reserve_swap = False
        target_item_ids = {item.id for item in target_slots.values()}
        finalize_deposits = {
            action.item_id: action for action in actions
            if action.phase == PHASE_HOME_FINALIZE
            and action.item_identity not in retain_item_identities
            and action not in emitted_deferred
        }

        def slot_passes():
            # A full Home: a slot refused for the pack is asked again after a later batch (or a
            # carried piece shelved into an entry a withdrawal opened) freed a slot.
            while True:
                before = len(staged)
                yield from [slot for slot in changed if slot not in completed_slots]
                if home_deposit_available or len(staged) == before:
                    return

        for slot in slot_passes():
            if slot in completed_slots:
                continue
            target = target_slots.get(slot)
            old = current_slots.get(slot)
            withdrawal = None
            if target is not None and target.origin == "home":
                candidate = original.get(("withdraw", target.id))
                if candidate is not None and candidate not in emitted:
                    withdrawal = candidate
            source_slot = current_positions.get(target.id) if target is not None else None
            takeoff_items = []
            if source_slot is not None and source_slot != slot:
                takeoff_items.append((source_slot, current_slots[source_slot]))
            if old is not None and (target is None or old.id != target.id
                                    or (slot == SLOT_SUB_HAND and hand_shift)):
                takeoff_items.append((slot, old))
            if (slot == SLOT_MAIN_HAND and hand_shift
                    and all(entry[0] != SLOT_SUB_HAND for entry in takeoff_items)):
                # The main hand's batch takes the sub-hand weapon off first.
                takeoff_items.append((SLOT_SUB_HAND, current_slots[SLOT_SUB_HAND]))
            takeoff_items.sort(
                key=lambda entry: (_EQUIP_ORDER.get(entry[0], 1_000), entry[1].id),
                reverse=True,
            )
            takeoff_actions = []
            for takeoff_slot, item in takeoff_items:
                candidate = original.get(("takeoff", takeoff_slot))
                if candidate is not None and candidate not in emitted:
                    takeoff_actions.append((item, candidate))
            equip_action = None
            if target is not None and (old is None or old.id != target.id
                                       or (slot == SLOT_SUB_HAND and rewield_sub)):
                kind = "reposition" if target.id in current_positions else "equip"
                candidate = original.get((kind, slot))
                if candidate is not None and candidate not in emitted:
                    equip_action = candidate

            deposits = []
            for item, _action in takeoff_actions:
                deposit = finalize_deposits.get(item.id)
                if (item.id not in target_item_ids and deposit is not None
                        and deposit not in emitted):
                    deposits.append((item.id, deposit))
            deposit_by_item = dict(deposits)
            # Preferred order keeps every slot worn until its replacement is in
            # the pack: withdraw, take off, wield, then store the old item.
            in_place = []
            if withdrawal is not None:
                in_place.append(withdrawal)
            in_place.extend(action for _item, action in takeoff_actions)
            if equip_action is not None:
                in_place.append(equip_action)
            in_place.extend(deposit for _item_id, deposit in deposits)
            # Fallback when that does not fit and Home has room: store each
            # displaced occupant before fetching the replacement.
            # A batch that may cost a depth ability keeps the slot worn until its
            # replacement is in the pack (``_protected``): no deposit-first order for it.
            guarded = guard_worn_depth and (
                _protected(old, slot) or _protected(target, slot)
                or any(_protected(item, takeoff_slot) for takeoff_slot, item in takeoff_items))
            deposit_first = []
            if home_deposit_available and deposits and not guarded:
                for item, action in takeoff_actions:
                    deposit_first.append(action)
                    if item.id in deposit_by_item:
                        deposit_first.append(deposit_by_item[item.id])
                if withdrawal is not None:
                    deposit_first.append(withdrawal)
                if equip_action is not None:
                    deposit_first.append(equip_action)
            group = None
            group_peak = next_pack = pack
            next_rows = open_rows
            for candidate_group in (in_place, deposit_first):
                if not candidate_group:
                    continue
                if _refused_hand_step(candidate_group, dict(staged_worn), catalog) is not None:
                    continue
                if _unarms_main_hand(candidate_group, staged_worn, catalog,
                                     target_slots.get(SLOT_MAIN_HAND)):
                    continue
                count = peak = pack
                rows = open_rows
                for action in candidate_group:
                    if action.kind in {"withdraw", "takeoff"}:
                        count += 1
                        if (action.kind == "withdraw" and not home_deposit_available
                                and action.opens_home_row):
                            rows += 1
                    elif action.kind in {"equip", "reposition"}:
                        count -= 1
                    elif action.kind == "deposit":
                        if not home_deposit_available and rows > 0:
                            rows -= 1
                            count -= 1
                        else:
                            count -= deposit_credit
                    peak = max(peak, count)
                if peak <= pack_capacity:
                    group, group_peak, next_pack, next_rows = candidate_group, peak, count, rows
                    break
                if (candidate_group is in_place and guarded and count <= pack
                        and peak <= physical_capacity):
                    group, group_peak, next_pack, next_rows = candidate_group, peak, count, rows
                    break
                # Owner 2026-11-04 「自宅の中だけ割ってよい」: one such sequence at a
                # time, and only when it ends on the count it began with.
                if (candidate_group is deposit_first and not reserve_swap and count == pack
                        and peak <= pack_capacity + home_swap_reserve
                        and _one_for_one_home_swap(candidate_group)):
                    group, group_peak, next_pack, next_rows = candidate_group, peak, count, rows
                    reserve_swap = True
                    break
                shortfall = peak - pack_capacity
                minimum_shortfall = (shortfall if minimum_shortfall is None
                                     else min(minimum_shortfall, shortfall))
            if group is None:
                if open_rows > 0 and shelve_later:
                    # The pack lacks the batch's slot: a carried piece goes into the entry a
                    # withdrawal of this plan opened, and the slot is asked again.
                    shelved = shelve_later.pop(0)
                    staged.append(shelved)
                    emitted.add(shelved)
                    open_rows -= 1
                    pack -= 1
                continue
            staged.extend(group)
            emitted.update(group)
            _refused_hand_step(group, staged_worn, catalog)
            pack = next_pack
            open_rows = next_rows
            staged_peak = max(staged_peak, group_peak)
            completed_slots.add(slot)
            if (target is not None and source_slot is not None
                    and target_slots.get(source_slot) is None):
                completed_slots.add(source_slot)

        if any(action.kind in {"takeoff", "equip", "reposition"} for action in staged):
            staged.extend(deferred_deposits if home_deposit_available
                          else deferred_deposits[:open_rows])
            if not home_deposit_available:
                staged = list(_full_home_deposits(staged))
            return EquipmentTransactionPlan(tuple(staged), tuple(blockers), staged_peak, reserve_swap)
        blockers.append(f"pack-space-required:{minimum_shortfall or 1}")
    refused = _refused_hand_step(actions, dict(current_slots), catalog)
    if refused is not None:
        blockers.append(f"sub-hand-requires-main-hand:{refused.item_id}")
    if not home_deposit_available and not blockers:
        actions = list(_full_home_deposits(actions))
    return EquipmentTransactionPlan(
        tuple(actions), tuple(dict.fromkeys(blockers)), peak_pack_items
    )
