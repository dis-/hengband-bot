from __future__ import annotations
from hengbot.class_roles import plays_as_warrior
from hengbot import equipment_target
from hengbot import angband_finale, departure_shed, finale_prep, food_supply
from hengbot import quest_optional_carry
from hengbot.item_identity import (
    MemorySignatures, display_signature,
    remembered_stack, same_memory,
)
from hengbot import bm_destruction_fund, destruction_means, home_cap, home_cash_sale, home_supply_cap, item_fate, mining_oil_sale, pack_weight_answer, slot_lending, spare_gear, torch_release
from hengbot.item_reservation import (
    item_available,
    reservation_query_memo,
    reservation_verdict,
    reserved_item_command,
    store_item_key,
)

from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.town_hold import end_execution_delegation as town_end_execution_delegation
from hengbot.town_hold import claim_family_of as town_claim_family_of
from hengbot.town_hold import open_execution_delegation as town_open_execution_delegation
from hengbot.town_hold import terminal_goal as claim_terminal
from hengbot.ammo_carry import is_plain_store_ammo
from hengbot import home_identification, home_pass_charge, home_round_trip, home_take_admission, me_deep_launcher, pack_carry, sale_progress, store_settlement
from hengbot.home_full_relief import (
    DESTROY_FIELDS, SALE_DESTROY_FIELDS, SKIP_FIELDS, HomeFullRelief, ReliefAttribute, relief_of,
)
from hengbot.town_pack_budget import free_slots, home_take_fits, pending_purchases, room_above, round_trip_fits
from hengbot.town_pack_headroom import find_deposit, make_room_for_home_take
from hengbot.policy_constants import ADJ_STR_WEIGHT_LIMIT, AMMO_CARRY_TARGET, HOME_VISIT_LIMIT, TOWN_IDS_WITH_HOME, ZUL_TOWN_ID, SUPPLY_STORES, BUY_KEY, DESTROY_COMMAND, FOOD_MIN_SVAL, FOOD_TYPE_MANA, HOME_BATCH_RESERVED_SLOTS, MANA_FOOD_DEVICE_TARGET, LEAVE_STORE_KEY, MIN_FREE_PACK_SLOTS, MIN_TERMINAL_FREE_PACK_SLOTS, PACK_CAPACITY, PLAYER_CLASS_BERSERKER, READ_KEY, SELL_KEY, STORE_STUCK_LIMIT, TORCH_THROW_TARGET, UNUSED_DIVE_LIMIT, WAIT_KEY
from hengbot import home_identify_backlog
from hengbot import blind_teleport_staff, casting_stat_drain, consumable_policy, deep_detection_rod, item_use_route, overweight_departure, realm_attack_spells, realm_spell_book, stone_to_mud_carry, teleport_away_carry
from hengbot.home_disposal import HomeDisposalCandidate
from hengbot.home_errand import HomeErrandRequest, HomeErrandState
from hengbot.model import SV_POTION_EXPERIENCE, SV_POTION_RESTORE_EXP
from hengbot.home_visit import HomeVisitExecutor, HomeVisitKind, HomeVisitRequest as PhysicalHomeVisitRequest, HomeVisitState
from hengbot.model import PLAYER_CLASS_WARRIOR, STORE_ALCHEMIST, STORE_GENERAL, STORE_HOME, STORE_MAGIC, STORE_WEAPON, SV_POTION_RESISTANCE, SV_POTION_SPEED, SV_POTION_CURE_CRITICAL, SV_POTION_HEALING, SV_SCROLL_PHASE_DOOR, RESTORE_POTION_SVAL_BY_STAT, STAT_GAIN_POTION_SVALS, SV_SCROLL_IDENTIFY, SV_SCROLL_STAR_IDENTIFY, SV_SCROLL_STAR_REMOVE_CURSE, SV_STAFF_IDENTIFY, SV_WAND_STONE_TO_MUD, TVAL_FOOD, TVAL_POTION, TVAL_ROD, TVAL_SCROLL, TVAL_STAFF, TVAL_WAND, InventoryItem, Position, Snapshot, StoreItem, item_requires_full_identification
from hengbot.policy_types import StoreVisit, StoreVisitPhase, ProcurementHomeGate
from hengbot.latch_onset_capture import assignment_provenance
from hengbot.equipment_optimizer import AMMUNITION_TVALS, awaits_identification, equipment_identity, equipment_move_identity
from hengbot.equipment_transaction_session import observe_equipment_transactions
from dataclasses import dataclass, fields, replace
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.store_sale import known_sale_value
from hengbot.policy_supply import supply_ledger_observer_memo
from hengbot.policy_constants import EMERGENCY_POTION_CARRY_TARGET, HOME_KNOWLEDGE_MACRO
from hengbot.model import STORE_ARMOURY, STORE_TEMPLE, STORE_BLACK, STORE_BOOK
from hengbot.town_hold import hold_claims, standing_claim
import json
from datetime import datetime, timezone
from pathlib import Path
from enum import Enum
from typing import Any, NamedTuple

class WeightRelief(NamedTuple):
    """The one answer to "what is shed to get under the departure weight limit".

    Junk goes first through the town junk step (#95).  Then the carried
    retention surplus: a Home deposit while the Home has a free slot, else a
    sale, else a destruction (owner 2026-10-10). Without a deposit route,
    insufficient surplus leaves retained weight above the departure limit.
    Held items whose owner still takes them out of the pack (the equipment
    transaction's Home deposit, an identification with its source carried)
    make the route ``owner-pending``: those owners go first.  ``retained``
    names every other carried item with the reason it is held.
    """
    weight: int
    limit: int | None
    excess: int
    deposits: tuple
    surplus: tuple
    home_room: bool
    route: str
    retained: tuple


class _ReliefStep(Enum):
    """A relief stage that decides no key (``HomeMixin._home_full_relief_key``'s stages)."""
    # The next stage runs.
    GO_ON = "go-on"
    # The current ware's removal ended it: the relief chooses its next ware.
    WARE_DONE = "ware-done"
    # The junk sweep takes no more ware and sells the batch it carries
    # (``HomeMixin._home_sweep_batch_ends``).
    SELL_BATCH = "sell-batch"


_SWEEP_SELL_BATCH = _ReliefStep.SELL_BATCH

# The Home take executor's selecting branches (``_atomic_home_withdraw_dispatch_key``).  A queued
# take asks ``home_take_admission.refusal`` and the ammunition target before it is composed; every
# other branch is named here with why it does not (tests/test_home_take_admission_branches.py
# checks that each branch the executor sets is in one of the two).
ADMITTED_HOME_TAKE_BRANCHES = frozenset({"home-pending-item", "home-pending-batch"})
ADMISSION_EXEMPT_HOME_TAKE_BRANCHES = {
    # One mana device for a starving mana eater; refusing it would starve the character.
    "survival": "emergency food device",
    # The equipment transaction's own target: its session owns the take and its pack budget,
    # and has no queue a refusal could release.
    "equipment-transaction": "transaction session owns the take",
    # Filed through ``_file_home_errand``'s pack budget; its relief purposes take a stack out
    # to sell or discard it on purpose, which ROUND_TRIP / SOLD_THIS_VISIT would refuse.
    "home-errand": "errand filing owns the budget; relief takes out to sell",
}


@dataclass
class _ReliefWares:
    """One census's wares the relief may choose from (``_home_full_relief_wares``), for one decision."""
    # The Home's counts by signature.
    counts: dict
    # The pack cannot take a shelf ware: a carried stack goes first.
    pack_bound: bool
    # The carried stacks the relief may dispose of.
    carried_stock: tuple
    # The ids of the pack's rows among the wares.
    pack_ids: set
    # The shelf wares before the pack bound chose the carried stock.
    shelf_stock: tuple
    # The wares the relief chooses from (after the identify-cap skips).
    stock: tuple
    # The wares it may sell.
    sale_stock: tuple
    # Each ware's board without it (a pack row) or the board itself (a shelf ware), by id.
    probes: dict
    # The chosen sale ware is taken only to be sold at once (item_fate.relief_round_trip).
    round_trip: bool


class _ReliefChoice(NamedTuple):
    """The relief's next ware: the ware, its source row, and the store it goes to."""
    item: Any
    source: Any
    store_type: int


class HomeMixin:
    # The full-Home relief: None, or the relief running (home_full_relief.HomeFullRelief).
    # An old checkpoint's or a test's dict is read into the container.
    _home_full_relief = ReliefAttribute()

    def _carried_disposal_keeps_supplies(self, snapshot, item, count) -> bool:
        """No departure supply row (the ledger's) falls short by ``count`` units less of ``item``."""
        probe = replace(snapshot, inventory=tuple(
            replace(i, count=i.count-count) if i is item else i
            for i in snapshot.inventory if i is not item or i.count > count))
        before = self._supply_ledger(snapshot, self._planned_depth())
        after = self._supply_ledger(probe, self._planned_depth())
        return not any(max(0, s.required_departure-s.count) >
                       max(0, before[k].required_departure-before[k].count)
                       for k, s in after.items())

    def _carried_disposal_preserves_departure(self, snapshot, item, count) -> bool:
        """Probe actual carried counts, including the Identify charge gate."""
        if not self._carried_disposal_keeps_supplies(snapshot, item, count):
            return False
        probe = replace(snapshot, inventory=tuple(
            replace(i, count=i.count-count) if i is item else i
            for i in snapshot.inventory if i is not item or i.count > count))
        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
            # The release plan may call weak staves surplus while replacing
            # them. Disposal must not manufacture a shortage/rebuy instead.
            # A staff a standing 鑑定 replaces (supervisor 2026-11-27) is a spare item.
            return (self._identify_staff_replaced(snapshot)
                    or self._total_identify_staff_charges(probe)
                    >= min(20, self._total_identify_staff_charges(snapshot)))
        return True

    def _overweight_mining_kit_reserved(self, snapshot, item) -> bool:
        planned = (self._identify_staff_mining_plan or self._recall_stockout_mining_plan
                   or self._supply_stockout_gold_target is not None
                   or self._fundraising_mode in {"prepare", "mine"}
                   or (not self._identify_staff_ready(snapshot)
                       and self._count_treasure_detection_scrolls(snapshot) > 0))
        if item.is_digging_tool and self._identify_staff_ready(snapshot) and not (
                self._identify_staff_mining_plan or self._recall_stockout_mining_plan
                or self._supply_stockout_gold_target is not None):
            return False
        return bool(planned and (item.is_treasure_detection_scroll or item.is_digging_tool
                                or item.is_light or item.is_oil or item.tval == TVAL_FOOD))

    def _overweight_surplus_candidates(self, snapshot):
        """Separate partial-stack disposal from whole-stack Home relief."""
        candidates = []
        diggers = [i for i in (*snapshot.inventory, *snapshot.equipment)
                   if i.is_digging_tool and not self._equip_blocked_by_identification(i)]
        standard = max(diggers, key=lambda i: (self._digging_tool_sale_quality(i), i.slot)) if diggers else None
        for item in snapshot.inventory:
            count = self._retention_surplus(snapshot, item)
            if (count <= 0 or item.weight <= 0 or item.is_artifact
                    or item is standard or self._overweight_mining_kit_reserved(snapshot, item)
                    # The character's own realm books are never the weight's (n1-a life-546
                    # 2026-12-07: a spare [入門書] {@ma!k} was chosen for destruction).
                    or realm_spell_book.own_book(self, snapshot, item)
                    or item_fate.held(self, snapshot, item, "shop-sell", "overweight-surplus")
                    or not self._carried_disposal_preserves_departure(snapshot, item, count)
                    or not item_fate.gear_surplus(self, snapshot, item)):
                continue
            # A ware the sale cannot tag (another ``@`` binding, policy_shop ``_sale_tag_bindable``)
            # has no buyer: the composer leaves every shop without a sale
            # (shop:sale-inscription-unavailable-leave, n1-a life-546 2026-12-07 at the Magic shop
            # and the Bookstore).
            stores = tuple(s for s in (STORE_ALCHEMIST, STORE_MAGIC, STORE_WEAPON,
                STORE_ARMOURY, STORE_GENERAL, STORE_TEMPLE, STORE_BOOK, STORE_BLACK)
                if self._store_accepts_sale(s, item) and s not in self._store_sale_refused
                and self._sale_tag_bindable(item))
            # A store's refusal is a store fact; try the remaining buyers.
            value = known_sale_value(item, item_base_cost(item, self._baseitem_costs)) or 0
            candidates.append((max(0, value)*count, self._item_signature(item), item, count, stores))
        return item_fate.weight_relief_order(self, snapshot, sorted(
            candidates, key=lambda entry: (entry[0], entry[1], entry[2].slot)))

    def _observe_overweight_surplus_effect(self, snapshot) -> bool:
        state = self._overweight_surplus_disposal
        pending = state.get("pending") if state else None
        if pending is None or not pending.get("posted"):
            return False
        count = sum(i.count for i in snapshot.inventory
                    if self._sale_item_identity(i) == pending["identity"])
        removed = pending["before_count"] - count
        if removed <= 0:
            return False
        reason = ("town:overweight-surplus-sold:home-full" if pending["mode"] == "sale"
                  else "town:overweight-surplus-destroyed:home-full")
        record = dict(time=datetime.now(timezone.utc).isoformat(), reason=reason,
            item=pending["signature"], count=removed,
            price=max(0, snapshot.player.gold-pending["gold"]),
            home_stock=pending["home_stock"], weight_before=pending["weight"],
            weight_after=self._inventory_weight(snapshot), visit_epoch=self._town_visit_epoch)
        self._overweight_surplus_record_path.parent.mkdir(parents=True, exist_ok=True)
        with self._overweight_surplus_record_path.open("a", encoding="utf8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False)+"\n")
        self._overweight_surplus_ledger.setdefault("sold", []).append(pending["identity"])
        # The carried count left by this sale: only a rise above it is a rebuy.
        self._overweight_surplus_ledger.setdefault("sold_counts", []).append(
            [list(pending["identity"]), count])
        self._overweight_surplus_ledger.pop("pending", None)
        self._save_overweight_surplus_ledger()
        state.pop("pending", None)
        sale_progress.end(self, batch=True, attempt=True)
        self._complete_claim_goal("overweight-surplus-observed", owners=("shop-sell",),
                                  kinds=("Observe",), sources=("effect", "store-operation"))
        self.last_reason = reason
        return True

    def _overweight_surplus_rebought(self, snapshot, item) -> bool:
        """Whether the identity sold this visit is carried in greater number again.

        Only a carried count above the one its sale left is a sell/rebuy loop.
        A partial sale leaves the rest carried: n1-a life-492 2026-11-07
        12:30:22 sold 12 of 35 クロスボウの矢 (+0,+0); a later take overloaded
        the pack again and the producer, picking the 23 left, stopped as a
        rebuy loop though nothing had been bought.  A sale recorded without
        its count (a ledger written before the count was kept) still stops.
        """
        identity = self._sale_item_identity(item)
        ledger = self._overweight_surplus_ledger
        if identity not in ledger.get("sold", []):
            return False
        after = [count for recorded, count in ledger.get("sold_counts", [])
                 if tuple(recorded) == identity]
        if not after:
            return True
        carried = sum(i.count for i in snapshot.inventory
                      if self._sale_item_identity(i) == identity)
        return carried > min(after)

    def _overweight_surplus_sold(self, item) -> bool:
        """Whether this visit's weight relief sold ``item``'s kind (the visit's sale ledger).

        The relief's sale is the visit's trim of a weight-bound demand: no owner takes or buys the
        kind back in the same visit (``home_take_admission`` ``SOLD_THIS_VISIT``, the launcher
        ammunition's ``_ammo_procurement_target``).  n1-b life-437 2026-12-08 04:13: 32 plain
        bolts sold at 119.6 lb of a 110.0 lb limit, 5 taken from Home again at 109.5 lb, a
        Restore Constitution bought, and the relief chose the bolts again
        (town:blocked:overweight-surplus-rebuy-loop).
        """
        return (self._sale_item_identity(item)
                in {tuple(sold) for sold in self._overweight_surplus_ledger.get("sold", [])})

    def _overweight_surplus_sold_ammo(self, snapshot) -> bool:
        """Whether this visit's weight relief sold rounds of the worn launcher's ammunition."""
        launcher = self._equipped_launcher(snapshot)
        return launcher is not None and any(
            tval == launcher.ammo_tval
            for _name, tval, _sval in (tuple(sold) for sold
                                       in self._overweight_surplus_ledger.get("sold", [])))

    def _save_overweight_surplus_ledger(self) -> None:
        path = self._overweight_surplus_ledger_path
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self._overweight_surplus_ledger), encoding="utf8")
        temporary.replace(path)

    @claims(ClaimOwner.SHOP_SELL)
    def _overweight_surplus_sale_key(self, snapshot: Snapshot) -> str | None:
        """Dispose surplus; only observed Home room can preempt selection."""
        state = self._overweight_surplus_disposal
        if state is None or not snapshot.in_town or self._equipment_transaction_owned_items:
            return None
        observed = self._observe_overweight_surplus_effect(snapshot)
        if observed:
            if not self._inventory_overweight(snapshot):
                self._overweight_surplus_disposal = None
            key = LEAVE_STORE_KEY if snapshot.store else WAIT_KEY
            if snapshot.store is None:
                self._declare_goal(claim_terminal(self.last_reason), family="shop-sell")
            self._offer_execution(key, producer="shop-sell", work_id="overweight-surplus-complete",
                next_step="store.leave.send" if snapshot.store else None,
                expected_effect="outside-store" if snapshot.store else "surplus-removed",
                state="acting" if snapshot.store else "done",
                evidence=None if snapshot.store else "surplus-inventory-removal-observed",
                post_on_emit=snapshot.store is not None, budget_ref="SELL_ATTEMPT_LIMIT")
            return key
        if (snapshot.player.hp < snapshot.player.max_hp
                or snapshot.player.poisoned or snapshot.player.cut
                or snapshot.player.confused or snapshot.player.blind
                or snapshot.player.food_state not in {"normal", "full", "gorged"}
                or self._physical_hostiles(snapshot)):
            return None
        if ((self._home_capacity_observation is not None or snapshot.store is not None)
                and not state.get("pending", {}).get("posted")
                and self._weight_relief_selection(snapshot).route == "deposit"
                and self._find_home_deposit(snapshot) is not None):
            self._overweight_surplus_disposal = None
            return None
        if not self._inventory_overweight(snapshot):
            self._overweight_surplus_disposal = None
            return None
        if state["town"] != self._effective_town_id(snapshot):
            # A relief begun in another town starts again here (its pending ware was that
            # town's store).
            state = {"town": self._effective_town_id(snapshot)}
            self._overweight_surplus_disposal = state
        candidates = list(self._weight_relief_selection(snapshot).surplus)
        limit = self._inventory_weight_limit(snapshot)
        if (sum(i.weight*n for _, _, i, n, _ in candidates)
                < self._inventory_weight(snapshot)-limit):
            if not self._home_knowledge_current:
                # The gear ranking counts the Home shelves; never stop without them.
                return self._town_producer_entry(
                    "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                    family="home-scan")
            relief = self._weight_relief_selection(snapshot)
            shed: dict[str, int] = {}
            for item in relief.deposits:
                shed[item.slot] = item.weight * self._retention_surplus(snapshot, item)
            for _, _, item, count, _ in relief.surplus:
                shed[item.slot] = max(shed.get(item.slot, 0), item.weight * count)
            # Home's give-up holds while no relief is open: a full Home with
            # a changed pack begins a new one (_home_full_relief_key), which
            # this latch must not refuse.  Read as a standing fact it blocked
            # the new relief's route to its sale (n1-b life-411 2026-11-18
            # 15:52: the shelf's ring for the Magic shop, every decision
            # town:blocked:home-full-surplus-store-unreachable).
            exhausted = (state.get("home_relief_exhausted")
                         and relief_of(self) is None)
            # The halt's relief filed this state after every other owner gave no key
            # (overweight_departure ``blocked_relief``): the weight is not handed back to them.
            owners_spent = state.get(overweight_departure.OWNERS_SPENT, False)
            if not owners_spent and (
                    (relief.route == "home-relief" and sum(shed.values()) >= relief.excess
                     and not exhausted)
                    # The owners still taking held items out of the pack go
                    # first (_weight_relief_selection); the need router files
                    # this state again if a sale is still needed after them.
                    # n1-a life-522 2026-11-14 16:34: a state filed on the
                    # board before stopped the visit ahead of the equipment
                    # transaction's Home deposits.
                    or relief.route == "owner-pending"):
                # The carried surplus no longer clears the excess, but Home's
                # relief (sell Home's surplus for a slot, then deposit) is open
                # (it did not set this state on giving up) and its deposits
                # with the surplus do clear it: hand the
                # weight back to it as the deposit branch above does, never a
                # stop while a rescue is open (town rebuild stage 3-3d, owner
                # 2026-11-12 「落ちた葉には必ず救済の手」; n1-c life-205
                # 2026-11-13 18:07 stopped here, its restart took the relief).
                self._overweight_surplus_disposal = None
                return None
            # Nothing legal is left (MAINTAINABILITY.md 2, coordinator 2026-11-27): a load that
            # costs no speed departs; a heavier one sheds reserved quantities, cheapest per
            # weight first, and departs with what cannot be shed (overweight_departure).
            if overweight_departure.give_way(self, snapshot, "no-legal-relief"):
                return None
            # Only what this disposal composes (overweight_departure ``composable_quantity``): a
            # reserved quantity the reservation refuses is not walked to a buyer or destroyed, and
            # with none left the load departs below (nothing-to-shed, force).  n1-a life-546
            # 2026-12-04 12:47: the Heroism potions and the mining set's digger were chosen, the
            # destruction composed nothing, and the town end stopped on the weight.
            candidates += overweight_departure.shed_candidates(self, snapshot, candidates,
                                                               composable=True)
        pending = state.get("pending")
        if pending and pending.get("posted") and pending["mode"] == "destroy":
            pending["waits"] = pending.get("waits", 0) + 1
            if pending["waits"] >= STORE_STUCK_LIMIT:
                # The posted destruction never showed on the board: a broken mechanism.
                return overweight_departure.halt_or_relief(
                    self, snapshot, overweight_departure.DESTROY_UNOBSERVED)
            self.last_reason = "town:overweight-surplus-await-effect"
            self._offer_execution(WAIT_KEY, producer="shop-sell", work_id="overweight-surplus-destroy",
                next_step="inventory.disposal.observe", expected_effect="surplus-removed",
                budget_ref="SELL_ATTEMPT_LIMIT")
            return WAIT_KEY
        if pending:
            chosen = next((c for c in candidates if self._sale_item_identity(c[2]) == pending["identity"]), None)
            if chosen is None and not pending.get("posted"):
                # The Armoury's page sale took it, or a pending ware is no longer
                # surplus: neither is a stop while other rows clear the excess
                # (n1-c life-134 11-04 21:42, 1682 over 1650, the sword left).
                state.pop("pending")
                pending = None
                chosen = candidates[0] if candidates else None
        else:
            chosen = candidates[0] if candidates else None
        if chosen is None:
            # Nothing can be shed (the excess is worn gear): depart with it.
            overweight_departure.give_way(self, snapshot, "nothing-to-shed", force=True)
            return None
        _, signature, item, count, stores = chosen
        open_stores = store_settlement.open_sale_stores(self, snapshot, item, stores)
        if stores and not open_stores:
            # Every buyer of the ware refused it this visit (store_settlement, class C6): as with
            # no walk to a buyer below, a load that costs no speed departs, else the ware is
            # destroyed.  n1-a life-546 2026-12-01 00:53: six rounds at the Weaponsmith for bolts
            # the full Home's parked deposit owns, 176.8 lb of a 175.0 lb limit.
            if overweight_departure.give_way(self, snapshot, "sale-stores-settled"):
                return None
        stores = open_stores
        if pending is None:
            if self._overweight_surplus_rebought(snapshot, item):
                return overweight_departure.halt_or_relief(
                    self, snapshot, overweight_departure.REBUY_LOOP)
            pending = dict(signature=signature, identity=self._sale_item_identity(item),
                before_count=sum(i.count for i in snapshot.inventory
                                 if self._sale_item_identity(i) == self._sale_item_identity(item)),
                count=count, mode="sale" if stores else "destroy", posted=False, town=state["town"],
                gold=snapshot.player.gold, weight=self._inventory_weight(snapshot),
                home_stock=(snapshot.store.stock_num if snapshot.store and snapshot.store.store_type == STORE_HOME
                            else self._home_capacity_observation[0] if self._home_capacity_observation
                            else len(self._home_knowledge_items) if self._home_knowledge_current else None))
            state["pending"] = pending
        if stores and snapshot.store is None:
            # The Home route's own terminal (Home's passes spent) never refuses the sale that
            # answers after it (departure_rescues: overweight-sale).  n1-a life-545 2026-11-27
            # 10:28:49: the need router's overweight-home-unreachable refused the walk to the
            # Weapon Smith with 10 unreserved iron shots to sell, and the visit stopped.
            overweight_departure.release_home_route_terminal(self)
            # Each buyer in order, not the first alone: replayed from n1-a life-546 2026-12-11
            # 05:37:53 (tests/test_n1a_546_rod_hoard_1211_recorded.py), the Alchemist (first of
            # the *Destruction* scroll's buyers) was observed unavailable and the scroll was
            # destroyed beside the Magic shop that buys it.
            for target in stores:
                self._rearm_town_store_for_new_work(target)
                step = self._shopping_approach_step(snapshot, target, requester="shop-sell")
                if step is not None:
                    return self._town_producer_entry("_shopping_approach_key",
                        lambda: self._shopping_approach_key(snapshot, step, "shop:travel"),
                        family="shop-sell")
            if overweight_departure.give_way(self, snapshot, "sale-store-unreachable"):
                return None
            # No walk to a buyer: the ware is destroyed instead.
            stores = ()
        if stores:
            target = snapshot.store.store_type if snapshot.store.store_type in stores else stores[0]
            if snapshot.store.store_type == target:
                key = self._town_producer_entry("_store_sell_key", lambda: self._store_sell_key(
                    snapshot, item, "town:overweight-surplus-sold:home-full"), family="shop-sell")
                if overweight_departure.sale_uncomposed(key):
                    # No sale was composed (the reservation refuses the reserved quantity the
                    # shed chose; n1-a life-545 2026-11-28 08:43: 3 of 8 Hard Biscuits at the
                    # General Store, _batch_sell_key returned "" and the empty key halted the
                    # bot).  What cannot be shed departs (overweight_departure.give_way force),
                    # and the page is left.
                    overweight_departure.give_way(self, snapshot, "shed-sale-uncomposable", force=True)
                    self.last_reason = "shop:leave-overweight-surplus"
                    self._offer_execution(LEAVE_STORE_KEY, producer="shop-sell",
                        work_id="overweight-surplus-leave", next_step="store.leave.send",
                        expected_effect="outside-store", budget_ref="SELL_ATTEMPT_LIMIT")
                    return LEAVE_STORE_KEY
                if (key and key.startswith((SELL_KEY, "{")) and self._in_store_ops_active()
                        and self._store_visit is not None):
                    key = self._in_store_commit_operation(snapshot, key)
                if key and key.startswith(SELL_KEY):
                    pending["mode"] = "sale"
                    pending["key"] = key
                    pending["gold"] = snapshot.player.gold
                    pending["weight"] = self._inventory_weight(snapshot)
                    self.last_reason = "town:overweight-surplus-sold:home-full"
                if key == LEAVE_STORE_KEY and target in self._store_sale_refused:
                    # A refusal at one buyer cannot condemn the item at every
                    # other buyer. Keep trying eligible stores before destroy.
                    self._unsellable_items.discard(self._item_signature(item))
                return key
        elif snapshot.store is None:
            pending["mode"] = "destroy"
            key = self._town_item_command_entry_key(snapshot, "overweight-surplus", item, "shop-sell")
            if key is not None:
                pending["key"] = key
                pending["gold"] = snapshot.player.gold
                pending["weight"] = self._inventory_weight(snapshot)
                self.last_reason = "town:overweight-surplus-destroyed:home-full"
                self._offer_execution(key, producer="shop-sell", work_id=f"overweight-surplus:{signature}",
                    next_step="inventory.destroy.send", arguments=(signature, count),
                    expected_effect="surplus-removed", continuation="inventory.disposal.observe",
                    budget_ref="SELL_ATTEMPT_LIMIT")
            return key
        self.last_reason = "shop:leave-overweight-surplus"
        self._offer_execution(LEAVE_STORE_KEY, producer="shop-sell", work_id="overweight-surplus-leave",
            next_step="store.leave.send", expected_effect="outside-store", budget_ref="SELL_ATTEMPT_LIMIT")
        return LEAVE_STORE_KEY

    def _home_full_has_normal_identification_source(self, snapshot: Snapshot) -> bool:
        # Class 16's absorbed Identify serves first (_carried_identify_command).
        from hengbot.me_staff_sequence import identify_power_available
        return (self._carried_identification_source(snapshot, full=False) is not None
                or identify_power_available(self, snapshot))

    def _home_is_full(self, snapshot: Snapshot) -> bool:
        store = getattr(snapshot, "store", None)
        if (store is not None and store.store_type == STORE_HOME
                and isinstance(store.stock_num, int) and isinstance(store.capacity, int)
                and store.capacity > 0 and store.stock_num >= store.capacity):
            return True
        fact = self._home_capacity_fact()
        return bool(fact and fact[0] >= fact[1])

    def _equipment_home_full(self, snapshot: Snapshot) -> bool:
        """The equipment plans' full Home: a page or this visit's capacity fact
        (``_home_is_full``), else the visit's current census (home_cap ``stock_count``).

        The capacity fact is cleared at each new town visit (policy_observation), so a Home
        known at 240 of 240 read as having room until its page was opened.  n1-a life-546
        2026-12-11 17:21 (the staff-acquire checkpoint): the visit's first equipment plan put
        eight carried pieces into that Home, the first deposit was refused, and the visit's
        failed-deposit record then discarded the band-91 target (the テレパシーのアミュレット)
        planned after the staff purchase.  Only the equipment plans read the census: the town's
        other readers keep the page answer (the 12-11 pack-full food visit buys its rations on
        it)."""
        if self._home_is_full(snapshot):
            return True
        return bool(self._home_knowledge_current
                    and len(self._home_knowledge_items) >= home_cap.HOME_CAPACITY)

    def _home_capacity_fact(self) -> tuple[int, int] | None:
        """The last Home page's (stock, capacity) of this town visit, in whichever town.

        Every town's Home is the one Home: the game keeps the Home and the Museum in the
        Outpost's stores for all towns (store/cmd-store.cpp:43,52 decide_store_town_index).
        Until 2026-12-01 the readers matched the town the page was seen in, so after an inn
        trip the full Home read as having room: n1-a life-546 2026-12-01 17:37, the second
        town of the Black Market tour started a boot swap whose deposit the 240/240 Home
        refused after the boots were off.  The fact is cleared at each new town visit
        (policy_observation).
        """
        fact = getattr(self, "_home_capacity_observation", None)
        if not fact or fact[1] <= 0:
            return None
        return fact[0], fact[1]

    def _begin_home_cap_tidy(self, snapshot: Snapshot) -> bool:
        """Begin the cap tidy over a Home past its cap (home_cap.begin); True when it began."""
        return home_cap.begin(self, snapshot)

    def _begin_home_full_relief(
        self, snapshot: Snapshot, entries: tuple, *, refused: bool = False,
    ) -> None:
        """Bind the blocked deposit batch; reclaim no more than its stack slots."""
        if relief_of(self) is not None or (not entries and not self._inventory_overweight(snapshot)):
            return
        if refused or self._home_is_full(snapshot):
            self._home_full_relief = HomeFullRelief(
                deposits=tuple(entries), remaining=max(1, len(entries)),
                town=self._effective_town_id(snapshot))

    def _begin_home_junk_sweep(self, snapshot: Snapshot) -> bool:
        """#95 slice 1b-2: file one Home junk ware's relief per Home visit.

        Design chapter 3.1: only on a Home page the town plan opened anyway,
        after the live Home page owner found no Home work (the design's
        `_shop_core` site is not on the live Home path).  The existing
        full-Home relief takes the ware (it leaves and binds the take to the
        entrance's atomic entry-take-exit) and destroys it outside; at most
        HOME_BATCH_RESERVED_SLOTS wares per town stay, and a miss ends the
        sweep for the stay.
        """
        at_home = snapshot.store is not None and snapshot.store.store_type == STORE_HOME
        # The Black Market's *Destruction* fund sells until the staff is
        # covered (owner 2026-11-07), past the stay's bound.
        # So do Home's cash wares under the fundraising line (owner 2026-11-18).
        # Both up to the visit's urgent bound (item_fate.SWEEP_URGENT_LIMIT_PER_VISIT).
        left = self._home_junk_sweep_left(snapshot)
        under_bound = left > 0
        # Outside, only for a rank 21+ ware (owner 2026-10-04, take surplus out
        # and sell): never with a recall running or a Home this town lacks.
        walks_home = (snapshot.store is None and snapshot.in_town
                      and not snapshot.player.recalling
                      and self._home_available(snapshot)
                      and self._home_knowledge_current
                      and under_bound
                      and (item_fate.urgent_sweep_ware(
                               self, snapshot, self._home_knowledge_items) is not None
                           or (self._home_junk_sweep_swept() < item_fate.SWEEP_LIMIT_PER_STAY
                               and item_fate.ordinary_sweep_ware(
                                   self, snapshot, self._home_knowledge_items) is not None)))
        if (not (at_home or walks_home)
                or not under_bound
                or not self._home_knowledge_current
                or self._home_errand.active
                or self._home_pending_item is not None
                or self._home_pending_batch
                or relief_of(self) is not None
                or getattr(self, "_home_full_retry_deposits", None) is not None
                or self._equipment_transaction_session is not None
                or self._find_home_deposit(snapshot) is not None
                or self._physical_hostiles(snapshot)
                or not self._home_junk_sweep_capacity(snapshot)):
            return False
        # One relief takes a batch (``_home_cap_tidy_batch_key``): ``remaining`` is the wares
        # the visit's bound still admits; each filed take counts (``_count_home_sweep_ware``).
        self._home_full_relief = HomeFullRelief(
            remaining=left, town=self._effective_town_id(snapshot), sweep=True)
        return True

    def _home_junk_sweep_swept(self) -> int:
        """The wares the sweep took out this town visit."""
        epoch, swept = getattr(self, "_home_junk_sweep_count", None) or (None, 0)
        return swept if epoch == self._town_visit_epoch else 0

    def _home_junk_sweep_urgent(self, snapshot: Snapshot) -> bool:
        """The sweep sells for gold needed now: the Black Market fund or the poverty cash sale."""
        return bool((snapshot.in_town and bm_destruction_fund.funding(self, snapshot))
                    or home_cash_sale.pending(self, snapshot))

    def _home_junk_sweep_left(self, snapshot: Snapshot) -> int:
        """The wares the sweep may still take out this visit: the ordinary stay bound
        (item_fate.SWEEP_LIMIT_PER_STAY), or the urgent visit bound while the fund or the cash
        sale runs it (item_fate.SWEEP_URGENT_LIMIT_PER_VISIT)."""
        swept = self._home_junk_sweep_swept()
        if swept < item_fate.SWEEP_URGENT_LIMIT_PER_VISIT and self._home_junk_sweep_urgent(snapshot):
            return item_fate.SWEEP_URGENT_LIMIT_PER_VISIT - swept
        return max(0, item_fate.SWEEP_LIMIT_PER_STAY - swept)

    def _count_home_sweep_ware(self) -> None:
        """Count one filed sweep take against the visit's bound.

        At the urgent bound the fund and the cash sale end for this stay, as a sweep that found
        no ware ends them (``_end_home_junk_sweep``): the departure no longer waits on them
        (bm_destruction_fund ``staff_pending``) and what is left is sold on a later visit.
        """
        swept = self._home_junk_sweep_swept() + 1
        self._home_junk_sweep_count = (self._town_visit_epoch, swept)
        if swept >= item_fate.SWEEP_URGENT_LIMIT_PER_VISIT:
            home_cash_sale.end(self)
            self._bm_fund_sweep_ended = self._town_visit_epoch

    def _home_sweep_fare(self) -> bool:
        """The sweep sells for the Outpost fare (policy_town ``_outpost_fare_recovery_key``).

        Owner 2026-12-21 「自宅に換金アイテムが大量にあるのだから換金すればよいだろう」: while the
        recovery runs, the sweep takes one ware at a time (``_home_sweep_reserved_slots``) and its
        most valuable one first (item_fate ``urgent_sweep_wares``)."""
        return bool(getattr(self, "_outpost_fare_recovering", False))

    def _home_sweep_single(self, snapshot: Snapshot) -> bool:
        """The sweep takes one ware at a time, each sold before the next: the Outpost fare's
        (``_home_sweep_fare``), or the cash sale's under the fundraising line
        (home_cash_sale ``due``) while the pack holds no batch above the reserve.

        n1-b life-472 2026-12-26 17:47: 19 of 23 slots used, so the sweep refused some 30,000
        gold of rings at Home and the poverty set opened with 2,845 gold."""
        return self._home_sweep_fare() or (
            home_cash_sale.due(self, snapshot)
            and not room_above(snapshot, max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS)))

    def _home_sweep_reserved_slots(self, snapshot: Snapshot) -> int:
        """Pack slots the sweep leaves free: the batch's reserve, or none for a single ware.

        Ordinarily max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS) = 5, so the sweep needs 6
        free of PACK_CAPACITY 23 (n1-a life-550 2026-12-21 18:12: 19 carried, 4 free, refused).
        A single take (``_home_sweep_single``) is one ware sold at once in this town: one free
        slot suffices."""
        return 0 if self._home_sweep_single(snapshot) else max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS)

    def _home_junk_sweep_capacity(self, snapshot: Snapshot) -> bool:
        """The sweep's standing gates: pack room and weight, a Home this visit may still enter.

        Unlike its transient gates (a pending deposit or errand, a hostile), these hold
        until something else changes the pack or the visit, so the cash sale reads them
        too (home_cash_sale.pending) and never waits on a sweep that cannot begin.
        """
        home_visit = getattr(self, "_home_visit", None)
        return not (
            self._inventory_overweight(snapshot)
            or not room_above(snapshot, self._home_sweep_reserved_slots(snapshot))
            or self._town_store_blocked_under_applicable_bound(STORE_HOME)
            or (home_visit is not None
                and home_visit.attempts_used >= home_visit.attempt_limit))

    def _end_home_junk_sweep(self, *, keep_batch: bool = False) -> None:
        """Retain the sweep's ware and end the sweep for this town stay.

        ``keep_batch``: the wares the sweep already carries out (``relief.carried``) are still
        sold -- the relief stays, takes nothing more (``remaining`` 0) and ends once its batch
        is sold (``_home_cap_tidy_batch_key``).  Without it (no route to the store) the batch
        stays in the pack as any carried stack.
        """
        relief = relief_of(self)
        sale = relief.sale if relief is not None else None
        if sale is not None and same_memory(self._home_pending_item, sale[0]):
            self._home_pending_item = None
            self._home_pending_quantity = None
        if keep_batch and relief is not None and relief.carried:
            relief.remaining = 0
        else:
            self._home_full_relief = None
        self._home_errand.finish()
        self._home_junk_sweep_count = (self._town_visit_epoch,
                                       max(self._home_junk_sweep_swept(),
                                           item_fate.SWEEP_LIMIT_PER_STAY))
        if relief is not None and relief.cash:
            # A cash ware's sweep that found no take (or no route) ends the
            # cash sale this stay: the mining set opens (home_cash_sale).
            home_cash_sale.end(self)
        if getattr(self, "_bm_destruction_shelf", None) is not None:
            # With the *Destruction* staff shelved, a sweep that found no take
            # (or no route) ends the fund's sales this stay too.
            self._bm_fund_sweep_ended = self._town_visit_epoch

    def _revalidate_home_full_destroy_after_restore(self, snapshot: Snapshot) -> None:
        """A checkpoint cannot prove its pending destroy was posted this run."""
        relief = relief_of(self)
        if relief is None or not relief.destroy_posted:
            return
        sale = relief.sale
        if sale is not None:
            signature = sale[0]
            identity = self._sale_signature_identity(signature)
            count = sum(item.count for item in snapshot.inventory
                        if self._sale_item_identity(item) == identity)
            if count <= (relief.destroy_before_count
                         if relief.destroy_before_count is not None else count):
                # The board itself settles a removal that happened before the
                # restart. Otherwise the command must be selected again.
                relief.withdrawn = True
        relief.reset(*DESTROY_FIELDS)

    def _home_full_relief_close_key(
        self, snapshot: Snapshot, *, store_unreachable: bool = False,
    ) -> str | None:
        """The relief's one close for this visit: carry its deposit (``_defer_home_full_deposit``).

        Two ends reach it: no ware is left to sell or destroy, and the ware's walk (to its store,
        or to Home for its take) has no route this visit.  Neither is a stop (MAINTAINABILITY.md
        2; owner 2026-11-19 「根本解決」, 2026-11-30 町の終わりは止まらず出発): the deposit stays
        carried (or goes to the weight's own producer when overweight) and the town plan goes on.
        n1-a life-546 2026-12-01 11:22: a town monster drew the bot off the Home entrance between
        the relief's take and its atomic withdrawal, the travel back entered the Home a second
        time at the same state, the Home was settled for the visit (``_note_home_entry``), and
        the route's ``None`` was named town:blocked:home-full-surplus-store-unreachable.
        """
        if not store_unreachable:
            parked = self._home_full_parked_sale_key(snapshot)
            if parked is not None:
                return parked
        relief = relief_of(self)
        sale = relief.sale if relief is not None else None
        if sale is not None and same_memory(self._home_pending_item, sale[0]):
            # The ware's filed take ends with the relief (as the junk sweep's end does).
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
        request = self._home_errand.request
        if request is not None and request.purpose in home_cap.RELIEF_PURPOSES:
            # Its unposted take is withdrawn too (a posted one is settled by its effect).
            self._home_errand.cancel_unposted()
        self._town_producer_entry(
            "_defer_home_full_deposit",
            lambda: self._defer_home_full_deposit(snapshot, store_unreachable=store_unreachable),
            family="home-visit")
        if self._overweight_surplus_disposal is not None:
            return self._town_producer_entry(
                "_overweight_surplus_sale_key",
                lambda: self._overweight_surplus_sale_key(snapshot), family="shop-sell")
        return None

    def _home_full_parked_sale_key(self, snapshot: Snapshot):
        """The relief's last ware before it closes: a parked deposit whose fate sells it.

        With the pack and the Home both full and no other ware, the relief would park its
        deposits again (``_defer_home_full_deposit``) and nothing frees a slot (n1-a life-546
        2026-12-09, ``_home_full_deposit_sold_for_room``).  Once per relief: the relief is
        latched (``parked_sale``) and chooses again, its parked room-sale pieces now sale wares;
        None when the latch is set, the pack has room, or no parked piece sells.
        """
        relief = relief_of(self)
        if (relief is None or relief.parked_sale or relief.sweep or relief.cap
                or free_slots(snapshot) > 0):
            return None
        deposits = {entry[0] for entry in relief.deposits}
        if not any(self._item_signature(item) in deposits
                   and self._home_full_deposit_sold_for_room(snapshot, item)
                   for item in snapshot.inventory):
            return None
        relief.parked_sale = True
        return self._home_full_relief_choose_key(snapshot, relief)

    @claims(ClaimOwner.HOME_VISIT)
    def _defer_home_full_deposit(self, snapshot: Snapshot, *, store_unreachable: bool = False) -> None:
        """Carry an unserviceable Home deposit beyond this town visit."""
        relief = relief_of(self)
        if relief is None:
            return
        if self._inventory_overweight(snapshot):
            # Required weight work cannot be parked behind its own retry
            # reservation. The separately admitted surplus producer owns it.
            # Home's relief gave up here: the producer never hands back to it.
            self._overweight_surplus_disposal = {"town": relief.town, "home_relief_exhausted": True}
            self._home_full_relief = None
            self._home_full_retry_deposits = None
            self._home_errand.finish()
            return
        self._home_full_retry_deposits = tuple(relief.deposits) or None
        self._home_full_relief = None
        self._home_errand.finish()
        self._town_blocked_reason = None

        self._home_store_block_owner = (self._town_visit_epoch, "home-full-deferred")
        self._town_visit_ledger.blocked_stores.add(STORE_HOME)
        self._town_visit_ledger.blocked_store_limits[STORE_HOME] = 1
        plan = getattr(self, "_town_errand_plan", None)
        if (plan is not None and plan.index < len(plan.stops)
                and plan.stops[plan.index] == STORE_HOME):
            if STORE_HOME not in plan.blocked_this_visit:
                plan.blocked_this_visit.append(STORE_HOME)
            plan.current_stop_passes = 0
            plan.index += 1
            self._set_town_store_attempted(
                STORE_HOME, snapshot.turn, "home-full-no-legal-relief")
        self.last_reason = ("home:full-deposit-deferred-store-unreachable" if store_unreachable
                            else "home:full-deposit-deferred-no-legal-relief")

    def _home_full_sale_candidate(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem,
    ) -> tuple[InventoryItem, int, int] | None:
        # Evaluate Home stock with the same pack retention authority, using a
        # distinct slot so an existing pack stack cannot hide its reservation.
        recall_short = self._home_full_relief_leaves_recall_short(snapshot, item)
        # A pack stack (slot a-w) probed as Home stock; the Home's own slots are numbered.
        carried = isinstance(item, InventoryItem) and str(item.slot).isalpha()
        # A parked deposit the relief sells from a full pack is ranked on a board that holds it
        # (``_carried_rank_board``).
        relief = relief_of(self)
        parked = None
        if (carried and relief is not None and getattr(relief, "parked_sale", False)
                and self._item_signature(item) in {entry[0] for entry in relief.deposits}):
            board = self._carried_rank_board(snapshot, item)
            if self._home_full_deposit_sold_for_room(board, item):
                parked = (board, item)
        if not isinstance(item, InventoryItem):
            item = InventoryItem(**{
                field.name: ("home-surplus" if field.name == "slot"
                             else getattr(item, field.name, field.default))
                for field in fields(InventoryItem)
            })
        else:
            item = replace(item, slot="home-surplus")
        signature = self._item_signature(item)
        probe = replace(snapshot, inventory=(*snapshot.inventory, item))
        store_type = self._home_full_buyer(item)
        # Owner 2026-11-17 「自宅は明確に無駄な採掘道具や矢を売却すれば空きを作れる」:
        # clearly useless stock (item_fate.clearly_useless) passes the rank keep,
        # the standing digger retention and the ammunition reservations.
        useless = item_fate.clearly_useless(self, snapshot, item, carried=carried) is not None
        if (item_fate.held(self, snapshot, item, "home-visit", "home-full-sale")
                or (not useless and item_fate.stock_reserved(
                    self, snapshot, probe, item,
                    # A supply row past its keep that the pack's shortfall alone reserves: the
                    # kept rows hold the restock (home_supply_cap ``restock_take``).
                    restock=home_supply_cap.restock_take(self, snapshot, probe, item)))
                or same_memory(signature, self._home_pending_item)
                or signature in self._home_pending_batch
                or self._home_full_merge_reserved(snapshot, item, destroy=False)
                # The store-side sale guard keeps the standing digging tool;
                # selecting it here would withdraw an item no store sale may
                # take (live 2026-10-05 05:14 retain-standing-digging-tool loop).
                # A clearly useless ware passes it at the store too: the choice records it
                # (``relief.useless``) and the admission reads that (item_fate
                # ``relief_useless``), so ``useless`` must be the answer on the real pack
                # (item_fate ``_surplus_digger`` counts the probed stack itself; n1-a life-546
                # 2026-12-05 21:20: the carried best pick read surplus, refused 85 times).
                or (not useless and self._sale_retains_digging_tool(probe, item))
                # A ware whose sale the admission refused this visit (store_settlement
                # ``settle_item``: retained or held) is not chosen again.
                or store_settlement.item_settled(self, store_settlement.SELL,
                                                 self._sale_item_identity(item))
                # Nor a ware the sale cannot tag (policy_shop ``_sale_tag_bindable``, the composer's own
                # answer): no shop can be sold it, so it stays on the shelf.  n1-a life-550 and
                # n1-d life-024 2026-12-26: a torch inscribed ``@v0=g`` was taken out and walked in
                # and out of the General store until loop-detected.  The cash sale's spare books are
                # tagged beside their cast binding (policy_shop ``_sale_tag_admitted``).
                or not (self._sale_tag_bindable(item)
                        or home_supply_cap.spare_book_part(self, snapshot, item))
                or recall_short
                or (not useless and not (
                    item_fate.gear_surplus(self, *parked)
                    if parked else item_fate.gear_surplus(self, snapshot, item)))
                or store_type is None):
            return None
        return item, store_type, item_fate.sale_value(self, item)

    @staticmethod
    def _carried_rank_board(snapshot: Snapshot, item: InventoryItem) -> Snapshot:
        """The board a carried sale ware's rank is read on: ``snapshot`` with the stack itself.

        The relief probes a carried ware on the pack without it (so the stack cannot reserve
        itself), and its probe row (slot ``home-surplus``) is not ranked (item_fate ``_ranks``): the
        piece read unranked, so kept (item_fate ``gear_tier``), and no parked deposit was ever a
        sale ware.  Read for the parked deposits the relief sells (``_home_full_parked_sale_key``)
        only: the other carried gear keeps its order.  n1-a life-546 2026-12-09: the parked Ring
        of Resist Poison (rank 6 of its slot, fate room-sale) read KEEP on the relief's probe
        (tests/test_n1a_546_pack_full_churn_1209_recorded.py)."""
        if any(stack is item for stack in snapshot.inventory):
            return snapshot
        return replace(snapshot, inventory=(*snapshot.inventory, item))

    def _home_full_buyer(self, item: InventoryItem) -> int | None:
        """The store that pays for the relief's ware, or None when no store buys it.

        The one answer the relief's sale and its destroy share (owner 2026-11-22 「売れる品は
        売り、壊すのは売れない品だけ」): the ware's kind store first (``_home_disposal_store``),
        then each store that buys the kind (``_store_accepts_sale``: a positive sale value), the
        Black Market last -- it buys every kind (store/service-checker.cpp), the outlet left
        when the stores of the kind are full this visit; never a store that refused a sale this
        visit (``_store_sale_refused``), never a ware remembered unsellable
        (``_unsellable_items``), an empty bottle or a kind of base value 0.
        """
        signature = self._item_signature(item)
        if item.is_empty_bottle or signature in self._unsellable_items:
            return None
        base = item_base_cost(item, self._baseitem_costs)
        if base is not None and base <= 0:
            return None
        return next((store for store in (self._home_disposal_store(signature), STORE_WEAPON,
                                         STORE_ARMOURY, STORE_MAGIC, STORE_GENERAL,
                                         STORE_TEMPLE, STORE_ALCHEMIST, STORE_BLACK)
                     if store != STORE_HOME
                     and self._store_accepts_sale(store, item)
                     and store not in self._store_sale_refused), None)

    def _home_full_relief_leaves_recall_short(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem,
    ) -> bool:
        """Keep the standing Recall target through a Home-full disposal.

        Issue #68: fundraising (mine/scavenge) suspends the Recall retention
        target for its own trip only; the expedition after it needs the
        standing target again (live 2026-10-18 14:09 sold carried 7 + Home 3,
        then waited at 0/10 for a restock).  The disposal removes this stack
        and the carried units of its sale identity (a withdrawn Home stack
        merges into them and the sale takes the whole stack), so count what
        stays on the pack and on the Home shelves.
        """
        if not item.is_recall_scroll:
            return False
        identity = self._sale_item_identity(item)
        left = sum(carried.count for carried in snapshot.inventory
                   if carried.is_recall_scroll and carried is not item
                   and self._sale_item_identity(carried) != identity)
        left += sum(stock.count for stock in self._home_knowledge_items
                    if stock.is_recall_scroll and stock is not item)
        # A kept Rod of Recall is the departure's read (_recall_supply_units).
        left += int(any(each.is_recall_rod and each.count > 0
                        for each in (*snapshot.inventory, *self._home_knowledge_items)))
        depth = self._planned_depth()
        standing = max(self._supply_ledger(snapshot, depth)["recall"].required_departure,
                       self._recall_target(depth))
        return left < standing

    def _home_full_deposit_sold_for_room(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """A parked deposit the full-Home relief may sell from a full pack: its pack fate sells it
        (item_fate ``SELL``, or ``ROOM_SALE``: "sold when the Home needs room", owner 2026-11-19
        「安い順に売ってよい」 -- a full Home needs room).

        With the Home and the pack both full nothing else frees a slot: the deposit cannot go in,
        the cap tidy cannot take a ware out (home_cap ``begin`` needs a free slot), and the relief
        kept its own deposits out of the sale, so it closed and parked them again
        (``_defer_home_full_deposit``), whose retry reservation then refused their sale anywhere.
        n1-a life-546 2026-12-09 09:50-12:31 (build bot-32934685b): the pack held 23 of 23 stacks
        with a parked batch of a Ring of Resist Poison, a Ring of Damage (+5), an Amulet of
        Intelligence (+1) and a crown {+賢魅r閃} (fate room-sale), the Home 240 of 240; every
        visit ended home:full-deposit-deferred-no-legal-relief and departed full
        (tests/test_n1a_546_pack_full_churn_1209_recorded.py).  A deposit the fate keeps at Home
        (``HOME``: an artifact, the top ranks, a supply) stays out of the sale as before.
        """
        return item_fate.fate(self, snapshot, item, item_fate.PACK) in {
            item_fate.SELL, item_fate.ROOM_SALE}

    def _home_full_equipment_reserved(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        # The ordinary Home equipment guard retains every torch. An observed
        # exhausted torch cannot supply light or throwing fuel; retain only
        # real transaction/purchase ownership in that case.
        if item.is_torch and item.known and item.fuel <= 0:
            return (self._equipment_transaction_owns_item(item)
                    or self._item_signature(item) in self._town_visit_purchases)
        return self._equipment_disposal_reserved(snapshot, item)

    def _home_full_merge_reserved(
        self, snapshot: Snapshot, item: InventoryItem, *, destroy: bool,
    ) -> bool:
        """A matching pack stack is a barrier only when it needs protection.

        Two stacks inscribed differently never merge (item-entity.cpp
        ``is_similar_part``; combine_pack asks the same): n1-a life-530
        2026-11-18 03:06, the full Home's surplus {@1} bolts were barred by
        the carried {@0} bolts they cannot join.  Nor do two stacks whose total passes 99
        (item-entity.cpp:996-998 is_similar: total <= max_num, max_stack_size 99), read for a
        supply row past its kind's Home keep (home_supply_cap ``past_keep``, supervisor
        2026-12-07): n1-a life-546 2026-12-07, every Home row of 99 Potions of Speed was barred by
        the carried 10 {@2}, so no relief could sell one of the 1,832.
        """
        supply_row = home_supply_cap.past_keep(self, snapshot, item)
        for carried in snapshot.inventory:
            if self._sale_item_identity(carried) != self._sale_item_identity(item):
                continue
            if carried.inscription and item.inscription and carried.inscription != item.inscription:
                continue
            if supply_row and carried.count + item.count > 99:
                continue
            sig = self._item_signature(carried)
            relief = relief_of(self)
            skipped = relief.skipped if relief is not None else {}
            deposits = relief.deposits if relief is not None else ()
            if (item_fate.held(self, snapshot, carried, "home-visit",
                               "destroy" if destroy else "home-full-sale")
                    or sig in skipped
                    or sig in {entry[0] for entry in deposits}
                    or (destroy and carried.is_artifact)
                    or item_fate.stock_reserved(self, snapshot, snapshot, carried)
                    or not item_fate.gear_surplus(self, snapshot, carried)):
                return True
        return False

    def _home_full_equipment_surplus(
        self, snapshot: Snapshot, item: InventoryItem,
    ) -> bool:
        return item_fate.gear_surplus(self, snapshot, item)

    def _home_full_discard_candidate(
        self, snapshot: Snapshot, item: InventoryItem | StoreItem,
        *, identify: bool = False,
    ) -> InventoryItem | None:
        """Apply retention before reclaiming a shelf slot by destruction."""
        recall_short = self._home_full_relief_leaves_recall_short(snapshot, item)
        if not isinstance(item, InventoryItem):
            item = self._inventory_item_from_store_item(item)
        item = replace(item, slot="home-surplus")
        signature = self._item_signature(item)
        probe = replace(snapshot, inventory=(*snapshot.inventory, item))
        if (item_fate.held(self, snapshot, item, "home-visit", "destroy", known=False)
                or item.is_artifact
                or self._is_high_value_book(item)
                or signature in self._undestroyable_sigs
                or item_fate.stock_reserved(self, snapshot, probe, item)
                or same_memory(signature, self._home_pending_item)
                or signature in self._home_pending_batch
                or self._home_full_merge_reserved(snapshot, item, destroy=True)
                or recall_short):
            return None
        needs_id = item_fate.awaits_identification(self, snapshot, item)
        if needs_id:
            return item if identify else None
        if identify:
            return None
        # Junk needs no equipment dominance proof (cursed gear is never a
        # loadout candidate); the retention and ownership gates above apply.
        if (self._junk_class(probe, item) is None
                and not self._home_full_equipment_surplus(probe, item)):
            return None
        # Equipment surplus already has a full-catalogue proof (or is junk /
        # unused ammunition). A pack-only comparison would discard that proof
        # when its better counterpart remains on a Home shelf after the take.
        if (not item.is_equipment
                and not item_fate.empty_identify_staff(item)
                and self._destroy_would_discard_superior_item(probe, item)):
            return None
        return item

    def _home_cap_identify_first(self, snapshot: Snapshot, stock, probes) -> list:
        """The unidentified Home stacks the cap tidy identifies before it sells (owner 2026-11-19
        「12件を超えたら先に鑑定」): past ``home_cap.IDENTIFY_FIRST`` unidentified stacks on the
        shelf, those a carried means identifies now, as the relief's identify list holds them."""
        if sum(1 for item in self._home_knowledge_items
               if not item.known or not getattr(item, "aware", True)) <= home_cap.IDENTIFY_FIRST:
            return []
        return [(candidate, item) for item in stock
                if (candidate := self._home_full_discard_candidate(
                    probes[id(item)], item, identify=True))
                and item_fate.can_identify_now(self, snapshot, candidate)]

    def _home_full_discard_rank(self, snapshot: Snapshot, item: InventoryItem) -> tuple:
        # At this seam no eligible stock is sellable. A kind no shop buys,
        # or an observed refused sale, has zero realizable store buy value.
        stores = (STORE_WEAPON, STORE_ARMOURY, STORE_MAGIC, STORE_GENERAL,
                  STORE_TEMPLE, STORE_ALCHEMIST)
        value = (known_sale_value(item, item_base_cost(item, self._baseitem_costs)) or 0
                 if not item.is_empty_bottle
                 and any(self._store_accepts_sale(store, item)
                         and store not in self._store_sale_refused for store in stores)
                 and self._item_signature(item) not in self._unsellable_items else 0)
        # The recorded pickup editor's unconditional destruction rules include
        # bones/corpses, junk, statues and worthless items. Keep those kinds
        # ahead of other surplus, along with the bot's existing junk predicate.
        junk = self._junk_class(snapshot, item)
        autodestroy = (
            item.tval == 9
            or junk is not None
            or (not item.is_equipment
                and item_base_cost(item, self._baseitem_costs) is not None
                and item_base_cost(item, self._baseitem_costs) <= 0)
            or self._is_disposable_item(item, food_type=snapshot.player.food_type))
        # Remains (#70) go first among equally worthless junk.
        return (not autodestroy,
                max(0, value), junk != "remains", self._item_signature(item))

    @claims(ClaimOwner.IDENTIFICATION)
    def _home_full_identify_carried_key(self, snapshot: Snapshot, target: InventoryItem) -> str | None:
        key = self._carried_identify_command(snapshot, target, full=target.known)
        if key is not None:
            self.last_reason = "identify:full" if target.known else "identify:normal"
            self._offer_execution(
                key, producer="identification", work_id=f"home-full-identify:{target.slot}",
                next_step="inventory.identify.send", arguments=(self._item_signature(target),),
                expected_effect="item-identified", continuation="inventory.identify.observe",
                budget_ref="home-errand-existing-budget")
        return key

    def _observe_home_full_identification(self, snapshot: Snapshot) -> None:
        """Settle the ID owner from item evidence before declaration dispatch."""
        relief = relief_of(self)
        identifying = relief.identifying if relief is not None else None
        if identifying is None or relief.sale is None or snapshot.store is not None:
            return
        tval, quantity, previous, known, fully_known = identifying
        signature, store_type, before_count = relief.sale
        target = next((item for item in snapshot.inventory
                       if self._item_signature(item) == signature), None)
        if target is None:
            before_known = relief.identification_counts
            candidates = [item for item in snapshot.inventory
                          if item.tval == tval and item.count == quantity
                          and self._item_signature(item) not in previous
                          and item.known
                          # A used source can change its display name too.
                          # Only growth of the requested knowledge tier can
                          # bind a renamed target. Legacy watches lacking
                          # these before facts fail closed to a visible skip.
                          and before_known is not None
                          and sum(carried.count for carried in snapshot.inventory
                                  if (carried.tval, carried.sval) == (item.tval, item.sval)
                                  and (carried.fully_known if known else carried.known))
                          > before_known.get((item.tval, item.sval), 0)]
            if len(candidates) != 1:
                if not any(item.tval == tval for item in snapshot.inventory):
                    # Identify can run the game's auto-destroy rules before the
                    # next board. Absence of the entire physical item class
                    # proves removal even though no renamed item survived.
                    self._complete_claim_goal(
                        "home-full-identification-item-removed", owners=("identification",),
                        kinds=("Observe",), sources=("store-operation",))
                    relief.reset("identifying", "identification_counts")
                    relief.withdrawn = True
                    relief.mode = "destroy"
                else:
                    self._release_claim_goal(
                        "home-full-identification-unresolved", owners=("identification",),
                        kinds=("Observe",), sources=("store-operation",))
                return
            target = candidates[0]
            before_count = 0
        if ((target.known and not known)
                or (target.fully_known and not fully_known)):
            self._complete_claim_goal(
                "home-full-identification-observed", owners=("identification",),
                kinds=("Observe",), sources=("store-operation",))
            relief.sale = (self._item_signature(target), store_type, before_count)
            relief.reset("identifying", "identification_counts")
        else:
            self._release_claim_goal(
                "home-full-identification-unresolved", owners=("identification",),
                kinds=("Observe",), sources=("store-operation",))

    def _end_home_sweep_identification(self) -> None:
        """End the sweep's relief over the ware it took and identified.

        Owner 2026-11-15 「鑑定の手段で調べる」: the identified potion or
        scroll stays carried as ordinary stock for the existing keep, sale,
        destroy and deposit rules; the sweep's count of the stay already holds
        this take, so a later Home page may take the next unaware ware.
        """
        relief = relief_of(self)
        signature = relief.sale[0] if relief.sale is not None else None
        self._release_claim_goal(
            "sweep-ware-identified", owners=("identification",), kinds=("Observe",),
            sources=("store-operation",))
        self._home_errand.finish()
        # The take changed shelf addresses (as _home_full_skip_key).
        self._invalidate_home_observation()
        if signature is not None and same_memory(self._home_pending_item, signature):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
        self._home_full_relief = None
        return None

    @claims(ClaimOwner.HOME_VISIT)
    def _home_full_skip_key(self, reason: str) -> str:
        """Retain an unresolved/protected take and select other stock next."""
        relief = relief_of(self)
        signature = relief.sale[0]
        relief.skipped[signature] = reason
        if not relief.pack_only and relief.stock_count is not None:
            relief.skipped_home_counts[signature] = relief.stock_count
        pack_only = relief.pack_only
        relief.end_sale(*SKIP_FIELDS)
        self._release_claim_goal(
            reason, owners=("identification",), kinds=("Observe",),
            sources=("store-operation",))
        self._home_errand.finish()
        if not pack_only:
            # A retained withdrawal still changed shelf addresses. Its old
            # unknown signature may differ from the identified pack item.
            self._invalidate_home_observation()
        if same_memory(self._home_pending_item, signature):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
        self.last_reason = f"home:full-skip:{reason}"
        if relief.sweep:
            self._end_home_junk_sweep(keep_batch=True)
        self._offer_execution(
            WAIT_KEY, producer="home-visit", work_id="home-full-relief",
            next_step="home.full-relief.select", arguments=(signature, reason),
            expected_effect="other-surplus-selected", continuation="home.full-relief.resume",
            budget_ref="home-visit-existing-budget")
        return WAIT_KEY

    def _home_full_record_identify_cap_skip(self, snapshot: Snapshot, item, count: int) -> None:
        """Remember a charged Identify relief rejection without emitting WAIT."""
        relief = relief_of(self)
        if relief is None:
            return
        signature = self._item_signature(item)
        relief.skipped[signature] = "identify-cap-reserved"
        relief.skipped_home_counts[signature] = (
            relief.stock_count if relief.stock_count is not None else item.count)
        relief.identify_cap_skip_fingerprint[signature] = (
            sum(staff.count for staff in self._carried_identify_staves(snapshot)),
            bool(self._identify_staff_ready(snapshot)),
            count,
        )

    def _home_full_relief_yields_to_store_operation(self, snapshot: Snapshot) -> bool:
        """Yield relief dispatch to a live entry's lawful page operation."""
        store = snapshot.store
        ledger = getattr(self, "_in_store_entry_ledger", None)
        visit = getattr(self, "_store_visit", None)
        if (store is None or store.store_type == STORE_HOME
                or not self._store_page_can_request_knowledge(snapshot)
                or ledger is None or visit is None
                or ledger.get("store") != store.store_type
                or ledger.get("opened_sequence") != visit.opened_sequence
                or visit.store_type != store.store_type
                or visit.phase == StoreVisitPhase.CLOSED
                or ledger.get("ended")
                or store.page_top != 0
                or getattr(self, "_in_store_screen_verified", None) is not True
                or getattr(self, "_in_store_breaker", None) is not None
                or getattr(self, "_store_leave_inflight", None) is not None):
            return False
        pending = ledger.get("pending")
        if pending is not None:
            # Retain ownership through the ordinary effect confirmation path.
            return pending.get("kind") in {"buy", "sell", "inscribe"}
        if visit.operation_posted or self._store_buy_inflight is not None:
            return False
        return bool(self._departure_blocking_page_operation(snapshot))

    def _home_full_relief_yields_to_page_purchase(self, snapshot: Snapshot) -> bool:
        """A store page's departure-blocking purchase comes before the relief's next take.

        The relief (the cap tidy, the full-Home relief, its retry) leaves a store page to fetch
        its next ware from Home.  On a page that sells a departure minimum the visit still lacks
        (``_departure_blocking_page_operation``), that leave took the page away before its buy,
        and the store then counted as tried: n1-a life-535 2026-11-23 13:12:30-41 (Lv48), the
        Alchemist's re-entry for 2 Teleportation scrolls (27 on the shelf at 56 gold, 41,580
        gold carried) was left by the cap tidy's first take (home:cap-tidy-withdraw), and the
        visit stopped as town:blocked:survival:teleport_ready.  The relief resumes on the next
        board once the page's purchase is made (or the entry leaves without it).  A ware the
        relief has already taken out keeps its own sale (it is not yielded).

        A supply the finale's hold waits for (policy_shop ``_angband_finale_shelf_purchase``) is
        such a minimum: without it Angband's departure is a stop.  n1-a life-550 2026-12-29
        12:51 (simulated on from the stop): the Alchemist's page, left for the tidy's take
        between the Recall and the last Teleportation scroll, counted as tried."""
        store = snapshot.store
        relief = relief_of(self)
        if (store is None or store.store_type == STORE_HOME
                or (relief is not None and (relief.withdrawn or relief.pack_only
                                            or relief.carried))):
            return False
        operation = self._departure_blocking_page_operation(snapshot)
        if operation is not None and operation.get("op") == "buy":
            return True
        return self._angband_finale_shelf_purchase(snapshot, store.items) is not None

    def _home_full_relief_take_filed(self) -> bool:
        """The relief's filed Home take of its chosen sale/destroy ware.

        That take is disposal, not an acquisition: the pack headroom pass
        (``town_pack_headroom.acquisition_waits``) holds unstarted purchases
        and Home takes behind its own sales, but the relief already left Home
        for this take and the entrance's atomic take is its only way to it.
        Held there, the route walked straight back into Home, where the
        relief left again: n1-a life-492 2026-11-07 12:59:21-24, the sweep's
        flail take while the pass wanted to sell the spare Identify staves,
        home:junk-sweep-withdraw -> shop:approach '9' '1' x4 ->
        owner-retired-burst.
        """
        relief = relief_of(self)
        request = self._home_errand.request
        return bool(relief is not None and relief.sale is not None
                    and not relief.withdrawn
                    and self._home_errand.active and request is not None
                    and request.purpose in {"full-home-sale", "full-home-discard"}
                    and request.signature == relief.sale[0])

    def _home_full_relief_holds_carried(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """A carried stack the full-Home relief took out (or chose from the pack) to dispose of.

        The ware is the relief's until its sale, destroy or skip ends it (``end_sale``): the
        current ware once its take is observed (the carried count past the count before the
        take) or chosen from the pack, and the cap tidy's batch taken out on this trip.  The
        equipment transaction preserves it (policy_equipment ``_prepare_equipment_optimization``),
        as it preserves the identification flow's pieces: shelving it again is not the
        transaction's work (owner 2026-11-04 「使わない装備を持ったまま出発しない・自宅に仕舞う」
        is about gear the character keeps, not a ware Home's relief is getting rid of).

        n1-a life-532 2026-11-22 14:09:33-43 (Lv20 warrior): the sweep took the plain
        ローブ [2,+5] out of the full Home to destroy it; the board after the take saw it as a
        new pack piece outside the visit's target, the transaction planned its deposit and
        owned it, the relief's destroy found it reserved (``identified-item-protected``) and
        the transaction put it back: nine take/deposit trips until the stage deadline.  The
        broadsword the sweep destroyed just before escaped only because the transaction
        preserved it as an inferior weapon.
        """
        relief = relief_of(self)
        if relief is None or not item.is_equipment:
            return False
        identity = self._sale_item_identity(item)
        if any(self._sale_signature_identity(entry[0]) == identity for entry in relief.carried):
            return True
        sale = relief.sale
        if sale is None or self._sale_signature_identity(sale[0]) != identity:
            return False
        if relief.withdrawn or relief.pack_only:
            return True
        carried = sum(stack.count for stack in snapshot.inventory
                      if self._sale_item_identity(stack) == identity)
        return carried > sale[2]

    def _home_full_leave_key(self, reason: str) -> str:
        self.last_reason = reason
        self._offer_execution(LEAVE_STORE_KEY, producer="home-visit",
            work_id="home-full-relief", next_step="store.leave.send",
            expected_effect="outside-store", continuation="home.full-relief.resume",
            budget_ref="home-visit-existing-budget")
        return LEAVE_STORE_KEY

    @claims(ClaimOwner.HOME_VISIT)
    def _home_full_relief_key(self, snapshot: Snapshot) -> str | None:
        """The full-Home relief's next key: its stages in order, each one function.

        Maintainability review 2026-11-23 (a)-9 split the one 878-line function by stage without
        changing a key or a reason: the blocked deposits' retry (``_home_full_retry_key``), the
        relief's start (``_home_full_relief_begins``) and its waits (``_home_full_relief_waits``),
        the current ware (``_home_full_current_ware_key``: taken, put back, removed, its take filed
        again, its take failed), the cap tidy's batch (``_home_cap_tidy_batch_key``), the choice of
        the next ware (``_home_full_relief_choose_key``) and the walk to its store or to Home
        (``_home_full_relief_route_key``).  A stage that decides no key answers
        ``_ReliefStep.GO_ON`` and the next stage runs.
        """
        if not snapshot.in_town:
            return None
        # Physical restoration remains the admitted owner's work. Resume this
        # errand only after it releases the character; do not freeze restoration.
        if self._equipment_transaction_owned_items:
            return None
        if self._home_full_relief_yields_to_page_purchase(snapshot):
            return None
        retry = getattr(self, "_home_full_retry_deposits", None)
        if retry is not None:
            return self._home_full_retry_key(snapshot, retry)
        if not self._home_full_relief_begins(snapshot):
            return None
        relief = relief_of(self)
        if (relief is not None and relief.cap and not relief.carried and not relief.withdrawn
                and home_cap.equipment_work_open(self)):
            # The tidy began on a board before the visit's equipment target was read: it yields
            # before its first take and may begin again once the equipment work is done
            # (home_cap ``yield_to_equipment``).
            home_cap.yield_to_equipment(self)
            return None
        # The relief's own wait for an identification source is the take of the Home's own
        # *Identify* when the Home holds it (home_identify_backlog, n1-a life-550 2026-12-22).
        if (take_key := home_identify_backlog.relief_take_key(self, snapshot, relief)) is not None:
            return take_key
        if self._home_full_relief_waits(snapshot, relief):
            return None
        sale = relief.sale
        if sale is not None:
            step = self._home_full_current_ware_key(snapshot, relief, sale)
            if step is _ReliefStep.WARE_DONE:
                sale = None
            elif step is not _ReliefStep.GO_ON:
                return step
        if self._home_full_relief_yields_to_store_operation(snapshot):
            return None
        if sale is None and (relief.cap or relief.sweep):
            step = self._home_cap_tidy_batch_key(snapshot, relief)
            if step is not _ReliefStep.GO_ON:
                return step
        if sale is None:
            step = self._home_full_relief_choose_key(snapshot, relief)
            if step is not _ReliefStep.GO_ON:
                return step
            sale = relief.sale
        return self._home_full_relief_route_key(snapshot, relief, sale)

    def _home_full_retry_key(self, snapshot: Snapshot, retry: tuple) -> str | None:
        """The blocked deposit batch an ended relief made room for (``_home_full_retry_deposits``)."""
        if self._town_store_blocked_under_applicable_bound(
                STORE_HOME, need="weight-overload" if self._inventory_overweight(snapshot) else "deposit"):
            # A no-legal-relief result defers this batch until a later
            # town visit. Keep it carried while the current plan continues.
            return None
        if self._home_is_full(snapshot):
            self._home_full_retry_deposits = None
            self._begin_home_full_relief(snapshot, retry)
            return self._home_full_relief_key(snapshot)
        holder = standing_claim(self)
        if (not self._home_knowledge_current
                and not (self._equipment_transaction_session is not None
                         and holder is not None and holder.is_open
                         and holder.owner.value == "equipment-txn"
                         and holder.goal.source == "transaction")):
            return self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
        if self._equipment_transaction_session is not None:
            # Space relief owns surplus stock, not this session's item
            # effects. Return the relieved deposit to its original owner;
            # keep any unrelated Home batch entries for after the session.
            reserved = {self._item_signature(item) for item in snapshot.inventory
                        if self._equipment_transaction_reclaims_retry(item)}
            self._home_full_retry_deposits = tuple(
                entry for entry in retry if entry[0] not in reserved) or None
            return self._town_producer_entry(
                "_equipment_transaction_home_key" if snapshot.store is not None
                and snapshot.store.store_type == STORE_HOME
                else "_equipment_transaction_town_key",
                lambda: (self._equipment_transaction_home_key(snapshot)
                         if snapshot.store is not None
                         and snapshot.store.store_type == STORE_HOME
                         else self._equipment_transaction_town_key(snapshot)),
                family="equipment-txn")
        if self._find_home_deposit(snapshot) is None:
            self._home_full_retry_deposits = None
            return None
        if snapshot.store is not None:
            if snapshot.store.store_type == STORE_HOME:
                return self._open_home_deposit_key(snapshot)
            return self._home_full_leave_key("home:full-space-ready")
        if self._town_store_blocked_under_applicable_bound(
                STORE_HOME, need="weight-overload" if self._inventory_overweight(snapshot) else "deposit"):
            # This visit already recorded Home as unavailable (e.g. a
            # refused deposit into a full Home). The retry cannot reach
            # it either: drop it and keep the items for the next visit
            # instead of holding the town plan on an unreachable Home.
            self._home_full_retry_deposits = None
            return None
        self._rearm_town_store_for_new_work(STORE_HOME)
        if not self._ensure_home_visit_request(snapshot):
            return None
        step = self._shopping_approach_step(snapshot, STORE_HOME, requester="home-visit")
        if step is None:
            # The retry is the relief's optional last step. An unreachable
            # Home (whatever the cause) must not hold the town plan:
            # keep the items for the next visit (2026-10-07 13:02).
            self._home_full_retry_deposits = None
            return None
        return self._shopping_approach_key(snapshot, step, "shop:travel")

    def _home_full_relief_begins(self, snapshot: Snapshot) -> bool:
        """Begin a relief a full Home (or the Home cap) calls for; False: none runs now.

        The weight release (``_release_home_full_relief_for_weight``) may take the relief at once.
        """
        if relief_of(self) is None and self._home_is_full(snapshot):
            first = self._find_home_deposit(snapshot)
            if first is not None:
                # Only the deposits that take a new entry need room: one that joins a Home
                # stack is accepted by a full Home (home_cap.deposit_needs_entry).
                entries = tuple((self._item_signature(item), item.count, count)
                                for item, count in self._home_deposit_batch(snapshot, first)
                                if home_cap.deposit_needs_entry(self, snapshot, item, count))
            elif self._inventory_overweight(snapshot):
                # Refused deposits can disappear from the ordinary finder.
                # Their names are failed-transfer evidence, not a prohibition
                # on relief for the still-mandatory weight need.
                entries = tuple((self._item_signature(item), item.count, count)
                    for item in snapshot.inventory
                    if item.weight > 0 and (count := self._retention_surplus(snapshot, item)) > 0)
            else:
                entries = ()
            if (entries and not self._inventory_overweight(snapshot)
                    and home_cap.begin_for_full_home(self, snapshot, len(entries))):
                pass  # The cap tidy makes the head-room; the deposits follow it.
            elif entries or self._inventory_overweight(snapshot):
                self._begin_home_full_relief(snapshot, entries)
        if relief_of(self) is None:
            # Owner 2026-11-19 「200件（空き40）」: a Home past its cap is tidied first.
            self._begin_home_cap_tidy(snapshot)
        if self._release_home_full_relief_for_weight(
                snapshot, self._weight_relief_selection(snapshot)
                if relief_of(self) is not None
                and self._inventory_overweight(snapshot) else None):
            return False
        return relief_of(self) is not None

    def _home_full_relief_waits(self, snapshot: Snapshot, relief: HomeFullRelief) -> bool:
        """The relief waits: for an identification source, or for its own town."""
        if relief.awaiting_identification_source:
            if not self._home_full_has_normal_identification_source(snapshot):
                # Keep identify-first stock and the blocked deposit pending,
                # while town procurement tries its existing source owners.
                return True
            relief.reset("awaiting_identification_source")
        if self._town_blocked_reason in {
                "home-full-surplus-store-unreachable", "home-full-no-sellable-surplus",
                "home-full-surplus-now-reserved"}:
            # These diagnostics are results of this selector/route, not input
            # restrictions on it. Re-evaluate current stock and map evidence.
            # No code names them since 2026-12-01 (the route's None closes the
            # relief); a policy restored from an older halt can still hold one.
            self._town_blocked_reason = None
        if relief.town != self._effective_town_id(snapshot):
            # A trip to another town (the tower's recharge, the smith) comes
            # first and the relief waits for its own town: its sale and its
            # shop are that town's.  Blocking here held the trip until the
            # burst (n1-a life-487 20:04, n1-c life-145 23:18).
            return True
        return False

    def _home_full_current_ware_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale: tuple,
    ) -> str | None | _ReliefStep:
        """The ware the relief handles now (``relief.sale``), by what the board shows of it.

        Taken (the carried count past the count before the take), put back on the Home page,
        removed (sold or destroyed), its take filed again on the Home page, or its take failed.
        ``WARE_DONE``: the removal ended the ware and the relief chooses its next one;
        ``GO_ON``: the ware's walk goes on (``_home_full_relief_route_key``).
        """
        signature, store_type, before_count = sale
        sale_identity = self._sale_signature_identity(signature)
        target = item_fate.relief_ware(self, snapshot)
        count = sum(item.count for item in snapshot.inventory
                    if self._sale_item_identity(item) == sale_identity)
        identifying = relief.identifying
        if identifying is not None:
            # Only a normal outside board settles a posted ID. Never send
            # it again or reinterpret disappearance as a renamed target.
            if snapshot.store is not None:
                return self._home_full_leave_key("home:full-leave-for-identification-effect")
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("identification-effect-unresolved"))
        if count > before_count:
            return self._home_full_taken_ware_key(
                snapshot, relief, sale, sale_identity, target, count)
        if (relief.withdrawn and relief.mode == "sale"
                and snapshot.store is not None
                and snapshot.store.store_type == STORE_HOME):
            # The taken ware left the pack on the Home page: only a deposit
            # removes it there, never its sale.  Another owner shelved it
            # again (n1-a life-492 2026-11-07 12:33:11: the equipment
            # transaction put the taken (トランプ)首切りソード back), so this
            # entry ends retained, without counting a freed slot, and the
            # shelf ware is not taken out again this relief.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("surplus-put-back"))
        if relief.withdrawn:
            return self._home_full_removed_ware_key(snapshot, relief, signature)
        if (snapshot.store is not None
                and snapshot.store.store_type == STORE_HOME
                and not relief.withdrawn
                and self._home_errand.state.value not in {"failed", "stopped"}):
            return self._home_full_refile_take_key(
                snapshot, relief, signature, store_type, before_count, sale_identity)
        if self._home_errand.state.value in {"failed", "stopped"}:
            # A failed/stopped take is an observed address miss, not a
            # reason to hold the whole full-Home relief loop.  Retain this
            # candidate with a visible reason and refresh the catalogue
            # before choosing another shelf item.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("surplus-withdraw-failed"))
        return _ReliefStep.GO_ON

    def _home_full_taken_ware_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale: tuple, sale_identity: Any,
        target: InventoryItem, count: int,
    ) -> str | None | _ReliefStep:
        """The ware's take is observed: batch it (cap tidy), destroy or identify it, or sell it."""
        signature, store_type, before_count = sale
        relief.withdrawn = True
        if (relief.taken[0] if relief.taken is not None else None) != signature:
            relief.taken = (signature, count - before_count)
        if same_memory(self._home_pending_item, signature):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
        if ((relief.cap or relief.sweep) and relief.mode == "sale" and not relief.pack_only
                and snapshot.store is None):
            # Owner 2026-11-19 「一気に片づける」: the taken ware waits in the pack
            # while the next one is taken; the batch is sold in one trip.  The take
            # that fills the pack (its reserve or its weight) joins the batch too and
            # ends it: the selection then sells the whole batch (home_cap.drain).
            # Sold alone, it left the batch carried and each later trip moved one
            # light ware (n1-c life-217 2026-11-19 16:15, six weapons held the pack
            # at 164.6 of 165.0 lb).
            # The junk sweep's sale wares batch the same way: one at a time, with a Home
            # census after each sale, n1-b life-443 2026-12-09 20:20-20:43 sold 22 wares in
            # 22 round trips (``_count_home_sweep_ware``).
            home_cap.take_done(self, relief, signature, store_type)
            self.last_reason = ("home:junk-sweep-batch-take" if relief.sweep
                                else "home:cap-tidy-batch-take")
            return self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot))
        if relief.mode in {"destroy", "identify"}:
            return self._home_full_dispose_taken_key(
                snapshot, relief, sale, sale_identity, target, count)
        return self._home_full_sell_taken_key(snapshot, relief, sale, sale_identity, target)

    def _home_full_dispose_taken_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale: tuple, sale_identity: Any,
        target: InventoryItem, count: int,
    ) -> str | None:
        """Identify the taken ware (identify mode, or not known yet), then destroy it unless sold."""
        signature, _store_type, before_count = sale
        if snapshot.store is not None:
            return self._home_full_leave_key("home:full-leave-with-surplus")
        if item_fate.awaits_identification(self, snapshot, target):
            return self._home_full_identify_taken_key(snapshot, relief, target)
        if relief.mode == "identify":
            if relief.sweep:
                # The sweep's unaware potion or scroll is now known:
                # the existing rules keep, sell or destroy it as any
                # carried stock (owner 2026-11-15); the sweep goes on.
                return self._end_home_sweep_identification()
            candidate = self._home_full_sale_candidate(
                replace(snapshot, inventory=tuple(
                    carried for carried in snapshot.inventory
                    if self._sale_item_identity(carried) != sale_identity)), target)
            if candidate is not None:
                relief.sale = (signature, candidate[1], before_count)
                relief.mode = "sale"
                return self._home_full_relief_key(snapshot)
            relief.mode = "destroy"
        return self._home_full_destroy_taken_key(
            snapshot, relief, signature, before_count, sale_identity, target, count)

    def _home_full_identify_taken_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, target: InventoryItem,
    ) -> str | None:
        """Identify the taken ware before its disposal (its known counts armed for the watch)."""
        # Identification retains its normal source, full-ID,
        # and verification rules; relief resumes from the
        # observed item, never a guessed identification result.
        key = self._town_producer_entry(
            "home-full-identification",
            lambda: self._home_full_identify_carried_key(snapshot, target),
            family="identification")
        if key is None:
            if (not target.known
                    and not self._identify_staff_ready(snapshot)):
                relief.awaiting_identification_source = True
                return None
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("identification-source-unavailable"))
        counts = {}
        for carried in snapshot.inventory:
            if carried.fully_known if target.known else carried.known:
                kind = (carried.tval, carried.sval)
                counts[kind] = counts.get(kind, 0) + carried.count
        # Only an actually posted ID may be awaited, as with the
        # destroy below: confirm_key_posted arms the watch.  A
        # second reader of the same board (the closing-equipment
        # weight transition) found the offered, unposted ID
        # "unresolved" and replaced it with a skip, for every
        # carried ware in turn, until the relief gave up (n1-b
        # life-411 2026-11-18 15:52, rows 22-30).
        relief.identify_pending = (key, (target.tval, target.count,
            frozenset(self._item_signature(item) for item in snapshot.inventory),
            target.known, target.fully_known), counts)
        return key

    def _home_full_destroy_taken_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, signature: str, before_count: int,
        sale_identity: Any, target: InventoryItem, count: int,
    ) -> str | None:
        """Destroy the taken ware: unless identification protects it or a store buys it."""
        probe = replace(snapshot, inventory=tuple(
            carried for carried in snapshot.inventory
            if self._sale_item_identity(carried) != sale_identity))
        if (self._home_full_discard_candidate(probe, target) is None
                or not self._carried_disposal_preserves_departure(snapshot, target, target.count)):
            # Identification can reveal an artifact or departure
            # candidate. Retain it and choose other shelf stock;
            # neither its take nor its identification is disposal.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("identified-item-protected"))
        buyer = None if relief.destroy_posted else self._home_full_buyer(target)
        if buyer is not None:
            # Owner 2026-11-22 「売れる品は売り、壊すのは売れない品だけ」: the ware the
            # tidy judged unneeded goes to the store that pays for it, by the relief's
            # own sale (the cap tidy's batch, the round trip of the surplus bolts);
            # only a ware no store buys is destroyed here.  n1-c life-217's finale
            # visit (2026-11-21): the cap tidy took the Gold Dragon Scale Mail
            # [40,+14] out to destroy it as plain gear the loadout outdoes.  A store
            # refusing the sale (store full, unsellable) falls back to the destroy
            # below once no store is left that buys it.
            relief.reset(*DESTROY_FIELDS)
            relief.sale = (signature, buyer, before_count)
            relief.mode = "sale"
            return self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot))
        posted = relief.destroy_posted
        if posted and count < (relief.destroy_before_count
                               if relief.destroy_before_count is not None
                               else count):
            # Several physical stacks can share the sale identity.
            # Consume this observed removal before sending another
            # destroy for the still-carried surplus, never wait for
            # all copies to vanish from one stack's command.
            self._complete_claim_goal(
                "home-full-destroy-stack-observed", owners=("home-visit",),
                kinds=("Observe",), sources=("effect",))
            posted = False
        key = WAIT_KEY if posted else self._destroy_item_key(target, snapshot, "home-visit", policy=self)
        if key is None:
            return None
        self.last_reason = ("home:full-destroy-await-effect" if posted
                            else f"home:junk-sweep:{relief.sweep_class}"
                            if relief.sweep
                            else "home:full-destroy-surplus")
        if not posted:
            relief.destroy_work_id = (
                f"home-full-destroy:{sale_identity}:{self._decision_sequence}")
        self._offer_execution(
            key, producer="home-visit", work_id=relief.destroy_work_id,
            next_step="home.full-destroy.observe" if posted else "inventory.destroy.send",
            arguments=(sale_identity, count), expected_effect="surplus-stack-removed",
            continuation="home.full-destroy.observe",
            budget_ref="home-visit-existing-budget")
        if posted:
            relief.reset("destroy_pending_key")
        else:
            # Only an actually posted destroy may be awaited: a
            # later rewrite (entrance step-off, exits) can replace
            # this key, and confirm_key_posted commits it.
            relief.destroy_pending_key = key
            relief.destroy_before_count = count
        return key

    def _home_full_sell_taken_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale: tuple, sale_identity: Any,
        target: InventoryItem,
    ) -> str | None | _ReliefStep:
        """Sell the taken ware at its store; ``GO_ON``: walk there (``_home_full_relief_route_key``)."""
        signature, store_type, before_count = sale
        if store_settlement.item_settled(self, store_settlement.SELL, sale_identity):
            # The shop's sale admission refused the ware itself (retained or held,
            # town_terminal ``_commit_store_sale``): no shop buys it this visit and the full
            # Home takes it not, so it stays carried and the relief goes on (never back into
            # the shop: n1-a life-546 2026-12-05 21:20, 85 entries until loop-detected).
            # The same end as a store's refusal of a protected ware below.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("sale-refused-item-protected"))
        if (signature in self._unsellable_items
                or store_type in self._store_sale_refused):
            probe = replace(snapshot, inventory=tuple(
                carried for carried in snapshot.inventory
                if self._sale_item_identity(carried) != sale_identity))
            other = (None if signature in self._unsellable_items
                     else self._home_full_sale_candidate(probe, target))
            if other is not None and other[1] not in self._store_sale_refused:
                # A full store (store/sell-order.cpp, 「店にはもう置く場所が
                # ありません」) refused it: another store that buys the ware takes
                # it, the Black Market last (it buys every kind, service-checker.cpp).
                relief.sale = (signature, other[1], before_count)
                self.last_reason = "home:full-sale-other-store"
                return self._town_producer_entry("_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot))
            if (self._home_full_discard_candidate(probe, target) is not None
                    # The cap tidy destroys only what its fate destroys: a
                    # ware no store takes is kept (owner 2026-11-19).
                    and (not relief.cap or item_fate.fate(
                        self, snapshot, target, item_fate.PACK) == item_fate.DESTROY)):
                relief.mode = "destroy"
                return self._town_producer_entry("_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot))
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("sale-refused-item-protected"))
        if not item_available(self, snapshot, target, "home-visit", "home-full-sale"):
            # Another owner holds the taken ware (n1-a life-492
            # 2026-11-07 12:33:10: the random-teleport inscription of
            # the taken (トランプ)首切りソード, then its equipment deposit).
            # The entry ends retained and skipped: re-selecting at
            # once took the next Trump weapon to the same fate.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("sale-item-held"))
        if (item_fate.awaits_identification(self, snapshot, target)
                or self._retention_reservation(snapshot, target) > 0
                ):
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("sale-item-now-reserved"))
        if snapshot.store is not None:
            if snapshot.store.store_type != store_type:
                return self._home_full_leave_key("home:full-leave-with-surplus")
            key = self._store_sale_entry_key(snapshot, target,
                "shop:sell-home-full-surplus",
                rejected_reason="shop:unsellable-home-full-surplus-sale-refused")
            if (key and key.startswith(("d", "{"))
                    and self._in_store_ops_active()
                    and self._store_visit is not None):
                return self._in_store_commit_operation(snapshot, key)
            return key
        return _ReliefStep.GO_ON

    def _home_full_removed_ware_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, signature: str,
    ) -> str | None | _ReliefStep:
        """The carried ware left the pack (sold or destroyed): count the freed slot, end the ware.

        ``WARE_DONE``: the relief goes on to its next ware.
        """
        if relief.mode == "destroy":
            self._complete_claim_goal(
                "home-full-destroy-observed", owners=("home-visit",),
                kinds=("Observe",), sources=("effect",))
            if relief.destroy_posted:
                self._offer_execution_done(
                    producer="home-visit",
                    work_id=relief.destroy_work_id,
                    evidence="surplus-stack-removal-observed",
                )
        # Stock space is earned by the take, but the next take/deposit
        # starts only after the sale's inventory effect is observed.
        pack_only = relief.consume("pack_only")
        if not pack_only:
            relief.remaining -= 1
        taken = relief.consume("taken")
        if (not pack_only and relief.mode == "sale"
                and taken is not None and taken[0] == signature
                and relief.stock_count is not None):
            # Off the Home page the departure reads as the sale.  The
            # next census tells a deposit from it: the shelf count
            # must stay below its count before the take.
            relief.settled_home_counts[signature] = max(
                0, relief.stock_count - taken[1])
        if relief.mode == "sale":
            # The observed sale ends its store attempts, as the
            # overweight-surplus sale's does (_observe_overweight_surplus_effect).
            # Left counting, the next stack of the same name was
            # refused unsent as a third failed attempt: n1-a life-530
            # 2026-11-18 03:53, the third round trip of 99 {@1} bolts
            # (rows 44, 71, 84) was held unsellable until
            # town:blocked:stage-deadline:sell.
            sale_progress.end(self, attempt=True)
        relief.end_sale(*SALE_DESTROY_FIELDS)
        self._home_errand.finish()
        self._invalidate_home_observation()
        if relief.cap:
            # The cap tidy frees no deposit: it ends at the cap, its batch sold.
            if relief.remaining <= 0 and not relief.carried:
                home_cap.end(self)
                self.last_reason = "home:cap-tidy-done"
            elif relief.carried:
                # The next carried ware's store, without a census between sales.
                return self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot))
        elif relief.sweep and relief.carried:
            # The sweep's next carried ware's store, without a census between sales.
            return self._town_producer_entry("_home_full_relief_key",
                lambda: self._home_full_relief_key(snapshot))
        elif relief.remaining <= 0 and relief.sweep:
            # The sweep freed no deposit: no retry batch, no release
            # of the visit bound.
            self._home_full_relief = None
        elif relief.remaining == 0:
            self._home_rejected_deposits.difference_update(
                entry[0] for entry in relief.deposits)
            self._home_deposit_abandoned = False
            self._home_capacity_observation = None
            self._home_full_refused = False
            self._home_full_retry_deposits = relief.deposits
            self._home_full_relief = None
            self._invalidate_home_observation()
            self._rearm_town_store_for_new_work(STORE_HOME,
                                               release_visit_bound=True)
        if snapshot.store is not None and snapshot.store.store_type != STORE_HOME:
            # The observed sale completes the store operation. Exit its
            # foreign visit before starting the next Home census.
            return self._town_producer_entry(
                "home-full-knowledge",
                lambda: self._home_full_knowledge_key(
                    snapshot, leave_foreign_store=True), family="home-scan")
        if relief_of(self) is None:
            return self._home_full_relief_key(snapshot)
        return _ReliefStep.WARE_DONE

    def _home_full_refile_take_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, signature: str, store_type: int,
        before_count: int, sale_identity: Any,
    ) -> str | None:
        """On the Home page with the ware's take pending: file the take again from what is seen."""
        # A pending relief take can outlive its errand (for example,
        # after recovery from a stopped unaddressed entry). Do not
        # leave Home and route back without changing that owner state.
        # Re-file only from current catalogue or page evidence; an
        # absent target is an observed candidate miss and uses the
        # same skip path as other unresolved relief items.
        request = self._home_errand.request
        if (self._home_errand.state.value == "done" and request is not None
                and request.purpose in {"full-home-sale", "full-home-discard"}
                and request.signature == signature):
            # The take was done, yet the ware is not carried: another
            # owner put it back on the shelf before the relief saw it
            # taken (the equipment transaction's deposit of the unworn
            # piece).  As when the relief sees the ware held
            # (sale-item-held below), the entry ends retained and
            # skipped; re-filing the take alternated it with the
            # deposit: n1-c life-214 2026-11-15 18:03, 麻痺知らずの指輪
            # {麻} taken and deposited for 67 rows until
            # town:blocked:stage-deadline:equipment.
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("sale-item-held"))
        observed = next((item for item in self._home_knowledge_items
            if self._home_knowledge_current
            and self._sale_item_identity(item) == sale_identity), None)
        if observed is None:
            observed = next((self._inventory_item_from_store_item(item)
                for item in snapshot.store.items
                if self._sale_item_identity(
                    self._inventory_item_from_store_item(item)
                ) == sale_identity), None)
        if observed is None:
            return self._town_producer_entry("_home_full_skip_key",
                lambda: self._home_full_skip_key("surplus-target-unobserved"))
        errand_was_active = self._home_errand.active
        if (self._home_errand.active
                and self._home_errand.request is not None
                and self._home_errand.request.signature != self._item_signature(observed)):
            # Let a different admitted Home errand finish first. The
            # pending relief remains intact and is retried in place.
            return None
        if (self._home_full_relief_take_blocks_identify(
                snapshot, observed, observed.count)):
            relief.stock_count = observed.count
            self._home_full_record_identify_cap_skip(
                snapshot, observed, observed.count)
            relief.identify_cap_skip_fingerprint[
                self._item_signature(observed)] = (
                    sum(staff.count for staff in
                        self._carried_identify_staves(snapshot)),
                    bool(self._identify_staff_ready(snapshot)),
                    observed.count,
                )
            relief.end_sale()
            self._home_errand.finish()
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
            getattr(self, "_home_pending_quantities", {}).pop(
                self._item_signature(observed), None)
            self._home_withdrawal_queued = False
            # The capacity rejection is durable for this carry/readiness
            # fingerprint. Resume the relief scan on the next decision;
            # do not recursively reenter this claims producer.
            return None
        if not self._home_errand.active:
            relief.sale = (self._item_signature(observed), store_type,
                              before_count)
            signature = relief.sale[0]
            if not self._file_home_errand(snapshot, HomeErrandRequest(
                    signature, observed.count, "home-catalog",
                    "full-home-sale" if relief.mode == "sale"
                    else "full-home-discard"),
                    knowledge_current=self._home_knowledge_current):
                return None
        self._home_pending_item = relief.sale[0]
        self._home_pending_quantity = observed.count
        return (self._home_full_leave_key(
            "home:junk-sweep-withdraw" if relief.sweep
            else "home:cap-tidy-withdraw" if relief.cap
            else "home:full-queue-surplus-withdraw")
            if errand_was_active else None)

    def _home_cap_tidy_batch_key(self, snapshot: Snapshot, relief: HomeFullRelief) -> str | None | _ReliefStep:
        """Between wares of the cap tidy or the junk sweep: sell the carried batch, or end at
        the cap (the sweep: its visit bound) or the pack bound."""
        if not relief.carried:
            # The batch is sold: the next one is taken from a fresh census.
            relief.draining = False
        grows = (self._home_sweep_batch_grows(snapshot, relief) if relief.sweep
                 else home_cap.batch_grows(self, snapshot, relief))
        if relief.carried and (relief.draining or not grows):
            # The batch is sold store by store before the next take.
            if home_cap.drain(self, snapshot, relief):
                self.last_reason = ("home:junk-sweep-batch-sell" if relief.sweep
                                    else "home:cap-tidy-sell-batch")
                return self._town_producer_entry("_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot))
        if relief.sweep:
            if not relief.carried and not grows:
                # The batch is sold and no other is taken on this relief: the next sweep
                # begins from a fresh census while the visit's bound and the pack admit it
                # (``_begin_home_junk_sweep``).
                self._home_full_relief = None
                self.last_reason = "home:junk-sweep-batch-done"
                return None
            return _ReliefStep.GO_ON
        if not relief.carried and not home_cap.batch_grows(self, snapshot, relief):
            # At the cap, or the pack keeps its reserve: the tidy ends this visit.
            home_cap.end(self)
            self.last_reason = ("home:cap-tidy-done" if relief.remaining <= 0
                                else "home:cap-tidy-pack-bound")
            return None
        return _ReliefStep.GO_ON

    def _home_full_relief_choose_key(self, snapshot: Snapshot, relief: HomeFullRelief) -> str | None | _ReliefStep:
        """Choose the relief's next ware from a current census and file its take.

        ``GO_ON``: the take is filed (``relief.sale``) and the walk to Home begins.
        """
        if not self._home_knowledge_current:
            return self._town_producer_entry(
                "home-full-knowledge", lambda: self._home_full_knowledge_key(snapshot),
                family="home-scan")
        counts = self._home_full_relief_census(snapshot, relief)
        wares = self._home_full_relief_wares(snapshot, relief, counts)
        choice = self._home_full_relief_choice(snapshot, relief, wares)
        if not isinstance(choice, _ReliefChoice):
            return choice
        return self._home_full_relief_file_take(snapshot, relief, wares, choice)

    def _home_full_relief_census(self, snapshot: Snapshot, relief: HomeFullRelief) -> dict:
        """The Home's counts by signature; lift the put-back and stale identify-cap skips."""
        counts = {}
        for item in self._home_knowledge_items:
            sig = self._item_signature(item)
            counts[sig] = counts.get(sig, 0) + item.count
        settled = relief.settled_home_counts
        for sig, expected in tuple(settled.items()):
            if counts.get(sig, 0) > expected:
                # Taken and then shelved again by another owner (a weight
                # or equipment deposit off the Home page), not sold: the
                # entry freed no slot and the ware stays on the shelf.
                settled.pop(sig)
                relief.remaining += 1
                relief.skipped[sig] = "surplus-put-back"
                relief.skipped_home_counts[sig] = counts[sig]
        carry_count = sum(staff.count for staff in
                          self._carried_identify_staves(snapshot))
        ready = bool(self._identify_staff_ready(snapshot))
        cap_skips = relief.identify_cap_skip_fingerprint
        for signature, fingerprint in tuple(cap_skips.items()):
            if fingerprint[:2] != (carry_count, ready):
                cap_skips.pop(signature, None)
                if relief.skipped.get(signature) == "identify-cap-reserved":
                    relief.skipped.pop(signature, None)
                    relief.skipped_home_counts.pop(signature, None)
        return counts

    def _home_full_relief_wares(
        self, snapshot: Snapshot, relief: HomeFullRelief, counts: dict,
    ) -> _ReliefWares:
        """The shelf and pack wares the relief may choose from."""
        stock = tuple(item for item in self._home_knowledge_items
                      if self._item_signature(item) not in relief.skipped
                      or counts[self._item_signature(item)] < relief.skipped_home_counts.get(
                          self._item_signature(item), 0))
        # A full pack cannot take shelf surplus. Free a carried surplus
        # stack first under the same sale-first retention authority.
        # So does a pack at the reserve floor, whose take the composer refuses
        # (n1-c life-134 11-04 21:46, 19 of 23: the errand never filed and the
        # stop followed).  There a planned deposit may be sold from the pack:
        # the owner's ranking already calls it surplus.
        pack_bound = item_fate.home_take_blocked(snapshot)
        full_pack = len(snapshot.inventory) >= PACK_CAPACITY
        # A full pack keeps the relief's own deposits out of the sale (each one is what the
        # relief makes room for), but not, once the relief found no other ware
        # (``_home_full_parked_sale_key``), a deposit whose fate sells it for the Home's room.
        deposits = {entry[0] for entry in relief.deposits}
        parked_sale = getattr(relief, "parked_sale", False)
        carried_stock = tuple(item for item in snapshot.inventory
                             if self._item_signature(item) not in relief.skipped
                             and (not full_pack or self._item_signature(item) not in deposits
                                  or (parked_sale
                                      and self._home_full_deposit_sold_for_room(snapshot, item)))
                             and self._retention_reservation(snapshot, item) == 0
                             and not self._home_full_equipment_reserved(snapshot, item)
                             and self._carried_disposal_preserves_departure(snapshot, item, item.count)
                             ) if pack_bound else ()
        pack_ids = {id(item) for item in carried_stock}
        shelf_stock = stock
        round_trip = False
        stock = carried_stock if pack_bound else stock
        # Charged Identify transport may not fill the final required
        # capacity while readiness is false. Empty staves remain ordinary
        # surplus and pass through this list unchanged.
        carry_count = sum(staff.count for staff in
                          self._carried_identify_staves(snapshot))
        ready = self._identify_staff_ready(snapshot)
        skipped = relief.identify_cap_skip_fingerprint
        kept_stock = []
        for candidate in stock:
            if id(candidate) in pack_ids:
                kept_stock.append(candidate)
                continue
            count = candidate.count
            fingerprint = (carry_count, bool(ready), count)
            sig = self._item_signature(candidate)
            if (self._home_full_relief_take_blocks_identify(
                    snapshot, candidate, count)
                    and skipped.get(sig) == fingerprint):
                continue
            if self._home_full_relief_take_blocks_identify(
                    snapshot, candidate, count):
                relief.stock_count = counts.get(sig, candidate.count)
                self._home_full_record_identify_cap_skip(snapshot, candidate, count)
                skipped[sig] = fingerprint
                continue
            if sig in skipped:
                skipped.pop(sig, None)
            kept_stock.append(candidate)
        stock = tuple(kept_stock)
        sale_stock = (carried_stock if pack_bound
                      else tuple(item for item in stock if id(item) not in pack_ids))
        probes = {id(item): (replace(snapshot, inventory=tuple(
                carried for carried in snapshot.inventory if carried is not item))
                if id(item) in pack_ids else snapshot) for item in stock}
        return _ReliefWares(counts=counts, pack_bound=pack_bound, carried_stock=carried_stock,
                            pack_ids=pack_ids, shelf_stock=shelf_stock, stock=stock,
                            sale_stock=sale_stock, probes=probes, round_trip=round_trip)

    def _home_full_relief_junk(self, snapshot: Snapshot, wares: _ReliefWares) -> list:
        """The junk ware destroyed first: [(the ware, its source row)], or []."""
        stock, pack_ids, pack_bound, probes = wares.stock, wares.pack_ids, wares.pack_bound, wares.probes
        # Junk on the shelf or pack is destroyed before any sale of other
        # stock (#70; owner 2026-10-04 auto-destroy target).  The board
        # carries the character-dependent junk classes (2026-10-20).
        self._junk_board = snapshot
        # A read-only scan: each board's supply ledger is computed once
        # for the purchase ladders it asks per ware (#95).
        # The retention gate runs in the rank order of the destruction it
        # feeds and only up to the first junk ware that passes it (#95
        # section 5): the pick below is the least-ranked passing entry, a
        # shelf entry first while the pack has room.
        with supply_ledger_observer_memo():
            classed = []
            for item in stock:
                taken = (item if isinstance(item, InventoryItem)
                         else self._inventory_item_from_store_item(item))
                if self._is_worthless_junk(taken):
                    classed.append((self._home_full_discard_rank(
                        snapshot, replace(taken, slot="home-surplus")), item))
            classed.sort(key=lambda entry: entry[0])
            groups = ([[item for _, item in classed if id(item) not in pack_ids],
                       [item for _, item in classed if id(item) in pack_ids]]
                      if not pack_bound
                      else [[item for _, item in classed]])
            junk = []
            for group in groups:
                junk = next(([(candidate, item)] for item in group
                             if (candidate := self._home_full_discard_candidate(
                                 probes[id(item)], item))), [])
                if junk:
                    break
        del self._junk_board
        return junk

    def _home_full_relief_choice(
        self, snapshot: Snapshot, relief: HomeFullRelief, wares: _ReliefWares,
    ) -> _ReliefChoice | str | None:
        """The next ware and what happens to it (``relief.mode``), or the key that ends the choice."""
        stock, pack_ids, pack_bound, probes = wares.stock, wares.pack_ids, wares.pack_bound, wares.probes
        sale_stock, shelf_stock, round_trip = wares.sale_stock, wares.shelf_stock, wares.round_trip
        junk = self._home_full_relief_junk(snapshot, wares)
        # Owner 2026-11-19 「12件を超えたら先に鑑定」: past CAP_IDENTIFY_FIRST unidentified
        # Home stacks, the cap tidy identifies one a carried means identifies now first.
        cap_identify = [] if junk or not relief.cap else self._home_cap_identify_first(
            snapshot, stock, probes)
        candidates = [] if junk or relief.sweep or cap_identify else [
            (result, item) for item in sale_stock
            # The cap tidy sells only what the fate moves (home_cap.sheds: the supplies' spares
            # only past their keep in a nearly full Home, owner 2026-11-19 「上限を置かない」 as
            # refined 2026-12-07, home_supply_cap), a ware the pack can carry.
            if (not relief.cap or (home_cap.sheds(self, snapshot, item)
                                   and (pack_weight_answer.weight_addition_admitted(self, snapshot, item)
                                        or home_supply_cap.take_fits(self, snapshot, item))))
            and (result := self._home_full_sale_candidate(probes[id(item)], item))]
        if relief.cap and pack_bound and not junk and not cap_identify and not candidates:
            # A pack at the reserve floor carries the tidy's ware only on its way to the next
            # store (town_pack_budget.round_trip_fits), as the relief's round trip below: the
            # tidy began with one free pack slot (home_cap.begin) and takes one ware a batch
            # (home_cap.batch_grows).  n1-a life-546 2026-12-01: 19 of 23 slots carried on
            # every town board of 13:19-17:37, so the tidy never took a ware.
            # Its weight is carried only to the next store: the tolerated load (no speed lost,
            # overweight_departure.addition_departs) admits it, as every round trip's take.
            candidates = [
                (result, item) for item in shelf_stock
                if home_cap.sheds(self, snapshot, item)
                and overweight_departure.addition_departs(
                    self, snapshot, max(0, item.weight) * max(1, item.count))
                and round_trip_fits(snapshot, item, item.count)
                and (result := self._home_full_sale_candidate(snapshot, item))]
            round_trip = bool(candidates)
        if junk:
            discard, unidentified = junk, []
        elif relief.cap:
            discard, unidentified = [], cap_identify
        elif not candidates:
            discard = [(candidate, item) for item in stock
                       if (candidate := self._home_full_discard_candidate(probes[id(item)], item))]
            unidentified = [(candidate, item) for item in stock
                            if (candidate := self._home_full_discard_candidate(
                                probes[id(item)], item, identify=True))
                            and (id(item) in pack_ids
                                 or item_fate.can_identify_now(self, snapshot, candidate))]
            if (pack_bound and not discard and not relief.sweep
                    and not any(item_fate.can_identify_now(self, snapshot, candidate)
                                for candidate, _ in unidentified)):
                # Owner 2026-11-17 「自宅は明確に無駄な採掘道具や矢を売却すれば空きを
                # 作れる」: no carried stack can go, so the clearly useless shelf
                # stock is taken to be sold at once, in any free pack slot
                # (town_pack_budget.round_trip_fits).  n1-a life-530 2026-11-18
                # 03:06: 20 of 23 slots carried, the carried gear waiting on
                # *Identify* no source here gives, 27 stacks of surplus bolts
                # on the full shelf, and the visit stopped over the weight limit.
                # Every shelf ware the relief sells leaves the pack at the
                # next store, so each sale candidate makes the round trip,
                # clearly useless stock first (item_fate.relief_order).  n1-a
                # life-531 2026-11-19 03:27: 19 of 23 slots, the carried gear
                # waiting on *Identify*, no clearly useless stock, and 136
                # rank 21+ wares on the full shelf the reserve kept in place.
                candidates = [
                    (result, item) for item in shelf_stock
                    if (result := self._home_full_sale_candidate(snapshot, item))
                    and round_trip_fits(snapshot, item, item.count)]
                if candidates:
                    unidentified = []
                    round_trip = True
                elif shelf_identify := home_identify_backlog.round_trip_identify(
                        self, snapshot, shelf_stock):
                    # No shelf ware sells as it is: the Home's own pieces owing *Identify* are
                    # taken one at a time in a free pack slot and identified with the carried
                    # means (home_identify_backlog, n1-a life-550 2026-12-22).
                    unidentified = shelf_identify
                    round_trip = True
        else:
            discard = unidentified = []
        wares.round_trip = round_trip
        if relief.sweep:
            single = pack_bound and self._home_sweep_single(snapshot)
            if single:
                # A pack at the reserve floor carries the single ware only to its store, as the
                # relief's and the cap tidy's round trips above.
                sale_stock = tuple(item for item in shelf_stock
                                   if round_trip_fits(snapshot, item, item.count))
            sweep = self._home_full_sweep_choice(snapshot, relief, sale_stock, junk, discard, unidentified, candidates)
            if sweep is None:
                return None
            if sweep is _SWEEP_SELL_BATCH:
                return self._town_producer_entry("_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot))
            discard, unidentified, candidates = sweep
            wares.round_trip = round_trip or bool(
                single and any(id(source) not in pack_ids for _, source in candidates))
        carried_sale = []
        if not candidates:
            if not pack_bound and not relief.cap:
                # Free a shelf, not more pack space, whenever a Home
                # auto-destroy candidate exists. If every shelf target
                # is protected, a genuinely unneeded carried stack can
                # be destroyed before the overweight-surplus producer.
                shelf_discard = [entry for entry in discard if id(entry[1]) not in pack_ids]
                shelf_unidentified = [entry for entry in unidentified if id(entry[1]) not in pack_ids]
                if shelf_discard or shelf_unidentified:
                    discard, unidentified = shelf_discard, shelf_unidentified
                else:
                    # With a free slot, only unneeded carried junk may
                    # fall back to Home relief. Equipment and Identify
                    # staves stay under their optimizer and supply owners;
                    # neither is the 10-04 "cheapest unneeded" target.
                    carried_junk = tuple(item for item in snapshot.inventory
                        if not item.is_equipment
                        and not (item.tval == TVAL_STAFF
                                 and item.sval == SV_STAFF_IDENTIFY)
                        and self._item_signature(item) not in relief.skipped
                        and self._item_signature(item) not in {
                            entry[0] for entry in relief.deposits}
                        and self._retention_reservation(snapshot, item) == 0
                        and not self._home_full_equipment_reserved(snapshot, item)
                        and self._carried_disposal_preserves_departure(
                            snapshot, item, item.count))
                    wares.carried_stock = carried_junk
                    pack_ids.update(id(item) for item in carried_junk)
                    # What a store buys is sold; destruction is for the rest
                    # (owner 10-04; n1-c life-134 21:46 destroyed a potion).
                    carried_sale = [
                        (result, item) for item in carried_junk
                        if (result := self._home_full_sale_candidate(replace(
                            snapshot, inventory=tuple(
                                carried for carried in snapshot.inventory
                                if carried is not item)), item))]
                    carried_discard = [
                        (candidate, item) for item in carried_junk
                        if (candidate := self._home_full_discard_candidate(
                            replace(snapshot, inventory=tuple(
                                carried for carried in snapshot.inventory
                                if carried is not item)), item))
                    ]
                    carried_unidentified = [
                        (candidate, item) for item in carried_junk
                        if (candidate := self._home_full_discard_candidate(
                            replace(snapshot, inventory=tuple(
                                carried for carried in snapshot.inventory
                                if carried is not item)), item, identify=True))
                    ]
                    discard, unidentified = carried_discard, carried_unidentified
            # Only a ware whose identification need can be met now is identified (policy
            # ``_identification_need_met_now``: *Identify* for a known one); with none, the relief
            # waits for a source as before (supervisor 2026-12-20).
            unidentified_any = bool(unidentified)
            unidentified = [entry for entry in unidentified
                            if self._identification_need_met_now(snapshot, entry[0])]
            if carried_sale:
                (item, store_type, _value), source = min(
                    carried_sale, key=lambda entry: item_fate.relief_order(
                        self, snapshot, entry[0][0], carried=True))
                relief.mode = "sale"
            elif discard:
                item, source = min(discard, key=lambda entry:
                                   self._home_full_discard_rank(snapshot, entry[0]))
                relief.mode = "destroy"
            elif unidentified:
                item, source = min(unidentified, key=lambda entry: self._item_signature(entry[0]))
                relief.mode = "identify"
            elif unidentified_any and not relief.cap:
                relief.awaiting_identification_source = True
                return None
            elif relief.cap:
                # Nothing more to shed: sell the batch, then the tidy ends this visit
                # (a Home of kept stock stays over the cap, owner 2026-11-19).
                if home_cap.drain(self, snapshot, relief):
                    self.last_reason = "home:cap-tidy-sell-batch"
                    return self._town_producer_entry("_home_full_relief_key",
                    lambda: self._home_full_relief_key(snapshot))
                home_cap.end(self)
                self.last_reason = "home:cap-tidy-nothing-to-shed"
                return None
            else:
                return self._home_full_relief_close_key(snapshot)
            if not carried_sale:
                store_type = STORE_HOME
        elif relief.cap:
            # The wares the cap sheds are the first ``remaining`` by fate (sold before
            # ranks 11-20, home_cap.shed_rank), then in the relief's order, cheapest first
            # (owner 2026-11-19 「安い順に売ってよい」); of them the last on the shelf is
            # taken first, so a take leaves the batch's other addresses valid and the
            # batch needs no census between its takes (_confirm_home_withdrawal_address).
            shelf_index = {id(stock_item): index for index, stock_item
                           in enumerate(self._home_knowledge_items)}
            planned = sorted(candidates, key=lambda entry: (
                home_cap.shed_rank(self, snapshot, entry[1]),
                item_fate.relief_order(self, snapshot, entry[0][0])))[:max(1, relief.remaining)]
            planned = home_cap.one_supply_kind(self, snapshot, planned)
            (item, store_type, _value), source = max(
                planned, key=lambda entry: shelf_index.get(id(entry[1]), -1))
            relief.mode = "sale"
        else:
            (item, store_type, _value), source = min(
                candidates, key=lambda entry: item_fate.relief_order(
                    self, snapshot, entry[0][0], carried=id(entry[1]) in pack_ids))
            relief.mode = "sale"
        return _ReliefChoice(item, source, store_type)

    def _home_full_sweep_choice(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale_stock: tuple, junk: list,
        discard: list, unidentified: list, candidates: list,
    ) -> tuple[list, list, list] | None:
        """The junk sweep's ware: its junk, an unaware ware to identify, or a sale ware.

        None: no ware is left and the sweep ended (or, with a batch carried, sells it first).

        A ware sold for gold needed now (item_fate.urgent_sweep_ware: the cash sale, the
        Black Market fund) comes first; junk, identification and the ordinary sale ware only
        within the stay's ordinary bound (item_fate.SWEEP_LIMIT_PER_STAY).  n1-b life-443
        2026-12-09: with the fund due, 13 junk wares of a few gold each went before its first
        piece.  A batch in hand (``relief.carried``) grows by sale wares only, taken from the
        part of the census whose shelf addresses the takes left valid.
        """
        if self._home_junk_sweep_left(snapshot) <= 0:
            return self._home_sweep_batch_ends(relief)
        urgent = self._home_sweep_urgent_take(snapshot, relief, sale_stock)
        ordinary = self._home_junk_sweep_swept() < item_fate.SWEEP_LIMIT_PER_STAY
        if urgent is not None:
            discard, unidentified, candidates = [], [], [urgent]
            signature = self._item_signature(urgent[0][0])
            if home_cash_sale.sweep_ware(self, snapshot, sale_stock) is not None:
                relief.cash = signature
            if signature in bm_destruction_fund.plan(self, snapshot):
                relief.fund = signature
            return discard, unidentified, candidates
        if not ordinary:
            return self._home_sweep_batch_ends(relief)
        if junk and relief.carried:
            # Junk is destroyed outside or walked to its buyer alone: the batch is sold first.
            return self._home_sweep_batch_ends(relief)
        # The sweep destroys junk only, a ware the pack can carry.
        if junk and pack_weight_answer.weight_addition_admitted(self, snapshot, junk[0][1]):
            relief.sweep_class = self._junk_class(replace(
                snapshot, inventory=(*snapshot.inventory, junk[0][0])),
                junk[0][0])
        else:
            # Owner 2026-11-15 「鑑定の手段で調べる」: an unaware potion
            # or scroll a carried means identifies now comes before
            # a sale ware (a sale ware the sweep cannot finish ends
            # the sweep for the stay); the relief's identify mode
            # takes and identifies it.
            identify_ware = (None if junk or relief.carried
                             else item_fate.sweep_identify_ware(self, snapshot, sale_stock))
            ware = (None if junk or identify_ware is not None
                    else item_fate.ordinary_sweep_ware(
                        self, snapshot, self._home_sweep_addressable(sale_stock)))
            if identify_ware is not None:
                discard, unidentified = [], [identify_ware]
                relief.sweep_class = "identified"
            elif ware is None:
                return self._home_sweep_batch_ends(relief)
            else:
                candidates = [ware]
        return discard, unidentified, candidates

    def _home_sweep_batch_ends(self, relief: HomeFullRelief) -> object | None:
        """The sweep takes no more ware: with a batch carried it sells the batch
        (``_SWEEP_SELL_BATCH``), else it ends for the stay (``_end_home_junk_sweep``)."""
        if relief.carried:
            relief.remaining = 0
            return _SWEEP_SELL_BATCH
        self._end_home_junk_sweep()
        return None

    def _home_sweep_urgent_take(self, snapshot: Snapshot, relief: HomeFullRelief, stock: tuple) -> Any:
        """The urgent ware (item_fate.urgent_sweep_wares) the sweep takes now, or None.

        Of the wares the batch can still hold (the visit bound, the relief's ``remaining`` and
        the pack above the sweep's reserve), the one last on the shelf: a take moves only the
        rows after it, so the batch's other wares stay addressable and the whole batch goes out
        on one census (n1-b life-443 2026-12-09: in sale order the batches broke after 1-4
        takes)."""
        room = min(self._home_junk_sweep_left(snapshot), relief.remaining,
                   free_slots(snapshot) - self._home_sweep_reserved_slots(snapshot),
                   1 if self._home_sweep_single(snapshot) else PACK_CAPACITY)
        wares = item_fate.urgent_sweep_wares(
            self, snapshot, self._home_sweep_addressable(stock), max(1, room))
        if not wares:
            return None
        shelf = {id(item): index for index, item in enumerate(self._home_knowledge_items)}
        return max(wares, key=lambda ware: shelf.get(id(ware[1]), -1))

    def _home_sweep_addressable(self, stock: tuple) -> tuple:
        """The census rows a take may still address while the sweep's batch is carried.

        A take moves every later shelf row up (``_confirm_home_withdrawal_address``: the
        catalogue stays valid before ``_home_knowledge_valid_before``), so the batch's next
        take is chosen there; the rest waits for the census after the batch is sold."""
        if not self._home_knowledge_current:
            return stock
        valid = {id(item) for item in
                 self._home_knowledge_items[:self._home_knowledge_valid_before]}
        return tuple(item for item in stock if id(item) in valid)

    def _home_sweep_batch_grows(self, snapshot: Snapshot, relief: HomeFullRelief) -> bool:
        """The sweep's batch may take another ware: its visit bound (``_home_junk_sweep_left``)
        and the pack above the sweep's reserve (``_home_junk_sweep_capacity``) admit it."""
        # A single take is sold before the next (``_home_sweep_single``).
        return bool(relief.remaining > 0 and self._home_junk_sweep_left(snapshot) > 0
                    and not (self._home_sweep_single(snapshot) and relief.carried)
                    and self._home_junk_sweep_capacity(snapshot))

    def _home_full_relief_file_take(
        self, snapshot: Snapshot, relief: HomeFullRelief, wares: _ReliefWares, choice: _ReliefChoice,
    ) -> str | None | _ReliefStep:
        """Mark the chosen ware and file its take (a pack ware is the relief's at once).

        ``GO_ON``: the shelf take is filed and the walk to Home begins.
        """
        item, source, store_type = choice
        pack_ids, carried_stock, counts = wares.pack_ids, wares.carried_stock, wares.counts
        signature = self._item_signature(item)
        if relief.mode != "identify":
            relief.rank_released = signature
        # The clearly useless ware keeps that verdict off the shelf (item_fate.relief_useless).
        if (relief.mode == "sale"
                and item_fate.clearly_useless(
                    self, snapshot, item, carried=id(source) in pack_ids) is not None):
            relief.useless = signature
        else:
            relief.reset("useless")
        # A ware the reserve-bound pack takes only to sell at once
        # (item_fate.relief_round_trip).
        if wares.round_trip and relief.mode in ("sale", "identify"):
            relief.round_trip = signature
        else:
            relief.reset("round_trip")
        # Retain the physical source row even when a shelf and pack stack
        # share the same signature. A shelf take earns a shelf slot.
        pack_only = id(source) in pack_ids
        if pack_only:
            first = next(source for source in carried_stock
                         if self._sale_item_identity(source) == self._sale_item_identity(item))
            count = sum(source.count for source in snapshot.inventory
                        if self._sale_item_identity(source) == self._sale_item_identity(item))
            relief.sale = (signature, store_type, count - first.count)
            relief.withdrawn = True
            relief.pack_only = True
            return self._home_full_relief_key(snapshot)
        relief.stock_count = counts[signature]
        if relief.mode == "sale" and home_supply_cap.restock_take(
                self, snapshot, replace(snapshot, inventory=(*snapshot.inventory, item)), item):
            # A supply row past its keep that only the pack's shortfall reserves: taken out, it
            # is released from the shortfall and sold whole (home_supply_cap ``release``).
            home_supply_cap.release(self, snapshot, relief, signature)
        if not self._file_home_errand(snapshot, HomeErrandRequest(
                signature, item.count, "home-catalog",
                "full-home-sale" if relief.mode == "sale" else "full-home-discard"),
                knowledge_current=True):
            return None
        relief.sale = (signature, store_type,
            sum(carried.count for carried in snapshot.inventory
                if self._sale_item_identity(carried) == self._sale_item_identity(item)))
        if relief.sweep:
            self._count_home_sweep_ware()
        self._home_pending_item = signature
        self._home_pending_quantity = item.count
        self._rearm_town_store_for_new_work(
            STORE_HOME, release_visit_bound=not relief.sweep)
        return _ReliefStep.GO_ON

    def _home_full_relief_route_key(
        self, snapshot: Snapshot, relief: HomeFullRelief, sale: tuple,
    ) -> str | None:
        """Walk the ware to its store (taken) or to Home (its take filed)."""
        store_type = sale[1] if relief.withdrawn else STORE_HOME
        if snapshot.store is not None:
            # The sweep's leave never says "full": the Home is not full.
            return self._home_full_leave_key(
                "home:junk-sweep-withdraw" if relief.sweep
                else "home:cap-tidy-withdraw" if relief.cap
                else "home:full-queue-surplus-withdraw")
        self._rearm_town_store_for_new_work(store_type)
        step = self._shopping_approach_step(snapshot, store_type, requester="home-visit")
        if step is None and relief.sweep:
            # The sweep never routes back to Home: no take now ends it.
            self._end_home_junk_sweep()
            return None
        if step is None and relief.cap:
            # The cap tidy is not the visit's need: an unreachable store ends it
            # this visit (a batch ware left carried is shelved or sold as any pack stack).
            home_cap.end(self)
            self.last_reason = "home:cap-tidy-store-unreachable"
            return None
        if step is None:
            # No route this visit (the store is settled, refused or absent here): the relief
            # closes and its deposit is carried, never a town stop (scripts/designed_stop_lint.py
            # route-none class check).
            return self._home_full_relief_close_key(snapshot, store_unreachable=True)
        return self._shopping_approach_key(snapshot, step, "shop:travel")

    @staticmethod
    def _store_page_can_request_knowledge(snapshot: Snapshot) -> bool:
        """A fully rendered store page can open ~9 (store-key-processor.cpp)."""
        store = snapshot.store
        return bool(store is not None
                    and store.stock_num is not None and store.page_size
                    and store.page_top is not None
                    and len(store.items) == min(store.page_size,
                                              store.stock_num - store.page_top))

    @claims(ClaimOwner.HOME_SCAN)
    def _home_full_knowledge_key(
        self, snapshot: Snapshot, *, leave_foreign_store: bool = False,
    ) -> str:
        """Reacquire changed stock through the existing observed scan owner."""
        if snapshot.store is None and self._store_leave_inflight is not None:
            # Issue #77: an outside board is the posted exit's effect.  Release
            # the derived leave view, exactly as the inflight-leave branch of
            # _choose_key does, instead of posting another exit outside.
            self._store_leave_inflight = None
        if (self._store_leave_inflight is not None
                or (snapshot.store is not None
                    and ((leave_foreign_store and snapshot.store.store_type != STORE_HOME)
                         or not self._store_page_can_request_knowledge(snapshot)))):
            self.last_reason = "home:scan-leave-store"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="home-scan", work_id="home-knowledge-exit",
                next_step="store.leave.send", expected_effect="outside-store",
                continuation="home.knowledge.request", budget_ref="home-knowledge-existing-epoch")
            return LEAVE_STORE_KEY
        if self._home_knowledge_scan_inflight or self._home_knowledge_scan_epoch is not None:
            return self._home_knowledge_await_key(snapshot, producer="home-scan")
        self.last_reason = "home:request-knowledge-scan"
        self._offer_home_knowledge_request(producer="home-scan")
        return HOME_KNOWLEDGE_MACRO

    @claims(ClaimOwner.HOME_ERRAND)
    def _home_errand_knowledge_key(self, snapshot: Snapshot) -> str:
        """Keep a filed take's knowledge request and wait with its owner."""
        if (self._store_leave_inflight is not None
                or (snapshot.store is not None
                    and (snapshot.store.store_type != STORE_HOME
                         or not self._store_page_can_request_knowledge(snapshot)))):
            self.last_reason = self._home_errand.reason("leave-for-knowledge")
            self._offer_execution(
                LEAVE_STORE_KEY, producer="home-errand", work_id="home-errand-knowledge-exit",
                next_step="store.leave.send", expected_effect="outside-store",
                continuation="home.knowledge.request", budget_ref="home-errand-existing-budget")
            return LEAVE_STORE_KEY
        waiting = self._home_knowledge_scan_inflight or self._home_knowledge_scan_epoch is not None
        if waiting:
            return self._home_knowledge_await_key(snapshot, producer="home-errand")
        key = HOME_KNOWLEDGE_MACRO
        self.last_reason = self._home_errand.reason("request-knowledge")
        self._offer_home_knowledge_request(producer="home-errand")
        return key

    def _home_knowledge_await_key(self, snapshot: Snapshot, *, producer: str) -> str:
        """Await one posted census without entering Home or renewing its bound."""
        if getattr(self, "_home_knowledge_scan_wait_sequence", None) != self._decision_sequence:
            self._home_knowledge_scan_wait_sequence = self._decision_sequence
            self._home_knowledge_scan_wait_decisions = getattr(
                self, "_home_knowledge_scan_wait_decisions", 0) + 1
        if self._home_knowledge_scan_wait_decisions >= STORE_STUCK_LIMIT:
            if not getattr(self, "_home_knowledge_scan_wait_outcome_recorded", False):
                self._home_knowledge_scan_wait_outcome_recorded = True
                self._pending_home_visit_report = f"home-visit:{producer}:knowledge-unobserved"
                if producer == "home-errand":
                    self._home_errand.observe_scan_refused("knowledge-unobserved")
                    self._defer_unobserved_home_withdrawal(self._home_errand.request.signature)
                else:
                    self._town_turn_arbiter.retire(
                        producer, self._town_retirement_clearance_key(snapshot, producer),
                        self._arbiter_close_store_visit,
                        entry_point="home-knowledge-await", trigger_category="request-loss")
            if producer == "home-errand":
                self.last_reason = self._home_errand.reason("stopped")
                self._offer_execution(
                    LEAVE_STORE_KEY, producer=producer,
                    work_id=f"home-knowledge:{self._home_knowledge_scan_epoch}",
                    state="releasing", cause="knowledge-unobserved", post_on_emit=False)
                return LEAVE_STORE_KEY
            self._town_blocked_reason = "owner-retired"
            return self._town_blocked_key(snapshot)
        self.last_reason = (self._home_errand.reason("await-fresh-knowledge")
                            if producer == "home-errand" else "home:scan-await-observation")
        key = WAIT_KEY if (relief_of(self) is not None
                           or self._home_full_retry_deposits is not None
                           or (producer == "home-errand" and self._home_errand.request is not None
                               and self._home_errand.request.purpose == "full-home-sale")) else ""
        self._offer_execution(
            key, producer=producer,
            work_id=f"home-knowledge:{self._home_knowledge_scan_epoch}",
            next_step="home.knowledge.observe", expected_effect="catalogue-adopted",
            continuation="home.knowledge.observe",
            budget_ref="home-knowledge-existing-epoch")
        return key





    @staticmethod
    def _home_page_letter(page_pos: int) -> str:
        """Map one zero-based Home page position to Hengband's selector."""
        return (
            chr(ord("a") + page_pos)
            if page_pos < 26
            else chr(ord("A") + page_pos - 26)
        )

    def _file_home_errand(
        self,
        snapshot: Snapshot,
        request: HomeErrandRequest,
        *,
        knowledge_current: bool,
    ) -> bool:
        """File migrated Home work and register its observation expectation."""
        register = hold_claims(self)
        standing = getattr(register, "current", None)
        requester = (
            "equipment-txn" if request.purpose == "combat-weapon"
            else "identification" if request.purpose == "identification"
            else "home-errand"
        )
        parent_family = (
            requester if standing is not None and standing.is_open
            and standing.owner.value == requester else "home-errand"
        )
        filing_identity = (
            "filed", request.signature, request.quantity,
            request.origin, request.purpose,
        )
        town_open_execution_delegation(
            self, parent_family, "home-errand", filing_identity,
            ("home-request", request.purpose, request.signature),
            "inventory-effect", "home-errand-existing-budget",
        )
        if self._defer_town_errand(
            "home-errand", "file", work_identity=filing_identity
        ):
            self._offer_execution_no_step(
                producer="home-errand", work_id=f"home-request:{filing_identity}",
                cause="file-deferred-by-holder",
            )
            return False
        if request.origin == "home-catalog" and spare_gear.taken_back(
                self, snapshot, request.signature):
            # This visit's take of it went back unprocessed: no second round trip.
            self._offer_execution_no_step(
                producer="home-errand", work_id=f"home-request:{filing_identity}",
                cause="taken-back-this-visit",
            )
            town_end_execution_delegation(
                self, "home-errand", filing_identity,
                completed=False, cause="taken-back-this-visit",
            )
            return False
        stocked = next((item for item in self._home_knowledge_items
                        if self._item_signature(item) == request.signature), None)
        if stocked is not None and not home_take_fits(snapshot, stocked, request.quantity, policy=self):
            # The outside composer refuses this take (store_item_key); a filed
            # errand would hold Home and re-enter it without an operation.
            self._offer_execution_no_step(
                producer="home-errand", work_id=f"home-request:{filing_identity}",
                cause="town-pack-budget",
            )
            town_end_execution_delegation(
                self, "home-errand", filing_identity,
                completed=False, cause="town-pack-budget",
            )
            return False
        filed = self._home_errand.file(
            request, knowledge_current=knowledge_current
        )
        if filed:
            home_pass_charge.note_filed(self, request.purpose)
            self._offer_execution(
                None, producer="home-errand",
                work_id=f"home-request:{filing_identity}",
                next_step=("home.knowledge.request"
                           if self._home_errand.needs_knowledge
                           else "home.withdraw.resume"),
                arguments=(request.purpose, request.signature, request.quantity),
                expected_effect="inventory-effect",
                continuation="home.request.resume",
                budget_ref="home-errand-existing-budget",
                post_on_emit=False,
            )
            if self._home_errand.needs_knowledge:
                town_open_execution_delegation(
                    self, "home-errand", "home-scan",
                    ("knowledge", self._home_knowledge_scan_epoch,
                     request.signature, request.purpose),
                    ("home-request", request.purpose, request.signature),
                    "catalogue-adopted", "home-knowledge-existing-epoch",
                )
            self._post_owner_expectation(
                snapshot, f"home-errand:{request.purpose}",
                "inventory", "equipment",
            )
        else:
            self._offer_execution_no_step(
                producer="home-errand", work_id=f"home-request:{filing_identity}",
                cause="file-refused",
            )
            town_end_execution_delegation(
                self, "home-errand", filing_identity,
                completed=False, cause="file-refused",
            )
        return filed

    def _home_visit_keep_set(self, snapshot: Snapshot) -> frozenset[tuple]:
        """Snapshot retention inputs before a visit is allowed to approach."""
        return self._home_visit_retention(snapshot)[0]

    def _home_visit_retention(
        self, snapshot: Snapshot
    ) -> tuple[frozenset[tuple], frozenset[str]]:
        """Return the one retention authority in UI and equipment key spaces."""
        retained = tuple(
            item
            for item in snapshot.inventory
            if self._retention_reservation(snapshot, item) > 0
        )
        return (
            frozenset(self._item_signature(item) for item in retained),
            frozenset(
                equipment_identity(item) for item in retained if item.is_equipment
            ),
        )

    def _retire_vanished_pending_withdrawals(self, snapshot: Snapshot) -> None:
        """Retire Home withdrawals of items neither in Home nor carried, and
        the pending ones whose take emptied them from Home (confirmed, or
        carried now).

        The Home withdrawal verdict refuses a request whose item a current
        Home list lacks (town_terminal.verdict_home_withdraw).  A pending
        withdrawal whose item has also left the pack (n1-a life-464
        2026-11-02: the full-Home discard took ドラゴン・グローブ and destroyed
        it) stayed filed, every Home leg was that refused request, and the
        mining cycle could not take the Treasure Detection scrolls stored
        there.  Observed outside a store between operations; the existing
        unaddressable-claim close (_defer_unobserved_home_withdrawal) and the
        visit's unoperated report retire it.
        """
        if (not snapshot.in_town or snapshot.store is not None
                or self._home_atomic_withdraw_pending is not None):
            return
        from hengbot.town_terminal import gather_home_withdraw, verdict_home_withdraw
        carried = MemorySignatures(self._item_signature(item)
                                   for item in (*snapshot.inventory, *snapshot.equipment))

        def left_home(signature):
            return signature is not None and not verdict_home_withdraw(
                gather_home_withdraw(self, snapshot, target=signature)).admitted

        def vanished(signature):
            return signature not in carried and left_home(signature)

        held_before = (self._home_pending_item, tuple(self._home_pending_batch))
        taken = getattr(self, "_home_pending_take_confirmed", None)
        if same_memory(taken, self._home_pending_item) and left_home(taken):
            # Its own take was confirmed (policy observation) and the current
            # Home list no longer holds it: the withdrawal is complete.  n1-b
            # life-295 2026-11-02: the confirmed 財宝感知 take stayed pending
            # outside Home, so the Home leg's terminal was refused as
            # reservation-unavailable on every board and the queued shovel and
            # the *Remove Curse* withdrawal behind it never ran.
            self._release_confirmed_home_take()
        elif self._home_pending_item in carried and left_home(self._home_pending_item):
            # Carried and gone from the current Home list: the take completed
            # though no confirmation was recorded for it.  n1-a life-469
            # 2026-11-03 09:02: the atomic withdraw took all nine スピードの薬,
            # the pending withdrawal of one stayed, every Home leg was refused
            # as reservation-unavailable and the visit stopped under
            # town:blocked:unmet:home_candidate_resolved.
            self._release_confirmed_home_take()
        for signature in [s for s in self._home_pending_batch
                          if s in carried and left_home(s)]:
            self._home_pending_batch.remove(signature)
            self._home_pending_quantities.pop(signature, None)
        if vanished(self._home_pending_item):
            self._defer_unobserved_home_withdrawal(self._home_pending_item)
        if self._home_pending_item is None:
            for signature in [s for s in self._home_pending_batch if vanished(s)]:
                self._defer_unobserved_home_withdrawal(signature)
        if (held_before != (None, ()) and self._home_pending_item is None
                and not self._home_pending_batch):
            # This retired the last withdrawal: the queued Home identity ends
            # with it, as the refused home-withdraw terminal ends it
            # (town_terminal._commit_home_withdraw).
            self._home_withdrawal_queued = False
            self._home_active_from_batch = False
        visit = getattr(self, "_home_visit", None)
        # Each report files the next queued request, which may be as stale.
        while visit is not None and visit.request is not None:
            if visit.report is not None:
                # The last visit's finished take only waits to be consumed
                # (_ensure_home_visit_request), which would file a stale
                # request behind it as the next Home leg.
                following = visit.queued[0] if visit.queued else None
                if following is None or following.kind != HomeVisitKind.WITHDRAW or not left_home(
                        following.address or following.item_identity):
                    return
                report = visit.consume_report()
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{report.outcome}")
                continue
            request = visit.request
            if request.kind != HomeVisitKind.WITHDRAW:
                return
            identity = request.address or request.item_identity
            if left_home(identity):
                # Carried or not, the current Home list no longer holds it, so
                # the request has nothing to take: the same rule as the pending
                # take above.  n1-a life-476 2026-11-04 02:51: the mining set's
                # detection and diggers came along on the last visit, their
                # requests stayed, the route's Home stop was refused on every
                # board and the visit stopped under
                # town:blocked:survival:identify_staff_ready.
                outcome = "reservation-unavailable"
            elif identity in self._deferred_home_items:
                # A deferred withdrawal does not own the Home leg: n1-b life-302
                # 2026-11-03 09:48 kept the deferred 守りの毛皮のクローク request,
                # the Home pass composed nothing (shop:observed-operation-
                # uncomposable) and the kit's stored Treasure Detection was never
                # taken.
                outcome = "superseded-before-operation"
            else:
                return
            if not visit.report_unoperated(outcome):
                return
            report = visit.consume_report()
            self._pending_home_visit_report = (
                f"home-visit:{report.request.requester}:{report.outcome}")

    def _release_confirmed_home_take(self) -> None:
        """End the pending withdrawal whose own take was confirmed.

        Complete work, so no deferral and no failed-withdrawal record.
        """
        self._home_pending_take_confirmed = None
        self._home_pending_item = None
        self._home_pending_slot = None
        self._home_pending_quantity = None

    def _ensure_home_visit_request(self, snapshot: Snapshot) -> bool:
        """File before approach; reports are consumed explicitly, never waited."""
        if getattr(self, "_home_visit", None) is None:
            # Checkpoint/restored policies created before this structural field
            # visibly re-file from the current observation.
            self._home_visit = HomeVisitExecutor(HOME_VISIT_LIMIT)
        if not hasattr(self, "_pending_home_visit_report"):
            self._pending_home_visit_report = None
        visit = self._home_visit
        if (
            visit.state == HomeVisitState.EXIT_PENDING
            and self._home_atomic_withdraw_pending is None
            and self._home_atomic_deposit_pending is None
            and (
                self._store_visit is None
                or not self._store_visit.operation_posted
                or self._store_visit.operation_released
            )
        ):
            visit.observe_outside(effect_observed=False)
            report = visit.consume_report()
            if report is not None:
                marker = report.defect or report.outcome
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{marker}"
                )
        report = self._home_visit.consume_report()
        if report is not None:
            marker = report.defect or report.outcome
            self._pending_home_visit_report = (
                f"home-visit:{report.request.requester}:{marker}"
            )
        request = self._derived_home_visit_request(snapshot)
        if request is None:
            self._home_route_refusal = self._record_home_route_refusal(
                derived=None,
                filing=None,
                rejection=None,
                begin_approach=None,
            )
            self._home_route_refusal_sequence = self._decision_sequence
            return False
        filing = (
            self._home_visit.file_survival(request)
            if request.requester == "survival"
            else self._home_visit.file(request)
        )
        if filing == "rejected" or self._home_visit.request is None:
            rejection = None
            report = self._home_visit.consume_report()
            if report is not None:
                marker = report.defect or report.outcome
                rejection = marker
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{marker}"
                )
            self._home_route_refusal = self._record_home_route_refusal(
                derived=f"{request.kind.value}:{request.requester}",
                filing=filing,
                rejection=rejection,
                begin_approach=None,
            )
            self._home_route_refusal_sequence = self._decision_sequence
            return False
        began = self._home_visit.begin_approach(self._decision_sequence)
        if not began:
            self._home_route_refusal = self._record_home_route_refusal(
                derived=f"{request.kind.value}:{request.requester}",
                filing=filing,
                rejection=None,
                begin_approach=False,
            )
            self._home_route_refusal_sequence = self._decision_sequence
        return began

    def _record_home_route_refusal(
        self,
        *,
        derived: str | None,
        filing: str | None,
        rejection: str | None,
        begin_approach: bool | None,
    ) -> dict[str, object]:
        """Describe an observed Home-route refusal without changing its executor."""
        visit = self._home_visit
        return {
            "derived": derived,
            "filing": filing,
            "rejection": rejection,
            "begin_approach": begin_approach,
            "executor_state": visit.state.name,
            "attempts_used": visit.attempts_used,
            "queued": len(visit.queued),
        }

    def home_route_refusal_state(self) -> dict[str, object] | None:
        """Return only a refusal observed during the current decision."""
        if (
            getattr(self, "_home_route_refusal_sequence", None)
            != self._decision_sequence
        ):
            return None
        return getattr(self, "_home_route_refusal", None)

    def _prepare_home_visit_operation(
        self, action: str, identity: tuple, evidence: tuple
    ) -> bool:
        """Authorize exactly one Home operation from fresh address evidence."""
        rebuilt = getattr(self, "_home_visit", None) is None
        if rebuilt:
            # Checkpoint/restored policies created before this structural field
            # visibly re-file from the current observation.
            self._home_visit = HomeVisitExecutor(HOME_VISIT_LIMIT)
        if not hasattr(self, "_pending_home_visit_report"):
            self._pending_home_visit_report = None
        if rebuilt:
            self._pending_home_visit_report = (
                "home-visit:atomic-home-composer:restart-refile-required"
            )
            return False
        visit = self._home_visit
        if visit.state in {HomeVisitState.REPORTED, HomeVisitState.DEFECT}:
            report = visit.consume_report()
            if report is not None:
                marker = report.defect or report.outcome
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{marker}"
                )
        if (
            visit.state == HomeVisitState.EXIT_PENDING
            and self._home_atomic_withdraw_pending is None
            and self._home_atomic_deposit_pending is None
        ):
            # Compatibility for direct composer callers: production consumes
            # the outside delta in _choose_key before reaching this method.
            visit.observe_outside(effect_observed=True)
            report = visit.consume_report()
            if report is not None:
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{report.outcome}"
                )
        request = visit.request
        if visit.entry_pending:
            return False
        while (
            request is not None
            and request.item_identity != identity
            and visit.report_unoperated("superseded-before-operation")
        ):
            report = visit.consume_report()
            if report is not None:
                self._pending_home_visit_report = (
                    f"home-visit:{report.request.requester}:{report.outcome}"
                )
            request = visit.request
        if request is None:
            kind = (
                HomeVisitKind.WITHDRAW if action == "take"
                else HomeVisitKind.DEPOSIT
            )
            try:
                visit.file(PhysicalHomeVisitRequest(
                    kind,
                    "atomic-home-composer",
                    identity,
                    address=identity if action == "take" else None,
                ))
            except ValueError:
                return False
            if visit.request is None or not visit.begin_approach(
                self._decision_sequence
            ):
                report = visit.consume_report()
                if report is not None:
                    marker = report.defect or report.outcome
                    self._pending_home_visit_report = (
                        f"home-visit:{report.request.requester}:{marker}"
                    )
                return False
            request = visit.request
        expected = request.item_identity
        compatible = expected == identity or (
            request.kind == HomeVisitKind.EQUIPMENT_MUTATION
            and str(expected).startswith("equipment")
        )
        if not compatible:
            return False
        visit.observe_outside_ready(evidence, self._decision_sequence)
        if not visit.record_operation(action, identity, self._decision_sequence):
            return False
        return visit.post_exit()

    def _adopt_home_catalogue(self, items: tuple[InventoryItem, ...]) -> bool:
        """Adopt a complete Home catalogue from any observation source."""
        self._home_knowledge_items = tuple(items)
        self._home_knowledge_valid_before = len(items)
        self._home_knowledge_current = True
        # Read by _home_settled_this_visit; the ledger is per town visit.
        self._town_visit_ledger.__dict__["home_scan_adopted_at_pass"] = (
            self._town_visit_ledger.store_visits[STORE_HOME])
        self._claim_home_knowledge_observed = True
        self._complete_observed_effect(
            "home-knowledge-current", owners=("home-scan",),
            sources=("knowledge",),
        )
        self._home_knowledge_invalidated = False
        self._equipment_catalog.complete_home_scan(items)
        self._home_star_remove_curse_count = sum(
            item.count
            for item in items
            if item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
        )
        home_identify_backlog.keep_seen(self)
        self._home_knowledge_scan_inflight = False
        self._home_scan_item_count = len(items)
        self._home_errand.observe_knowledge(True)
        self._home_candidate_waiting = (
            self._home_identification_candidate_pending()
        )
        return True

    def settle_home_knowledge_request(self) -> None:
        """Settle the sole outstanding ``~9`` request, if any."""
        if not self._home_knowledge_current:
            self._release_claim_goal(
                "home-knowledge-request-cleared", owners=("home-scan",),
                kinds=("Observe",), sources=("knowledge",),
            )
        self._home_knowledge_scan_epoch = None
        self._home_knowledge_scan_inflight = False

    def observe_state_stream_rollover(self) -> None:
        """Settle requests whose reply the emitter's rollover may have dropped.

        A posted ``~9`` (or ``~f``) whose reply was truncated away is never
        answered: the Home await posts no command, so no further board comes
        and the bot stops on no-key-exhausted.  Settling it lets the owner
        request it again on the next board, as before the first request.
        """
        if self._home_knowledge_scan_inflight:
            self.settle_home_knowledge_request()
        self._skill_exp_request_inflight = False

    def consume_home_knowledge(self, items: tuple[InventoryItem, ...]) -> bool:
        """Consume and settle the complete Home list returned by ``~9``."""
        self._adopt_home_catalogue(items)
        self._home_scan_source = "~9"
        self.settle_home_knowledge_request()
        return True

    def _release_home_full_rejections(self) -> None:
        """A deposit the full Home refused is depositable once a page shows a free slot.

        The visit's rejection (``_home_rejected_deposits``) keeps a refused
        identity from being recomposed against the page that failed it.  When
        the only cause was a full Home, a later Home page with a free slot is
        the new observation that settles it.  n1-a life-530 2026-11-17 23:28:
        the (Chaos) Great Axe (23 lb) was refused at 240/240, the Home later
        stood at 239/240 for the rest of the visit, but the axe stayed held as
        ``home-rejected-deposit``; the weight relief shed the bolts instead and
        the visit stopped ``town:blocked:survival:inventory_weight_ready``
        (183.7/180.0 lb).  A full-Home relief still in progress owns its own
        retry (``_home_full_retry_deposits``) and is left alone.
        """
        pending = getattr(self, "_home_full_rejected_deposits", None)
        if not pending or relief_of(self) is not None:
            return
        self._home_rejected_deposits.difference_update(pending)
        pending.clear()

    def _record_observed_home_addresses(self, snapshot: Snapshot) -> None:
        """Retain letters only from a page whose complete stock still matches."""
        store = snapshot.store
        if store is not None and store.store_type == STORE_HOME:
            capacity = getattr(store, "capacity", None)
            if store.stock_num is not None and capacity is not None:
                self._home_capacity_observation = (
                    store.stock_num, capacity, self._effective_town_id(snapshot))
                if capacity > 0 and store.stock_num < capacity:
                    self._clear_equipment_home_deposit_tombstone()
                    self._release_home_full_rejections()
        if (
            store is None
            or store.store_type != STORE_HOME
            or store.stock_num is None
            or store.page_size is None
            or store.page_size <= 0
            or store.page_top is None
        ):
            return
        self._home_page_size = store.page_size
        for item in store.items:
            observed_letter = getattr(item, "letter", None)
            if (
                observed_letter
                and len(observed_letter) == 1
                and (
                    "a" <= observed_letter <= "z"
                    or "A" <= observed_letter <= "Z"
                )
            ):
                signature = self._item_signature(item)
                address = (
                    store.stock_num,
                    store.page_size,
                    store.page_top,
                    observed_letter,
                )
                previous = self._home_observed_addresses.get(signature)
                if signature not in self._home_observed_addresses:
                    self._home_observed_addresses[signature] = address
                elif previous != address:
                    self._home_observed_addresses[signature] = None
                catalogue_matches = [
                    index
                    for index, candidate in enumerate(self._home_knowledge_items)
                    if self._item_signature(candidate) == signature
                ]
                if len(catalogue_matches) == 1 and self._home_page_size:
                    expected_page, expected_pos = divmod(
                        catalogue_matches[0], self._home_page_size
                    )
                    expected_letter = self._home_page_letter(expected_pos)
                    wrong_observed_occupant = next(
                        (
                            candidate
                            for candidate in store.items
                            if getattr(candidate, "letter", None) == expected_letter
                        ),
                        None,
                    )
                    if (
                        wrong_observed_occupant is not None
                        and self._item_signature(wrong_observed_occupant) != signature
                        and (
                            expected_page != store.page_top // self._home_page_size
                            or expected_letter != observed_letter
                        )
                    ):
                        self._deferred_home_items.discard(signature)
                        self._retried_deferred_home_items.discard(signature)

    def _probe_unobserved_home_withdrawal(
        self,
        snapshot: Snapshot,
        signature: tuple[str, int, int],
        catalogue_index: int,
    ) -> str:
        """Open each Home page until the target has an observed selector."""
        probe = getattr(self, "_home_withdraw_page_probe", None)
        attempted = probe[1] if probe is not None and probe[0] == signature else ()
        page_count = max(
            1,
            (
                (self._home_scan_item_count or len(self._home_knowledge_items))
                + self._home_page_size - 1
            )
            // self._home_page_size,
        )
        target_page = catalogue_index // self._home_page_size
        page_order = (target_page, *(
            page for page in range(page_count) if page != target_page
        ))
        next_page = next((page for page in page_order if page not in attempted), None)
        if next_page is not None:
            self._home_withdraw_page_probe = (
                signature, (*attempted, next_page),
            )
            self.last_reason = "home:atomic-withdraw-page-probe"
            return WAIT_KEY + (" " * next_page)

        self._home_withdraw_page_probe = None
        deferred = self._defer_unobserved_home_withdrawal(signature)
        self._record_digger_home_withdraw_failure(deferred)
        if self._home_errand.active:
            for _ in range(self._town_store_visit_limit(STORE_HOME)):
                self._home_errand.observe_unaddressed_entry(
                    self._town_store_visit_limit(STORE_HOME), "target-absent"
                )
        self._home_candidate_waiting = False
        self._identification_source_reservation = None
        self._town_blocked_reason = (
            'home-withdraw-target-absent'
        )
        self.last_reason = f"town:blocked:{self._town_blocked_reason}"
        return WAIT_KEY

    @staticmethod
    def _open_home_page_is_complete(snapshot: Snapshot) -> bool:
        """Whether the displayed page proves it contains the whole Home."""
        store = snapshot.store
        return bool(
            store is not None
            and store.store_type == STORE_HOME
            and store.page_top == 0
            and store.page_size is not None
            and store.page_size > 0
            and store.stock_num is not None
            and store.stock_num <= store.page_size
            and len(store.items) == store.stock_num
        )

    def _record_digger_home_withdraw_failure(
        self, signature: tuple[str, int, int] | None
    ) -> None:
        if signature is not None and any(
            owned.origin == "home"
            and owned.item.is_digging_tool
            and self._item_signature(owned.item) == signature
            for owned in self._equipment_catalog.items
        ):
            self._digger_home_withdraw_failures += 1

    def _has_withdrawable_digging_tool(self, snapshot: Snapshot) -> bool:
        """A digger is carried, or Home holds one this visit's composer takes."""
        return self._has_digging_tool(snapshot) or any(
            self._home_digger_takeable(snapshot, owned.item)
            for owned in self._equipment_catalog.items if owned.origin == "home")

    def _home_digger_takeable(self, snapshot: Snapshot, item) -> bool:
        """Whether the Home digger ``item`` is one this visit's composer takes: usable (not held
        for identification) and the take's own answer (policy_supply ``_home_take_composable``: the
        pack's reserve with the mining kit's reserve use, the weight, a deferral).  The one answer
        for "a digger can be had from Home" (MAINTAINABILITY.md rule 3): n1-a life-546
        (2026-11-30 01:01) counted Home's shovel the composer refused, so the General Store's
        shovel was never bought and the mining set could not start."""
        return (item.is_digging_tool and not self._equip_blocked_by_identification(item)
                and self._home_take_composable(snapshot, item))

    def _has_withdrawable_treasure_detection(self, snapshot: Snapshot) -> bool:
        if self._count_treasure_detection_scrolls(snapshot) > 0:
            return True
        return any(
            it.is_treasure_detection_scroll
            for it in (
                snapshot.store.items
                if snapshot.store is not None
                and snapshot.store.store_type == STORE_HOME
                else self._home_knowledge_items
            )
        )

    def consume_pending_home_visit_report(self) -> str | None:
        """Return the terminal Home visit report for this decision, once."""
        report = self._pending_home_visit_report
        self._pending_home_visit_report = None
        return report

    def consume_pending_home_procurement_fallthrough_report(
        self,
    ) -> dict[str, str] | None:
        """Return a legal Home-procurement fallthrough once, then clear it."""
        case = self._home_procurement_fallthrough
        equivalence = self._home_procurement_fallthrough_equivalence
        self._home_procurement_fallthrough = None
        self._home_procurement_fallthrough_equivalence = None
        if case is None:
            return None
        return {
            "case": case,
            "classification": (
                "legal-static-no-home"
                if case == "town-without-home"
                else "legal-fresh-catalogue-absence"
            ),
            "need_equivalence": equivalence or "item:exact-tval-sval",
        }

    def _home_available(self, snapshot: Snapshot) -> bool:
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            return True
        self._refresh_town_facts(snapshot)
        return bool(self._town_store_positions.get(STORE_HOME))

    def _home_catalogue_scan_owed(self) -> bool:
        """The complete Home list (``~9``) is still owed and not in flight."""
        return ((not self._equipment_catalog.home_scan_complete
                 or self._home_knowledge_invalidated)
                and not self._home_knowledge_scan_requested
                and self._home_knowledge_scan_epoch is None)

    def _home_available_for_probe(self, snapshot: Snapshot) -> bool:
        """Read Home availability without warming incremental town-fact state."""
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            return True
        if self._town_store_positions.get(STORE_HOME):
            return True
        return any(
            grid.store_number == STORE_HOME for grid in snapshot.grids.values()
        )

    def _current_town_has_home(self, snapshot: Snapshot) -> bool:
        """Static Home classification; unknown towns fail closed."""
        if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
            return True
        if snapshot.town_id in TOWN_IDS_WITH_HOME:
            return True
        if snapshot.town_id == ZUL_TOWN_ID:
            return False
        if snapshot.town_id in {None, -1}:
            # Legacy/map-shaped fixtures omit the emitter field entirely;
            # observed topology remains authoritative for that absence case.
            self._refresh_town_facts(snapshot)
            return bool(self._town_store_positions.get(STORE_HOME))
        # A present but unrecognised emitter ID must not authorize a purchase.
        return True

    def _home_catalog_routable(self, snapshot: Snapshot) -> bool:
        """Whether this visit can still advance the Home catalog."""
        return (
            self._home_available(snapshot)
            and STORE_HOME not in self._town_store_attempted
            and not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-catalog")
        )

    def _retention_reservation(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> int:
        """The single authority for how much of a pack stack must remain.

        Every stash, sale, and destruction path asks this view.  Quantities are
        allocated in pack order so duplicate stacks share one aggregate target.
        """
        return reservation_query_memo(
            self,
            "retention-reservation",
            snapshot,
            item,
            lambda: self._retention_reservation_detail(snapshot, item)[0],
        )

    def _retention_reservation_detail(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> tuple[int, str | None]:
        """Return retention plus the narrow weakest-ammo fallback."""
        if item_fate.relief_useless(self, snapshot, item):
            # Owner 2026-11-17: the full-Home relief's clearly useless ware is sold.
            return 0, None
        if home_supply_cap.released(self, snapshot, item):
            # The relief's supply row past its kind's Home keep, taken out while the pack is
            # short of its carry target: the kept rows hold the pack's restock (supervisor
            # 2026-12-07, home_supply_cap ``release``).
            return 0, None
        if item_use_route.surplus(self, snapshot, item):
            # Owner 2026-11-13 「アイテムが整理できていない」: no consumer uses it, so no
            # reservation (a stale quest carry, reserve or keep-all) holds it.
            return 0, None
        baseline = self._retention_reservation_baseline_detail(snapshot, item)
        launcher = self._equipped_launcher(snapshot)
        retired_town_owners = set(
            getattr(
                getattr(self, "_town_turn_arbiter", None), "_retired", ()
            )
        )
        preparation = equipment_target.loadout_target(self)
        failed_home_route = (
            tuple(getattr(preparation, "blockers", ()))
            == ("equipment-transaction-failed",)
            and self._equipment_transaction_session is None
            and (
                STORE_HOME in self._town_store_attempted
                or self._town_visit_ledger.unsatisfied_passes[STORE_HOME] > 0
                or self._town_visit_ledger.approach_fails[STORE_HOME] > 0
            )
        )
        if (
            launcher is None
            or not item.is_ammo
            or item.tval != launcher.ammo_tval
            or self._equipment_retired_worn_item_ids
            or "equipment-opt" in retired_town_owners
            or "equipment-txn" in retired_town_owners
            or failed_home_route
        ):
            if launcher is not None and item.is_ammo and item.tval == launcher.ammo_tval:
                target = self._ammo_procurement_target(snapshot, for_retention=True)
                if target < AMMO_CARRY_TARGET:
                    reservation = self._ammo_plan(snapshot, target, launcher).reservation(item.slot)
                    return min(baseline[0], reservation), baseline[1]
            return baseline

        plan = self._ammo_plan(snapshot, self._ammo_procurement_target(
            snapshot, for_retention=True), launcher)
        reservation = plan.reservation(item.slot)
        return reservation, "ammo:carry-plan" if reservation > 0 else None

    def _retention_reservation_baseline_detail(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> tuple[int, str | None]:
        """Return the existing reservation together with its observed branch."""
        if (item.is_digging_tool or item.is_treasure_detection_scroll) and self._opening_q1_active(snapshot):
            return item.count, "opening-q1:kit"
        if consumable_policy.drunk_now(snapshot, item):
            # Owner 2026-11-13: the "drink at once" potions are drunk, never stored.
            return item.count, "consumable:drink-not-store"
        # Owner 2026-11-20 「体力回復の薬、*体力回復*の薬、耐性の薬、魔力復活の薬、テレポートの巻物を
        # 大量に持つ」: the finale's carry while the character prepares (angband_finale).
        finale = angband_finale.retention(self, snapshot, item)
        if finale is not None:
            return finale, angband_finale.RETENTION_BRANCH
        from hengbot.me_staff_sequence import retains as staff_sequence_retains
        if staff_sequence_retains(self, snapshot, item):
            return item.count, "me-staff:absorb"
        from hengbot import me_device_policy
        if me_device_policy.absorbed_in_town(self, snapshot, item):
            # Owner 2026-11-19: a Home copy the table absorbs is absorbed in town, not shelved.
            return item.count, "me-device:absorb-in-town"
        from hengbot import sellable_artifacts
        if sellable_artifacts.carried_for_drop(self, snapshot, item):
            # Owner 2026-11-20 「アーティファクトは壊せないので捨てて帰還すること」: dropped on the
            # town floor before the departure (sellable_artifacts.town_drop_key), never shelved again.
            return item.count, sellable_artifacts.RETENTION_BRANCH
        from hengbot import zul_trip
        if zul_trip.retains(self, snapshot, item):
            return 1, "zul-trip:levitation"
        if zul_trip.retains_returning_ring(self, item):
            # Owner 2026-11-08 「旅の後に付け直す」: carried through the trip; the lent ring slot
            # returns to the target's ring (slot_lending, owner 2026-11-22 Q6).
            return 1, "zul-trip:replaced-ring"
        if slot_lending.retains_hands_return(self, snapshot, item):
            # The hands lent to a digger return to this piece (owner 2026-11-22 Q6): carried
            # while the digger holds the hand, the one verdict the Home's combat-weapon
            # withdrawal also reads (n1-a life-536 2026-11-24, the weight deposit's loop).
            return 1, slot_lending.HANDS_RETURN_BRANCH
        from hengbot.magic_eater_devices import WONDER_HOLD_LIMIT, is_staple_food, staple_food
        staple = staple_food(snapshot)
        if staple is not None and is_staple_food(item):
            # Owner 2026-10-30: the Wand of Wonder is the staple food, charged
            # or drained (the Tower recharges it): never sold, shelved or
            # destroyed -- up to the two that are enough (a wand picked up
            # unseen stacks into it; the third is surplus).
            return min(item.count, WONDER_HOLD_LIMIT), "mana-food:staple"
        from hengbot.magic_eater_devices import drained_staple_food
        if drained_staple_food(self, snapshot, item):
            # The drained staple's food in its place (magic_eater_devices).
            return item.count, "mana-food:drained-staple"
        signature = self._item_signature(item)
        obsolete_oil = item.is_oil and self._owns_usable_permanent_light(snapshot)
        capped_emergency_potion = (
            item.tval == TVAL_POTION
            and item.sval in {SV_POTION_SPEED, SV_POTION_HEALING}
        )
        purchased = 0
        if not capped_emergency_potion and not obsolete_oil:
            purchased = min(
                item.count,
                self._town_visit_purchase_quantities.get(
                    signature,
                    item.count if signature in self._town_visit_purchases else 0,
                ),
            )
            # The town end's purchase-deposit rescue released these units for
            # Home's weight deposit (owner 2026-11-15 「今回買った品を要る分だけ預ける」).
            from hengbot.departure_rescues import purchase_release
            purchased = max(0, purchased - purchase_release(self).get(signature, 0))

        target = 0
        branch = None
        matches = lambda candidate: False
        ledger = None
        strategy = (
            self._carry_procurement_strategy(
                snapshot, cache_fixed_quest_head=False
            )
            or self._quest_strategy_for_errand_or_floor(snapshot)
        )
        mining_planned = spare_gear.mining_planned(self, snapshot)
        if (
            item.tval == TVAL_POTION
            and item.aware
            and self._experience_drain_known(snapshot)
        ):
            if item.sval == SV_POTION_EXPERIENCE:
                # Drunk once no drain is left; never surplus meanwhile.
                return item.count, "experience-potion"
            if (
                item.sval == SV_POTION_RESTORE_EXP
                and self._experience_restore_wanted(snapshot)
            ):
                # Kept until drunk (policy_shop _experience_restore_wanted).
                return item.count, "experience-restore"
        if item.is_recall_rod:
            # The departure's recall read (_recall_supply_units): one rod is
            # kept on the pack, never sold, shelved or destroyed.
            return min(item.count, 1), "supply-ledger:recall-rod"
        if kept_restore := casting_stat_drain.retained_count(snapshot, item):
            # Supervisor 2026-12-05: a Magic-Eater's carried Restore Intelligence (RESERVE).
            return kept_restore, casting_stat_drain.RETENTION_BRANCH
        if kept_backlog := home_identify_backlog.retained_count(self, snapshot, item):
            # n1-a life-550 2026-12-21: the working *Identify* stack the full Home's backlog
            # took out stays carried while the backlog lasts (no withdraw-then-redeposit).
            return kept_backlog, home_identify_backlog.RETENTION_BRANCH
        if kept_away := teleport_away_carry.retained_count(snapshot, item):
            # Owner 2026-11-14 「1本持ち歩く」: the carried Teleport Other device (a rod first,
            # else the wand with the most charges) is never shelved, sold or destroyed.
            return kept_away, teleport_away_carry.RETENTION_BRANCH
        if kept_rod := deep_detection_rod.retained_count(snapshot, item):
            # Owner 2026-11-26 「50F以降は全感知のロッドを持つ」: the carried Rod of Detection.
            return kept_rod, deep_detection_rod.RETENTION_BRANCH
        if kept_staff := blind_teleport_staff.retained_count(self, snapshot, item):
            # Supervisor 2026-11-29: the carried Staff of Teleportation, the blind-usable teleport.
            return kept_staff, blind_teleport_staff.RETENTION_BRANCH
        from hengbot import realm_spell_book
        if kept_book := realm_spell_book.retained_count(self, snapshot, item):
            # Owner 2026-11-26 「盗賊は魔法を使える」: one copy of each book whose spells are cast.
            return kept_book, realm_spell_book.RETENTION_BRANCH
        from hengbot import trap_detection_scrolls
        if kept_scrolls := trap_detection_scrolls.scroll_retained_count(self, snapshot, item):
            # Supervisor 2026-12-14: the Scrolls of Detect Traps the destination's landing lacks.
            return kept_scrolls, trap_detection_scrolls.RETENTION_BRANCH
        optional_carry = quest_optional_carry.retained(self, snapshot, item)
        if optional_carry:
            return optional_carry, quest_optional_carry.RETENTION_BRANCH
        if item.tval == TVAL_POTION and item.aware and item.sval == SV_POTION_RESISTANCE:
            # resist_potion drinks from the pack: the other bought potions' carry cap.
            return min(item.count, EMERGENCY_POTION_CARRY_TARGET), "resistance-potion"
        if self._is_destruction_item(item) and destruction_means.Means(self, snapshot).retains(
            item, bool(self._required_destruction_uses(snapshot))
        ):
            # User 2026-09-23: while the intended target is 50F or deeper the
            # *Destruction* method is departure equipment, never surplus.  The
            # whole stack is reserved, so no sale, deposit or destruction
            # selector can pick it.  An empty staff is no method (owner 2026-11-28):
            # it is kept only for this stay's Tower recharge (destruction_means ``retains``).
            return item.count, "destruction-gate"
        if (
            item.known
            and item.tval == TVAL_STAFF
            and item.sval == SV_STAFF_IDENTIFY
            and (release := self._identify_staff_release_plan(snapshot))
        ):
            # User 2026-10-03: at most four carried Identify staves.  The plan
            # names how many of each stack go (fewest charges first, or the
            # emptiest one swapped for a fuller shelf staff); the rest stay, so
            # every sale/deposit path moves exactly the released quantity.
            kept = item.count - min(item.count, release.get(item.slot, 0))
            return kept, ("identify-staff-cap" if kept > 0 else None)
        if item.is_recall_scroll:
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            # The standing stock of the planned depth, less what the Home list
            # holds, stays carried while a mining run suspends its own recall
            # read (_recall_required_target 0 in mine/scavenge): n1-c life-202
            # 2026-11-12 17:13 sold all nine as overweight surplus at the full
            # Home and bought nine again on the next visit.
            standing = self._recall_target(self._planned_depth()) - sum(
                stock.count for stock in self._home_knowledge_items
                if stock.is_recall_scroll)
            target = max(
                ledger["recall"].required_departure,
                self._recall_required_target(snapshot),
                standing,
            )
            matches = lambda candidate: candidate.is_recall_scroll
            branch = "supply-ledger:recall"
        elif item.is_teleport_scroll:
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            target = ledger["teleport"].required_departure
            matches = lambda candidate: candidate.is_teleport_scroll
            branch = "supply-ledger:teleport"
        elif item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            target = ledger["cure"].required_departure
            matches = lambda candidate: (
                candidate.tval == TVAL_POTION
                and candidate.sval == SV_POTION_CURE_CRITICAL
            )
            branch = "supply-ledger:cure"
        elif item.is_oil:
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            target = ledger["oil"].required_departure
            matches = lambda candidate: candidate.is_oil
            branch = "supply-ledger:oil"
        elif self._star_remove_curse_reserve_retained(item):
            # The purchase owner stocks exactly one *Remove Curse* (pack or
            # Home, _star_remove_curse_reserve_purchase_needed) for a later
            # heavy curse; a live target reads it (_town_remove_curse_key).
            # That standing unit is never surplus, or a Home-full sale sells
            # the reserve and the owner buys it again (live 2026-10-20
            # 10:25-11:57: five 6,028-6,116 G buys sold for 1,872-1,944 G).
            # Further scrolls stay ordinary surplus.
            target = 1
            matches = self._star_remove_curse_reserve_retained
            branch = "remove-curse:reserve"
        elif (
            item.is_food
            and item.aware
            and item.sval >= FOOD_MIN_SVAL
            and snapshot.player.food_type != FOOD_TYPE_MANA
        ):
            ledger = self._supply_ledger(snapshot, self._planned_depth())
            target = ledger["food"].required_departure
            matches = lambda candidate: (
                candidate.is_food and candidate.aware and candidate.sval >= FOOD_MIN_SVAL
            )
            branch = "supply-ledger:food"
            value = food_supply.food_value(item)
            if value > 0 and target > 0:
                # The target is Rations' worth (food_supply): keep the carried
                # food, pack order first, until its nutrition covers it.
                before_value = 0
                for candidate in snapshot.inventory:
                    if candidate.slot == item.slot:
                        break
                    if matches(candidate):
                        before_value += food_supply.food_value(candidate) * candidate.count
                missing = max(0, target * food_supply.RATION_FOOD_VALUE - before_value)
                reservation = min(item.count, -(-missing // value))
                return reservation, branch if reservation > 0 else None
        elif (item.is_lantern and self._planned_depth() >= 2
              and not self._owns_usable_permanent_light(snapshot)):
            # The ordinary departure gate still requires a lantern when an
            # optimized ego torch is worn. Keep its one carried source rather
            # than staging it at Home and recreating the same shortage.
            target = int(not any(worn.is_lantern for worn in snapshot.equipment))
            matches = lambda candidate: candidate.is_lantern
            branch = "light:departure-lantern"
        elif item.is_torch:
            if not item.known or item.fuel <= 0:
                return 0, None
            target, _ = self._torch_carry_requirement(snapshot, item, strategy)
            matches = lambda candidate: (
                candidate.is_torch and candidate.known and candidate.fuel > 0
            )
            branch = "torch-carry"
        elif (
            potion_target := self._carry_strategy_potion_target(
                snapshot, item, strategy
            )
        ) is not None:
            target, branch = potion_target
            kin = self._carry_strategy_potion_kin(item, strategy)
            matches = lambda candidate: (
                candidate.tval == TVAL_POTION
                and candidate.sval in kin
            )
        elif item.is_ammo:
            launcher = self._equipped_launcher(snapshot)
            quest_target = (
                self._quest_carry_target_for_item(
                    snapshot, item, strategy.required_force
                )
                if strategy is not None
                else None
            )
            if (
                launcher is not None
                and item.tval != launcher.ammo_tval
                and quest_target is None
            ):
                # Carry one ranged system.  Quest force requirements follow the
                # selected launcher.  A fixed-quest reservation takes precedence:
                # town preparation may intentionally carry bolts while a sling is
                # still equipped, before the quest crossbow is wielded.
                return 0, None
            if launcher is not None and item.tval == launcher.ammo_tval:
                retained_slots = self._retained_ammo_slots(
                    snapshot, launcher.ammo_tval
                )
                if item.slot not in retained_slots:
                    # The two-slot ceiling is stronger than a quest's aggregate
                    # ammo target.  Otherwise the force reservation below simply
                    # re-reserves every tiny enchanted stack we rejected here.
                    return 0, None
                target = AMMO_CARRY_TARGET
                matches = lambda candidate: (
                    candidate.tval == launcher.ammo_tval
                    and candidate.slot in retained_slots
                )
                branch = "retained-ammo"
        elif item.is_launcher:
            launcher = self._equipped_launcher(snapshot)
            quest_target = (
                self._quest_carry_target_for_item(
                    snapshot, item, strategy.required_force
                )
                if strategy is not None
                else None
            )
            if (
                launcher is not None
                and item.ammo_tval is not None
                and item.ammo_tval != launcher.ammo_tval
                and quest_target is None
            ):
                return 0, None
        # Keep this predicate identical to _next_required_store_type's town-cycle
        # trigger.  That router can activate fundraising later in the same visit,
        # after Home has already asked this retention authority what may be stashed.
        elif item.is_treasure_detection_scroll and mining_planned:
            target = mining_oil_sale.kept_scrolls(
                self, snapshot, item, self._mining_detection_stock_target(snapshot))
            matches = lambda candidate: candidate.is_treasure_detection_scroll
            branch = "mining:detection"
        elif item.is_digging_tool and mining_planned:
            pack_diggers = [it for it in snapshot.inventory if it.is_digging_tool]
            equipped_count = sum(
                1 for equipped in snapshot.equipment if equipped.is_digging_tool
            )
            if item.count > 1 and any(
                candidate is not item
                and self._digging_tool_sale_quality(candidate)
                > self._digging_tool_sale_quality(item)
                for candidate in (*snapshot.equipment, *snapshot.inventory)
                if candidate.is_digging_tool
            ):
                return 0, None
            keep_slots = {
                candidate.slot
                for candidate in sorted(
                    pack_diggers,
                    key=lambda it: (
                        it.pval,
                        int(it.is_artifact),
                        int(it.is_ego),
                        it.sval,
                    ),
                    reverse=True,
                )[: max(0, 2 - equipped_count)]
            }
            return (
                (item.count, "mining:digging-tool")
                if item.slot in keep_slots
                else (0, None)
            )
        elif (snapshot.player.food_type == FOOD_TYPE_MANA and item.is_wand_staff
              # With the staple carried other devices are no food (owner
              # 2026-10-30); they keep only their ordinary authorities below.
              and staple is None):
            # Charged devices are MANA food; Identify charges below the casting
            # floor are reserved for identification rather than edible surplus.
            if (
                item.known
                and item.charges > 0
                and item.slot == self._device_food_reserve_slot(snapshot)
            ):
                # Owner 2026-11-17: a Stone to Mud stack is food up to the
                # five wands the carry keeps (stone_to_mud_carry).
                kept = stone_to_mud_carry.stone_to_mud_kept(snapshot, item, item.count)
                return kept, "mana-device" if kept > 0 else None
            if (
                item.known
                and item.charges > 0
                # Identify staves keep their own carry authority (the
                # identify-staff-cap branch and its surplus selector).
                and not (
                    item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
                )
            ):
                # The MANA food target of the supply ledger (the tail:mana-food
                # purchase rung) is charges AND devices, met by carried items
                # (user 2026-09-17).  Allocate it from the reserve device down
                # in descending charges: a device stays while the devices
                # ranked before it leave the ledger short, so the low-charge
                # devices are the surplus once the target is met.  A Home
                # stack is probed as an extra slot, so the pack-only reserve
                # slot never covered it (live 2026-10-20 10:48-10:56: a 471 G
                # Treasure Detection staff beside one 4-charge wand was
                # deposited and sold for 152 G, and the short ledger bought
                # again).
                reserve_slot = self._device_food_reserve_slot(snapshot)
                # The reserve device and the Identify staves (kept by their
                # own authority, and food the ledger counts) are carried
                # whatever this branch says, so they rank first (recorded
                # 2026-09-25 Outpost: a 6-charge Curing staff ranked before a
                # 5-charge Identify staff was kept although the ledger stood
                # at 18 of 15 charges without it).  An item asked about
                # outside the pack ranks by its own charges after the pack
                # stacks of equal charges.
                rank = lambda candidate, index: (
                    candidate.slot != reserve_slot
                    and not (candidate.tval == TVAL_STAFF
                             and candidate.sval == SV_STAFF_IDENTIFY),
                    -candidate.charges, index,
                )
                position = next((
                    index for index, candidate in enumerate(snapshot.inventory)
                    if candidate.slot == item.slot
                ), len(snapshot.inventory))
                preceding = replace(snapshot, inventory=tuple(
                    candidate
                    for index, candidate in enumerate(snapshot.inventory)
                    if rank(candidate, index) < rank(item, position)
                ))
                food = self._supply_ledger(snapshot, self._planned_depth())["food"]
                if (
                    self._count_mana_food_uses(preceding) < food.required_departure
                    or self._count_mana_food_devices(preceding)
                    < MANA_FOOD_DEVICE_TARGET
                ):
                    kept = stone_to_mud_carry.stone_to_mud_kept(snapshot, item, item.count)
                    return kept, "supply-ledger:mana-food" if kept > 0 else None

        if item.tval == TVAL_WAND and item.sval == SV_WAND_STONE_TO_MUD:
            # User 2026-10-20: every Stone to Mud wand is kept, picked up or
            # bought, charged or empty -- the recharge facility recharges by
            # the number of wands, so they are never sold, destroyed or
            # offered to the Home-full relief.  The MANA branch above keeps
            # its own labels; whatever it leaves falls here, not to surplus.
            # Owner 2026-11-07 「岩石溶解の全部持つ決まりは、取り込む分だけ外す。」:
            # a carried wand the Magic-Eater's staff sequence absorbs is held
            # by the sequence instead (``me-staff:absorb`` at the top of this
            # function), up to the 'G' that takes it.
            # Owner 2026-11-17 「戦士は岩石溶解を5本だけ持てばいい。」: every other
            # class keeps five wands (stone_to_mud_carry); the rest is surplus.
            kept = stone_to_mud_carry.stone_to_mud_kept(snapshot, item, item.count)
            return kept, "utility:stone-to-mud" if kept > 0 else None

        if strategy is not None:
            force = strategy.required_force
            carry_target = self._quest_carry_target_for_item(snapshot, item, force)
            if carry_target is not None:
                carry_name, _, required = carry_target
                matches = lambda candidate: (
                    (candidate_target := self._quest_carry_target_for_item(
                        snapshot, candidate, force
                    )) is not None
                    and candidate_target[0] == carry_name
                )
                equipped = sum(
                    candidate.count
                    for candidate in snapshot.equipment
                    if item.is_launcher and matches(candidate)
                )
                target = max(target, required - equipped)
                branch = f"carry-strategy:{carry_name}"
        if target <= 0:
            return (
                (purchased, "visit-purchase") if purchased > 0 else (0, None)
            )
        before = 0
        for candidate in snapshot.inventory:
            if candidate.slot == item.slot:
                break
            if matches(candidate):
                before += candidate.count
        ledger_reservation = min(item.count, max(0, target - before))
        purchased_still_needed = min(purchased, ledger_reservation)
        reservation = max(ledger_reservation, purchased_still_needed)
        return reservation, (branch or "unlabelled") if reservation > 0 else None

    def _carry_town_visit_purchases_across_restart(
        self, snapshot: Snapshot, first_board: bool,
    ) -> None:
        """Keep this town visit's observed purchases beside the decision log.

        The ``visit-purchase`` retention protects what this visit bought, but
        it lived only in the process: a bot restart inside the same visit
        forgot it before the purchase's own plan was rebuilt (live soak
        2026-10-20 13:57:03 six Treasure Detection scrolls bought for the
        identify-staff stockout mining plan; the 13:57:25 restart started a
        fresh policy with no fundraising mode, and the Home-full relief sold
        them at 13:58:27, before the same plan re-armed at 13:58:56).  The
        first board of a process restores the record of the previous one only
        on the same town floor at a later turn (the game does not advance
        between the two processes); any other board rewrites the record.
        """
        path = getattr(self, "_town_visit_purchase_path", None)
        if path is None:
            return
        if first_board:
            try:
                record = json.loads(Path(path).read_text(encoding="utf-8"))
                floor_key = tuple(record["floor"])
                turn = int(record["turn"])
                purchases = [
                    (tuple(signature), quantity)
                    for signature, quantity in record["purchases"]
                ]
            except (OSError, ValueError, KeyError, TypeError):
                purchases = []
            else:
                if (not snapshot.in_town or floor_key != tuple(snapshot.floor_key)
                        or snapshot.turn < turn):
                    purchases = []
            for signature, quantity in purchases:
                self._town_visit_purchases.add(signature)
                if quantity is not None:
                    self._town_visit_purchase_quantities[signature] = int(quantity)
        state = [
            [list(signature), self._town_visit_purchase_quantities.get(signature)]
            for signature in sorted(self._town_visit_purchases)
        ]
        if not first_board and state == getattr(
            self, "_town_visit_purchase_record", None
        ):
            return
        self._town_visit_purchase_record = state
        record = {"floor": list(snapshot.floor_key), "turn": snapshot.turn,
                  "purchases": state}
        try:
            Path(path).write_text(json.dumps(record, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
        except OSError:
            pass

    @staticmethod
    def _star_remove_curse_reserve_retained(item: InventoryItem) -> bool:
        """Whether ``item`` is a scroll the one-scroll reserve may keep."""
        return (
            item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
            and item.aware
        )

    def retention_reservation_state(self, snapshot: Snapshot) -> dict[str, object]:
        """Describe pack retention and an active deposit collision, read-only."""
        reservations = []
        by_signature = {}
        for item in snapshot.inventory:
            reservation, branch = self._retention_reservation_detail(snapshot, item)
            if reservation <= 0:
                continue
            signature = self._item_signature(item)
            by_signature[signature] = branch
            reservations.append({
                "signature": signature,
                "tval": item.tval,
                "sval": item.sval,
                "count": item.count,
                "reservation": reservation,
                "branch": branch,
            })

        conflict = None
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if action is not None and action.kind == "deposit":
            current = next((
                item for item in snapshot.inventory
                if item.is_equipment
                and equipment_identity(item) == action.item_identity
            ), None)
            signature = self._item_signature(current) if current is not None else None
            conflict = {
                "session_deposit_identity": action.item_identity,
                "in_keep_set": signature in by_signature if signature is not None else False,
                "reserving_branch": by_signature.get(signature),
            }
        return {
            "retention_reservations": reservations,
            "deposit_keep_conflict": conflict,
        }

    def _retention_surplus(self, snapshot: Snapshot, item: InventoryItem) -> int:
        return reservation_query_memo(
            self,
            "retention-surplus",
            snapshot,
            item,
            lambda: self._compute_retention_surplus(snapshot, item),
        )

    def _compute_retention_surplus(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> int:
        """Compute the live surplus on a miss in the current need query."""
        if self._equipment_transaction_owns_item(item):
            return 0
        return max(0, item.count - self._retention_reservation(snapshot, item))

    def _entire_stack_is_surplus(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """Return whether a whole-stack operation may consume this item."""
        return item.count > 0 and self._retention_surplus(snapshot, item) == item.count

    @staticmethod
    def _inventory_weight_limit(snapshot: Snapshot) -> int | None:
        if not snapshot.player.stat_index:
            return None
        strength_index = max(
            0, min(snapshot.player.stat_index[0], len(ADJ_STR_WEIGHT_LIMIT) - 1)
        )
        limit = ADJ_STR_WEIGHT_LIMIT[strength_index] * 50
        if snapshot.player.class_id == PLAYER_CLASS_BERSERKER:
            limit = limit * 3 // 2
        return limit

    def _weight_deposit_limit(self, snapshot: Snapshot) -> int | None:
        """The pack weight above which the Home weight deposit sheds (``_inventory_overweight``)."""
        # Owner 2026-11-20 「減速後加速+25を超えていれば重量過多を許可する」 (angband_finale).
        limit = angband_finale.weight_limit(self, snapshot, self._inventory_weight_limit(snapshot))
        # This visit's waiver when the relief had nothing legal left (overweight_departure).
        return overweight_departure.limit(self, snapshot, limit)

    def _inventory_overweight(self, snapshot: Snapshot) -> bool:
        limit = self._weight_deposit_limit(snapshot)
        return limit is not None and self._inventory_weight(snapshot) > limit

    def _ammo_procurement_target(
        self, snapshot: Snapshot, item=None, *, for_retention: bool = False
    ) -> int:
        """Normal dives carry only the launcher ammunition that fits the kit.

        Quest force accounting keeps its existing fixed target. No visit latch
        is needed: Home deposits remain excluded by the observed carried weight.

        Owner 2026-11-18 「射撃威力が100ダメージ/ターンを下回る場合は矢も持たない」: the
        Magic-Eater planning a 50F+ dive with weaker shooting carries none
        (me_deep_launcher.ammo_unneeded), and of a stronger kit only its strong
        rounds: a weak stack's target is 0 and the target is no more than the
        strong rounds carried (me_deep_launcher ``weak_round``; n1-c life-222
        2026-11-26: one 143/turn Home stack kept the plain 67/turn arrows bought
        to 99 every visit and fired at 95F).
        """
        launcher = self._equipped_launcher(snapshot)
        if launcher is None:
            return AMMO_CARRY_TARGET
        if me_deep_launcher.ammo_unneeded(self, snapshot):
            return 0
        if not me_deep_launcher.judged(self, snapshot):
            target = self._ammo_carry_target(snapshot, item, for_retention=for_retention)
        elif item is not None and me_deep_launcher.weak_round(self, snapshot, item):
            return 0
        else:
            target = min(self._ammo_carry_target(snapshot, item, for_retention=for_retention),
                         self._count_matching_ammo(snapshot))
        best = realm_attack_spells.sole_stack(self, snapshot, launcher)
        if best is not None and (
                item is None or realm_attack_spells.no_better_than_plain(launcher, item)):
            # Owner 2026-12-28 「本当に矢は要るのか？」: the attack spells answer where the plain
            # rounds did, so the target is the best stack's rounds.
            target = min(target, best.count)
        if not for_retention and snapshot.in_town and (
                self._overweight_surplus_sold_ammo(snapshot) or finale_prep.packed(self)):
            # The visit's weight relief already trimmed the rounds (``_overweight_surplus_sold``):
            # every take and purchase reads the carried count as the target for the rest of the
            # visit, so nothing brings the sold rounds back for the relief to sell again
            # (n1-b life-437 2026-12-08, town:blocked:overweight-surplus-rebuy-loop).  The same
            # while the finale's pack gives its room to the supplies (finale_prep ``packed``): the
            # rounds are among what the tidy step deposits.
            target = min(target, self._count_matching_ammo(snapshot))
        return target

    def _ammo_carry_target(
        self, snapshot: Snapshot, item=None, *, for_retention: bool = False
    ) -> int:
        """``_ammo_procurement_target`` before the 50F+ Magic-Eater's rules: the fixed target,
        or the plan's rounds that fit the weight limit."""
        launcher = self._equipped_launcher(snapshot)
        if snapshot.floor_key[2] != 0:
            return AMMO_CARRY_TARGET
        limit = self._inventory_weight_limit(snapshot)
        if limit is None:
            return AMMO_CARRY_TARGET
        if for_retention and not self._inventory_overweight(snapshot):
            return AMMO_CARRY_TARGET
        plan = self._ammo_plan(snapshot, AMMO_CARRY_TARGET, launcher)
        kept = [(next(i for i in snapshot.inventory if i.slot == slot), count)
                for slot, count in plan.reservations]
        weight = self._inventory_weight(snapshot)
        if not for_retention and not self._inventory_overweight(snapshot):
            # The fit the weight relief keeps (the retention branch below):
            # the ordinary surplus it would shed before any ammunition does
            # not crowd the rounds out.  An overweight pack sheds first and
            # asks again.  n1-b life-354 2026-11-09: an unreserved second
            # breach digger (200) held the Home bolts at Home (1645/1700,
            # take of 18), and the Q2 carry of 99 never filled.
            weight -= self._ordinary_weight_relief_surplus(snapshot)
        if not for_retention:
            # The visit's mandatory purchases still to make keep their weight
            # (town_pack_budget ``pending_purchases``, the one answer the Home
            # takes read): the take fills only the room they leave, so the
            # load after them is the one the overweight retention below keeps.
            # n1-b life-431 2026-12-06 00:52: bolts taken to 1249/1250 before
            # the ration (1.0 lb) and the Cure Critical Wounds (0.4 lb) were
            # bought; each purchase put the pack over, the overweight sale
            # sold the bolts the take had brought, the take brought them
            # again, and the visit stopped town:blocked:overweight-surplus-rebuy-loop.
            weight += (pending_purchases(self, snapshot) or (0, 0))[1]
            # The rounds the plan leaves out go Home (me_deep_launcher ``weak_round``): their
            # weight does not crowd the kept rounds out (the retention branch below sheds
            # every unreserved round of the type the same way).
            weight -= sum(
                max(0, i.weight) * i.count
                for i in snapshot.inventory
                if i.tval == launcher.ammo_tval and i.count > 0
                and plan.reservation(i.slot) == 0
                and me_deep_launcher.weak_round(self, snapshot, i)
            )
        if for_retention:
            # Ordinary retention surplus goes first; ammunition clears only
            # the residual overload, rather than displacing the other excess.
            weight -= sum(
                max(0, i.weight) * self._retention_surplus(snapshot, i)
                for i in self._weight_relief_selection(
                    snapshot, include_ammo=False, plan=False).deposits
            )
            # The ordinary two-stack plan already releases excess ammunition.
            # Remove that excess before asking whether its reserved ammunition
            # must also shrink; otherwise surplus bolts displace needed bolts.
            weight -= sum(
                max(0, i.weight) * max(0, i.count - plan.reservation(i.slot))
                for i in snapshot.inventory
                if i.tval == launcher.ammo_tval
            )
        room = limit - weight + sum(max(0, i.weight) * n for i, n in kept)
        count = 0
        for pack, quantity in kept:
            fitting = quantity if pack.weight <= 0 else min(
                quantity, max(0, room) // pack.weight)
            count += fitting
            room -= fitting * max(0, pack.weight)
        unit_weight = (max(0, item.weight) if item is not None else 0) or (
            max(0, kept[-1][0].weight) if kept else 0)
        if unit_weight <= 0:
            return AMMO_CARRY_TARGET
        return min(AMMO_CARRY_TARGET, count + max(0, room) // unit_weight)

    def _ordinary_weight_relief_surplus(self, snapshot: Snapshot) -> int:
        """Weight of the non-ammunition surplus the weight relief deposits first.

        The deposit candidates of ``_weight_deposit_candidates`` without
        ammunition, as if the pack were over the limit (the procurement fit
        asks what an added round would make the relief shed).  A nested ask
        from inside that selection answers 0.
        """
        if getattr(self, "_ordinary_weight_relief_surplus_active", False):
            return 0
        return reservation_query_memo(
            self, "ordinary-weight-relief-surplus", snapshot, None,
            lambda: self._compute_ordinary_weight_relief_surplus(snapshot))

    def _compute_ordinary_weight_relief_surplus(self, snapshot: Snapshot) -> int:
        """Sum the surplus weight on a memo miss (the nested-ask guard set)."""
        self._ordinary_weight_relief_surplus_active = True
        try:
            return sum(
                max(0, item.weight) * self._retention_surplus(snapshot, item)
                for item in self._weight_relief_selection(
                    snapshot, include_ammo=False, plan=False,
                    assume_overweight=True).deposits
            )
        finally:
            self._ordinary_weight_relief_surplus_active = False

    def _identify_staff_take_overloads(self, snapshot: Snapshot, item, quantity: int = 1) -> bool:
        """An Identify staff Home take that would put the pack over the limit."""
        return (item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
                and not pack_weight_answer.weight_addition_admitted(
                    self, snapshot, item, quantity=quantity))

    def _weight_deposit_candidates(
        self, snapshot: Snapshot, *, include_ammo: bool = True,
        assume_overweight: bool = False,
    ) -> list[InventoryItem]:
        return self._weight_deposit_holds(
            snapshot, include_ammo=include_ammo,
            assume_overweight=assume_overweight)[0]

    def _weight_deposit_holds(
        self, snapshot: Snapshot, *, include_ammo: bool = True,
        assume_overweight: bool = False,
    ) -> tuple[list[InventoryItem], dict[str, str]]:
        """The Home weight deposits, and why each other carried item is held.

        One rule names both: a carried item is a deposit candidate exactly
        when no hold below applies to it, and the first hold that applies is
        the reason the weight relief records for it (owner 2026-10-10: always
        record the retention reasons; n1-a life-522 2026-11-14 16:34 recorded
        None for the Identify staves and for the two weapons the equipment
        transaction was taking to Home).
        """
        if self._equipment_mutation.state.name != "IDLE":
            return [], {item.slot: "equipment-mutation" for item in snapshot.inventory}
        if not (assume_overweight or self._inventory_overweight(snapshot)):
            return [], {}

        blocking_categories = {
            spec.category
            for spec in self._town_need_registry()
            if spec.departure_blocking
        }
        # A charge-based ability has no per-stack retention target. Ask its
        # existing supply-preserving surplus selector instead of protecting
        # every Identify staff merely because its category blocks departure.
        surplus_identify_staff = self._find_surplus_identify_staff(
            snapshot, for_weight_overload=True
        )
        # A Home identification withdrawal owns the pending identification
        # work until its usable source has been consumed. Do not retire its
        # identification supply as weight surplus during that handoff.
        if any(
            self._identification_flow_owns(item)
            and self._carried_identification_source(
                snapshot,
                full=bool(item.known and item_requires_full_identification(item)
                          and not item.fully_known),
                reservation_target=self._item_signature(item),
            ) is not None
            for item in snapshot.inventory
        ):
            surplus_identify_staff = None

        def required_supply_categories(item: InventoryItem) -> set[str]:
            # The kit the weight keeps is one answer for the relief and every acquisition
            # (pack_weight_answer ``weight_kit_categories``); the relief adds the carried quest
            # force below and drops a digger the mining plan does not reserve.
            categories = pack_weight_answer.weight_kit_categories(self, snapshot, item)
            # A digger beyond the ones the mining plan keeps is plain surplus; the ammunition
            # fit must count it as shed.
            if ("fundraising-digger" in categories
                    and self._retention_reservation(snapshot, item) <= 0):
                categories.discard("fundraising-digger")
            strategy = (
                self._carry_procurement_strategy(snapshot)
                or self._quest_strategy_for_errand_or_floor(snapshot)
            )
            if (
                strategy is not None
                and self._quest_carry_target_for_item(
                    snapshot, item, strategy.required_force
                ) is not None
                # The carry keeps what its retention reserves for it (the
                # ``carry-strategy`` branch, same strategy); a copy beyond the
                # required count is surplus.  n1-b life-354 2026-11-09: the
                # second breach digger (Q2 wall_breach 1, reserved 0) stayed
                # while the weight relief shed the Q2 bolts instead.
                and str(self._retention_reservation_detail(snapshot, item)[1]
                        or "").startswith("carry-strategy:")
            ):
                categories.update(
                    category
                    for category in blocking_categories
                    if category.startswith("quest-")
                )
            return categories & blocking_categories

        def required_supply(item: InventoryItem) -> bool:
            return bool(required_supply_categories(item))

        def unreserved_required_supply(item: InventoryItem) -> bool:
            # Reserved only as "bought this visit" is no carry target: that
            # protects the bought quantity, it does not make the rest of the
            # stack spare (n1-a life-482 2026-11-05: 1 of 2 Identify staves
            # went back to Home per trip while the reserve owner took it again).
            return (
                required_supply(item)
                and self._retention_reservation_detail(snapshot, item)[1]
                in (None, "visit-purchase")
                and item != surplus_identify_staff
                # Owner 2026-11-12: a worn light crossbow releases every torch.
                and not (item.is_torch and torch_release.released(self, snapshot))
            )

        # The deposit order puts a digger first only when no mining set is open or about to open:
        # the same "kit needed now" the holds above read (spare_gear ``mining_planned``), so a
        # poor town's digger is not deposited ahead of plain surplus while the acquisition keeps it.
        mining_planned = spare_gear.mining_planned(self, snapshot)

        def hold(item: InventoryItem) -> str | None:
            """The first reason ``item`` is no Home weight deposit, or None."""
            if self._retention_surplus(snapshot, item) <= 0:
                # The record names the reservation's branch first
                # (_weight_relief_selection's ``retained``).
                return ("equipment-transaction"
                        if self._equipment_transaction_owns_item(item) else "reserved")
            if home_round_trip.deposit_refused(self, item, snapshot):
                # A stack this visit took out of the Home is not put back (home_round_trip):
                # the relief's route and the Home page's deposit read the same refusal here,
                # never a pack re-weighed without it (``_find_home_deposit``).
                return home_round_trip.HOLD
            if self._junk_class(snapshot, item) is not None:
                return "junk"
            if (self._identification_flow_owns(item)
                    and self._carried_identification_source(
                        snapshot,
                        full=bool(item.known and item_requires_full_identification(item)
                                  and not item.fully_known),
                        reservation_target=self._item_signature(item)) is not None):
                return "identification-flow"
            if unreserved_required_supply(item):
                return "required-supply:" + ",".join(sorted(required_supply_categories(item)))
            if item.is_bounty:
                return "bounty"
            if self._is_wanted_jewelry(snapshot, item):
                return "wanted-jewelry"
            signature = self._item_signature(item)
            if signature in self._home_rejected_deposits:
                return "home-rejected-deposit"
            if signature in self._home_pending_batch or item.slot == self._home_pending_slot:
                return "home-pending-take"
            if item.slot == self._pending_disposal_slot:
                return "pending-disposal"
            return None

        holds: dict[str, str] = {}
        candidates = []
        for item in snapshot.inventory:
            if not (include_ammo or not item.is_ammo) or item.weight <= 0:
                continue
            reason = hold(item)
            if reason is None:
                candidates.append(item)
            else:
                holds[item.slot] = reason
        launcher = self._equipped_launcher(snapshot)
        ordinary = [item for item in candidates
                    if launcher is None or item.tval != launcher.ammo_tval]
        if ordinary:
            holds.update((item.slot, "ammo-after-ordinary-surplus")
                         for item in candidates if item not in ordinary)
            candidates = ordinary
        def priority(item: InventoryItem) -> tuple[int, int, str]:
            category = (
                0 if item.is_equipment and item.is_cursed
                else 1 if item.is_digging_tool and not mining_planned
                else 3 if required_supply(item) else 2
            )
            return category, -item.weight * self._retention_surplus(snapshot, item), item.slot

        available = []
        for item in candidates:
            verdict = reservation_verdict(self, snapshot, item, "home-visit", "weight-deposit")
            if verdict.owner is None:
                available.append(item)
            elif self._equipment_transaction_deposit_owns_item(item):
                # The transaction takes it to Home itself (a pending owner).
                holds[item.slot] = "equipment-transaction:deposit"
            else:
                holds[item.slot] = f"reserved:{verdict.owner}"
        return sorted(available, key=priority), holds

    def _weight_relief_selection(
        self, snapshot: Snapshot, *, include_ammo: bool = True, plan: bool = True,
        assume_overweight: bool = False,
    ) -> WeightRelief:
        """Select what every town site sheds to get under the weight limit.

        ``plan=False`` returns only the Home deposit order (the retention
        callers need no route).  The sale/destroy order is the Home-full one.
        ``assume_overweight`` (with ``plan=False``) asks what the relief
        would deposit once an addition put the pack over the limit.
        """
        limit = self._inventory_weight_limit(snapshot)
        weight = self._inventory_weight(snapshot)
        excess = 0 if limit is None else weight - limit
        # The overweight test is the one the deposit candidates own.
        if not (assume_overweight and not plan) and not self._inventory_overweight(snapshot):
            return WeightRelief(weight, limit, 0, (), (), False, "none", ())
        deposits, holds = self._weight_deposit_holds(
            snapshot, include_ammo=include_ammo,
            assume_overweight=assume_overweight and not plan)
        deposits = tuple(deposits)
        if not plan:
            return WeightRelief(weight, limit, excess, deposits, (), False,
                                "unplanned", ())
        # An already active physical Home visit keeps its installed budget.
        # Historical passes under equipment work's larger bound must not
        # retire it when the current work limit shrinks. An idle visit still
        # obeys the ordinary pass bound, even after a need re-arms its block.
        ledger = self._town_visit_ledger
        home_visit = self._home_visit
        home = (
            self._home_available(snapshot)
            and not self._town_store_blocked_under_applicable_bound(
                STORE_HOME, need="weight-overload")
            and (home_visit is None
                 or home_visit.attempts_used < home_visit.attempt_limit)
            and ((self._home_unsatisfied_passes() < self._town_store_visit_limit(STORE_HOME)
                  and ledger.approach_fails[STORE_HOME] < self._town_store_visit_limit(STORE_HOME))
                 or (home_visit is not None and home_visit.active))
        )
        # A free Home slot is an observation (page or capacity fact), never
        # the absence of a "full" fact.
        store = snapshot.store
        if (store is not None and store.store_type == STORE_HOME
                and isinstance(store.stock_num, int)
                and isinstance(store.capacity, int) and store.capacity > 0):
            home_capacity_known = True
            home_room = home and store.stock_num < store.capacity
        else:
            fact = self._home_capacity_fact()
            home_capacity_known = fact is not None
            home_room = bool(home and home_capacity_known and fact[0] < fact[1])
        surplus = tuple(self._overweight_surplus_candidates(snapshot))
        shed = {item.slot for item in deposits} | {entry[2].slot for entry in surplus}
        # A held item whose owner is still taking it out of the pack (the
        # equipment transaction's own Home deposit into a Home with room) or
        # still identifying it with a carried source (it is kept, deposited
        # or sold once identified) is no retained weight: its owner goes
        # first and the relief asks again on the board after (owner
        # 2026-11-04 「使わない装備を持ったまま出発しない・自宅に仕舞う」).  n1-a
        # life-522 2026-11-14 16:34: the transaction's deposits of two
        # weapons and the *Identify* of two more were read as retained-only
        # and the visit stopped over the limit.
        session = self._equipment_transaction_session
        transaction_deposits = (session is not None and session.executable
                                and not self._home_is_full(snapshot))
        owner_pending = any(
            item.weight > 0 and item.slot not in shed
            and ((holds.get(item.slot) == "identification-flow"
                  and self._identification_acts_on(snapshot, item))
                 or (transaction_deposits
                     and self._equipment_transaction_deposit_owns_item(item)))
            for item in snapshot.inventory)
        if deposits and home_room:
            route = "deposit"
        elif owner_pending:
            route = "owner-pending"
        elif deposits and home and not home_capacity_known and relief_of(self) is None:
            # Observe unknown capacity before opening another route. A pending
            # full-Home relief already owns that observation and stays intact.
            route = "home-relief"
        elif sum(item.weight * count for _, _, item, count, _ in surplus) >= excess:
            route = "sell-or-destroy"
        elif deposits:
            # Exhausting Home's route does not turn its remaining deposit
            # candidates into retained items. Keep the unreachable terminal
            # when legal shedding cannot clear the excess on this board.
            route = "home-relief" if home else "home-unreachable"
        else:
            route = "retained-only"
        retained = tuple(
            (item.slot, item.name, max(0, item.weight) * max(1, item.count),
             self._retention_reservation_detail(snapshot, item)[1]
             or holds.get(item.slot)
             or ("identification-flow" if self._identification_flow_owns(item)
                 else None))
            for item in snapshot.inventory
            if item.weight > 0 and item.slot not in shed
        )
        return WeightRelief(weight, limit, excess, deposits, surplus, home_room,
                            route, retained)

    def _identification_acts_on(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """Whether the identification identifies this carried item now.

        The carried target's own rule (town_terminal.carried_identification_target
        skips a deferred or unidentifiable item) and its source tier
        (item_fate.can_identify_now: a known item takes *Identify*).
        """
        signature = self._item_signature(item)
        return (signature not in self._deferred_home_items
                and signature not in self._unidentifiable_sigs
                and signature not in self._town_unidentifiable_carried_sigs
                and item_fate.can_identify_now(self, snapshot, item))

    def _release_home_full_relief_for_weight(
        self, snapshot: Snapshot, weight_relief: WeightRelief | None,
    ) -> bool:
        """Release a Home-full relief whose full Home now has a free slot.

        The relief reclaims stack slots in a full Home and hides every Home
        deposit while it is pending.  When the selector deposits the carried
        surplus (a free slot is observed) and no take is in flight, the
        relief's premise is gone (live 2026-10-21 05:00, Home 239/240,
        1761 > 1750: the pending relief hid the weight deposit; n1-c life-130
        2026-11-04 20:27, 238/240 after two sales of eight, stopped over the
        limit).  A relief with a ware in flight keeps it (C4-A 2026-10-20
        one-shot sale).
        """
        relief = relief_of(self)
        if (weight_relief is None or weight_relief.route != "deposit"
                or relief is None or relief.sale is not None
                or relief.withdrawn
                # The cap tidy's batch and the sweep's are sold before anything is shelved again
                # (n1-b life-476 2027-01-01: the cash sale's 5 staffs, 25 lb, went straight back).
                or ((relief.cap or relief.sweep) and relief.carried)):
            return False
        self._home_full_relief = None
        self._home_full_retry_deposits = None
        return True

    def _overweight_home_deposit(self, snapshot: Snapshot) -> InventoryItem | None:
        candidates = list(self._weight_relief_selection(snapshot, plan=False).deposits)
        excess = (
            self._inventory_weight(snapshot)
            - (self._inventory_weight_limit(snapshot) or 0)
        )
        clears = [
            item for item in candidates
            if item.weight * self._retention_surplus(snapshot, item) >= excess
        ]
        return next(iter(clears or candidates), None)

    def _home_reserve_deposit_item(self, item: InventoryItem) -> bool:
        return (
            item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
            and self._star_remove_curse_reserve_deposit_pending
            and self._star_remove_curse_reserve_deposit_inflight is None
            and not self._star_remove_curse_reserve_withdraw_pending
        )

    def _home_deposit_quantity(self, snapshot: Snapshot, item: InventoryItem) -> int:
        if finale_prep.tidy_releases(self, snapshot, item):
            return item.count  # the melee finale's tidy step: the whole stack (finale_prep)
        if departure_shed.releases_item(self, snapshot, item):
            return item.count  # the pack's room: a stack this dive can do without
        # This purchase belongs in Home's one-scroll reserve. Ordinary pack
        # retention protects recent purchases from sale/disposal, but must not
        # block the explicitly owned reserve transfer that selected this item.
        if self._home_reserve_deposit_item(item):
            return min(item.count, 1)
        if realm_spell_book.shelved(self, snapshot, item):
            return item.count  # kept from every sale and destroy, not from the shelf
        # A staff stage 1 keeps at Home (me_staff_sequence.stows) goes whole
        # when only the sequence's own absorption hold keeps it; that hold
        # still keeps it from every sale and destroy.  Any other reservation
        # (the mana food) keeps its count.
        from hengbot.me_staff_sequence import stows as staff_sequence_stows
        if staff_sequence_stows(self, snapshot, item):
            _reserved, branch = self._retention_reservation_baseline_detail(snapshot, item)
            if branch in (None, "me-staff:absorb"):
                return item.count
        return min(item.count, self._retention_surplus(snapshot, item))

    def _home_deposit_units(self, snapshot: Snapshot, item: InventoryItem) -> int:
        """How many of the pack stack ``item`` the Home deposit shelves: its candidate and quantity.

        The one answer of what the pack keeps for the departure that the Home takes and the
        optional purchases also read (pack_carry ``kept_units``).
        """
        if not self._home_deposit_candidate(item, snapshot):
            return 0
        return min(item.count, self._home_deposit_quantity(snapshot, item))

    def _identification_waiting_deposit(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> bool:
        """Carried equipment or device whose identification cannot happen this visit.

        Owner 2026-10-31: 「鑑定待ちの装備は預ける　極力持ち歩かない」, and
        2026-11-01 「魔法道具も自宅に預ける」 for unknown rods, wands and staves
        (``_identification_waiting_item``; n1-b life-284).  An
        identification-flow candidate whose source (Identify for an unknown
        item, *Identify* for a full-identification one, as the town item
        processor chooses) is neither carried nor on this visit's observed
        Alchemist shelf within gold and the pack budget is shelved at Home;
        the Home candidate scan withdraws it once a source can identify it.
        Work that already owns the item (a Home errand, an equipment
        transaction) keeps it.  A scroll the pack budget refuses is no source:
        shelving is what makes its room (n1-b life-282, 2026-10-31 23:23).
        """
        if not (snapshot.in_town and self._identification_waiting_item(item)):
            return False
        unaware = self._unaware_consumable_awaits_identification(item)
        from hengbot.me_staff_sequence import identify_power_available
        if not unaware and not item.known and identify_power_available(self, snapshot):
            return False  # Class 16's absorbed Identify is a carried source.
        signature = self._item_signature(item)
        if (same_memory(signature, self._home_pending_item)
                or signature in self._home_pending_batch
                or self._equipment_transaction_session is not None
                or (self._home_atomic_withdraw_pending is not None
                    and same_memory(signature, self._home_atomic_withdraw_pending[0]))):
            return False
        if unaware:
            # Owner 2026-11-15: an unaware potion or scroll no carried means
            # identifies now waits on the shelf; no source is bought for it.
            return not self._unaware_consumable_identifiable_now(snapshot, item)
        return self._identification_source_obtainability(
            snapshot, full=item.known, within_pack_budget=True) == "unavailable"

    def _home_deposit_candidate(
        self, item: InventoryItem, snapshot: Snapshot | None = None
    ) -> bool:
        if finale_prep.tidy_releases(self, snapshot, item):
            # The finale's tidy step (coordinator 2026-12-26: to the Home, whatever its ordinary
            # fate: the 知能の薬 of n1-a life-550's 17:44 town held the step's last slot).
            return True
        # Owner 2026-11-13: what no consumer uses is sold or destroyed, never shelved.
        if snapshot is not None and item_use_route.surplus(self, snapshot, item):
            return False
        if self._home_reserve_deposit_item(item):
            return True
        if snapshot is not None and realm_spell_book.shelved(self, snapshot, item):
            # Supervisor 2026-12-27: a book of the character's realms no expedition casts from
            # waits at Home (its retention keeps it from the sale, not from the shelf).
            return True
        # Junk is destroyed, never shelved (#95 step 1b, owner 2026-10-20).
        if snapshot is not None and self._junk_class(snapshot, item) is not None:
            return False
        # Owner 2026-11-08: the Magic-Eater's other staffs wait at Home while
        # stage 1 is worked, identified or not (me_staff_sequence.stows).
        from hengbot.me_staff_sequence import stows as staff_sequence_stows
        if snapshot is not None and staff_sequence_stows(self, snapshot, item):
            # A staff a retention reservation keeps (a mana eater's food, the
            # 'mana-device' branch) is refused by the Home page's deposit
            # (item_available): routing Home for it only closed the page as
            # home:route-claim-unfulfilled until the home-visit owner retired
            # (n1-c life-210, 2026-11-15 05:00, 杖 (20回分), then
            # town:blocked:survival:food_ready).
            return self._retention_surplus(snapshot, item) > 0
        full = bool(
            item.known
            and item_requires_full_identification(item)
            and not item.fully_known
        )
        if (
            snapshot is not None
            and self._disposal_protected_by_identification(item)
            and self._carried_identification_source(snapshot, full=full) is not None
        ):
            return False
        if snapshot is not None and self._retention_surplus(snapshot, item) <= 0:
            return False
        # Spare wearable gear (armour, rings, amulets, weapons) is shelved at Home:
        # the equipment optimiser wields the best and this stashes the rest.
        spare_equipment = (spare_gear.released(self, snapshot, item)
                           and not (snapshot is not None
                                    and item_fate.sold_not_shelved(self, snapshot, item)))
        # An unaware potion or scroll the identification flow owns is shelved
        # only while no source can identify it (_identification_waiting_deposit,
        # owner 2026-11-15 「鑑定の手段で調べる」).
        protected_unknown_consumable = (
            self._deepest_level >= 20
            and (item.is_potion or item.is_scroll)
            and not item.aware
            and not self._unaware_consumable_awaits_identification(item)
        )
        # Treasure Detection scrolls and digging tools are mining gear: carried only
        # while fundraising (mining level 1). On a normal diving run they are dead
        # weight, so stash them at home instead of hauling them down.
        mining_gear_off_duty = (
            item.is_treasure_detection_scroll or item.is_digging_tool
        ) and self._fundraising_mode not in {"prepare", "mine", "scavenge"}
        # Dead weight: an identified non-consumable, non-device item carried through
        # several whole dives without ever being used (see _track_idle_items). Stash
        # it at Home to free pack space and cut full-pack returns.
        idle_dead_weight = (
            self._item_idle_dives.get(self._item_signature(item), 0) >= UNUSED_DIVE_LIMIT
            and not self._idle_deposit_protected(item)
        )
        # A wand/staff drained to 0 charges is pure junk — no utility, and no MANA
        # charge-food left in it — so stash it at once (do not wait out the idle
        # counter). The magic-missile wand (0 回分) the user flagged is exactly this.
        depleted_device = item.is_wand_staff and item.known and item.charges <= 0
        # User 2026-10-03: an Identify staff released by the four-staff cap
        # (or the swap for a fuller one) is sold first; only when no sale
        # outlet remains for it does Home take it.
        unsellable_identify_staff_release = (
            snapshot is not None
            and item.known
            and item.tval == TVAL_STAFF
            and item.sval == SV_STAFF_IDENTIFY
            and (released := self._find_surplus_identify_staff(snapshot)) is not None
            and released.slot == item.slot
            and self._identify_staff_release_plan(snapshot).get(item.slot, 0) > 0
            and self._town_organization_sale_store(snapshot, item) is None
        )
        reserved_stack_surplus = (
            snapshot is not None
            and self._retention_surplus(snapshot, item) > 0
            and (
                item.is_ammo
                or (
                    (
                        item.is_torch
                        or (
                            item.tval == TVAL_POTION
                            and item.sval in {SV_POTION_SPEED, SV_POTION_HEALING}
                        )
                    )
                    and self._retention_reservation(snapshot, item) > 0
                )
            )
        )
        # Owner 2026-11-17 「戦士は岩石溶解を5本だけ持てばいい。」: the wands past the
        # five the carry keeps are shelved (stone_to_mud_carry).
        stone_to_mud_surplus = (
            snapshot is not None
            and stone_to_mud_carry.sheds_stone_to_mud(self, snapshot, item)
        )
        throwing_torches_replaced = (
            snapshot is not None
            and item.is_torch
            and (self._matching_ammo(snapshot) is not None
                 # Owner 2026-11-12: a worn light crossbow sends them all Home.
                 or torch_release.released(self, snapshot))
        )
        obsolete_oil = (
            snapshot is not None
            and item.is_oil
            and self._owns_usable_permanent_light(snapshot)
        )
        incompatible_ammo = (
            snapshot is not None
            and item.is_ammo
            and (launcher := self._equipped_launcher(snapshot)) is not None
            and item.tval != launcher.ammo_tval
        )
        # Preserve unreserved restore potions at Home when even the terminal
        # pack reserve cannot be met. Four slots can already earn the existing
        # departure certificate; medicine need not be shelved merely for five.
        pack_space_restore_potion = (
            snapshot is not None
            and PACK_CAPACITY - len(snapshot.inventory) < MIN_TERMINAL_FREE_PACK_SLOTS
            and item.known
            and not item.is_cursed
            and item.is_potion
            and item.sval in RESTORE_POTION_SVAL_BY_STAT.values()
            and not any(
                item.sval == RESTORE_POTION_SVAL_BY_STAT[stat]
                for stat in snapshot.player.drained_stats
                if stat in RESTORE_POTION_SVAL_BY_STAT
            )
            and self._entire_stack_is_surplus(snapshot, item)
        )
        # Owner 2026-11-02: a 「拾って自宅に片付ける」 potion or scroll is
        # shelved, unless a requirement reads it from the pack
        # (consumable_policy).
        table_shelved = (
            snapshot is not None
            and consumable_policy.shelved_at_home(item)
            and not consumable_policy.carry_required(self, snapshot, item)
        )
        return (
            spare_equipment
            or table_shelved
            or protected_unknown_consumable
            or mining_gear_off_duty
            or idle_dead_weight
            or depleted_device
            or unsellable_identify_staff_release
            or reserved_stack_surplus
            or stone_to_mud_surplus
            or throwing_torches_replaced
            or obsolete_oil
            or incompatible_ammo
            or pack_space_restore_potion
        )

    def _spare_equipment_deposit_shape(self, item: InventoryItem) -> bool:
        """Item shape used by Home's spare-equipment disposal branch."""
        return item.is_equipment and not item.is_light

    def _idle_deposit_protected(self, item: InventoryItem) -> bool:
        # Keep only what the bot genuinely relies on; everything else that has gone
        # unused for UNUSED_DIVE_LIMIT dives is low-use dead weight the idle rule may
        # stash. Protected: the survival kit (recall/teleport/cure-critical/food/
        # light/oil/digging) and the secondary Phase-Door escape; a CHARGED device
        # (MANA charge-food / identify staff / utility wand — a DEPLETED 0-charge one
        # is NOT); stat gain/restore potions (drunk when able); spare equipment (the
        # equipment rule stashes that itself); and unidentified items (identify
        # routine owns those). What is now idle-stashable that was NOT before: resist
        # potions, redundant identify scrolls, enchant scrolls, depleted wands, and
        # other identified low-use consumables — the items the user flagged.
        if not item.aware or item.is_equipment or self._is_high_value_book(item):
            return True
        if self._survival_essential(item):
            return True
        if item.is_scroll and item.sval == SV_SCROLL_PHASE_DOOR:
            return True
        if item.is_wand_staff and item.charges > 0:
            return True
        if item.is_potion and (
            item.sval in STAT_GAIN_POTION_SVALS
            or item.sval in RESTORE_POTION_SVAL_BY_STAT.values()
        ):
            return True
        return False

    @claims(ClaimOwner.HOME_VISIT)
    def _home_deposit_key(
        self,
        snapshot: Snapshot,
        deposit: InventoryItem,
        *,
        forced_count: int | None = None,
    ) -> str | None:
        if not item_available(self, snapshot, deposit, "home-visit", "deposit"):
            return LEAVE_STORE_KEY
        sig = (
            deposit.slot,
            self._item_signature(deposit),
            deposit.count,
            deposit.charges,
            len(snapshot.inventory),
            snapshot.player.gold,
        )
        if sig == self._last_sell_sig:
            self._store_sell_stuck_count += 1
        else:
            self._last_sell_sig = sig
            self._store_sell_stuck_count = 0
        if self._store_sell_stuck_count >= STORE_STUCK_LIMIT:
            # Stop this visit's deposit errand without claiming the Home is full;
            # otherwise every eligible pack item consumes the same retry budget.
            self._home_rejected_deposits.add(self._item_signature(deposit))
            self._home_deposit_abandoned = True
            self._store_sell_stuck_count = 0
            self._last_sell_sig = None
            self.last_reason = "home:deposit-rejected"
            self._offer_execution(
                LEAVE_STORE_KEY, producer="home-visit",
                work_id=f"home-deposit-rejected:{self._decision_sequence}:{deposit.slot}",
                next_step="store.leave.send",
                arguments=(STORE_HOME,), expected_effect="outside-store",
                continuation="home.visit.finish",
                budget_ref="home-visit-existing-budget",
            )
            return LEAVE_STORE_KEY
        self.last_reason = "home:deposit"
        deposit_count = (
            forced_count if forced_count is not None else self._home_deposit_quantity(snapshot, deposit)
        )
        if (
            deposit.tval == TVAL_SCROLL
            and deposit.sval == SV_SCROLL_STAR_REMOVE_CURSE
            and self._star_remove_curse_reserve_deposit_pending
        ):
            signature = self._item_signature(deposit)
            self._star_remove_curse_reserve_deposit_inflight = (
                signature,
                self._inventory_signature_count(snapshot, signature),
            )
        key = store_item_key(self, snapshot, "deposit", deposit, "home-visit",
                             quantity=deposit_count)
        if key is None:
            return None
        self._offer_execution(
            key, producer="home-visit",
            work_id=f"home-page-deposit:{self._decision_sequence}:{deposit.slot}",
            next_step="home.deposit.send",
            arguments=(deposit.slot, deposit_count,
                       self._item_signature(deposit)),
            expected_effect="inventory-decreased/home-stock-increased",
            continuation="home.deposit.observe",
            budget_ref="home-visit-existing-budget",
        )
        return key

    def _offer_unaddressed_home_withdraw(
        self, key: str | None, signature: tuple
    ) -> None:
        """The request owner names its recovery after an invalid Home address."""
        family = town_claim_family_of(self, self.last_reason)
        if family not in {"home-errand", "home-visit"}:
            return
        self._offer_execution(
            key, producer=family,
            work_id=f"home-withdraw-address:{signature}",
            next_step=("home.knowledge.request" if key is None
                       else "store.leave.send"),
            arguments=(signature,),
            expected_effect=("catalogue-adopted" if key is None
                             else "outside-store"),
            continuation="home.withdraw.retry",
            budget_ref="home-errand-existing-budget",
        )

    def _offer_home_atomic_no_step(self, operation: str, cause: str) -> None:
        """Name a rejected Home composer probe if it is the final outcome."""
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        family = (
            'equipment-txn' if action is not None and action.kind == operation else 'home-errand' if operation == 'withdraw' and self._home_errand.active else 'home-visit'
        )
        pending = (self._home_atomic_withdraw_pending if operation == "withdraw"
                   else self._home_atomic_deposit_pending)
        self._offer_execution_no_step(
            producer=family,
            work_id=f"home-{operation}:{self._decision_sequence}:{pending!r}",
            cause=cause,
        )

    def _atomic_home_withdraw_key(
        self, snapshot: Snapshot, step: Position
    ) -> str | None:
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        family = ("survival" if snapshot.player.food_type == FOOD_TYPE_MANA
                  and snapshot.player.hungry and self._find_edible(snapshot) is None
                  else "equipment-txn" if action is not None and action.kind == "withdraw"
                  else "home-errand" if self._home_errand.active else "home-visit")
        return self._town_producer_entry(
            "home-atomic-withdraw", lambda: self._atomic_home_withdraw_dispatch_key(
                snapshot, step), family=family, board=snapshot)

    def _home_take_entry_key(self, snapshot, item, owner, quantity, letter):
        """Admit the observed shelf target before composing its physical take."""
        previous = getattr(self, "_terminal_home_take", None)
        self._terminal_home_take = (item, owner, quantity, letter)
        try:
            return self._town_producer_entry(
                "home-atomic-withdraw", lambda: store_item_key(
                    self, snapshot, "withdraw", item, owner, quantity=quantity, address=letter),
                family=owner, board=snapshot)
        finally:
            self._terminal_home_take = previous

    def _atomic_home_withdraw_dispatch_key(
        self, snapshot: Snapshot, step: Position
    ) -> str | None:
        """Bind one catalogued Home take to fresh entry, operation, and exit."""
        if (
            snapshot.store is not None
            or self._shopping_approach_store_type != STORE_HOME
            or self._home_atomic_withdraw_pending is not None
            or (
                self._store_visit is not None
                and self._store_visit.store_type != STORE_HOME
            )
            or (
                getattr(self, "_store_entrance_step_off", None) is not None
                and self._store_entrance_step_off[0] != self._decision_sequence
            )
        ):
            self._offer_home_atomic_no_step("withdraw", "wrong-surface-or-pending")
            return None
        entrance = snapshot.grid_at(snapshot.player.position)
        if entrance is None or entrance.store_number != STORE_HOME:
            self._offer_home_atomic_no_step("withdraw", "not-at-home-entrance")
            return None
        survival = (snapshot.player.food_type == FOOD_TYPE_MANA
                    and snapshot.player.hungry and self._find_edible(snapshot) is None)
        survival_device = self._home_mana_food_candidate() if survival else None
        taken = None if survival else getattr(self, "_home_pending_take_confirmed", None)
        if taken is not None and not same_memory(taken, self._home_pending_item):
            taken = self._home_pending_take_confirmed = None
        session = (None if (survival or relief_of(self) is not None
                           or getattr(self, "_home_full_retry_deposits", None) is not None)
                   else self._equipment_transaction_session)
        action = session.current_action if session is not None else None
        withdrawal_requested = bool(survival_device is not None or self._home_errand.active or self._home_pending_item is not None or self._home_pending_batch or (action is not None and action.kind == 'withdraw'))
        if not withdrawal_requested:
            self._offer_home_atomic_no_step("withdraw", "no-withdrawal-request")
            return None
        if not self._home_knowledge_current:
            if self._home_errand.active:
                return self._home_errand_knowledge_key(snapshot)
            self.last_reason = (
                self._home_errand.reason("await-fresh-knowledge")
                if self._home_errand.active
                else "home:await-fresh-knowledge"
            )
            self._offer_home_atomic_no_step("withdraw", "await-fresh-knowledge")
            return None
        if not self._home_page_size:
            self.last_reason = "home:await-page-size"
            self._offer_home_atomic_no_step("withdraw", "await-page-size")
            return None

        signature: tuple[str, int, int] | None = None
        selecting_branch: str | None = None
        transaction_identity: tuple | None = None
        quantity: int | None = None
        reason = "home:atomic-withdraw"
        address_slots = tuple(
            (index, item)
            for index, item in enumerate(self._home_knowledge_items)
            if index < self._home_knowledge_valid_before
        )
        observed_signatures = {self._item_signature(item) for _, item in address_slots}
        transaction_withdraw_pending = action is not None and action.kind == "withdraw"
        if survival_device is not None:
            signature = self._item_signature(survival_device)
            if signature not in observed_signatures:
                self._invalidate_home_observation()
                self.last_reason = "survival:mana-home-scan"
                self._offer_home_knowledge_request(producer="survival")
                return HOME_KNOWLEDGE_MACRO
            selecting_branch = "survival"
            quantity = 1
            reason = "survival:mana-home-withdraw"
        if transaction_withdraw_pending:
            transaction_slot = next(
                (
                    (index, item)
                    for index, item in address_slots
                    if item.is_equipment
                    and equipment_identity(item) == action.item_identity
                ),
                None,
            )
            if transaction_slot is not None:
                signature = self._item_signature(transaction_slot[1])
                selecting_branch = "equipment-transaction"
                transaction_identity = action.item_identity
                reason = "equipment-transaction:atomic-withdraw"
        if not survival and not transaction_withdraw_pending:
            self._release_errand_take_refused_by_pack_budget(
                snapshot, tuple(item for _, item in address_slots)
            )
        if (
            not survival and not transaction_withdraw_pending and self._home_errand.active and (self._home_errand.request is not None)
        ):
            signature = self._home_errand.request.signature
            selecting_branch = "home-errand"
            quantity = self._home_errand.request.quantity
            reason = self._home_errand.reason("atomic-withdraw")
        # A specifically queued Home item is the current town stop's operation.
        # In particular, the fundraising kit must not sit behind the calibration
        # restore list: every successful restore invalidates later addresses until
        # the next ~9 response, so prioritising restore here starved later diggers
        # forever in the captured 34-item Home.
        # Owner 2026-11-18 (review Q1): the queued item is the remembered
        # one; a shelf stack showing its exact name is taken first, else a
        # stack of the same item under another inscription or discount, and
        # the queue follows that stack's name.
        pending_stack = (
            remembered_stack((item for _, item in address_slots),
                             self._home_pending_item, self._item_signature)
            if not transaction_withdraw_pending and signature is None and taken is None
            else None
        )
        if pending_stack is not None:
            signature = self._home_pending_item = self._item_signature(pending_stack)
            selecting_branch = "home-pending-item"
        if (
            not transaction_withdraw_pending and signature is None and self._home_pending_batch
        ):
            batch_stack = remembered_stack((item for _, item in address_slots),
                                           self._home_pending_batch[0], self._item_signature)
            if batch_stack is not None:
                signature = self._item_signature(batch_stack)
                self._home_pending_batch[0] = signature
                selecting_branch = "home-pending-batch"
        if signature is None:
            catalogued_transaction_target = next(
                (
                    owned.item
                    for owned in self._equipment_catalog.items
                    if action is not None
                    and action.kind == "withdraw"
                    and owned.origin == "home"
                    and owned.id == action.item_id
                ),
                None,
            )
            catalogued_transaction_slot = (
                next(
                    (
                        (index, item)
                        for index, item in address_slots
                        if catalogued_transaction_target is not None
                        and self._item_signature(item)
                        == self._item_signature(catalogued_transaction_target)
                    ),
                    None,
                )
                if catalogued_transaction_target is not None
                else None
            )
            if catalogued_transaction_slot is not None:
                candidate_index, candidate = catalogued_transaction_slot
                candidate_signature = self._item_signature(candidate)
                observed_address = self._home_observed_addresses.get(
                    candidate_signature
                )
                if (
                    observed_address is None
                    or observed_address[0] != self._home_scan_item_count
                    or observed_address[1] != self._home_page_size
                ):
                    return self._probe_unobserved_home_withdrawal(
                        snapshot, candidate_signature, candidate_index
                    )
                signature = candidate_signature
                selecting_branch = "equipment-transaction"
                transaction_identity = equipment_identity(candidate)
                reason = "equipment-transaction:atomic-withdraw"
            if signature is None:
                unaddressable_signatures = MemorySignatures(
                    candidate
                    for candidate in (self._home_pending_item if taken is None else None, *[], *self._home_pending_batch, self._home_errand.request.signature if self._home_errand.active and self._home_errand.request is not None else None)
                    if candidate is not None
                )
                # A confirmed take at shelf index i shortens the addressable
                # prefix to i (``_confirm_home_withdrawal_address``).  Work
                # catalogued at or beyond i is still in Home -- only its
                # address moved -- so it earns a fresh complete scan, from
                # whichever source the catalogue came.  Only work absent from
                # the complete catalogue is an unobserved withdrawal target.
                catalogued_beyond_prefix = any((self._item_signature(item) in unaddressable_signatures or (action is not None and action.kind == 'withdraw' and item.is_equipment and (equipment_identity(item) == action.item_identity)) for index, item in enumerate(self._home_knowledge_items) if index >= self._home_knowledge_valid_before))
                if taken is not None:
                    # The pending item's own take is confirmed: its withdrawal
                    # is complete, not unobserved.  Release it without a
                    # deferral or a failed-withdrawal record.
                    self._release_confirmed_home_take()
                if catalogued_beyond_prefix:
                    self._invalidate_home_observation()
                    self.last_reason = "home:await-fresh-knowledge"
                    self._offer_home_atomic_no_step("withdraw", "catalogue-address-invalidated")
                    return None
                if taken is not None and (not (self._home_pending_batch or (action is not None and action.kind == 'withdraw'))):
                    return self._town_entrance_step_off_key(
                        snapshot, "home:atomic-withdraw-complete"
                    )
                self.last_reason = "home:atomic-withdraw-target-unobserved"
                deferred = self._defer_unobserved_home_withdrawal(None)
                self._record_digger_home_withdraw_failure(deferred)
                plan = self._town_errand_plan
                categories = (
                    plan.need_categories.get(STORE_HOME, ())
                    if plan is not None else ()
                )
                for category in categories:
                    if category in {"identification-withdrawal", "equipment-work"}:
                        self._post_owner_expectation(
                            snapshot, f"home-withdrawal:{category}",
                            "inventory", "equipment",
                        )
                return self._town_entrance_step_off_key(
                    snapshot, "home:atomic-withdraw-target-unobserved"
                )
        if (
            signature not in observed_signatures
            and self._home_errand.active
            and any(
                self._item_signature(item) == signature
                for index, item in enumerate(self._home_knowledge_items)
                if index >= self._home_knowledge_valid_before
            )
        ):
            # Catalogued beyond a confirmed take's shortened prefix: the
            # errand's item is in Home at a moved address (see above).
            self._invalidate_home_observation()
            return self._home_errand_knowledge_key(snapshot)
        if signature not in observed_signatures and self._home_errand.active:
            self._home_errand.observe_unaddressed_entry(
                self._town_store_visit_limit(STORE_HOME), "target-unobserved"
            )
            self.last_reason = self._home_errand.reason("target-unobserved")
            self._record_digger_home_withdraw_failure(signature)
            self._defer_unobserved_home_withdrawal(signature)
            self._offer_unaddressed_home_withdraw(LEAVE_STORE_KEY, signature)
            return LEAVE_STORE_KEY
        selected = next(
            (
                (index, item)
                for index, item in reversed(address_slots)
                if self._item_signature(item) == signature
                and (
                    transaction_identity is None
                    or equipment_identity(item) == transaction_identity
                )
            ),
            None,
        )
        if selected is None:
            if self._home_errand.active:
                self._home_errand.observe_unaddressed_entry(
                    self._town_store_visit_limit(STORE_HOME), "slot-unobserved"
                )
                self.last_reason = self._home_errand.reason("slot-unobserved")
                self._record_digger_home_withdraw_failure(signature)
                self._defer_unobserved_home_withdrawal(signature)
            else:
                self.last_reason = "home:atomic-withdraw-slot-unobserved"
                deferred = self._defer_unobserved_home_withdrawal(signature)
                self._record_digger_home_withdraw_failure(deferred)
            self._offer_unaddressed_home_withdraw(LEAVE_STORE_KEY, signature)
            return LEAVE_STORE_KEY
        catalogue_index, item = selected
        relief_request = (selecting_branch == "home-errand"
                          and self._home_errand.request is not None
                          and self._home_errand.request.purpose in {
                              "full-home-sale", "full-home-discard"})
        take_quantity = (self._home_errand.request.quantity
                         if relief_request else (self._home_pending_quantity or item.count))
        if (relief_request and self._home_full_relief_take_blocks_identify(
                snapshot, item, take_quantity)):
            relief = relief_of(self)
            if relief is not None:
                if relief.stock_count is None:
                    relief.stock_count = item.count
                self._home_full_record_identify_cap_skip(snapshot, item, take_quantity)
            self._home_errand.finish()
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_take_confirmed = None
            self._home_withdrawal_queued = False
            return None
        if (
            selecting_branch == "home-pending-item"
            and item.is_torch
            and self._home_take_missing(snapshot, item) <= 0
        ):
            # A queued Home take can outlive another torch acquisition.  Do
            # not take a now-surplus stack and hand it straight to disposal.
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_pending_quantities.pop(signature, None)
            self._home_procurement_probe = None
            self._home_withdrawal_queued = False
            return self._town_entrance_step_off_key(
                snapshot, "home:atomic-withdraw-no-longer-needed"
            )
        # A queued take, single or batch, carries the item for the departure; both ask the
        # ammunition target and the take admission on this board (n1-a life-550 2026-12-17
        # 01:12:16: a batch take of 2 bolts passed neither, right after the weight relief sold
        # 58 of them, town:blocked:overweight-surplus-rebuy-loop).  The other branches are
        # named in ADMISSION_EXEMPT_HOME_TAKE_BRANCHES with the reason.
        queued_take = selecting_branch in ADMITTED_HOME_TAKE_BRANCHES
        if selecting_branch == "home-pending-batch":
            take_quantity = self._home_pending_quantities.get(signature) or item.count
        worn_launcher = self._equipped_launcher(snapshot)
        if (queued_take and worn_launcher is not None
                and item.is_ammo and item.tval == worn_launcher.ammo_tval):
            # A queued take of the worn launcher's rounds is the ammunition target's answer on
            # this board (``_home_ammo_shortage``), not on the board it was queued on.  n1-b
            # life-437 2026-12-08 04:13: a take of 11 bolts queued before the recall was made at
            # 119.2 lb of a 110.0 lb limit, and the weight relief sold 32 of the bolts at once.
            shortage = self._home_ammo_shortage(snapshot, item)
            if shortage <= 0:
                self._release_queued_home_take(selecting_branch, signature)
                self._home_procurement_probe = None
                return self._town_entrance_step_off_key(
                    snapshot, "home:atomic-withdraw-no-longer-needed"
                )
            take_quantity = min(take_quantity, shortage)
            if selecting_branch == "home-pending-item":
                self._home_pending_quantity = take_quantity
            self._home_pending_quantities[signature] = take_quantity
        if (
            queued_take
            and (refused := home_take_admission.refusal(
                self, snapshot, item, take_quantity)) is not None
        ):
            # The Identify staff reserve was queued while the pack was already
            # over the limit (its take could not add an overload then); the
            # overweight sales since then left too little room for it.  n1-a
            # life-492 2026-11-07 12:30:39 took the 鑑定の杖 (+50) anyway and
            # the overweight producer stopped on the arrows it had partly sold.
            # Release the queue; no filer queues it again this visit until the
            # pack is lighter (home_take_admission; n1-a life-545 2026-11-27
            # 03:11, the same take re-queued 34 times).
            home_take_admission.record(self, snapshot, signature)
            self._release_queued_home_take(selecting_branch, signature)
            if item.is_digging_tool:
                # The refused take is the digger's: settled for this visit as the pack budget's
                # refusal settles it (``_keep_home_takes_within_pack_budget``), so the
                # departure boundary (``_dungeon_entry_allowed``) does not wait on it.
                self._home_digger_withdraw_pending = False
            return self._town_entrance_step_off_key(
                snapshot, "home:atomic-withdraw-no-pack-slot"
                if refused == home_take_admission.NO_PACK_SLOT
                else "home:atomic-withdraw-round-trip"
                # A kind this visit's weight relief sold comes back no more than a deposited one.
                if refused in (home_take_admission.ROUND_TRIP, home_take_admission.SOLD_THIS_VISIT)
                else "home:atomic-withdraw-identify-staff-overweight"
            )
        observed_address = self._home_observed_addresses.get(signature)
        self._home_withdraw_page_probe = None
        page, page_pos = divmod(catalogue_index, self._home_page_size)
        letter = self._home_page_letter(page_pos)
        resolved_index = catalogue_index
        if (
            observed_address is not None
            and observed_address[0] == self._home_scan_item_count
            and observed_address[1] == self._home_page_size
        ):
            _stock_num, _page_size, page_top, observed_letter = observed_address
            observed_index = page_top + (
                ord(observed_letter) - ord("a")
                if observed_letter.islower()
                else 26 + ord(observed_letter) - ord("A")
            )
            observed_item = (
                self._home_knowledge_items[observed_index]
                if 0 <= observed_index < self._home_knowledge_valid_before
                else None
            )
            # The observed letter may name another stack with the same
            # signature (n1-a life-530 2026-11-17 18:24:29: 15 stacks of
            # クロスボウの矢; the catalogue picked the last, a 1-arrow stack,
            # while the letter seen on page 4 was a 99-arrow stack).  The
            # addressed stack's count decides whether the game asks the
            # quantity (store/purchase-order.cpp: item_store.number > 1), so
            # the take binds to that stack, never to the catalogue's other one.
            if (observed_item is not None
                    and self._item_signature(observed_item) == signature
                    and (transaction_identity is None
                         or equipment_identity(observed_item)
                         == transaction_identity)):
                item = observed_item
                catalogue_index = observed_index
            letter = observed_letter
            page = page_top // self._home_page_size
            resolved_index = observed_index
        if not letter or len(letter) != 1:
            if self._home_errand.active:
                self._home_errand.observe_unaddressed_entry(
                    self._town_store_visit_limit(STORE_HOME), "address-invalid"
                )
                self.last_reason = self._home_errand.reason("address-invalid")
                self._record_digger_home_withdraw_failure(signature)
                self._defer_unobserved_home_withdrawal(signature)
            else:
                self.last_reason = "home:atomic-withdraw-address-invalid"
                deferred = self._defer_unobserved_home_withdrawal(signature)
                self._record_digger_home_withdraw_failure(deferred)
            self._offer_unaddressed_home_withdraw(LEAVE_STORE_KEY, signature)
            return LEAVE_STORE_KEY
        requested_quantity = (
            quantity
            if quantity is not None
            else getattr(self, "_home_pending_quantities", {}).get(signature)
            if signature in getattr(self, "_home_pending_quantities", {})
            else self._home_pending_quantity
            if self._home_pending_quantity is not None
            else 1
        )
        owner = "survival" if survival else "equipment-txn" if transaction_withdraw_pending else "home-errand"
        if not item_available(self, snapshot, item, owner, "withdraw"):
            return None
        take_count = max(1, min(item.count, requested_quantity))
        self._home_atomic_withdraw_telemetry = {
            "decision_sequence": self._decision_sequence,
            "selecting_branch": selecting_branch,
            "selected_signature": list(signature),
            "resolved_index": resolved_index,
            "resolved_page": page,
            "resolved_letter": letter,
            "quantity": take_count,
            "transaction_target_identity": (
                action.item_identity
                if action is not None and action.kind == "withdraw"
                else None
            ),
            "transaction_target_move_identity": (
                action.move_identity
                if action is not None and action.kind == "withdraw"
                else None
            ),
        }
        # The completed address scan binds the shelf letter and stack count to
        # this one-shot entry.  A multi-item stack therefore proves that the
        # quantity prompt will consume this response before the leave key.
        withdrawal = self._home_take_entry_key(snapshot, item, owner, take_count, letter)
        if withdrawal is None:
            if not home_take_fits(snapshot, item, take_count, policy=self):
                # The survival mana-food take included: shelve first.
                make_room_for_home_take(self, snapshot)
            return None
        operation_key = (" " * page) + withdrawal + LEAVE_STORE_KEY
        batch_entries = ()
        key = WAIT_KEY + operation_key
        if session is not None and action is not None and action.kind == "withdraw":
            observation = replace(
                observe_equipment_transactions(snapshot), in_home=True
            )
            if not self._prepare_equipment_transaction_command(
                session,
                action,
                observation,
                key,
                (
                    "home-entrance",
                    getattr(snapshot, "turn", 0),
                    page,
                    letter,
                    action.item_identity,
                ),
            ):
                self.last_reason = "equipment-transaction:atomic-withdraw-refused"
                self._offer_execution(
                    LEAVE_STORE_KEY, producer="equipment-txn",
                    work_id=f"home-withdraw-refused:{action.item_identity}",
                    next_step="store.leave.send", arguments=(STORE_HOME,),
                    expected_effect="outside-store",
                    continuation="equipment-transaction.resume",
                )
                return LEAVE_STORE_KEY
        visit_identity = transaction_identity or signature
        if not self._prepare_home_visit_operation(
            "take",
            visit_identity,
            (
                tuple(self._item_signature(candidate) for candidate in self._home_knowledge_items),
                self._home_knowledge_valid_before,
                self._home_page_size,
            ),
        ):
            self.last_reason = "home-visit:withdraw-not-authorized"
            self._offer_home_atomic_no_step("withdraw", "withdraw-not-authorized")
            return None
        # Judged by the pack's count of the kind: a take that merges into a
        # carried stack renames it (charges, inscription), so its name proves
        # nothing (n1-a life-475's wands, n1-b life-308's Identify staff).
        move_identity = (item.tval, item.sval)
        before_count = self._home_take_count(snapshot, move_identity)
        pending_signature = (
            signature
        )
        self._home_atomic_withdraw_pending = (
            pending_signature,
            before_count,
            item,
            take_count,
            batch_entries,
        ) if batch_entries else (
            pending_signature,
            before_count,
            item,
            take_count,
        )
        self._declare_non_discardable("survival" if survival else "home-visit")
        self._home_atomic_withdraw_move_identity = move_identity
        procurement_probe = self._home_procurement_probe
        self._home_atomic_withdraw_procurement_class = (
            procurement_probe
            if (
                procurement_probe is not None
                and same_memory(self._home_pending_item, signature)
                and self._procurement_class_matches(item, procurement_probe)
            )
            else None
        )
        if session is not None and action is not None and action.kind == "withdraw":
            self._equipment_atomic_withdraw_leave_count = 0
        tracked = getattr(self, "_withdrawal_unsatisfied_for", None)
        if tracked is None or tracked[0] != signature:
            self._withdrawal_unsatisfied_for = (
                signature,
                self._inventory_signature_count(snapshot, signature),
                0,
                False,
            )
        self._home_atomic_withdraw_index = catalogue_index
        self._home_atomic_withdraw_posted_turn = snapshot.turn
        if selecting_branch in ("home-pending-item", "home-pending-batch"):
            # A take to carry for the departure: not put back this visit (home_round_trip).
            home_round_trip.note(self, signature, home_round_trip.WITHDRAW)
        if (
            not survival
            and self._home_errand.active
            and self._home_errand.request is not None
            and self._home_errand.request.signature == signature
        ):
            self._home_errand.post(before_count)
            self._complete_observed_effect(
                "home-errand-posted", owners=("home-errand",),
                sources=("store-operation",),
            )
        # The queued Home identity is ended only by its own take.  Another
        # owner's take posted first (a filed errand selected ahead of it)
        # leaves it queued: cleared here, item processing read the queued
        # item's absence from the pack as a failed withdrawal and deferred it
        # while its latch kept routing Home (n1-c life-157 2026-11-06 23:38:
        # the catalogue errand's cloak was taken, the queued shovel deferred,
        # the digger latch held and Home was re-entered 244 times).
        own_queued_take = self._home_pending_item is None or same_memory(self._home_pending_item, signature)
        if not survival:
            self._home_pending_quantity = None
            getattr(self, "_home_pending_quantities", {}).pop(signature, None)
        self._home_candidate_waiting = False
        if own_queued_take:
            self._home_withdrawal_queued = False
        self._home_entry_operation_posted = True
        self._home_history_inflight = None if batch_entries else (
            "withdraw",
            signature,
            len(snapshot.inventory),
            self._inventory_signature_count(snapshot, signature),
        )
        self._compose_home_operation(
            snapshot, key, operation_key,
            producer_family=town_claim_family_of(self, reason),
        )
        self.last_reason = reason
        return key

    @claims(ClaimOwner.HOME_VISIT)

    def _confirm_home_withdrawal_address(
        self, signature: tuple[str, int, int], posted_index: int | None,
        taken: int | None = None,
    ) -> None:
        """Apply shelf-slot movement only after a Home take is observed.

        ``taken`` is the observed take: the catalogue's stack loses it, and a stack
        taken whole leaves the catalogue (n1-c life-207 2026-11-14 05:50: the
        whole 知能の薬 stack the drink take carried out stayed listed, and the Home
        sweep filed the take of that absent stack once the stat reached its maximum).
        """
        index = posted_index
        if index is None:
            index = next(
                (
                    candidate_index
                    for candidate_index, item in reversed(tuple(enumerate(
                        self._home_knowledge_items
                    )))
                    if candidate_index < self._home_knowledge_valid_before
                    and self._item_signature(item) == signature
                ),
                None,
            )
        if index is None:
            self._invalidate_home_observation()
            return
        # Removing index i shifts only later slots. Earlier indices remain
        # addressable; owners at or beyond i require a fresh complete scan.
        self._home_knowledge_valid_before = index
        owner_signatures = self._bound_home_take_signatures(posted=False)
        owner_signatures.discard(signature)
        owner_indices = [
            owner_index
            for owner_index, owner_item in enumerate(self._home_knowledge_items)
            if self._item_signature(owner_item) in owner_signatures
        ]
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if action is not None and action.kind == "withdraw":
            owner_indices.extend(
                owner_index
                for owner_index, owner_item in enumerate(self._home_knowledge_items)
                if owner_item.is_equipment
                and equipment_identity(owner_item) == action.item_identity
            )
        if owner_indices and index <= min(owner_indices):
            self._invalidate_home_observation()
        self._remove_taken_from_home_catalogue(signature, index, taken)

    def _remove_taken_from_home_catalogue(
        self, signature: tuple[str, int, int], index: int, taken: int | None
    ) -> None:
        """The observed take leaves the catalogue's stack at ``index`` (the game
        removes an emptied stack and shifts the later slots up)."""
        items = list(self._home_knowledge_items)
        if (taken is None or taken <= 0 or index >= len(items)
                or self._item_signature(items[index]) != signature):
            return
        if items[index].count <= taken:
            del items[index]
        else:
            items[index] = replace(items[index], count=items[index].count - taken)
        self._home_knowledge_items = tuple(items)

    def _home_catalog_identification_source(
        self, snapshot: Snapshot, item
    ) -> tuple[str, InventoryItem] | None:
        """The carried source that identifies one catalogued Home item now
        (``home_identification.source``, the Home catalogue claim's test)."""
        return home_identification.source(self, snapshot, item)

    def _bind_catalogued_home_identification_withdrawal(
        self, snapshot: Snapshot
    ) -> None:
        """Promote a known Home identification target before entering Home.

        Home's ``~9`` knowledge is deliberately addressable only from the
        entrance.  Once an identification source has been acquired, retaining
        only ``_home_candidate_waiting`` leaves no operation for the atomic
        entry composer to post; opening Home cannot repair that omission.
        """
        if self._defer_town_errand(
                "home-errand", "bind-identification-catalog", preserve_home_hold=False):
            return
        # Owner 2026-10-31: 「当然だが、預けた装備を取り出して鑑定する処理が
        # 別途必要」.  Equipment shelved while its identification waited
        # (_identification_waiting_deposit) is taken back once a carried
        # source can identify it on this visit, one item per take within
        # the pack reserve; without a source nothing is withdrawn.
        from hengbot.town_pack_budget import permits
        deposited_identification = (
            not self._home_candidate_waiting
            and snapshot.in_town
            and permits(snapshot, 1)
        )
        home_identification.release_stale_take(self, snapshot)
        if (
            not (self._home_candidate_waiting or deposited_identification)
            or self._home_errand.active
            or self._home_pending_batch
        ):
            return
        observed = (
            {
                self._item_signature(item)
                for index, item in enumerate(self._home_knowledge_items)
                if index < self._home_knowledge_valid_before
            }
            if self._home_knowledge_current else set()
        )
        # One rule (home_identification) for this binder, the release of a
        # stale take above and the town end's identification wait.
        for item in home_identification.candidates(self, snapshot):
            home_identification.file_take(self, snapshot, item)
            # The filed take is this visit's Home identification work.
            self._home_candidate_waiting = True
            return
        # Devices shelved while they waited are not in the equipment catalog
        # (owner 2026-11-01 「魔法道具も自宅に預ける」: shelve, buy the source,
        # then withdraw and identify them).
        from hengbot.me_staff_sequence import stows as staff_sequence_stows
        for item in self._home_knowledge_items[: self._home_knowledge_valid_before]:
            signature = self._item_signature(item)
            if (item.is_equipment or not self._identification_waiting_item(item)
                    # A shelved unaware potion or scroll is the Home junk
                    # sweep's identification ware (item_fate.sweep_identify_ware).
                    or self._unaware_consumable_awaits_identification(item)
                    # A staff stage 1 keeps at Home stays there until stage 1
                    # is complete (owner 2026-11-08, me_staff_sequence.stows):
                    # no take that its deposit would put back at once.
                    or staff_sequence_stows(self, snapshot, item)
                    or signature not in observed or signature in self._deferred_home_items
                    or self._carried_identification_source(
                        snapshot, full=False,
                        reservation_target=signature) is None
                    # The one take admission (pack reserve, the weight deposit's line, a take
                    # the Home got back this visit): n1-a life-546 2026-12-03 08:20.
                    or not home_identification.admitted(self, snapshot, item)):
                continue
            home_identification.file_take(self, snapshot, item)
            self._home_candidate_waiting = True
            return
        if deposited_identification:
            return
        item = (
            remembered_stack(self._home_knowledge_items[: self._home_knowledge_valid_before],
                             self._identification_candidate, self._item_signature)
            if self._home_knowledge_current else None
        )
        if item is not None:
            # The candidate follows the shelf stack it names (owner
            # 2026-11-18, review Q1: an inscription or discount is the same item).
            self._identification_candidate = self._item_signature(item)
            full = bool(
                item.known
                and item_requires_full_identification(item)
                and not item.fully_known
            )
            source = self._carried_identification_source(
                snapshot,
                full=full,
                reservation_target=self._identification_candidate,
            )
            if source is None:
                self._identification_candidate = None
                return
            self._file_home_errand(
                snapshot,
                HomeErrandRequest(
                    self._identification_candidate,
                    1,
                    "identification-candidate",
                    "identification",
                ),
                knowledge_current=self._home_knowledge_current,
            )

    def _bind_home_star_remove_curse_withdrawal(self, snapshot: Snapshot) -> None:
        """Give the Home curse need an addressed withdrawal before routing."""
        plan = self._town_errand_plan
        if (
            plan is not None
            and plan.index < len(plan.stops)
            and plan.stops[plan.index] != STORE_HOME
        ):
            # Finish the already-routed store stop before filing a Home take.
            return
        here = snapshot.grid_at(snapshot.player.position)
        if (
            # The board right after a store page is still on its entrance,
            # where no town owner composes (town_terminal.town_end_key): the
            # step off comes first.
            (snapshot.store is None and self._last_snapshot_was_store
             and here is not None and here.is_store)
            or not snapshot.in_town or self._required_remove_curse_kind(snapshot) is None or self._usable_remove_curse_scroll(snapshot) is not None or self._recall_departure_shortage(snapshot) or (self._home_pending_item is not None) or self._home_pending_batch or self._home_errand.active or (not self._home_knowledge_current)
        ):
            return
        # Owner 2026-11-03 「先に解呪する」: a worn curse is removed first and
        # identification waits.  This binder used to wait for every carried or
        # worn identification candidate, the cursed item itself included: n1-a
        # life-472 11:49 and n1-b life-302 12:03 (the cursed weapon waiting
        # for *Identify*) never fetched the Home *Remove Curse* and stopped
        # under town:blocked:survival:remove_curse_ready.
        reserve = self._home_remove_curse_scroll(snapshot)
        if reserve is None or not home_take_fits(snapshot, reserve, 1, policy=self):
            # The scroll is read at once, so it may use one reserve slot
            # (town_pack_budget.used_at_once); nothing is sold or shelved
            # for it, and a pack fuller than that waits -- with Home's mark
            # kept.  n1-a life-532 2026-11-22 14:37: the mark was cleared
            # before this check, 22 of 23 carried, nothing was taken, and the
            # plan went back to Home first 32 times while the sales that free
            # the pack never got a turn (town:blocked:stage-deadline:home).
            return
        # Home is entered again for it, within its pass bound.
        self._rearm_town_store_for_new_work(STORE_HOME)
        signature = self._item_signature(reserve)
        self._home_pending_item = signature
        self._home_pending_quantity = 1
        self._home_withdrawal_queued = True
        self._star_remove_curse_reserve_withdraw_pending = True

    def _bind_home_destruction_book_withdrawal(self, snapshot: Snapshot) -> None:
        """Take the Home's book of the realm's *Destruction* spell while the pack has none.

        destruction_means ``home_book_take`` names it, a charged staff carried or not (supervisor
        2027-01-01: the Chaos Warrior's Word of Destruction is its means for 50F+).  The Home page's
        catalogue binder (``_queue_home_catalogue_shortages``) is asked only on a page with no other
        work: n1-a life-550 2027-01-01 16:18 gave its two Home pages to a deposit and to the
        equipment catalogue, and left for the other towns.  Here the take is filed outside, as the
        "drink at once" potions', once the page's first work (the pack's space deposit, the relief,
        an equipment session or a plan that can start: home_cap ``shortage_waits``) is done.
        """
        here = snapshot.grid_at(snapshot.player.position)
        if (snapshot.store is not None or not snapshot.in_town or snapshot.player.recalling
                # The step off a store's entrance comes first
                # (``_bind_home_star_remove_curse_withdrawal``).
                or (self._last_snapshot_was_store and here is not None and here.is_store)
                or not self._home_knowledge_current
                or self._home_pending_item is not None or self._home_pending_batch
                or self._home_errand.active or relief_of(self) is not None
                or self._home_atomic_deposit_pending is not None
                or self._home_atomic_withdraw_pending is not None
                or self._equipment_transaction_session is not None
                or not self._home_available(snapshot)
                or self._town_store_blocked_under_applicable_bound(STORE_HOME)):
            return
        means = destruction_means.Means(self, snapshot)
        book = next((item for item in self._home_knowledge_items if means.home_book_take(item)
                     and self._item_signature(item) not in self._deferred_home_items), None)
        if book is None or self._inventory_overweight(snapshot) or (
                self._town_space_deposit_actionable(snapshot)
                or (home_cap.equipment_work_open(self)
                    and home_cap.shortage_waits(self, snapshot, book))):
            return
        quantity = self._home_procurement_units(
            snapshot, book, self._home_take_missing(snapshot, book))
        if (quantity <= 0 or not home_take_fits(snapshot, book, quantity, policy=self)
                or not home_take_admission.admit(self, snapshot, book, quantity)):
            return
        self._rearm_town_store_for_new_work(STORE_HOME)
        signature = self._item_signature(book)
        self._home_pending_item = signature
        self._requeue_home_withdrawal(signature)
        self._home_pending_quantity = quantity
        self._home_withdrawal_queued = True

    def _bind_home_drink_potion_withdrawal(self, snapshot: Snapshot) -> None:
        """Owner 2026-11-13: take a Home "drink at once" potion out to drink it.

        consumable_policy.home_potions_to_drink lists them (the DRINK_AT_ONCE rows of the
        stat-gain quaff that still do something for this character).

        The same addressed Home take as the *Remove Curse* reserve
        (_bind_home_star_remove_curse_withdrawal); the stat-gain quaff drinks it.
        """
        plan = self._town_errand_plan
        if plan is not None and plan.index < len(plan.stops) and plan.stops[plan.index] != STORE_HOME:
            return
        here = snapshot.grid_at(snapshot.player.position)
        if ((snapshot.store is None and self._last_snapshot_was_store
             and here is not None and here.is_store)
                or self._home_pending_item is not None or self._home_pending_batch
                or self._home_errand.active
                # Filed outside the stores, never over a Home deposit in flight, a
                # full Home (its relief and refused-deposit settlement) or an
                # overweight pack's shedding (a take adds what they shed).
                or snapshot.store is not None or relief_of(self) is not None
                or self._home_atomic_deposit_pending is not None
                or self._home_is_full(snapshot)
                or self._inventory_overweight(snapshot)):
            return
        potions = consumable_policy.home_potions_to_drink(self, snapshot)
        # One whole stack at a time, the last shelf slot first: a take shifts only
        # the later slots (_confirm_home_withdrawal_address), so the next stack keeps
        # its address and is taken once this one is drunk.
        potion = potions[-1] if potions else None
        if potion is None or not home_take_fits(snapshot, potion, potion.count, policy=self):
            return
        self._rearm_town_store_for_new_work(STORE_HOME)
        self._home_pending_item = self._item_signature(potion)
        self._home_pending_quantity = potion.count
        self._home_withdrawal_queued = True

    def _bind_home_absorb_device_withdrawal(self, snapshot: Snapshot) -> None:
        """Owner 2026-11-19 「魔法道具を自宅にため込んでいる。魔道具術師の処理ルールに従って処分」:
        take a Home device the Magic-Eater's table absorbs out to absorb it.

        me_device_policy.next_home_absorb_take names them (item_fate ABSORB) one take after another
        while the pack takes them; the same addressed Home take as the "drink at once" potions; an
        ``absorb_now`` copy is absorbed in town (magic_eater.absorb_key), a ``charge_first`` one
        is carried to the Tower by the staff sequence (me_staff_sequence.retains).
        """
        from hengbot import me_device_policy
        plan = self._town_errand_plan
        if plan is not None and plan.index < len(plan.stops) and plan.stops[plan.index] != STORE_HOME:
            return
        here = snapshot.grid_at(snapshot.player.position)
        if ((snapshot.store is None and self._last_snapshot_was_store
             and here is not None and here.is_store)
                or self._home_pending_item is not None or self._home_pending_batch
                or self._home_errand.active
                or snapshot.store is not None or relief_of(self) is not None
                or self._home_atomic_deposit_pending is not None
                or self._home_is_full(snapshot)
                or self._inventory_overweight(snapshot)):
            return
        # One Home visit takes every stack the pack and its weight limit admit, one take after
        # another, before the town absorbs them (n1-c life-217 2026-11-19 17:53: one stack per
        # Home trip with a census between, twelve trips, then town:blocked:stage-deadline:quest).
        device = me_device_policy.next_home_absorb_take(self, snapshot)
        if device is None:
            return
        self._rearm_town_store_for_new_work(STORE_HOME)
        self._home_pending_item = self._item_signature(device)
        self._home_pending_quantity = device.count
        self._home_withdrawal_queued = True

    def _bind_home_artifact_drop_withdrawal(self, snapshot: Snapshot) -> None:
        """Owner 2026-11-20 「アーティファクトは壊せないので捨てて帰還すること」: take a named
        artifact no store buys (item_fate DROP) out of the Home to drop it on the town floor.

        sellable_artifacts.next_home_take names them one take after another while the pack takes
        them; the same addressed Home take as the absorb devices
        (``_bind_home_absorb_device_withdrawal``).  Carried, the retention keeps them out of the
        Home (sellable_artifacts.carried_for_drop) until the town drop (owner 「街の床に捨てて
        ダンジョンに帰還すれば消える」).
        """
        from hengbot import sellable_artifacts
        plan = self._town_errand_plan
        if plan is not None and plan.index < len(plan.stops) and plan.stops[plan.index] != STORE_HOME:
            return
        here = snapshot.grid_at(snapshot.player.position)
        if ((snapshot.store is None and self._last_snapshot_was_store
             and here is not None and here.is_store)
                or self._home_pending_item is not None or self._home_pending_batch
                or self._home_errand.active
                or snapshot.store is not None or relief_of(self) is not None
                or self._home_atomic_deposit_pending is not None
                or self._home_is_full(snapshot)
                or self._inventory_overweight(snapshot)):
            return
        artifact = sellable_artifacts.next_home_take(self, snapshot)
        if artifact is None:
            return
        self._rearm_town_store_for_new_work(STORE_HOME)
        self._home_pending_item = self._item_signature(artifact)
        self._home_pending_quantity = artifact.count
        self._home_withdrawal_queued = True

    def _home_takes_let_drink(self, signature: tuple[str, int, int]) -> bool:
        """No Home take is in flight but this carried potion's own, confirmed one.

        That take is ended here (_release_confirmed_home_take, as its entrance does):
        drunk while still queued, the town item processing read the potion's absence
        as a failed take and deferred its stack for the visit.  Another bound take
        finishes first.
        """
        bound = self._bound_home_take_signatures()
        if not bound:
            return True
        if (len(bound) == 1 and same_memory(next(iter(bound)), signature)
                and same_memory(getattr(self, "_home_pending_take_confirmed", None), signature)):
            self._release_confirmed_home_take()
            return True
        return False

    def _keep_home_takes_within_pack_budget(self, snapshot, stocked_items) -> bool:
        """Release bound Home takes the town pack budget refuses.

        The outside composer admits a take only through store_item_key's
        pack budget.  A take bound while the pack had room (or by an owner
        that did not ask) would otherwise be handed off, refused outside and
        bound again on re-entry; releasing it also lets the pack-headroom
        owner, which never starts beside bound work, make the room.  Returns
        whether a bound take is still stocked here.
        """
        stocked = {self._item_signature(item): item for item in stocked_items}

        def refused(signature):
            item = stocked.get(signature)
            quantity = self._home_pending_quantities.get(
                signature, self._home_pending_quantity or 1)
            return item is not None and not home_take_fits(snapshot, item, quantity, policy=self)

        for signature in [entry for entry in self._home_pending_batch if refused(entry)]:
            self._home_pending_batch.remove(signature)
            self._home_pending_quantities.pop(signature, None)
        if self._home_pending_item is not None and refused(self._home_pending_item):
            self._home_pending_quantities.pop(self._home_pending_item, None)
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_procurement_probe = None
            self._home_digger_withdraw_pending = False
        if self._home_pending_item is None and not self._home_pending_batch:
            self._home_withdrawal_queued = False
            self._home_procurement_batch_active = False
        self._release_errand_take_refused_by_pack_budget(snapshot, stocked_items)
        return bool(self._bound_home_take_signatures().intersection(stocked))

    def _release_queued_home_take(self, selecting_branch: str, signature) -> None:
        """Drop the queued Home take of ``signature`` the executor will not compose.

        The single queued take releases the queue as before; a batch entry leaves the batch,
        and the rest of the batch stays queued for the next decision.
        """
        self._home_pending_quantities.pop(signature, None)
        if selecting_branch == "home-pending-batch":
            if signature in self._home_pending_batch:
                self._home_pending_batch.remove(signature)
            self._home_withdrawal_queued = bool(
                self._home_pending_item is not None or self._home_pending_batch)
            return
        self._home_pending_item = None
        self._home_pending_slot = None
        self._home_pending_quantity = None
        self._home_withdrawal_queued = False

    def _release_errand_take_refused_by_pack_budget(self, snapshot, stocked_items) -> bool:
        """Withdraw a filed, unposted errand take the town pack budget refuses.

        Filing already refuses such a take (``_file_home_errand``); a pack
        that filled after the filing left it bound.  The outside composer
        selected it ahead of the queued take, store_item_key refused it, and
        the open Home page handed it off again (n1-c life-153 2026-11-06
        20:35: the catalogue errand's sword did not fit a 19-item pack, the
        queued crossbow bolts were never taken, Home was re-entered until
        town:blocked:repetition).  Returns whether the errand was withdrawn.
        """
        errand = self._home_errand
        request = errand.request if errand.active else None
        if request is None or errand.state == HomeErrandState.POSTED:
            return False
        stocked = next((item for item in stocked_items
                        if self._item_signature(item) == request.signature), None)
        if stocked is None or home_take_fits(snapshot, stocked, request.quantity, policy=self):
            return False
        errand.cancel_unposted()
        self._offer_execution_no_step(
            producer="home-errand",
            work_id=f"home-request:{request.purpose}:{request.signature}",
            cause="town-pack-budget",
        )
        return True

    def _bound_home_take_signatures(self, *, posted: bool = True) -> set:
        """Home takes an owner has bound: the queued item and batch, the
        filed errand's take and (``posted``) the posted atomic take.

        Every arrival at Home is inside the store (the travel command and a
        step onto the entrance both enter it); these takes are composed only
        from the outside entrance (``_atomic_home_withdraw_dispatch_key``), so
        the open Home page hands each of them off.  D61 (n1-c life-098
        2026-11-01 21:01): the filed take of a shelved device was missing
        here, the page closed as home:route-claim-unfulfilled every pass and
        the visit wandered until the repetition departure.
        """
        errand = self._home_errand.request if self._home_errand.active else None
        return {
            signature for signature in (
                self._home_pending_item, *self._home_pending_batch,
                errand.signature if errand is not None else None,
                (self._home_atomic_withdraw_pending[0]
                 if posted and self._home_atomic_withdraw_pending is not None else None),
            ) if signature is not None
        }

    def _requeue_home_withdrawal(self, signature: tuple[str, int, int]) -> None:
        """A new request queues ``signature`` for withdrawal again.

        Only a request for the same identity reopens a pending item whose
        take was confirmed; queueing other work (ammo top-up, a batch) beside
        it leaves that take complete.
        """
        if same_memory(getattr(self, "_home_pending_take_confirmed", None), signature):
            self._home_pending_take_confirmed = None

    @claims(ClaimOwner.HOME_VISIT)
    def _defer_unobserved_home_withdrawal(
        self, signature: tuple[str, int, int] | None = None
    ) -> tuple[str, int, int] | None:
        """End an unaddressable claim visibly instead of re-entering Home."""
        if signature is None:
            if self._home_pending_item is not None:
                signature = self._home_pending_item
            elif self._home_pending_batch:
                signature = self._home_pending_batch[0]
        if same_memory(self._home_random_teleport_withdrawal, signature):
            self._home_random_teleport_withdrawal = None
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        if signature is None and action is not None and action.kind == "withdraw":
            self._block_equipment_transaction(
                f"withdraw-item-unobserved:{action.item_id}"
            )
        if signature is not None:
            self._defer_home_item(signature, "unobserved-home-withdrawal")
            if signature in self._home_pending_batch:
                self._home_pending_batch.remove(signature)
            self._home_pending_quantities.pop(signature, None)
        if same_memory(self._home_pending_item, signature):
            self._home_pending_item = None
            self._home_pending_slot = None
        self._home_pending_quantity = None
        return signature

    def _invalidate_home_observation(self) -> None:
        """Discard every page-relative address fact after a Home mutation.

        The catalogue is separate content knowledge.  A commanded deposit is
        added when posted and a withdrawal is removed when its inventory gain
        is observed; neither operation makes all other Home contents unknown.
        If a content change cannot be proved, its owner must explicitly call
        ``invalidate_home`` so the next outside-town decision reacquires it
        through ``~9``.  No address survives this method.
        """
        self._home_knowledge_items = ()
        self._home_knowledge_valid_before = 0
        self._home_knowledge_current = False
        self._home_knowledge_invalidated = True
        self._home_processing_seen_pages.clear()
        self._home_observed_addresses.clear()
        self._home_withdraw_page_probe = None
        self._home_star_remove_curse_count = None
        if self._home_knowledge_scan_requested and not self._home_knowledge_current:
            self._release_claim_goal(
                "home-knowledge-request-cleared", owners=("home-scan",),
                kinds=("Observe",), sources=("store-operation",),
            )
        self._home_knowledge_scan_requested = False
        self._home_knowledge_scan_inflight = False
        self._home_scan_source = None
        self._home_scan_item_count = None
        self._home_errand.observe_knowledge(False)

    def _atomic_home_deposit_key(
        self, snapshot: Snapshot, step: Position,
    ) -> str | None:
        session = self._equipment_transaction_session
        action = session.current_action if session is not None else None
        family = ("equipment-txn" if action is not None and action.kind == "deposit"
                  else "home-visit")
        return self._town_producer_entry(
            "home-atomic-deposit", lambda: self._atomic_home_deposit_dispatch_key(
                snapshot, step), family=family)

    def _atomic_home_deposit_dispatch_key(
        self, snapshot: Snapshot, step: Position,
    ) -> str | None:
        """Bind one Home deposit to its stay-entry and exit."""
        if (
            snapshot.store is not None
            or self._shopping_approach_store_type != STORE_HOME
            or self._home_atomic_deposit_pending is not None
            or (
                self._store_visit is not None
                and self._store_visit.store_type != STORE_HOME
            )
            or (
                getattr(self, "_store_entrance_step_off", None) is not None
                and self._store_entrance_step_off[0] != self._decision_sequence
            )
        ):
            self._offer_home_atomic_no_step("deposit", "wrong-surface-or-pending")
            return None
        if relief_of(self) is not None:
            self._offer_home_atomic_no_step("deposit", "home-full-sale-pending")
            return None
        entrance = snapshot.grid_at(snapshot.player.position)
        if entrance is None or entrance.store_number != STORE_HOME:
            self._offer_home_atomic_no_step("deposit", "not-at-home-entrance")
            return None
        session = self._equipment_transaction_session
        if session is not None:
            action = session.current_action
            if action is None or action.kind != "deposit":
                self._offer_home_atomic_no_step("deposit", "transaction-action-not-deposit")
                return None
            current = next(
                (
                    item
                    for item in snapshot.inventory
                    if item.is_equipment
                    and equipment_identity(item) == action.item_identity
                ),
                None,
            )
            if current is None:
                self._offer_home_atomic_no_step("deposit", "transaction-item-absent")
                return None
            if not item_available(self, snapshot, current, "equipment-txn", "deposit"):
                return None
            if self._retention_reservation(snapshot, current) > 0:
                self._offer_home_atomic_no_step("deposit", "item-reserved")
                return None
            if self._identification_flow_owns(current):
                self._offer_home_atomic_no_step("deposit", "identification-owns-item")
                return None
            if self._digging_tool_stays_carried(snapshot, current):
                self._abandon_blocked_equipment_transaction(snapshot)
                self.last_reason = "equipment-transaction:retain-digging-tool"
                self._offer_home_atomic_no_step("deposit", "retain-digging-tool")
                return None
            if not self._prepare_home_visit_operation(
                "put",
                self._item_signature(current),
                (self._item_signature(current), current.slot, snapshot.turn),
            ):
                self.last_reason = "home-visit:deposit-not-authorized"
                self._offer_home_atomic_no_step("deposit", "transaction-deposit-not-authorized")
                return None
            # The one-shot transaction observation binds both the pack letter
            # and count used by the operation at this owned Home entry.
            deposit_key = store_item_key(self, snapshot, "deposit", current, "equipment-txn",
                                         quantity=current.count)
            if deposit_key is None:
                return None
            operation_key = deposit_key + LEAVE_STORE_KEY
            key = WAIT_KEY
            observation = replace(
                observe_equipment_transactions(snapshot), in_home=True
            )
            if not self._prepare_equipment_transaction_command(
                session,
                action,
                observation,
                key,
                (
                    "home-entrance",
                    getattr(snapshot, "turn", 0),
                    current.slot,
                    action.item_identity,
                ),
            ):
                self._offer_home_atomic_no_step("deposit", "transaction-command-refused")
                return None
            self._equipment_transaction_prepared_catalog_update = (
                "deposit",
                current,
                (
                    snapshot.turn,
                    current.slot,
                    self._item_signature(current),
                    current.count,
                    current.charges,
                    len(snapshot.inventory),
                ),
            )
            self._home_entry_operation_posted = True
            self._home_atomic_deposit_pending = (
                ((
                    self._item_signature(current),
                    self._inventory_signature_count(
                        snapshot, self._item_signature(current)
                    ),
                    current.count,
                ),),
                None,
                snapshot.turn,
                0,
            )
            self._stage_home_operation(snapshot, operation_key, producer_family='equipment-txn')
            self.last_reason = "equipment-transaction:atomic-deposit"
            return key
        deposit = self._find_home_deposit(snapshot)
        if deposit is None:
            # Declining to compose is not a decision.  Blanking the reason here
            # erased the one the preceding withdrawal composer had just
            # recorded, and the caller's remaining fall-through emits a
            # movement key without setting one, so the decision reached the log
            # (and the arbiter's reason census) with an empty owner.
            self._offer_home_atomic_no_step("deposit", "no-deposit-candidate")
            return None
        current = next(
            (
                item for item in snapshot.inventory
                if item.slot == deposit.slot
                and self._item_signature(item) == self._item_signature(deposit)
            ),
            None,
        )
        if current is None:
            self._offer_home_atomic_no_step("deposit", "deposit-item-missing")
            return None
        operation = self._home_deposit_key(snapshot, current)
        if operation == LEAVE_STORE_KEY:
            self._offer_home_atomic_no_step("deposit", "deposit-command-unavailable")
            return None
        if not self._prepare_home_visit_operation(
            "put",
            self._item_signature(current),
            (self._item_signature(current), current.slot, snapshot.turn),
        ):
            self.last_reason = "home-visit:deposit-not-authorized"
            self._offer_home_atomic_no_step("deposit", "deposit-not-authorized")
            return None
        deposits = self._home_deposit_batch(snapshot, current)
        operations = []
        pending_by_signature = {}
        for item, deposit_count in sorted(
            deposits, key=lambda entry: entry[0].slot, reverse=True
        ):
            operation = self._home_deposit_key(
                snapshot, item, forced_count=deposit_count
            )
            if operation in (None, LEAVE_STORE_KEY):
                continue
            operations.append(operation)
            signature = self._item_signature(item)
            before_count, expected_count = pending_by_signature.get(
                signature,
                (self._inventory_signature_count(snapshot, signature), 0),
            )
            pending_by_signature[signature] = (
                before_count, expected_count + deposit_count
            )
            self._equipment_catalog.record_home_deposit(
                item,
                intent=(
                    snapshot.turn,
                    item.slot,
                    signature,
                    deposit_count,
                    item.charges,
                    len(snapshot.inventory),
                ),
                quantity=deposit_count,
            )
        if not operations:
            self._offer_home_atomic_no_step("deposit", "deposit-batch-empty")
            return None
        for signature in pending_by_signature:
            home_round_trip.note(self, signature, home_round_trip.DEPOSIT)
        departure_shed.note_deposits(self, snapshot, pending_by_signature)
        home_identification.note_deposits(self, snapshot, pending_by_signature)
        home_identify_backlog.note_deposits(self, snapshot, pending_by_signature)
        self._home_entry_operation_posted = True
        self._home_atomic_deposit_pending = (
            tuple(
                (signature, before_count, expected_count)
                for signature, (before_count, expected_count)
                in pending_by_signature.items()
            ),
            None,
            snapshot.turn,
            0,
        )
        self._stage_home_operation(snapshot, ''.join(operations) + LEAVE_STORE_KEY, producer_family='home-visit')
        self.last_reason = (
            "home:weight-overload-deposit"
            if self._inventory_overweight(snapshot)
            else "home:atomic-deposit"
        )
        return WAIT_KEY

    def _home_deposit_batch(
        self, snapshot: Snapshot, first: InventoryItem
    ) -> tuple[tuple[InventoryItem, int], ...]:
        """Select the deposits successive visits would choose, at their live slots."""
        limit = min(PACK_CAPACITY - HOME_BATCH_RESERVED_SLOTS, STORE_STUCK_LIMIT)
        selected = []
        selected_slots = set()
        remaining = tuple(snapshot.inventory)
        current = first
        while current is not None and len(selected) < limit:
            if current.slot in selected_slots:
                break
            # Selection and quantity must use the same simulated inventory
            # and the same reserve-transfer exception.
            view = replace(snapshot, inventory=remaining)
            deposit_count = self._home_deposit_quantity(view, current)
            if deposit_count <= 0:
                self._shop_selector_diagnostics["home_deposit_batch_refusal"] = {
                    "slot": current.slot, "reason": "no-simulated-surplus",
                }
                self._shop_selector_diagnostics["home_deposit_batch_refusal_sequence"] = (
                    self._decision_sequence
                )
                break
            selected.append((current, deposit_count))
            selected_slots.add(current.slot)
            remaining = tuple(
                replace(item, count=item.count - deposit_count)
                if item.slot == current.slot else item
                for item in remaining
                if item.slot != current.slot or item.count > deposit_count
            )
            current = self._find_home_deposit(
                replace(snapshot, inventory=remaining)
            )
        return tuple(selected)

    @claims(ClaimOwner.HOME_VISIT)
    def _open_home_deposit_key(self, snapshot: Snapshot) -> str | None:
        """Compose one deposit operation from a barrier-bound open Home page."""
        store = snapshot.store
        open_page_full = bool(store is not None and store.store_type == STORE_HOME
            and isinstance(store.stock_num, int) and isinstance(store.capacity, int)
            and store.capacity > 0 and store.stock_num >= store.capacity)
        if open_page_full or self._home_is_full(snapshot) or relief_of(self) is not None:
            relief_key = self._home_full_relief_key(snapshot)
            if relief_key is not None:
                return relief_key
            # A full rendered page is proof even before the capacity observer
            # runs. Never fall through and compose a known-impossible deposit.
            if self._inventory_overweight(snapshot):
                return None
        visit = self._store_visit
        if (
            snapshot.store is None
            or snapshot.store.store_type != STORE_HOME
            or visit is None
            or visit.store_type != STORE_HOME
            or visit.operation_posted
            or self._home_atomic_deposit_pending is not None
            or self._equipment_transaction_session is not None
        ):
            self._offer_home_atomic_no_step("deposit", "open-page-not-composable")
            return None
        first = self._find_home_deposit(snapshot)
        if first is not None and not item_available(self, snapshot, first, "home-visit", "deposit"):
            return None
        if first is None or not self._prepare_home_visit_operation(
            "put", self._item_signature(first),
            (self._item_signature(first), first.slot, snapshot.turn),
        ):
            self._offer_home_atomic_no_step("deposit", "open-page-deposit-not-authorized")
            return None
        operations = []
        pending_by_signature = {}
        stacks = home_cap.stock_count(self, snapshot)
        full = stacks is not None and stacks >= home_cap.HOME_CAPACITY
        for item, deposit_count in sorted(
            self._home_deposit_batch(snapshot, first),
            key=lambda entry: entry[0].slot, reverse=True,
        ):
            # A full Home takes only a deposit joining one of its stacks (home_cap
            # ``deposit_needs_entry``): n1-a life-546 2026-12-11, past the weight limit no longer,
            # the open 240-of-240 page composed eight carried pieces and the refused seven left the
            # deposit pending (town:blocked:survival:home_atomic_withdraw_clear).
            if full and home_cap.deposit_needs_entry(self, snapshot, item, deposit_count):
                continue
            operation = self._home_deposit_key(
                snapshot, item, forced_count=deposit_count)
            if operation in (None, LEAVE_STORE_KEY):
                continue
            operations.append(operation)
            signature = self._item_signature(item)
            before_count, expected_count = pending_by_signature.get(
                signature,
                (self._inventory_signature_count(snapshot, signature), 0),
            )
            pending_by_signature[signature] = (
                before_count, expected_count + deposit_count)
            self._equipment_catalog.record_home_deposit(
                item,
                intent=(snapshot.turn, item.slot, signature, deposit_count,
                        item.charges, len(snapshot.inventory)),
                quantity=deposit_count,
            )
        if not operations:
            self._offer_home_atomic_no_step("deposit", "open-page-deposit-batch-empty")
            return None
        for signature in pending_by_signature:
            home_round_trip.note(self, signature, home_round_trip.DEPOSIT)
        departure_shed.note_deposits(self, snapshot, pending_by_signature)
        home_identification.note_deposits(self, snapshot, pending_by_signature)
        home_identify_backlog.note_deposits(self, snapshot, pending_by_signature)
        operation_key = "".join(operations) + LEAVE_STORE_KEY
        self._home_entry_operation_posted = True
        self._home_atomic_deposit_pending = (
            tuple((signature, before_count, expected_count)
                  for signature, (before_count, expected_count)
                  in pending_by_signature.items()),
            None, snapshot.turn, 0,
        )
        visit.operation_posted = True
        visit.operation_producer_family = (
            'home-visit'
        )
        visit.operation_key = operation_key
        visit.claim_operation_identity = (
            STORE_HOME, visit.opened_sequence, operation_key
        )
        visit.operation_released = True
        visit.composed_key = operation_key
        visit.posted_sequence = self._decision_sequence
        visit.posted_turn = snapshot.turn
        self.last_reason = (
            "home:weight-overload-deposit"
            if self._inventory_overweight(snapshot)
            else "home:atomic-deposit"
        )
        self._offer_execution(
            operation_key, producer=visit.operation_producer_family,
            work_id=f"home-operation:{visit.opened_sequence}:{operation_key}",
            next_step="home.operation.send",
            arguments=(visit.opened_sequence, operation_key),
            expected_effect="home-inventory-effect",
            continuation="home.operation.observe",
            budget_ref="home-operation-existing-budget",
        )
        return operation_key

    def _home_operation_visit(
        self, producer_family: str | None = None
    ) -> StoreVisit | None:
        """Return the shared Home visit used to stage or compose an operation."""
        if self._store_visit is not None and self._store_visit.store_type != STORE_HOME:
            return None
        if self._store_visit is None:
            self._store_visit = StoreVisit(
                owner=(
                    "equipment-transaction"
                    if self._equipment_transaction_session is not None
                    else "town-errand"
                ),
                purpose=(
                    "equipment-work"
                    if self._equipment_transaction_session is not None
                    else "shopping"
                ),
                store_type=STORE_HOME,
                visit_origin="home-operation-staging",
                opened_sequence=self._decision_sequence,
                opened_producer_family=producer_family,
            )
        return self._store_visit

    def _compose_home_operation(
        self, snapshot: Snapshot, composed_key: str, operation_key: str,
        *, producer_family: str | None = None,
    ) -> bool:
        """Bind Home entry and its operation as one indivisible input macro."""
        visit = self._home_operation_visit(producer_family)
        if visit is None:
            return False
        operation_identity = (STORE_HOME, visit.opened_sequence, operation_key)
        visit.operation_posted = True
        visit.operation_producer_family = producer_family
        visit.operation_key = operation_key
        visit.claim_operation_identity = operation_identity
        visit.operation_released = True
        visit.composed_key = composed_key
        visit.posted_sequence = self._decision_sequence
        visit.posted_turn = snapshot.turn
        self._town_visit_ledger.pending_store_transaction = (
            STORE_HOME,
            self._decision_sequence,
        )
        self._town_visit_ledger.pending_store_context_waits = 0
        self._store_entry_wait_owner = STORE_HOME
        self._store_entry_wait_key = composed_key
        self._store_entry_wait_turn = None
        self._intentional_entrance_activation = True
        self._offer_execution(
            composed_key, producer=producer_family or "home-visit",
            work_id=f"home-operation:{visit.opened_sequence}:{operation_key}",
            next_step="home.operation.send",
            arguments=(visit.opened_sequence, operation_key),
            expected_effect="home-inventory-effect",
            continuation="home.operation.observe",
            budget_ref="home-operation-existing-budget",
        )
        return True

    def _stage_home_operation(
        self, snapshot: Snapshot, operation_key: str,
        *, producer_family: str | None = None,
    ) -> bool:
        """Post Home entry now and release its bound tail on the fresh page."""
        visit = self._home_operation_visit(producer_family)
        if visit is None:
            return False
        operation_identity = (STORE_HOME, visit.opened_sequence, operation_key)
        parent_family = producer_family or "home-visit"
        town_open_execution_delegation(
            self, parent_family, "home-tail",
            ("staged-tail", *operation_identity),
            ("visit-operation", visit.opened_sequence, operation_key),
            "staged-tail-released/operation-effect", "home-operation-existing-budget",
        )
        visit.operation_posted = True
        visit.operation_producer_family = producer_family
        visit.operation_key = operation_key
        visit.claim_operation_identity = operation_identity
        visit.operation_released = False
        visit.composed_key = WAIT_KEY
        visit.posted_sequence = self._decision_sequence
        visit.posted_turn = snapshot.turn
        self._store_entry_wait_owner = STORE_HOME
        self._store_entry_wait_key = WAIT_KEY
        self._store_entry_wait_turn = None
        self._intentional_entrance_activation = True
        self._offer_execution(
            WAIT_KEY, producer=producer_family or "home-visit",
            work_id=f"home-operation:{visit.opened_sequence}:{operation_key}",
            next_step="home.tail.send",
            arguments=(visit.opened_sequence, operation_key),
            expected_effect="home-inventory-effect",
            continuation="home.operation.observe",
            budget_ref="home-operation-existing-budget",
        )
        return True

    def _find_home_deposit(self, snapshot: Snapshot) -> InventoryItem | None:
        """The next Home deposit; a stack this visit took out of the Home is not offered.

        home_round_trip: every deposit selector below reads the pack without the stacks a
        queued take brought out this visit, so their owners are settled for the visit.  The
        weight deposit reads the whole pack (the weight the departure leaf and the relief read):
        its candidates hold the refused stacks themselves (``_weight_deposit_holds``).  n1-a
        life-546 2026-11-30 08:51: the shovel taken this visit took the pack to 178.1 of 175.0 lb;
        the page re-weighed the pack without it (166.1 lb, not over), offered no deposit for the
        relief's 16 spare arrows, and the visit stopped
        town:blocked:survival:inventory_weight_ready.
        """
        weight_board = snapshot
        kept = [item for item in snapshot.inventory
                if not home_round_trip.deposit_refused(self, item, snapshot)]
        if len(kept) < len(snapshot.inventory):
            snapshot = replace(snapshot, inventory=kept)
        return self._find_home_deposit_on(snapshot, weight_board)

    def _find_home_deposit_on(self, snapshot: Snapshot,
                              weight_board: Snapshot | None = None) -> InventoryItem | None:
        if relief_of(self) is not None:
            return None
        retry = getattr(self, "_home_full_retry_deposits", None)
        if retry is not None:
            signatures = {entry[0] for entry in retry}
            return self._first_item(snapshot, lambda item:
                self._item_signature(item) in signatures
                # Relief may reclaim space for equipment work, but its retry
                # cannot take over the item's deposit or its observed effect.
                and not self._equipment_transaction_reclaims_retry(item)
                and self._home_deposit_quantity(snapshot, item) > 0)
        if self._home_deposit_abandoned:
            return None
        overweight = self._overweight_home_deposit(weight_board or snapshot)
        if overweight is not None:
            return overweight
        # Equipment first (owner 2026-10-31), then devices (2026-11-01): a
        # device is shelved only when no waiting equipment is left to shelve.
        for equipment in (True, False):
            waiting = self._first_item(
                snapshot,
                lambda item: item.is_equipment == equipment
                and self._identification_waiting_deposit(snapshot, item)
                and self._item_signature(item) not in self._home_rejected_deposits
                and self._home_deposit_quantity(snapshot, item) > 0,
            )
            if waiting is not None:
                return waiting
        # Inferior weapons may be sold by the sale path, but enhanced weapons stay
        # carried until the complete loadout optimizer has compared them.
        high_grade = self._equipped_weapon_high_grade(snapshot)
        deposit = self._first_item(
            snapshot,
            lambda item: (
                self._home_deposit_candidate(item, snapshot)
                or self._is_surplus_digging_tool(snapshot, item)
            )
            and not spare_gear.digger_needed(self, snapshot, item)
            and not self._is_wanted_jewelry(snapshot, item)
            and not self._identification_flow_owns(item)
            and self._item_signature(item) not in self._home_rejected_deposits
            and not (
                high_grade
                and self._weapon_is_inferior(item)
                # An inferior spare is carried for sale only while the Weapon Smith
                # can still take it: keep it out of the deposit pass only if it is
                # neither individually refused (unsellable) NOR blocked by a full
                # smith this visit. Once the smith refuses/fills, let leftovers
                # shelve back so a pack of unsellable spares cannot stall departure.
                and display_signature(item) not in self._unsellable_items
                and STORE_WEAPON not in self._store_sale_refused
            )
            and self._item_signature(item) not in self._home_pending_batch
            and (
                self._home_atomic_withdraw_pending is None
                or not same_memory(self._item_signature(item), self._home_atomic_withdraw_pending[0])
            )
            and item.slot != self._home_pending_slot
            and item.slot != self._pending_disposal_slot,
        )
        if deposit is not None:
            return deposit
        organization = self._find_town_organization_surplus(snapshot)
        if (
            organization is not None
            and not self._home_deposit_candidate(organization, snapshot)
            and not self._is_surplus_digging_tool(snapshot, organization)
            and self._town_organization_sale_store(snapshot, organization) is None
            and self._item_signature(organization) not in self._home_rejected_deposits
        ):
            return organization
        surplus = find_deposit(self, snapshot) if organization is None else None
        if surplus is not None:
            return surplus
        # Last: the room the departure still lacks (owner 2026-12-28), read on the whole pack.
        return next(iter(departure_shed.shed_stacks(self, weight_board or snapshot)), None)

    def _observe_home_history(self, snapshot: Snapshot) -> None:
        """Persist only a Home command whose inventory delta confirms success."""
        if self._home_history_inflight is None:
            return
        action, signature, before_length, before_count = self._home_history_inflight
        after_count = self._inventory_signature_count(snapshot, signature)
        succeeded = (
            after_count > before_count or len(snapshot.inventory) > before_length
            if action == "withdraw"
            else after_count < before_count or len(snapshot.inventory) < before_length
        )
        if succeeded:
            self._home_disposal.record(action, signature, snapshot.turn)
            self._home_history_inflight = None
        elif snapshot.store is None or snapshot.store.store_type != STORE_HOME:
            self._home_history_inflight = None

    def _capture_home_history_intent(self, snapshot: Snapshot, key: str) -> None:
        store = snapshot.store
        if store is None or store.store_type != STORE_HOME or not key:
            return
        if key.startswith(SELL_KEY) and len(key) > 1:
            target = next((item for item in snapshot.inventory if item.slot == key[1]), None)
            action = "deposit"
        else:
            return
        if target is None:
            return
        signature = self._item_signature(target)
        self._home_history_inflight = (
            action,
            signature,
            len(snapshot.inventory),
            self._inventory_signature_count(snapshot, signature),
        )

    @staticmethod
    def _home_disposal_store(signature: tuple[str, int, int]) -> int:
        if signature[1] in {TVAL_WAND, TVAL_STAFF, TVAL_ROD}:
            return STORE_MAGIC
        if signature[1] == TVAL_FOOD:
            return STORE_GENERAL
        return STORE_ALCHEMIST

    def _home_disposal_inventory_item(self, snapshot: Snapshot) -> InventoryItem | None:
        if self._home_disposal_pending is None:
            return None
        signature, decision = self._home_disposal_pending
        exact = self._first_item(snapshot, lambda item: self._item_signature(item) == signature)
        if exact is not None:
            return exact
        if decision != "sell":
            return None
        # Identify changes the displayed name (and therefore the signature) while
        # preserving the visible base kind.  Keep the approved item attached to
        # its sale pipeline across that rename; the pending pipeline owns only one
        # Home signature at a time, so this fallback cannot consume two decisions.
        return self._first_item(
            snapshot, lambda item: (item.tval, item.sval) == signature[1:]
        )

    def _end_visit_home_disposal(self) -> None:
        """Release what the Home disposal holds when a new visit ends it.

        The queued Home take and the identify request it filed have no owner
        once it is gone (``TownVisit.begin`` ends it).  The next Home pass plans
        the disposal again from the shelf; an item already withdrawn is ordinary
        carried stock until then.
        """
        pending = self._home_disposal_pending
        if pending is None:
            return
        if same_memory(self._home_pending_item, pending[0]):
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
            self._home_withdrawal_queued = bool(self._home_pending_batch)
        if (pending[1] == "sell"
                and self._home_pending_item is None
                and self._identification_candidate is None
                and self._device_identification_candidate is None):
            self._identification_need = None

    @claims(ClaimOwner.HOME_VISIT)
    def _home_disposal_home_key(self, snapshot: Snapshot) -> str | None:
        store = snapshot.store
        if store is None or store.store_type != STORE_HOME:
            return None
        if self._home_disposal_pending is not None:
            if self._home_disposal_inventory_item(snapshot) is not None:
                self.last_reason = "home-disposal:leave-with-approved-item"
                return LEAVE_STORE_KEY
            if self._home_disposal_pending[1] == "destroy":
                return None
            self._home_disposal_pending = None
        if not self._home_disposal_pass:
            return None

        page = tuple((item.letter, item.name, item.tval, item.sval) for item in store.items)
        for item in store.items:
            signature = self._item_signature(item)
            if item.tval not in {TVAL_POTION, TVAL_SCROLL, TVAL_WAND, TVAL_STAFF, TVAL_ROD, TVAL_FOOD}:
                continue
            if (
                item.tval == TVAL_POTION
                and item.sval == SV_POTION_EXPERIENCE
                and self._experience_drain_known(snapshot)
            ):
                # Withdrawn and drunk, never offered for sale or destruction.
                continue
            if (
                item.tval == TVAL_POTION
                and item.sval == SV_POTION_RESTORE_EXP
                and self._experience_restore_wanted(snapshot)
            ):
                # The Home's restore is taken before the Temple's (supervisor 2026-12-16).
                continue
            if quest_optional_carry.wanted_kind(self, snapshot, item):
                continue
            self._home_disposal_candidates.setdefault(
                signature,
                HomeDisposalCandidate(
                    signature, item.name, item.tval, item.sval, item.count,
                    item.aware, item.known,
                ),
            )
            if not self._home_disposal.is_idle(signature):
                continue
            decision = self._home_disposal.decision(signature)
            if decision in {"sell", "destroy"}:
                self._home_disposal_pending = (signature, decision)
                self._home_pending_item = signature
                self.last_reason = f"home-disposal:queue-withdraw-{decision}"
                return LEAVE_STORE_KEY

        if page not in self._home_disposal_seen_pages:
            self._home_disposal_seen_pages.add(page)
            self.last_reason = "home-disposal:seek-page"
            return " "

        self._home_disposal.emit_queue(self._home_disposal_candidates.values(), snapshot.turn)
        self._home_disposal_pass = False
        self._home_disposal_seen_pages.clear()
        self._home_disposal_candidates.clear()
        self.last_reason = "home-disposal:scan-complete"
        return LEAVE_STORE_KEY

    @claims(ClaimOwner.HOME_VISIT)
    def _home_disposal_processing_key(self, snapshot: Snapshot) -> str | None:
        if self._home_disposal_pending is None or not snapshot.in_town or snapshot.store is not None:
            return None
        signature, decision = self._home_disposal_pending
        target = self._home_disposal_inventory_item(snapshot)
        if target is None:
            if decision == "destroy":
                return None
            self._home_disposal_pending = None
            return None
        if decision == "destroy":
            key = self._verified_destroy_key(
                snapshot,
                lambda current: target if self._home_disposal_inventory_item(current) is not None else None,
                "home-disposal:destroy-approved",
            )
            # Admission can postpone an approved disposal. Retain it until a
            # command is produced or the item is explicitly rejected.
            if key is not None or self.last_reason == "inventory:destroy-refused-superior-item":
                self._home_disposal_pending = None
            if key is None and self.last_reason == "inventory:destroy-refused-superior-item":
                self.last_reason = "home-disposal:destroy-refused-superior-item"
            return key
        if not target.known:
            source = self._carried_identification_source(
                snapshot, full=False
            )
            if source is None:
                self._request_identification("normal")
                return None
            command, source_item = source
            self._identification_need = None
            self.last_reason = "home-disposal:identify-before-sale"
            if command == READ_KEY:
                return self._read_key(snapshot, source_item, target.slot)
            return reserved_item_command(self, snapshot, command, source_item, suffix=target.slot)
        return None

    def _find_home_candidate(self, snapshot: Snapshot) -> StoreItem | None:
        store = snapshot.store
        if store is None or store.store_type != STORE_HOME:
            return None
        queued = set(self._home_pending_batch)
        if self._home_atomic_withdraw_pending is not None:
            queued.add(self._home_atomic_withdraw_pending[0])
        full_identify_available = (
            self._carried_identification_source(snapshot, full=True) is not None
        )
        for item in store.items:
            if self._is_ammunition(item):
                continue
            signature = self._item_signature(item)
            # Identical objects cannot be distinguished reliably after Identify
            # consumes a scroll and shifts pack letters. Take at most one copy of
            # a signature per batch; a later Home pass can process another copy.
            if signature in queued:
                continue
            if item.is_equipment and item.pseudo_feeling == "average":
                group = self._equipment_slot_group(item)
                slot_occupied = group is None or any(
                    self._equipment_slot_group(equipped) == group
                    and (group != "weapon" or equipped.slot == "main_hand")
                    for equipped in snapshot.equipment
                )
                if slot_occupied:
                    self._processed_home_items.add(signature)
                    continue
            if (
                signature in self._deferred_home_items
                and not (
                    signature in self._unbuyable_full_identify_sigs
                    and full_identify_available
                )
            ):
                continue
            if (
                signature in self._unbuyable_full_identify_sigs
                and not full_identify_available
            ):
                continue
            # The (name, tval, sval) signature cannot tell two duplicate
            # UNIDENTIFIED equipment items apart, so a processed twin must not
            # skip an unidentified one — otherwise a duplicate is stranded
            # unprocessed in the Home. Identifying it changes its signature (so
            # this cannot loop), and an unidentifiable item is caught by the
            # _deferred set above. Already-identified items still skip by
            # signature as before.
            needs_identification = item.is_equipment and not item.known
            if not needs_identification and signature in self._processed_home_items:
                continue
            if item.is_equipment:
                needs_normal_identification = (
                    not item.known and item.pseudo_feeling != "average"
                )
                needs_full_identification = (
                    item.known
                    and self._identification_flow_candidate(item)
                )
                if (
                    needs_normal_identification
                    and self._carried_identification_source(
                        snapshot,
                        full=False,
                        reservation_target=signature,
                    )
                    is None
                    and STORE_ALCHEMIST in self._town_store_attempted
                ):
                    self._defer_home_item(signature, "home-disposal-uncomposable")
                    continue
                if needs_normal_identification or needs_full_identification:
                    return item
                self._processed_home_items.add(signature)
                continue
            if (
                self._deepest_level >= 20
                and (item.tval == TVAL_POTION or item.tval == TVAL_SCROLL)
                and not item.aware
                # The Home junk sweep owns these (item_fate.sweep_identify_ware).
                and not self._unaware_consumable_awaits_identification(item)
            ):
                return item
        return None

    def _queue_home_identification_source(self, snapshot: Snapshot) -> bool:
        """Bind a catalogued Home scroll that can satisfy the active ID need."""
        if (
            self._identification_need is None
            or self._home_pending_item is not None
            or self._carried_identification_source(
                snapshot,
                full=self._identification_need == "full"
            )
            is not None
            or not self._home_knowledge_current
        ):
            return False
        wanted_sval = (
            SV_SCROLL_STAR_IDENTIFY
            if self._identification_need == "full"
            else SV_SCROLL_IDENTIFY
        )
        source = next(
            (
                item
                for item in self._home_knowledge_items[
                    : self._home_knowledge_valid_before
                ]
                if item.tval == TVAL_SCROLL and item.sval == wanted_sval
            ),
            None,
        )
        if source is None:
            return False
        identification_signature = self._item_signature(source)
        filing_identity = (
            "filed", identification_signature, 1,
            "home-catalog", "identification",
        )
        town_open_execution_delegation(
            self, "identification", "home-errand", filing_identity,
            ("identification", identification_signature),
            "filed-home-request", "identification/home-errand-existing-budget",
        )
        self._file_home_errand(
            snapshot,
            HomeErrandRequest(
                identification_signature, 1, "home-catalog", "identification"
            ),
            knowledge_current=self._home_knowledge_current,
        )
        self._home_candidate_waiting = True
        return True

    def _home_identification_candidate_pending(
        self, snapshot: Snapshot | None = None,
    ) -> bool:
        """Whether concrete state can bind a Home identification errand."""
        addressable = self._home_knowledge_items[
            : self._home_knowledge_valid_before
        ]
        known_source = any(
            item.tval == TVAL_SCROLL
            and item.sval in {SV_SCROLL_IDENTIFY, SV_SCROLL_STAR_IDENTIFY}
            for item in addressable
        )
        filed_source = bool(
            self._home_errand.request is not None
            and self._home_errand.request.purpose == "identification"
        )
        if filed_source:
            return True
        if not self._home_knowledge_current:
            return False
        carried_equipment_candidate = bool(
            snapshot is not None
            and any(
                item.is_equipment
                and self._item_signature(item) not in self._deferred_home_items
                and self._item_signature(item) not in self._unidentifiable_sigs
                and self._item_signature(item)
                not in self._town_unidentifiable_carried_sigs
                and self._identification_flow_candidate(item)
                for item in (*snapshot.inventory, *snapshot.equipment)
            )
        )
        return bool(
            known_source
            or self._identification_candidate is not None
            or carried_equipment_candidate
        )

    def _retain_identification_source_owner(self) -> None:
        """Re-open the Alchemist owner without discarding its route progress.

        Keeping the plan is defensive state preservation.  Recorded transition
        experiments show the unknown branch resolves on the same observed pass
        with or without it; the shelf observation, not plan identity, is the
        behavioural authority.
        """
        self._rearm_town_store_for_new_work(STORE_ALCHEMIST)

    def _activate_home_batch_item(self) -> None:
        if self._home_pending_item is None and self._home_pending_batch:
            self._home_pending_item = self._home_pending_batch.pop(0)
            self._home_pending_slot = None
            self._home_active_from_batch = True
            self._home_candidate_waiting = False
        elif self._home_pending_item is None:
            self._home_procurement_batch_active = False

    def _defer_home_item(
        self, signature: tuple[str, int, int], site: str
    ) -> None:
        """Defer one Home identity and retain the decision site's provenance."""
        self._deferred_home_items.add(signature)
        if not hasattr(self, "_deferred_home_item_sites"):
            self._deferred_home_item_sites = {}
        self._deferred_home_item_sites[signature] = site

    def _release_unservable_home_latches(self, snapshot: Snapshot | None = None) -> None:
        """Clear the Home latches whose take Home can no longer serve.

        A latch routes Home ahead of the town plan for one queued take
        (``_next_required_store_type``).  Once that take's identity is
        deferred for the town stay, or the complete catalogue holds no digger
        the digger latch may take, no Home page composes it: the latch only
        re-enters Home (n1-c life-157 2026-11-06 23:38, the deferred shovel
        and the digger latch, 244 Home entries).
        """
        if ((self._home_pending_item is not None or self._home_pending_batch)
                and self._home_atomic_withdraw_pending is None
                and ((STORE_HOME in self._town_store_attempted
                      and self._town_store_blocked_under_applicable_bound(STORE_HOME))
                     or (snapshot is not None
                         and self._store_settled_for_visit(STORE_HOME, snapshot)))):
            # Home is closed for this visit (its pass closed unsatisfied, or full): no Home
            # page will serve a queued take again, and the departure's Home-settle rescue
            # walks back only while Home was not tried.  The takes are deferred for the
            # visit; what they were for is the supply leaves' (buy) or the next visit's.
            # n1-b life-411 2026-11-20 03:33: the Potion of Resistance take queued before
            # the shop bought it stayed pending behind a closed Home, and the visit stopped
            # under town:blocked:unmet:home_pending_item_clear.  A Home settled for the visit
            # (``_store_settled_for_visit``) refuses the walk the same way (n1-a life-550
            # 2026-12-27: the take routed every stop to the Home no route walked into).
            for signature in (self._home_pending_item, *self._home_pending_batch):
                if signature is not None and signature not in self._deferred_home_items:
                    self._defer_home_item(signature, "home-closed-this-visit")
        deferred = self._deferred_home_items
        if self._home_pending_item is not None and self._home_pending_item in self._deferred_home_items:
            self._home_pending_quantities.pop(self._home_pending_item, None)
            self._home_pending_item = None
            self._home_pending_slot = None
            self._home_pending_quantity = None
        for signature in [entry for entry in self._home_pending_batch if entry in deferred]:
            self._home_pending_batch.remove(signature)
            self._home_pending_quantities.pop(signature, None)
        if not self._home_pending_batch:
            self._home_procurement_batch_active = False
        if self._home_pending_item is None and not self._home_pending_batch:
            self._home_withdrawal_queued = False
        if (
            self._home_digger_withdraw_pending
            and self._home_atomic_withdraw_pending is None
            and self._home_knowledge_current
            and not self._home_knowledge_invalidated
            and not any(
                item.is_digging_tool
                and self._item_signature(item) not in deferred
                for item in self._home_knowledge_items
            )
        ):
            self._home_digger_withdraw_pending = False

    def _home_latch_route_spent(self) -> bool:
        """Whether this stay's Home bounds refuse a latch's early Home route.

        The ledger's visit bound stops every Home claim; the digger latch is
        also spent by a Home pass closed after it was queued (the queue leaves
        Home without closing the pass, and a failed take re-arms Home).
        """
        ledger = self._town_visit_ledger
        if (
            STORE_HOME in ledger.blocked_stores
            and self._town_store_blocked_under_applicable_bound(STORE_HOME)
        ) or ledger.approach_fails.get(STORE_HOME, 0) >= self._town_store_visit_limit(
            STORE_HOME
        ):
            return True
        return bool(
            self._home_digger_withdraw_pending
            and STORE_HOME in self._town_store_attempted
            and not (
                self._home_withdrawal_queued
                and self._home_pending_item is not None
            )
            and not (
                getattr(self, "_home_procurement_batch_active", False)
                and self._home_pending_batch
            )
        )

    def _has_actionable_incomplete_home_item(self, snapshot: Snapshot) -> bool:
        """Whether the catalog contains incomplete Home gear usable this visit."""
        full_identify_available = (
            self._carried_identification_source(snapshot, full=True) is not None
        )
        for owned in self._equipment_catalog.items:
            if owned.origin != "home" or not owned.identification_incomplete:
                continue
            signature = self._item_signature(owned.item)
            if (
                signature in self._deferred_home_items
                and not (
                    signature in self._unbuyable_full_identify_sigs
                    and full_identify_available
                )
            ):
                continue
            if (
                signature in self._unbuyable_full_identify_sigs
                and not full_identify_available
            ):
                continue
            if (
                owned.item.known
                and self._home_catalog_identification_source(snapshot, owned.item) is None
            ):
                # Known gear waiting for *Identify*: the catalogued take
                # (_bind_catalogued_home_identification_withdrawal) needs a
                # carried source, and Home item selection is never decided
                # on the open page.  Without one no Home producer can act, so
                # the claim closed every Home pass as
                # home:route-claim-unfulfilled until the pass bound blocked
                # Home for the visit (n1-b life-291 2026-11-02 04:46/04:47).
                continue
            needs_normal_identification = awaits_identification(owned.item)
            if (
                needs_normal_identification
                and self._carried_identification_source(
                    snapshot, full=False
                )
                is None
                and STORE_ALCHEMIST in self._town_store_attempted
            ):
                self._defer_home_item(signature, "home-processing-unidentifiable")
                continue
            # Mirror _find_home_candidate's processed-skip EXACTLY: it re-offers a
            # still-UNIDENTIFIED processed twin (a duplicate signature, known via
            # a different physical copy) but permanently skips a *known* item that
            # only needs full identification once it is in the processed cache.
            # Only that second class is genuinely non-actionable this visit, so
            # only it must be dropped here — otherwise home:processing-complete is
            # reported while the router still insists on the Home, looping the
            # visit. The mining-return retry boundary clears _processed_home_items
            # to give such gear a fresh attempt.
            if owned.item.known and signature in self._processed_home_items:
                continue
            return True
        return False

    @claims(ClaimOwner.HOME_VISIT)
    def _home_dominated_disposal_key(self, snapshot: Snapshot) -> str | None:
        store = snapshot.store
        if store is None or store.store_type != STORE_HOME:
            return None

        if self._pending_disposal_item is not None:
            target = self._pending_disposal(snapshot)
            if target is not None:
                self.last_reason = "home:leave-with-dominated"
                return LEAVE_STORE_KEY

            # A Home withdrawal cannot create a new pack stack when all 23
            # slots are occupied.  Retrying that impossible command used to
            # bounce out of and back into Home until STORE_STUCK_LIMIT.  Drop
            # the failed transaction so the normal deposit pass below can free
            # space immediately; the candidate remains eligible on a later
            # Home snapshot.
            if len(snapshot.inventory) >= PACK_CAPACITY:
                self._clear_pending_disposal()
                return None

        if not self._home_disposal_pass:
            return None

        # Do not start a withdrawal that the full pack cannot accept.  Returning
        # None lets the ordinary Home deposit policy run in this same decision.
        if len(snapshot.inventory) >= PACK_CAPACITY:
            return None

        candidate = next(
            (
                item
                for item in store.items
                if self._item_signature(item) not in self._deferred_home_items
                and item_fate.gear_tier(self, snapshot, item) != item_fate.KEEP
                and self._is_disposable_dominated_armour(snapshot, item)
            ),
            None,
        )
        if candidate is None:
            return None

        signature = self._item_signature(candidate)
        self._pending_disposal_slot = None
        self._pending_disposal_item = signature
        self._disposal_store_attempts.clear()
        self._home_pending_item = signature
        self.last_reason = "home:queue-dominated-withdraw"
        return LEAVE_STORE_KEY

    def _town_item_command_entry_key(self, snapshot, kind, item, owner, *, address=None):
        """Ask admission for the selected town item before serializing its key."""
        previous = getattr(self, "_terminal_item_command", None)
        self._terminal_item_command = (kind, item, owner, address)
        inscription = kind in {"inscribe-equipped", "uninscribe-equipped"}
        family = ("equipment-txn" if inscription else "shop-sell" if kind == "overweight-surplus"
                  else "home-visit" if owner == "home-visit" else "identification")
        try:
            return self._town_producer_entry(
                "_heavy_curse_inscription_key" if inscription else "verified-disposal",
                lambda: reserved_item_command(self, snapshot, kind, item, owner, address=address),
                family=family, board=snapshot)
        finally:
            self._terminal_item_command = previous

    @staticmethod
    def _destroy_item_key(item: InventoryItem, snapshot: Snapshot | None = None,
                          owner: str = "identification", *, policy=None) -> str | None:
        """Force-destroy a whole item stack with no stray keys.

        ``0<count>`` primes command_arg, so the original-keyset destroy command
        runs in force mode (no confirmation prompt) and input_quantity
        consumes the same arg (no quantity prompt); the item letter then selects
        the stack. Every key is swallowed by the command, so nothing leaks.
        """
        if snapshot is not None:
            if policy is None:
                raise ValueError("a decision destruction requires its policy")
            if snapshot.in_town:
                return policy._town_item_command_entry_key(snapshot, "destroy", item, owner)
            return reserved_item_command(policy, snapshot, "destroy", item, owner)
        # Legacy standalone helper calls are not town decisions. The lint
        # requires every production caller to provide its snapshot.
        from hengbot.item_reservation import standalone_verdict, checked_item_command
        verdict = standalone_verdict("destroy", item)
        return checked_item_command(policy, "destroy", item, verdict)

    def _observe_withdrawal_unsatisfied_pass(self, snapshot: Snapshot) -> None:
        """Flag one requested Home item that repeatedly fails to reach the pack."""
        pending = self._home_atomic_withdraw_pending
        signature = pending[0] if pending is not None else self._home_pending_item
        if signature is None:
            return
        current_count = self._inventory_signature_count(snapshot, signature)
        tracked = getattr(self, "_withdrawal_unsatisfied_for", None)
        if tracked is None or tracked[0] != signature:
            tracked = (signature, current_count, 0, False)
        target, before_count, passes, forced = tracked
        if current_count > before_count:
            self._withdrawal_unsatisfied_for = None
            return
        passes += 1
        # Six completed unsatisfied visits exceed any one-shot/page confirmation
        # chain (which completes before another stop pass is reported).  Keep
        # this diagnostic threshold independent of the looser calibration budget.
        threshold = 6
        if passes >= threshold and not forced:
            defect = {
                "marker": "WITHDRAWAL_UNFULFILLED_DEFECT",
                "item": target,
                "reason": self.last_reason or "",
                "unsatisfied_passes": passes,
            }
            self._withdrawal_unfulfilled_defect = defect
            self._town_progress_invariant_defect = dict(defect)
            self._invalidate_home_observation()
            forced = True
            if getattr(self, "_latch_capture_path", None) is not None:
                try:
                    self._latch_capture_assignment = assignment_provenance()
                except Exception:
                    self._latch_capture_assignment = {
                        "assigning_file": None,
                        "assigning_line": None,
                        "caller_chain": [],
                        "capture_error": "assignment-provenance-failed",
                    }
        self._withdrawal_unsatisfied_for = (
            target, before_count, passes, forced
        )

    def _home_owner_goal_pending(self, snapshot: Snapshot) -> bool:
        if self._equipment_transaction_home_work():
            return True
        if (
            plays_as_warrior(snapshot.player.class_id)
            and len(snapshot.inventory) >= PACK_CAPACITY - HOME_BATCH_RESERVED_SLOTS - 1
            and (not self._equipment_catalog.home_scan_complete
                 or self._home_knowledge_invalidated)
        ):
            # The catalogue is an input to equipment planning, not optional
            # background shopping.  Claim its initial physical visit even when
            # unrelated carried items also need identification.
            return True
        directly_owned = bool(self._home_pending_item is not None or self._home_pending_batch or self._home_atomic_withdraw_pending is not None or (self._home_atomic_deposit_pending is not None) or [])
        if (
            self._home_knowledge_current and self._home_scan_item_count == 0 and (self._home_atomic_deposit_pending is None) and (self._equipment_transaction_session is None)
        ):
            # Empty Home knowledge is a state terminal for withdrawal-only
            # work.  It is process-independent, so a restart cannot resurrect
            # the visit-count-bounded route.
            return False
        # This query consumes only Home-store categories.  Launcher enchanting
        # is an Alchemist-only optional need, and evaluating its actionability
        # asks for town departure readiness, which can in turn ask whether an
        # equipment failure has a Home owner.  Exclude that irrelevant
        # candidate here so this Home-only projection cannot recurse through
        # the departure gate.
        previous_include_launcher_enchant = getattr(
            self, "_town_need_evaluation_include_launcher_enchant", True
        )
        if not previous_include_launcher_enchant:
            # Equipment failure classification is itself part of town-need
            # evaluation. A nested Home projection cannot prove the absence
            # of an owner without re-entering that same classification, so
            # conservatively keep the Home goal pending for this query.
            return True
        self._town_need_evaluation_include_launcher_enchant = False
        try:
            needs = self._enumerate_town_needs(snapshot)
        finally:
            self._town_need_evaluation_include_launcher_enchant = (
                previous_include_launcher_enchant
            )
        home_categories = {
            need.category for need in needs if need.store_type == STORE_HOME
        }
        return (
            directly_owned or 'equipment-catalog' in home_categories or False
        )

    def _home_full_identify_targets(self) -> list[InventoryItem]:
        return [
            owned.item
            for owned in self._equipment_catalog.items
            if owned.origin == "home"
            and self._item_signature(owned.item) not in self._deferred_home_items
            and owned.item.known
            and item_requires_full_identification(owned.item)
            and not owned.item.fully_known
            and not owned.sold_unread
        ]

    def _home_take_missing(self, snapshot: Snapshot, item: StoreItem) -> int:
        """The shortage a Home take of ``item`` fills: every Home-take filer asks here.

        The procurement ledgers' shortage (``_procurement_missing_amount``) as far as the pack
        keeps the taken units (pack_carry: the retention authority the deposits read), and none
        for a stack this visit put into the Home (home_round_trip).
        """
        if home_round_trip.take_refused(self, item):
            return 0
        return pack_carry.take_shortage(
            self, snapshot, item, self._procurement_missing_amount(snapshot, item))

    def _home_procurement_candidate(
        self, item_class: tuple[int, int]
    ) -> InventoryItem | None:
        if not self._home_knowledge_current:
            return None
        return next(
            (
                item for item in self._home_knowledge_items
                if self._item_signature(item) not in self._deferred_home_items
                and self._procurement_class_matches(item, item_class)
                and item.count > 0
                and (not item.is_torch or item.fuel > 0)
            ),
            None,
        )

    def _home_ammo_top_up(
        self, snapshot: Snapshot, *, include_deferred: bool = False
    ) -> tuple[InventoryItem, int] | None:
        """Return Home ammo that fills either of the two kept-stack roles."""
        if not self._home_knowledge_current:
            return None
        launcher = self._equipped_launcher(snapshot)
        plan = self._ammo_plan(snapshot, AMMO_CARRY_TARGET, launcher)
        shortage = self._home_ammo_shortage(snapshot)
        if launcher is None or shortage <= 0 or not plan.kept_slots:
            return None
        kept = [
            item for item in snapshot.inventory if item.slot in plan.kept_slots
        ]
        # Prefer replenishing the ordinary stack; if Home has none, an
        # identical copy of the highest-power stack is equally merge-safe.
        kept.sort(key=lambda item: (item.slot != plan.plain_slot, item.slot))
        addressable = self._home_knowledge_items[
            : self._home_knowledge_valid_before
        ]
        for pack in kept:
            candidate = next(
                (
                    item for item in addressable
                    if item.count > 0
                    and (
                        include_deferred
                        or self._item_signature(item)
                        not in self._deferred_home_items
                    )
                    and self._store_item_stacks_with_inventory(pack, item)
                ),
                None,
            )
            if candidate is not None:
                shortage = self._home_ammo_shortage(snapshot, candidate)
                if shortage > 0:
                    return candidate, min(candidate.count, shortage)
        if plan.plain_slot is None and len(plan.kept_slots) < 2:
            candidate = next(
                (
                    item for item in addressable
                    if item.count > 0
                    and (
                        include_deferred
                        or self._item_signature(item)
                        not in self._deferred_home_items
                    )
                    and item.tval == launcher.ammo_tval
                    and is_plain_store_ammo(item)
                ),
                None,
            )
            if candidate is not None:
                shortage = self._home_ammo_shortage(snapshot, candidate)
                if shortage > 0:
                    return candidate, min(candidate.count, shortage)
        return None

    def _home_ammo_shortage(self, snapshot: Snapshot, item=None) -> int:
        """The rounds of the worn launcher's ammunition a Home take adds on ``snapshot`` (the
        procurement target less the carried plan's rounds): the one answer of the take's filing
        (``_home_ammo_top_up``) and of the take itself (``_atomic_home_withdraw_dispatch_key``)."""
        plan = self._ammo_plan(snapshot, AMMO_CARRY_TARGET)
        return self._ammo_procurement_target(snapshot, item) - plan.carried_count

    def _queue_home_ammo_top_up(self, snapshot: Snapshot) -> bool:
        top_up = self._home_ammo_top_up(snapshot)
        if top_up is None:
            return False
        candidate, quantity = top_up
        if not home_take_admission.admit(self, snapshot, candidate, quantity):
            return False
        if not home_take_fits(snapshot, candidate, quantity, policy=self):
            # The outside composer admits a take only through the town pack
            # budget (store_item_key), so a take it refuses is not bound: bound,
            # it held Home as the plan's stop while the composer refused it at
            # the entrance and the open page released it, and the next need
            # enumeration bound it again.  n1-a life-537 (2026-11-25 23:09-23:10,
            # Lv48 Zombie Warrior): plain クロスボウの矢 for the carried (+6,+3)
            # stack, bound at 4 free slots; the Q33 reward pickup left 3 (the
            # terminal reserve), and shop:approach stepped on and off the Home
            # entrance (home:route-claim-unfulfilled) to
            # town:blocked:stage-deadline:home.  The headroom pass makes the
            # room when a stack can be shelved; the take is bound once it fits.
            make_room_for_home_take(self, snapshot)
            return False
        signature = self._item_signature(candidate)
        self._home_pending_quantities[signature] = quantity
        if self._home_pending_item is None:
            self._home_pending_item = signature
            self._home_pending_quantity = quantity
        elif same_memory(signature, self._home_pending_item):
            self._requeue_home_withdrawal(signature)
        elif (
            not same_memory(signature, self._home_pending_item)
            and signature not in self._home_pending_batch
        ):
            self._home_pending_batch.append(signature)
            self._home_procurement_batch_active = True
        self._home_withdrawal_queued = True
        if self._home_procurement_probe is None:
            self._home_procurement_probe = self._procurement_class(candidate)
        return True

    def _home_procurement_viable_class_matches(
        self, item_class: tuple[int, int]
    ) -> int:
        """Count usable class stock, including items deferred after a failure."""
        return sum(
            self._procurement_class_matches(item, item_class)
            and item.count > 0
            and (not item.is_torch or item.fuel > 0)
            for item in self._home_knowledge_items
        )

    def _home_procurement_viable_item(
        self, item_class: tuple[int, int]
    ) -> InventoryItem | None:
        """Return usable class stock whether or not withdrawal was deferred."""
        return next(
            (
                item
                for item in self._home_knowledge_items
                if self._procurement_class_matches(item, item_class)
                and item.count > 0
                and (not item.is_torch or item.fuel > 0)
            ),
            None,
        )

    def _queue_home_procurement_batch(
        self, snapshot: Snapshot, primary: StoreItem
    ) -> None:
        """Retain all presently unmet, viable Home supply classes under Home ownership."""
        strategy = self._carry_procurement_strategy(snapshot)
        if not self._home_procurement_batch_member(snapshot, primary, strategy):
            return
        primary_missing = self._home_take_missing(snapshot, primary)
        if primary_missing <= 0:
            return
        wanted_classes = {self._procurement_class(primary)}
        for known in self._home_knowledge_items:
            if self._home_procurement_batch_member(
                snapshot, known, strategy
            ) and self._home_take_missing(snapshot, known) > 0:
                wanted_classes.add(self._procurement_class(known))
        for item_class in wanted_classes:
            candidate = self._home_procurement_candidate(item_class)
            if candidate is None:
                continue
            signature = self._item_signature(candidate)
            if not hasattr(self, "_home_pending_quantities"):
                self._home_pending_quantities = {}
            quantity = self._home_procurement_units(
                snapshot, candidate, self._home_take_missing(snapshot, candidate)
            )
            if quantity <= 0 or not home_take_admission.admit(self, snapshot, candidate, quantity):
                continue
            self._home_pending_quantities.setdefault(signature, quantity)
            if (
                not same_memory(signature, self._home_pending_item)
                and signature not in self._home_pending_batch
            ):
                self._home_pending_batch.append(signature)
                self._home_procurement_batch_active = True

    def _home_procurement_units(
        self, snapshot: Snapshot, item: StoreItem, missing: int
    ) -> int:
        """The units of a Home stack a procurement shortage of ``missing`` takes: a *Destruction*
        staff's shortage counts uses (charges), so as many staves as carry them
        (destruction_means.staff_units); any other ware's shortage counts units."""
        if self._supplies_destruction(snapshot, item):
            return destruction_means.staff_units(item, missing)
        recharge = destruction_means.Means(self, snapshot).home_recharge_take_now(item)
        if recharge > 0:
            # Owner 2026-11-28: the empty staves this stay's recharge fills (``missing`` uses).
            return min(recharge, destruction_means.recharge_take_units(item, missing))
        units = min(item.count, missing)
        if (units > 1 and destruction_means.spell_books(self, snapshot, (item,))
                and not home_take_fits(snapshot, item, units, policy=self)):
            # The book the departure waits for is not refused for its spare copy's weight.
            return 1
        return units

    def _home_procurement_batch_member(
        self, snapshot: Snapshot, item: StoreItem,
        strategy=None,
    ) -> bool:
        """Return the shared, intentionally narrow Home-procurement membership."""
        if strategy is None:
            strategy = self._carry_procurement_strategy(snapshot)
        return bool(
            self._quest_carry_target_for_item(
                snapshot,
                item,
                strategy.required_force if strategy is not None else {},
            )
            is not None
            or self._carry_strategy_potion_target(snapshot, item, strategy)
            is not None
            or any(
                self._store_item_is_supply(item, kind) for kind in SUPPLY_STORES
            )
            or item.is_treasure_detection_scroll
            or item.is_digging_tool
            # Owner 2026-11-14 「1本持ち歩く」: the Home Teleport Other device to carry.
            or teleport_away_carry.home_missing(self, snapshot, item) > 0
            # n1-a life-550 2026-12-21: the full Home's *Identify* backlog (home_identify_backlog).
            or home_identify_backlog.home_missing(self, snapshot, item) > 0
            # Supervisor 2026-12-05: a Magic-Eater's Restore Intelligence reserve (casting_stat_drain).
            or casting_stat_drain.home_missing(self, snapshot, item) > 0
            # Owner 2026-11-26 「50F以降は全感知のロッドを持つ」: the Home Rod of Detection.
            or deep_detection_rod.home_missing(self, snapshot, item) > 0
            # Supervisor 2026-11-29: the Home Staff of Teleportation (blind_teleport_staff).
            or blind_teleport_staff.home_missing(self, snapshot, item) > 0
            # Owner 2026-11-26 「盗賊は魔法を使える」: the Home copy of a cast book none carried.
            or realm_spell_book.home_missing(self, snapshot, item) > 0
            # Owner 2026-11-15 「*破壊* の杖と技能の装備は深さに関係なく持つ」 and 2026-11-18
            # 「破壊を持っていないのに50F以降にいるのが不具合」: a Home staff that adds the means
            # (destruction_means ``supplies``) is taken out for the departure's *Destruction*
            # uses.  n1-a life-530 (2026-11-18 10:29-12:50) left 17 staves (63 charges) at Home
            # on ~250 round trips: the town's 50F+ gate counted them, nothing took them out.
            or self._supplies_destruction(snapshot, item)
            # Owner 2026-11-28 「盗賊が破壊の杖をチャージして使い回せるようにして」: the empty
            # staves this stay's Tower recharge fills (wand_tower_recharge).
            or destruction_means.Means(self, snapshot).home_recharge_take_now(item) > 0
        )

    def _queue_home_catalogue_shortages(
        self, snapshot: Snapshot, *, departure_blocking_only: bool = False
    ) -> bool:
        """Bind live shortages from current all-page Home knowledge.

        ``departure_blocking_only`` is the Home-visit close: before a Home
        pass is closed unfulfilled, the departure-blocking shortages Home
        holds are still bound although a filed non-scan visit request
        refuses the ordinary class binder.
        """
        visit_request = (
            self._home_visit.request
            if getattr(self, "_home_visit", None) is not None
            else None
        )
        if (
            self._home_procurement_probe is not None
            or not self._home_knowledge_current
            or (
                not departure_blocking_only
                and visit_request is not None
                and visit_request.kind
                not in {HomeVisitKind.SCAN, HomeVisitKind.RECOVERY}
            )
            or self._home_pending_item is not None
            or self._home_pending_batch
            or self._home_atomic_withdraw_pending is not None
        ):
            return False
        # The Home's gate (home_cap ``shortage_waits``): the visit's equipment work goes first, but
        # a plan that cannot start holds back no book of the *Destruction* spell.
        if self._equipment_transaction_session is not None:
            return False
        planned_swap = home_cap.equipment_work_open(self)
        strategy = self._carry_procurement_strategy(snapshot)
        candidates = [
            item
            for item in self._home_knowledge_items
            if item.count > 0
            and not (planned_swap and home_cap.shortage_waits(self, snapshot, item))
            # Ammunition has its own stack-aware Home owner; letting this
            # class-based owner select it would bypass that owner's bounded
            # deferred-stack retry and merge-safe quantity calculation.
            and item.tval not in AMMUNITION_TVALS
            and self._item_signature(item) not in self._deferred_home_items
            and self._home_procurement_batch_member(snapshot, item, strategy)
            and self._home_take_missing(snapshot, item) > 0
        ]
        def departure_blocking_shortage(item: StoreItem) -> bool:
            return bool(
                # The full Home's *Identify* backlog is what makes the Home room the trip's
                # free slots wait for (home_identify_backlog, n1-a life-550 2026-12-21).
                home_identify_backlog.home_missing(self, snapshot, item) > 0
                or item.is_treasure_detection_scroll
                or item.is_digging_tool
                # The departure leaf ``destruction_carried`` (policy_town) waits for it.
                or self._supplies_destruction(snapshot, item)
                or destruction_means.Means(self, snapshot).home_book_take(item)
                # The recall read's Tower trip recharges it (wand_tower_recharge).
                or destruction_means.Means(self, snapshot).home_recharge_take_now(item) > 0
                or any(
                    self._store_item_is_supply(item, kind)
                    for kind in SUPPLY_STORES
                )
            )

        if departure_blocking_only:
            candidates = [
                item for item in candidates if departure_blocking_shortage(item)
            ]

        # A spare of a carried book rides with another take, never on its own.
        candidates.sort(
            key=lambda item: (
                realm_spell_book.spare_take(snapshot, item),
                not departure_blocking_shortage(item),
                self._carry_strategy_potion_target(snapshot, item, strategy)
                is not None,
            )
        )
        if not candidates:
            return False

        # A departure-blocking take may spend every slot the town pack budget
        # admits: the composer's own answer (home_take_fits, with the reserve a
        # leaf or the open mining set's digger may use), so a take it refuses is
        # never bound and one it composes is (n1-a life-546 2026-11-30 01:01:
        # Home's shovel for the open mining set, 19 of 23 slots used).
        reserved_free_slots = max(
            0,
            PACK_CAPACITY
            - len(snapshot.inventory)
            - max(HOME_BATCH_RESERVED_SLOTS, MIN_FREE_PACK_SLOTS),
        )
        queued_new_identities: set[str] = set()
        queued_classes: set[tuple[int, int]] = set()
        queued: list[tuple[InventoryItem, int]] = []
        carried_identities = {
            equipment_move_identity(item) for item in snapshot.inventory
        }
        for candidate in candidates:
            item_class = self._procurement_class(candidate)
            if item_class in queued_classes:
                continue
            move_identity = equipment_move_identity(candidate)
            needs_slot = (
                move_identity not in carried_identities
                and move_identity not in queued_new_identities
            )
            quantity = self._home_procurement_units(
                snapshot, candidate,
                self._home_take_missing(snapshot, candidate),
            )
            if quantity <= 0:
                continue
            if needs_slot:
                blocking = departure_blocking_shortage(candidate)
                # The units taken, not the Home's stack: one book of 47 (n1-a life-550
                # 2026-12-30) was refused by the weight of all of them.
                if not (home_take_fits(snapshot, candidate, quantity, policy=self,
                                       batch_slots=len(queued_new_identities) + 1)
                        if blocking else len(queued_new_identities) < reserved_free_slots):
                    if blocking:
                        make_room_for_home_take(self, snapshot)
                    continue
            if not home_take_admission.admit(self, snapshot, candidate, quantity):
                # The executor would refuse and release it, and this binder would bind it
                # again on the next decision (n1-a life-545 2026-11-27 03:11).  A refused
                # digger settles its wait here as the executor's refusal settles it.
                if candidate.is_digging_tool:
                    self._home_digger_withdraw_pending = False
                continue
            queued.append((candidate, quantity))
            queued_classes.add(item_class)
            if needs_slot:
                queued_new_identities.add(move_identity)
        if not queued or realm_spell_book.spare_take(snapshot, queued[0][0]):
            return False

        primary, quantity = queued[0]
        primary_signature = self._item_signature(primary)
        self._home_pending_item = primary_signature
        self._requeue_home_withdrawal(primary_signature)
        self._home_pending_quantity = quantity
        self._home_pending_quantities[primary_signature] = quantity
        for candidate, candidate_quantity in queued[1:]:
            signature = self._item_signature(candidate)
            if signature == primary_signature or signature in self._home_pending_batch:
                continue
            self._home_pending_quantities[signature] = candidate_quantity
            self._home_pending_batch.append(signature)
        self._home_procurement_batch_active = bool(self._home_pending_batch)
        self._home_withdrawal_queued = True
        self._home_procurement_probe = self._procurement_class(primary)
        return True

    def _record_home_gate(
        self,
        snapshot: Snapshot,
        item: StoreItem,
        result: ProcurementHomeGate,
        branch: str,
        *,
        wrapper_fallthrough: str | None = None,
    ) -> ProcurementHomeGate:
        """Record a gate return without participating in its decision."""
        previous = self._home_gate_telemetry
        if (
            branch.startswith("evaluate-")
            and previous.get("decision_sequence") == self._decision_sequence
            and str(previous.get("branch", "")).startswith("wrapper-")
        ):
            return result
        item_class = self._procurement_class(item)
        matches = [
            known for known in self._home_knowledge_items
            if self._procurement_class_matches(known, item_class)
        ]
        candidate = self._home_procurement_candidate(item_class)
        fails = self._town_visit_ledger.approach_fails[STORE_HOME]
        limit = self._town_store_visit_limit(STORE_HOME)
        attempted = STORE_HOME in self._town_store_attempted
        viable_signatures = {
            self._item_signature(known)
            for known in matches
            if known.count > 0 and (not known.is_torch or known.fuel > 0)
        }
        all_viable_deferred = bool(viable_signatures) and all(
            signature in self._deferred_home_items for signature in viable_signatures
        )
        retried_deferred = getattr(
            self, "_retried_deferred_home_items", set()
        )
        retried_signatures = viable_signatures.intersection(retried_deferred)
        fresh_retry_failed = bool(
            branch == "wrapper-withdraw-failed-stock-present"
            and all_viable_deferred
            and viable_signatures.issubset(retried_deferred)
        )
        if not attempted:
            self._home_latch_active = None
        self._home_gate_telemetry = {
            "result": (
                "allow" if result is ProcurementHomeGate.ALLOW_PURCHASE
                else result.value
            ),
            "branch": branch,
            "item": {
                "tval": item.tval, "sval": item.sval, "letter": item.letter,
                "price": item.price,
                "category": self._purchase_diagnostic_category(item),
            },
            "candidate": (
                {"identity": self._item_signature(candidate)}
                if candidate is not None else None
            ),
            "candidate_absence_census": {
                "class_matches": len(matches),
                "excluded_as_deferred": sum(
                    self._item_signature(known) in self._deferred_home_items
                    for known in matches
                ),
                "zero_count": sum(known.count <= 0 for known in matches),
                "torch_no_fuel": sum(
                    known.is_torch and known.fuel <= 0 for known in matches
                ),
            } if candidate is None else None,
            "deferred_matches": [
                {
                    "identity": self._item_signature(known),
                    "site": getattr(self, "_deferred_home_item_sites", {}).get(
                        self._item_signature(known), "legacy-unattributed"
                    ),
                }
                for known in matches
                if self._item_signature(known) in self._deferred_home_items
                and known.count > 0
                and (not known.is_torch or known.fuel > 0)
            ],
            "deferred_retry": {
                "attempted_signatures": [
                    list(signature) for signature in sorted(retried_signatures)
                ],
                "fresh_attempt_made": fresh_retry_failed,
                "fresh_attempt_failed": fresh_retry_failed,
            },
            "inputs": {
                "knowledge_current": self._home_knowledge_current,
                "knowledge_invalidated": self._home_knowledge_invalidated,
                "attempted": attempted,
                "blocked_store": self._town_store_blocked_under_applicable_bound(STORE_HOME),
                "fails_at_limit": fails >= limit,
                "approach_fails": fails,
                "unsatisfied_passes": self._town_visit_ledger.unsatisfied_passes[STORE_HOME],
                "visit_limit": limit,
            },
            "wrapper_fallthrough": wrapper_fallthrough,
            "home_latch": {
                "active": self._home_latch_active,
                "history": list(self._home_latch_history),
            },
            "withdraw_failure": (
                dict(getattr(self, "_home_procurement_withdraw_failure", None))
                if getattr(self, "_home_procurement_withdraw_failure", None)
                is not None else None
            ),
            "decision_sequence": self._decision_sequence,
            "turn": snapshot.turn,
        }
        return result

    def _home_quest_launcher_key(self, snapshot: Snapshot) -> str | None:
        store = snapshot.store
        profile = self._carry_procurement_strategy(snapshot)
        if store is None or store.store_type != STORE_HOME or profile is None:
            self._home_quest_launcher_seen_pages.clear()
            return None
        preferred = self._preferred_home_quest_launcher(snapshot, profile)
        if preferred is None:
            self._home_quest_launcher_seen_pages.clear()
            return None
        signature = self._item_signature(preferred)
        candidate = next(
            (
                item for item in store.items
                if self._item_signature(item) == signature
            ),
            None,
        )
        if candidate is not None:
            self._home_quest_launcher_seen_pages.clear()
            self._home_pending_item = signature
            self._home_pending_slot = None
            self._home_candidate_waiting = False
            self.last_reason = "home:queue-quest-launcher-withdraw"
            return LEAVE_STORE_KEY
        page = tuple(
            (item.letter, item.name, item.tval, item.sval)
            for item in store.items
        )
        if page not in self._home_quest_launcher_seen_pages:
            self._home_quest_launcher_seen_pages.add(page)
            self.last_reason = "home:seek-quest-launcher-page"
            return " "
        self._home_quest_launcher_seen_pages.clear()
        return None

    def _home_food_candidate(self, snapshot: Snapshot) -> InventoryItem | None:
        """Home's food for this eater (MAINTAINABILITY.md rule 1: the board's food type).

        A MANA eater eats a device's charges (``_home_mana_food_candidate``); everyone else eats
        food: the largest aware stack of a ration-class food (FOOD_MIN_SVAL, as
        policy_fundraising ``_fundraising_facts`` counts Home food).  n1-a life-545 2026-11-27:
        the Rogue's fundraising food need queued Home's Identify staff as food.
        """
        if snapshot.player.food_type == FOOD_TYPE_MANA:
            return self._home_mana_food_candidate()
        if not self._home_knowledge_current:
            return None
        foods = [item for item in self._home_knowledge_items
                 if item.tval == TVAL_FOOD and item.aware and item.sval >= FOOD_MIN_SVAL]
        return max(foods, key=lambda item: (item.count, self._item_signature(item)), default=None)

    def _home_mana_food_candidate(self) -> InventoryItem | None:
        """Cheapest edible Home device, including unidentified devices."""
        if not self._home_knowledge_current:
            return None
        candidates = [
            item
            for item in self._home_knowledge_items
            if item.is_wand_staff and (not item.known or item.charges > 0)
        ]
        if not candidates:
            return None
        return min(
            candidates,
            key=lambda item: (
                self._is_useful_device(item),
                self._stack_charges(item),
                self._item_signature(item),
            ),
        )
