from __future__ import annotations
from hengbot.class_roles import plays_as_warrior
from hengbot import home_full_relief
from hengbot.home_full_relief import relief_of
from hengbot.town_pack_budget import (free_slots, home_take_fits, identify_floor_reserve_use, identify_staff_take_room, incoming_slots,
                                      purchase_fits, room_assumed, supply_floor_reserve_use, survival_food_fits)
from hengbot.item_identity import display_signature, sale_identity, sale_identity_of_signature
from hengbot.item_identity import same_memory
from hengbot import angband_finale, food_supply
from hengbot import home_take_admission, pack_weight_answer, sale_progress, store_potion_stock, store_settlement
from hengbot.shop_purchase_dispatch import next_purchase_key, past_unbindable_sale
from hengbot.equipment_route_handoff import equipment_route_key, refuses_route
from hengbot.town_pack_headroom import acquisition_waits
from hengbot import casting_stat_drain, heroism_potion, realm_spell_book, torch_release, town_pack_headroom
from hengbot import experience_restore, town_parted_kinds
from hengbot import trap_detection_scrolls
from hengbot import bm_destruction_fund, bm_tour, destruction_means, gate_ware_wait, purchase_source_journal
from hengbot.item_reservation import (
    item_available, purchase_funded, purse_pays, reserved_item_command, store_item_key,
    outpost_fare_sale_quantity,
)

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
    STORE_OPERATION as CLAIM_STORE_OPERATION,
)
from hengbot.town_hold import claim_family_of as town_claim_family_of
from hengbot.town_hold import home_hold_board as town_home_hold_board
from hengbot.town_hold import home_sequence_has_holder as town_home_sequence_has_holder
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.town_hold import open_execution_delegation as town_open_execution_delegation
from hengbot.policy_constants import AMMO_CARRY_TARGET, FUNDRAISING_START_GOLD, QUAFF_KEY, TORCH_THROW_MAX_DEPTH, TOWN_IDS_WITH_HOME, ZUL_TOWN_ID, MANA_FOOD_DEVICE_TARGET, BUY_KEY, BUY_CONFIRM_SUFFIX, FOOD_MIN_SVAL, FOOD_TYPE_RATION, FOOD_TYPE_MANA, FUNDRAISING_GOLD_TARGET, IDENTIFY_PURCHASE_MAX, LEAVE_STORE_KEY, DIGGER_WIELD_LIMIT, PACK_CAPACITY, HOME_BATCH_RESERVED_SLOTS, SELL_KEY, SELL_ATTEMPT_LIMIT, STORE_RESTOCK_WAIT_TURNS, STORE_RESTOCK_REASON_NAMES, STORE_RESTOCK_REST_GAME_TURNS, STORE_ACCEPTED_TVALS, STORE_STUCK_LIMIT, TORCH_THROW_TARGET, town_travel_store_key, CROSS_TOWN_SHOPPING_RESERVE, SHOP_APPROACH_STUCK_LIMIT, TOWN_TELEPORT_COST, WAIT_KEY
from hengbot.policy_types import StoreVisitPhase, TownNeed, CrossTownShoppingExpedition, ProcurementHomeGate
from hengbot.policy_constants import BLACK_MARKET_WAITS, TOWN_CYCLE_BREAK_LIMIT
from hengbot.policy_constants import STAFF_IDENTIFY_MIN_CHARGES
from hengbot.model import PLAYER_CLASS_WARRIOR, STORE_ALCHEMIST, STORE_ARMOURY, STORE_BLACK, STORE_BOOK, STORE_GENERAL, STORE_HOME, STORE_MAGIC, STORE_TEMPLE, STORE_WEAPON, SV_LITE_TORCH, SV_POTION_RESISTANCE, SV_POTION_SPEED, SV_POTION_CURE_CRITICAL, SV_POTION_HEALING, RESTORE_POTION_SVAL_BY_STAT, SV_ROD_LITE, SV_SCROLL_IDENTIFY, SV_SCROLL_STAR_IDENTIFY, SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE, SV_SCROLL_ENCHANT_WEAPON_TO_HIT, SV_SCROLL_ENCHANT_WEAPON_TO_DAM, SV_STAFF_IDENTIFY, SV_WAND_STONE_TO_MUD, SV_HAFTED_WIZSTAFF, TVAL_FOOD, TVAL_LITE, TVAL_POTION, TVAL_ROD, TVAL_SCROLL, TVAL_STAFF, TVAL_WAND, TVAL_HAFTED, TVAL_SHOT, TVAL_ARROW, TVAL_BOLT, TVAL_BOW, TVAL_DIGGING, TVAL_POLEARM, TVAL_SWORD, TVAL_BOOTS, TVAL_GLOVES, TVAL_HELM, TVAL_CROWN, TVAL_SHIELD, TVAL_CLOAK, TVAL_SOFT_ARMOR, TVAL_HARD_ARMOR, TVAL_DRAG_ARMOR, InventoryItem, MonsterState, Position, Snapshot, StoreItem
from hengbot.town_arbiter import _new_town_turn_arbiter
from hengbot.home_errand import HomeErrandRequest
from hengbot.home_visit import HomeVisitKind
from hengbot.quest_strategies import heal_potion_sval, is_heal_potion_for
from hengbot.model import SV_POTION_EXPERIENCE, SV_POTION_RESTORE_EXP
from math import ceil
from hengbot.equipment_optimizer import equipment_identity, random_teleport_is_suppressed
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.store_sale import has_positive_sale_value, sale_monrace
from hengbot.model import SPELLBOOK_TVALS, TVAL_HISSATSU_BOOK
from hengbot.ammo_carry import is_plain_store_ammo
import re
from dataclasses import replace
from hengbot.policy_instore import InStoreMixin
from hengbot import launcher_upgrade
from hengbot import finale_prep, optional_stock, quest_optional_carry
from hengbot import home_pass_charge, home_supply_cap, overweight_departure
from hengbot import ability_gear, approach_answer, approach_walk, consumable_policy, me_capability, me_device_policy, me_staff_sequence, zul_trip
from hengbot.never_dispose import never_disposed
from hengbot import home_identify_backlog
from hengbot import deep_detection_rod, finale_bm_tour, finale_teleport_tour, fundraising_route, restore_mana_target, teleport_away_carry
from hengbot import item_fate, item_use_route, town_visit_plan
from hengbot import fundraising_survival, mining_loadout, mining_oil_sale, slot_lending, toolless_set
from hengbot.magic_eater_devices import (
    drained_staple_relief, is_mana_food_ware, staple_surplus_for_sale,
)
from hengbot.town_hold import hold_claims, offered_steps
from hengbot.purchase_rungs import (
    PurchaseContext,
    PurchaseMatch,
    PurchaseRung,
    PurchaseSelection,
    TIER_PRIORITY,
    purchase_rung_retention,
    purchase_rung_tier,
    short_money_choice,
    tier_rank,
)



def _ration_food_ware(items, gold: int):
    """The page's ordinary food the departure buys within ``gold`` (food_supply.procurement_food:
    a Ration or Waybread before a Biscuit), or None.  The one choice of every ordinary-food row."""
    return next((it for it in food_supply.procurement_order(items) if it.price <= gold), None)

class _ShoppingApproachEmission(str):
    """A direction carrying the identity of the producer that emitted it."""

    def __new__(cls, key: str, provenance: object):
        value = super().__new__(cls, key)
        value.approach_provenance = provenance
        return value

    def __reduce__(self):
        return type(self), (str(self), self.approach_provenance)


class _SignatureScopedStoreVerdict(str):
    """A named attempted-store value that cannot expire on elapsed turns."""

    def __rsub__(self, _other: object) -> int:
        return 0


# The observe-and-leave rounds of one shop at the same gold and pack after which the visit
# settles it (``_note_observed_without_operation``): the town's cycle-break limit, the second
# fruitless round is the cycle (TOWN_CYCLE_BREAK_LIMIT, policy_constants).  The settlement holds
# (``_store_settled_for_visit``) until the gold grows past the settled purse or the shelf can
# have turned over (STORE_RESTOCK_WAIT_TURNS, the remembered page's own validity).
OBSERVED_WITHOUT_OPERATION_LIMIT = TOWN_CYCLE_BREAK_LIMIT
# The requesters whose walk into a shop is itself the reading of its shelf, settled by their own
# freshness and fallback (me_staff_sequence ``_fresh_pages``/fundraise, the quest openings'
# supplier stage): the remembered page's dry run is not their answer
# (``_store_observed_unavailable``; the settled-store ledger still is).
SHELF_READING_REQUESTERS = frozenset({"quest-request"})
# The Home is settled the same way, from its entries (``_note_home_entry``): the second entry at
# one gold, pack and Home listing proves the visit before it changed nothing, and the Home stays
# settled while the gold and the pack stay as they were (no restock: only an operation changes it).
# n1-a life-537 (2026-11-25) and life-545 (2026-11-27) re-entered the Home at one state until
# town:blocked:stage-deadline:home through the Home's exemption from the shops' rule.


class ShopMixin(InStoreMixin):
    def _required_departure_supply_reserve(
        self, snapshot: Snapshot, *, excluded_kinds: frozenset = frozenset(),
        quest_carry: bool = True,
    ) -> int | None:
        """Return the known cost of unmet required stock, or unknown.

        Prices come from emitter-observed shelves retained by
        ``_observe_departure_prices``.  An unknown required price is not zero:
        optional Black Market spending is refused until that price is known.
        """
        from hengbot.model import (
            SV_FLASK_OIL,
            SV_LITE_LANTERN,
            SV_SCROLL_TELEPORT,
            SV_SCROLL_WORD_OF_RECALL,
            TVAL_FLASK,
        )
        from hengbot.policy_constants import STAFF_IDENTIFY_MIN_CHARGES

        reserve = 0

        def add(category: str, missing: int, kinds: tuple | None = None) -> bool:
            nonlocal reserve
            if missing <= 0:
                return True
            known = self._observed_departure_prices.get(category)
            if known is None:
                base_kinds = kinds if kinds is not None else {
                    "recall": ((TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL),),
                    "teleport": ((TVAL_SCROLL, SV_SCROLL_TELEPORT),),
                    "cure-critical": ((TVAL_POTION, SV_POTION_CURE_CRITICAL),),
                    "oil": ((TVAL_FLASK, SV_FLASK_OIL),),
                    "light": (
                        (TVAL_LITE, SV_LITE_TORCH),
                        (TVAL_LITE, SV_LITE_LANTERN),
                    ),
                    "identify-staff": ((TVAL_STAFF, SV_STAFF_IDENTIFY),),
                }.get(category, ())
                base_prices = [
                    self._baseitem_costs[kind]
                    for kind in base_kinds
                    if self._baseitem_costs.get(kind, 0) > 0
                ]
                if category == "food":
                    base_prices.extend(
                        price for (tval, sval), price in self._baseitem_costs.items()
                        if tval == TVAL_FOOD and food_supply.FOOD_VALUE_BY_SVAL.get(sval, 0)
                        >= food_supply.RATION_FOOD_VALUE and price > 0
                    )
                if base_prices:
                    known = (min(base_prices), 1)
            if known is None:
                return False
            price, units = known
            reserve += ceil(missing / units) * price
            return True

        ledger = self._supply_ledger(snapshot, self._planned_depth())
        price_category = {"cure": "cure-critical"}
        for status in ledger.values():
            if status.kind in excluded_kinds:
                continue
            missing = max(0, status.required_departure - status.count)
            if missing and not add(price_category.get(status.kind, status.kind), missing):
                return None

        if not self._light_ready(snapshot) and not add("light", 1):
            return None

        if not self._identify_staff_ready(snapshot):
            missing = max(
                0,
                STAFF_IDENTIFY_MIN_CHARGES
                - self._total_identify_staff_charges(snapshot),
            )
            if not add("identify-staff", missing):
                return None

        strategy = self._carry_procurement_strategy(snapshot) if quest_carry else None
        if strategy is not None:
            for name, status in self._quest_carry_status(
                snapshot, strategy.required_force
            ).items():
                missing = max(
                    0, int(status["required"]) - int(status["measured"])
                )
                if missing and not add(f"quest-carry:{name}", missing):
                    return None
            for category, kind, carried, required in self._strategy_potion_needs(
                snapshot, strategy.required_force
            ):
                missing = max(0, required - carried)
                if missing and not add(category, missing, (kind,)):
                    return None
        return reserve

    def _full_departure_resupply_reserve(self, snapshot: Snapshot) -> int | None:
        """The gold every optional purchase leaves: one full resupply of the departure stock
        (``_departure_resupply_cost``) still whole once this departure's own shortage is paid.

        USER DECISION 2026-10-08 「必需品1回分の補充代を残す」 applies to the optional purchases only;
        required purchases (*Destruction*, Restore Life Levels) keep
        ``_required_departure_supply_reserve``.

        The coming departure's unmet supplies (``_required_departure_supply_reserve``) are bought in
        the same visit, out of the same purse, and with a supply this town's shops cannot complete
        (``_cross_town_local_shortfall``) the supplier circuit's fares too
        (CROSS_TOWN_SHOPPING_RESERVE, the circuit's own line): both stand beside the resupply, else
        they are paid from it.  n1-b life-476 2027-01-01 12:21:26: a Potion of Resistance for 11,097
        of 14,719 gold left the one resupply (3,622); Cure Critical Wounds and a fare took it to
        1,835 in the same visit, two dives earned nothing and the visits after had no gold for the
        potions (town:blocked:repetition at 13:04 with 1 gold)."""
        resupply = self._departure_resupply_cost(snapshot)
        # The quest's carry is no survival supply: the resupply prices it once already.
        short = self._required_departure_supply_reserve(snapshot, quest_carry=False)
        if resupply is None or short is None:
            return None
        return resupply + short + self._departure_supplier_fare(snapshot)

    def _departure_supplier_fare(self, snapshot: Snapshot) -> int:
        """The supplier circuit's fares while a departure supply is short that this town's shops are
        known not to complete; 0 otherwise."""
        return CROSS_TOWN_SHOPPING_RESERVE if any(
            category in BLACK_MARKET_WAITS and self._cross_town_local_shortfall(snapshot, category, missing)
            for category, missing in self._cross_town_shortages(snapshot)) else 0

    def _black_market_supply_waits(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """A departure supply (BLACK_MARKET_WAITS) on the Black Market's shelf is left there while an
        ordinary shop can still sell it at a lower price the purse pays: this town's own suppliers,
        or, once they are known short, a town the supplier circuit has yet to ask, its fares
        included (``_cross_town_shopping_key``'s own line).  With every town asked, or the trip not
        paid, it is bought as before.

        n1-b life-476 2027-01-01 10:05-13:04: 44 Potions of Cure Critical Wounds for 63,819 gold
        here (1,339-1,527 each), the Temples' at 110-121."""
        store = snapshot.store
        if store is None or store.store_type != STORE_BLACK:
            return False
        supplied = self._cross_town_item_categories(item)
        category, missing = next(
            ((name, count) for name, count in self._cross_town_shortages(snapshot)
             if name in supplied and name in BLACK_MARKET_WAITS), (None, 0))
        known = None if category is None else fundraising_survival.known_price(self, category)
        if known is None or item.price * known[1] <= known[0]:
            return False
        cost = ceil(missing / known[1]) * known[0]
        if not self._cross_town_local_shortfall(snapshot, category, missing):
            return purse_pays(self, snapshot, cost)
        circuit = self._cross_town_shopping
        tried = () if circuit is None else circuit.tried_towns
        # The circuit's line already holds the way home, which ``purse_pays`` keeps by itself.
        fares = CROSS_TOWN_SHOPPING_RESERVE - self._outpost_return_fare(snapshot)
        return purse_pays(self, snapshot, cost, keep=fares) and any(
            town not in tried and not self._cross_town_known_sold_out(snapshot, town, [category])
            for town in self._cross_town_candidate_order(snapshot))

    def _shelf_row_refused(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """No purchase order takes this shelf row: the town's sale would sell it at once
        (item_use_route ``surplus``), or an ordinary shop is asked for it first
        (``_black_market_supply_waits``)."""
        return (item_use_route.surplus(self, snapshot, item)
                or self._black_market_supply_waits(snapshot, item))

    def _departure_resupply_cost(self, snapshot: Snapshot) -> int | None:
        """Return the known cost to rebuy the full required departure stock.

        Prices come from emitter-observed shelves retained by
        ``_observe_departure_prices``.  This holds the full target quantity even
        when the carried supply currently meets it.  An unknown required price
        is not zero: optional spending is refused until that price is known.
        """
        from hengbot.model import (
            SV_FLASK_OIL,
            SV_LITE_LANTERN,
            SV_SCROLL_TELEPORT,
            SV_SCROLL_WORD_OF_RECALL,
            TVAL_FLASK,
        )
        from hengbot.policy_constants import QUEST_AMMO_TVALS, QUEST_POTION_SVALS, QUEST_SCROLL_SVALS
        from hengbot.policy_constants import (
            MANA_FOOD_CHARGE_TARGET,
            MANA_FOOD_DEVICE_TARGET,
            STAFF_IDENTIFY_MIN_CHARGES,
            STAFF_IDENTIFY_MIN_DEPTH,
        )

        reserve = 0
        observed_prices = getattr(self, "_observed_departure_prices", {})
        baseitem_costs = getattr(self, "_baseitem_costs", {})

        def base_kinds(category: str) -> tuple[tuple[int, int], ...] | None:
            category = category.removeprefix("quest-carry:")
            fixed = {
                "recall": ((TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL),),
                "teleport": ((TVAL_SCROLL, SV_SCROLL_TELEPORT),),
                "cure-critical": ((TVAL_POTION, SV_POTION_CURE_CRITICAL),),
                "oil": ((TVAL_FLASK, SV_FLASK_OIL),),
                "light": (
                    (TVAL_LITE, SV_LITE_TORCH),
                    (TVAL_LITE, SV_LITE_LANTERN),
                ),
                "identify-staff": ((TVAL_STAFF, SV_STAFF_IDENTIFY),),
                "throwing_items.lit_torch": ((TVAL_LITE, SV_LITE_TORCH),),
                "launcher": (),
                "launcher.average_damage": (),
                "utility_tools.wall_breach": (
                    (TVAL_WAND, SV_WAND_STONE_TO_MUD),
                ),
            }
            if category in fixed:
                if category in {"launcher", "launcher.average_damage"}:
                    return tuple(
                        kind for kind in baseitem_costs if kind[0] == TVAL_BOW
                    )
                if category == "utility_tools.wall_breach":
                    return fixed[category] + tuple(
                        kind for kind in baseitem_costs
                        if kind[0] == TVAL_DIGGING
                    )
                return fixed[category]
            if category.startswith("throwing_items."):
                name = category.partition(".")[2]
                ammo_tval = (
                    self._equipped_launcher(snapshot).ammo_tval
                    if name == "launcher_ammo"
                    and self._equipped_launcher(snapshot) is not None
                    else QUEST_AMMO_TVALS.get(name)
                )
                return (
                    tuple(kind for kind in baseitem_costs if kind[0] == ammo_tval)
                    if ammo_tval is not None else None
                )
            if category.startswith("required_scrolls."):
                sval = QUEST_SCROLL_SVALS.get(category.partition(".")[2])
                return ((TVAL_SCROLL, sval),) if sval is not None else None
            if category.startswith("required_potions."):
                sval = QUEST_POTION_SVALS.get(category.partition(".")[2])
                return ((TVAL_POTION, sval),) if sval is not None else None
            if category == "food":
                if snapshot.player.food_type == FOOD_TYPE_MANA:
                    return tuple(
                        kind for kind in baseitem_costs
                        if kind[0] in {TVAL_WAND, TVAL_STAFF}
                    )
                return tuple(
                    kind for kind in baseitem_costs
                    if kind[0] == TVAL_FOOD and food_supply.FOOD_VALUE_BY_SVAL.get(kind[1], 0)
                    >= food_supply.RATION_FOOD_VALUE
                )
            if category == "quest-carry:launcher":
                return tuple(kind for kind in baseitem_costs if kind[0] == TVAL_BOW)
            if category == "quest-carry:launcher.average_damage":
                return tuple(kind for kind in baseitem_costs if kind[0] == TVAL_BOW)
            if category.startswith("quest-carry:throwing_items."):
                return base_kinds(category.removeprefix("quest-carry:"))
            if category.startswith(("quest-carry:required_scrolls.", "quest-carry:required_potions.")):
                return base_kinds(category.removeprefix("quest-carry:"))
            if category == "quest-carry:utility_tools.wall_breach":
                return base_kinds("utility_tools.wall_breach")
            return None

        def add(
            category: str, target: int, *, minimum_units: int = 1,
            kinds: tuple | None = None,
        ) -> bool:
            nonlocal reserve
            if target <= 0:
                return True
            known = observed_prices.get(category)
            if known is None:
                kinds = kinds if kinds is not None else base_kinds(category)
                if kinds is None:
                    return False
                base_prices = [
                    baseitem_costs[kind]
                    for kind in kinds
                    if baseitem_costs.get(kind, 0) > 0
                ]
                if base_prices:
                    known = (min(base_prices), 1)
            if known is None:
                return False
            price, units = known
            reserve += max(minimum_units, ceil(target / units)) * price
            return True

        ledger = self._supply_ledger(snapshot, self._planned_depth())
        price_category = {"cure": "cure-critical"}
        for status in ledger.values():
            target = max(0, status.required_departure)
            minimum_units = (
                MANA_FOOD_DEVICE_TARGET
                if status.kind == "food"
                and snapshot.player.food_type == FOOD_TYPE_MANA
                else 1
            )
            if (
                status.kind == "food"
                and snapshot.player.food_type == FOOD_TYPE_MANA
            ):
                target = max(target, MANA_FOOD_CHARGE_TARGET)
            if target and not add(
                price_category.get(status.kind, status.kind),
                target,
                minimum_units=minimum_units,
            ):
                return None

        if (
            self._planned_depth() >= 2
            and not self._owns_usable_permanent_light(snapshot)
            and not add("light", 1)
        ):
            return None

        strategy = self._carry_procurement_strategy(snapshot)
        quest_requires_identify = (
            strategy is not None
            and bool(strategy.engagement_plan.get("carry_identify_staff"))
        )
        if (
            self._planned_depth() >= STAFF_IDENTIFY_MIN_DEPTH
            or quest_requires_identify
        ):
            if not add("identify-staff", STAFF_IDENTIFY_MIN_CHARGES):
                return None

        if strategy is not None:
            for name, status in self._quest_carry_status(
                snapshot, strategy.required_force
            ).items():
                target = max(0, int(status["required"]))
                if target and not add(f"quest-carry:{name}", target):
                    return None
            for category, kind, _carried, required in self._strategy_potion_needs(
                snapshot, strategy.required_force
            ):
                if required > 0 and not add(category, required, kinds=(kind,)):
                    return None
        return reserve

    def _strategy_potion_needs(
        self, snapshot: Snapshot, force: dict
    ) -> tuple[tuple[str, tuple[int, int], int, int], ...]:
        """(price category, potion kind, carried, required) of a strategy's potions."""
        return (
            ("quest:speed", (TVAL_POTION, SV_POTION_SPEED),
             self._exact_potion_count(snapshot, SV_POTION_SPEED),
             me_capability.force_count(self, snapshot, force, "speed_potions")),
            ("quest:healing", (TVAL_POTION, heal_potion_sval(force)),
             self._strategy_heal_potion_count(snapshot, force),
             int(force.get("heal_potions", 0))),
        )

    def _arbiter_close_store_visit(self, owner: str, outcome: str) -> None:
        """Close only a visit resource owned by the yielding token family."""
        visit = self._store_visit
        if visit is None:
            return
        aliases = {
            "store-router": {"store-router"},
            "shop-buy": {"shop-handler", "shop-one-shot"},
            "shop-sell": {"shop-handler", "shop-one-shot"},
            "home-visit": {"home-one-shot"},
            "equipment-txn": {"equipment-transaction"},
        }
        if visit.owner == owner or visit.owner in aliases.get(owner, set()):
            self._close_store_visit(outcome)

    @staticmethod
    def _inventory_item_from_store_item(item: StoreItem) -> InventoryItem:
        """Project an observed Home ware onto the canonical ~9 item contract."""
        return InventoryItem(
            slot=item.letter,
            name=item.name,
            count=item.count,
            tval=item.tval,
            sval=item.sval,
            aware=item.aware,
            known=item.known,
            fully_known=item.fully_known,
            charges=item.charges,
            pval=item.pval,
            is_equipment=item.is_equipment,
            is_ego=item.is_ego,
            is_artifact=item.is_artifact,
            is_cursed=item.is_cursed,
            inscription=item.inscription,
            is_broken=item.is_broken,
            to_h=item.to_h,
            to_d=item.to_d,
            to_a=item.to_a,
            ac=item.ac,
            damage_dice_num=item.damage_dice_num,
            damage_dice_sides=item.damage_dice_sides,
            known_flags=item.known_flags,
            pseudo_feeling=item.pseudo_feeling,
            weight=item.weight,
            weapon_proficiency=item.weapon_proficiency,
        )

    def _release_invalid_store_visit(self, snapshot: Snapshot) -> None:
        """Release a visit whose lifecycle has no remaining work."""
        visit = self._store_visit
        if (
            visit is not None
            and visit.operation_posted
            and not visit.operation_released
            and snapshot.store is None
            and visit.posted_sequence is not None
            and self._decision_sequence - visit.posted_sequence
            >= STORE_STUCK_LIMIT
        ):
            self._close_store_visit("posted-entry-unobserved")
            visit = None
        if (
            visit is not None
            and visit.operation_released
            and not visit.operation_effect_observed
            and visit.posted_sequence is not None
            and self._decision_sequence - visit.posted_sequence
            >= STORE_STUCK_LIMIT
        ):
            self._close_store_visit("released-operation-effect-unobserved")
            visit = None
        plan = self._town_errand_plan
        required_store = None
        released_stores: set[int] = set()
        if plan is not None:
            released_stores = set(plan.completed_this_visit) | set(
                plan.blocked_this_visit
            )
            if plan.index < len(plan.stops):
                candidate = plan.stops[plan.index]
                if plan.need_categories.get(candidate):
                    required_store = candidate
        if visit is not None and (
            visit.phase == StoreVisitPhase.CLOSED
            or visit.operation_effect_observed
            or not snapshot.in_town
            or (
                visit.owner == "town-errand"
                and visit.phase
                in (StoreVisitPhase.APPROACHING, StoreVisitPhase.ENTERING)
                and not visit.operation_posted
                and not self._can_resume_magic_shelf(snapshot)
                and visit.store_type in released_stores
                and required_store is not None
                and visit.store_type != required_store
            )
        ):
            outcome = (
                "required-stop-changed"
                if visit.store_type in released_stores
                and required_store is not None
                and visit.store_type != required_store
                else self._store_visit.outcome or "completed"
            )
            self._close_store_visit(outcome)

    def _find_light_sale(self, snapshot: Snapshot) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda it: (
                self._is_spare_lantern(snapshot, it)
                or (it.is_torch and it.count > TORCH_THROW_TARGET
                    # Owner 2026-11-12: released torches go Home, not on sale.
                    and not torch_release.released(self, snapshot))
            )
            and self._retention_surplus(snapshot, it) > 0
            and self._store_accepts_sale(STORE_GENERAL, it)
            and item_available(self, snapshot, it, "shop-sell", "sell")
            and display_signature(it) not in self._unsellable_items,
        )

    def _cheapest_exchange_item(
        self, snapshot: Snapshot, among: list[InventoryItem] | None = None,
    ) -> InventoryItem | None:
        """The cheapest surplus stack, of ``among`` when given; surplus is judged on the whole pack."""
        candidates = [
            item
            for item in (snapshot.inventory if among is None else among)
            if not item.is_recall_scroll
            and not self._is_high_value_book(item)
            and self._entire_stack_is_surplus(snapshot, item)
            and not (
                item.is_digging_tool
                and self._disposal_protected_by_identification(item)
            )
            and item_base_cost(item, self._baseitem_costs) is not None
            and self._item_signature(item) not in self._undestroyable_sigs
        ]
        return min(
            candidates,
            key=lambda item: (item_base_cost(item, self._baseitem_costs), item.slot),
            default=None,
        )

    @staticmethod
    def _store_item_is_supply(item: StoreItem, kind: str) -> bool:
        if kind in {"remove-curse", "star-remove-curse"}:
            return item.tval == TVAL_SCROLL and (
                item.sval == SV_SCROLL_STAR_REMOVE_CURSE
                or (kind == "remove-curse" and item.sval == SV_SCROLL_REMOVE_CURSE)
            )
        if kind == "recall":
            # A Rod of Recall is the departure's read (_recall_supply_units);
            # no store the ledger names sells one, so it is a Home supply.
            return item.is_recall_scroll or item.is_recall_rod
        if kind == "teleport":
            return item.is_teleport_scroll
        if kind == "cure":
            return item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL
        if kind == "oil":
            return item.is_oil
        if kind == "food":
            return item.tval == TVAL_FOOD and item.sval >= FOOD_MIN_SVAL
        return False

    def _staged_buy_identity(self, store, operation_key: str) -> tuple | None:
        """The shelf ware a one-shot buy key names on the page it was composed on."""
        if not operation_key.startswith(BUY_KEY) or len(operation_key) < 2:
            return None
        ware = next((w for w in store.items if w.letter == operation_key[1]), None)
        if ware is None:
            return None
        return (self._item_signature(ware), ware.price, ware.count > 1)

    def _staged_buy_matches_page(self, snapshot: Snapshot, visit) -> bool:
        """Whether the staged buy's letter still names its ware on this page.

        n1-c life-222: the weapon store's page was observed inside its
        maintenance interval, so that entry did not maintain it (cmd-store.cpp
        do_cmd_store advances ``last_visit`` only when maintenance runs).  The
        re-entry nine turns later crossed the interval, the shelf shrank from
        19 to 15 wares, and the staged ``pp6`` named a row that no longer
        existed, so the purchase prompt stuck.  A letter is only valid on the
        page it was read from.  When this page shows a different ware (or
        none) at the staged letter, no buy is sent: the visit ends and this
        page is observed like any other, so the next purchase is composed from
        the page the game shows.
        """
        identity = visit.operation_item_identity
        if identity is None or self._staged_buy_identity(
            snapshot.store, visit.operation_key
        ) == identity:
            return True
        self._shop_selector_diagnostics["staged_buy_stale_page"] = {
            "store": visit.store_type,
            "staged_key": visit.operation_key,
            "signature": list(identity[0]),
            "price": identity[1],
            "page_letters": "".join(w.letter for w in snapshot.store.items),
        }
        self._store_entry_wait_owner = None
        self._store_entry_wait_turn = None
        self._town_visit_ledger.pending_store_transaction = None
        self._town_visit_ledger.pending_store_context_waits = 0
        self._close_store_visit("one-shot-buy-stale-page")
        return False

    def _release_staged_store_operation(self, snapshot: Snapshot) -> str | None:
        """Release the one bound tail after its matching store page is fresh."""
        visit = self._store_visit
        if (
            snapshot.store is None
            or visit is None
            or not visit.operation_posted
            or visit.operation_released
            or visit.operation_key is None
            or snapshot.store.store_type != visit.store_type
            or visit.posted_turn is None
            or snapshot.turn < visit.posted_turn
        ):
            return None
        if (visit.store_type == STORE_HOME
                and self._inventory_overweight(snapshot)
                and self._home_is_full(snapshot)
                and visit.operation_key.startswith(SELL_KEY)
                and self._home_atomic_deposit_pending is not None):
            # The entry command was posted; its deposit tail was not. The
            # freshly opened full page supersedes that staged weight batch.
            entries = self._home_atomic_deposit_pending[0]
            self._begin_home_full_relief(snapshot, entries)
            self._home_atomic_deposit_pending = None
            self._home_entry_operation_posted = False
            visit.operation_posted = False
            visit.operation_key = None
            visit.operation_released = True
            self._release_claim_goal("full-page-before-weight-deposit", owners=("home-visit",),
                                     kinds=("Observe",), sources=("store-operation",))
            return None
        if (visit.operation_producer_family == "shop-buy"
                and not self._staged_buy_matches_page(snapshot, visit)):
            return None
        visit.transition(StoreVisitPhase.OPERATING)
        visit.operation_released = True
        if visit.operation_producer_family in {"shop-buy", "shop-sell"}:
            visit.posted_sequence = self._decision_sequence
            self._offer_execution(
                visit.operation_key,
                producer=visit.operation_producer_family,
                work_id=(f"shop-operation:{visit.opened_sequence}:"
                         f"{visit.store_type}:{visit.operation_key}"),
                next_step="shop.one-shot.send",
                arguments=(visit.store_type, visit.operation_key),
                expected_effect="inventory/gold-effect",
                continuation="shop.one-shot.observe",
                budget_ref="shop-one-shot-existing-budget",
            )
        elif visit.store_type == STORE_HOME:
            self._offer_execution(
                visit.operation_key,
                producer=visit.operation_producer_family or "home-visit",
                work_id=f"home-operation:{visit.opened_sequence}:{visit.operation_key}",
                next_step="home.operation.send",
                arguments=(visit.opened_sequence, visit.operation_key),
                expected_effect="home-inventory-effect",
                continuation="home.operation.observe",
                budget_ref="home-operation-existing-budget",
            )
        return visit.operation_key

    @staticmethod
    def _digging_tool_sale_quality(item: InventoryItem) -> tuple[int, int, int, int]:
        return (
            item.pval,
            int(item.is_artifact),
            int(item.is_ego),
            item.sval,
        )

    def _sale_retains_digging_tool(
        self, snapshot: Snapshot, item: InventoryItem
    ) -> bool:
        if not item.is_digging_tool:
            return False
        if self._disposal_protected_by_identification(item):
            return True
        if item_fate.relief_useless(self, snapshot, item):
            # Owner 2026-11-17: a surplus digger the full-Home relief took out to sell.
            return False
        if self._overweight_surplus_disposal is not None:
            # F3 retains the standing standard tool. Home shelf tools cannot
            # prove a carried mining kit; the other tool must remain carried.
            available = [i for i in (*snapshot.inventory, *snapshot.equipment)
                         if i.is_digging_tool and not self._equip_blocked_by_identification(i)]
            standard = max(available, key=lambda i: (self._digging_tool_sale_quality(i), i.slot)) if available else None
            return item is standard or standard is None
        quality = self._digging_tool_sale_quality(item)
        available = [
            *[
                it for it in snapshot.inventory
                if it.is_digging_tool
                and not self._equip_blocked_by_identification(it)
            ],
            *[
                it for it in snapshot.equipment
                if it.is_digging_tool
                and not self._equip_blocked_by_identification(it)
            ],
            *[
                owned.item
                for owned in self._equipment_catalog.items
                if owned.origin == "home"
                and owned.item.is_digging_tool
                and not self._equip_blocked_by_identification(owned.item)
                and self._item_signature(owned.item) not in self._deferred_home_items
            ],
        ]
        better_count = sum(
            candidate.count
            for candidate in available
            if self._digging_tool_sale_quality(candidate) > quality
        )
        return better_count < 2

    def _find_book_sale(
        self, snapshot: Snapshot, store_type: int | None = None
    ) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda item: self._book_sale_store_type(item) is not None
            and self._store_accepts_sale(store_type if store_type is not None else STORE_BLACK, item)
            and (store_type is None or self._book_sale_store_type(item) == store_type)
            # A retained copy (realm_spell_book: a caster's own third and fourth books) is not
            # for sale; the other sale finders ask the same retention.
            and self._retention_surplus(snapshot, item) > 0
            and item_available(self, snapshot, item, "shop-sell", "sell")
            and self._sale_tag_bindable(item)
            and display_signature(item) not in self._unsellable_items,
        )

    def _find_device_sale(self, snapshot: Snapshot) -> InventoryItem | None:
        reserve_slot = self._device_food_reserve_slot(snapshot)
        if self._home_identify_staff_sale_pending:
            # Home compaction destroys the withdrawn object's slot identity, but
            # it must not destroy any of the ordinary sale obligations.  Reuse
            # the single surplus selector, including same-visit retention.
            surplus = self._find_surplus_identify_staff(snapshot, pending_home_sale=True)
            if surplus is not None and self._store_accepts_sale(STORE_MAGIC, surplus):
                return surplus
            return None
        surplus_identify_staff = self._find_surplus_identify_staff(snapshot)
        if (surplus_identify_staff is not None
                and self._identify_staff_release_breaks_reserve(snapshot, surplus_identify_staff)):
            surplus_identify_staff = None
        surplus_slot = (
            surplus_identify_staff.slot
            if surplus_identify_staff is not None
            else None
        )
        return self._first_item(
            snapshot,
            lambda item: self._retention_surplus(snapshot, item) > 0
            and self._store_accepts_sale(STORE_MAGIC, item)
            and item.known
            and (
                item.slot == surplus_slot
                or
                (
                    not (
                        item.tval == TVAL_STAFF
                        and item.sval == SV_STAFF_IDENTIFY
                        and item.charges > 0  # a drained staff stays junk
                    )
                    and item.tval in {TVAL_WAND, TVAL_STAFF}
                    and not self._is_useful_device(item)
                )
                # A Rod of Light is redundant beside the lantern; sell it too. Only
                # this sval is listed, so useful rods (e.g. Identify) are kept.
                or (item.tval == TVAL_ROD and item.sval == SV_ROD_LITE)
                # The rods past a carried rod keeper's count (teleport_away_carry and
                # deep_detection_rod ``CARRY_RODS``): what a dive picked up onto the kept
                # stack is sold at the next visit, so the stack never grows again (n1-a
                # life-546 2026-12-11: 44 and 17 rods, every one picked up, none sold).
                or (item.tval == TVAL_ROD
                    and (teleport_away_carry.retained_count(snapshot, item) > 0
                         or deep_detection_rod.retained_count(snapshot, item) > 0))
            )
            and (item.slot != reserve_slot or item.slot == surplus_slot
                 # The empty staple stack's wands past the two held (magic_eater_devices).
                 or staple_surplus_for_sale(self, snapshot, item))
            and item_available(self, snapshot, item, "shop-sell", "sell")
            and display_signature(item) not in self._unsellable_items,
        )

    @staticmethod
    def _carried_restore_potion(
        snapshot: Snapshot, stat: str
    ) -> InventoryItem | None:
        sval = RESTORE_POTION_SVAL_BY_STAT.get(stat)
        if sval is None:
            return None
        # Only an AWARE potion has an emitted sval (fair-play redacts the unknown);
        # an unidentified restore potion is not yet actionable.
        return next(
            (
                item
                for item in snapshot.inventory
                if item.is_potion and item.aware and item.sval == sval
            ),
            None,
        )

    def _needs_stat_restore(self, snapshot: Snapshot) -> bool:
        # A stat is drained (cur < max, shown on the character screen) and we have
        # no restore potion in the pack for it — a reason to visit the Alchemist.
        return any(
            self._carried_restore_potion(snapshot, stat) is None
            for stat in snapshot.player.drained_stats
        )

    def _restore_potion_waits_for_alchemist(self, snapshot: Snapshot, sval: int) -> bool:
        """The Black Market's restore potion is left to the Alchemist, whose table lists all six
        (store_potion_stock), while a finale supply only the Black Market sells is short
        (finale_bm_tour ``supplies_first``: the gold is the shortfall's).  n1-a life-550
        2026-12-31 10:14-10:36 bought three Restore Wisdom at 48,807 each, a few hundred at the
        Alchemist, with the Potions of Healing at 143,000 short.

        Only until this visit has tried the Alchemist (the ``stat-restore`` errand of policy_town
        goes there while it is untried): a shelf found empty leaves the Black Market's potion as
        before, so a drained stat is not carried into the dungeon (owner 2026-12-21)."""
        return (snapshot.store is not None and snapshot.store.store_type == STORE_BLACK
                and self._alchemist_untried()
                and store_potion_stock.can_stock_potion(STORE_ALCHEMIST, {sval})
                and finale_bm_tour.supplies_first(self, snapshot))

    def _restore_potion_purchase(self, snapshot: Snapshot) -> StoreItem | None:
        store = snapshot.store
        if store is None:
            return None
        gold = snapshot.player.gold
        for stat in snapshot.player.drained_stats:
            if self._carried_restore_potion(snapshot, stat) is not None:
                continue  # already carry one to quaff; do not buy a second
            sval = RESTORE_POTION_SVAL_BY_STAT.get(stat)
            if self._restore_potion_waits_for_alchemist(snapshot, sval):
                continue
            item = next(
                (
                    it
                    for it in store.items
                    if it.tval == TVAL_POTION and it.sval == sval and it.price <= gold
                ),
                None,
            )
            if item is not None:
                return item
        # Supervisor 2026-12-05 (casting_stat_drain.RESERVE): a Magic-Eater keeps Restore
        # Intelligence on the pack, topped up from a regular shop's shelf above the departure
        # resupply's gold, so a drain on the floor is answered there.
        reserve = self._required_departure_supply_reserve(snapshot)
        if reserve is None:
            return None
        return next((it for it in store.items
                     if casting_stat_drain.reserve_purchase(snapshot, store.store_type, it)
                     and purchase_funded(self, snapshot, it, 1, keep=reserve)), None)

    def _admitted_restore_potion_purchase(
        self, snapshot: Snapshot, excluded_classes
    ) -> StoreItem | None:
        """The restore potion this page sells for a drained stat, unless excluded."""
        restore = self._restore_potion_purchase(snapshot)
        if restore is None or (
            (restore.tval, restore.sval) in excluded_classes
            and not self._identify_staff_swap_purchase(restore)
        ):
            return None
        return restore

    @claims(ClaimOwner.SURVIVAL)
    def _stat_restore_quaff_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        # Undo a drained ability by quaffing its restore potion. Only when safe
        # (no hostiles) and able to act (not confused/blind); the character screen
        # is what reveals the drain, so this uses no hidden information.
        player = snapshot.player
        if hostiles or player.confused or player.blind:
            return None
        for stat in player.drained_stats:
            potion = self._carried_restore_potion(snapshot, stat)
            if potion is not None:
                self.last_reason = f"restore:quaff-{stat}"
                key = reserved_item_command(self, snapshot, "quaff", potion)
                self._offer_execution(
                    key, producer="survival", work_id=f"restore:{stat}",
                    next_step="survival.quaff-stat-restore",
                    arguments=(stat, self._item_signature(potion)),
                    expected_effect="stat-restored",
                )
                return key
        return None

    # Potion of Experience (user decision 2026-09-22): drink it right away, but
    # first undo a temporary experience drain with Restore Life Levels, buying
    # one from an observed shelf when none is carried.  A drain worth it by
    # itself is restored the same way, without the Experience potion
    # (supervisor 2026-12-16, experience_restore): one bought per visit and
    # drunk in town, never a departure requirement.  The drain is printed
    # only by protocol 3; before it the drain is unknown and nothing here acts.
    @staticmethod
    def _experience_drain_known(snapshot: Snapshot) -> bool:
        player = snapshot.player
        return player.max_exp is not None and player.exp_drained is not None

    @staticmethod
    def _carried_aware_potion(
        snapshot: Snapshot, sval: int
    ) -> InventoryItem | None:
        return next(
            (
                item
                for item in snapshot.inventory
                if item.is_potion and item.aware and item.sval == sval
            ),
            None,
        )

    def _home_experience_potion(self, snapshot: Snapshot) -> InventoryItem | None:
        """An addressable Potion of Experience in the current Home catalogue."""
        if (
            not self._experience_drain_known(snapshot)
            or not self._home_knowledge_current
        ):
            return None
        return next(
            (
                item
                for index, item in enumerate(self._home_knowledge_items)
                if index < self._home_knowledge_valid_before
                and item.tval == TVAL_POTION
                and item.aware
                and item.sval == SV_POTION_EXPERIENCE
                and self._item_signature(item) not in self._deferred_home_items
            ),
            None,
        )

    def _experience_restore_wanted(self, snapshot: Snapshot) -> bool:
        """A Restore Life Levels is wanted now: the one answer for buying, keeping and drinking.

        The printed drain, and either a Potion of Experience carried or at Home (user
        2026-09-22: restore first, then drink it), or a drain worth a restore by itself
        (supervisor 2026-12-16, experience_restore.drain_wants_restore).
        """
        if not (self._experience_drain_known(snapshot) and snapshot.player.exp_drained):
            return False
        return (
            experience_restore.drain_wants_restore(snapshot.player)
            or self._carried_aware_potion(snapshot, SV_POTION_EXPERIENCE) is not None
            or self._home_experience_potion(snapshot) is not None
        )

    def _home_restore_life_levels(self, snapshot: Snapshot) -> InventoryItem | None:
        """An addressable Restore Life Levels in the current Home catalogue, while wanted."""
        if (
            not self._home_knowledge_current
            or not self._experience_restore_wanted(snapshot)
        ):
            return None
        return next(
            (
                item
                for index, item in enumerate(self._home_knowledge_items)
                if index < self._home_knowledge_valid_before
                and item.tval == TVAL_POTION
                and item.aware
                and item.sval == SV_POTION_RESTORE_EXP
                and self._item_signature(item) not in self._deferred_home_items
            ),
            None,
        )

    def _experience_restore_purchase_wanted(self, snapshot: Snapshot) -> bool:
        """Wanted, none carried, and none at Home to take first (supervisor 2026-12-16)."""
        return bool(
            self._experience_restore_wanted(snapshot)
            and self._carried_aware_potion(snapshot, SV_POTION_RESTORE_EXP)
            is None
            and self._home_restore_life_levels(snapshot) is None
        )

    def _experience_restore_check_wanted(self, snapshot: Snapshot) -> bool:
        """Look at the Temple's shelf once per town visit (user 2026-09-22).

        The Temple is the regular seller of Restore Life Levels.  Once its page
        is observed in this town visit, the observed-shelf supplier decides; a
        shelf without one ends the attempt for the visit.
        """
        if (
            not self._experience_restore_purchase_wanted(snapshot)
            or STORE_TEMPLE in self._town_store_attempted
        ):
            return False
        observation = self._town_supplier_stock_observations.get(STORE_TEMPLE)
        if (
            observation is not None
            and observation[0] == self._effective_town_id(snapshot)
        ):
            return False
        return self._town_need_supplier_reachable(
            snapshot, TownNeed(STORE_TEMPLE, "experience-restore-check", "normal")
        )

    def _restore_life_levels_purchase(self, snapshot: Snapshot) -> StoreItem | None:
        """The shelf's Restore Life Levels, if wanted and within the reserve."""
        store = snapshot.store
        if (
            store is None
            or store.store_type == STORE_HOME
            or not self._experience_restore_purchase_wanted(snapshot)
        ):
            return None
        reserve = self._required_departure_supply_reserve(snapshot)
        if reserve is None:
            return None
        return next(
            (
                item
                for item in store.items
                if item.tval == TVAL_POTION
                and item.sval == SV_POTION_RESTORE_EXP
                and item.count > 0
                and snapshot.player.gold - item.price >= reserve
            ),
            None,
        )

    def _experience_restore_supplier(self, snapshot: Snapshot) -> int | None:
        """A store whose page observed this town visit sells the wanted restore."""
        if not self._experience_restore_purchase_wanted(snapshot):
            return None
        for store_type, page in sorted(self._town_supplier_stock.items()):
            observation = self._town_supplier_stock_observations.get(store_type)
            if (
                store_type == STORE_HOME
                or store_type in self._town_store_attempted
                or observation is None
                or observation[0] != self._effective_town_id(snapshot)
                or observation[1] > snapshot.turn
                or snapshot.turn - observation[1] >= STORE_RESTOCK_WAIT_TURNS
            ):
                continue
            if self._restore_life_levels_purchase(
                replace(snapshot, store=page)
            ) is not None:
                return store_type
        return None

    def _queue_home_experience_potion(self, snapshot: Snapshot) -> bool:
        """File the Home-first withdrawal of a stored Potion of Experience, or of one stored
        Restore Life Levels while a restore is wanted and none is carried (before the Temple's
        shelf, supervisor 2026-12-16)."""
        errand = self._home_errand
        if errand.active and errand.request is not None:
            return errand.request.purpose == "experience-potion"
        if not snapshot.in_town or not self._home_available(snapshot):
            return False
        stored = self._home_experience_potion(snapshot)
        count = None if stored is None else max(1, stored.count)
        if (
            stored is None
            and self._carried_aware_potion(snapshot, SV_POTION_RESTORE_EXP) is None
        ):
            stored = self._home_restore_life_levels(snapshot)
            count = 1
        # The pack's room for the take: the composer's own question (town_pack_budget
        # ``home_take_fits``; the Restore Life Levels drunk at once may use the reserve).
        if (stored is None or count is None
                or not home_take_fits(snapshot, stored, count, policy=self)):
            return False
        return self._file_home_errand(
            snapshot,
            HomeErrandRequest(
                self._item_signature(stored),
                count,
                "home-catalog",
                "experience-potion",
            ),
            knowledge_current=self._home_knowledge_current,
        )

    @claims(ClaimOwner.SURVIVAL)
    def _experience_potion_quaff_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        """Drink Restore Life Levels while a restore is wanted, then the Potion of Experience.

        A restore is wanted for a waiting Potion of Experience (user 2026-09-22) or for a drain
        worth it by itself (supervisor 2026-12-16), in town or in the dungeon, on a calm board.
        """
        if not self._experience_drain_known(snapshot):
            return None
        player = snapshot.player
        if (
            snapshot.store is not None
            or hostiles
            or player.confused
            or player.blind
        ):
            return None
        experience = self._carried_aware_potion(snapshot, SV_POTION_EXPERIENCE)
        if player.exp_drained:
            restore = self._carried_aware_potion(snapshot, SV_POTION_RESTORE_EXP)
            if restore is None or not self._experience_restore_wanted(snapshot):
                return None
            self.last_reason = "experience:quaff-restore-life-levels"
            key = reserved_item_command(self, snapshot, "quaff", restore)
            self._offer_execution(
                key, producer="survival", work_id="experience:restore-levels",
                next_step="survival.quaff-experience-restore",
                arguments=(self._item_signature(restore),),
                expected_effect="experience-restored",
            )
            return key
        if experience is None:
            return None
        self.last_reason = "experience:quaff"
        key = reserved_item_command(self, snapshot, "quaff", experience)
        self._offer_execution(
            key, producer="survival", work_id="experience:quaff",
            next_step="survival.quaff-experience",
            arguments=(self._item_signature(experience),),
            expected_effect="experience-gained",
        )
        return key

    def _dominated_disposal_store(self, item: InventoryItem | StoreItem) -> int | None:
        for store_type in (STORE_WEAPON, STORE_ARMOURY, STORE_MAGIC, STORE_GENERAL, STORE_TEMPLE):
            if self._store_accepts_sale(store_type, item):
                return store_type
        return None

    def _find_low_level_sale(self, snapshot: Snapshot) -> InventoryItem | None:
        sell_unknown = self._deepest_level < 20 or self._sell_scavenged_consumables
        return self._first_item(
            snapshot,
            lambda it: self._retention_surplus(snapshot, it) > 0 and (
                (
                    sell_unknown
                    and (it.is_potion or it.is_scroll)
                    and not it.aware
                )
                or (it.known and it.is_ego and it.is_cursed and not it.is_artifact)
            )
            and not (
                it.is_digging_tool
                and self._sale_retains_digging_tool(snapshot, it)
            )
            and self._store_accepts_sale(STORE_ALCHEMIST, it)
            and item_available(self, snapshot, it, "shop-sell", "sell")
            and display_signature(it) not in self._unsellable_items,
        )

    def _retry_after_store_restock(
        self, snapshot: Snapshot, store_types: tuple[int, ...], *, ware: str | None = None
    ) -> int | None:
        """Wait for stock turnover, then make the relevant shops eligible again.

        ``ware``: what the wait is for, where a reader asks (restock_wait ``wait_ware``)."""
        if self._town_restock_last_wait_turn is not None:
            self._town_restock_waited_turns += max(
                0,
                min(
                    STORE_RESTOCK_REST_GAME_TURNS,
                    snapshot.turn - self._town_restock_last_wait_turn,
                ),
            )
            self._town_restock_last_wait_turn = None
        if self._town_restock_suppressed:
            return None
        if self._town_restock_wait_until is None:
            for store_type in store_types:
                remembered = getattr(self, "_town_supplier_stock", {}).get(
                    store_type
                )
                if remembered is None:
                    continue
                # The order names only a ware the purse pays for (``purchase_funded``).
                purchase = self._next_purchase(replace(snapshot, store=remembered))
                if purchase is not None and not self._store_settled_for_visit(
                        store_type, snapshot):
                    self._town_store_attempted.pop(store_type, None)
                    self._town_visit_ledger.nonhome_attempted_without_effect.pop(
                        store_type, None)
                    return store_type
        self._town_restock_waiting_for = store_types
        self._town_restock_waiting_ware = ware
        if self._town_restock_wait_until is None:
            self._town_restock_wait_until = snapshot.turn + STORE_RESTOCK_WAIT_TURNS
            return None
        if snapshot.turn < self._town_restock_wait_until:
            return None
        self._town_restock_wait_until = None
        for store_type in store_types:
            # A completed stock turnover is new shelf evidence: it releases
            # an observed nothing-wanted refusal as well as the visit latch.
            self._town_store_attempted.pop(store_type, None)
            self._town_visit_ledger.nonhome_attempted_without_effect.pop(
                store_type, None)
        return store_types[0]

    @claims(ClaimOwner.STORE_ROUTER)
    def _released_restock_store_key(
        self, snapshot: Snapshot, store_types: tuple[int, ...]
    ) -> str:
        """Route to a supplier made eligible by completed stock turnover."""
        food_store = (
            STORE_MAGIC
            if snapshot.player.food_type == FOOD_TYPE_MANA
            else STORE_GENERAL
        )
        released_store_types = (
            (food_store,) if not self._food_ready(snapshot) else store_types
        )
        # Every released restock supplier must get a fresh route decision.  A
        # prior terminal otherwise short-circuits _shopping_approach_step, and
        # an inert approach to another store can retain visit ownership before
        # the known town map is consulted.  Posted operations remain
        # authoritative and are deliberately not released here.
        if self._town_blocked_reason in {
            "restock-store-unreachable",
        }:
            self._town_blocked_reason = None
        visit = self._store_visit
        if (
            visit is not None
            and visit.store_type not in released_store_types
            and visit.phase == StoreVisitPhase.APPROACHING
            and not visit.operation_posted
        ):
            self._close_store_visit("restock-reroute")
        # A completed recall-stock cycle is progress evidence, not permission
        # to starve behind the same owner.  Home has already had its normal
        # first pass before terminal restock handling.  If food is still a
        # departure shortage, release its supplier before retrying recall.
        if not self._food_ready(snapshot):
            self._town_store_attempted.pop(food_store, None)
            step = self._shopping_approach_step(
                snapshot, food_store, router_plan_stop=True
            )
            if step is not None:
                self.last_reason = "shop:approach"
                return self._shopping_approach_key(snapshot, step, "shop:travel")
            if not self._food_adequate(snapshot):
                # Below one trip's food with no walk to its supplier this visit: the town end's
                # survival leaf answers (departure_leaf_classes TOP_UP below its line: the 1F
                # mining cycle, and its named stop only when no cycle can start).
                from hengbot.town_terminal import town_end_key
                return town_end_key(self, snapshot)
            # One trip's food is carried (food_supply.below_trip, 2026-11-28): the top-up's
            # margin waits for the next visit and the released suppliers go on.  n1-a life-546
            # 2026-12-01 20:44: 10.5 rations carried of an 11 target, the General Store settled
            # for the visit, and the route's None halted the bot.
        step = self._shopping_approach_step(
            snapshot, router_plan_stop=True
        )
        if step is not None and self._shopping_approach_store_type in store_types:
            self.last_reason = "shop:approach"
            return self._shopping_approach_key(snapshot, step, "shop:travel")
        # Another live errand can precede the released suppliers in the town
        # plan.  A restock release says nothing about that errand's route, so
        # check each released supplier itself before declaring all of them
        # unreachable.
        for store_type in self._order_town_stops(snapshot, list(store_types)):
            if store_type in self._town_visit_ledger.nonhome_attempted_without_effect:
                # Its shelf was observed with nothing wanted and nothing has
                # changed since (_atomic_shop_transaction_key's settlement).
                continue
            step = self._shopping_approach_step(
                snapshot, store_type, router_plan_stop=True
            )
            if step is not None:
                self.last_reason = "shop:approach"
                return self._shopping_approach_key(snapshot, step, "shop:travel")
        # Recall stock still owns departure. If the released supplier cannot be
        # routed, use the existing visible town terminal instead of descending
        # or silently arming the same wait again.
        self._town_blocked_reason = "restock-store-unreachable"
        return self._town_blocked_key(snapshot)

    def _enumerate_live_store_claims(self, snapshot: Snapshot) -> list[TownNeed]:
        """Enumerate every live owner of a store route for this decision.

        The generic need registry explicitly owns catalogue scans, queued Home
        identities, identification errands, procurement shortages, disposal,
        fundraising, curse service, sales, and optional shopping.  The two
        state-machine owners below are not NeedSpec predicates: calibration /
        optimizer work owns Home while its hard route bound remains, and an
        executable equipment transaction owns the context it was bound to.
        This is the sole input to the town-plan projection.
        """
        claims = list(self._enumerate_town_needs(snapshot))
        # Withdrawal requesters must file an exact executor request before the
        # router may act.  The legacy terminal posts this same owner expectation,
        # so an unchanged progress core suppresses the claim instead of rebuilding
        # the just-failed Home approach.
        departure_categories = {
            need.category for need in self._departure_blocking_town_needs(snapshot)
        }
        claims = [
            claim for claim in claims
            if self._owner_may_select(
                snapshot, f"home-withdrawal:{claim.category}"
            )
            # E3: an expectation refusal cannot silently erase a failing gate
            # conjunct while its supplier remains reachable.  Keep that claim
            # routable; if it later proves exhausted, the ordinary visible
            # departure-unsatisfiable terminal owns the outcome.
            or (
                claim.category in departure_categories
                and self._town_need_supplier_reachable(snapshot, claim)
            )
        ]
        if self._opening_q34_active(snapshot):
            # Q34's opening owns town until the quest clears.  Candidate
            # generation is not the claim boundary: NeedSpecs can remain true
            # outside _town_need_candidates, and the equipment state machines
            # below are independent producers.  Admit only the opening's two
            # errands here, at the final producer consumed by town routing.
            return [
                claim
                for claim in claims
                if claim.category in {
                    "combat-weapon", "space-deposit", "quest-throwing-items"
                }
            ]
        post_alchemist_home = any(
            claim.ordering_class == "post-alchemist-home"
            or claim.category == "identification-source"
            for claim in claims
        )
        if (
            self._equipment_work_home_route_available()
            and self._home_owner_goal_pending(snapshot)
            and self._owner_may_select(snapshot, "home-withdrawal:equipment-work")
            and not any(claim.category == "equipment-work" for claim in claims)
        ):
            claims.append(TownNeed(
                STORE_HOME,
                "equipment-work",
                "post-alchemist-home" if post_alchemist_home else "home-first",
            ))
        if (
            self._equipment_transaction_home_work()
            and not any(claim.category == "equipment-transaction" for claim in claims)
        ):
            claims.append(TownNeed(
                STORE_HOME,
                "equipment-transaction",
                "home-first",
            ))
        return claims

    def _next_required_store_type(self, snapshot: Snapshot) -> int | None:
        self._town_plan_projection_telemetry = {
            "evaluated": False,
            "plan_rebuilt": False,
            "rebuilt_stops": [],
        }
        departure_ready: bool | None = None

        def town_departure_ready() -> bool:
            nonlocal departure_ready
            if departure_ready is None:
                departure_ready = self._town_departure_ready(snapshot)
            return departure_ready

        # An inscription is only the entry half of a two-stage sale.  Keep the
        # store that owns its pending tail ahead of freshly rebuilt purchase,
        # Home, and fundraising claims until the tagged item is observed and
        # the sale is composed.  Otherwise an unaffordable purchase can route
        # away from the sale that would fund it, leaving the batch owner alive
        # but permanently uncomposable.
        pending_sale = self._batch_sell_pending
        if (
            snapshot.in_town
            and pending_sale is not None
            and pending_sale.get("phase") in {"await-inscription", "await-sale"}
        ):
            return int(pending_sale["store_type"])

        # The queued take is an address-bearing continuation of the current
        # Home visit, not a need that may be reprioritized out of a rebuilt
        # fundraising plan (notably scavenge's [Alchemist, General] plan).
        # Keep Home first until the take posts, confirms, or its bounded
        # failure path visibly abandons it to the purchase fallback.
        if snapshot.in_town:
            self._release_unservable_home_latches(snapshot)
        if snapshot.in_town and (
            self._home_digger_withdraw_pending
            or (
                self._home_withdrawal_queued
                and self._home_pending_item is not None
            )
            or (
                getattr(self, "_home_procurement_batch_active", False)
                and self._home_pending_batch
            )
            # The Home-full relief left Home for its filed take: the entrance's
            # atomic take is its only way to it (_home_full_relief_take_filed).
            # A rebuilt plan sent the walk to another store, where the relief
            # left again: n1-a life-497 2026-11-09 08:46, the junk sweep's
            # 切れ味のダガー take, Home -> Magic -> Home -> Alchemist ... until
            # owner-retired-burst.
            or self._home_full_relief_take_filed()
        ) and not self._home_latch_route_spent():
            # A latch whose take Home can no longer serve is released first,
            # and the stay's Home bounds hold for it as for any Home claim:
            # an early return past them re-entered Home once per pass (n1-c
            # life-157 2026-11-06 23:38, 244 entries at 30 passes of 3).
            #
            # The departure latch is itself an authoritative Home claim.  A
            # failed/recovered boundary can lose the page-relative item
            # address before the next open Home observation recreates it; do
            # not let that transient absence strand the route behind another
            # store.  ``queued`` describes a selected address awaiting post,
            # so it must not survive once that address is gone.
            if self._home_pending_item is None and not self._home_pending_batch:
                self._home_withdrawal_queued = False
            return STORE_HOME

        if (
            snapshot.in_town
            and snapshot.player.hungry
            and self._find_edible(snapshot) is None
        ):
            food_store = (
                STORE_MAGIC
                if snapshot.player.food_type == FOOD_TYPE_MANA
                else STORE_GENERAL
            )
            return (
                None
                if food_store in self._town_store_attempted
                else food_store
            )
        opening_q34 = self._opening_q34_active(snapshot)
        opening_torch_shortage = self._opening_q34_torch_shortage(snapshot)
        if opening_q34 and opening_torch_shortage > 0 and self._fundraising_mode in {
            "prepare", "mine", "scavenge"
        }:
            # prime() can reconstruct fundraising from the scrolls left by an
            # interrupted bad opening.  Cancel that stale owner and rebuild the
            # route so resume repairs the same character instead of repeating
            # Home -> Alchemist -> Yeek Cave.
            self._fundraising_mode = None
            self._planned_mining_runs = None
            self._town_store_attempted.clear()
            self._town_restock_suppressed = False
            self._retire_town_errand_plan_for_rebuild()
        if self._town_restock_suppressed:
            self._retire_town_errand_plan_for_rebuild()
            return None
        if (
            opening_q34
            and opening_torch_shortage > 0
            and STORE_GENERAL in self._town_store_attempted
        ):
            self._town_restock_rechecked.discard(STORE_GENERAL)
            return self._retry_after_store_restock(snapshot, (STORE_GENERAL,))
        if (
            snapshot.store is not None
            and self._town_errand_plan is not None
            and self._town_errand_plan.index < len(self._town_errand_plan.stops)
            and self._town_errand_plan.stops[self._town_errand_plan.index]
            == snapshot.store.store_type
        ):
            return snapshot.store.store_type
        # An open poverty set no digger can be had for yields to the Home sale or the dive.
        toolless_set.settle(self, snapshot)
        if (
            snapshot.in_town
            and snapshot.player.class_id >= 0
            and snapshot.player.gold < FUNDRAISING_START_GOLD
            and self._fundraising_mode is None
            and (not opening_q34 or opening_torch_shortage == 0)
        ):
            self._start_fundraising(snapshot, fundraising_route.POVERTY)
        self._refresh_nonhome_effect_refusals(snapshot)
        ledger_blocked = {
            store
            for store in self._town_visit_ledger.blocked_stores
            if store == STORE_HOME
            and self._town_store_blocked_under_applicable_bound(store)
        } | {
            store
            for store, failures in self._town_visit_ledger.approach_fails.items()
            if store == STORE_HOME
            and failures >= self._town_store_visit_limit(store)
        }
        self._defer_unavailable_equipment_full_identification(snapshot)
        identification_home_target = any(
            owned.origin == "home"
            and same_memory(self._item_signature(owned.item), self._identification_candidate)
            for owned in self._equipment_catalog.items
        )
        if (
            self._identification_need is not None
            and self._identification_need != "full"
            and self._town_blocked_reason != "repetition"
            and not self._identification_need_actionable(snapshot)
        ):
            # Retire an uncomposable identify owner before independent supply
            # claims rebuild the plan; a fresh visit/source naturally revives
            # the ordinary producer without a permanent latch.
            if identification_home_target and STORE_HOME not in ledger_blocked:
                self._rearm_town_store_for_new_work(STORE_HOME)
                return STORE_HOME
            else:
                self._town_terminal_transitions(snapshot)
        live_needs = self._enumerate_live_store_claims(snapshot)
        ledger_blocked |= self._settled_plan_stops(snapshot, live_needs)
        if self._town_blocked_reason == "repetition":
            blocking = {
                need.category
                for need in self._departure_blocking_town_needs(snapshot)
            }
            # Equipment state machines are themselves departure owners and are
            # deliberately not represented by the generic NeedSpec table.
            blocking.update({"equipment-work", "equipment-transaction"})
            live_needs = [
                need for need in live_needs if need.category in blocking
            ]
        needs = [
            need
            for need in live_needs
            if need.store_type not in ledger_blocked
            and need.store_type
            not in self._town_visit_ledger.nonhome_attempted_without_effect
        ]
        warned = set(self._town_visit_ledger.drift_warnings)
        live_pairs = {(need.store_type, need.category) for need in needs}
        for store_type, category in live_pairs:
            warning = (
                f"drift:{STORE_RESTOCK_REASON_NAMES.get(store_type, store_type)}"
                f":{category}"
            )
            if (
                (store_type, category) in self._town_visit_ledger.satisfied_needs
                and warning not in warned
            ):
                self._town_visit_ledger.drift_warnings.append(warning)
                warned.add(warning)
        self._town_visit_ledger.satisfied_needs.intersection_update(live_pairs)
        previous_plan = self._town_errand_plan
        # The plan is a disposable ordering view over this decision's claims.
        # A live claim supersedes a completed/attempted route snapshot; only the
        # ledger's unchanged hard bounds can suppress it.
        plan = self._build_town_errand_plan(snapshot, needs)
        self._town_errand_plan = plan
        self._town_plan_projection_telemetry = {
            "evaluated": True,
            "plan_rebuilt": True,
            "rebuilt_stops": list(plan.stops) if plan is not None else [],
        }
        if plan is not None:
            for store_type in plan.stops:
                prior_categories = (
                    set(previous_plan.need_categories.get(store_type, ()))
                    if previous_plan is not None else set()
                )
                live_categories = set(plan.need_categories.get(store_type, ()))
                post_alchemist_home = (
                    store_type == STORE_HOME
                    and any(
                        need.store_type == STORE_HOME
                        and need.ordering_class == "post-alchemist-home"
                        for need in needs
                    )
                    and STORE_ALCHEMIST in self._town_store_attempted
                    and (
                        self._carried_identification_source(
                            snapshot, full=False
                        ) is not None
                        or self._carried_identification_source(
                            snapshot, full=True
                        ) is not None
                    )
                )
                if (
                    live_categories - prior_categories
                    or post_alchemist_home
                ):
                    self._town_store_attempted.pop(store_type, None)
                    if self._store_entry_failed_owner == store_type:
                        self._store_entry_failed_owner = None
                if store_type not in self._town_store_attempted:
                    return store_type
            return None
        plan = self._town_errand_plan
        post_alchemist_home_needed = any(
            need.ordering_class == "post-alchemist-home"
            or need.category == "identification-source"
            for need in needs
        )
        warned = set(self._town_visit_ledger.drift_warnings)
        for need in needs:
            satisfied = (need.store_type, need.category)
            warning = (
                f"drift:{STORE_RESTOCK_REASON_NAMES.get(need.store_type, need.store_type)}"
                f":{need.category}"
            )
            if (
                satisfied in self._town_visit_ledger.satisfied_needs
                and warning not in warned
            ):
                self._town_visit_ledger.drift_warnings.append(warning)
                warned.add(warning)
        if (
            self._equipment_transaction_home_work()
            and STORE_HOME not in self._town_store_attempted
        ):
            needs.append(TownNeed(STORE_HOME, "equipment-transaction", "home-first"))
        needed_stores = {need.store_type for need in needs}
        if plan is None:
            plan = self._build_town_errand_plan(snapshot, needs)
            self._town_errand_plan = plan
        elif plan.index >= len(plan.stops):
            # A completed plan is only a snapshot of the needs visible when it
            # was built. Completing an identification errand can expose the
            # ordinary supply shortages that it previously owned exclusively.
            # Rebuild for newly actionable stores instead of falling into the
            # legacy terminal router, whose first shortage can monopolize town
            # with an endless one-store restock cycle.
            completed = (
                set(plan.completed_this_visit)
                | set(plan.blocked_this_visit)
                | ledger_blocked
            )
            self._town_plan_projection_telemetry = {
                "evaluated": True,
                "home_attempted": STORE_HOME in self._town_store_attempted,
                "home_attempted_entry": self._town_store_attempted.get(STORE_HOME),
                "plan_completed_this_visit": list(plan.completed_this_visit),
                "plan_blocked_this_visit": list(plan.blocked_this_visit),
                "ledger_blocked": sorted(ledger_blocked),
                "plan_rebuilt": False,
                "rebuilt_stops": [],
            }
            remaining_needs = [
                need for need in needs
                if need.store_type not in completed
                or (
                    need.store_type == STORE_HOME
                    and need.ordering_class == "post-alchemist-home"
                    and STORE_HOME not in plan.blocked_this_visit
                )
            ]
            if any(
                need.store_type not in self._town_store_attempted
                or (
                    need.store_type == STORE_HOME
                    and need.ordering_class == "post-alchemist-home"
                    and STORE_HOME not in plan.blocked_this_visit
                )
                for need in remaining_needs
            ):
                # Home before and Home after an identification purchase are two
                # distinct phases of one transaction.  The first visit records
                # Home as completed/attempted when it discovers an item needing
                # an Alchemist source.  Once that source is carried, explicitly
                # re-arm the post-Alchemist withdrawal instead of treating the
                # earlier catalog pass as satisfying it too.
                if any(
                    need.store_type == STORE_HOME
                    and need.ordering_class == "post-alchemist-home"
                    for need in remaining_needs
                ):
                    self._rearm_town_store_for_new_work(STORE_HOME)
                plan = self._build_town_errand_plan(snapshot, remaining_needs)
                self._town_errand_plan = plan
                self._town_plan_projection_telemetry["plan_rebuilt"] = True
                self._town_plan_projection_telemetry["rebuilt_stops"] = (
                    list(plan.stops) if plan is not None else []
                )
        elif plan.index < len(plan.stops):
            pending = set(plan.stops[plan.index + 1 :])
            finished = (
                set(plan.completed_this_visit)
                | set(plan.blocked_this_visit)
                | ledger_blocked
            )
            additions = needed_stores - pending - finished - {plan.stops[plan.index]}
            if additions:
                current_store = plan.stops[plan.index]
                current_position = (
                    self._town_map.store_position(current_store)
                    if self._town_map_active(snapshot)
                    else snapshot.player.position
                )
                old_remaining = plan.stops[plan.index + 1 :]
                reordered = self._order_town_needs(
                    snapshot,
                    needs,
                    old_remaining + sorted(additions),
                    current_position,
                )
                plan.stops[plan.index + 1 :] = reordered
                plan.inserted_this_visit.extend(sorted(additions))

        if plan is not None:
            for store_type in needed_stores:
                plan.need_categories[store_type] = tuple(
                    need.category
                    for need in needs
                    if need.store_type == store_type
                )

        while plan is not None and plan.index < len(plan.stops):
            store_type = plan.stops[plan.index]
            if store_type not in needed_stores:
                plan.index += 1
                continue
            if store_type in self._town_store_attempted:
                if (
                    store_type == STORE_HOME
                    and post_alchemist_home_needed
                    and STORE_HOME not in plan.blocked_this_visit
                ):
                    # A plan built up-front can already contain Home twice
                    # (catalog first, withdrawal after Alchemist).  Release the
                    # first visit's latch only for that explicit second phase.
                    self._rearm_town_store_for_new_work(STORE_HOME)
                    return STORE_HOME
                plan.skipped_latched.append(store_type)
                plan.index += 1
                continue
            return store_type

        if opening_q34 and opening_torch_shortage > 0:
            # The fresh-character route has exactly one owner until all Q34
            # throwing torches are carried.  If the General Store did not have
            # enough stock, wait for its next turnover and retry that same shop;
            # falling through to the ordinary terminal router starts unrelated
            # Home/Alchemist/Magic errands and destroys the opening route.
            if STORE_GENERAL not in self._town_store_attempted:
                return STORE_GENERAL
            # Mandatory opening stock is different from an optional restock
            # attempt: keep permitting one genuine General Store re-check per
            # completed turnover until the force requirement is satisfied.
            self._town_restock_rechecked.discard(STORE_GENERAL)
            return self._retry_after_store_restock(snapshot, (STORE_GENERAL,))

        if live_needs and all(
            need.store_type != STORE_HOME
            and need.store_type
            in self._town_visit_ledger.nonhome_attempted_without_effect
            for need in live_needs
        ):
            supplier = self._departure_supplier_counterfactual(snapshot)
            if supplier is not None:
                return supplier
            # An exhausted shop route does not exhaust non-shop remedies.
            # Settle existing restock/fundraising/identification owners below;
            # the departure evaluator alone may issue the no-owner verdict.

        self._town_terminal_transitions(snapshot)
        refreshed_needs = self._enumerate_town_needs(snapshot)
        if self._town_blocked_reason == "repetition":
            blocking = {
                need.category
                for need in self._departure_blocking_town_needs(snapshot)
            }
            # Equipment state machines are departure owners outside NeedSpec.
            blocking.update({"equipment-work", "equipment-transaction"})
            refreshed_needs = [
                need for need in refreshed_needs
                if need.category in blocking
            ]
        if refreshed_needs:
            refreshed_plan = self._build_town_errand_plan(snapshot, refreshed_needs)
            if refreshed_plan is not None:
                exhausted_stores = (
                    (
                        set(plan.completed_this_visit)
                        | set(plan.blocked_this_visit)
                    )
                    if plan is not None
                    else set()
                ) | ledger_blocked
                for store_type in refreshed_plan.stops:
                    if store_type in self._town_visit_ledger.nonhome_attempted_without_effect:
                        continue
                    restock_recheck = (
                        store_type in self._town_restock_rechecked
                        and store_type not in self._town_store_attempted
                    )
                    if (
                        (
                            store_type not in exhausted_stores
                            or restock_recheck
                        )
                        and store_type not in self._town_store_attempted
                    ):
                        if (
                            restock_recheck
                            and self._town_restock_waiting_for
                            and all(
                                waiting in self._town_restock_rechecked
                                for waiting in self._town_restock_waiting_for
                            )
                        ):
                            self._town_restock_waiting_for = ()
                        return store_type
        return None

    def _release_blocked_store_latches(self, store_type: int) -> None:
        """Release flow state that a blocked store can no longer service."""
        if store_type == STORE_HOME:
            self._release_identification_source_reservation()
            self._home_candidate_waiting = False
            self._home_pending_item = None
            self._home_pending_batch.clear()
            self._release_claim_goal(
                "target-unobserved", owners=("home-visit", "home-errand"),
                kinds=("Observe",), sources=("store-operation",),
            )
            self._home_atomic_withdraw_pending = None
            self._home_atomic_withdraw_move_identity = None
            self._home_random_teleport_withdrawal = None

    def _rearm_town_store_for_new_work(
        self, store_type: int, *, release_visit_bound: bool = False
    ) -> None:
        """Release a completed stop when the current stop creates new work there."""
        home_visit = getattr(self, "_home_visit", None)
        if (
            store_type == STORE_HOME
            and home_visit is not None
            and home_visit.attempts_used >= home_visit.attempt_limit
        ):
            return
        if (
            store_type == STORE_HOME
            and self._home_claim_uncomposable_signature is not None
        ):
            current_signature = self._home_claim_signature(
                getattr(home_visit, "request", None)
            )
            if current_signature == self._home_claim_uncomposable_signature:
                return
            self._home_claim_uncomposable_signature = None
        self._town_store_attempted.pop(store_type, None)
        if release_visit_bound:
            if store_type == STORE_HOME:
                self._home_store_block_owner = None
            self._town_visit_ledger.blocked_stores.discard(store_type)
            self._town_visit_ledger.blocked_store_limits.pop(store_type, None)
            self._town_visit_ledger.blocked_store_work_signatures.pop(
                store_type, None
            )
            self._town_visit_ledger.approach_fails.pop(store_type, None)
        plan = self._town_errand_plan
        if plan is None:
            return
        plan.completed_this_visit[:] = [
            store for store in plan.completed_this_visit if store != store_type
        ]
        plan.blocked_this_visit[:] = [
            store for store in plan.blocked_this_visit if store != store_type
        ]
        plan.skipped_latched[:] = [
            store for store in plan.skipped_latched if store != store_type
        ]

    def _home_claim_signature(
        self, request: object | None
    ) -> tuple[object, ...] | None:
        """Return the immutable identity of one filed Home claim."""
        if request is None:
            return None
        kind = getattr(request, "kind", None)
        requester = getattr(request, "requester", None)
        item_identity = getattr(request, "item_identity", None)
        batch = getattr(request, "batch", None)
        return (
            getattr(kind, "value", kind),
            requester,
            item_identity,
            getattr(request, "address", None),
            getattr(request, "quantity", None),
            getattr(request, "keep_set", None),
            getattr(request, "shelving_plan", None),
            batch,
        )

    def cross_town_shopping_state(self) -> dict[str, object]:
        state = self._cross_town_shopping_state()
        tour = bm_tour.facts(self)
        if tour is not None:
            state = {**state, "bm_tour": tour}
        from hengbot import finale_bm_tour  # import cycle
        circuit = finale_bm_tour.facts(self)
        return state if circuit is None else {**state, "finale_bm_tour": circuit}

    def _cross_town_shopping_state(self) -> dict[str, object]:
        expedition = self._cross_town_shopping
        if expedition is None:
            return dict(self._cross_town_shopping_funds)
        return {
            "trigger_town_id": expedition.trigger_town_id,
            "blocking_categories": list(expedition.blocking_categories),
            "shortage_costs": dict(expedition.shortage_costs),
            "reserve": expedition.reserve,
            "required_gold": expedition.required_gold,
            "candidate_order": list(expedition.candidate_order),
            "tried_towns": list(expedition.tried_towns),
            "target_town_id": expedition.target_town_id,
        }

    def _observe_cross_town_shopping_arrival(self, snapshot: Snapshot) -> None:
        expedition = self._cross_town_shopping
        if expedition is None or not snapshot.in_town:
            return
        current = self._effective_town_id(snapshot)
        if expedition.target_town_id != current:
            return
        # A town of the circuit reached (tried only later, ``_cross_town_shopping_key``): its
        # shelves are the leg's own work (n1-a life-546
        # 2026-12-13 22:09, town:blocked:stage-deadline:buy on a progressing circuit).
        town_visit_plan.note_errand_town(self, "cross-town-shopping", current)
        expedition.target_town_id = None
        # The transport child is finished; local shop owners may now execute.
        register = hold_claims(self)
        for claim in (register.current, *register.suspended):
            execution = getattr(claim, "execution", None)
            if (claim is not None and claim.closed is None
                    and claim.owner.value == "cross-town"
                    and execution is not None
                    and execution.expected_effect == f"arrive-town:{current}"):
                if claim is register.current:
                    register.complete("cross-town-shopping:arrived")
                else:
                    register.close_suspended(
                        claim.claim_id, "complete", "cross-town-shopping:arrived",
                    )

    def _cross_town_circuit_short(self, snapshot: Snapshot) -> list[tuple[str, int]]:
        """The wares the open supplier circuit still travels for: the one answer to "is this circuit
        still needed".  The holds of its towns and its next leg read it, so the leg never goes on
        where the holds have let the way home answer.  Reads only."""
        blocking = self._cross_town_shopping.blocking_categories
        return [shortage for shortage in self._cross_town_shortages(snapshot)
                if shortage[0] in blocking]

    def _cross_town_shopping_hold(self, snapshot: Snapshot) -> bool:
        """The hold itself, without the arrival observation (the quest
        terminals' verdict reads it; ``choose_key`` observes arrival first)."""
        expedition = self._cross_town_shopping
        if expedition is None or not snapshot.in_town:
            return False
        current = self._effective_town_id(snapshot)
        if expedition.target_town_id is not None:
            return True
        if current not in expedition.tried_towns and current not in expedition.candidate_order:
            return False
        remaining = self._cross_town_circuit_short(snapshot)
        unavailable = self._cross_town_unobtainable_categories(snapshot, remaining)
        return any(category not in unavailable for category, _ in remaining)

    def _cross_town_quest_hold(self, snapshot: Snapshot) -> bool:
        """A supplier circuit owns travel until fulfilled or all towns tried.

        Local shopping may finish at an empty shelf. That releases the next
        supplier leg, while fixed quests must still yield the whole trip.
        """
        expedition = self._cross_town_shopping
        if expedition is None or not snapshot.in_town:
            return False
        if expedition.target_town_id is not None:
            return True
        remaining = self._cross_town_circuit_short(snapshot)
        return bool(remaining) and (
            self._cross_town_shopping_hold(snapshot)
            or any(town not in expedition.tried_towns
                   and town != self._effective_town_id(snapshot)
                   for town in expedition.candidate_order)
        )

    def _renew_cross_town_circuit(self, snapshot: Snapshot) -> None:
        """Make the circuit held at the return from the dungeon this stay's: it starts from this
        town and asks every other one again.  What the last stay saw of their shelves still counts
        while it can stand (``_cross_town_known_sold_out``, read at the leg).

        n1-b life-476 2027-01-01 06:43:07 (town:blocked:survival:cure_critical_ready): the circuit
        opened in town 2 at 06:40:56 ended bought in town 3 with towns 0 and 1 tried, and the forced
        departure kept it.  A dive later, back in town 3 with none of 10, it read those two as tried,
        added town 3 and had no town left; town 2, where it began, was not among its towns."""
        circuit = self._cross_town_shopping
        circuit.trigger_town_id = self._effective_town_id(snapshot)
        circuit.candidate_order = self._cross_town_candidate_order(snapshot) or circuit.candidate_order
        circuit.tried_towns = []
        circuit.target_town_id = None

    def _cross_town_circuit_under_way(self, snapshot: Snapshot) -> bool:
        """Whether this stay's circuit has chosen or made a leg.  One renewed at the return
        (``_renew_cross_town_circuit``) has not: the town's own shops and Home come first, as before
        a new circuit's first leg."""
        circuit = self._cross_town_shopping
        return circuit is not None and (
            circuit.target_town_id is not None or bool(circuit.tried_towns)
            or circuit.trigger_town_id != self._effective_town_id(snapshot))

    @claims(ClaimOwner.CROSS_TOWN)
    def _cross_town_shopping_key(self, snapshot: Snapshot) -> str | None:
        """The supplier circuit's next leg.

        Each other town gets at most one leg a stay: ``tried_towns`` only grows within it.  A town
        whose suppliers were seen sold out and cannot have restocked since is tried without a leg
        (``_cross_town_known_sold_out``), so from stay to stay a town is asked again only once its
        shelf can have changed.

        A town of the circuit is tried when its shelves answered (the hold below is over in it),
        never by the arrival alone: a leg taken home before a shop was seen leaves its town to
        try (n1-c life-250 2026-12-25 04:43: Telmora, Morivant and Angwil marked with no shop
        entered).  A second leg to one town is no progress of the visit (town_visit_plan
        ``note_errand_town``), so the stage's deadline still bounds it."""
        if (snapshot.in_town and self._defer_town_errand(
                "cross-town", "shopping")):
            return None
        self._observe_cross_town_shopping_arrival(snapshot)
        if (self._cross_town_shopping is not None
                and self._cross_town_shopping.target_town_id is None
                and not self._cross_town_circuit_short(snapshot)):
            # Bought (or found): the circuit is over (a leg already chosen is finished, as the holds
            # read it).  Its towns no longer hold the way home, so a
            # leg would be paid back and forth (n1-a life-550 2026-12-25 13:00:54-13:03:36: Restore
            # Intelligence drunk in the Outpost, then 10 legs to Telmora and 10 back, 10,000 gold).
            self._offer_execution_no_step(
                producer="cross-town", work_id="cross-town-shopping",
                cause="no-unobtainable-shortage",
            )
            return None
        # The finale's circuit asks for its leg once its ``due`` has tried this town's suppliers:
        # the hold below, which counts a shelf by the ordinary purse, would keep it in a town no
        # owner shops in again (finale_hold's no-leg stop).
        if (self._cross_town_shopping_hold(snapshot)
                and not (finale_teleport_tour.circuit(self) is not None
                         and finale_teleport_tour.due(self, snapshot))):
            expedition = self._cross_town_shopping
            if expedition.target_town_id is None:
                return None
        shortages = self._cross_town_shortages(snapshot)
        unobtainable = self._cross_town_unobtainable_categories(
            snapshot, shortages
        )
        expedition = self._cross_town_shopping
        if expedition is None:
            if not unobtainable:
                self._offer_execution_no_step(
                    producer="cross-town", work_id="cross-town-shopping",
                    cause="no-unobtainable-shortage",
                )
                return None
            costs: dict[str, int] = {}
            for category, quantity in shortages:
                # A sold-out shelf shows no price: the base cost answers then.
                observed = fundraising_survival.known_price(self, category)
                if observed is None:
                    self._cross_town_shopping_funds = {
                        "trigger_town_id": self._effective_town_id(snapshot),
                        "blocking_categories": list(unobtainable),
                        "missing_price_for": category,
                        "funds_sufficient": None,
                        "candidate_order": list(
                            self._cross_town_candidate_order(snapshot)
                        ),
                        "tried_towns": [],
                    }
                    self._offer_execution_no_step(
                        producer="cross-town", work_id="cross-town-shopping",
                        cause=f"price-unobserved:{category}",
                    )
                    return None
                price, units = observed
                costs[category] = ceil(quantity / units) * price
            candidates = self._cross_town_candidate_order(snapshot)
            if not candidates:
                self._offer_execution_no_step(
                    producer="cross-town", work_id="cross-town-shopping",
                    cause="no-candidate-town",
                )
                return None
            required_gold = sum(costs.values()) + CROSS_TOWN_SHOPPING_RESERVE
            self._cross_town_shopping_funds = {
                "trigger_town_id": self._effective_town_id(snapshot),
                "blocking_categories": list(unobtainable),
                "shortage_costs": dict(costs),
                "reserve": CROSS_TOWN_SHOPPING_RESERVE,
                "required_gold": required_gold,
                "gold": snapshot.player.gold,
                "funds_sufficient": snapshot.player.gold >= required_gold,
                "candidate_order": list(candidates),
                "tried_towns": [],
            }
            if snapshot.player.gold < required_gold:
                return self._cross_town_funds_short(snapshot)
            expedition = CrossTownShoppingExpedition(
                trigger_town_id=self._effective_town_id(snapshot),
                blocking_categories=unobtainable,
                shortage_costs=costs,
                reserve=CROSS_TOWN_SHOPPING_RESERVE,
                required_gold=required_gold,
                candidate_order=candidates,
            )
            self._cross_town_shopping = expedition

        current = self._effective_town_id(snapshot)
        if (expedition.target_town_id is None and current in expedition.candidate_order
                and current not in expedition.tried_towns):
            expedition.tried_towns.append(current)
        # The finale's circuit loops by its own rule (finale_teleport_tour, an inn's night a loop).
        wanted = ([] if finale_teleport_tour.circuit(self) is not None
                  else [category for category, _ in self._cross_town_circuit_short(snapshot)])
        for next_town in expedition.candidate_order:
            if next_town in expedition.tried_towns or next_town == current:
                continue
            if wanted and self._cross_town_known_sold_out(snapshot, next_town, wanted):
                expedition.tried_towns.append(next_town)
                continue
            expedition.target_town_id = next_town
            key = self._town_teleport_key(snapshot, next_town, producer="cross-town", reason="town:cross-town-shopping")
            if key is not None:
                self.last_reason = f"town:cross-town-shopping:travel-{next_town}"
                self._adopt_decision_goal()
                self._offer_execution(
                    key, producer="cross-town",
                    work_id=f"cross-town-shopping:travel:{next_town}",
                    next_step="cross-town.travel",
                    arguments=(next_town,),
                    expected_effect=f"arrive-town:{next_town}",
                )
                return key
            fare = TOWN_TELEPORT_COST if next_town == 0 else 2 * TOWN_TELEPORT_COST
            if (snapshot.player.gold >= fare
                    and self._town_teleport_route(snapshot, next_town).key is not None):
                # Neither refused nor unroutable: the leg's entry waited for the
                # town's errand holder (an errand of this visit still running).
                # The circuit keeps its towns and asks again after the errand
                # (the Word of Recall circuit, owner 2026-11-17, would otherwise
                # end here and fall back to the time-pass).
                expedition.target_town_id = None
                self._offer_execution_no_step(
                    producer="cross-town", work_id="cross-town-shopping",
                    cause="travel-deferred",
                )
                return None
            # A refused or unroutable trip is terminal for this visit.  Do not
            # approach another Inn destination on the following decision.
            expedition.tried_towns.extend(
                town_id for town_id in expedition.candidate_order
                if town_id not in expedition.tried_towns
            )
            expedition.target_town_id = None
            self._offer_execution_no_step(
                producer="cross-town", work_id="cross-town-shopping",
                cause="travel-route-refused",
            )
            return None
        self._offer_execution_no_step(
            producer="cross-town", work_id="cross-town-shopping",
            cause="candidate-towns-exhausted",
        )
        return None

    def _cross_town_funds_short(self, snapshot: Snapshot) -> None:
        """The trip's gold is short: hand the gold to the fundraising owner, never hold for it.

        The ordinary fundraising owner and target (the mining set's kit, walk-in and gold return,
        the town end's mining cycle; MAINTAINABILITY.md rule 2): this owner opens the set at most
        once a visit, and only that opening re-arms the stores for the kit.  The decision goes on
        to the town's other owners, and when the set cannot start the town end settles the short
        leaf (its 1F mining cycle, else ``departs_when_spent`` for a provision such as the Identify staff, owner 2026-11-30
        「採掘をもう1回許す」).  n1-b life-435 2026-12-07 14:41 (Lv8 Magic-Eater, build
        bot-cc63d7620): the Identify staff for Q14 priced 814 and 950 against 613 gold, the set
        refused for want of its Treasure Detection (Home's 5 not taken while the visit's equipment
        swap held the Home), and this owner's WAIT ``town:cross-town-shopping-needs-funds``
        cleared the stores' attempts and held on each of 95 decisions until
        town:blocked:repetition.
        """
        epoch = self._town_visit_epoch
        if (self._fundraising_mode not in {"prepare", "mine", "scavenge"}
                and getattr(self, "_cross_town_funds_set_epoch", None) != epoch
                and fundraising_route.open_set(self, snapshot, fundraising_route.CROSS_TOWN_FUNDS)):
            # Once a visit: a set the town end closed unfinished (town_end_mining
            # ``close_unfinishable``) is not re-opened, the short leaf is the town end's.
            self._cross_town_funds_set_epoch = epoch
            self._planned_mining_runs = None
            self._town_store_attempted.clear()
        self._offer_execution_no_step(
            producer="cross-town", work_id="cross-town-shopping:funds",
            cause="funds-short:fundraising-owns",
        )
        return None

    def _set_town_store_attempted(
        self, store_type: int, turn: int, site_label: str, *, if_absent: bool = False
    ) -> None:
        """Set the existing latch and retain observation-only Home provenance."""
        if if_absent and store_type in self._town_store_attempted:
            return
        self._town_store_attempted[store_type] = (
            _SignatureScopedStoreVerdict(site_label)
            if site_label.startswith("claim-uncomposable:")
            else turn
        )
        if store_type == STORE_HOME:
            entry = {"turn": turn, "site": site_label}
            self._home_latch_active = entry
            self._home_latch_history = [*self._home_latch_history, entry][-8:]

    def _home_first_served(self) -> dict[tuple[int, int], int]:
        """Procurement classes sent to Home first this visit, with the Home
        pass count at that moment (the ledger is per town visit)."""
        return self._town_visit_ledger.__dict__.setdefault("home_first_served", {})

    def _home_settled_this_visit(self, item_class: tuple[int, int]) -> bool:
        """Whether this visit's Home work already answered the ware's Home-first.

        A Home list adopted this visit and a Home pass finished after it, or a
        Home pass since this ware was first sent to Home this visit.  The list
        then goes stale by the bot's own Home operations (a junk sweep's take),
        which do not bring the ware to Home.
        """
        ledger = self._town_visit_ledger
        passes = ledger.store_visits[STORE_HOME]
        scanned_at = ledger.__dict__.get("home_scan_adopted_at_pass")
        served_at = self._home_first_served().get(item_class)
        return ((scanned_at is not None and passes > scanned_at)
                or (served_at is not None and passes > served_at))

    def _purchase_has_fresh_home_absence(
        self, snapshot: Snapshot, item: StoreItem
    ) -> ProcurementHomeGate:
        """Release a buy only for fresh absence or a statically Home-less town.

        Home first is asked once per ware and visit (_home_settled_this_visit):
        n1-a life-492 (2026-11-06 16:24-16:25) was sent to Home for a 賢さ復活の
        薬, read the Home list and passed Home, whose junk sweep then left the
        list stale; at the Alchemist the stale list sent it to Home again, and
        that second trip ended in town:blocked:owner-retired-burst.
        """
        gate = self._purchase_home_gate(snapshot, item)
        if gate is ProcurementHomeGate.HOME_FIRST:
            self._home_first_served().setdefault(
                self._procurement_class(item),
                self._town_visit_ledger.store_visits[STORE_HOME],
            )
        return gate

    def _purchase_home_gate(
        self, snapshot: Snapshot, item: StoreItem
    ) -> ProcurementHomeGate:
        if self._opening_q1_shopping(snapshot) and self._opening_q1_purchase(snapshot) == item:
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "opening-q1-current-shelf",
            )
        if zul_trip.shopping(self, snapshot) and zul_trip.purchase(self, snapshot) == item:
            # _levitation_key asked the Home first (its knowledge holds no ring).
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "zul-levitation-current-shelf",
            )
        if me_staff_sequence.shopping(self, snapshot) and me_staff_sequence.purchase(self, snapshot) == item:
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "me-staff-current-shelf",
            )
        if (heroism_potion.is_heroism(item)
                and self._home_procurement_candidate(self._procurement_class(item)) is None):
            # The optional Heroism stock (owner 2026-11-12 「自宅にあれば先に取り出す」): Home
            # first only when the current Home list holds one; an unknown or stale list routes no
            # Home visit for it, the shelf sells it.
            self._home_procurement_probe = None
            self._home_procurement_fallthrough = "optional-current-shelf"
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "heroism-optional-current-shelf",
                wrapper_fallthrough="optional-current-shelf",
            )
        if self._is_required_identify_staff_purchase(snapshot, item):
            self._home_procurement_probe = None
            self._home_procurement_fallthrough = "required-current-shelf"
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "wrapper-required-current-shelf",
                wrapper_fallthrough="required-current-shelf",
            )
        if self._home_digger_untakeable(snapshot, item):
            self._home_procurement_probe = None
            self._home_procurement_fallthrough = "home-digger-untakeable"
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "wrapper-home-digger-untakeable",
                wrapper_fallthrough="home-digger-untakeable",
            )
        evaluated = self._evaluate_purchase_home_gate(snapshot, item)
        item_class = self._procurement_class(item)
        self._home_procurement_fallthrough_equivalence = (
            self._procurement_equivalence(item_class)
        )
        if not self._home_knowledge_current and self._home_settled_this_visit(item_class):
            self._home_procurement_probe = None
            self._home_procurement_fallthrough = "home-settled-this-visit"
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "wrapper-home-settled-this-visit",
                wrapper_fallthrough="home-settled-this-visit",
            )
        if not self._home_knowledge_current:
            self._home_procurement_probe = item_class
            if not self._current_town_has_home(snapshot):
                self._home_procurement_probe = None
                self._home_procurement_fallthrough = "town-without-home"
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE, "wrapper-town-without-home", wrapper_fallthrough="town-without-home")
            if not self._home_available(snapshot):
                self._home_procurement_probe = None
                self._record_purchase_home_refusal(
                    "town:blocked:procurement-home-unavailable"
                )
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.BLOCKED, "wrapper-home-unavailable")
            visit = self._store_visit
            transferred_visit = getattr(
                self._town_turn_arbiter, "_transferred_visit", None
            )
            if transferred_visit is not None:
                visit = transferred_visit
            filed = self._ensure_home_visit_request(snapshot)
            if (
                filed
                and visit is not None
                and visit.store_type != STORE_HOME
            ):
                self._home_procurement_probe = None
                self._record_purchase_home_refusal(
                    "shop:home-first-yields-to-current-visit"
                )
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.HOME_FIRST, "wrapper-yield-current-visit")
            approach = (
                self._shopping_approach_step(
                    snapshot, STORE_HOME, requester="shop-buy"
                ) if filed else None
            )
            if not filed or approach is None:
                self._home_procurement_probe = None
                self._record_purchase_home_refusal(
                    "town:blocked:procurement-home-unroutable"
                )
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.BLOCKED, "wrapper-home-unroutable")
            return self._record_home_gate(snapshot, item, ProcurementHomeGate.HOME_FIRST, "wrapper-stale-knowledge-route-home")
        if item.is_ammo:
            top_up = self._home_ammo_top_up(snapshot)
            if top_up is None:
                deferred_top_up = self._home_ammo_top_up(
                    snapshot, include_deferred=True
                )
                if deferred_top_up is not None:
                    signature = self._item_signature(deferred_top_up[0])
                    retried_deferred = getattr(
                        self, "_retried_deferred_home_items", set()
                    )
                    if signature not in retried_deferred:
                        if not hasattr(self, "_retried_deferred_home_items"):
                            self._retried_deferred_home_items = retried_deferred
                        self._retried_deferred_home_items.add(signature)
                        self._deferred_home_items.discard(signature)
                        getattr(self, "_deferred_home_item_sites", {}).pop(
                            signature, None
                        )
                        top_up = deferred_top_up
            if top_up is None:
                self._home_procurement_probe = None
                self._home_procurement_fallthrough = "fresh-catalogue-absence"
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "wrapper-fresh-catalogue-absence",
                    wrapper_fallthrough="fresh-catalogue-absence",
                )
            candidate, quantity = top_up
            signature = self._item_signature(candidate)
            self._home_procurement_probe = item_class
            self._home_pending_item = signature
            self._requeue_home_withdrawal(signature)
            self._home_pending_quantity = quantity
            self._home_pending_quantities[signature] = quantity
            self._home_withdrawal_queued = True
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.HOME_FIRST,
                "wrapper-candidate-home-first",
            )
        candidate = self._home_procurement_candidate(item_class)
        failure = getattr(self, "_home_procurement_withdraw_failure", None)
        viable_class_matches = self._home_procurement_viable_class_matches(
            item_class
        )
        viable_item = self._home_procurement_viable_item(item_class)
        if (
            viable_item is not None
            and self._home_take_missing(snapshot, viable_item) <= 0
        ):
            self._home_procurement_probe = None
            self._home_procurement_fallthrough = "no-procurement-need"
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "wrapper-no-procurement-need",
                wrapper_fallthrough="no-procurement-need",
            )
        all_viable_deferred = viable_class_matches > 0 and candidate is None
        viable_signatures = {
            self._item_signature(known)
            for known in self._home_knowledge_items
            if self._procurement_class_matches(known, item_class)
            and known.count > 0
            and (not known.is_torch or known.fuel > 0)
        }
        retried_deferred = getattr(
            self, "_retried_deferred_home_items", set()
        )
        retry_signatures = (
            viable_signatures - retried_deferred
            if all_viable_deferred else set()
        )
        if retry_signatures:
            if not hasattr(self, "_retried_deferred_home_items"):
                self._retried_deferred_home_items = retried_deferred
            self._retried_deferred_home_items.update(retry_signatures)
            self._deferred_home_items.difference_update(retry_signatures)
            deferred_sites = getattr(self, "_deferred_home_item_sites", {})
            for signature in retry_signatures:
                deferred_sites.pop(signature, None)
            if (
                failure is not None
                and failure.get("item_class")
                == self._procurement_equivalence(item_class)
            ):
                self._home_procurement_withdraw_failure = None
                failure = None
            candidate = self._home_procurement_candidate(item_class)
            all_viable_deferred = False
        if all_viable_deferred or (
            failure is not None
            and failure.get("item_class") == self._procurement_equivalence(item_class)
            and viable_class_matches > 0
        ):
            self._home_procurement_probe = None
            self._record_purchase_home_refusal(
                "town:blocked:home-withdraw-failed-stock-present"
            )
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.BLOCKED,
                "wrapper-withdraw-failed-stock-present",
            )
        if candidate is not None:
            missing = self._home_take_missing(snapshot, candidate)
            if missing <= 0:
                self._home_procurement_probe = None
                self._home_procurement_fallthrough = "no-procurement-need"
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "wrapper-no-procurement-need",
                    wrapper_fallthrough="no-procurement-need",
                )
            if self._must_have_past_closed_home(snapshot, item):
                self._home_procurement_probe = None
                self._home_procurement_fallthrough = "must-have-home-given-up"
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "wrapper-must-have-home-given-up",
                    wrapper_fallthrough="must-have-home-given-up",
                )
            identity = self._item_signature(candidate)
            self._home_procurement_probe = item_class
            self._home_pending_item = identity
            self._requeue_home_withdrawal(identity)
            self._home_pending_quantity = min(
                candidate.count,
                max(1, missing),
            )
            if not hasattr(self, "_home_pending_quantities"):
                self._home_pending_quantities = {}
            self._home_pending_quantities[identity] = self._home_pending_quantity
            self._queue_home_procurement_batch(snapshot, candidate)
            self._home_withdrawal_queued = True
            return self._record_home_gate(snapshot, item, ProcurementHomeGate.HOME_FIRST, "wrapper-candidate-home-first")
        self._home_procurement_probe = None
        self._home_procurement_fallthrough = "fresh-catalogue-absence"
        return self._record_home_gate(snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE, "wrapper-fresh-catalogue-absence", wrapper_fallthrough="fresh-catalogue-absence")

    def _home_given_up_this_visit(self) -> bool:
        """Whether this visit gave the Home up: the purchase gate's one reading of the latch."""
        return STORE_HOME in self._town_store_attempted

    def _must_have_past_closed_home(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """Whether ``item`` is bought from the shelf in hand although the Home holds its kind: the
        dive's own need (a departure supply, food among them, below its departure count, or the
        Identify staff below its floor: the leaves that may fill the pack's reserve), and this visit
        gave the Home up.

        n1-b life-476 2026-12-29 12:54: 3 of a trip's 5 Rations carried, 32,045 gold, 99 Rations on
        the General Store's page and four free slots; the Home held the Elvish Waybread the visit
        before had shed (departure_shed, 12:49), so the page sent the purchase to a Home already
        given up (identify-staff-reserve-terminal), and the visit stopped
        town:blocked:survival:food_ready.
        """
        return self._home_given_up_this_visit() and max(
            identify_floor_reserve_use(self, snapshot, item),
            supply_floor_reserve_use(self, snapshot, item)) > 0

    def _home_digger_untakeable(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """Whether the digger ``item`` is bought without asking Home first: no Home digger is one
        this visit's composer takes (policy_home ``_has_withdrawable_digging_tool`` /
        ``_home_digger_takeable``: the pack's reserve, the take's admission and the weight), the
        one answer the mining kit's other filers and the town end read.

        n1-a life-546 2026-11-30 08:51: Home's 12.0 lb shovel, refused by that answer (166.1 + 12.0
        of a 175.0 lb limit), was queued by this gate for the General Store's digger and taken
        anyway; the load stopped the visit town:blocked:survival:inventory_weight_ready.
        """
        return (item.is_digging_tool and self._home_knowledge_current
                and not self._has_withdrawable_digging_tool(snapshot))

    def _is_required_identify_staff_purchase(
        self, snapshot: Snapshot, item: StoreItem
    ) -> bool:
        """Use current Magic stock when Home-full retry items block sales."""
        retry_signatures = {
            entry[0] for entry in (
                getattr(self, "_home_full_retry_deposits", ()) or ()
            )
        }
        return (
            bool(retry_signatures)
            and any(
                self._item_signature(carried) in retry_signatures
                for carried in snapshot.inventory
            )
            and item.tval == TVAL_STAFF
            and item.sval == SV_STAFF_IDENTIFY
            and not self._identify_staff_ready(snapshot)
            # Home-first still holds: a current catalogue that shows a usable
            # Identify staff at Home keeps the ordinary Home gate.
            and not (self._home_knowledge_current and any(
                stored.tval == TVAL_STAFF and stored.sval == SV_STAFF_IDENTIFY
                and stored.charges > 0
                for stored in self._home_knowledge_items))
            and self._identify_staff_purchase_room(snapshot)
            and self._identify_staff_acquisition_worthwhile(
                snapshot, max(item.charges, item.pval)
            )
        )

    def _record_purchase_home_refusal(self, reason: str) -> None:
        """Retain a probe result without publishing it as a decided stop."""
        self._shop_selector_diagnostics["composition_refusal"] = reason
        self._shop_selector_diagnostics["composition_refusal_sequence"] = (
            self._decision_sequence
        )

    def _publish_purchase_home_block(self) -> None:
        """Publish the current probe's terminal only at a decided WAIT."""
        reason = self._shop_selector_diagnostics.get("composition_refusal")
        sequence = self._shop_selector_diagnostics.get(
            "composition_refusal_sequence"
        )
        if sequence == self._decision_sequence and reason in {
            "town:blocked:home-withdraw-failed-stock-present",
            "town:blocked:procurement-home-unavailable",
            "town:blocked:procurement-home-unroutable",
        }:
            self.last_reason = reason
            if reason == "town:blocked:home-withdraw-failed-stock-present":
                self._town_blocked_reason = reason

    def _evaluate_purchase_home_gate(
        self, snapshot: Snapshot, item: StoreItem
    ) -> ProcurementHomeGate:
        """Evaluate Home-first purchase policy without changing policy state."""
        if self._opening_q1_shopping(snapshot) and self._opening_q1_purchase(snapshot) == item:
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "opening-q1-current-shelf",
            )
        if zul_trip.shopping(self, snapshot) and zul_trip.purchase(self, snapshot) == item:
            # _levitation_key asked the Home first (its knowledge holds no ring).
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "zul-levitation-current-shelf",
            )
        if me_staff_sequence.shopping(self, snapshot) and me_staff_sequence.purchase(self, snapshot) == item:
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "me-staff-current-shelf",
            )
        if self._is_required_identify_staff_purchase(snapshot, item):
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "evaluate-required-current-shelf",
            )
        if not self._home_knowledge_current:
            if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
                town_has_home = True
                home_available = True
            else:
                visible_home = any(
                    grid.store_number == STORE_HOME for grid in snapshot.grids.values()
                )
                town_has_home = (
                    snapshot.town_id in TOWN_IDS_WITH_HOME
                    or snapshot.town_id not in {None, -1, ZUL_TOWN_ID}
                    or visible_home
                )
                home_available = bool(
                    visible_home or self._town_store_positions.get(STORE_HOME)
                )
            if not town_has_home:
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE, "evaluate-stale-town-without-home")
            if not home_available:
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.BLOCKED, "evaluate-stale-home-unavailable")
            visit = self._store_visit
            if visit is not None and visit.store_type != STORE_HOME:
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.HOME_FIRST, "evaluate-stale-current-visit")
            if self._town_blocked_reason is not None and (
                self._town_blocked_reason != "repetition"
            ):
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.BLOCKED, "evaluate-stale-town-blocked")
            if (
                self._home_given_up_this_visit()
                or self._town_store_blocked_under_applicable_bound(STORE_HOME, need="procurement")
                or self._town_visit_ledger.approach_fails[STORE_HOME]
                >= self._town_store_visit_limit(STORE_HOME)
            ):
                return self._record_home_gate(snapshot, item, ProcurementHomeGate.BLOCKED, "evaluate-stale-home-latched")
            step = self._nearest_goal_step(
                snapshot, lambda grid: grid.store_number == STORE_HOME
            )
            if step is None and self._town_map_active(snapshot):
                step = self._town_map_goal_step(
                    snapshot, self._town_map.store_position(STORE_HOME)
                )
            home_positions = self._town_store_positions.get(STORE_HOME)
            goal = (
                min(
                    home_positions,
                    key=lambda position: snapshot.player.position.distance_to(position),
                )
                if home_positions
                else None
            )
            if goal is None and self._town_map_active(snapshot):
                goal = self._town_map.store_position(STORE_HOME)
            if (
                step is None
                and goal is not None
                and snapshot.player.position.distance_to(goal) >= 3
            ):
                step = goal
            result = ProcurementHomeGate.HOME_FIRST if step is not None else ProcurementHomeGate.BLOCKED
            return self._record_home_gate(snapshot, item, result, "evaluate-stale-route-found" if step is not None else "evaluate-stale-route-missing")
        item_class = self._procurement_class(item)
        if item.is_ammo:
            top_up = self._home_ammo_top_up(snapshot)
            return self._record_home_gate(
                snapshot,
                item,
                (
                    ProcurementHomeGate.HOME_FIRST
                    if top_up is not None
                    else ProcurementHomeGate.ALLOW_PURCHASE
                ),
                (
                    "evaluate-candidate-home-first"
                    if top_up is not None
                    else "evaluate-no-candidate"
                ),
            )
        candidate = self._home_procurement_candidate(item_class)
        failure = getattr(self, "_home_procurement_withdraw_failure", None)
        viable_class_matches = self._home_procurement_viable_class_matches(
            item_class
        )
        viable_item = self._home_procurement_viable_item(item_class)
        if (
            viable_item is not None
            and self._home_take_missing(snapshot, viable_item) <= 0
        ):
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                "evaluate-no-procurement-need",
            )
        all_viable_deferred = viable_class_matches > 0 and candidate is None
        if all_viable_deferred or (
            failure is not None
            and failure.get("item_class") == self._procurement_equivalence(item_class)
            and viable_class_matches > 0
        ):
            return self._record_home_gate(
                snapshot, item, ProcurementHomeGate.BLOCKED,
                "evaluate-withdraw-failed-stock-present",
            )
        if candidate is not None:
            if self._home_take_missing(snapshot, candidate) <= 0:
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "evaluate-no-procurement-need",
                )
            if (
                item.tval == TVAL_STAFF
                and item.sval == SV_STAFF_IDENTIFY
                and not self._identify_staff_acquisition_worthwhile(
                    snapshot, max(candidate.charges, candidate.pval)
                )
            ):
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "evaluate-home-stock-not-worthwhile",
                )
            if self._must_have_past_closed_home(snapshot, item):
                return self._record_home_gate(
                    snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE,
                    "evaluate-must-have-home-given-up",
                )
            return self._record_home_gate(snapshot, item, ProcurementHomeGate.HOME_FIRST, "evaluate-candidate-home-first")
        return self._record_home_gate(snapshot, item, ProcurementHomeGate.ALLOW_PURCHASE, "evaluate-no-candidate")

    def _wanted_purchase_is_home_first_refused(
        self, snapshot: Snapshot, store_type: int
    ) -> bool:
        """Recognize an observed wanted purchase that Home-first would refuse."""
        observed_store = snapshot.store
        if observed_store is None:
            observation = self._shop_observation
            if observation is None:
                return False
            observed_store = observation[0]
        if observed_store.store_type != store_type:
            return False
        item = self._next_purchase(replace(snapshot, store=observed_store))
        return item is not None and self._evaluate_purchase_home_gate(
            snapshot, item
        ) is not ProcurementHomeGate.ALLOW_PURCHASE

    def _mana_survival_sale_candidate(
        self, snapshot: Snapshot, store_type: int
    ) -> InventoryItem | None:
        """Use only existing retention-safe, inscription-safe sale contracts."""
        if store_type == STORE_ALCHEMIST:
            return self._first_item(
                snapshot,
                lambda item: item.is_scroll
                and self._retention_surplus(snapshot, item) > 0
                and self._item_signature(item) not in self._unsellable_items,
            )
        if store_type == STORE_WEAPON:
            return self._first_item(
                snapshot,
                lambda item: item.is_ammo
                and self._retention_surplus(snapshot, item) > 0
                and self._item_signature(item) not in self._unsellable_items,
            )
        return None

    def _purchase_churn_rejected(self, store_type: int, item: StoreItem,
                                 snapshot: Snapshot | None = None) -> bool:
        """Whether buying ``item`` would buy back what this visit sold on purpose.

        The kinds the visit sold are one ledger (town_parted_kinds ``parted_kinds_this_visit``:
        the ordinary sale and the weight relief's), plus this store's latched classes; the kit
        needed now is bought back whatever was sold (``parted_kind_required``: the mining kit
        while a set is open or about to open, c4-a life-014 2026-10-20 14:00, and the fuller
        Identify staff of the swap).  ``snapshot`` None (a caller with no board) reads only the
        open mining set.
        """
        latched = (store_type, item.tval, item.sval) in getattr(
            self._town_visit_ledger, "purchase_churn_class_exclusions", set()
        )
        sold = (item.tval, item.sval) in town_parted_kinds.parted_kinds_this_visit(self)
        if not (latched or sold):
            return False
        return not town_parted_kinds.parted_kind_required(self, snapshot, item)

    def _purchase_churn_rows(self, snapshot: Snapshot) -> tuple[StoreItem, ...]:
        store = snapshot.store
        if store is None:
            return ()
        return tuple(
            item for item in store.items
            if self._purchase_churn_rejected(store.store_type, item, snapshot)
        )

    def _pending_disposal_completed(self, snapshot: Snapshot) -> bool:
        target_signature = getattr(self, "_pending_disposal_item", None)
        return (
            target_signature is not None
            and self._pending_disposal(snapshot) is None
            and getattr(self, "_home_pending_item", None) != target_signature
            and getattr(self, "_home_atomic_withdraw_pending", None) is None
        )

    def _next_purchase(self, snapshot: Snapshot, *, commit_churn: bool = False) -> StoreItem | None:
        """Apply the cheap fundraising-kit reserve to the normal buy order."""
        staff_first = bm_destruction_fund.page_purchase(self, snapshot)
        if staff_first is not None:
            purchase_source_journal.note_branch(self, purchase_source_journal.BM_PRIORITY)
            # Owner 2026-11-15 「破壊の杖は最優先で購入」: the shelved staff owns
            # the Black Market page (and holds the Magic-Eater staff buys) until
            # it is bought or its fund runs out (bm_destruction_fund.staff_pending).
            ware = staff_first[0]
            if ware is None or acquisition_waits(self, snapshot):
                return None
            if self._store_purchase_fits_pack(snapshot, ware):
                return ware
            self._shop_selector_diagnostics["pack_refusal"] = "full-pack-priority-ware"
            if commit_churn or getattr(self, "_shop_selection_commits", False):
                # Owner 2026-12-11 「杖を最優先で買います」: a staff refused only for a slot
                # starts the town's inventory pass (the full-pack refusal's own relief below).
                town_pack_headroom.make_room_for_refused_purchase(self, snapshot)
            return None
        if acquisition_waits(self, snapshot):
            return None
        if self._opening_q1_shopping(snapshot):
            purchase_source_journal.note_branch(self, purchase_source_journal.OPENING_Q1)
            item = self._opening_q1_purchase(snapshot)
            return item if item is not None and self._store_purchase_fits_pack(snapshot, item) else None
        if zul_trip.shopping(self, snapshot):
            purchase_source_journal.note_branch(self, purchase_source_journal.ZUL_TRIP)
            # The Zul trip's Ring of Levitation (owner 2026-11-07 「無ければ指輪を買う」):
            # the trip walks to this shelf, so the page buys its ring.  Without this
            # row the selector saw nothing wanted and the walk re-entered the shop
            # until the owner-retired burst (n1-c life-164 2026-11-08 03:50).
            item = zul_trip.purchase(self, snapshot)
            return item if item is not None and self._store_purchase_fits_pack(snapshot, item) else None
        if me_staff_sequence.shopping(self, snapshot):
            purchase_source_journal.note_branch(self, purchase_source_journal.ME_STAFF)
            item = me_staff_sequence.purchase(self, snapshot)
            return item if item is not None and self._store_purchase_fits_pack(snapshot, item) else None
        # The ordinary order (review 2026-11-23 (b)-6: counted, purchase_source_journal).
        purchase_source_journal.note_branch(self, purchase_source_journal.LEGACY)
        commit_churn = commit_churn or bool(
            getattr(self, "_shop_selection_commits", False)
        )
        # The order names only a ware the composer can pay for (item_reservation
        # ``purchase_funded``): an unfunded pick is read past by its class, as a ware the pack
        # cannot hold is, so a cheaper wanted ware behind it is still bought and a page with
        # none composes nothing in every reader (the in-store selection, the outside one-shot,
        # the shelf evidence and the observed-shop continuation).
        unfunded: set = set()
        while True:
            item = self._ordinary_next_purchase(snapshot, commit_churn, unfunded)
            if item is None or purchase_funded(
                    self, snapshot, item, self._purchase_quantity(snapshot, item)):
                return item
            kind = (item.tval, item.sval)
            if kind in unfunded:
                return None
            unfunded.add(kind)
            self._shop_selector_diagnostics["unfunded"] = item.name

    def _ordinary_next_purchase(self, snapshot: Snapshot, commit_churn: bool,
                                unfunded: set) -> StoreItem | None:
        """``_next_purchase``'s ordinary order, ``unfunded`` classes read past."""
        store = snapshot.store
        # _purchase_churn_rejected reads the ledger's class latch and its
        # exceptions; latched here without them, the mining kit's rebuy stayed
        # refused (n1-b life-306 2026-11-04 00:32: 財宝感知 latched before the
        # mining set opened, the Alchemist skipped on its shelf evidence).
        rejected_rows = self._purchase_churn_rows(snapshot)
        exclusions = {(item.tval, item.sval) for item in rejected_rows}
        # One verdict for the buy and the sale (item_use_route ``surplus``: 「no purchase rung
        # buys it back」): the ordinary order never buys a kind the town's sale sells the moment
        # it is carried.  n1-b life-416 2026-11-23 23:39:36-38 bought a Staff of Speed at 21,292
        # and sold it for 2,764 (the power at 99).
        surplus_classes = self._surplus_shelf_classes(snapshot)
        exclusions |= surplus_classes | unfunded
        if exclusions:
            attempted = set()
            while True:
                item = self._legacy_next_purchase_unreserved(
                    snapshot, excluded_classes=exclusions,
                    commit_state=commit_churn,
                )
                if item is None or not self._purchase_churn_rejected(
                    store.store_type, item, snapshot
                ):
                    break
                cls = (item.tval, item.sval)
                if cls in attempted:
                    item = None
                    break
                attempted.add(cls)
                exclusions.add(cls)
            if commit_churn:
                ledger = self._town_visit_ledger
                for rejected in rejected_rows:
                    signature = self._item_signature(rejected)
                    row = (store.store_type, signature)
                    cls = (store.store_type, rejected.tval, rejected.sval)
                    if row not in ledger.purchase_churn_exclusions:
                        ledger.purchase_churn_exclusions.add(row)
                        ledger.drift_warnings.append(
                            f"sell-rebuy-churn-skipped:{store.store_type}:{signature}"
                        )
                    ledger.purchase_churn_class_exclusions.add(cls)
        else:
            item = self._next_purchase_unreserved(
                snapshot, commit_state=commit_churn
            )
        refused = set(exclusions)
        while (
            item is not None
            and not self._store_purchase_fits_pack(snapshot, item)
            and (item.tval, item.sval) not in refused
        ):
            # Skip this nonstacking ware; a later stacking supply can still fit.
            refused.add((item.tval, item.sval))
            item = self._legacy_next_purchase_unreserved(
                snapshot, excluded_classes=refused, commit_state=commit_churn,
            )
        if (item is None and refused != exclusions) or (
            item is not None and not self._store_purchase_fits_pack(snapshot, item)
        ):
            self._shop_selector_diagnostics["pack_refusal"] = "full-pack-nonstacking"
            if commit_churn:
                # The wanted buy waits only on a slot: the town's inventory
                # pass shelves or sells first (make_room_for_purchase, owner
                # 2026-10-31 「自宅にいるなら先に不要物を仕舞う」).  n1-c
                # life-172 (2026-11-08 20:12): the dark street's light buy
                # was refused here, the shop left with nothing to shelve the
                # staff at Home, and the walk re-entered until the burst.
                town_pack_headroom.make_room_for_refused_purchase(self, snapshot)
            return None
        item = self._tiered_purchase(snapshot, item, refused, commit_churn)
        if item is not None and self._shelf_row_refused(snapshot, item):
            # A branch of the order that reads no exclusion: refused all the same.
            self._shop_selector_diagnostics["surplus_refusal"] = item.name
            return None
        if item is None or item.is_digging_tool or item.is_treasure_detection_scroll:
            return item
        curse_kind = self._required_remove_curse_kind(snapshot)
        if curse_kind is not None and self._store_item_is_supply(item, curse_kind):
            if (self._usable_remove_curse_scroll(snapshot) is not None
                    or self._home_remove_curse_scroll(snapshot) is not None):
                return None
            return item
        if (getattr(self, "_crossarea_fundraising_enforced", False)
                and self._fundraising_mode in {"mine", "scavenge"}
                and self._find_edible(snapshot) is None
                and snapshot.player.food_type == FOOD_TYPE_MANA
                and is_mana_food_ware(self, snapshot, item)):
            return item
        if (
            self._opening_q34_torch_shortage(snapshot) > 0
            and item.tval == TVAL_LITE
            and item.sval == SV_LITE_TORCH
        ):
            # The fresh-character contract is Q34 first.  Reserving the entire
            # 100g mining-kit budget here made a 100g birth character visit the
            # correct store, reject every torch, and fall back to Home.
            return item
        if (food_supply.below_trip(snapshot.player, snapshot.inventory)
                and food_supply.food_value(item) > 0):
            # One trip's food comes before the mining kit's reserve: the kit is what a trip
            # earns gold with, the food is what the trip lives on (n1-b life-420, 2026-11-28).
            return item
        if self._light_restores(snapshot, item):
            # So does the light: a trip cannot walk, read or travel without it (n1-b life-422,
            # 2026-11-28 23:30: its torch at 0 turns, 75 gold, the kit's reserve 85 for a digger
            # the scavenge set does not buy; the General Store sold no light and the light
            # restore walked back in 44 times).
            return item
        reserve = self._fundraising_kit_reserve(snapshot)
        if reserve == 0:
            return item
        quantity = self._purchase_quantity(snapshot, item)
        if snapshot.player.gold - item.price * quantity < reserve:
            return None
        return item

    def _light_restores(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """``item`` gives light back while the worn light is inadequate (the adequacy of the
        departure leaf light_ready, departure_leaf_classes.TOP_UP: the one reading of "is the
        light enough"): a lantern or a torch, or oil for a worn lantern."""
        from hengbot import departure_leaf_classes

        if not (item.is_lantern or item.is_torch or item.is_oil):
            return False
        if departure_leaf_classes.TOP_UP["light_ready"](self, snapshot):
            return False
        if item.is_oil:
            worn = self._worn_light(snapshot)
            return worn is not None and worn.is_lantern
        return True

    def _store_purchase_fits_pack(self, snapshot: Snapshot, item: StoreItem) -> bool:
        """Apply the common town budget and conservative carry estimate."""
        if room_assumed():
            return True
        quantity = min(item.count, max(1, self._purchase_quantity(snapshot, item)))
        slots = incoming_slots(snapshot, item, quantity)
        return purchase_fits(snapshot, item, quantity, policy=self) and (
            len(snapshot.inventory) < PACK_CAPACITY or slots == 0)

    @staticmethod
    def _purchase_diagnostic_category(item: StoreItem) -> str:
        """Return a compact diagnostic label without participating in selection."""
        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
            return "identify-staff"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_IDENTIFY:
            return "identify"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY:
            return "star-identify"
        if item.is_recall_scroll:
            return "recall"
        if item.is_teleport_scroll:
            return "teleport"
        if item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
            return "cure-critical"
        if item.tval == TVAL_POTION and item.sval == SV_POTION_SPEED:
            return "speed"
        if item.tval == TVAL_POTION and item.sval == SV_POTION_HEALING:
            return "healing"
        if item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_EXP:
            return "restore-life-levels"
        if item.is_treasure_detection_scroll:
            return "treasure-detection"
        if item.is_digging_tool:
            return "digging-tool"
        if item.is_ammo:
            return "ammo"
        if item.is_lantern:
            return "lantern"
        if item.is_oil:
            return "oil"
        if item.tval == TVAL_LITE and item.sval == SV_LITE_TORCH:
            return "torch"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_REMOVE_CURSE:
            return "remove-curse"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_REMOVE_CURSE:
            return "star-remove-curse"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_ENCHANT_WEAPON_TO_HIT:
            return "enchant-tohit"
        if item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_ENCHANT_WEAPON_TO_DAM:
            return "enchant-todam"
        if item.tval == TVAL_FOOD:
            return "food"
        if item.tval in {TVAL_WAND, TVAL_STAFF}:
            return "device"
        return "other"

    @staticmethod
    def _shop_candidate_diagnostics(
        item: StoreItem, category: str
    ) -> dict[str, object]:
        candidate: dict[str, object] = {
            "category": category,
            "name": item.name,
            "letter": item.letter,
            "price": item.price,
            "count": item.count,
        }
        if item.tval in {TVAL_WAND, TVAL_STAFF}:
            candidate["charges"] = item.charges
        return candidate

    def _record_shop_selector_diagnostics(
        self, snapshot: Snapshot, key: str
    ) -> None:
        """Capture selector evidence after the action; gameplay never consumes it."""
        store = snapshot.store
        diagnostic_snapshot = snapshot
        if store is None and self._shop_observation is not None:
            store = self._shop_observation[0]
            diagnostic_snapshot = replace(snapshot, store=store)

        wanted_item = (
            self._next_purchase_unreserved(diagnostic_snapshot)
            if store is not None else None
        )
        wanted = None
        if wanted_item is not None:
            wanted = self._shop_candidate_diagnostics(
                wanted_item, self._purchase_diagnostic_category(wanted_item)
            )

        selected_item = None
        if (
            store is not None
            and store.store_type != STORE_HOME
            and key.startswith(BUY_KEY)
            and len(key) > 1
        ):
            selected_item = next(
                (item for item in store.items if item.letter == key[1]), None
            )

        considered_item = selected_item or wanted_item
        considered = None
        rejection_reason = (
            "observed-page-nothing-wanted"
            if store is not None else "no-store-page-observed"
        )
        if considered_item is not None:
            considered = self._shop_candidate_diagnostics(
                considered_item,
                self._purchase_diagnostic_category(considered_item),
            )
            if selected_item is not None:
                rejection_reason = "selected"
            elif wanted_item is not None:
                reserve = self._fundraising_kit_reserve(diagnostic_snapshot)
                quantity = self._purchase_quantity(diagnostic_snapshot, wanted_item)
                reserved = (
                    not wanted_item.is_digging_tool
                    and not wanted_item.is_treasure_detection_scroll
                    and not (
                        self._opening_q34_torch_shortage(snapshot) > 0
                        and wanted_item.tval == TVAL_LITE
                        and wanted_item.sval == SV_LITE_TORCH
                    )
                    and reserve > 0
                    and snapshot.player.gold
                    - wanted_item.price * quantity
                    < reserve
                )
                rejection_reason = "reserved" if reserved else "preempted"

        composition_refusal = self._shop_selector_diagnostics.get(
            "composition_refusal"
        )
        composition_refusal_sequence = self._shop_selector_diagnostics.get(
            "composition_refusal_sequence"
        )
        purchase_provenance = self._shop_selector_diagnostics.get(
            "purchase_provenance"
        )
        home_deposit_refusal = self._shop_selector_diagnostics.get(
            "home_deposit_batch_refusal"
        )
        home_deposit_refusal_sequence = self._shop_selector_diagnostics.get(
            "home_deposit_batch_refusal_sequence"
        )
        settlement = self._shop_selector_diagnostics.get("observed_stop_settlement")
        unavailable = self._shop_selector_diagnostics.get("observed_unavailable")
        self._shop_selector_diagnostics = {
            "winning_rung": self.last_reason,
            "gold": snapshot.player.gold,
            "wanted_purchase": wanted,
            "considered_candidate": considered,
            "rejection_reason": rejection_reason,
        }
        if (settlement is not None
                and settlement["decision_sequence"] == self._decision_sequence):
            self._shop_selector_diagnostics["observed_stop_settlement"] = settlement
        if (unavailable is not None
                and unavailable["decision_sequence"] == self._decision_sequence):
            self._shop_selector_diagnostics["observed_unavailable"] = unavailable
        if (
            composition_refusal is not None
            and composition_refusal_sequence == self._decision_sequence
        ):
            self._shop_selector_diagnostics["composition_refusal"] = (
                composition_refusal
            )
            self._shop_selector_diagnostics["composition_refusal_sequence"] = (
                composition_refusal_sequence
            )
        if purchase_provenance is not None:
            self._shop_selector_diagnostics["purchase_provenance"] = (
                purchase_provenance
            )
        if (
            home_deposit_refusal is not None
            and home_deposit_refusal_sequence == self._decision_sequence
        ):
            self._shop_selector_diagnostics["home_deposit_batch_refusal"] = (
                home_deposit_refusal
            )
            self._shop_selector_diagnostics["home_deposit_batch_refusal_sequence"] = (
                home_deposit_refusal_sequence
            )
        invariant_defect = getattr(
            self, "_town_progress_invariant_defect", {}
        )
        if invariant_defect:
            self._shop_selector_diagnostics["town_progress_invariant"] = dict(
                invariant_defect
            )
        withdrawal_defect = getattr(
            self, "_withdrawal_unfulfilled_defect", {}
        )
        if withdrawal_defect:
            self._shop_selector_diagnostics["withdrawal_unfulfilled"] = dict(
                withdrawal_defect
            )

    def _destruction_purchase(self, snapshot: Snapshot) -> StoreItem | None:
        """The 50F+ *Destruction* gate as a required-for-this-errand purchase.

        User 2026-09-23 「買えるなら買って潜る」: when a town store stocks the
        method and the money suffices it is bought and the dive proceeds.  It
        is therefore NOT one of the Black Market optional picks — it ranks
        above them — but it still leaves the reserve the OTHER required
        supplies need untouched.  Neither ware sits on a fixed shelf (both are
        absent from the game's articles-on-sale table), so in practice the
        supplier is the Black Market; the Home copy is taken first by the
        ordinary Home-first procurement gate.
        """
        store = snapshot.store
        if store is None or self._missing_destruction_uses(snapshot) <= 0:
            return None
        reserve = self._required_departure_supply_reserve(snapshot)
        if reserve is None:
            # An unknown required price is not zero: refuse rather than spend
            # the reserve the other required supplies may still need.
            return None
        affordable = [
            item
            for item in store.items
            # Owner 2026-11-16 「深さの条件の定義に揃える」: only a ware that adds the
            # means (a staff the worn loadout makes reliable; a scroll never does).
            if self._supplies_destruction(snapshot, item)
            and item.count > 0
            and item.price <= snapshot.player.gold
            and snapshot.player.gold - item.price >= reserve
        ]
        if not affordable:
            return None
        return min(affordable, key=lambda item: item.price)

    def _black_market_optional_purchase(
        self, snapshot: Snapshot
    ) -> StoreItem | None:
        store = snapshot.store
        if store is None or store.store_type != STORE_BLACK:
            return None
        if self._required_remove_curse_kind(snapshot) is not None:
            return None
        reserve = self._full_departure_resupply_reserve(snapshot)
        if reserve is None:
            return None
        optional = [
            item
            for item in store.items
            if (
                # Owner 2026-11-07 「*破壊*の杖の優先度を上げる」「何本でも買う」: the
                # staff whenever shelved, however many are carried, and an
                # absorbed *Destruction* (class 16) does not waive it -- up to its
                # count limit (owner 2026-11-16, bm_destruction_fund.staff_wanted).
                (self._is_destruction_staff(item)
                 and bm_destruction_fund.staff_wanted(self, snapshot))
                # Owner 2026-11-20 「魔力復活の薬は魔道具術師が99Fと100Fをクリアするための
                # 非常に重要なアイテム」 (consumable table: 購入＋自宅): no ordinary store
                # sells it (store/articles-on-sale.cpp), the Black Market's are bought
                # and shelved at Home (consumable_policy.shelved_at_home).
                or (never_disposed(snapshot, item)
                    and consumable_policy.discretionary_buy((item.tval, item.sval))
                    # Owner 2026-11-20: up to the 99F/100F rocket target (restore_mana_target).
                    and restore_mana_target.wanted(self, snapshot))
                # Owner 2026-11-20 「*体力回復*の薬…を大量に持つ」: up to the finale's carry
                # (angband_finale; the consumable table buys none otherwise).
                or angband_finale.black_market_wanted(self, snapshot, item)
                or (
                    (
                        (
                            item.tval == TVAL_POTION
                            and item.sval in {SV_POTION_SPEED, SV_POTION_HEALING, SV_POTION_RESISTANCE}
                        )
                        or (
                            item.tval == TVAL_WAND
                            and item.sval == SV_WAND_STONE_TO_MUD
                            and item.charges > 0
                            and not self._has_charged_stone_to_mud(snapshot)
                            # Owner 2026-10-31 (me_device_policy answer 3) Stone to Mud
                            # 「1本目だけ買う」: the Magic-Eater's absorbed power is its
                            # carried wand.  n1-e life-005 2026-12-08 17:07: each absorbed
                            # copy left no wand, so the Black Market sold it four more at
                            # 1,645 (and each rode a Tower trip of 1,150), 22,003 -> 2,005 gold.
                            and not me_capability.has(self, snapshot, "wand", SV_WAND_STONE_TO_MUD)
                        )
                    )
                    # The owner's table rules optional buys (consumable_policy).
                    and consumable_policy.discretionary_buy((item.tval, item.sval))
                    and not me_capability.replaced_by_absorbed(
                        self, snapshot, item, me_capability.PURCHASE)
                    # Supervisor 2026-12-02: up to the carry target and one more at Home.
                    and optional_stock.purchase_allowance(self, snapshot, item) != 0
                )
            )
            and item.count > 0
            and snapshot.player.gold - item.price >= reserve
        ]
        if optional and finale_bm_tour.supplies_first(self, snapshot):
            # Owner 2026-11-23 「目標に届くまで99Fへは行かない」 with 2026-11-18 「必要なものは
            # 買う」: while a finale supply only the Black Market sells is short (the Restore
            # Mana, the Healing: 2026-11-24), the gold is the shortfall's.
            optional = [item for item in optional
                        if never_disposed(snapshot, item)
                        or angband_finale.black_market_wanted(self, snapshot, item)
                        or self._is_destruction_staff(item)]
        if not optional:
            return None
        # Owner 2026-11-15 「最優先」: while the shelved staff waits for its fund, no other ware
        # of this page is picked before it.  Coordinator 2026-12-21 (n1a-550-reachable-band-1221;
        # owner 2026-11-05 「資金に余裕があるとき闇市で購入する」): while the destination misses a
        # depth-row piece no owned set gives (gate_ware_wait ``wares``), the gold is that ware's.
        # n1-a life-550 14:14-14:30 bought a Healing (12,298) and a Resistance (10,351) here
        # while waiting for the confusion piece, 96,050 -> 15,846.  The required stock is bought
        # by its own rungs, not this optional pick.
        if (bm_destruction_fund.staff_pending(self, snapshot)
                or gate_ware_wait.wares(self, snapshot)):
            optional = [item for item in optional if self._is_destruction_staff(item)]
            if not optional:
                return None

        def held(item: StoreItem) -> int:
            if self._is_destruction_staff(item):
                return 0
            if item.tval == TVAL_WAND:
                return int(self._has_charged_stone_to_mud(snapshot))
            return self._count_potion(snapshot, item.sval)

        def kind_rank(item: StoreItem) -> int:
            if item.tval == TVAL_WAND:
                return 2
            return int(item.sval != SV_POTION_SPEED)

        def after_the_old_kinds(item: StoreItem) -> bool:
            # Owner 2026-11-05 「資金に余裕があるとき闇市で購入する」: from what the kinds
            # that save a life leave on this shelf.
            # The finale's *Healing* (angband_finale, owner 2026-11-20) after them too.
            return item.tval == TVAL_POTION and item.sval in {
                SV_POTION_RESISTANCE, angband_finale.STAR_HEALING[1]}

        # Supervisor 2026-12-03 (healing_reserve): while the character prepares the finale, its
        # Black Market supplies rank by the share of their count owned (pack and Home), the
        # shortest first, before the pack's count (which reads 0 for a supply kept at Home).
        return min(optional, key=lambda item: (
            not self._is_destruction_staff(item), after_the_old_kinds(item),
            angband_finale.owned_share(self, snapshot, (item.tval, item.sval)), held(item),
            kind_rank(item)))

    def _required_remove_curse_purchase(self, snapshot: Snapshot) -> StoreItem | None:
        store = snapshot.store
        kind = self._required_remove_curse_kind(snapshot)
        if (store is None or store.store_type == STORE_HOME or kind is None
                or self._usable_remove_curse_scroll(snapshot) is not None
                or self._home_remove_curse_scroll(snapshot) is not None):
            return None
        return next((item for item in store.items
                     if self._store_item_is_supply(item, kind)
                     and not me_capability.replaced_by_absorbed(
                         self, snapshot, item, me_capability.PURCHASE)
                     and item.price <= snapshot.player.gold), None)

    @staticmethod
    def _purchase_item_identity(item) -> tuple[object, ...]:
        return (
            item.name, item.tval, item.sval, getattr(item, "charges", 0),
            getattr(item, "aware", True),
        )

    def _purchase_rungs(self, context: PurchaseContext) -> tuple[PurchaseRung, ...]:
        """Return the ordered, live authority shared by buying and retention."""
        if self._opening_q1_shopping(context.snapshot):
            stage, store, ware, quantity, _ = self._opening_q1_plan(context.snapshot)
            if ware is None or context.snapshot.store is None or store != context.snapshot.store.store_type:
                return ()
            rung_id = {"quest-throwing-items": "quest:carry", "quest-healing": "quest:healing",
                       "quest-speed": "quest:speed", "fundraising-digger": "mining:digger",
                       "fundraising-detection": "mining:treasure-detection",
                       "fundraising-food": "mandatory:food", "fundraising-light": "legacy:lantern"}[stage]
            def match(ctx, item):
                if self._purchase_item_identity(item) != self._purchase_item_identity(ware):
                    return None
                return PurchaseMatch(rung_id, stage, self._purchase_item_identity(item),
                                     shortage=quantity, rationale="opening-q1:" + stage)
            return (PurchaseRung(rung_id, stage, match, purchase_rung_retention(rung_id),
                                 purchase_rung_tier(rung_id)),)
        if zul_trip.shopping(self, context.snapshot):
            # Owner 2026-11-07 「無ければ指輪を買う」: the Zul trip's Ring of Levitation.
            ware = zul_trip.purchase(self, context.snapshot)
            def match(ctx, item):
                if self._purchase_item_identity(item) != self._purchase_item_identity(ware):
                    return None
                return PurchaseMatch(zul_trip.BUY_RUNG, "levitation", self._purchase_item_identity(item),
                                     shortage=1, rationale="zul:levitation")
            return (PurchaseRung(zul_trip.BUY_RUNG, "levitation", match,
                                 purchase_rung_retention(zul_trip.BUY_RUNG),
                                 purchase_rung_tier(zul_trip.BUY_RUNG)),)
        if me_staff_sequence.shopping(self, context.snapshot):
            ware = me_staff_sequence.purchase(self, context.snapshot)
            if ware is None:
                return ()
            def match(ctx, item):
                if self._purchase_item_identity(item) != self._purchase_item_identity(ware):
                    return None
                return PurchaseMatch(me_staff_sequence.BUY_RUNG, "me-staff", self._purchase_item_identity(item),
                                     shortage=1, rationale="me-staff:one-of-each")
            return (PurchaseRung(me_staff_sequence.BUY_RUNG, "me-staff", match,
                                 purchase_rung_retention(me_staff_sequence.BUY_RUNG),
                                 purchase_rung_tier(me_staff_sequence.BUY_RUNG)),)
        snapshot = context.snapshot
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        strategy = self._carry_procurement_strategy(snapshot)

        def rung(rung_id, category, active, compatible, *, current=None, target=None, rationale=""):
            def match(ctx, item):
                if not active() or not compatible(item):
                    return None
                cur = current() if current is not None else None
                goal = target() if target is not None else None
                shortage = None if cur is None or goal is None else max(0, goal - cur)
                return PurchaseMatch(
                    rung_id, category, self._purchase_item_identity(item),
                    cur, goal, shortage, rationale or rung_id,
                )
            return PurchaseRung(rung_id, category, match,
                            purchase_rung_retention(rung_id), purchase_rung_tier(rung_id))

        rungs = []
        add = rungs.append
        curse_kind = self._required_remove_curse_kind(snapshot)
        add(rung("curse:required", "required-star-remove-curse"
                 if curse_kind == "star-remove-curse" else "remove-curse",
                 lambda: curse_kind is not None
                 and self._usable_remove_curse_scroll(snapshot) is None
                 and self._home_remove_curse_scroll(snapshot) is None,
                 lambda i: self._store_item_is_supply(i, curse_kind),
                 current=lambda: 0, target=lambda: 1))
        add(rung("legacy:lantern", "lantern", lambda: not self._owns_lantern(snapshot), lambda i: i.is_lantern))
        add(rung("legacy:oil", "oil", lambda: self._oil_below_departure_target(snapshot), lambda i: i.is_oil))
        add(rung("legacy:ration", "food", lambda: snapshot.player.food_type == FOOD_TYPE_RATION and self._needs_food_restock(snapshot), lambda i: food_supply.procurement_food(i, snapshot.store.items if snapshot.store is not None else ())))
        mining = lambda: self._fundraising_mode in {"prepare", "mine", "scavenge"}
        add(rung("mining:digger", "digging-tool", lambda: mining() and (not self._has_withdrawable_digging_tool(snapshot) or self._digger_buy_fallback_available(snapshot) or self._withdrawable_digging_tool_count(snapshot) < 2), lambda i: i.is_digging_tool))
        add(rung("mining:treasure-detection", "treasure-detection", lambda: mining() and self._count_treasure_detection_scrolls(snapshot) < self._mining_detection_stock_target(snapshot), lambda i: i.is_treasure_detection_scroll, current=lambda: self._count_treasure_detection_scrolls(snapshot), target=lambda: self._mining_detection_stock_target(snapshot)))
        add(rung("mandatory:recall", "recall", lambda: ledger["recall"].count < ledger["recall"].required_departure, lambda i: i.is_recall_scroll, current=lambda: ledger["recall"].count, target=lambda: ledger["recall"].required_departure))
        add(rung("mandatory:food", "food", lambda: snapshot.player.food_type != FOOD_TYPE_MANA and ledger["food"].count < ledger["food"].required_departure, lambda i: food_supply.procurement_food(i, snapshot.store.items if snapshot.store is not None else ()), current=lambda: ledger["food"].count, target=lambda: ledger["food"].required_departure))
        add(rung("mandatory:teleport", "teleport", lambda: ledger["teleport"].count < ledger["teleport"].required_departure, lambda i: i.is_teleport_scroll, current=lambda: ledger["teleport"].count, target=lambda: ledger["teleport"].required_departure))
        add(rung("mandatory:cure", "cure-critical", lambda: ledger["cure"].count < ledger["cure"].required_departure, lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_CURE_CRITICAL, current=lambda: ledger["cure"].count, target=lambda: ledger["cure"].required_departure))
        # The 50F+ *Destruction* gate (user 2026-09-23 「買えるなら買って潜る」).
        # Required for this errand, not a Black Market indulgence: it sits with
        # the other mandatory rungs and is filtered only by the money reserve
        # the OTHER required supplies already hold.  Nothing stocks these two
        # wares on a fixed shelf (they are absent from the game's
        # articles-on-sale table), so in practice the supplier is the Black
        # Market or the Home page, both of which reach this same ladder.
        destruction_reserve: list[int | None] = []

        def destruction_affordable(item) -> bool:
            if not destruction_reserve:
                destruction_reserve.append(
                    self._required_departure_supply_reserve(snapshot)
                )
            reserve = destruction_reserve[0]
            return (
                reserve is not None
                and snapshot.player.gold - item.price >= reserve
            )

        add(rung(
            "mandatory:destruction",
            "destruction",
            # Owner 2026-11-28: the stay's Tower recharge of the owned staves comes first
            # (destruction_means ``recharge_covers``); buying is its fallback.
            lambda: (self._missing_destruction_uses(snapshot) > 0
                     and not destruction_means.Means(self, snapshot).recharge_covers()),
            lambda i: self._supplies_destruction(snapshot, i) and destruction_affordable(i),
            current=lambda: self._total_destruction_uses(snapshot),
            target=lambda: self._required_destruction_uses(snapshot),
            rationale="destruction-gate",
        ))
        add(rung("identify:normal", "identify", lambda: self._identification_need == "normal" and self._carried_identification_source(snapshot, full=False) is None, lambda i: i.tval == TVAL_SCROLL and i.sval == SV_SCROLL_IDENTIFY))
        add(rung("identify:full", "star-identify", lambda: home_identify_backlog.source_available(self, snapshot, full=True) is None and home_identify_backlog.purchase_wanted(self, snapshot), lambda i: i.tval == TVAL_SCROLL and i.sval == SV_SCROLL_STAR_IDENTIFY))
        for stat in snapshot.player.drained_stats:
            sval = RESTORE_POTION_SVAL_BY_STAT.get(stat)
            if sval is not None:
                add(rung(f"restore:{stat}", "restore", lambda s=sval: not self._restore_potion_waits_for_alchemist(snapshot, s) and not any(i.tval == TVAL_POTION and i.sval == s and i.aware for i in snapshot.inventory), lambda i, s=sval: i.tval == TVAL_POTION and i.sval == s))
        add(rung("restore:proactive", "restore", lambda: True, lambda i: i.tval == TVAL_POTION and i.sval in set(RESTORE_POTION_SVAL_BY_STAT.values())))
        add(rung("experience:restore-life-levels", "restore-life-levels", lambda: self._experience_restore_purchase_wanted(snapshot), lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_RESTORE_EXP))
        if strategy is not None:
            force = strategy.required_force
            carry_live = lambda: any(
                not bool(status["ready"])
                for status in self._quest_carry_status(snapshot, force).values()
            )
            add(rung("quest:carry", "quest-carry", carry_live, lambda i: self._quest_carry_target_for_item(snapshot, i, force) is not None and (self._quest_carry_target_for_item(snapshot, i, force)[0] != "launcher_ammo" or self._ammo_purchase_preserves_plan(snapshot, i)) and self._quest_carry_target_for_item(snapshot, i, force)[1] < self._quest_carry_target_for_item(snapshot, i, force)[2]))
            add(rung("quest:damage-ammo", "quest-carry", carry_live, lambda i: i == self._quest_damage_ammo_ware(snapshot, force, snapshot.store)))
            add(rung("quest:speed", "speed", lambda: self._exact_potion_count(snapshot, SV_POTION_SPEED) < me_capability.force_count(self, snapshot, force, "speed_potions"), lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_SPEED, current=lambda: self._exact_potion_count(snapshot, SV_POTION_SPEED), target=lambda: me_capability.force_count(self, snapshot, force, "speed_potions")))
            add(rung("quest:healing", "healing", lambda: self._strategy_heal_potion_count(snapshot, force) < int(force.get("heal_potions", 0)), lambda i: is_heal_potion_for(i, force), current=lambda: self._strategy_heal_potion_count(snapshot, force), target=lambda: int(force.get("heal_potions", 0))))
        add(rung("tail:recall", "recall", lambda: not self._recall_ready(snapshot), lambda i: i.is_recall_scroll))
        add(rung("tail:mana-food", "device", lambda: snapshot.player.food_type == FOOD_TYPE_MANA and (not self._food_ready(snapshot) or (getattr(self, "_crossarea_fundraising_enforced", False) and self._fundraising_mode in {"mine", "scavenge"} and self._find_edible(snapshot) is None)), lambda i: is_mana_food_ware(self, snapshot, i)))
        add(rung("tail:torch", "torch", lambda: self._planned_depth() <= TORCH_THROW_MAX_DEPTH and self._matching_ammo(snapshot) is None and self._count_throwing_torches(snapshot) < torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET), lambda i: i.is_torch and getattr(i, "fuel", 1) > 0, current=lambda: self._count_throwing_torches(snapshot), target=lambda: torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)))
        add(rung("tail:teleport", "teleport", lambda: not self._teleport_ready(snapshot), lambda i: i.is_teleport_scroll))
        add(rung("tail:cure", "cure-critical", lambda: not self._cure_critical_ready(snapshot), lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_CURE_CRITICAL))
        # Owner 2026-11-26 「盗賊は魔法を使える」: a caster's cast books (realm_spell_book), right
        # after the departure supplies, from the gold above the full departure resupply.
        add(rung("realm-book:buy", realm_spell_book.CATEGORY, lambda: bool(realm_spell_book.wanted_books(self, snapshot)), lambda i: realm_spell_book.purchase_units(self, snapshot, i) > 0))
        # Supervisor 2026-12-14: the Scrolls of Detect Traps a 48F/49F landing refused only for
        # the trap detection lacks (trap_detection_scrolls), from the gold above the full
        # departure resupply.
        add(rung("tail:detect-traps", trap_detection_scrolls.CATEGORY, lambda: trap_detection_scrolls.scroll_shortage(self, snapshot) > 0, lambda i: trap_detection_scrolls.scroll_purchase_units(self, snapshot, i) > 0, current=lambda: trap_detection_scrolls.scrolls_carried(snapshot), target=lambda: trap_detection_scrolls.scroll_carry_target(self, snapshot)))
        # Owner 2026-11-11 「恐怖耐性がないとき…持ち歩く数は仮に15服」: below every departure
        # supply, from the gold above the full departure resupply (owner 2026-10-08), at the
        # Temple's shelf (never the Black Market's).
        add(rung("tail:heroism", "heroism", lambda: self._heroism_shortage(snapshot) > 0, lambda i: heroism_potion.is_heroism(i) and self._heroism_purchase_units(snapshot, i) > 0, current=lambda: heroism_potion.carried(snapshot), target=lambda: heroism_potion.carry_target(snapshot)))
        # Owner 2026-11-20 「テレポートの巻物を大量に持つ」 (40): below every departure supply,
        # from the gold above the full departure resupply, like the Heroism stock.
        add(rung("tail:angband-finale", angband_finale.CATEGORY, lambda: angband_finale.shortage(self, snapshot, angband_finale.TELEPORT) > 0, lambda i: i.is_teleport_scroll and self._angband_finale_purchase_units(snapshot, i) > 0, current=lambda: angband_finale.owned(self, snapshot, angband_finale.TELEPORT), target=lambda: angband_finale.CARRY[angband_finale.TELEPORT]))
        # Owner 2026-11-26 「魔力充填の巻物を10巻持っていき」: a race that eats device charges, at the
        # Alchemist (its regular stock), from the gold above the full departure resupply.
        add(rung("tail:angband-finale-recharging", angband_finale.CATEGORY, lambda: angband_finale.shortage(self, snapshot, angband_finale.RECHARGING) > 0, lambda i: angband_finale.is_recharging(i) and self._angband_finale_purchase_units(snapshot, i) > 0, current=lambda: angband_finale.owned(self, snapshot, angband_finale.RECHARGING), target=lambda: angband_finale.RECHARGING_CARRY))
        launcher = self._equipped_launcher(snapshot)
        add(rung("tail:ammo", "ammo", lambda: launcher is not None and self._count_matching_ammo(snapshot) < self._ammo_procurement_target(snapshot), lambda i: launcher is not None and i.tval == launcher.ammo_tval and is_plain_store_ammo(i) and self._ammo_purchase_preserves_plan(snapshot, i), current=lambda: self._count_matching_ammo(snapshot), target=lambda: self._ammo_procurement_target(snapshot)))
        add(rung(
            "tail:identify-staff", "identify-staff",
            lambda: not self._identify_staff_ready(snapshot)
            and self._identify_staff_purchase_room(snapshot),
            lambda i: i.tval == TVAL_STAFF
            and i.sval == SV_STAFF_IDENTIFY
            and max(i.charges, i.pval) > 0
            and self._identify_staff_acquisition_worthwhile(
                snapshot, max(i.charges, i.pval)
            ),
        ))
        add(rung("ability-gear:buy", "ability-gear", lambda: True, lambda i: ability_gear.rung_matches(self, snapshot, i)))
        add(rung("zul:levitation", "levitation", lambda: True, lambda i: zul_trip.rung_matches(self, snapshot, i)))
        black_market_pick = self._black_market_optional_purchase(snapshot)
        add(rung("black-market:destruction", "destruction", lambda: black_market_pick is not None and self._is_destruction_staff(black_market_pick), lambda i: self._is_destruction_staff(i)))
        # bm_destruction_fund.PRIORITY_WARES' telepathy row (owner 2026-11-15 「完全なテレパシーを
        # 闇市で最優先で買う」): this stay's shelved ware, bought by its page_purchase.  The
        # rung id stays a literal for the purchase registry (town_work_manifest).
        add(rung("priority-ware:telepathy", "telepathy", lambda: True, lambda i: bm_destruction_fund.rung_matches(self, snapshot, "telepathy", i)))
        # Its speed-staff row (owner 2026-11-21 「スピードの杖の一本目は最優先にする」).
        add(rung("priority-ware:speed-staff", "device", lambda: True, lambda i: bm_destruction_fund.rung_matches(self, snapshot, "speed-staff", i)))
        # Its rocket row (owner 2026-11-22 「ロケットの魔法棒の購入優先度を最優先に」).
        add(rung("priority-ware:rocket", "device", lambda: True, lambda i: bm_destruction_fund.rung_matches(self, snapshot, "rocket", i)))
        # Its detection-rod row (owner 2026-11-26 「50F以降は全感知のロッドを持つ」).
        add(rung("priority-ware:detection-rod", "device", lambda: True, lambda i: bm_destruction_fund.rung_matches(self, snapshot, "detection-rod", i)))
        # Its blind-staff row (supervisor 2026-11-29, blind_teleport_staff).
        add(rung("priority-ware:blind-staff", "device", lambda: True, lambda i: bm_destruction_fund.rung_matches(self, snapshot, "blind-staff", i)))
        add(rung("black-market:speed", "speed", lambda: black_market_pick is not None and black_market_pick.tval == TVAL_POTION and black_market_pick.sval == SV_POTION_SPEED, lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_SPEED))
        add(rung("black-market:healing", "healing", lambda: black_market_pick is not None and black_market_pick.tval == TVAL_POTION and black_market_pick.sval == SV_POTION_HEALING, lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_HEALING))
        add(rung("black-market:resistance", "resistance", lambda: black_market_pick is not None and black_market_pick.tval == TVAL_POTION and black_market_pick.sval == SV_POTION_RESISTANCE, lambda i: i.tval == TVAL_POTION and i.sval == SV_POTION_RESISTANCE))
        add(rung("black-market:stone-to-mud", "device", lambda: black_market_pick is not None and black_market_pick.tval == TVAL_WAND, lambda i: i.tval == TVAL_WAND and i.sval == SV_WAND_STONE_TO_MUD and i.charges > 0))
        # Class 16's device policy table: 「1本目を見たら買う」/「2本目以降も買う」
        # from the gold the staff sequence can spare (me_device_policy).
        add(rung("me-device:policy", "device", lambda: True, lambda i: me_device_policy.purchase_wanted(self, snapshot, i)))
        add(rung("curse:normal", "remove-curse", lambda: self._has_normal_remove_curse_target(snapshot) and self._find_remove_curse_scroll(snapshot) is None, lambda i: i.tval == TVAL_SCROLL and i.sval in {SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE}))
        add(rung("curse:star-reserve", "star-remove-curse", lambda: self._has_unremovable_curse_target(snapshot) or self._star_remove_curse_reserve_purchase_needed(snapshot), lambda i: i.tval == TVAL_SCROLL and i.sval == SV_SCROLL_STAR_REMOVE_CURSE))
        add(rung("tail:launcher-enchant", "launcher-enchant", lambda: self._launcher_enchant_purchase(snapshot) is not None, lambda i: i.tval == TVAL_SCROLL and i.sval in {SV_SCROLL_ENCHANT_WEAPON_TO_HIT, SV_SCROLL_ENCHANT_WEAPON_TO_DAM}))
        return tuple(rungs)

    # Owner Q8 (2026-11-22): how many of today's later picks the short-money tier reads.
    TIERED_PURCHASE_PICKS = 6

    def _purchase_tier(self, snapshot: Snapshot, item) -> str | None:
        """The highest tier among the live rungs this ware closes (None: no rung matches)."""
        tiers = [purchase_rung_tier(match.rung_id)
                 for match in self._matching_live_purchase_rungs(snapshot, item)]
        return min(tiers, key=tier_rank) if tiers else None

    def _higher_tier_on_page(self, snapshot: Snapshot, tier: str | None) -> bool:
        """A ware of this page closes a live rung of a tier above ``tier``."""
        store = snapshot.store
        context = PurchaseContext(snapshot)
        rungs = [rung for rung in self._purchase_rungs(context)
                 if tier_rank(rung.tier) < tier_rank(tier)]
        return store is not None and any(
            rung.match(context, ware) is not None for rung in rungs for ware in store.items)

    def _purchase_cost(self, snapshot: Snapshot, ware) -> int:
        """The gold one purchase of ``ware`` takes (its price times the quantity bought)."""
        return ware.price * max(1, self._purchase_quantity(snapshot, ware))

    def _tiered_purchase(self, snapshot: Snapshot, first, excluded, commit_state: bool):
        """Owner Q8 「お金が足りない時は区分の高い段から買う。今の順は区分の中で保つ」.

        ``first`` is today's pick.  When a ware of a higher tier is on the page, today's order
        is read on (up to ``TIERED_PURCHASE_PICKS`` more picks, each class excluded once picked);
        when the gold does not cover every pick, the first pick of the highest tier is bought
        (purchase_rungs ``short_money_choice``).  With the gold for all of them, ``first``."""
        if first is None or snapshot.store is None:
            return first
        tier = self._purchase_tier(snapshot, first)
        if tier_rank(tier) == tier_rank(TIER_PRIORITY) or not self._higher_tier_on_page(snapshot, tier):
            return first

        picks = [(first, self._purchase_cost(snapshot, first), tier)]
        excluded = set(excluded) | {(first.tval, first.sval)}
        for _ in range(self.TIERED_PURCHASE_PICKS):
            ware = self._legacy_next_purchase_unreserved(
                snapshot, excluded_classes=excluded, commit_state=False)
            if ware is None:
                break
            excluded.add((ware.tval, ware.sval))
            if self._store_purchase_fits_pack(snapshot, ware):
                picks.append((ware, self._purchase_cost(snapshot, ware), self._purchase_tier(snapshot, ware)))
        chosen = short_money_choice(picks, snapshot.player.gold)
        if chosen is not first:
            self._shop_selector_diagnostics["purchase_tier"] = (
                f"short-money:{picks[0][2]}->{self._purchase_tier(snapshot, chosen)}")
        return chosen

    def _surplus_shelf_classes(self, snapshot: Snapshot) -> set:
        """The (tval, sval) classes of this page whose every ware is refused (``_shelf_row_refused``):
        the ordinary order's exclusions, as ``_matching_live_purchase_rungs`` refuses them to the
        rungs."""
        store = snapshot.store
        if store is None:
            return set()
        verdicts: dict = {}
        for ware in store.items:
            cls = (ware.tval, ware.sval)
            verdicts[cls] = verdicts.get(cls, True) and self._shelf_row_refused(snapshot, ware)
        return {cls for cls, refused in verdicts.items() if refused}

    def _matching_live_purchase_rungs(self, snapshot: Snapshot, item) -> tuple[PurchaseMatch, ...]:
        if (me_capability.replaced_by_absorbed(self, snapshot, item, me_capability.PURCHASE)
                or self._shelf_row_refused(snapshot, item)):
            return ()
        context = PurchaseContext(snapshot)
        return tuple(match for rung in self._purchase_rungs(context) if (match := rung.match(context, item)) is not None)

    def _ammo_purchase_preserves_plan(self, snapshot: Snapshot, item: StoreItem) -> bool:
        launcher = self._equipped_launcher(snapshot)
        plan = self._ammo_plan(snapshot, AMMO_CARRY_TARGET, launcher)
        if launcher is None or item.tval != launcher.ammo_tval:
            return False
        if plan.carried_count >= self._ammo_procurement_target(snapshot, item):
            return False
        if plan.plain_slot is None:
            return len(plan.kept_slots) < 2 and len(snapshot.inventory) < PACK_CAPACITY
        plain = next(it for it in snapshot.inventory if it.slot == plan.plain_slot)
        return self._store_item_stacks_with_inventory(plain, item)

    @staticmethod
    def _store_item_stacks_with_inventory(pack: InventoryItem, item: StoreItem) -> bool:
        """Whether the game has enough observed identity to merge these stacks."""
        if isinstance(item, StoreItem):
            exported = getattr(item, "exported_fields", frozenset())
            fields = (
                "aware", "known", "fully_known", "pval", "fuel", "timeout", "charging",
                "is_ego", "is_artifact", "is_cursed", "is_broken",
                "to_h", "to_d", "to_a", "ac", "known_flags",
            )
            if pack.tval != item.tval or pack.sval != item.sval:
                return False
            if any(
                field in exported and getattr(pack, field) != getattr(item, field)
                for field in fields
            ):
                return False
            if "inscription" in exported and pack.inscription != item.inscription:
                return False

            dice_exported = "damage_dice" in exported
            if dice_exported and (
                pack.damage_dice_num != item.damage_dice_num
                or pack.damage_dice_sides != item.damage_dice_sides
            ):
                return False

            weapon_tvals = {
                TVAL_SHOT, TVAL_ARROW, TVAL_BOLT, TVAL_BOW, TVAL_DIGGING,
                TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD,
            }
            armour_tvals = {
                TVAL_BOOTS, TVAL_GLOVES, TVAL_HELM, TVAL_CROWN, TVAL_SHIELD,
                TVAL_CLOAK, TVAL_SOFT_ARMOR, TVAL_HARD_ARMOR, TVAL_DRAG_ARMOR,
            }
            if item.tval in weapon_tvals:
                visible_pattern = (
                    r"^(?P<kind>.*?)\s*\((?P<num>\d+)d(?P<sides>\d+)\)\s*"
                    r"\((?P<to_h>[+-]\d+),(?P<to_d>[+-]\d+)\)"
                )
                visible = re.search(visible_pattern, item.name)
                pack_visible = re.search(visible_pattern, pack.name)
                missing = not dice_exported or not {"to_h", "to_d"} <= exported
                if missing and (visible is None or pack_visible is None):
                    return False
                if missing and visible.group("kind") != pack_visible.group("kind"):
                    return False
                if not dice_exported and (
                    pack.damage_dice_num != int(visible.group("num"))
                    or pack.damage_dice_sides != int(visible.group("sides"))
                ):
                    return False
                for field in ("to_h", "to_d"):
                    if field not in exported and getattr(pack, field) != int(
                        visible.group(field)
                    ):
                        return False
            elif item.tval in armour_tvals:
                visible_pattern = r"^(?P<kind>.*?)\s*\[(?P<ac>\d+),(?P<to_a>[+-]\d+)\]"
                visible = re.search(visible_pattern, item.name)
                pack_visible = re.search(visible_pattern, pack.name)
                missing = not {"ac", "to_a"} <= exported
                if missing and (visible is None or pack_visible is None):
                    return False
                if missing and visible.group("kind") != pack_visible.group("kind"):
                    return False
                for field in ("ac", "to_a"):
                    if field not in exported and getattr(pack, field) != int(
                        visible.group(field)
                    ):
                        return False
            return True
        fields = (
            "tval", "sval", "aware", "known", "fully_known", "pval",
            "fuel", "timeout", "is_ego", "is_artifact", "is_cursed",
            "is_broken", "to_h", "to_d", "to_a", "ac",
            "damage_dice_num", "damage_dice_sides", "known_flags",
        )
        defaults = {"known_flags": frozenset()}
        return all(
            getattr(pack, field) == getattr(item, field, defaults.get(field, 0))
            for field in fields
        ) and (not pack.inscription or pack.inscription == item.inscription)

    def _item_matches_purchase_rung(self, snapshot: Snapshot, item) -> bool:
        # Equipment can match only the four purchase rungs that explicitly
        # target an equipment category. Avoid rebuilding the full live supply
        # ladder for ordinary weapons, armour, jewellery, and other gear.
        if (getattr(item, "is_equipment", False)
                and not (item.is_lantern or item.is_torch
                         or item.is_digging_tool or item.is_ammo)):
            return False
        return bool(self._matching_live_purchase_rungs(snapshot, item))

    def _mandatory_purchase(
        self, snapshot: Snapshot, *, excluded_classes=frozenset()
    ) -> StoreItem | None:
        """Select an affordable ware that closes a departure requirement."""
        store = snapshot.store
        if store is None:
            return None
        if food_supply.below_trip(snapshot.player, snapshot.inventory):
            # Survival order: an ordinary eater short of one trip's food (food_supply.below_trip,
            # read from the board's food type and digestion) buys it before the quest carries
            # and the other departure supplies (MAINTAINABILITY.md rule 2).  n1-b life-420
            # (2026-11-28 08:31, Klackon Magic-Eater Lv1, 100 gold): Q34's throwing torches were
            # this order's first row; with 34 gold and no food the same row spends 33 on 11
            # torches and leaves nothing for a Ration (4 gold).
            food = _ration_food_ware(tuple(
                item for item in store.items
                if item.count > 0
                and ((item.tval, item.sval) not in excluded_classes
                     or self._identify_staff_swap_purchase(item))), snapshot.player.gold)
            if food is not None:
                return food
        strategy = self._carry_procurement_strategy(snapshot)
        if strategy is not None:
            carry = self._quest_carry_purchase(snapshot, strategy)
            if (carry is not None
                    and ((carry.tval, carry.sval) not in excluded_classes
                         or self._identify_staff_swap_purchase(carry))):
                return carry
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        if (
            snapshot.player.food_type == FOOD_TYPE_MANA
            and ledger["food"].count < ledger["food"].required_departure
        ):
            mana_food = self._mana_food_purchase(
                snapshot, excluded_classes=excluded_classes
            )
            if mana_food is not None:
                return mana_food
        predicates = (
            ("recall", lambda item: item.is_recall_scroll),
            (
                # The one food choice (food_supply.procurement_order); this row took the page's
                # first food, Jerky, before (n1-b life-427 2026-12-03 10616865).
                "food",
                lambda item: snapshot.player.food_type != FOOD_TYPE_MANA
                and food_supply.procurement_food(item, store.items),
            ),
            ("light", lambda item: item.is_lantern),
            ("oil", lambda item: item.is_oil),
            ("teleport", lambda item: item.is_teleport_scroll),
            (
                "cure",
                lambda item: item.tval == TVAL_POTION
                and item.sval == SV_POTION_CURE_CRITICAL,
            ),
        )
        for kind, matches in predicates:
            if kind == "light":
                if self._planned_depth() < 2 or self._owns_lantern(snapshot):
                    continue
            else:
                status = ledger[kind]
                if status.count >= status.required_departure:
                    continue
            candidate = next(
                (
                    item
                    for item in (food_supply.procurement_order(store.items)
                                 if kind == "food" else store.items)
                    if item.count > 0
                    and item.price <= snapshot.player.gold
                    and ((item.tval, item.sval) not in excluded_classes
                         or self._identify_staff_swap_purchase(item))
                    and matches(item)
                ),
                None,
            )
            if candidate is not None:
                return candidate
        return None

    def _next_purchase_unreserved(
        self, snapshot: Snapshot, *, commit_state: bool = False
    ) -> StoreItem | None:
        """Compatibility adapter retaining typed provenance to emission."""
        item = self._legacy_next_purchase_unreserved(
            snapshot, commit_state=commit_state
        )
        if item is None or snapshot.store is None:
            return item
        matches = self._matching_live_purchase_rungs(snapshot, item)
        if not matches:
            self._shop_selector_diagnostics["purchase_provenance"] = (
                "unmatched-fail-open"
            )
        return item

    def _purchase_selection_for_key(
        self, snapshot: Snapshot, key: str
    ) -> PurchaseSelection | None:
        """Derive provenance from this decision's item, never retained state."""
        store = snapshot.store
        if store is None or not key.startswith(BUY_KEY) or len(key) < 2:
            return None
        item = next((ware for ware in store.items if ware.letter == key[1]), None)
        if item is None:
            return None
        matches = self._matching_live_purchase_rungs(snapshot, item)
        if not matches:
            self._shop_selector_diagnostics["purchase_provenance"] = (
                "unmatched-fail-open"
            )
            return None
        return PurchaseSelection(
            matches[0], item, store.store_type, PurchaseContext(snapshot),
            self._purchase_quantity(snapshot, item),
        )

    def _departure_blocking_page_purchase(
        self, snapshot: Snapshot,
    ) -> PurchaseSelection | None:
        """Purely select the first legal required buy on this observed page."""
        with self._in_store_pure_scope():
            return self._departure_blocking_page_purchase_pure(snapshot)

    def _departure_blocking_page_operation(self, snapshot: Snapshot):
        """Pure page operation, including an Identify release preceding its buy."""
        with self._in_store_pure_scope():
            purchase = self._departure_blocking_page_purchase_pure(snapshot)
            if purchase is not None:
                return {"op": "buy", "purchase": purchase}
            store = snapshot.store
            if (store is None or store.store_type == STORE_HOME
                    or self._identify_staff_ready(snapshot)):
                return None
            release = self._identify_staff_release_plan(snapshot)
            if not release:
                return None
            from hengbot.policy_constants import STAFF_IDENTIFY_MAX_COUNT

            carried_staves = self._carried_identify_staves(snapshot)
            carried_count = sum(item.count for item in carried_staves)
            if carried_count > STAFF_IDENTIFY_MAX_COUNT:
                # The ordinary over-cap release reaches four first. A same-page
                # swap needs one more of the emptiest staff released so the
                # purchase can fill the fourth slot after the sale.
                needed = carried_count - STAFF_IDENTIFY_MAX_COUNT + 1
                reserve_slot = self._device_food_reserve_slot(snapshot)
                release = {}
                for item in sorted(
                    carried_staves,
                    key=lambda candidate: (
                        candidate.charges,
                        candidate.slot == reserve_slot,
                        candidate.slot,
                    ),
                ):
                    quantity = min(item.count, needed)
                    if quantity:
                        release[item.slot] = quantity
                        needed -= quantity
                    if needed == 0:
                        break
                # A page operation is one sale followed by one buy. It can
                # release a stack in one sale, but cannot combine distinct
                # inventory slots into that transaction.
                if needed or len(release) != 1:
                    return None
                slot, quantity = next(iter(release.items()))
                released = next(
                    (item for item in snapshot.inventory if item.slot == slot),
                    None,
                )
                if (released is None
                        or not self._store_accepts_sale(store.store_type, released)
                        or store.store_type in self._store_sale_refused):
                    return None
                probe = replace(snapshot, inventory=tuple(
                    replace(item, count=item.count - quantity)
                    if item.slot == slot else item
                    for item in snapshot.inventory
                    if item.slot != slot or item.count > quantity
                ))
                replacement = self._departure_blocking_page_purchase_pure(probe)
                if (replacement is None
                        or max(replacement.item.charges, replacement.item.pval)
                        <= max(released.charges, released.pval)
                        or not self._store_purchase_fits_pack(probe, replacement.item)):
                    return None
                return {"op": "release-sale", "item": released,
                        "quantity": quantity, "purchase": replacement}
            for slot, quantity in release.items():
                released = next((item for item in snapshot.inventory
                                 if item.slot == slot), None)
                if (released is None or quantity <= 0
                        or released.tval != TVAL_STAFF
                        or released.sval != SV_STAFF_IDENTIFY
                        or not self._store_accepts_sale(store.store_type, released)
                        or store.store_type in self._store_sale_refused):
                    continue
                probe = replace(snapshot, inventory=tuple(
                    replace(item, count=item.count - quantity)
                    if item.slot == slot else item
                    for item in snapshot.inventory
                    if item.slot != slot or item.count > quantity
                ))
                replacement = self._departure_blocking_page_purchase_pure(probe)
                if (replacement is None
                        or max(replacement.item.charges, replacement.item.pval)
                        <= max(released.charges, released.pval)
                        or not self._store_purchase_fits_pack(probe, replacement.item)):
                    continue
                return {"op": "release-sale", "item": released,
                        "quantity": quantity, "purchase": replacement}
            return None

    def _departure_blocking_page_purchase_pure(
        self, snapshot: Snapshot,
    ) -> PurchaseSelection | None:
        # Keep this out of _next_purchase: claim admission can census claims,
        # and that census itself asks _next_purchase about an observed page.
        store = snapshot.store
        if store is None or store.store_type == STORE_HOME:
            return None
        enforced = town_home_sequence_has_holder(self)
        deferral = self._town_errand_deferral(
            "shop-buy", "purchase", snapshot, enforced=True,
            arrival_board=town_home_hold_board(self) if enforced else None,
        )
        if deferral is not None and enforced and not deferral["token_would_admit"]:
            return None
        # The shared helper evaluates the town-need candidates once per call;
        # asking each registry spec separately recomputed them per lookup
        # (3.4 s for one Home-full relief decision, 2026-10-11).
        needs = tuple(
            need for need in self._departure_blocking_town_needs(snapshot)
            if need.store_type == store.store_type
        )
        if not needs:
            return None
        firsts = []
        for rung in self._purchase_rungs(PurchaseContext(snapshot)):
            rung_needs = [need for need in needs if need.category == rung.category]
            if not rung_needs:
                continue
            candidates = []
            for item in store.items:
                matches = rung.match(PurchaseContext(snapshot), item)
                if matches is None or self._purchase_churn_rejected(
                    store.store_type, item, snapshot
                ) or self._absorbed_power_refuses_purchase(snapshot, item):
                    continue
                quantity = self._purchase_quantity(snapshot, item)
                if quantity < 1 or quantity > item.count:
                    continue
                if item.price * quantity > snapshot.player.gold:
                    continue
                if not self._store_purchase_fits_pack(snapshot, item):
                    continue
                if (getattr(self, "_crossarea_fundraising_enforced", False)
                        and self._fundraising_mode in {"mine", "scavenge"}
                        and snapshot.player.gold - item.price * quantity
                        < self._fundraising_kit_reserve(snapshot)):
                    continue
                gate = self._evaluate_purchase_home_gate(snapshot, item)
                if gate is ProcurementHomeGate.BLOCKED:
                    continue
                if (gate is ProcurementHomeGate.HOME_FIRST
                        and ("home-first-purchase", store.store_type,
                             *self._item_signature(item))
                        not in self._town_visit_ledger.rearmed_work_signatures):
                    continue
                candidates.append((item, matches, quantity))
            if rung.rung_id.endswith("identify-staff") and candidates:
                candidates.sort(
                    key=lambda entry: -max(entry[0].charges, entry[0].pval)
                )
            if candidates:
                item, match, quantity = candidates[0]
                firsts.append((PurchaseSelection(
                    match, item, store.store_type, PurchaseContext(snapshot), quantity
                ), item.price * quantity, rung.tier))
        # Owner Q8: short of the gold for every rung's first buy, the highest tier first.
        return short_money_choice(firsts, snapshot.player.gold)

    def _absorbed_power_refuses_purchase(self, snapshot: Snapshot, item) -> bool:
        """Class 16: no purchase path, nor the ordinary order, takes this shelf row.

        The pure departure-blocking preflight predicts what ``_shop`` buys on
        this page, so it refuses every row the ordinary order refuses
        (me_capability.REPLACES uses PURCHASE, ORDER and CANDIDATE).  With only
        PURCHASE it required a second Identify staff that the staff sequence
        alone buys (「2本目は買わない」), and the entry ended on
        shop-required-operation-uncomposable (n1-c life-106, 2026-11-02).
        """
        return any(
            me_capability.replaced_by_absorbed(self, snapshot, item, use)
            for use in (me_capability.PURCHASE, me_capability.ORDER,
                        me_capability.CANDIDATE)
        )

    def _fundraising_survival_purchase(
        self, snapshot: Snapshot, items, excluded_classes
    ) -> StoreItem | None:
        """A mining set's survival shortfall after its kit (fundraising_survival)."""
        def within(kind, item):
            return fundraising_survival.affordable(self, snapshot, kind, item)

        if not self._teleport_ready(snapshot):
            teleport = next((item for item in items if item.is_teleport_scroll
                             and within("teleport", item)), None)
            if teleport is not None:
                return teleport
        if not self._cure_critical_ready(snapshot):
            cure = next((item for item in items
                         if item.tval == TVAL_POTION
                         and item.sval == SV_POTION_CURE_CRITICAL
                         and within("cure", item)), None)
            if cure is not None:
                return cure
        if self._food_ready(snapshot):
            return None
        if snapshot.player.food_type == FOOD_TYPE_MANA:
            return self._mana_food_purchase(
                snapshot, excluded_classes=excluded_classes,
                budget_admits=lambda item: within("food", item))
        if snapshot.player.food_type == FOOD_TYPE_RATION:
            return next((item for item in food_supply.procurement_order(items)
                         if within("food", item)), None)
        return None

    def _legacy_next_purchase_unreserved(
        self, snapshot: Snapshot, *, excluded_classes=frozenset(),
        commit_state: bool = True,
    ) -> StoreItem | None:
        """The next thing to buy from the current store, or None when done."""
        store = snapshot.store
        if store is None:
            return None
        # Keep the observed Store intact for charge comparisons, Home/pack
        # gates, and shelf evidence.  Only candidate enumeration uses this view.
        excluded_classes = set(excluded_classes)
        # A sell-then-rebuy, or a kind the ordinary order never picks
        # (me_capability.REPLACES, use ORDER).
        excluded_classes.update(
            (item.tval, item.sval)
            for item in store.items
            if self._purchase_churn_rejected(store.store_type, item, snapshot)
            or me_capability.replaced_by_absorbed(self, snapshot, item, me_capability.ORDER)
        )
        items = tuple(
            item for item in store.items
            if ((item.tval, item.sval) not in excluded_classes
                or self._identify_staff_swap_purchase(item))
            # Class 16: what an absorbed power replaces, or the staff
            # sequence alone buys (me_capability.REPLACES).
            and not me_capability.replaced_by_absorbed(
                self, snapshot, item, me_capability.CANDIDATE)
        )
        if (getattr(self, "_crossarea_fundraising_enforced", False)
                and self._fundraising_mode in {"mine", "scavenge"}
                and snapshot.player.food_type == FOOD_TYPE_MANA
                and self._find_edible(snapshot) is None
                and store.store_type == STORE_MAGIC):
            if any(is_mana_food_ware(self, snapshot, ware)
                   and ware.price <= snapshot.player.gold
                   for ware in store.items):
                self._fundraising_affordable_food_seen = True
            if self._home_available_for_probe(snapshot):
                if not self._home_knowledge_current:
                    return None
                home_food = self._home_mana_food_candidate()
                if home_food is not None and home_take_admission.admit(self, snapshot, home_food, 1):
                    if commit_state:
                        self._home_pending_item = self._item_signature(home_food)
                        self._home_pending_quantity = 1
                    return None
            return self._mana_food_purchase(snapshot, excluded_classes=excluded_classes)
        gold = snapshot.player.gold
        if self._identification_need is None:
            curse_scroll = self._required_remove_curse_purchase(snapshot)
            if (curse_scroll is not None
                    and ((curse_scroll.tval, curse_scroll.sval) not in excluded_classes
                         or self._identify_staff_swap_purchase(curse_scroll))):
                return curse_scroll
        if snapshot.player.class_id < 0:
            if not self._owns_lantern(snapshot):
                lantern = next(
                    (it for it in items if it.is_lantern and it.price <= gold),
                    None,
                )
                if lantern is not None:
                    return lantern
            if self._oil_below_departure_target(snapshot):
                oil = next(
                    (it for it in items if it.is_oil and it.price <= gold),
                    None,
                )
                if oil is not None:
                    return oil
            if (
                snapshot.player.food_type == FOOD_TYPE_RATION
                and self._needs_food_restock(snapshot)
            ):
                food = _ration_food_ware(items, gold)
                if food is not None:
                    return food
            return None
        ability_row = ability_gear.purchase(self, snapshot)
        if (ability_row is not None
                and (ability_row.tval, ability_row.sval) not in excluded_classes):
            return ability_row
        if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
            if (
                not self._has_withdrawable_digging_tool(snapshot)
                or self._digger_buy_fallback_available(snapshot)
            ):
                digger = next(
                    (it for it in items
                     if it.is_digging_tool and self._shelf_row_composable(snapshot, it)),
                    None,
                )
                if digger is not None:
                    return digger
            if self._count_treasure_detection_scrolls(snapshot) < 1:
                detection = next(
                    (
                        it
                        for it in items
                        if it.is_treasure_detection_scroll and it.price <= gold
                    ),
                    None,
                )
                if detection is not None:
                    return detection
            # The food the set leaves on (any edible one for a Yeek Cave run)
            # is part of the kit; the rest of the ledger's food is survival
            # shortfall, bought after the recall, teleport and Cure below.
            if not self._departure_food_ready(snapshot):
                food = None
                if snapshot.player.food_type == FOOD_TYPE_MANA:
                    food = self._mana_food_purchase(snapshot, excluded_classes=excluded_classes)
                elif snapshot.player.food_type == FOOD_TYPE_RATION:
                    food = _ration_food_ware(items, gold)
                if food is not None:
                    return food
            scrolls_needed = self._mining_detection_stock_target(snapshot)
            if self._count_treasure_detection_scrolls(snapshot) < scrolls_needed:
                detection_scroll = next(
                    (
                        it
                        for it in items
                        if it.is_treasure_detection_scroll and it.price <= gold
                    ),
                    None,
                )
                if detection_scroll is not None:
                    return detection_scroll
            if (
                not self._has_withdrawable_digging_tool(snapshot)
                or self._digger_buy_fallback_available(snapshot)
            ):
                digger = next(
                    (it for it in items
                     if it.is_digging_tool and self._shelf_row_composable(snapshot, it)),
                    None,
                )
                if digger is not None:
                    return digger
            if not self._fundraising_light_ready(snapshot):
                lantern = next(
                    (it for it in items if it.is_lantern and it.price <= gold),
                    None,
                )
                if lantern is not None:
                    return lantern
            if self._oil_below_departure_target(snapshot):
                oil = next(
                    (it for it in items if it.is_oil and it.price <= gold),
                    None,
                )
                if oil is not None:
                    return oil
            if (
                self._planned_depth() <= TORCH_THROW_MAX_DEPTH
                and self._matching_ammo(snapshot) is None
                and self._count_throwing_torches(snapshot) < torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)
            ):
                # Shallow mining trips carry throwing torches (user directive);
                # this ranks BELOW the whole kit so it can never starve it.
                torch = next(
                    (
                        it
                        for it in items
                        if it.tval == TVAL_LITE
                        and it.sval == SV_LITE_TORCH
                        and it.price <= gold
                    ),
                    None,
                )
                if torch is not None:
                    return torch
            if (
                self._withdrawable_digging_tool_count(snapshot) < 2
                or self._digger_buy_fallback_available(snapshot)
            ):
                digger = next(
                    (
                        item
                        for item in items
                        if item.is_digging_tool and self._shelf_row_composable(snapshot, item)
                    ),
                    None,
                )
                if digger is not None:
                    return digger
            if (
                self._identification_need == "normal"
                and self._fundraising_supplies_ready(snapshot)
                and self._fundraising_light_ready(snapshot)
                and not self._oil_below_departure_target(snapshot)
                and self._carried_identification_source(
                    snapshot,
                    full=False
                ) is None
            ):
                scroll = next(
                    (
                        it for it in items
                        if it.tval == TVAL_SCROLL
                        and it.sval == SV_SCROLL_IDENTIFY
                        and it.price <= gold
                    ),
                    None,
                )
                if scroll is not None:
                    return scroll
            if (
                self._fundraising_identify_staff_only_block(snapshot)
                or getattr(self, "_identify_staff_mining_plan", False)
            ):
                if (
                    not self._identify_staff_ready(snapshot)
                    and self._identify_staff_purchase_room(snapshot)
                ):
                    identify = max(
                        (
                            item for item in items
                            if item.tval == TVAL_STAFF
                            and item.sval == SV_STAFF_IDENTIFY
                            and item.price <= gold
                            and max(item.charges, item.pval) > 0
                            and self._identify_staff_acquisition_worthwhile(
                                snapshot, max(item.charges, item.pval)
                            )
                        ),
                        key=lambda item: max(item.charges, item.pval),
                        default=None,
                    )
                    if identify is not None:
                        return identify
            if self._recall_departure_shortage(snapshot):
                recall = next(
                    (item for item in items
                     if item.is_recall_scroll and item.price <= gold),
                    None,
                )
                if recall is not None:
                    return recall
            survival = self._fundraising_survival_purchase(snapshot, items, excluded_classes)
            if survival is not None:
                return survival
            # Below the whole kit and the recall, so it never starves them:
            # a drained stat is restored here too (#47 n1-c life-096: STR
            # 18/31 drained to 6 left on the Alchemist's shelf in every
            # fundraising visit, and the optimizer dual wielded at the floor).
            return self._admitted_restore_potion_purchase(snapshot, excluded_classes)

        mandatory = (
            self._mandatory_purchase(snapshot, excluded_classes=excluded_classes)
            if excluded_classes else self._mandatory_purchase(snapshot)
        )
        if (mandatory is not None
                and ((mandatory.tval, mandatory.sval) not in excluded_classes
                     or self._identify_staff_swap_purchase(mandatory))):
            return mandatory

        if self._identification_need is not None or self._full_identification_purchase_wanted():
            full = self._identification_need == "full" or (
                self._identification_need is None
                and self._full_identification_purchase_wanted()
            )
            if (home_identify_backlog.purchase_wanted(self, snapshot) if full
                    else self._carried_identification_source(snapshot, full=False) is None):
                # No identify source in hand yet: buy one here if this store sells
                # it. If it does not, fall through rather than abandoning the trip.
                wanted_sval = SV_SCROLL_STAR_IDENTIFY if full else SV_SCROLL_IDENTIFY
                scroll = next(
                    (
                        it
                        for it in items
                        if it.tval == TVAL_SCROLL
                        and it.sval == wanted_sval
                        and it.price <= gold
                    ),
                    None,
                )
                if scroll is not None:
                    return scroll
            # We either already hold an identify source or this store does not
            # stock the scroll. Do NOT return here: fall through to the departure
            # supplies below so a single visit still buys the recall/teleport/cure
            # items the store sells. Returning early marked the Alchemist
            # 'attempted' after an identify errand, so the bot never bought the
            # teleport scrolls it also sells and stranded itself wandering town.

        curse_scroll = self._required_remove_curse_purchase(snapshot)
        if (curse_scroll is not None
                and ((curse_scroll.tval, curse_scroll.sval) not in excluded_classes
                     or self._identify_staff_swap_purchase(curse_scroll))):
            return curse_scroll
        restore = self._admitted_restore_potion_purchase(snapshot, excluded_classes)
        if restore is not None:
            return restore
        restore_life = self._restore_life_levels_purchase(snapshot)
        if (restore_life is not None
                and ((restore_life.tval, restore_life.sval) not in excluded_classes
                     or self._identify_staff_swap_purchase(restore_life))):
            return restore_life
        strategy = self._carry_procurement_strategy(snapshot)
        if strategy is not None:
            force = strategy.required_force
            carry = self._quest_carry_purchase(snapshot, strategy)
            if (carry is not None
                    and ((carry.tval, carry.sval) not in excluded_classes
                         or self._identify_staff_swap_purchase(carry))):
                return carry
            if self._exact_potion_count(snapshot, SV_POTION_SPEED) < me_capability.force_count(
                    self, snapshot, force, "speed_potions"):
                speed = next((it for it in items if it.tval == TVAL_POTION
                              and it.sval == SV_POTION_SPEED and it.price <= gold), None)
                if speed is not None:
                    return speed
            healing = self._strategy_heal_potion_count(snapshot, force)
            if healing < int(force.get("heal_potions", 0)):
                heal = next((it for it in items if is_heal_potion_for(it, force)
                             and it.price <= gold), None)
                if heal is not None:
                    return heal
        if not self._recall_ready(snapshot):
            item = next(
                (it for it in items if it.is_recall_scroll and it.price <= gold),
                None,
            )
            if item is not None:
                return item
        if (
            snapshot.player.food_type == FOOD_TYPE_MANA
            and not self._food_ready(snapshot)
        ):
            device = self._mana_food_purchase(snapshot, excluded_classes=excluded_classes)
            if device is not None:
                return device
        if (
            snapshot.player.food_type == FOOD_TYPE_RATION
            and self._needs_food_restock(snapshot)
        ):
            food = _ration_food_ware(items, gold)
            if food is not None:
                return food
        if not self._owns_lantern(snapshot):
            lantern = next(
                (it for it in items if it.is_lantern and it.price <= gold),
                None,
            )
            if lantern is not None:
                return lantern
        if self._oil_below_departure_target(snapshot):
            oil = next(
                (it for it in items if it.is_oil and it.price <= gold),
                None,
            )
            if oil is not None:
                return oil
        if (
            self._planned_depth() <= TORCH_THROW_MAX_DEPTH
            and self._matching_ammo(snapshot) is None
            and self._count_throwing_torches(snapshot) < torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)
        ):
            torch = next(
                (
                    it
                    for it in items
                    if it.tval == TVAL_LITE
                    and it.sval == SV_LITE_TORCH
                    and it.price <= gold
                ),
                None,
            )
            if torch is not None:
                return torch
        if not self._teleport_ready(snapshot):
            teleport = next(
                (it for it in items if it.is_teleport_scroll and it.price <= gold),
                None,
            )
            if teleport is not None:
                return teleport
        if not self._cure_critical_ready(snapshot):
            cure = next(
                (
                    it
                    for it in items
                    if it.tval == TVAL_POTION
                    and it.sval == SV_POTION_CURE_CRITICAL
                    and it.price <= gold
                ),
                None,
            )
            if cure is not None:
                return cure
        launcher = self._equipped_launcher(snapshot)
        if (
            launcher is not None
            and self._count_matching_ammo(snapshot) < self._ammo_procurement_target(snapshot)
        ):
            ammo = next(
                (
                    it
                    for it in items
                    if it.tval == launcher.ammo_tval
                    and is_plain_store_ammo(it)
                    and self._ammo_purchase_preserves_plan(snapshot, it)
                    and it.price <= gold
                ),
                None,
            )
            if ammo is not None:
                return ammo
        if (
            not self._identify_staff_ready(snapshot)
            and self._identify_staff_purchase_room(snapshot)
        ):
            # User 2026-10-03: at most four staves, so each staff bought is
            # the fullest affordable one (the first such shelf entry on ties).
            identify = max(
                (
                    it
                    for it in items
                    if it.tval == TVAL_STAFF
                    and it.sval == SV_STAFF_IDENTIFY
                    and it.price <= gold
                    and max(it.charges, it.pval) > 0
                    and self._identify_staff_acquisition_worthwhile(
                        snapshot, max(it.charges, it.pval)
                    )
                ),
                key=lambda it: max(it.charges, it.pval),
                default=None,
            )
            if identify is not None:
                return identify
        destruction = self._destruction_purchase(snapshot)
        if (destruction is not None
                and ((destruction.tval, destruction.sval) not in excluded_classes
                     or self._identify_staff_swap_purchase(destruction))):
            return destruction
        # Owner 2026-11-26 「盗賊は魔法を使える」 (rung realm-book:buy): a caster's missing cast
        # book, from the gold above the full departure resupply (realm_spell_book.purchase_units).
        book = next((it for it in items if realm_spell_book.purchase_units(self, snapshot, it) > 0
                     and (it.tval, it.sval) not in excluded_classes), None)
        if book is not None:
            return book
        # Supervisor 2026-12-14 (rung tail:detect-traps): the Scrolls of Detect Traps the
        # destination's landing lacks, from the gold above the full departure resupply.
        detect_traps = next((it for it in items
                             if (it.tval, it.sval) not in excluded_classes
                             and trap_detection_scrolls.scroll_purchase_units(self, snapshot, it) > 0),
                            None)
        if detect_traps is not None:
            return detect_traps
        # Owner 2026-11-11 「持ち歩く数は仮に15服」 (rung tail:heroism): below every departure
        # supply, the ammo, the Identify staff and the *Destruction* gate, from the gold above
        # the full departure resupply only (_heroism_purchase_units).
        heroism = next((it for it in items if heroism_potion.is_heroism(it)
                        and (it.tval, it.sval) not in excluded_classes
                        and self._heroism_purchase_units(snapshot, it) > 0), None)
        if heroism is not None:
            return heroism
        # Owner 2026-11-20 「テレポートの巻物を大量に持つ」 (rung tail:angband-finale): the finale's
        # 40 above the ledger's own Teleportation, like the Heroism (never the Black Market's).
        # Only the quantity of a ledger buy counted them: with the ledger's count met, every
        # Alchemist was left with 99 on its shelf (n1-c life-217 2026-11-21 03:49-03:50, 23 of 40).
        finale = self._angband_finale_shelf_purchase(snapshot, items, excluded_classes)
        if finale is not None:
            return finale
        black_market_optional = self._black_market_optional_purchase(snapshot)
        if (black_market_optional is not None
                and ((black_market_optional.tval, black_market_optional.sval)
                     not in excluded_classes
                     or self._identify_staff_swap_purchase(black_market_optional))):
            return black_market_optional
        # Class 16's device policy table (rung me-device:policy).
        table_device = next((it for it in items if (it.tval, it.sval) not in excluded_classes
                             and me_device_policy.purchase_wanted(self, snapshot, it)), None)
        if table_device is not None:
            return table_device
        if (
            self._required_remove_curse_kind(snapshot) == "remove-curse"
            and self._usable_remove_curse_scroll(snapshot) is None
            and self._home_remove_curse_scroll(snapshot) is None
        ):
            remove_curse = next(
                (
                    it
                    for it in items
                    if it.tval == TVAL_SCROLL
                    and it.sval in {SV_SCROLL_REMOVE_CURSE, SV_SCROLL_STAR_REMOVE_CURSE}
                    and it.price <= gold
                ),
                None,
            )
            if remove_curse is not None:
                return remove_curse
        star_remove_curse = self._affordable_star_remove_curse(snapshot)
        if (star_remove_curse is not None
                and ((star_remove_curse.tval, star_remove_curse.sval)
                     not in excluded_classes
                     or self._identify_staff_swap_purchase(star_remove_curse))):
            return star_remove_curse
        launcher_enchant = self._launcher_enchant_purchase(snapshot)
        if (launcher_enchant is not None
                and ((launcher_enchant.tval, launcher_enchant.sval)
                     not in excluded_classes
                     or self._identify_staff_swap_purchase(launcher_enchant))):
            return launcher_enchant
        return None

    def _identify_staff_purchase_room_count(self, snapshot: Snapshot) -> int:
        """Staves that may still be bought under STAFF_IDENTIFY_MAX_COUNT."""
        from hengbot.policy_constants import STAFF_IDENTIFY_MAX_COUNT

        carried = sum(item.count for item in self._carried_identify_staves(snapshot))
        return max(0, STAFF_IDENTIFY_MAX_COUNT - carried)

    def _identify_staff_purchase_room(self, snapshot: Snapshot) -> bool:
        """Permit buying Identify staffs only below the four-staff cap.

        At the cap the emptiest staff is released first (see
        ``_identify_staff_release_plan``); the purchase follows the release.
        """
        return self._identify_staff_purchase_room_count(snapshot) > 0

    def _purchase_quantity(self, snapshot: Snapshot, item: StoreItem) -> int:
        """Buy this ware's complete shortage in one transaction."""
        if self._opening_q1_shopping(snapshot):
            _, store, ware, quantity, _ = self._opening_q1_plan(snapshot)
            if ware is not None and snapshot.store is not None and store == snapshot.store.store_type and ware == item:
                return quantity
            return 0
        if zul_trip.shopping(self, snapshot):
            return int(zul_trip.purchase(self, snapshot) == item)
        if me_staff_sequence.shopping(self, snapshot):
            return int(me_staff_sequence.purchase(self, snapshot) == item)
        ledger = self._supply_ledger(snapshot, self._planned_depth())
        strategy = (
            self._carry_procurement_strategy(snapshot)
            or self._quest_strategy_for_errand_or_floor(snapshot)
        )
        quest_needed = 0
        damage_ammo = strategy is not None and item == self._quest_damage_ammo_ware(
            snapshot, strategy.required_force, snapshot.store
        )
        if strategy is not None:
            target = self._quest_carry_target_for_item(
                snapshot, item, strategy.required_force
            )
            if target is not None:
                _, current, required = target
                quest_needed = required - current
        if item.is_recall_scroll:
            needed = ledger["recall"].required_departure - ledger["recall"].count
        elif item.tval == TVAL_FOOD:
            needed = ledger["food"].required_departure - ledger["food"].count
            if food_supply.food_value(item) > 0:
                # The ledger counts Rations' worth (food_supply); a ware of
                # another nutrition buys the same food in its own count.
                needed = food_supply.items_for_rations(item, needed)
        elif (
            snapshot.player.food_type == FOOD_TYPE_MANA
            and item.tval in {TVAL_WAND, TVAL_STAFF}
        ):
            charge_needed = max(0, ledger["food"].required_departure - ledger["food"].count)
            device_needed = max(
                0, self._mana_food_device_target(snapshot)
                - self._count_mana_food_devices(snapshot)
            )
            per_device = max(1, item.pval)
            needed = max(
                device_needed, (charge_needed + per_device - 1) // per_device
            )
            from hengbot.magic_eater_devices import (
                PLAYER_CLASS_MAGIC_EATER, is_staple_food, staple_substitute_state,
                wonder_purchase_room,
            )
            if (snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
                    and is_staple_food(item)):
                needed = min(needed, wonder_purchase_room(self, snapshot))
            elif staple_substitute_state(self, snapshot):
                # The substitute is bought one funded unit at a time (staple_substitute_purchase).
                needed = min(needed, 1)
        elif item.is_oil:
            needed = ledger["oil"].required_departure - ledger["oil"].count
        elif item.is_teleport_scroll:
            needed = ledger["teleport"].required_departure - ledger["teleport"].count
            # Owner 2026-11-20: the finale's 40, from the gold above the full resupply.
            needed = max(needed, self._angband_finale_purchase_units(snapshot, item))
        elif item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
            needed = ledger["cure"].required_departure - ledger["cure"].count
        elif item.is_treasure_detection_scroll:
            target = self._mining_detection_stock_target(snapshot)
            needed = target - self._count_treasure_detection_scrolls(snapshot)
        elif damage_ammo:
            # The bought stack becomes the plan's power stack, reserved
            # before the plain stack: buy the whole carry target of it.
            needed = self._ammo_procurement_target(snapshot, item)
        elif item.is_ammo:
            needed = self._ammo_procurement_target(snapshot, item) - self._count_matching_ammo(snapshot)
        elif item.tval == TVAL_LITE and item.sval == SV_LITE_TORCH:
            target = torch_release.throwing_torch_target(self, snapshot, TORCH_THROW_TARGET)
            if strategy is not None:
                target = max(target, int(
                    strategy.required_force.get("throwing_items", {}).get("lit_torch", 0)
                ))
            needed = target - self._count_throwing_torches(snapshot)
        elif item.tval == TVAL_SCROLL and item.sval in {
            SV_SCROLL_IDENTIFY,
            SV_SCROLL_STAR_IDENTIFY,
        }:
            # Cover every outstanding item of this tier in one purchase (capped,
            # so one unusually large Home batch cannot empty the wallet).
            full = item.sval == SV_SCROLL_STAR_IDENTIFY
            needed = min(
                IDENTIFY_PURCHASE_MAX,
                self._outstanding_identification_count(snapshot, full=full),
            )
        elif angband_finale.is_recharging(item):
            # Owner 2026-11-26 「魔力充填の巻物を10巻持っていき」 (rung tail:angband-finale-recharging).
            needed = self._angband_finale_purchase_units(snapshot, item)
        elif self._is_destruction_item(item):
            # Uses, not stacks: one staff supplies its charges (user 2026-09-23,
            # the Identify-staff counting rule); a ware that adds no means by the
            # depth condition's definition (a scroll, an unreliable staff) supplies
            # none (owner 2026-11-16 「深さの条件の定義に揃える」).
            missing = (self._missing_destruction_uses(snapshot)
                       if self._supplies_destruction(snapshot, item) else 0)
            per_unit = max(1, item.pval) if item.tval == TVAL_STAFF else 1
            needed = (missing + per_unit - 1) // per_unit
            if (self._is_destruction_staff(item) and snapshot.store is not None
                    and snapshot.store.store_type == STORE_BLACK
                    and item.price > 0
                    and bm_destruction_fund.staff_wanted(self, snapshot)):
                # Owner 2026-11-07 「何本でも買う」: the whole stack the optional
                # reserve (owner 2026-10-08) leaves room for.
                reserve = self._full_departure_resupply_reserve(snapshot)
                optional_units = (0 if reserve is None
                                  else max(0, (snapshot.player.gold - reserve) // item.price))
                needed = max(needed, min(item.count, optional_units))
        elif item.tval == TVAL_POTION and item.sval in {
            SV_POTION_SPEED,
            SV_POTION_HEALING,
            SV_POTION_RESISTANCE,
        }:
            # An optional shelf is one bounded opportunity.  Empty the selected
            # stack now so spending cannot reset visit retirement and turn one
            # shelf into repeated cross-town one-bottle visits -- up to the
            # optional stock's allowance (supervisor 2026-12-02, optional_stock).
            allowance = optional_stock.purchase_allowance(self, snapshot, item)
            needed = item.count if allowance is None else min(item.count, allowance)
        elif heroism_potion.is_heroism(item):
            needed = self._heroism_shortage(snapshot)
        elif trap_detection_scrolls.is_scroll_ware(item):
            needed = trap_detection_scrolls.scroll_purchase_units(self, snapshot, item)
        elif casting_stat_drain.reserve_purchase(
                snapshot, snapshot.store.store_type if snapshot.store is not None else None, item):
            needed = casting_stat_drain.reserve_shortage(snapshot, item)
        elif angband_finale.black_market_wanted(self, snapshot, item):
            needed = (angband_finale.shortage(self, snapshot, (item.tval, item.sval))
                      if (item.tval, item.sval) in angband_finale.black_market_kinds(snapshot)
                      else 1)
        else:
            needed = 1
        # A melee-finale candidate's Black Market supply (supervisor 2026-12-05, melee_finale
        # ``black_market_units``): its shortage, under the optional reserve cap below.
        needed = max(needed, quest_needed,
                     angband_finale.black_market_units(self, snapshot, item))
        launcher = self._equipped_launcher(snapshot)
        if (item.is_ammo and launcher is not None and item.tval == launcher.ammo_tval
                and not damage_ammo):
            needed = min(needed, self._ammo_procurement_target(snapshot, item)
                         - self._count_matching_ammo(snapshot))
            if needed <= 0:
                return 0
        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
            # User 2026-10-03: a purchase never carries more than four staves.
            needed = min(needed, self._identify_staff_purchase_room_count(snapshot))
        affordable = snapshot.player.gold // item.price if item.price > 0 else item.count
        quantity = max(1, min(item.count, affordable, max(1, needed)))
        if heroism_potion.is_heroism(item) and quest_needed <= 0:
            quantity = min(quantity, self._heroism_purchase_units(snapshot, item))
        if trap_detection_scrolls.is_scroll_ware(item) and quest_needed <= 0:
            # Never past the gold above the full departure resupply (trap_detection_scrolls).
            quantity = min(quantity, trap_detection_scrolls.scroll_purchase_units(self, snapshot, item))
        reserve_cap = self._black_market_optional_reserve_cap(snapshot, item)
        if reserve_cap is not None:
            # User 2026-10-08: preserve the complete departure resupply cost,
            # even when carried supplies already meet their targets. The
            # one-unit check in _black_market_optional_purchase does not bound
            # a multi-unit stack.
            quantity = min(quantity, reserve_cap)
        fare = self._outpost_return_fare(snapshot)
        if fare and item.price > 0:
            quantity = min(quantity, max(0, (snapshot.player.gold - fare) // item.price))
        if fare and item.tval == TVAL_WAND and quantity < item.count:
            return 0  # split charges have no exact exported purchase price
        # A load the forced give-way departs with buys the part of the stack its slowdown step
        # admits (overweight_departure ``forced_step_units``).
        return overweight_departure.forced_step_units(self, snapshot, item, quantity)

    def _heroism_errand_wanted(self, snapshot: Snapshot) -> bool:
        """The Temple errand for the Heroism stock (owner 2026-11-11): short of the carry, and
        the gold above the full departure resupply buys one at the remembered Temple price (the
        base cost before the shelf was seen)."""
        if self._heroism_shortage(snapshot) <= 0:
            return False
        reserve = self._full_departure_resupply_reserve(snapshot)
        if reserve is None:
            return False
        page = getattr(self, "_town_supplier_stock", {}).get(STORE_TEMPLE)
        prices = [item.price for item in page.items
                  if heroism_potion.is_heroism(item) and item.price > 0] if page is not None else []
        price = min(prices) if prices else (self._baseitem_costs.get(heroism_potion.POTION)
                                               or heroism_potion.BASE_COST)
        return price > 0 and snapshot.player.gold - reserve >= price

    def _angband_finale_purchase_units(self, snapshot: Snapshot, item: StoreItem) -> int:
        """Teleportation scrolls this shelf sells toward the finale's 40 (angband_finale), or
        Scrolls of Recharging toward the ten of a race that eats device charges (owner
        2026-11-26): the shortage, bounded by the gold above the full departure resupply (owner
        2026-10-08), so no departure supply is short for it; 0 when the reserve's price is
        unknown."""
        kind = (angband_finale.RECHARGING if angband_finale.is_recharging(item)
                else angband_finale.TELEPORT)
        shortage = angband_finale.shortage(self, snapshot, kind)
        if shortage <= 0 or item.price <= 0:
            return 0
        reserve = self._full_departure_resupply_reserve(snapshot)
        if reserve is None:
            return 0
        return min(shortage, item.count, max(0, (snapshot.player.gold - reserve) // item.price))

    def _settled_plan_stops(self, snapshot: Snapshot, needs) -> set[int]:
        """The stores of ``needs`` settled for this visit: no stops of the town plan.  No route
        walks into one (``_shopping_approach_step``), and the plan answers with its first stop, so
        it held every stop behind it.  n1-a life-550 2026-12-29 12:51:17: the settled Home came
        first, the Alchemist with the finale's last Teleportation scroll second, and the town
        stopped on town:blocked:finale-supplies-short with 30,994 gold."""
        return {store for store in {need.store_type for need in needs}
                if self._store_settled_for_visit(store, snapshot)}

    def _angband_finale_shelf_purchase(self, snapshot: Snapshot, items,
                                       excluded_classes=frozenset()) -> StoreItem | None:
        """The open shelf's first ware of the finale's town supplies this gold buys
        (``_angband_finale_purchase_units``); never the Black Market's."""
        if snapshot.store is None or snapshot.store.store_type == STORE_BLACK:
            return None
        return next((it for it in items
                     if (it.is_teleport_scroll or angband_finale.is_recharging(it))
                     and (it.tval, it.sval) not in excluded_classes
                     and self._angband_finale_purchase_units(snapshot, it) > 0), None)

    def _angband_finale_errand_store(self, snapshot: Snapshot) -> int | None:
        """The store visited for the finale's Teleportation scrolls (the Alchemist, then the
        General Store: store/articles-on-sale.cpp), when short and the gold above the full
        departure resupply buys one at the base price; else None.  Short of the Scrolls of
        Recharging alone (owner 2026-11-26, a race that eats device charges), the Alchemist (the
        only store of its regular stock)."""
        if angband_finale.shortage(self, snapshot, angband_finale.TELEPORT) <= 0:
            return self._angband_finale_recharging_store(snapshot)
        reserve = self._full_departure_resupply_reserve(snapshot)
        price = self._baseitem_costs.get(angband_finale.TELEPORT) or 40
        if reserve is None or snapshot.player.gold - reserve < price:
            return None
        # A shelf seen without them since the last restock is tried too (_shelf_stop_tried, the
        # need registry's own skip): waiting on that Alchemist kept the General Store unrouted.
        return next((store for store in (STORE_ALCHEMIST, STORE_GENERAL)
                     if not self._shelf_stop_tried(snapshot, store, angband_finale.CATEGORY)), None)

    def _angband_finale_recharging_store(self, snapshot: Snapshot) -> int | None:
        """The Alchemist for the Scrolls of Recharging (owner 2026-11-26 「魔力充填の巻物を10巻
        持っていき」), short of them and the gold above the full departure resupply buying one at
        the base price, once a visit (its shelf tried: ``_shelf_stop_tried``); else None."""
        if angband_finale.shortage(self, snapshot, angband_finale.RECHARGING) <= 0:
            return None
        reserve = self._full_departure_resupply_reserve(snapshot)
        price = (self._baseitem_costs.get(angband_finale.RECHARGING)
                 or angband_finale.RECHARGING_BASE_COST)
        if reserve is None or snapshot.player.gold - reserve < price:
            return None
        if self._shelf_stop_tried(snapshot, STORE_ALCHEMIST, angband_finale.CATEGORY):
            return None
        return STORE_ALCHEMIST

    def _heroism_shortage(self, snapshot: Snapshot) -> int:
        """The Potions of Heroism the Temple's purchases still owe: the carry's (owner 2026-11-11,
        heroism_potion ``carry_shortage``), or a melee-finale candidate's owned count (pack and
        Home) short of the table's (angband_finale ``shortage``, supervisor 2026-12-05 stage S3),
        the larger.  The pack keeps the carry; the rest waits at Home, unsold (item_fate
        ``supply_kept``)."""
        return max(heroism_potion.carry_shortage(snapshot),
                   angband_finale.shortage(self, snapshot, heroism_potion.POTION))

    def _heroism_purchase_units(self, snapshot: Snapshot, item: StoreItem) -> int:
        """Potions of Heroism this shelf sells toward the carry (owner 2026-11-11).

        The shortage, bounded by the gold above the full departure resupply (owner
        2026-10-08 「必需品1回分の補充代を残す」, the optional purchases' reserve), so the
        recall, teleport, healing and food stock is never short for it.  The Black Market is
        no supplier (its prices are a multiple of the Temple's).  0 when the reserve's price is
        unknown."""
        store = snapshot.store
        if store is not None and store.store_type == STORE_BLACK:
            return 0
        shortage = self._heroism_shortage(snapshot)
        if shortage <= 0 or item.price <= 0:
            return 0
        reserve = self._full_departure_resupply_reserve(snapshot)
        if reserve is None:
            return 0
        return min(shortage, item.count, max(0, (snapshot.player.gold - reserve) // item.price))

    def _black_market_optional_reserve_cap(
        self, snapshot: Snapshot, item: StoreItem
    ) -> int | None:
        """Units of an optional Black Market buy that keep the required reserve.

        ``None`` when this purchase is not the optional Black Market pick (no
        cap: required purchases are unchanged).  Otherwise the largest ``n``
        with ``gold - n * price >= reserve`` (0 when the reserve is unknown).
        """
        store = snapshot.store
        if store is None or store.store_type != STORE_BLACK:
            return None
        matches = self._matching_live_purchase_rungs(snapshot, item)
        if not matches or not matches[0].rung_id.startswith("black-market:"):
            return None
        if item.price <= 0:
            return None
        reserve = self._full_departure_resupply_reserve(snapshot)
        if reserve is None:
            return 0
        return max(0, (snapshot.player.gold - reserve) // item.price)

    def _store_accepts_sale(self, store_type: int, item: InventoryItem) -> bool:
        """Single selection/emission gate mirroring store_will_buy."""
        if store_type in {STORE_HOME, 9}:  # Museum also accepts worthless gifts.
            return True
        if not has_positive_sale_value(item, item_base_cost(item, self._baseitem_costs)):
            return False
        if store_type == STORE_BLACK:
            return True
        if store_type == STORE_GENERAL:
            if item.tval == TVAL_ROD:
                return item.sval == 12  # SV_ROD_PESTICIDE
            if item.tval == TVAL_POTION:
                return item.sval == 0  # SV_POTION_WATER
        if item.tval == TVAL_HAFTED:
            if store_type == STORE_WEAPON:
                return item.sval != SV_HAFTED_WIZSTAFF
            if store_type == STORE_MAGIC:
                return item.sval == SV_HAFTED_WIZSTAFF
        if store_type == STORE_TEMPLE:
            if item.tval in {8, 9}:  # Figurines/statues of non-evil creatures.
                race = sale_monrace(item)
                if (race is not None and "EVIL" not in race["kind"]
                        and (set(race["kind"]) & {"GOOD", "ANIMAL"}
                             or race["symbol"] in {"?", "!"})):
                    return True
                return 92 in item.known_flags  # same blessed fallthrough
            if item.tval in {TVAL_POLEARM, TVAL_SWORD}:
                return 92 in item.known_flags  # TR_BLESSED, never hidden flags
        if store_type == STORE_BOOK:  # Hissatsu is Weapon Smith only.
            return item.tval in SPELLBOOK_TVALS - {TVAL_HISSATSU_BOOK}
        return item.tval in STORE_ACCEPTED_TVALS.get(store_type, frozenset())

    def _offer_store_sale_leave(self, snapshot):
        self._offer_execution(
            LEAVE_STORE_KEY, producer=town_claim_family_of(self, self.last_reason),
            work_id=f"sale:leave:{snapshot.store.store_type if snapshot.store else None}",
            next_step="store.leave.send",
            arguments=(snapshot.store.store_type,) if snapshot.store else (),
            expected_effect="outside-store",
        )

    def _store_sale_entry_key(self, snapshot, item, reason, **kwargs):
        """Bind the caller's exact sale target and refusal reason to admission."""
        previous = getattr(self, "_terminal_store_sale", None)
        self._terminal_store_sale = (
            item.slot, self._item_signature(item),
            kwargs.get("rejected_reason", "shop:unsellable-leave"))
        try:
            return self._town_producer_entry(
                "_store_sell_key", lambda: self._store_sell_key(snapshot, item, reason, **kwargs),
                family="shop-sell", board=snapshot)
        finally:
            self._terminal_store_sale = previous

    def _survival_pack_room_sale(self, snapshot: Snapshot) -> InventoryItem | None:
        """The pack stack a starving character sells to the General Store for a
        food slot: surplus first, then ammunition, a digging tool or anything
        else the store takes; never food or a flask of oil."""
        store = snapshot.store
        if store is None or store.store_type != STORE_GENERAL:
            return None
        candidates = [
            item for item in snapshot.inventory
            if item.tval != TVAL_FOOD and not item.is_oil
            and self._store_accepts_sale(STORE_GENERAL, item)
            and self._item_signature(item) not in self._unsellable_items
        ]
        if not candidates:
            return None
        return min(candidates, key=lambda item: (
            self._retention_surplus(snapshot, item) <= 0,
            not item.is_ammo,
            not item.is_digging_tool,
            item.slot,
        ))

    @claims(ClaimOwner.SHOP_SELL)
    def _store_sell_key(
        self,
        snapshot: Snapshot,
        item: InventoryItem,
        reason: str,
        *,
        rejected_reason: str = "shop:unsellable-leave",
    ) -> str:
        store = snapshot.store
        current = next(
            (
                candidate for candidate in snapshot.inventory
                if candidate.slot == item.slot
                and self._item_signature(candidate) == self._item_signature(item)
            ),
            None,
        )
        if current is None:
            # A sale candidate can outlive the inventory board that supplied
            # its letter after an earlier sale removes or reorders the pack.
            sale_progress.end(self, stuck=True)
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        item = current
        if not item_available(self, snapshot, item, "shop-sell", "sell"):
            # The ware's refusal at every shop this visit (store_settlement, class C6).
            store_settlement.settle_item(self, store_settlement.SELL,
                                         self._sale_item_identity(item), "sale-item-refused")
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        if self._sale_retains_digging_tool(snapshot, item):
            store_settlement.settle_item(self, store_settlement.SELL,
                                         self._sale_item_identity(item), "sale-retains-digging-tool")
            self._batch_sell_pending = None
            self.last_reason = "shop:retain-standing-digging-tool"
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        if store is None or not self._store_accepts_sale(store.store_type, item):
            # 'd' can be rejected before opening an item prompt.  Never attach
            # Return/yes tail keys unless the store eligibility gate admits the
            # item; otherwise those keys land in an unrelated prompt or command.
            self._unsellable_items.add(self._item_signature(item))
            if store is not None:
                self._set_town_store_attempted(store.store_type, snapshot.turn, "sell-no-item")
            sale_progress.end(self, batch=True, stuck=True)
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        if (
            self._item_signature(item) in self._unsellable_items
            or store.store_type in self._store_sale_refused
        ):
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY

        item_signature = self._item_signature(item)
        # The refused sales of this ware so far: a posted sale whose ware survived (the
        # await-sale observation in ``_batch_sell_key`` advances the count).  Composing, its
        # inscription step and a re-entry of the store are not attempts.  Counted per call
        # until 2026-12-11, an inscription, a composed sale another owner's leave replaced and
        # the re-entry's inscription spent the three attempts before any sale was posted: the
        # Magic shop was recorded as refusing and the overweight relief destroyed 14 surplus
        # Rods of Detection (n1-a life-546 2026-12-11 05:37:53, replayed in
        # tests/test_n1a_546_rod_hoard_1211_recorded.py).
        attempts = 0
        if self._store_sell_attempt is not None:
            previous_signature, previous_count, previous_attempts = (
                self._store_sell_attempt
            )
            if previous_signature == item_signature and item.count >= previous_count:
                attempts = previous_attempts
        self._store_sell_attempt = (item_signature, item.count, attempts)

        pack_state = tuple(
            (it.slot, self._item_signature(it), it.count, it.charges)
            for it in snapshot.inventory
        )
        store_state = tuple(
            (it.letter, it.name, it.tval, it.sval, it.count, it.price)
            for it in store.items
        )
        sig = (
            snapshot.turn,
            store.store_type,
            pack_state,
            store_state,
            snapshot.player.gold,
        )
        if sig == self._last_sell_sig:
            self._store_sell_stuck_count += 1
        else:
            self._last_sell_sig = sig
            self._store_sell_stuck_count = 0
        # One already-emitted attempt followed by a byte-distinct snapshot whose
        # store/pack/gold state is unchanged proves the sale was rejected. Leave
        # now instead of
        # re-emitting the multi-key sell — a second emit lands its trailing keys
        # in the store command loop after the "no room" message ("そのコマンドは
        # 店の中では使えません"), the desync the user observed.
        if self._store_sell_stuck_count >= 1:
            self._unsellable_items.add(self._item_signature(item))
            self._set_town_store_attempted(store.store_type, snapshot.turn, "sell-stuck")
            # The store accepts this item (it passed _store_accepts_sale)
            # yet rejected the sale: it is FULL. Latch it so the withdraw/route
            # logic stops feeding more spares to a store with no room.
            self._store_sale_refused.add(store.store_type)
            sale_progress.end(self, stuck=True)
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        # Three refused sales are enough to prove that the prompt chain is not
        # completing; continuing risks leaking tail keys.
        if attempts >= SELL_ATTEMPT_LIMIT:
            self._unsellable_items.add(item_signature)
            self._set_town_store_attempted(store.store_type, snapshot.turn, "sell-attempt-limit")
            self._store_sale_refused.add(store.store_type)
            sale_progress.end(self, stuck=True, attempt=True)
            self.last_reason = rejected_reason
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        # Even specialized disposal paths use the same inscription-observed
        # transaction; this helper never composes an item-letter sale key.
        key = self._batch_sell_key(snapshot, [item])
        if key is None:
            self.last_reason = "shop:sale-requires-inscription-leave"
            self._offer_store_sale_leave(snapshot)
            return LEAVE_STORE_KEY
        return past_unbindable_sale(self, snapshot, key)

    def store_full(self, store_type: int) -> bool:
        """The store refused a sale this visit (full: store/sell-order.cpp store_check_num, or
        the sale latch's own refusals): no seller offers it a sale again this visit."""
        return store_type in self._store_sale_refused

    def _current_store_sale_candidates(self, snapshot: Snapshot) -> list[InventoryItem]:
        """Enumerate sale finders in normal shop priority, without mutating policy."""
        store = snapshot.store
        if store is None or self.store_full(store.store_type):
            # A store full this visit is offered no sale again: the in-store selection,
            # the batch seller and the page's sales read this list (_store_sell_key
            # refuses the single sale, _town_organization_sale_store the route).
            return []
        relief = relief_of(self)
        if relief is not None and relief.sale is not None:
            signature, store_type, _before = relief.sale
            identity = sale_identity_of_signature(signature)
            return [item for item in snapshot.inventory
                    if store.store_type == store_type
                    and self._sale_item_identity(item) == identity
                    and self._store_accepts_sale(store.store_type, item)
                    and item.known
                    and not self._disposal_protected_by_identification(item)
                    and self._retention_reservation(snapshot, item) == 0
                    and item_available(self, snapshot, item, "shop-sell", "sell")
                    and self._sale_tag_bindable(item)]
        remaining = list(snapshot.inventory)
        result: list[InventoryItem] = []
        while remaining:
            view = replace(snapshot, inventory=remaining)
            sale = self._find_book_sale(view, store.store_type)
            if sale is None and store.store_type == STORE_ALCHEMIST:
                sale = self._find_low_level_sale(view)
            if sale is None and store.store_type == STORE_MAGIC:
                sale = self._find_device_sale(view)
            if sale is None and store.store_type == STORE_WEAPON:
                sale = self._find_weapon_sale(view)
            if sale is None and store.store_type == STORE_GENERAL:
                if snapshot.player.food_type == FOOD_TYPE_MANA:
                    sale = self._first_item(
                        view,
                        lambda item: item.tval == TVAL_FOOD
                        and self._store_accepts_sale(STORE_GENERAL, item)
                        and self._retention_surplus(snapshot, item) > 0
                        and self._item_signature(item) not in self._unsellable_items,
                    )
                if sale is None:
                    sale = self._find_light_sale(view)
            if sale is None:
                break
            if not self._equipment_transaction_owns_item(sale):
                result.append(sale)
            remaining = [item for item in remaining if item.slot != sale.slot]
        if not result:
            result = mining_oil_sale.sale_candidates(self, snapshot)
        if not result:
            organization = self._find_town_organization_surplus(snapshot)
            if (
                organization is not None
                and self._next_purchase(snapshot) is None
                and self._store_accepts_sale(store.store_type, organization)
                and store.store_type
                == self._town_organization_sale_store(snapshot, organization)
            ):
                if not self._equipment_transaction_owns_item(organization):
                    result.append(organization)
        return [item for item in result
                if self._store_accepts_sale(store.store_type, item)
                and item_available(self, snapshot, item, "shop-sell", "sell")
                and self._sale_tag_bindable(item)]

    @claims(ClaimOwner.SHOP_SELL)
    def _drop_batch_sale_off_store_page(self, snapshot: Snapshot) -> None:
        """End an inscription-bound sale whose store page is gone.

        Its tag and its 'd' are posted on one store page, and only that page
        verifies it: off every store page it can no longer complete.  Left
        set, it closed the full-Home relief's gate (``_batch_sell_pending`` is
        None): n1-a life-492 2026-11-07 12:33:09, the Weapon Smith page was
        left after the {@2} tag of the taken (トランプ)首切りソード
        (observed-page-nothing-wanted); the equipment transaction re-inscribed
        and shelved the sword, item processing deferred the relief's next
        take, and the town walked between the Weapon Smith and the Alchemist
        into an owner burst.
        """
        if (snapshot.in_town and snapshot.store is None
                and self._batch_sell_pending is not None):
            self._batch_sell_pending = None

    def _batch_sell_key(
        self,
        snapshot: Snapshot,
        candidates: list[InventoryItem] | None = None,
    ) -> str | None:
        """Advance the mandatory inscription-bound sale transaction."""
        store = snapshot.store
        if store is None:
            return None

        pending = self._batch_sell_pending
        if pending is not None and pending["store_type"] == store.store_type:
            entries = pending["entries"]
            if pending["phase"] == "await-inscription":
                def observed_tagged(entry):
                    return next((
                        current for current in snapshot.inventory
                        if self._sale_item_identity(current) == entry["signature"]
                        and self._item_has_sale_tag(current, str(entry["tag"]))
                    ), None)
                observed = all(
                    observed_tagged(entry) is not None
                    for entry in entries
                )
                if not observed:
                    for entry in entries:
                        self._unsellable_items.add(entry["signature"])
                    self._store_sale_refused.add(store.store_type)
                    self._batch_sell_pending = None
                    self.last_reason = "shop:sale-inscription-unobserved-leave"
                    return LEAVE_STORE_KEY
                if any(
                    self._sale_retains_digging_tool(snapshot, observed_tagged(entry))
                    for entry in entries
                ):
                    self._batch_sell_pending = None
                    self.last_reason = "shop:retain-standing-digging-tool"
                    return LEAVE_STORE_KEY
                # Inscribing can merge identical pack items.  Compose each
                # prompt chain from the item in this observed snapshot, not
                # from the pre-inscription candidate cached in the plan.
                for entry in entries:
                    item = observed_tagged(entry)
                    if item is None:
                        continue
                    if not self._store_accepts_sale(store.store_type, item):
                        self._batch_sell_pending = None
                        self.last_reason = "shop:sale-unaccepted-leave"
                        return LEAVE_STORE_KEY
                    if not self._sale_tag_is_unique(
                        snapshot, item, str(entry["tag"])
                    ):
                        self._unsellable_items.add(entry["signature"])
                        self._store_sale_refused.add(store.store_type)
                        self._batch_sell_pending = None
                        self.last_reason = "shop:sale-inscription-ambiguous-leave"
                        return LEAVE_STORE_KEY
                    sale = self._batch_sale_entry(snapshot, item, entry["tag"])
                    if sale is None:
                        self._batch_sell_pending = None
                        return ""
                    entry.update(sale)
                pending["phase"] = "await-sale"
                self.last_reason = "shop:one-shot-sale-compose"
                return "".join(entry["sell"] for entry in entries)

            # Exactly one post-sale snapshot verifies every tagged item.  Any
            # survivor advances the ordinary attempt record and is then handled
            # by a fresh inscription-bound transaction if policy still wants it.
            confirmed = snapshot.player.gold > pending["before_gold"]
            for entry in entries:
                survivor = next((
                    current for current in snapshot.inventory
                    if self._sale_item_identity(current) == entry["signature"]
                    and self._item_has_sale_tag(current, str(entry["tag"]))
                ), None)
                expected = entry["count"] - entry["quantity"]
                if survivor is None or survivor.count <= expected:
                    confirmed = True
                if survivor is not None and survivor.count > expected:
                    attempts = 1
                    if self._store_sell_attempt is not None:
                        sig, previous_count, previous_attempts = self._store_sell_attempt
                        if sig == entry["signature"] and survivor.count >= previous_count:
                            attempts = previous_attempts + 1
                    self._store_sell_attempt = (entry["signature"], survivor.count, attempts)
            sale_progress.end(self, batch=True, stuck=True)
            if confirmed:
                # Design rev 9 item 3: the posted sale is confirmed.
                self._complete_observed_effect(
                    "sale-observed",
                    owners=(ClaimOwner.SHOP_SELL,),
                    sources=(CLAIM_STORE_OPERATION,),
                )
            if confirmed and self._store_visit is not None:
                self._store_visit.operation_posted = False
                self._store_visit.operation_effect_observed = True
            if confirmed:
                self._town_visit_sale_signatures.update(
                    (int(entry["signature"][1]), int(entry["signature"][2]))
                    for entry in entries
                )
                self._record_identify_staff_sale_charges(entries)
            elif not confirmed:
                self._close_store_visit("one-shot-sale-unconfirmed")
            # A completed batch can compact every following inventory slot.
            # Leave before starting another transaction from a snapshot that
            # may still reflect the pre-sale inventory layout.
            self.last_reason = "shop:one-shot-sale-observed"
            return LEAVE_STORE_KEY

        candidates = (
            self._current_store_sale_candidates(snapshot)
            if candidates is None
            else candidates
        )
        candidates = [item for item in candidates
                      if self._store_accepts_sale(store.store_type, item)
                      and item_available(self, snapshot, item, "shop-sell", "sell")]
        if not candidates:
            return None

        entries: list[dict[str, object]] = []
        inscribe_parts: list[str] = []
        for item in candidates[:1]:
            if self._sale_retains_digging_tool(snapshot, item):
                self.last_reason = "shop:retain-standing-digging-tool"
                return LEAVE_STORE_KEY
            digit = self._unique_sale_tag(snapshot, item)
            if digit is None:
                self._unsellable_items.add(self._item_signature(item))
                self._store_sale_refused.add(store.store_type)
                self._batch_sell_pending = None
                self.last_reason = "shop:sale-inscription-ambiguous-leave"
                return LEAVE_STORE_KEY
            exact_tag = f"@{digit}"
            has_exact_tag = self._item_has_sale_tag(item, digit)
            # Other @ inscriptions may be command bindings owned outside sale
            # policy.  Never overwrite them merely to make a batch possible.
            if not self._sale_tag_admitted(snapshot, item):
                # The refusal is the item's, not this shop's: no store can compose its sale this
                # visit (store_settlement ``settle_item``, read by every sale planner and by the
                # relief that carries it, policy_home ``_home_full_sell_taken_key``).
                store_settlement.settle_item(
                    self, store_settlement.SELL, self._sale_item_identity(item),
                    "sale-tag-unbindable")
                continue
            if not has_exact_tag:
                prefix = reserved_item_command(self, snapshot, "inscribe", item, "shop-sell")
                if prefix is None:
                    continue
                inscribe_parts.append(
                    prefix + self._sale_tag_text(item, digit) + "\r"
                )
            sale = self._batch_sale_entry(snapshot, item, digit)
            if sale is None:
                self._batch_sell_pending = None
                return ""
            entries.append({
                "signature": self._sale_item_identity(item),
                "tag": digit,
                **sale,
            })
        if not entries:
            self.last_reason = "shop:sale-inscription-unavailable-leave"
            return LEAVE_STORE_KEY
        phase = "await-inscription" if inscribe_parts else "await-sale"
        self._batch_sell_pending = {
            "store_type": store.store_type,
            "phase": phase,
            "entries": entries,
            "before_gold": snapshot.player.gold,
            "wait_count": 0,
        }
        self.last_reason = (
            "shop:batch-inscribe"
            if inscribe_parts
            else "shop:one-shot-sale-compose"
        )
        return "".join(inscribe_parts) if inscribe_parts else "".join(
            entry["sell"] for entry in entries
        )

    def _sale_tag_is_unique(
        self, snapshot: Snapshot, intended: InventoryItem, tag: str
    ) -> bool:
        """Prove uniqueness even when a rival's sale value is uncertain.

        A conservatively refused rival can still pass the game's tester. Count
        all pack tags so pricing uncertainty cannot redirect a sale to it.
        """
        matches = [
            item for item in snapshot.inventory
            if self._item_has_sale_tag(item, tag)
        ]
        return (
            len(matches) == 1
            and self._sale_item_identity(matches[0]) == self._sale_item_identity(intended)
        )

    @staticmethod
    def _sale_inscription_text(item: InventoryItem) -> str:
        """Return the inscription even when the emitter only decorates ``name``."""
        return item.inscription or item.name

    @staticmethod
    def _sale_tag_text(item: InventoryItem, tag: str) -> str:
        """The inscription a sale writes to address ``item`` by ``@<tag>``.

        The game's inscription prompt opens on the old text and its first key
        replaces it, so the tag alone would erase the random-teleport
        suppression's '.' (equipment-txn inscribes every carried TR_TELEPORT
        item so the optimizer may weigh it).  That producer then left the store
        to write it back and the sale re-entered to tag it again, until the
        livelock stop (n1-b life-397 2026-11-14 19:24, an unselected
        (トランプ) トライデント at the Weaponsmith).  The tag keeps the '.'.  A command binding
        (a cast book's ``@mg!k``) is kept in front of the tag: the game looks at every ``@`` of an
        inscription (inventory/inventory-util.cpp get_tag).
        """
        if not ShopMixin._sale_tag_bindable(item):
            return f"{item.inscription}@{tag}"
        suppressed = (
            "." in item.inscription if item.inscription
            else random_teleport_is_suppressed(item)
        )
        return f"@{tag}." if suppressed else f"@{tag}"

    def _sale_tag_admitted(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """The composer may tag ``item``: ``_sale_tag_bindable``, or the spare books the relief took
        out of the Home to sell (home_supply_cap ``released``), tagged beside their binding."""
        return self._sale_tag_bindable(item) or (
            self._is_high_value_book(item) and home_supply_cap.released(self, snapshot, item))

    @classmethod
    def _sale_tag_bindable(cls, item) -> bool:
        """The sale can bind its ``@digit`` tag to ``item`` (the batch sale selects by it): no
        ``@`` in the inscription, or a numeric sale tag already there.  Another ``@`` is a command
        binding owned outside the sale (realm_spell_book's ``@mc!k`` on a cast book) and is never
        overwritten.  The one answer the sale finders (``_find_book_sale``,
        ``_current_store_sale_candidates``: what routes the town to a store to sell) and the
        composer (``_batch_sell_key``) read: n1-a life-545 2026-11-28 16:59-17:00 walked into the
        Magic shop and out 25 times for the spare Lv3 Sorcery book inscribed ``@mc!k``, which the
        finders offered and the composer skipped (town:blocked:stage-deadline:buy)."""
        if "@" not in getattr(item, "inscription", ""):
            return True
        return any(cls._item_has_sale_tag(item, value) for value in "0123456789")

    @classmethod
    def _item_has_sale_tag(cls, item: InventoryItem, tag: str) -> bool:
        return re.search(
            rf"@{re.escape(tag)}(?!\d)", cls._sale_inscription_text(item)
        ) is not None

    def _record_identify_staff_sale_charges(
        self, entries: list[dict[str, object]]
    ) -> None:
        """Remember the fullest Identify staff confirmed sold this visit."""
        for entry in entries:
            signature = entry["signature"]
            if (int(signature[1]), int(signature[2])) != (
                TVAL_STAFF, SV_STAFF_IDENTIFY,
            ) or "charges" not in entry:
                continue
            charges = int(entry["charges"])
            previous = self._town_visit_sale_identify_charges
            self._town_visit_sale_identify_charges = (
                charges if previous is None else max(previous, charges)
            )

    def _identify_staff_swap_purchase(self, item: StoreItem) -> bool:
        """Whether buying ``item`` completes the emptiest-for-fuller swap.

        User 2026-10-03: 「20回分に届かない時は、回数の一番少ない杖を手放して
        店の回数の多い杖に買い替える」.  A shelf Identify staff with more
        per-staff charges than every Identify staff sold this visit is the
        replacement the sale was for, not a sell-then-rebuy of the same item;
        an equal-or-emptier one still is.  Never a staff no purchase path
        buys (me_capability.REPLACES PURCHASE: an absorbed power replaces it).
        """
        sold = self._town_visit_sale_identify_charges
        return (
            item.tval == TVAL_STAFF
            and item.sval == SV_STAFF_IDENTIFY
            and sold is not None
            and max(item.charges, item.pval) > sold
            and not me_capability.replaced_by_absorbed(self, None, item, me_capability.PURCHASE)
        )

    @staticmethod
    def _sale_item_identity(item: InventoryItem) -> tuple[str, int, int]:
        # Live snapshots currently expose inscription=None while appending the
        # inscription to the display name.  Inscribing must not change the
        # identity owned by the pending two-stage sale.
        return sale_identity(item)

    @staticmethod
    def _sale_signature_identity(signature: tuple[str, int, int]) -> tuple[str, int, int]:
        """``_sale_item_identity`` of the item a recorded ``_item_signature`` named."""
        return sale_identity_of_signature(signature)

    @claims(ClaimOwner.SHOP_SELL)
    def _batch_sale_entry(
        self, snapshot: Snapshot, item: InventoryItem, tag: str
    ) -> dict[str, object] | None:
        """Classify one tagged sale from the snapshot being composed."""
        signature = self._sale_item_identity(item)
        # The stack itself first: another stack of the sale identity with the same inscription
        # (a carried uninscribed stack beside the full-Home relief's taken supply row, both
        # ``スピードの薬`` under different discounts) is not the ware, and its retention refused
        # the sale (the melee finale visit of tests/test_melee_finale_town_visit_1205.py once the
        # pack's shortfall no longer bars the Speed rows, home_supply_cap ``release``).
        item = next((
            current for current in snapshot.inventory
            if current.slot == item.slot
            and self._item_signature(current) == self._item_signature(item)
        ), None) or next((
            current for current in snapshot.inventory
            if self._sale_item_identity(current) == signature
            and (
                current.inscription == item.inscription
                or (
                    not current.inscription
                    and self._item_has_sale_tag(current, tag)
                )
            )
        ), None)
        if item is None:
            self.last_reason = "shop:batch-sale-signature-unobserved"
            return None
        store_type = (snapshot.store.store_type if snapshot.store is not None
                      else STORE_BLACK)
        if not self._store_accepts_sale(store_type, item):
            self.last_reason = "shop:sale-unaccepted-leave"
            return None
        surplus = self._retention_surplus(snapshot, item)
        quantity = item.count if surplus <= 0 else min(item.count, surplus)
        fare_quantity = outpost_fare_sale_quantity(self, snapshot, item)
        if fare_quantity is not None:
            quantity = fare_quantity
        # The store always asks for the offered-price confirmation.  A stack
        # first asks for a quantity; a singleton does not. input_quantity's
        # default "1" is in askfor overwrite mode: the first digit replaces it,
        # so "5\r" means five, not fifteen (asking-player.cpp:44-173,326-376).
        sell = store_item_key(self, snapshot, "sell", item, "shop-sell",
                              quantity=quantity, address=tag)
        if sell is None:
            return None
        return {
            "count": item.count,
            "quantity": quantity,
            "charges": item.charges,
            "sell": sell,
        }

    def _shop(self, snapshot: Snapshot) -> str | None:
        """Declare the final direct store-page command produced by this page."""
        key = self._shop_core(snapshot)
        if self.last_reason == "shop:purchase-deferred":
            return None
        family = town_claim_family_of(self, self.last_reason)
        request = getattr(self._home_errand, "request", None)
        if (key == LEAVE_STORE_KEY and self._home_errand.active
                and request is not None):
            self._offer_execution(
                key, producer="home-errand",
                work_id=f"home-request:{request.purpose}:{request.signature}",
                next_step="store.leave.send",
                arguments=(STORE_HOME, request.purpose, request.signature),
                expected_effect="outside-store",
                continuation="home.request.resume",
                budget_ref="home-errand-existing-budget",
            )
        if family in {"shop-buy", "shop-sell", "home-visit", "home-errand"} and not any(
            offer[0] == key and offer[1] == family
            for offer in offered_steps(self)
        ):
            store_type = getattr(snapshot.store, "store_type", None)
            work_id = f"store-page:{store_type}:{self._decision_sequence}:{self.last_reason}"
            if key is None:
                self._offer_execution(
                    None, producer=family, work_id=work_id,
                    state="releasing", cause=self.last_reason,
                )
            else:
                step = (
                    "shop.purchase.send" if key.startswith(BUY_KEY)
                    else "shop.sale.send" if key.startswith(SELL_KEY)
                    else "store.leave.send" if key == LEAVE_STORE_KEY
                    else "shop.page.send"
                )
                self._offer_execution(
                    key, producer=family, work_id=work_id,
                    next_step=step, arguments=(store_type,),
                    expected_effect=(
                        "outside-store" if key == LEAVE_STORE_KEY
                        else "inventory/gold-effect" if step in {
                            "shop.purchase.send", "shop.sale.send"
                        } else "store-page-effect"
                    ),
                    continuation="shop.page.observe",
                    budget_ref="store-visit-existing-budget",
                )
        return key

    def _shop_core(self, snapshot: Snapshot) -> str:
        if self._overweight_surplus_disposal is not None:
            surplus_key = self._town_producer_entry("_overweight_surplus_sale_key",
                lambda: self._overweight_surplus_sale_key(snapshot), family="shop-sell")
            if surplus_key is not None:
                return surplus_key
        if (relief_of(self) is not None and not snapshot.player.hungry
                and self._home_atomic_withdraw_pending is None):
            relief_key = self._home_full_relief_key(snapshot)
            if relief_key is not None:
                return relief_key
        store = snapshot.store
        self._observe_star_remove_curse_reserve_inflight(snapshot)
        if store is None:
            self.last_reason = "shop:invalid"
            return LEAVE_STORE_KEY
        if (
            store.store_type == STORE_TEMPLE
            and self._star_remove_curse_reserve_buy_inflight is not None
        ):
            self.last_reason = "shop:await-star-remove-curse-purchase"
            return LEAVE_STORE_KEY
        if (
            store.store_type == STORE_MAGIC
            and not self._last_snapshot_was_store
            and not self._home_identify_staff_sale_pending
        ):
            self._home_identify_staff_sold_this_magic_visit = False

        # A hungry character with no edible pack item has exactly one town job.
        # Do not sell gear or buy optional supplies while starvation advances.
        if snapshot.player.hungry and self._find_edible(snapshot) is None:
            if (
                snapshot.player.food_type == FOOD_TYPE_MANA
                and self._mana_survival_device_price is not None
                and snapshot.player.gold >= self._mana_survival_device_price
            ):
                self._town_store_attempted.pop(STORE_MAGIC, None)
            if (
                snapshot.player.food_type == FOOD_TYPE_MANA
                and self._mana_survival_device_price is not None
                and snapshot.player.gold < self._mana_survival_device_price
                and store.store_type in {STORE_ALCHEMIST, STORE_WEAPON}
            ):
                sale = self._mana_survival_sale_candidate(
                    snapshot, store.store_type
                )
                if sale is not None:
                    return self._store_sell_key(
                        snapshot, sale, "survival:mana-sell-to-afford"
                    )
            food_store = (
                STORE_MAGIC
                if snapshot.player.food_type == FOOD_TYPE_MANA
                else STORE_GENERAL
            )
            if store.store_type != food_store:
                self.last_reason = "survival:leave-wrong-store"
                return LEAVE_STORE_KEY
            relief_quantity = None
            if snapshot.player.food_type == FOOD_TYPE_MANA:
                self._home_procurement_fallthrough_equivalence = (
                    "device:is-wand-staff"
                )
                if not self._home_knowledge_current:
                    self._home_procurement_probe = (-1, -1)
                    if not self._current_town_has_home(snapshot):
                        self._home_procurement_probe = None
                        self._home_procurement_fallthrough = "town-without-home"
                    elif (
                        not self._home_available(snapshot)
                        or not self._ensure_home_visit_request(snapshot)
                        or self._shopping_approach_step(
                            snapshot, STORE_HOME, requester="shop-buy"
                        ) is None
                    ):
                        self._home_procurement_probe = None
                        self.last_reason = "survival:mana-home-route-defect"
                        return LEAVE_STORE_KEY
                    else:
                        self.last_reason = "survival:mana-home-scan-before-purchase"
                        return LEAVE_STORE_KEY
                home_food = self._home_mana_food_candidate()
                if home_food is not None and home_take_admission.admit(self, snapshot, home_food, 1):
                    self._home_pending_item = self._item_signature(home_food)
                    self._home_pending_quantity = 1
                    self._home_procurement_probe = (-1, -1)
                    self.last_reason = "survival:mana-home-before-purchase"
                    return LEAVE_STORE_KEY
                food_item = self._mana_food_purchase(snapshot)
                if food_item is None:
                    # The drained staple's hunger, the Tower out of reach: one
                    # charged device ``_find_edible`` eats (n1-e life-012 12-14).
                    food_item = drained_staple_relief(self, snapshot)
                    relief_quantity = 1 if food_item is not None else None
            elif snapshot.player.food_type == FOOD_TYPE_RATION:
                affordable = [
                    it for it in store.items
                    if it.tval == TVAL_FOOD
                    and it.sval >= FOOD_MIN_SVAL
                    and it.price <= snapshot.player.gold
                ]
                # A Ration before a Biscuit (food_supply.procurement_food).
                food_item = next(iter(food_supply.procurement_order(affordable)), None)
                if food_item is not None and not survival_food_fits(
                        snapshot, food_item, 1):
                    # No pack slot even past the departure reserve: sell one
                    # thing the General Store takes to make room (life-544's
                    # loop was the reserve; a full pack would repeat it).
                    room = self._survival_pack_room_sale(snapshot)
                    if room is not None:
                        return self._store_sell_key(
                            snapshot, room, "survival:sell-for-food-room")
                if food_item is not None:
                    home_gate = self._purchase_has_fresh_home_absence(
                        snapshot, food_item
                    )
                    if home_gate is ProcurementHomeGate.BLOCKED:
                        self._publish_purchase_home_block()
                        return WAIT_KEY
                    if home_gate is ProcurementHomeGate.HOME_FIRST:
                        self._rearm_town_store_for_new_work(
                            STORE_HOME, release_visit_bound=True
                        )
                        self.last_reason = "survival:ration-home-before-purchase"
                        return LEAVE_STORE_KEY
            else:
                food_item = None
            if food_item is not None:
                quantity = relief_quantity or self._purchase_quantity(snapshot, food_item)
                self.last_reason = "survival:buy-food"
                key = store_item_key(self, snapshot, "buy", food_item, "survival",
                                     quantity=quantity)
                purchase_source_journal.record(
                    self, snapshot, food_item, key,
                    source=purchase_source_journal.SURVIVAL, quantity=quantity)
                return key
            self._set_town_store_attempted(store.store_type, snapshot.turn, "survival-food-unavailable")
            if snapshot.player.food_type == FOOD_TYPE_MANA:
                prices = [
                    item.price for item in store.items
                    if item.tval in {TVAL_WAND, TVAL_STAFF}
                ]
                self._mana_survival_device_price = min(prices) if prices else None
                if self._mana_survival_device_price is not None:
                    for sale_store in (STORE_ALCHEMIST, STORE_WEAPON):
                        if self._mana_survival_sale_candidate(snapshot, sale_store):
                            self._town_store_attempted.pop(sale_store, None)
                            self.last_reason = "survival:mana-sell-to-afford"
                            return LEAVE_STORE_KEY
                self.last_reason = "town:blocked:survival-mana-no-charges"
                return WAIT_KEY
            self.last_reason = "survival:no-affordable-food"
            return LEAVE_STORE_KEY

        suppress_random_teleport = self._town_random_teleport_suppression_key(
            snapshot
        )
        if suppress_random_teleport is not None:
            return suppress_random_teleport

        if store.store_type == STORE_HOME:
            morivant_home_key = self._morivant_home_item_key(snapshot)
            if morivant_home_key is not None:
                return morivant_home_key
            reserve = next(
                (
                    item
                    for item in store.items
                    if item.tval == TVAL_SCROLL
                    and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
                ),
                None,
            )
            if (
                reserve is not None
                and self._has_unremovable_curse_target(snapshot)
                and not self._recall_departure_shortage(snapshot)
            ):
                self._star_remove_curse_reserve_withdraw_pending = True
                self._home_pending_item = self._item_signature(reserve)
                self.last_reason = "home:queue-star-remove-curse-withdraw"
                return LEAVE_STORE_KEY
            # An active transaction session OWNS the Home visit: its town-side
            # dispatcher keeps walking back in while it has Home work, so a
            # disposal leave that preempts it just bounces the bot in and out of
            # Home (store snapshots reset the harness loop guard, so nothing
            # stops the bounce). Run the session first; when it completes or is
            # abandoned it returns None and the disposal leave proceeds.
            transaction_key = self._equipment_transaction_home_key(snapshot)
            if transaction_key is not None:
                return transaction_key
            quest_launcher = self._home_quest_launcher_key(snapshot)
            if quest_launcher is not None:
                return quest_launcher
            dominated_disposal = self._home_dominated_disposal_key(snapshot)
            if dominated_disposal is not None:
                return dominated_disposal
            disposal_key = self._home_disposal_home_key(snapshot)
            if disposal_key is not None:
                return disposal_key

        if (
            self._pending_disposal_item is not None
        ):
            target = self._pending_disposal(snapshot)
            if target is None and self._pending_disposal_completed(snapshot):
                self._clear_pending_disposal()
                completed_disposal_successor = self._departure_blocking_page_purchase(
                    snapshot
                )
                if completed_disposal_successor is not None:
                    return self._shop_purchase_key(
                        snapshot, completed_disposal_successor,
                        source=purchase_source_journal.RUNGS,
                    )
                else:
                    self.last_reason = "equipment:sale-complete"
                    self._offer_execution(
                        LEAVE_STORE_KEY, producer="equipment-txn",
                        work_id="equipment:dominated-sale",
                        next_step="equipment.leave-after-sale",
                        expected_effect="store-exited",
                    )
                    return LEAVE_STORE_KEY
            elif target is None:
                # A Home sourced target can be absent from pack while its
                # approved withdrawal is still pending. Keep that owner live.
                return None
            else:
                if store.store_type != self._dominated_disposal_store(target):
                    return None
                key = self._store_sell_key(
                    snapshot, target, "equipment:sell-dominated",
                    rejected_reason="equipment:sale-refused",
                )
                if key == LEAVE_STORE_KEY:
                    self._disposal_store_attempts.add(store.store_type)
                if key is not None:
                    self._offer_execution(
                        key, producer="equipment-txn",
                        work_id="equipment:dominated-sale",
                        next_step="equipment.sell-dominated-item",
                        arguments=(self._item_signature(target),),
                        expected_effect="dominated-item-sold",
                    )
                else:
                    self._offer_execution_no_step(
                        producer="equipment-txn",
                        work_id="equipment:dominated-sale",
                        cause="sale-command-unavailable",
                    )
                return key

        if self._home_disposal_pending is not None:
            signature, decision = self._home_disposal_pending
            target = self._home_disposal_inventory_item(snapshot)
            if (
                decision == "sell"
                and target is not None
                and target.known
                and store.store_type == self._home_disposal_store(signature)
            ):
                self._home_disposal_pending = None
                return self._store_sell_key(
                    snapshot, target, "home-disposal:sell-approved",
                    rejected_reason="home-disposal:sale-refused",
                )

        if store.store_type == STORE_HOME:
            rearm = self._home_rearm_key(snapshot)
            if rearm is not None:
                return rearm

            if self._home_atomic_withdraw_pending is not None:
                self.last_reason = "home:leave-after-one-operation"
                self._offer_execution(LEAVE_STORE_KEY, producer=self._store_visit.operation_producer_family if self._store_visit is not None and self._store_visit.operation_producer_family in {'equipment-txn', 'home-visit'} else 'home-visit', work_id='home:leave-after-one-operation', next_step='store.leave.send', arguments=(STORE_HOME,), expected_effect='outside-store')
                return LEAVE_STORE_KEY

            # Prefer owned Identify charges to buying another staff.  Once the
            # carried departure reserve is ready, drain legacy Home hoards one
            # staff at a time through the Magic shop.  Charged devices are not
            # Home-deposit candidates, so the withdrawn staff cannot bounce back.
            stored_identify = [
                item
                for item in store.items
                if item.tval == TVAL_STAFF
                and item.sval == SV_STAFF_IDENTIFY
                and item.charges > 0
            ]
            queued_withdrawals = set(self._home_pending_batch)
            queued_withdrawals.update([])
            if self._home_pending_item is not None:
                queued_withdrawals.add(self._home_pending_item)
            stored_identify = [
                item for item in stored_identify
                if self._item_signature(item) not in queued_withdrawals
            ]
            identify_ready = self._identify_staff_ready(snapshot)
            if identify_ready:
                # A staff the cap already sent here as unsellable this
                # expedition is not withdrawn again for another refused sale.
                stored_identify = [
                    item for item in stored_identify
                    if self._item_signature(item) not in self._unsellable_items
                ]
            else:
                # User 2026-10-03: at the four-staff cap a Home staff helps
                # only when it is fuller than the emptiest carried one.
                stored_identify = [
                    item for item in stored_identify
                    if self._identify_staff_acquisition_worthwhile(
                        snapshot, item.charges
                    )
                ]
            # The pack's room for the take (town_pack_budget ``identify_staff_take_room``).
            stored_identify = [
                item for item in stored_identify
                if identify_staff_take_room(self, snapshot, item)
            ]
            if stored_identify:
                if not identify_ready:
                    candidate = max(
                        stored_identify,
                        key=lambda item: (
                            item.charges * max(1, item.count),
                            item.charges,
                            item.letter,
                        ),
                    )
                    reason = "home:withdraw-identify-staff-reserve"
                else:
                    candidate = min(
                        stored_identify,
                        key=lambda item: (
                            item.charges,
                            item.charges * max(1, item.count),
                            item.letter,
                        ),
                    )
                    self._home_identify_staff_sale_pending = True
                    self._rearm_town_store_for_new_work(STORE_MAGIC)
                    reason = "home:withdraw-surplus-identify-staff"
                signature = self._item_signature(candidate)
                self._home_pending_item = signature
                self._requeue_home_withdrawal(signature)
                self._home_withdrawal_queued = True
                self.last_reason = reason.replace("withdraw", "queue-withdraw")
                return LEAVE_STORE_KEY

            additional_home_digger = next(
                (
                    item
                    for item in store.items
                    if item.is_digging_tool
                    and not self._equip_blocked_by_identification(item)
                    and self._item_signature(item)
                    not in self._deferred_home_items
                ),
                None,
            )
            if (
                self._home_digger_withdraw_pending
                and self._has_digging_tool(snapshot)
                and (
                    self._digging_tool_count(snapshot) >= 2
                    or additional_home_digger is None
                )
            ):
                self._home_digger_withdraw_pending = False
                self.last_reason = "home:leave-with-digging-tool"
                return LEAVE_STORE_KEY

            # Resolve an equipment withdrawal before the fundraising fast-exit.
            # A failed quest-launcher command can leave _home_pending_item set
            # after its inflight retry is exhausted.  If mining supplies are
            # already complete, letting that branch leave first makes the town
            # planner request Home again forever without ever reaching this
            # cleanup.  Successful withdrawals also need to advance the Home
            # stop before the normal deposit pass can put the item back.
            if self._home_pending_item is not None:
                if self._pending_inventory_item(snapshot) is not None:
                    self._report_town_stop_pass(
                        snapshot, STORE_HOME, goal_satisfied=True
                    )
                    self.last_reason = "home:leave-with-item"
                    return LEAVE_STORE_KEY
                self._defer_home_item(
                    self._home_pending_item, "home-open-page-item-unavailable"
                )
                self._release_identification_source_reservation(
                    self._home_pending_item
                )
                self._home_pending_item = None
                self._home_pending_slot = None
                self._identification_need = None
                self._identification_candidate = None
                self._home_candidate_waiting = True
                self.last_reason = "home:withdraw-failed-deferred"
                return LEAVE_STORE_KEY

            standing_digger = self._queue_standing_home_digger(snapshot)
            if standing_digger is not None:
                return standing_digger

            # A partly identified ego/artifact/random-resistance item must not
            # ride into a deep mining floor where theft or inventory damage can
            # erase it before its hidden traits are known. Deposit it before the
            # mining-supply branch is allowed to leave Home.
            if self._fundraising_mode in {"prepare", "mine", "scavenge"}:
                # Deep fundraising deliberately routes Home after a pack-full
                # return so loot and equipment candidates can be secured before
                # the next run.  The mining-kit fast-exit below used to preempt
                # the ordinary deposit owner even though the errand plan still
                # had a live Home deposit need, producing an endless
                # enter/leave/re-enter cycle.  Retention rules inside
                # _find_home_deposit preserve the digger and consumable kit.
                deposit = self._find_home_deposit(snapshot)
                if deposit is not None and self._home_entry_operation_posted:
                    return self._home_deposit_key(snapshot, deposit)
                required_scrolls = self._mining_detection_scroll_target(snapshot)
                scrolls_needed = self._mining_detection_stock_target(snapshot)
                scrolls_missing = max(
                    0,
                    scrolls_needed
                    - self._count_treasure_detection_scrolls(snapshot),
                )
                required_scrolls_missing = (
                    self._count_treasure_detection_scrolls(snapshot)
                    < required_scrolls
                )
                stored_scrolls = next(
                    (
                        item
                        for item in store.items
                        if item.is_treasure_detection_scroll
                    ),
                    None,
                )
                if scrolls_missing and stored_scrolls is not None:
                    home_pass_charge.note_filed(self, home_pass_charge.DETECTION)
                    self._home_digger_seen_pages.clear()
                    signature = self._item_signature(stored_scrolls)
                    quantity = min(scrolls_missing, stored_scrolls.count)
                    self._home_pending_item = signature
                    self._home_pending_quantity = quantity
                    self.last_reason = "home:queue-treasure-detection-withdraw"
                    return LEAVE_STORE_KEY

                withdrawable_digger_missing = (
                    self._digging_tool_count(snapshot) < 2
                    and any(
                        owned.origin == "home" and owned.item.is_digging_tool
                        for owned in self._equipment_catalog.items
                    )
                )
                if (
                    required_scrolls_missing
                    or not self._has_digging_tool(snapshot)
                    or withdrawable_digger_missing
                ):
                    page = tuple(
                        (item.letter, item.name, item.tval, item.sval)
                        for item in store.items
                    )
                    if page not in self._home_digger_seen_pages:
                        self._home_digger_seen_pages.add(page)
                        self.last_reason = (
                            "home:seek-treasure-detection-page"
                            if required_scrolls_missing
                            else "home:seek-digging-tool-page"
                        )
                        return " "
                    home_pass_charge.note_filed(
                        self, home_pass_charge.DETECTION if required_scrolls_missing
                        else home_pass_charge.DIGGER)
                    self._home_digger_seen_pages.clear()
                    self._home_digger_withdraw_pending = False
                    self._set_town_store_attempted(STORE_HOME, snapshot.turn, "digger-withdraw-complete")
                    self.last_reason = (
                        "home:no-treasure-detection"
                        if required_scrolls_missing
                        else "home:no-digging-tool"
                    )
                    return LEAVE_STORE_KEY

                self._home_digger_seen_pages.clear()
                catalog_work_pending = (
                    plays_as_warrior(snapshot.player.class_id)
                    and (
                        not self._equipment_catalog.home_scan_complete
                        or self._has_actionable_incomplete_home_item(snapshot)
                    )
                    and bool(self._equipment_catalog.items)
                )
                disposal_work_pending = self._home_disposal_pass
                if catalog_work_pending or disposal_work_pending:
                    # The town router entered Home to finish the equipment
                    # catalog or idle-consumable disposal pass. Mining supplies
                    # being complete does not satisfy either separate owner:
                    # fall through to the normal Home page processor instead of
                    # escaping and immediately routing back through the door
                    # forever.
                    pass
                else:
                    # This Home stop is complete for the current town visit.
                    # Without the latch, the errand plan keeps its pinned Home
                    # stop and walks straight back through the door after Escape.
                    self._report_town_stop_pass(
                        snapshot, STORE_HOME, goal_satisfied=True
                    )
                    self._set_town_store_attempted(STORE_HOME, snapshot.turn, "home-stop-complete")
                    self.last_reason = "home:leave-with-mining-supplies"
                    return LEAVE_STORE_KEY

            # High-level spellbooks are sale loot, not Home reserves. Older
            # runs could deposit them before the sale rule existed, so recover
            # them during the normal Home page scan and hand them to the
            # realm-appropriate shop routing. Leave immediately after a
            # withdrawal so the deposit pass cannot put the book straight back.
            if self._find_book_sale(snapshot) is not None:
                self.last_reason = "home:leave-with-book-sale"
                return LEAVE_STORE_KEY
            stored_book = next(
                (item for item in store.items if self._is_high_value_book(item)),
                None,
            )
            if stored_book is not None:
                self._home_pending_item = self._item_signature(stored_book)
                self.last_reason = "home:queue-book-sale-withdraw"
                return LEAVE_STORE_KEY

            deposit = self._find_home_deposit(snapshot)
            if deposit is not None and self._home_entry_operation_posted:
                return self._home_deposit_key(snapshot, deposit)

            if (
                self._equipped_weapon_high_grade(snapshot)
                # Stop pulling spares once the Weapon Smith is full this visit:
                # they could not be sold, and re-opening its sale route (below)
                # would only churn futile trips to a store with no room. This
                # also suppresses the route re-open, since the pop lives here.
                and STORE_WEAPON not in self._store_sale_refused
                # Never pull spares past the batch reserve: an unguarded pull
                # filled the pack to zero free every Home visit, and a full pack
                # blocks town departure (MIN_FREE_PACK_SLOTS).
                and PACK_CAPACITY - len(snapshot.inventory) > HOME_BATCH_RESERVED_SLOTS
            ):
                inferior = next(
                    (
                        it
                        for it in store.items
                        if self._weapon_is_inferior(it)
                        and pack_weight_answer.weight_addition_admitted(self, snapshot, it)
                        # Do not withdraw a spare the Weapon Smith already refused
                        # (it would clog the pack with something no sale can clear).
                        and display_signature(it) not in self._unsellable_items
                    ),
                    None,
                )
                if inferior is not None:
                    # Pull a stored good/average spare weapon back out (no pending
                    # processing) so it can be sold at the Weapon Smith; the
                    # deposit filter keeps it from being re-stored on the way.
                    # Re-open the Weapon Smith sale route for this freshly withdrawn
                    # spare. Without it, a second Home visit that pulls a new batch
                    # after the smith was already visited leaves the pack clogged
                    # with unsold weapons (STORE_WEAPON stays latched until
                    # STORE_RETRY_TURNS) and town departure stalls until self-stop.
                    self._town_store_attempted.pop(STORE_WEAPON, None)
                    self._home_pending_item = self._item_signature(inferior)
                    self.last_reason = "home:queue-inferior-weapon-withdraw"
                    return LEAVE_STORE_KEY

            candidate = self._find_home_candidate(snapshot)
            if candidate is not None:
                needs_normal = (
                    not candidate.known
                    and candidate.pseudo_feeling != "average"
                )
                needs_full = (
                    candidate.known
                    and self._identification_flow_candidate(candidate)
                )
                if needs_normal and self._carried_identification_source(
                    snapshot,
                    full=False,
                    reservation_target=self._item_signature(candidate),
                ) is None:
                    signature = self._item_signature(candidate)
                    self._request_identification("normal")
                    self._identification_candidate = signature
                    self._reserve_next_identification_source(
                        snapshot, signature, full=False
                    )
                    self._home_candidate_waiting = True
                    self.last_reason = "home:need-identify"
                    return LEAVE_STORE_KEY
                if needs_full and self._carried_identification_source(
                    snapshot,
                    full=True,
                    reservation_target=self._item_signature(candidate),
                ) is None:
                    signature = self._item_signature(candidate)
                    self._unbuyable_full_identify_sigs.add(signature)
                    self._request_identification("full")
                    self._identification_candidate = signature
                    self._reserve_next_identification_source(
                        snapshot, signature, full=True
                    )
                    self._home_candidate_waiting = True
                    self.last_reason = "home:need-full-identify"
                    return LEAVE_STORE_KEY

                free_slots = PACK_CAPACITY - len(snapshot.inventory)
                # A take the admission refuses (home_take_admission) is deferred for the
                # visit like a take the pack cannot hold: queued, the executor would refuse
                # and release it and this pass would queue it again (n1-a life-545).
                refused = home_take_admission.refusal(self, snapshot, candidate)
                if free_slots <= HOME_BATCH_RESERVED_SLOTS or refused is not None:
                    # This candidate cannot be withdrawn until carried gear is
                    # identified/sold/deposited.  Keeping candidate_waiting set
                    # makes Home outrank those space-making errands and creates
                    # an enter/leave loop on the same full pack. Defer only this
                    # signature for the town visit and release its identify
                    # request so carried candidates can be processed first.
                    signature = self._item_signature(candidate)
                    self._defer_home_item(signature, "home-equipment-processing-deferred")
                    self._release_identification_source_reservation(signature)
                    if same_memory(self._identification_candidate, signature):
                        self._identification_candidate = None
                    self._identification_need = None
                    self._home_candidate_waiting = False
                    self.last_reason = ("home:defer-capacity" if refused is None
                                        else "home:defer-take-refused")
                    return LEAVE_STORE_KEY

                signature = self._item_signature(candidate)
                self._home_pending_batch.append(signature)
                self._home_candidate_waiting = False
                self.last_reason = "home:queue-batch-withdraw"
                return LEAVE_STORE_KEY

            if (
                self._home_pending_batch
                and PACK_CAPACITY - len(snapshot.inventory)
                <= HOME_BATCH_RESERVED_SLOTS
            ):
                self._home_candidate_waiting = False
                self.last_reason = "home:leave-with-batch"
                return LEAVE_STORE_KEY

            page = tuple(
                (item.letter, item.name, item.tval, item.sval)
                for item in store.items
            )

            self._home_processing_seen_pages.clear()
            self._home_candidate_waiting = False
            self._report_town_stop_pass(
                snapshot,
                STORE_HOME,
                goal_satisfied=self._equipment_catalog.home_scan_complete,
            )
            self.last_reason = (
                "home:leave-with-batch"
                if self._home_pending_batch
                else "home:processing-complete"
            )
            return LEAVE_STORE_KEY

        # An in-store entry that has already operated buys before it starts
        # a new optional sale while the page shows a departure-blocking
        # purchase (as _in_store_selection does): the sales must not spend
        # the entry's existing operation budget first.  A sale already in
        # progress completes first; the purchase order is _next_purchase's.
        entry_ledger = getattr(self, "_in_store_entry_ledger", None)
        if (entry_ledger is not None and entry_ledger.get("ops", 0) > 0
                and self._batch_sell_pending is None
                and self._departure_blocking_page_purchase(snapshot) is not None):
            purchase = next_purchase_key(self, snapshot)
            if purchase is not None or self.last_reason == "shop:purchase-deferred":
                return purchase

        batch_key = self._batch_sell_key(snapshot)
        if batch_key is not None:
            # A sale that cannot bind its inscription, or whose inscribed item
            # another owner reserved on the next page (n1-a life-476 2026-11-04
            # 02:30: an equipment plan took the tagged ring), has no operation
            # to finish. Let the purchase owner use this already observed shelf.
            if batch_key == "" and self._batch_sell_pending is None:
                purchase = next_purchase_key(self, snapshot)
                if purchase is not None or self.last_reason == "shop:purchase-deferred":
                    return purchase
            return past_unbindable_sale(self, snapshot, batch_key)

        organization = self._find_town_organization_surplus(snapshot)
        ordinary_sale = self._find_book_sale(snapshot, store.store_type)
        if ordinary_sale is None and store.store_type == STORE_ALCHEMIST:
            ordinary_sale = self._find_low_level_sale(snapshot)
        if ordinary_sale is None and store.store_type == STORE_MAGIC:
            ordinary_sale = self._find_device_sale(snapshot)
        if ordinary_sale is None and store.store_type == STORE_WEAPON:
            ordinary_sale = self._find_weapon_sale(snapshot)
        if ordinary_sale is None and store.store_type == STORE_GENERAL:
            ordinary_sale = self._find_light_sale(snapshot)
        if (
            organization is not None
            and ordinary_sale is None
            and self._next_purchase(snapshot) is None
            and self._store_accepts_sale(store.store_type, organization)
            and store.store_type
            == self._town_organization_sale_store(snapshot, organization)
        ):
            return self._store_sell_key(
                snapshot, organization, "shop:sell-town-surplus"
            )

        book_sale = self._find_book_sale(snapshot, store.store_type)
        if book_sale is not None:
            return self._store_sell_key(
                snapshot, book_sale, "shop:sell-high-value-book",
                rejected_reason="shop:unsellable-book-leave",
            )

        if store.store_type == STORE_ALCHEMIST:
            sale = self._find_low_level_sale(snapshot)
            if sale is not None:
                return self._store_sell_key(
                    snapshot, sale, "shop:sell-low-value-consumable"
                )

        if store.store_type == STORE_MAGIC:
            sale = self._find_device_sale(snapshot)
            if sale is not None:
                if (
                    self._home_identify_staff_sale_pending
                    and sale.tval == TVAL_STAFF
                    and sale.sval == SV_STAFF_IDENTIFY
                ):
                    self._home_identify_staff_sale_pending = False
                    self._home_identify_staff_sold_this_magic_visit = True
                    self._rearm_town_store_for_new_work(STORE_HOME)
                return self._store_sell_key(
                    snapshot, sale, "shop:sell-device",
                    rejected_reason="shop:unsellable-device-leave",
                )

        if store.store_type == STORE_WEAPON:
            sale = self._find_weapon_sale(snapshot)
            if sale is not None:
                reason = (
                    "shop:sell-no-teleport-weapon"
                    if self._blocks_teleport(sale)
                    else "shop:sell-inferior-weapon"
                )
                return self._store_sell_key(
                    snapshot, sale, reason,
                    rejected_reason="shop:unsellable-weapon-leave",
                )

        if store.store_type == STORE_GENERAL:
            if snapshot.player.food_type == FOOD_TYPE_MANA:
                sale = self._first_item(
                    snapshot,
                    lambda item: item.tval == TVAL_FOOD
                    and self._store_accepts_sale(STORE_GENERAL, item)
                    and self._retention_surplus(snapshot, item) > 0
                    and self._item_signature(item) not in self._unsellable_items,
                )
                if sale is not None:
                    return self._store_sell_key(
                        snapshot, sale, "shop:sell-mana-race-food"
                    )
            sale = self._find_light_sale(snapshot)
            if sale is not None:
                reason = (
                    "shop:sell-surplus-torches"
                    if sale.is_torch
                    else "shop:sell-spare-lantern"
                )
                return self._store_sell_key(
                    snapshot, sale, reason,
                    rejected_reason="shop:unsellable-light-leave",
                )

        previous_commit_mode = getattr(self, "_shop_selection_commits", False)
        self._shop_selection_commits = True
        try:
            item = self._next_purchase(snapshot)
        finally:
            self._shop_selection_commits = previous_commit_mode
        if item is not None:
            matches = self._matching_live_purchase_rungs(snapshot, item)
            selection = PurchaseSelection(
                matches[0] if matches else None, item, store.store_type,
                PurchaseContext(snapshot), self._purchase_quantity(snapshot, item),
            )
            return self._shop_purchase_key(snapshot, selection)
        if self._purchase_churn_rows(snapshot):
            self.last_reason = "shop:sell-rebuy-churn-defect"
            return LEAVE_STORE_KEY
        self._store_buy_inflight = None
        self._last_buy_sig = None
        self._last_buy_progress_sig = None
        self._store_buy_no_progress_count = 0
        sale_progress.end(self, stuck=True)
        self._store_stuck_count = 0
        # A purchase that only yields to the slot recovery is still owed on
        # this shelf: the latch would end the store for the visit.
        if not acquisition_waits(self, snapshot):
            self._set_town_store_attempted(store.store_type, snapshot.turn, "shop-observed-complete")
        if store.store_type == STORE_ALCHEMIST and self._find_low_level_sale(snapshot) is None:
            self._sell_scavenged_consumables = False
            if self._fundraising_mode == "scavenge" and snapshot.in_town:
                self._fundraising_mode = "prepare"
                # Re-check the latched stores only when the scavenge pass
                # actually raised gold — that is what could have changed their
                # verdict. A blanket clear with UNCHANGED gold re-routed the
                # bot into the same out-of-stock stores forever: the
                # Alchemist<->Magic travel ping-pong, invisible to the loop
                # guard because store snapshots reset it and travel keeps the
                # position moving.
                if snapshot.player.gold > self._scavenge_entry_gold:
                    self._town_store_attempted.clear()
        if (
            snapshot.player.class_id < 0
            and store.store_type == STORE_GENERAL
            and not self._owns_lantern(snapshot)
        ):
            self._shopping_abandoned = True
        self.last_reason = "shop:leave"
        return LEAVE_STORE_KEY

    @claims(ClaimOwner.SHOP_BUY)
    def _shop_purchase_key(self, snapshot: Snapshot, selection: PurchaseSelection,
                           *, source: str | None = None) -> str | None:
        """The buy key of ``selection``; ``source`` names the selector that chose it for the
        purchase-source journal (None: the branch ``_next_purchase`` answered from)."""
        item = selection.item
        store = snapshot.store
        if store is None or selection.supplier != store.store_type:
            return None
        if self._defer_town_errand("shop-buy", "purchase"):
            self.last_reason = "shop:purchase-deferred"
            return None
        live_matches = self._matching_live_purchase_rungs(snapshot, item)
        if not live_matches:
            self._shop_selector_diagnostics["purchase_provenance"] = (
                "unmatched-fail-open"
            )
        home_gate = self._purchase_has_fresh_home_absence(snapshot, item)
        if home_gate is not ProcurementHomeGate.ALLOW_PURCHASE:
            if home_gate is ProcurementHomeGate.BLOCKED:
                self._publish_purchase_home_block()
                return WAIT_KEY
            home_first_signature = (
                "home-first-purchase",
                store.store_type,
                *self._item_signature(item),
            )
            if (
                home_first_signature
                not in self._town_visit_ledger.rearmed_work_signatures
            ):
                self._town_visit_ledger.rearmed_work_signatures.add(
                    home_first_signature
                )
                self._rearm_town_store_for_new_work(
                    STORE_HOME, release_visit_bound=True
                )
                self.last_reason = "shop:home-first-before-purchase"
                return LEAVE_STORE_KEY
        signature = self._item_signature(item)
        # Bail out of a purchase that never takes effect. A registered buy
        # drops our gold (so the signature changes and the counter resets);
        # if we keep asking to buy the same item at the same gold, the macro
        # is not landing (e.g. an out-of-page letter, or a flushed prompt key)
        # and there is no loop-detector inside a store to save us.
        sig = (item.letter, snapshot.player.gold)
        if sig == self._last_buy_sig:
            self._store_stuck_count += 1
        else:
            self._last_buy_sig = sig
            self._store_stuck_count = 0
        if self._store_stuck_count >= STORE_STUCK_LIMIT:
            self._shopping_abandoned = True
            self._set_town_store_attempted(store.store_type, snapshot.turn, "buy-stuck-leave")
            self._store_stuck_count = 0
            self._last_buy_sig = None
            self.last_reason = "shop:stuck-leave"
            return LEAVE_STORE_KEY
        remaining = self._purchase_quantity(snapshot, item)
        progress_sig = (item.letter, remaining, snapshot.player.gold)
        if self._last_buy_progress_sig is not None:
            old_letter, old_remaining, old_gold = self._last_buy_progress_sig
            if (
                item.letter == old_letter
                and remaining == old_remaining
                and snapshot.player.gold < old_gold
            ):
                self._store_buy_no_progress_count += 1
            elif item.letter != old_letter or remaining != old_remaining:
                self._store_buy_no_progress_count = 0
        self._last_buy_progress_sig = progress_sig
        if self._store_buy_no_progress_count >= STORE_STUCK_LIMIT:
            self._shopping_abandoned = True
            self._set_town_store_attempted(store.store_type, snapshot.turn, "buy-no-progress")
            self._store_buy_no_progress_count = 0
            self._last_buy_progress_sig = None
            self.last_reason = "shop:defective-target-leave"
            return LEAVE_STORE_KEY
        if item.is_lantern:
            self.last_reason = "shop:buy-lantern"
        elif item.is_oil:
            self.last_reason = "shop:buy-oil"
        elif item.is_recall_scroll:
            self.last_reason = "shop:buy-recall"
        elif item.is_teleport_scroll:
            self.last_reason = "shop:buy-teleport"
        elif item.tval == TVAL_POTION and item.sval == SV_POTION_CURE_CRITICAL:
            self.last_reason = "shop:buy-cure-critical"
        elif item.tval == TVAL_POTION and item.sval == SV_POTION_SPEED:
            self.last_reason = "shop:buy-speed"
        elif item.tval == TVAL_POTION and item.sval == SV_POTION_HEALING:
            self.last_reason = "shop:buy-healing"
        elif item.is_treasure_detection_scroll:
            self.last_reason = "shop:buy-treasure-detection"
        elif item.is_digging_tool:
            fallback_purchase = self._digger_buy_fallback_available(snapshot)
            self.last_reason = (
                "shop:buy-digging-tool:home-withdraw-failed-fallback"
                if fallback_purchase
                else "shop:buy-digging-tool"
            )
        elif item.is_ammo:
            self.last_reason = "shop:buy-ammo"
        elif item.tval == TVAL_LITE and item.sval == SV_LITE_TORCH:
            self.last_reason = "shop:buy-torch"
        elif item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_IDENTIFY:
            self.last_reason = "shop:buy-identify"
        elif item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_IDENTIFY:
            self.last_reason = "shop:buy-star-identify"
        elif item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_REMOVE_CURSE:
            self.last_reason = "shop:buy-remove-curse"
        elif item.tval == TVAL_SCROLL and item.sval == SV_SCROLL_STAR_REMOVE_CURSE:
            if (
                self._required_remove_curse_kind(snapshot) is None
                and self._star_remove_curse_reserve_purchase_needed(snapshot)
            ):
                self._star_remove_curse_reserve_deposit_pending = True
                signature = self._item_signature(item)
                self._star_remove_curse_reserve_buy_inflight = (
                    signature,
                    self._inventory_signature_count(snapshot, signature),
                )
            self.last_reason = "shop:buy-star-remove-curse"
        elif (
            item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_ENCHANT_WEAPON_TO_HIT
        ):
            self.last_reason = "shop:buy-enchant-tohit"
        elif (
            item.tval == TVAL_SCROLL
            and item.sval == SV_SCROLL_ENCHANT_WEAPON_TO_DAM
        ):
            self.last_reason = "shop:buy-enchant-todam"
        elif (
            snapshot.player.food_type == FOOD_TYPE_MANA
            and item.tval in {TVAL_WAND, TVAL_STAFF}
        ):
            self.last_reason = "shop:buy-device-food"
        else:
            self.last_reason = "shop:buy-food"
        quantity = remaining
        # Unlike a speculative sell, this purchase names a ware from the
        # current emitted store page and _next_purchase has rechecked its
        # price/quantity.  Thus 'p' has a live selectable precondition; the
        # remaining Returns are prompt defaults and a final confirmation,
        # not an unchecked tail after a possibly unsupported command.
        suffix = f"{quantity}\r\r" if item.count > 1 else BUY_CONFIRM_SUFFIX
        self._store_buy_inflight = (
            store.store_type,
            signature,
            self._inventory_signature_count(snapshot, signature),
            snapshot.player.gold,
            0,
            self._decision_sequence,
        )
        if store.store_type == STORE_MAGIC and item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY:
            self._magic_staff_buy_watch = (
                self._decision_sequence, item.charges,
                sum(carried.count for carried in snapshot.inventory
                    if carried.tval == TVAL_STAFF and carried.sval == SV_STAFF_IDENTIFY
                    and carried.charges == item.charges),
            )
        if item.is_digging_tool and fallback_purchase:
            self._digger_fallback_bought_this_visit = True
        key = store_item_key(self, snapshot, "buy", item, "shop-buy", quantity=quantity)
        # Review 2026-11-23 (b)-6 「数を見てから一本化する」: record only.
        purchase_source_journal.record(self, snapshot, item, key, source=source,
                                       match=selection.match, quantity=quantity)
        return key


    def _router_plan_stop_families(
        self, store_type: int | None, *, plan=None,
    ) -> frozenset[str]:
        """S3 operation families whose filed need the current stop serves.

        Quest producers are outside the S3 town family set; their shop
        operations are recorded as shop-buy, with the quest category retained
        separately in the plan's need_categories.
        """
        shop_buy_categories = {
            "stat-restore", "experience-restore", "experience-restore-check",
            "fundraising-digger", "fundraising-detection", "fundraising-food",
            "mining-detection", "mining-digger", "fundraising-light",
            "fundraising-oil", "identification-source", "recall", "teleport",
            "cure-critical", "oil", "food", "quest-throwing-items",
            "quest-ranged-kit", "quest-scrolls", "quest-carry", "quest-speed",
            "quest-healing", "light", "identify-staff", "ammo", heroism_potion.CATEGORY,
            realm_spell_book.CATEGORY,
            trap_detection_scrolls.CATEGORY,
            angband_finale.CATEGORY,
            "throwing-torches", "remove-curse", "home-star-remove-curse-stock",
            "star-remove-curse", "launcher-enchant", "black-market",
            "ability-gear", launcher_upgrade.CATEGORY,
        }
        home_errand_categories = {
            "experience-potion-home", quest_optional_carry.CATEGORY, "identification-withdrawal",
            finale_prep.CATEGORY,
            "fundraising-kit", "stored-detection", "stored-digger",
            "ammo-home-first", "home-star-remove-curse-use",
            "home-star-remove-curse-check",
        }
        plan = self._town_errand_plan if plan is None else plan
        if plan is None:
            return frozenset()
        if store_type is None and plan.index < len(plan.stops):
            store_type = plan.stops[plan.index]
        categories = set(plan.need_categories.get(store_type, ()))
        if not categories:
            return frozenset()
        families = set()
        for category in categories:
            if category.startswith("calibration-"):
                families.add("calibration")
            elif category.startswith("equipment-") or category == "quest-launcher":
                families.add("equipment-txn")
            elif category in home_errand_categories:
                families.add("home-errand")
            elif category.startswith("experience-"):
                families.add("shop-buy")
            elif category.startswith("identification-"):
                families.add("home-errand" if store_type == STORE_HOME else "shop-buy")
            elif category in {"deposit", "weight-overload", "space-deposit", "equipment-catalog"}:
                families.add("home-visit")
            elif category.endswith("-sale") or category == "organization-sale":
                families.add("shop-sell")
            elif category in shop_buy_categories:
                families.add("shop-buy")
            else:
                return frozenset()
        return frozenset(families)

    def _router_plan_stop_family(self, store_type: int | None) -> str | None:
        families = self._router_plan_stop_families(store_type)
        return next(iter(families)) if len(families) == 1 else None

    def _store_observed_unavailable(self, store_type: int, requester: str | None,
                                    router_plan_stop: bool, snapshot: Snapshot | None = None) -> bool:
        """Whether this visit already settled ``store_type``'s shelf as offering nothing.

        MAINTAINABILITY.md rule 2.  ``_resolve_observed_uncomposable_stop`` records a shop whose
        observed page composed no operation (``nonhome_attempted_without_effect``) and releases
        it once the game shows a different state (``_refresh_nonhome_effect_refusals``) or a
        restock pops it.  The town plan's router already skips such a shop; a producer naming
        its own shop must too, or the next outside board walks back in and the in-store step
        leaves again (n1-a life-545 2026-11-27 12:54: the pack-headroom pass re-entered the
        Magic shop 17 times for a staff sale the shop page refused, until
        town:blocked:stage-deadline:buy).  The claim is settled for this visit, recorded here,
        and retried on a changed board or a later visit.

        The shop's last page this restock window (``_shelf_evidence_entry``: the composer's own
        dry run, ``_next_purchase`` and the sale candidates on that page at this board's gold and
        pack) is the same answer: a page that composes nothing is not walked into again by a
        producer naming its shop, as the router already skips it (``_shelf_evidence_skips_need``).
        n1-b life-422 2026-11-28 23:30: the light restore (requester survival) named the General
        Store 44 times while its page composed nothing, until town:blocked:stage-deadline:buy.
        """
        reason = None
        if self._store_settled_for_visit(store_type, snapshot):
            # Every route, the town plan's own stop too: the plan's stop walked back into a
            # settled shop while the settlement was only the plan-exempt ledger below (n1-b
            # life-424 2026-11-29 21:14-21:22, the Temple and the Alchemist 547 rounds).  The
            # Home too (``_note_home_entry``).
            reason = "observed-without-operation"
        elif store_settlement.settled(self, snapshot, store_type, store_settlement.purpose_of(requester)):
            # A page left without an operation for this purpose at this gold and pack, the
            # town plan's stop too (class C6, n1-a life-546 2026-12-01: the Weaponsmith).
            reason = f"settled-for-{store_settlement.purpose_of(requester)}"
        elif store_type == STORE_HOME or router_plan_stop:
            return False
        elif store_type in self._town_visit_ledger.nonhome_attempted_without_effect:
            reason = "observed-operation-uncomposable"
        elif (snapshot is not None and requester not in SHELF_READING_REQUESTERS
                # The relief's taken ware walking to its buyer: its sale is not the page's.
                and not home_full_relief.selling_at(self, store_type)):
            entry = self._in_store_best_effort(
                "_shelf_evidence_entry", snapshot, store_type, requester or "producer")
            if entry is not None and entry["absent"]:
                reason = f"shelf-evidence:{entry['cause']}"
        if reason is None:
            return False
        self._shop_selector_diagnostics["observed_unavailable"] = {
            "store_type": store_type,
            "requester": requester,
            "reason": reason,
            "decision_sequence": self._decision_sequence,
        }
        return True

    def _note_observed_without_operation(self, snapshot: Snapshot) -> None:
        """Count an observe-and-leave of this shop at the same gold, pack and drained abilities; at
        ``OBSERVED_WITHOUT_OPERATION_LIMIT`` rounds the shop is settled for this visit as an
        observed page composing nothing (``nonhome_attempted_without_effect``, released when the
        game shows a different state), so no producer walks in again and the plan goes on
        (MAINTAINABILITY.md rule 2: the alternation ends without a stop)."""
        store = snapshot.store
        if store is None or store.store_type == STORE_HOME:
            return
        ledger = self._town_visit_ledger
        rounds = ledger.observed_without_operation
        # The drained abilities are part of the state: a restore potion fetched from the Home
        # and quaffed between two rounds leaves the gold and the pack as they were, yet the
        # shelf's answer moves on to the next rung.  n1-c life-247 2026-12-23 12:12: the
        # Alchemist's Wisdom and then Charisma restores went Home first, the second round read
        # as fruitless, the shop settled with ten Teleportation scrolls of the finale's 40
        # unbought and the town stopped on town:blocked:finale-supplies-short.
        pack = (snapshot.player.gold, tuple(repr(item) for item in snapshot.inventory),
                tuple(snapshot.player.drained_stats))
        previous = rounds.get(store.store_type)
        count = previous[1] + 1 if previous is not None and previous[0] == pack else 1
        rounds[store.store_type] = (pack, count)
        if count >= OBSERVED_WITHOUT_OPERATION_LIMIT:
            # Settled in its own ledger, not the message-released refusal
            # (``nonhome_attempted_without_effect``): a new message on the next board released
            # that one, and the town plan's stop never read it (n1-b life-424 2026-11-29).
            ledger.observed_settled[store.store_type] = (
                snapshot.player.gold, snapshot.turn, free_slots(snapshot))
            print(f"<observed-without-operation> store={store.store_type} rounds={count} "
                  "settled for this visit", flush=True)

    @staticmethod
    def _home_entry_state(snapshot: Snapshot) -> tuple[int, tuple[str, ...], tuple[object, ...]]:
        """The (gold, pack, Home listing) of an open Home page: what a Home operation changes."""
        store = snapshot.store
        return (snapshot.player.gold, tuple(repr(item) for item in snapshot.inventory),
                (store.stock_num, store.page_top, tuple(repr(item) for item in store.items)))

    def _note_home_entry(self, snapshot: Snapshot) -> None:
        """Count the Home's entries at one (gold, pack, Home listing); at
        ``OBSERVED_WITHOUT_OPERATION_LIMIT`` entries in a row the Home is settled for this visit
        (``_store_settled_for_visit``), as a shop is by its observe-and-leave rounds.

        The second entry at the same state proves the visit before it changed nothing, so the
        visit it opens is the last one at that state: it runs as any other, and every route that
        would walk back in reads the settlement after it (MAINTAINABILITY.md rule 2).  A change
        of the gold, the pack or the listing on an open Home page (an operation took effect)
        ends the count.  n1-a life-537 2026-11-25 23:09 (a refused ammo take, '9' off the
        entrance and '1' back on 26 times) and n1-a life-545 2026-11-27 03:11 (a refused staff
        take, home:leave-for-pending-withdraw 34 times) entered the Home at one state each time
        until town:blocked:stage-deadline:home; the shops' rule exempted the Home.

        An entry for a queued take no earlier entry at this state was for (``_untried_home_takes``)
        is that take's first, not counted: the takes tried are kept with the count, so each take
        gets one."""
        ledger = self._town_visit_ledger
        store = snapshot.store
        if store is None or store.store_type != STORE_HOME:
            if store is None:
                ledger.home_page_open = False
            return
        rounds = ledger.observed_without_operation
        previous = rounds.get(STORE_HOME)
        state = self._home_entry_state(snapshot)
        if ledger.home_page_open:
            if previous is not None and self._home_state_changed(previous[0], state):
                rounds.pop(STORE_HOME, None)
            return
        ledger.home_page_open = True
        same = previous is not None and previous[0] == state
        untried = self._untried_home_takes(previous) if same else frozenset(self._queued_home_takes())
        count = previous[1] + (not untried) if same else 1
        rounds[STORE_HOME] = (state, count, untried.union(*previous[2:]) if same else untried)
        if count >= OBSERVED_WITHOUT_OPERATION_LIMIT:
            print(f"<observed-without-operation> store={STORE_HOME} entries={count} "
                  "settled for this visit after this entry", flush=True)

    def _queued_home_takes(self) -> tuple:
        """The takes queued for the next Home entry."""
        if not self._home_withdrawal_queued:
            return ()
        return tuple(signature for signature in (self._home_pending_item, *self._home_pending_batch)
                     if signature is not None)

    def _untried_home_takes(self, entered: tuple) -> frozenset:
        """The queued takes no entry of ``entered`` (``_note_home_entry``'s record at one state)
        was for: the queue is filed on the open page and the take made at the next entry, so the
        entries before it say nothing of it."""
        return frozenset(self._queued_home_takes()).difference(*entered[2:])

    @staticmethod
    def _home_state_changed(entry: tuple, state: tuple) -> bool:
        """Whether an open Home page shows a state other than the entry's: the gold, the pack,
        the Home's stock count, or another listing on the same page."""
        if entry[:2] != state[:2]:
            return True
        (entry_stock, entry_top, entry_items), (stock, top, items) = entry[2], state[2]
        return entry_stock != stock or (entry_top == top and entry_items != items)

    def _store_settled_for_visit(self, store_type: int, snapshot: Snapshot | None) -> bool:
        """Whether ``_note_observed_without_operation`` settled ``store_type`` for this visit.

        The one give-up answer every route reads (``_store_observed_unavailable``, the town
        plan's stop included, and the observed-shop continuation).  It is released only by what
        can change the page's answer: more gold than at the settlement, more free pack slots, or a
        shelf that can have turned over (STORE_RESTOCK_WAIT_TURNS since the settlement).

        The free slots: n1-b life-476 2026-12-29 14:10 came home hungry with 23 of 23 stacks and no
        food; the General Store's 99 Rations had no slot, two rounds settled the shop, the Home then
        took the pack to 19 stacks, and the visit stopped town:blocked:survival:food_ready beside a
        shelf whose every food fitted.

        The Home (``_note_home_entry``) has no restock: it is settled after its second entry at
        one state, not while its page is open (that visit runs), and not at a gold or pack that
        differs from that state.  The answer leaves the count as it is: a question about an
        assumed board (``_shelf_evidence_entry`` asks what a boundless purse would buy) is not
        the game showing another state; the next entry at another state restarts the count
        (``_note_home_entry``).  n1-b life-472 2026-12-24 06:13: that question released the
        settled Home on every outside board, and the visit re-entered it 21 times until
        town:blocked:stage-deadline:home."""
        ledger = self._town_visit_ledger
        if store_type == STORE_HOME:
            entered = ledger.observed_without_operation.get(STORE_HOME)
            if entered is None or entered[1] < OBSERVED_WITHOUT_OPERATION_LIMIT:
                return False
            if snapshot is None:
                return True
            if snapshot.store is not None and snapshot.store.store_type == STORE_HOME:
                return False
            if self._untried_home_takes(entered):
                # n1-a life-550 2026-12-27 10:02:39: the second entry queued the Potion of
                # Healing's take and left for it; settled, the Home refused the walk back while
                # the take kept every other stop waiting, the Alchemist's among them:
                # town:blocked:finale-supplies-short with 20,203 gold and two scrolls to buy.
                return False
            return (snapshot.player.gold, tuple(repr(item) for item in snapshot.inventory)) \
                == entered[0][:2]
        settled = ledger.observed_settled.get(store_type)
        if settled is None:
            return False
        gold, turn, *room = settled
        if snapshot is not None and room and free_slots(snapshot) > room[0]:
            # The record stays: at this room two fruitless rounds settle the shop again
            # (``_note_observed_without_operation``), so each settlement needs a freer pack.
            return False
        if snapshot is not None and (snapshot.player.gold > gold
                                     or snapshot.turn - turn >= STORE_RESTOCK_WAIT_TURNS):
            ledger.observed_settled.pop(store_type, None)
            ledger.observed_without_operation.pop(store_type, None)
            return False
        return True

    def _shopping_approach_step(
        self, snapshot: Snapshot, store_type: int | None = None,
        *, requester: str | None = None, router_plan_stop: bool = False,
        route_family: str | None = None,
    ) -> Position | None:
        if router_plan_stop and self._can_resume_magic_shelf(snapshot):
            if store_type not in (None, STORE_MAGIC):
                # A detector's alternate supplier is not a release of the saved
                # Magic operation. Its own transport/composer must settle first.
                return None
            store_type = STORE_MAGIC
        if router_plan_stop:
            requester = self._router_plan_stop_family(store_type)
        equipment_home_route = (
            self._equipment_transaction_session is not None
            and self._equipment_transaction_session.required_context == "home"
            and not self._town_store_blocked_under_applicable_bound(STORE_HOME, need="equipment-work")
            and self._home_unsatisfied_passes()
            < self._town_store_visit_limit(STORE_HOME)
        )
        if not snapshot.in_town or (
            self._town_blocked_reason is not None
            and self._town_blocked_reason != "repetition"
            and not equipment_home_route
        ):
            return None
        if self._shopping_stuck:
            # The failed store was recorded in _town_store_attempted when the
            # approach limit fired. This latch must not suppress the alternate
            # store (or the restock wait) selected on the following turn.
            self._shopping_stuck = False
        if store_type is None:
            store_type = self._next_required_store_type(snapshot)
        if store_type is None:
            return None
        if self._store_observed_unavailable(store_type, requester, router_plan_stop, snapshot):
            return None
        plan = self._town_errand_plan
        home_categories = (
            set(plan.need_categories.get(STORE_HOME, ()))
            if plan is not None else set()
        )
        if (
            store_type == STORE_HOME
            and "identification-withdrawal" in home_categories
            and home_categories <= {"identification-withdrawal"}
            and (
                not self._home_errand.active
                or self._home_errand.request is None
            )
            and not (
                self._home_withdrawal_queued
                and self._home_pending_item is not None
            )
            and not equipment_home_route
        ):
            # Keep the staged post-Alchemist stop in the disposable plan, but
            # do not turn it into movement until its requester has filed the
            # executor's exact withdrawal request. A later Home ammo take, or
            # an equipment session whose required context is Home, can own
            # the same stop even while this plan projection is stale: after
            # the identification withdrawal completed, the equipment owner
            # keeps that plan (its stop is already Home) and was refused here
            # as home-route-unavailable until home-route-repeat-terminal
            # (n1-a life-460 x2 and life-464, n1-c life-103, 2026-11-01/02).
            return None
        if store_type == STORE_HOME:
            if not self._ensure_home_visit_request(snapshot):
                self._set_town_store_attempted(STORE_HOME, snapshot.turn, "home-request-unavailable")
                self._shopping_approach_store_type = None
                self._release_claim_goal(
                    "shop-approach:home-request-unavailable",
                    self._shopping_approach_goal,
                    owners=CLAIM_ENTRANCE_OWNERS,
                )
                self._shopping_approach_goal = None
                return None
        if route_family == "detectors":
            from hengbot.town_terminal import (
                commit_refusal, may_take_board, visit_intended_terminal,
            )
            terminal = visit_intended_terminal(self, snapshot, store_type)
            if not may_take_board(self, "_shopping_approach_key", "detectors", snapshot, terminal):
                commit_refusal(self, snapshot, terminal)
                return None
        equipment_owner = (
            store_type == STORE_HOME
            and self._equipment_transaction_session is not None
        )
        arbiter = self._town_turn_arbiter
        if arbiter is None:
            arbiter = _new_town_turn_arbiter()
            self._town_turn_arbiter = arbiter
        requested_owner = (
            "equipment-transaction" if equipment_owner else "town-errand"
        )
        existing_visit = (
            arbiter.store_visit if hasattr(arbiter, "store_visit") else None
        )
        visit = arbiter.acquire_store_visit(
            store_type=store_type,
            owner=requested_owner,
            purpose=("equipment-work" if equipment_owner else "shopping"),
            opened_sequence=self._decision_sequence,
            opened_producer_family="store-router",
            opened_for_family=requester,
            close_visit=self._close_store_visit,
        )
        self._acquire_store_visit_attempt = {
            "acquire_store_visit_called": True,
            "requested_owner": requested_owner,
            "requested_store": store_type,
            "acquire_result": (
                "refused"
                if visit is None
                else "granted-existing"
                if visit is existing_visit
                else "granted-new"
            ),
        }
        if visit is None:
            return None
        if (
            store_type == STORE_HOME
            and self._town_visit_ledger.approach_fails[store_type]
            >= self._town_store_visit_limit(store_type)
        ):
            self._set_town_store_attempted(store_type, snapshot.turn, "approach-fails-limit")
            return None
        self._request_store_trip(
            store_type, requester,
            structure="router-plan-stop" if router_plan_stop else None,
        )
        if self._store_visit is not None:
            self._store_visit.request_structure = (
                "router-plan-stop" if router_plan_stop else None
            )
            if router_plan_stop:
                plan = self._town_errand_plan
                planned_families = (
                    getattr(plan, "requester_families", {}).get(store_type)
                    if plan is not None else None
                )
                self._store_visit.requester_families = (
                    getattr(self._store_visit, "requester_families", frozenset())
                    | (planned_families if planned_families is not None
                       else self._router_plan_stop_families(store_type))
                )
        if self._town_map_active(snapshot):
            self._shopping_approach_goal = self._town_map.store_position(store_type)
        if self._shopping_approach_goal is None:
            visible_goals = [
                grid.position
                for grid in snapshot.grids.values()
                if grid.store_number == store_type
            ]
            if visible_goals:
                self._shopping_approach_goal = min(
                    visible_goals,
                    key=lambda pos: snapshot.player.position.distance_to(pos),
                )
        mandatory_home_rescan = (
            store_type == STORE_HOME
            and plays_as_warrior(snapshot.player.class_id)
            and not self._equipment_catalog.home_scan_complete
            and bool(self._equipment_catalog.items)
        )
        here = snapshot.grid_at(snapshot.player.position)
        entrance_step_off = getattr(self, "_store_entrance_step_off", None)
        if (
            entrance_step_off is not None
            and (
                snapshot.turn != entrance_step_off[1]
                or snapshot.player.position != entrance_step_off[2]
            )
        ):
            self._store_entrance_step_off = None
        if here is not None and here.store_number == store_type:
            pending_store_transaction = (
                self._town_visit_ledger.pending_store_transaction
            )
            if (
                pending_store_transaction is not None
                and pending_store_transaction[0] == store_type
                and self._town_visit_ledger.pending_store_context_waits
                < STORE_STUCK_LIMIT
            ):
                # A null surface page at the unchanged entrance does not prove
                # that the preceding store command failed or that the visit
                # ended.  Wait for the confirming store generation.  The
                # visit ledger grants only the existing bounded retry window;
                # after it expires the ordinary step-off/re-entry path remains
                # available for genuinely outstanding NeedSpec work.
                self._town_visit_ledger.pending_store_context_waits += 1
                return snapshot.player.position
            # A player-turn snapshot is emitted on the entrance before the
            # queued SPECIAL_KEY_STORE opens the UI. Do not mistake that for a
            # completed store visit and immediately step back off the entrance.
            # A native town-travel command can also finish on the entrance
            # without queuing SPECIAL_KEY_STORE, however. Wait for one snapshot,
            # then step off and back on if the store still did not open.
            if (
                not self._last_snapshot_was_store
                and not self.last_reason.endswith(":await-entry")
            ):
                return snapshot.player.position
            # Standing on the store entrance in town (we just left it) — stepping
            # on it is what re-enters, so hop to an adjacent tile first, then the
            # next approach walks back on and opens the store.
            neighbors = self._walkable_neighbors(snapshot, snapshot.player.position)
            if neighbors:
                self._store_entrance_step_off = (
                    self._decision_sequence,
                    snapshot.turn,
                    snapshot.player.position,
                )
            return neighbors[0] if neighbors else None
        # NO _least_visited_neighbor oscillation-breakout here. Breaking out
        # toward the "least-visited" tile would march the bot to the town's edge
        # and across the border into the open wilderness (an out-of-depth Cyclops
        # killed a clvl-4 bot exactly this way). If the store is unreachable,
        # return None and let safer logic handle it rather than wandering outward.
        step = self._nearest_goal_step(snapshot, lambda g: g.store_number == store_type)
        if step is None and self._town_map_active(snapshot):
            # At night the store entrance is unlit, so it is absent from the emitted
            # grids and the flag-based scan above finds nothing. Route to the store's
            # remembered position from the static town map instead — the layout is
            # prior knowledge a returning player already has.
            step = self._town_map_goal_step(
                snapshot, self._town_map.store_position(store_type)
            )
        if step is None:
            # Zul's ground is MOUNTAIN (WALL + CAN_FLY): the floor index, the town map and
            # the game's travel have no route over it, a levitating player walks onto it.
            # n1-a life-546 (2026-12-13 20:56): landed at (64,1) from the global map, the
            # General Store's travel found no route twice and the walk toward the
            # synthetic goal below met a mountain (no-key-exhausted).
            goals = {grid.position for grid in snapshot.grids.values()
                     if grid.store_number == store_type}
            if self._town_map_active(snapshot):
                goals.add(self._town_map.store_position(store_type))
            goals.discard(None)
            step = zul_trip.levitated_step(self, snapshot, frozenset(goals))
        if (
            step is None
            and self._shopping_approach_goal is not None
            and snapshot.player.position.distance_to(self._shopping_approach_goal) >= 3
        ):
            # A freshly resumed bot can know the distant store landmark without
            # yet remembering the intervening floor. This synthetic step is
            # consumed by native store travel, not as a raw movement direction.
            step = self._shopping_approach_goal
        if step is None:
            return None
        # A few bounces on the way in are fine (the store is usually a tile or two
        # on), but a store approach that keeps oscillating WITHOUT arriving means the
        # entrance is effectively unreachable (blocked, or the static-map route and
        # the live grid disagree). After SHOP_APPROACH_STUCK_LIMIT such turns, give
        # up SHOPPING for this visit and let the recall dive with what we have —
        # before the loop guard fires. Never wander outward (we return the store
        # step until then, never a least-visited edge tile).
        return step

    def _stage_shopping_approach_key(
        self, snapshot: Snapshot, key: str | None, *, claim_family: str | None = None
    ) -> str | None:
        # For the town hold (S2a.1): the entrance this approach step heads for,
        # stamped with the family whose errand the router runs (rev 9.2 C).
        self._declare_reach(self._shopping_approach_goal, family=claim_family)
        goal = self._shopping_approach_goal
        family = claim_family or town_claim_family_of(self, self.last_reason)
        if goal is not None and key not in {None, ""}:
            self._offer_execution(
                key, producer=family,
                work_id=f"route:store:{goal.y},{goal.x}",
                next_step="route.resume",
                arguments=("store", (goal.y, goal.x)),
                expected_effect=f"arrive:{goal.y},{goal.x}",
                continuation="route.resume", budget_ref="town-travel",
            )
        elif goal is not None:
            work_id = f"route:store:{goal.y},{goal.x}"
            if key is None:
                self._offer_execution(
                    "None", producer=family, work_id=work_id,
                    state="releasing", cause="approach-step-unresolved",
                )
            else:
                self._offer_execution(
                    key, producer=family, work_id=work_id,
                    state="releasing", cause="approach-step-unresolved",
                )
        else:
            emitted_key = "None" if key is None else key
            self._offer_execution(
                emitted_key, producer=family,
                work_id=f"route:store-unresolved:{self._shopping_approach_store_type}",
                next_step="route.resolve-goal" if emitted_key else None,
                state="acting" if emitted_key else "releasing",
                cause=None if emitted_key else "approach-goal-unresolved",
                post_on_emit=False,
            )
        provenance = object()
        self._staged_shop_approach = (
            provenance,
            self._decision_sequence,
            self._shopping_approach_store_type,
            snapshot.player.position,
            key,
            self.last_reason,
        )
        # No step is no emission: str(None) would post the text "None".
        return None if key is None else _ShoppingApproachEmission(key, provenance)

    def _confirm_staged_shopping_approach(self, key: str) -> None:
        staged = getattr(self, "_staged_shop_approach", None)
        self._staged_shop_approach = None
        if staged is None:
            return
        provenance, sequence, store_type, origin, staged_key, reason = staged
        if (
            getattr(key, "approach_provenance", None) is provenance
            and key == staged_key
            and self.last_reason == reason
            and self._decision_sequence == sequence
            and store_type is not None
        ):
            self._pending_shop_approach = (store_type, origin)

    def _settle_shopping_approach(self, snapshot: Snapshot) -> None:
        pending = getattr(self, "_pending_shop_approach", None)
        if pending is None:
            return
        self._pending_shop_approach = None
        store_type, origin = pending
        if getattr(self, "_shop_approach_stuck_store", None) != store_type:
            self._shop_approach_stuck_count = 0
            self._shop_approach_stuck_store = store_type
            self._shop_approach_previous_origin = None

        position = snapshot.player.position
        here = snapshot.grid_at(position)
        arrived = (
            snapshot.store is not None
            and snapshot.store.store_type == store_type
        ) or (here is not None and here.store_number == store_type)
        if arrived:
            self._shop_approach_stuck_count = 0
            self._shop_approach_stuck_store = None
            self._shop_approach_previous_origin = None
            return

        if position == origin or position == getattr(
            self, "_shop_approach_previous_origin", None
        ):
            self._shop_approach_stuck_count += 1
        else:
            self._shop_approach_stuck_count = 0
        self._shop_approach_previous_origin = origin
        if self._shop_approach_stuck_count < SHOP_APPROACH_STUCK_LIMIT:
            return

        self._shop_approach_stuck_count = 0
        self._shop_approach_stuck_store = None
        self._shop_approach_previous_origin = None
        if store_type == STORE_HOME and self._outstanding_equipment_work():
            return
        self._shopping_stuck = True
        self._set_town_store_attempted(store_type, snapshot.turn, "shopping-stuck")
        self._town_visit_ledger.approach_fails[store_type] += 1

    def _home_relief_names_approach(self, writer_family: str, travel_reason: str) -> bool:
        """The approach of a full Home's relief is named ``shop:approach``.

        While the Home scan flag is up, a decision that already has a reason keeps
        it; only a walk left with none is named here.  n1-b life-319 2026-11-06
        walked to the Black Market unnamed after the browse refresh, under whose
        label the walk stopped at the executor.  A reason still standing from the
        previous decision is none of this decision's: n1-b life-333 2026-11-07
        03:27 walked back to Home after a gold pickup under the loot walk's
        "seek-loot", owned by misc with no locomotion in its progress, and misc
        retired three times in a burst.
        """
        # Only a label no town owner arbitrates (misc) is taken as inherited:
        # a Home scan's label standing from the previous decision still names
        # the relief's walk, as before.
        arbiter = getattr(self, "_town_turn_arbiter", None)
        inherited = (self.last_reason == getattr(self, "_decision_entry_reason", None)
                     and arbiter is not None
                     and arbiter.owner_for_reason(self.last_reason) == "misc")
        return (writer_family == "store-router" and travel_reason.startswith("shop:")
                and (relief_of(self) is not None or self._home_full_retry_deposits is not None)
                and (not self.last_reason or inherited
                     or not self._home_knowledge_scan_requested))

    @claims(ClaimOwner.STORE_ROUTER)
    def _shopping_approach_key(
        self, snapshot: Snapshot, step: Position, travel_reason: str
    ) -> str:
        """The store approach's key: ``_shopping_approach_answer``'s ``key``, unchanged.

        Every caller reads this one value as before: a key, or an empty answer (None or "")
        whether the approach yielded to the town's holder or found no route.  The typed answer
        is remembered for this decision (approach_answer.LAST); a stop named right after an
        empty answer asks approach_answer.note_stop to record who held the town (record only).
        """
        answer = self._shopping_approach_answer(snapshot, step, travel_reason)
        approach_answer.remember(self, answer, travel_reason)
        return answer.key

    @claims(ClaimOwner.STORE_ROUTER)
    def _shopping_approach_answer(
        self, snapshot: Snapshot, step: Position, travel_reason: str
    ) -> approach_answer.ApproachAnswer:
        """Ride native town travel toward the store, walking only as fallback.

        In the original-keyset travel point selector, shifted number-row symbols
        are direct store landmarks; ``.`` selects the landmark. ``n`` first
        declines Hengband's "continue previous travel?" prompt after an
        interrupted route. When there is no such prompt, point selection simply
        ignores that non-direction key. Native travel advances without waiting
        for a bot snapshot after every tile, which removes most town round-trip
        cost; an interruption mid-route is re-issued as long as it made
        progress (see _town_travel_key).

        The answer's kind (approach_answer): a key; yielded, to the board terminal that refused
        it, the town hold's holder, or the equipment transaction owning the relocation; or no
        route (every other empty step)."""
        # Record the route named by travel_reason, regardless of last_reason.
        writer_family = town_claim_family_of(self, travel_reason)
        # Direct restock/Home relief routes use the ladder's terminal too.
        if (writer_family == "detectors"
                or not self._town_gate_exempt(writer_family, travel_reason, snapshot)):
            from hengbot.town_terminal import (
                commit_refusal, may_take_board, shopping_intended_terminal,
                visit_intended_terminal,
            )
            terminal = (visit_intended_terminal(
                self, snapshot, self._shopping_approach_store_type)
                if writer_family == "detectors"
                else shopping_intended_terminal(self, snapshot))
            if not may_take_board(self, "_shopping_approach_key", writer_family,
                                  snapshot, terminal):
                return approach_answer.yielded(
                    commit_refusal(self, snapshot, terminal,
                                   rung_name="_shopping_approach_key"),
                    f"terminal:{terminal.terminal_id}")
        # Progress-invariant repairs use this route producer as detectors;
        # apply the same exemptions as the other town producer entry gates.
        deferred_before = len(getattr(self, "_decision_errand_deferred", ()) or ())
        if (not self._town_gate_exempt(writer_family, travel_reason, snapshot)
                and self._defer_town_errand(writer_family, "shopping-approach")):
            # The holder of the hold's verdict row (none for the family's own active bar).
            rows = (getattr(self, "_decision_errand_deferred", ()) or ())[deferred_before:]
            row = rows[-1] if rows else None
            return approach_answer.yielded(
                None,
                f"town-hold:{row['holder_family']}" if row is not None
                else f"town-hold:{writer_family}:active-bar",
                row["holder_claim_id"] if row is not None else None)
        if (
            writer_family != "survival"
            and self._equipment_transaction_owns_town_relocation(snapshot)
            and refuses_route(self, self._shopping_approach_store_type)
            and relief_of(self) is None
        ):
            # The owner refusing relocation must execute its own local work;
            # earlier identification and Home dispatch keep their priority.
            return approach_answer.yielded(equipment_route_key(self, snapshot),
                                           "equipment-txn:owns-relocation")
        entry_failed_here = (
            self._store_entry_failed_owner == self._shopping_approach_store_type
        )
        if not entry_failed_here:
            survival_home = (writer_family == "survival"
                             and self._shopping_approach_store_type == STORE_HOME
                             and snapshot.player.food_type == FOOD_TYPE_MANA
                             and snapshot.player.hungry)
            if self._shopping_approach_store_type == STORE_HOME and not survival_home:
                self._bind_catalogued_home_identification_withdrawal(snapshot)
            atomic_shop = (self._atomic_shop_transaction_key(snapshot)
                           if not self._can_resume_magic_shelf(snapshot)
                           or self._can_compose_shop_observation(snapshot) else None)
            if atomic_shop is not None:
                return approach_answer.answered(atomic_shop)
            atomic_withdrawal = (None if acquisition_waits(self, snapshot)
                                 and not self._home_full_relief_take_filed() else
                                 self._atomic_home_withdraw_key(snapshot, step))
            if atomic_withdrawal is not None:
                return approach_answer.answered(atomic_withdrawal)
            session = self._equipment_transaction_session
            action = session.current_action if session is not None else None
            if (self._shopping_approach_store_type == STORE_HOME
                    and self.last_reason == "home:await-fresh-knowledge"
                    and not self._home_knowledge_current
                    and (self._home_pending_item is not None or self._home_pending_batch)
                    and self._home_atomic_withdraw_pending is None
                    and self._home_atomic_deposit_pending is None
                    and not self._town_space_deposit_actionable(snapshot)
                    and action is None
                    and (session is None or session.pending_action is None)):
                # The composer refuses an unobserved address. Resolve that
                # prerequisite here instead of labelling fallback travel await.
                return approach_answer.answered(self._home_full_knowledge_key(snapshot))
            atomic_deposit = (None if survival_home else
                              self._atomic_home_deposit_key(snapshot, step))
            if atomic_deposit is not None:
                return approach_answer.answered(atomic_deposit)
            if (writer_family == "store-router"
                    and self._shopping_approach_store_type == STORE_HOME
                    and self._shopping_approach_goal == snapshot.player.position
                    and not self._home_knowledge_current
                    and (self._home_knowledge_scan_inflight
                         or self._home_knowledge_scan_epoch is not None)
                    and self._home_visit.request is not None
                    and self._home_visit.request.kind == HomeVisitKind.SCAN
                    and self._home_atomic_withdraw_pending is None
                    and self._home_atomic_deposit_pending is None
                    and not self._town_space_deposit_actionable(snapshot)
                    and action is None
                    and (session is None or session.pending_action is None)):
                # Only this catalogue route's redundant Home entry awaits the
                # posted scan. Other ladder producers have already had their turn.
                return approach_answer.answered(self._home_full_knowledge_key(snapshot))
            # This is one observed-uncomposable-stop rule with two entry
            # points: Home is observed through the ~9 knowledge scan and has
            # no _shop_observation, while ordinary shops must consume their
            # observed page inside _atomic_shop_transaction_key.
            if (
                self._shopping_approach_store_type == STORE_HOME
                and self._resolve_observed_uncomposable_stop(snapshot)
            ):
                self._offer_execution(
                    WAIT_KEY, producer="store-router",
                    work_id=f"home-stop:{self._shopping_approach_store_type}",
                    next_step="town-plan.resume",
                    expected_effect="home-stop-advanced",
                    post_on_emit=False,
                )
                return approach_answer.answered(WAIT_KEY)
        elif step == snapshot.player.position:
            neighbors = self._walkable_neighbors(snapshot, snapshot.player.position)
            self._declare_reach(self._shopping_approach_goal,
                                family="store-router")
            self.last_reason = "store:entry-failed-step-off"
            if not neighbors:
                self._offer_execution(
                    "", producer="store-router",
                    work_id=(f"store-entry-step-off:"
                             f"{self._shopping_approach_store_type}:"
                             f"{snapshot.player.position.y},"
                             f"{snapshot.player.position.x}"),
                    state="releasing", cause="no-walkable-step-off",
                )
            return approach_answer.answered((
                self._stage_shopping_approach_key(
                    snapshot, self._step_toward(snapshot, neighbors[0])
                )
                if neighbors else ""
            ))
        here = snapshot.grid_at(snapshot.player.position)
        if (
            step == snapshot.player.position
            and here is not None
            and here.store_number == self._shopping_approach_store_type
        ):
            self.last_reason = f"{travel_reason}:await-entry"
            self._store_entry_wait_owner = self._shopping_approach_store_type
            self._store_entry_wait_key = WAIT_KEY
            self._store_entry_wait_turn = None
            self._intentional_entrance_activation = True
            goal = self._shopping_approach_goal or snapshot.player.position
            self._offer_execution(
                WAIT_KEY, producer="store-router",
                work_id=f"store-entry:{self._shopping_approach_store_type}:{goal.y},{goal.x}",
                next_step="store.entry.observe",
                arguments=(self._shopping_approach_store_type, (goal.y, goal.x)),
                expected_effect="store-page-open",
                continuation="store.entry.observe",
                budget_ref="town-travel",
            )
            return approach_answer.answered(WAIT_KEY)
        if not self._has_light_equipped(snapshot):
            if self._home_relief_names_approach(writer_family, travel_reason):
                self.last_reason = "shop:approach"
            return approach_answer.answered(self._stage_shopping_approach_key(
                snapshot, approach_walk.walk_key(self, snapshot, step),
                claim_family=writer_family,
            ))
        goal = self._shopping_approach_goal
        clear_traveler = self._town_clear_traveler_key(snapshot, goal)
        if clear_traveler is not None:
            return approach_answer.answered(clear_traveler)
        store_type = self._shopping_approach_store_type
        # A store the game's travel cannot select (the Museum, an unknown number) is walked
        # to (policy_constants.town_travel_store_key; n1-a life-546 2026-12-01 14:33:51).
        store_travel = town_travel_store_key(store_type)
        if goal is None or store_travel is None:
            if self._home_relief_names_approach(writer_family, travel_reason):
                self.last_reason = "shop:approach"
            return approach_answer.answered(self._stage_shopping_approach_key(
                snapshot, approach_walk.walk_key(self, snapshot, step),
                claim_family=writer_family,
            ))
        # A leading Escape dismisses a lingering -more- or prompt before the
        # backtick opens native travel; at the command loop it is a harmless
        # no-op. Without it, the prompt can eat ` and leave (notably) % to open
        # the visuals screen instead of selecting a store travel point.
        travel = self._town_travel_key(
            snapshot,
            goal,
            store_travel,
            travel_reason,
        )
        if travel is not None:
            if not self._owner_may_select(snapshot, travel_reason):
                self._town_travel_fallback = goal
                self._release_claim_goal("town-travel:owner-yielded", goal, owners=CLAIM_ENTRANCE_OWNERS)
                self._town_travel_state = None
                self.last_reason = "shop:approach"
                return approach_answer.answered(self._stage_shopping_approach_key(
                    snapshot, approach_walk.walk_key(self, snapshot, step)
                ))
            self._post_owner_expectation(
                snapshot, travel_reason, "position", "store_type"
            )
            # Native travel may perform the final movement onto the shop tile
            # itself. Own that possible entry exactly like the
            # disclosed one-step entrance path below: the next surface page is
            # the documented lagged observation, not permission to compose a
            # store command across the entry flush.
            self._store_entry_wait_owner = store_type
            self._store_entry_wait_key = travel
            self._store_entry_wait_turn = snapshot.turn
            if self._home_relief_names_approach(writer_family, travel_reason):
                self._declare_reach(self._shopping_approach_goal,
                                    family="store-router")
                self.last_reason = "shop:approach"
            return approach_answer.answered(travel)
        if self._home_relief_names_approach(writer_family, travel_reason):
            self.last_reason = "shop:approach"
        return approach_answer.answered(self._stage_shopping_approach_key(
            snapshot, approach_walk.walk_key(self, snapshot, step),
            claim_family=writer_family,
        ))

    def _can_compose_shop_observation(self, snapshot: Snapshot) -> bool:
        """Whether the latest observed ordinary-shop page is composable now."""
        observation = self._shop_observation
        if (
            observation is None
            or snapshot.store is not None
            or observation[0].store_type == STORE_HOME
        ):
            return False
        here = snapshot.grid_at(snapshot.player.position)
        return (
            here is not None
            and here.store_number == observation[0].store_type
            and observation[0].page_top in (None, 0)
        )

    def _can_resume_magic_shelf(self, snapshot: Snapshot) -> bool:
        """A selected Identify-staff shelf still owns its outside continuation."""
        observation = self._shop_observation
        visit = self._store_visit
        if (not snapshot.in_town or snapshot.store is not None
                or observation is None or observation[0].store_type != STORE_MAGIC
                or observation[0].page_top not in (None, 0)
                or visit is None or visit.store_type != STORE_MAGIC
                or visit.operation_posted or visit.operation_effect_observed):
            return False
        observed = replace(snapshot, store=observation[0])
        selection = self._in_store_selection(observed)
        if selection is None or selection.get("op") != "buy":
            return False
        row = next((row for row in observation[0].items
                    if row.letter == selection.get("letter")), None)
        return bool(row is not None and row.tval == TVAL_STAFF
                    and row.sval == SV_STAFF_IDENTIFY
                    and row.price * selection["quantity"] <= snapshot.player.gold)

    def _atomic_shop_transaction_key(self, snapshot: Snapshot) -> str | None:
        """Compose one transaction from the latest observed page, outside."""
        observation = self._shop_observation
        def offer_outcome(key: str | None, cause: str) -> None:
            family = town_claim_family_of(self, self.last_reason)
            if family not in {"shop-buy", "shop-sell", "store-router"}:
                family = "store-router"
            store_type = observation[0].store_type if observation else None
            work_id = f"shop-page:{store_type}:{self._decision_sequence}"
            if key is None:
                self._offer_execution_no_step(
                    producer=family, work_id=work_id, cause=cause,
                )
            else:
                self._offer_execution(
                    key, producer=family, work_id=work_id,
                    next_step="shop.page.observe", state="acting",
                    expected_effect="store-page-or-plan-advance",
                    continuation="town-plan.resume", post_on_emit=False,
                )
        if not self._can_compose_shop_observation(snapshot):
            if self._can_resume_magic_shelf(snapshot):
                # Displacement does not choose another supplier or grant a new
                # shelf/route identity. Only transport is legal away from Magic;
                # the checked composer still requires its entrance observation.
                step = self._shopping_approach_step(
                    snapshot, STORE_MAGIC, router_plan_stop=True,
                )
                if step is not None:
                    return self._shopping_approach_key(snapshot, step, "shop:travel")
            # Preserve the established malformed-page disposal at the same
            # composition boundary.  The predicate itself remains pure.
            if (
                observation is not None
                and snapshot.store is None
                and observation[0].store_type != STORE_HOME
                and snapshot.grid_at(snapshot.player.position) is not None
                and snapshot.grid_at(snapshot.player.position).store_number
                == observation[0].store_type
                and observation[0].page_top not in (None, 0)
            ):
                self._shop_observation = None
                self.last_reason = "shop:one-shot-page-not-zero"
            offer_outcome(None, "page-not-composable")
            return None
        # Bind the one-shot to the page that was actually observed, not the
        # mutable town-plan cursor.  The ordinary shop handler advances that
        # cursor while producing the observe-and-leave result; using it here
        # made the adjacent outside handoff reject the target store and travel
        # to the following stop without composing the purchase.
        store_type = observation[0].store_type
        observed_store, generation = observation
        # Store item letters are relative to page zero.  Ordinary shops reset
        # to that page on every entry, so a non-zero observation is stale or
        # malformed and must never be used to compose an atomic transaction.
        # Current inventory/gold are paired with exactly this latest page at
        # the composition boundary; no cached item candidate is trusted.
        reason_before_composition = self.last_reason
        # An in-store page whose ``_shop`` result was not an in-store
        # operation hands that result here, so the page is not run through
        # ``_shop`` twice (SOL-DESIGN-store-reentry-20261003 3.0/3.4).
        cached, inner = self._in_store_cached_shop(observation)
        if not cached:
            inner = self._shop(replace(snapshot, store=observed_store))
        if inner is None:
            # A held purchase legitimately has no command to compose. Keep the
            # observed page for the holder's continuation or a later purchase.
            offer_outcome(None, "purchase-deferred")
            return None
        if inner.startswith((BUY_KEY, SELL_KEY)):
            operation_key = inner + LEAVE_STORE_KEY
            key = WAIT_KEY
            self._shop_observation = None
            self._town_visit_ledger.pending_store_transaction = (
                observed_store.store_type,
                self._decision_sequence,
            )
            self._town_visit_ledger.pending_store_context_waits = 0
            self.last_reason = (
                "shop:one-shot-buy"
                if inner.startswith(BUY_KEY)
                else "shop:one-shot-sell"
            )
            operation_family = (
                "shop-buy" if inner.startswith(BUY_KEY) else "shop-sell"
            )
            # Selecting the purchase can advance the town plan and acquire
            # its next stop. The entry and tail still belong to this shelf.
            arbiter = self._town_turn_arbiter
            if arbiter is None:
                arbiter = _new_town_turn_arbiter()
                self._town_turn_arbiter = arbiter
            previous_visit = self._store_visit
            if (
                previous_visit is not None
                and previous_visit.phase == StoreVisitPhase.LEAVING
                and previous_visit.composed_key == LEAVE_STORE_KEY
                and not previous_visit.operation_posted
                and previous_visit.posted_turn is not None
                and snapshot.turn >= previous_visit.posted_turn
            ):
                # This composable outside page confirms the prior ESC left
                # the shop. Its old posted exit cannot bar this shelf's entry,
                # even when the town plan has already moved to another stop.
                self._close_store_visit("completed")
            visit = arbiter.acquire_store_visit(
                store_type=store_type, owner="shop-one-shot",
                purpose="observed-transaction",
                opened_sequence=self._decision_sequence,
                opened_producer_family=operation_family,
                opened_for_family=operation_family,
                close_visit=self._close_store_visit,
            )
            if visit is None:
                self.last_reason = "ownership:declaration-stale:" + operation_family
                return None
            opened_sequence = (
                self._store_visit.opened_sequence
                if self._store_visit is not None else generation
            )
            self._offer_execution(
                key, producer=operation_family,
                work_id=(f"shop-operation:{opened_sequence}:"
                         f"{observed_store.store_type}:{operation_key}"),
                next_step="shop.one-shot.dispatch",
                arguments=(observed_store.store_type, operation_key),
                expected_effect="store-page-open",
                continuation="shop.one-shot.send",
                budget_ref="shop-one-shot-existing-budget",
                # Posting entry awaits the store page; the purchase tail
                # remains unposted until shop.one-shot.send is confirmed.
            )
            if self._store_visit is not None:
                town_open_execution_delegation(
                    self, operation_family, operation_family,
                    ("shop-operation", self._store_visit.opened_sequence,
                     observed_store.store_type, operation_key),
                    ("plan-stop-operation", observed_store.store_type,
                     tuple(sorted(getattr(
                         self._store_visit, "requester_families", ()
                     )))),
                    "inventory/gold-effect", "shop-one-shot-existing-budget",
                )
                self._store_visit.operation_posted = True
                self._store_visit.operation_producer_family = operation_family
                self._store_visit.operation_key = operation_key
                self._store_visit.operation_item_identity = (
                    self._staged_buy_identity(observed_store, operation_key)
                )
                # The posted one-shot's observation wait needs the immutable
                # operation identity captured at composition, including while
                # the store page has not appeared yet.
                self._store_visit.claim_operation_identity = (
                    observed_store.store_type,
                    self._store_visit.opened_sequence,
                    operation_key,
                )
                self._store_visit.operation_released = False
                self._store_visit.composed_key = key
                self._store_visit.posted_sequence = self._decision_sequence
                self._store_visit.posted_turn = snapshot.turn
                self._store_entry_wait_owner = observed_store.store_type
                self._store_entry_wait_key = key
                self._store_entry_wait_turn = None
                self._intentional_entrance_activation = True
            self._shop_selector_diagnostics.pop("composition_refusal", None)
            self._shop_selector_diagnostics.pop(
                "composition_refusal_sequence", None
            )
            return key
        if inner.startswith("{"):
            # Inscription is an outside pack operation.  Retain this page while
            # the next outside snapshot re-resolves the newly tagged item.
            return inner
        composition_refusal = self.last_reason
        if self._shop_selector_diagnostics.get(
            "composition_refusal_sequence"
        ) == self._decision_sequence:
            composition_refusal = self._shop_selector_diagnostics.get(
                "composition_refusal"
            )
        star_remove_curse_shelf_seen = self._star_remove_curse_shelf_seen
        self._record_shop_selector_diagnostics(
            replace(snapshot, store=observed_store), inner
        )
        self._star_remove_curse_shelf_seen = star_remove_curse_shelf_seen
        self._shop_selector_diagnostics["composition_refusal"] = composition_refusal
        self._shop_selector_diagnostics["composition_refusal_sequence"] = (
            self._decision_sequence
        )
        if (
            inner == LEAVE_STORE_KEY
            and composition_refusal in {
                "shop:sell-rebuy-churn-defect",
                "equipment:sale-complete",
            }
        ):
            required = self._departure_blocking_page_purchase(
                replace(snapshot, store=observed_store)
            )
            if required is not None:
                # The required purchase the composer did not compose is dropped for this visit
                # and the plan goes on (MAINTAINABILITY.md rule 2; it was the stop
                # town:blocked:shop-required-operation-uncomposable before 2026-11-29).
                self._shop_selector_diagnostics["required-page-continuation"] = {
                    "cause": "composition-mismatch",
                    "store": store_type,
                    "operation": "buy",
                    "signature": self._item_signature(required.item),
                    "row": required.item.letter,
                    "quantity": required.quantity,
                    "generation": generation,
                    "dropped": True,
                }
                # The observed no-op below settles the stop as for any page that composed
                # nothing (``_resolve_observed_uncomposable_stop``).
                print(f"<required-operation-dropped> store={store_type} "
                      f"cause=composition-mismatch row={required.item.letter}", flush=True)
        if composition_refusal == "shop:home-first-yields-to-current-visit":
            # This supplier was observed, but stale Home knowledge owns the
            # purchase.  Retire only this pass so the next router decision can
            # file and approach the Home refresh instead of re-entering here.
            plan = self._town_errand_plan
            if (
                plan is not None
                and plan.index < len(plan.stops)
                and plan.stops[plan.index] == store_type
            ):
                plan.current_stop_passes = 0
                plan.index += 1
            self._shop_observation = None
            self._close_store_visit("home-first-yield")
            self.last_reason = reason_before_composition
            offer_outcome(None, "home-first-plan-advanced")
            return None
        if composition_refusal == "town:blocked:home-withdraw-failed-stock-present":
            # This is the deliberate terminal produced by a refreshed Home
            # census, not an ordinary uncomposable supplier pass.  Keep the
            # observed page and publish the stop at the consumed WAIT boundary.
            self._town_visit_ledger.pending_store_transaction = None
            self._town_visit_ledger.pending_store_context_waits = 0
            self._publish_purchase_home_block()
            offer_outcome(WAIT_KEY, "home-purchase-blocked")
            return WAIT_KEY
        # Decide the observed no-op while this page is still current, then
        # consume it exactly as the pre-composition contract did.  A later
        # pack/gold change must re-observe the shelf before using its letters.
        terminal_refusal = (
            inner == LEAVE_STORE_KEY
            and composition_refusal in {
                "shop:sell-rebuy-churn-defect",
                "town:blocked:home-withdraw-failed-stock-present",
                "town:blocked:procurement-home-unavailable",
                "town:blocked:procurement-home-unroutable",
            }
        )
        # The shop handler's own nothing-to-do leave (_shop "shop:leave") on a
        # shelf without a ware this character wants is an observed no-op as
        # well: the supplier is out of what the need asks this visit.  Without
        # it settled here (plan cursor moved or no plan), the router re-chose
        # the same shelf on the next board and the visit stepped off and on
        # the entrance until loop-detected (n1-b life-339 2026-11-08 02:30,
        # the Alchemist with Word of Recall at 9 of 11 and none on its shelf).
        # The settlement's refusal releases once the game state changes.
        observed_nothing_wanted = (
            inner == LEAVE_STORE_KEY
            and composition_refusal == "shop:leave"
            and store_type != STORE_HOME
            and self._next_purchase_unreserved(
                replace(snapshot, store=observed_store)) is None
        )
        observed_no_operation = (
            inner == LEAVE_STORE_KEY
            and (not composition_refusal or terminal_refusal)
        )
        plan = self._town_errand_plan
        current_stop = bool(
            plan is not None
            and plan.index < len(plan.stops)
            and plan.stops[plan.index] == store_type
        )
        if terminal_refusal or observed_nothing_wanted:
            stop_resolved = self._resolve_observed_uncomposable_stop(
                snapshot, observed_no_operation=True,
                settle_moved_cursor=True,
            )
        elif observed_no_operation and current_stop:
            stop_resolved = self._resolve_observed_uncomposable_stop(
                snapshot, observed_no_operation=True
            )
        else:
            stop_resolved = self._resolve_observed_uncomposable_stop(snapshot)
        if stop_resolved:
            # No operation was bound. Resume the next owner on this outside
            # board; WAIT on a store entrance would start another empty visit.
            key = None if terminal_refusal or observed_nothing_wanted else WAIT_KEY
            offer_outcome(key, "uncomposable-stop-advanced")
            return key
        if composition_refusal in {
            "town:blocked:procurement-home-unavailable",
            "town:blocked:procurement-home-unroutable",
        }:
            self.last_reason = reason_before_composition
        self._shop_observation = None
        offer_outcome(None, "uncomposable-page-released")
        return None

    def _star_remove_curse_reserve_purchase_needed(
        self, snapshot: Snapshot
    ) -> bool:
        # No cursed item reads the reserve yet: the owner's named reserve
        # (consumable_policy.RESERVES, 2026-11-02 21h) buys it over the table.
        return (
            consumable_policy.reserve_buy(
                (TVAL_SCROLL, SV_SCROLL_STAR_REMOVE_CURSE))
            and not me_capability.replaced_by_absorbed(
                self, snapshot, (TVAL_SCROLL, SV_SCROLL_STAR_REMOVE_CURSE), me_capability.PURCHASE)
            and snapshot.player.gold >= FUNDRAISING_GOLD_TARGET
            and not self._recall_departure_shortage(snapshot)
            and self._home_star_remove_curse_count == 0
            and self._carried_star_remove_curse_count(snapshot) == 0
            and not self._star_remove_curse_reserve_deposit_pending
        )

    def _restore_mining_combat_hand_key(
        self, snapshot: Snapshot, reason: str, *, goal: str = "combat-loadout"
    ) -> str | None:
        """Return each combat hand the temporary mining loadout borrowed (a digger in it)
        to the target loadout (slot_lending: its weapon, its off-hand piece, or empty).

        ``goal`` is the executor goal of the takeoff and the wield.  The dungeon's
        contact re-arm passes mining_loadout.ROLLBACK_GOAL (see there).
        """
        main_hand = mining_loadout.worn_in_slot(snapshot, "main_hand")
        for target_slot in mining_loadout.HANDS:
            equipped = mining_loadout.worn_in_slot(snapshot, target_slot)
            # An empty hand is re-armed by mining_loadout.rollback_key.
            if equipped is None or not equipped.is_digging_tool:
                continue
            if target_slot == "sub_hand" and slot_lending.returns_empty(self, target_slot):
                if main_hand is not None and not main_hand.is_digging_tool:
                    self._digger_wield_attempts = 0
                    key = slot_lending.take_back(self, snapshot, goal, target_slot)
                    if key is not None:
                        self.last_reason = reason
                        if reason == "town:restore-combat-weapon":
                            self._offer_execution(
                                key, producer="equipment-txn",
                                work_id="restore-combat-weapon",
                                next_step="equipment.restore-takeoff",
                                arguments=(target_slot, equipment_identity(equipped)),
                                expected_effect="digger-removed",
                                continuation="equipment.restore-observe")
                    return key
                continue
            replacement = slot_lending.return_item(self, snapshot, target_slot)
            if replacement is None:
                if (
                    target_slot == "sub_hand"
                    and main_hand is not None
                    and not main_hand.is_digging_tool
                ):
                    self._digger_wield_attempts = 0
                    key = slot_lending.take_back(self, snapshot, goal, target_slot)
                    if key is not None:
                        self.last_reason = reason
                        if reason == "town:restore-combat-weapon":
                            self._offer_execution(
                                key, producer="equipment-txn",
                                work_id="restore-combat-weapon",
                                next_step="equipment.restore-takeoff",
                                arguments=(target_slot, equipment_identity(equipped)),
                                expected_effect="digger-removed",
                                continuation="equipment.restore-observe")
                    return key
                continue
            self._digger_wield_attempts += 1
            if self._digger_wield_attempts >= DIGGER_WIELD_LIMIT:
                self._digger_wield_attempts = 0
                self.last_reason = f"{reason}:abandon-unconfirmed-equip"
                return None
            key = slot_lending.wield_back(
                self, snapshot, goal, replacement, target_slot
            )
            if key is not None:
                self.last_reason = reason
                if reason == "town:restore-combat-weapon":
                    self._offer_execution(
                        key, producer="equipment-txn",
                        work_id="restore-combat-weapon",
                        next_step="equipment.restore-wield",
                        arguments=(target_slot, equipment_identity(replacement)),
                        expected_effect="combat-weapon-equipped",
                        continuation="equipment.restore-observe")
            return key
        self._digger_wield_attempts = 0
        return None
