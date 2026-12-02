"""Walk an equipment transaction plan step by step through the real step admissions.

The plan's room (town_pack_budget ``transaction_room``) is decided once, when the plan is admitted
(equipment_capacity ``plan_equipment_transactions``).  ``walk`` moves the pack and the worn kit as
each action would and asks, on each step's board, the admission the live bot asks there:

* takeoff: ``EquipmentMutationExecutor.request_takeoff`` (refused: ``town-pack-budget``) and
  equipment_capacity ``release_unaffordable_session`` (refused: the unposted takeoff's session is
  dropped);
* withdraw: town_pack_budget ``home_take_fits`` (a refusal counts only while the take's weight
  departs, ``weight_departs``: the weight is another question than the pack's room);
* equip / reposition: ``EquipmentMutationExecutor.request_wield`` (refused: ``town-pack-budget``);
* deposit: the Home takes it (no pack admission).

It returns the refusals as ``(index, kind, reason)``; an admitted plan has none.
"""
from __future__ import annotations

from dataclasses import fields, replace

from hengbot import equipment_capacity, town_pack_budget
from hengbot.equipment_mutation import EquipmentMutationExecutor
from hengbot.equipment_optimizer import equipment_identity, equipment_move_identity
from hengbot.equipment_transaction_session import EquipmentTransactionSession
from hengbot.model import InventoryItem
from hengbot.policy_constants import EQUIPMENT_SLOT_KEY

BUDGET = "town-pack-budget"


def _names(action, item) -> bool:
    return (equipment_identity(item) == action.item_identity
            or bool(action.move_identity) and equipment_move_identity(item) == action.move_identity)


def _home_item(policy, action, home):
    pieces = home if home is not None else [owned.item for owned in policy._equipment_catalog.items
                                            if owned.origin == "home"]
    return next((piece for piece in pieces if _names(action, piece)), None)


def carried(item, slot: str = "z") -> InventoryItem:
    """``item`` (a Home StoreItem or a worn piece) as the pack holds it: its fields, a pack slot."""
    if isinstance(item, InventoryItem):
        return replace(item, slot=slot)
    names = {field.name for field in fields(InventoryItem)} - {"slot"}
    return InventoryItem(slot=slot, **{name: getattr(item, name) for name in names
                                      if hasattr(item, name)})


def walk(policy, board, plan, home=None) -> list[tuple[int, str, str]]:
    """The refusals of the real admissions along ``plan`` from ``board`` (town, outside a store).

    ``policy`` is used as the live policy (its ``_equipment_transaction_session`` is the plan's
    session during the walk and restored after).  ``home``: the Home's equipment pieces (default:
    the policy's owned-equipment catalog's)."""
    saved = (policy._equipment_transaction_session, policy._equipment_transaction_owned_items,
             policy._store_visit)
    session = EquipmentTransactionSession(plan)
    policy._equipment_transaction_session = session
    policy._equipment_transaction_owned_items = []
    pack = list(board.inventory)
    worn = list(board.equipment)
    refusals = []
    try:
        for index, action in enumerate(plan.actions):
            session.index = index
            snapshot = replace(board, inventory=list(pack), equipment=list(worn), store=None,
                               town_flag=True)
            if action.kind == "takeoff":
                item = next((piece for piece in worn if piece.slot == action.target_slot), None)
                if item is None:
                    refusals.append((index, "takeoff", "missing"))
                    break
                result = EquipmentMutationExecutor().request_takeoff(
                    snapshot, "transaction-apply", EQUIPMENT_SLOT_KEY[action.target_slot],
                    policy=policy)
                if result.report == BUDGET:
                    refusals.append((index, "takeoff", BUDGET))
                equipment_capacity.release_unaffordable_session(policy, snapshot)
                if policy._equipment_transaction_session is not session:
                    refusals.append((index, "takeoff", "release"))
                    policy._equipment_transaction_session = session
                worn.remove(item)
                pack.append(carried(item))
            elif action.kind == "withdraw":
                item = _home_item(policy, action, home)
                if item is None:
                    refusals.append((index, "withdraw", "missing"))
                    break
                if (not town_pack_budget.home_take_fits(snapshot, item, 1, policy=policy)
                        and town_pack_budget.weight_departs(policy, snapshot, item, 1)):
                    refusals.append((index, "withdraw", BUDGET))
                pack.append(carried(item))
            elif action.kind in {"equip", "reposition"}:
                source = pack if action.kind == "equip" else worn
                item = next((piece for piece in source if getattr(piece, "is_equipment", False)
                             and _names(action, piece)), None)
                if item is None:
                    refusals.append((index, action.kind, "missing"))
                    break
                result = EquipmentMutationExecutor().request_wield(
                    snapshot, "transaction-apply", item, action.target_slot, EQUIPMENT_SLOT_KEY,
                    policy=policy)
                if result.report == BUDGET:
                    refusals.append((index, action.kind, BUDGET))
                displaced = next((piece for piece in worn if piece.slot == action.target_slot),
                                 None)
                if displaced is not None and displaced is not item:
                    worn.remove(displaced)
                    pack.append(carried(displaced))
                source.remove(item)
                worn.append(replace(item, slot=action.target_slot))
            elif action.kind == "deposit":
                item = next((piece for piece in pack if getattr(piece, "is_equipment", False)
                             and _names(action, piece)), None)
                if item is not None:
                    pack.remove(item)
    finally:
        (policy._equipment_transaction_session, policy._equipment_transaction_owned_items,
         policy._store_visit) = saved
    return refusals
