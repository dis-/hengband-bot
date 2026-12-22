from __future__ import annotations

from hengbot.class_roles import realm_books_unusable
from hengbot import item_need

from hengbot import safety_watch
from hengbot import spare_gear, town_parted_kinds
from hengbot import random_quest_hold
from hengbot import angband_finale, angband_hold, deep_admission, deep_climb, deep_fall_guard, dive_floor, fallback_depth_floor
from hengbot import hunt_items, me_capped_pickup, sellable_artifacts
from hengbot import destruction_means, guardian_landing
from hengbot import magic_absorption
from hengbot.dungeon_knowledge import exploration_destination_allowed

from dataclasses import replace

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
)
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.dungeon_knowledge import DungeonInfo
from hengbot.equipment_optimizer import Loadout
from hengbot.equipment_optimizer import awaits_identification, equipment_identity
from hengbot.model import (
    DUNGEON_ANGBAND, DUNGEON_CHAMELEON_CAVE, DUNGEON_YEEK_CAVE,
    GridState, InventoryItem, MonsterState, Position, Snapshot, StoreItem,
    SV_LITE_TORCH, SV_ROD_LITE,
    TVAL_AMULET, TVAL_ARROW, TVAL_BOOTS, TVAL_BOLT, TVAL_BOW, TVAL_CHEST, TVAL_CLOAK,
    TVAL_CROWN, TVAL_DIGGING, TVAL_DRAG_ARMOR, TVAL_FOOD, TVAL_GLOVES,
    TVAL_HAFTED, TVAL_HARD_ARMOR, TVAL_HELM, TVAL_LITE, TVAL_POLEARM,
    TVAL_RING, TVAL_ROD, TVAL_SCROLL, TVAL_SHIELD, TVAL_SHOT, TVAL_SOFT_ARMOR,
    TVAL_STAFF, TVAL_SWORD, TVAL_WAND, TVAL_POTION, PLAYER_CLASS_WARRIOR,
)
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.item_reservation import decision_memo
from hengbot import consumable_policy, item_use_route
from hengbot.policy_constants import (
    EMISSION_OCCURRENCE_SWEEP_ROWS, EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT,
    ExplorationPathOutcome, FOOD_TYPE_MANA, HEAVY_CURSE_TAG, PLAYER_CLASS_BERSERKER, SPEED_ENERGY_90,
    WAIT_KEY,
)
from hengbot.policy_supply import supply_ledger_observer_memo
from hengbot.store_sale import ZERO_BASE_KINDS
from hengbot.unwanted_kinds import UNWANTED_TVALS, is_unwanted_kind


class PolicyHelpersMixin:
    def _transaction_retain_identities(
        self, snapshot: Snapshot, current: Loadout, target: Loadout
    ) -> frozenset[str]:
        """Project displaced worn items through takeoff before asking retention."""
        if not isinstance(current, Loadout) or not isinstance(target, Loadout):
            return frozenset()
        current_slots = dict(current.slots)
        target_slots = dict(target.slots)
        displaced_slots = {
            slot
            for slot, owned in current_slots.items()
            if target_slots.get(slot) is None or target_slots[slot].id != owned.id
        }
        if not displaced_slots:
            return frozenset()
        displaced = tuple(
            owned.item for slot, owned in current_slots.items() if slot in displaced_slots
        )
        # Match object_sort_comp's ordering decisions that are represented on
        # InventoryItem (object-sort.cpp:40-107, 126-154): tval descending,
        # sval ascending, artifact/ego rank ascending, ammo bonuses ascending,
        # then calc_price descending.  Equal keys deliberately stay in input
        # order: inven_carry inserts the displaced item after equal existing
        # stock (inventory-object.cpp:307-313), and reorder_pack is stable.
        def pack_sort_key(item: InventoryItem) -> tuple:
            rank = 3 if item.is_artifact else 1 if item.is_ego else 0
            ammo_bonus = item.to_h + item.to_d if item.is_ammo else 0
            # For equal tval/sval/rank, base cost is equal.  These are the
            # represented variable calc_price terms from object-value.cpp:
            # 160-205.  In particular DIGGING and other weapons add
            # (to_h + to_d + to_a) * 100; lights have no fuel term.
            if item.tval in {
                TVAL_BOW, TVAL_DIGGING, TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD,
            }:
                price_adjustment = (
                    item.to_h + item.to_d + item.to_a
                ) * 100
            elif item.tval in {TVAL_RING, TVAL_AMULET}:
                price_adjustment = (
                    item.to_h + item.to_d + item.to_a
                ) * 200
            elif item.tval in {
                TVAL_BOOTS, TVAL_GLOVES, TVAL_CLOAK, TVAL_CROWN, TVAL_HELM,
                TVAL_SHIELD, TVAL_SOFT_ARMOR, TVAL_HARD_ARMOR, TVAL_DRAG_ARMOR,
            }:
                price_adjustment = (item.to_h + item.to_d) * 200 + item.to_a * 100
            else:
                price_adjustment = 0
            return (
                -item.tval,
                not item.aware,
                item.sval,
                not item.known,
                rank,
                ammo_bonus,
                -price_adjustment,
            )

        projected_inventory = sorted(
            tuple(snapshot.inventory) + displaced, key=pack_sort_key
        )
        projected = replace(
            snapshot,
            inventory=tuple(
                replace(item, slot=chr(ord("a") + index))
                for index, item in enumerate(projected_inventory)
            ),
            equipment=tuple(
                item for item in snapshot.equipment if item.slot not in displaced_slots
            ) + tuple(
                replace(owned.item, slot=slot)
                for slot, owned in target_slots.items()
                if slot == "light" and slot in displaced_slots
            ),
        )
        return self._home_visit_retention(projected)[1] | frozenset(
            equipment_identity(item) for item in projected.inventory
            if self._digging_tool_stays_carried(projected, item))

    def _digging_tool_stays_carried(self, snapshot: Snapshot, item: InventoryItem) -> bool:
        """A digger no Home deposit may take: the plans ask what Home refuses.

        The Home executor refuses to shelve a retained tool
        (equipment-transaction:retain-digging-tool).  n1-c life-121 2026-11-03:
        a plan that took off what Home refused alternated until
        quest:blocked:me-staff, so both sides read this one rule
        (spare_gear, owner 2026-11-04 「採掘に行かない時はシャベルも仕舞う」).
        """
        return spare_gear.digger_stays_carried(self, snapshot, item)

    @claims(ClaimOwner.DETECTORS)
    def _refuse_no_progress_cycle(self, snapshot: Snapshot, key: str) -> str:
        """Refuse a repeated transition after an equivalent-state cycle.

        Equivalence deliberately includes floor and position (physical place),
        store type (command-language context), and the complete ordered-neutral
        pack/equipment projections (the resources and worn state store work can
        change).  Gold, HP, messages and policy-owner latches are excluded: they
        neither make a store transition effective nor permit owners to define
        different versions of progress.  A recurrence is ineffective when game
        turns advanced less than policy decisions across its own decision span.
        """
        if snapshot.inside_arena:
            return key  # a fight on one cell and the gate's step are the floor's plan (arena.py)
        state = self._emission_state(snapshot)
        previous = self._emission_occurrences.get(state)
        sequence = self._decision_sequence
        turn = getattr(snapshot, "turn", 0)
        if previous is not None:
            previous_sequence, previous_turn, previous_key = previous
            decision_span = sequence - previous_sequence
            turn_span = max(0, turn - previous_turn)
            returned_through_other_state = self._emission_previous_state != state
            owner_boundary_decision = any(
                marker in (self.last_reason or "")
                for marker in (
                    "approach", "entry", "store-context-exit",
                    "entrance-step-off", "abandon-blocked-home",
                    "abandon-blocked",
                    "scan-address-burst",
                )
            )
            if (
                key
                and key == previous_key
                and decision_span > 1
                and returned_through_other_state
                and turn_span < decision_span
                and (self._store_visit is not None or state.store_type is not None)
                and owner_boundary_decision
            ):
                visit = self._store_visit
                if visit is not None:
                    self._close_store_visit("refused-with-evidence")
                self.last_reason = "livelock:exhausted"
                self._emission_previous_state = state
                return WAIT_KEY
        self._emission_occurrences[state] = (sequence, turn, key)
        self._emission_previous_state = state
        if len(self._emission_occurrences) % EMISSION_OCCURRENCE_SWEEP_ROWS == 0:
            self._sweep_emission_occurrences(sequence, turn)
        return key

    def _sweep_emission_occurrences(self, sequence: int, turn: int) -> None:
        """Drop the rows that can no longer refuse (EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT).

        A row refuses only while ``turn_span < decision_span``; the game turns spent since it
        minus the decisions made since it can fall again only by turn-free decisions, one per
        decision, so a row past the limit would need that many of them before it could refuse.
        """
        self._emission_occurrences = {
            state: row for state, row in self._emission_occurrences.items()
            if (turn - row[1]) - (sequence - row[0]) < EMISSION_OCCURRENCE_TURN_SURPLUS_LIMIT
        }

    def consume_look(self, data: dict[str, object]) -> None:
        """Record the floor identities returned by the existing look channel."""
        from hengbot.model import _parse_items
        from hengbot.protocol import snapshot_protocol_version

        protocol = snapshot_protocol_version(data)
        look = data.get("look")
        if not isinstance(look, dict):
            return
        records: dict[Position, tuple[InventoryItem, ...]] = {}
        for grid_data in look.get("grids", []):
            if not isinstance(grid_data, dict):
                continue
            try:
                position = Position(int(grid_data["y"]), int(grid_data["x"]))
            except (KeyError, TypeError, ValueError):
                continue
            records[position] = tuple(
                _parse_items(grid_data.get("items", []), protocol=protocol)
            )
        self._look_floor_items = records
        self._look_probe_inflight = False
    def _periodic_threat_present(self, snapshot: Snapshot) -> bool:
        """A hostile in sight or sensed (telepathy, detection) on this board.

        The dungeon's periodic refreshes (the character dump, the spectator's Magic-Eater
        lists, a level-up's ~f) wait while one is: they are bookkeeping, and a board with a
        threat belongs to the fight or the walk away from it."""
        return any(monster.hostile for monster in snapshot.visible_monsters) or any(
            monster.hostile for monster in getattr(snapshot, "detected_monsters", ()) or ())

    @safety_watch.watched("policy._periodic_filler_is_safe")  # record only (owner 2026-11-15 Q9)
    def _periodic_filler_is_safe(self, snapshot: Snapshot) -> bool:
        visit = self._store_visit
        if (
            self._store_entry_wait_owner is not None
            or self._store_entry_posted_owner is not None
            or (
                visit is not None
                and visit.operation_posted
                and not visit.operation_released
            )
        ):
            return False
        safe_exploration = self.last_reason in {
            "explore",
            "fundraise:sweep-explore",
        }
        safe_q2_patrol = (
            (
                self.last_reason.startswith("quest-strategy:q2-residual-")
                or self.last_reason.startswith("quest-strategy:q2-final-patrol")
            )
            and not self._physical_hostiles(snapshot)
        )
        safe_town = (
            snapshot.in_town
            and snapshot.store is None
            and not self._physical_hostiles(snapshot)
            and not snapshot.player.blind
            and not snapshot.player.confused
        )
        return (
            (safe_exploration or safe_q2_patrol or safe_town)
            and snapshot.store is None
            and not snapshot.player.recalling
            and not self._physical_adjacent_hostiles(snapshot)
        )
    def _evaluate_cross_decision_latches(self, snapshot: Snapshot) -> None:
        """Run every declared release evaluator before decision routing."""
        for latch in self._cross_decision_latches.values():
            getattr(self, latch.release_evaluator)(snapshot)
    def _weakest(self, monsters: list[MonsterState]) -> MonsterState:
        # Remove adjacent summoners before their minions multiply; otherwise use
        # the visible health band and status to choose a finishing target.
        return min(
            monsters,
            key=lambda m: (not m.can_summon, m.hp, not m.asleep, m.distance),
        )
    def _first_item(self, snapshot: Snapshot, predicate) -> InventoryItem | None:
        for item in snapshot.inventory:
            if item.slot and predicate(item):
                return item
        return None
    def _is_disposable_item(
        self,
        item: InventoryItem,
        *,
        food_type: int = 0,
        overflow_pressure: bool = False,
    ) -> bool:
        # A bounty target (wanted monster's corpse) is worth gold at the Hunter's
        # Office, and an item the game already refused to destroy this expedition
        # must not be re-selected, or the full-pack disposal loops forever.
        if item.is_bounty or self._item_signature(item) in self._undestroyable_sigs:
            return False
        return (
            # MANA races cannot digest ordinary food.  Treat it as junk so a
            # mistaken/live legacy purchase can be sold or dropped instead of
            # occupying a pack slot forever. WATER/OIL/BLOOD retain the normal
            # food fallback intentionally.
            (food_type == FOOD_TYPE_MANA and item.tval == TVAL_FOOD)
            # The owner's table (consumable_policy): 「捨てる」 potions and scrolls.
            or consumable_policy.discarded(item)
            # A brass lantern already lights radius 2, so a Rod of Light is dead
            # weight — shed it like any other junk device.
            or (item.tval == TVAL_ROD and item.sval == SV_ROD_LITE and item.aware)
            or (
                item.tval == TVAL_LITE
                and item.sval == SV_LITE_TORCH
                and item.known
                and item.fuel == 0
            )
            or (
                overflow_pressure
                and item.is_light
                and item.known
                and item.fuel <= 0
            )
            or (
                overflow_pressure
                and item.is_melee_weapon
                and (
                    item.is_broken
                    or item.name.startswith(("Broken ", "\u6298\u308c\u305f"))
                )
            )
            or item.pseudo_feeling == "cursed"
            # An {average} item the selected loadout wears unidentified (owner
            # 2026-10-31) is not junk while it is selected.
            or (item.pseudo_feeling == "average"
                and not awaits_identification(item)
                and not self._selected_unidentified_wearable(item))
            # Empty bottles are the worthless junk a quaffed potion leaves behind;
            # no shop buys them, so shed them rather than let them fill the pack.
            or item.is_empty_bottle
            # Opened or smashed chests have no remaining contents or utility.
            or (
                item.is_chest
                and any(
                    marker in item.name for marker in ("(empty)", "(空)", "壊れた")
                )
            )
            # Unidentified mushrooms (unaware food; rations are always aware) are a
            # poison gamble worth almost nothing — shed them instead of hoarding.
            or (item.is_food and not item.aware)
        )
    def _ammo_unfired(self, snapshot: Snapshot | None, item: InventoryItem) -> bool:
        """Ammunition the worn launcher does not fire (the one answer: ``_junk_class``'s
        unused-ammo, item_fate ``clearly_useless`` and ``identification_settles``).

        Supervisor Q7: only the launcher worn now counts; with none worn every ammunition
        stays, and a quest reservation keeps its stack (``_entire_stack_is_surplus``).
        Owner 2026-11-23 「全て自宅に預ける」: in the finale every round goes to the Home
        (angband_finale ``no_ammunition``), another launcher's too.  An artifact round is not
        ammunition this answers for (the artifacts' own rules keep it)."""
        return bool(snapshot is not None and item.is_ammo and not item.is_artifact
                    and (launcher := self._equipped_launcher(snapshot)) is not None
                    and item.tval != launcher.ammo_tval
                    and self._entire_stack_is_surplus(snapshot, item)
                    and not angband_finale.no_ammunition(self, snapshot))

    def _junk_class(self, snapshot: Snapshot | None, item: InventoryItem) -> str | None:
        """The one junk predicate: the class of an item never kept, or None.

        Owner 2026-10-18 (#70: remains are not picked up / are destroyed before
        the return) widened 2026-10-20 to cursed items (identified cursed or
        broken, cursed egos included, Q6), harmful consumables, spellbooks a
        warrior cannot read and ammunition for an unused launcher.  Fair play:
        ``is_cursed``/``is_broken`` are exported for known items only, ``sval``
        for aware kinds only, tval always.  Third and fourth realm books are
        always carried home and sold (owner 2026-10-20), never junk.  Owner
        2026-11-02 adds the unwanted kinds (``unwanted_kinds``: figurines,
        statues, capture balls, other realms' first and second books) and
        the potions and scrolls its consumable table discards
        (``consumable_policy``).

        Without a board only the item's own classes apply (remains, cursed,
        harmful-consumable); a board adds the retention / ownership gates and
        the classes that depend on the character; plain gear also needs the
        optimizer's selected loadout (``_plain_gear_baseline``).
        """
        if (item.is_bounty or item.is_artifact or self._is_high_value_book(item)
                or self._item_signature(item) in self._undestroyable_sigs
                # A piece something needs is never discarded (item_need, equipment review E6:
                # the only owned source of a depth-table ability -- owner Q3 --, the target
                # loadout's, the transaction's, ...).
                or item_need.needed(self, snapshot, item)):
            return None
        # The item's class comes first; the board's retention / ownership
        # gates (the costly purchase ladder) run only for an item that has
        # one (#95: they ran for every Home ware).
        junk = None
        cost = item_base_cost(item, self._baseitem_costs)
        # tval 1 skeleton, 3 junk and 10 corpse ("~の骨"/"~の死体") from
        # src/object/tval-types.h, and emptied chests.
        if item.tval in {1, 3, 10} or (
                item.is_chest and self._is_disposable_item(item)):
            junk = "remains"
        # Gear with sale value 0 (store_sale.py) that the optimizer never
        # evaluates.  Zero-value consumables are exported broken as well;
        # they are the harmful class below.
        elif ((item.is_equipment or item.is_ammo) and item.known
                and (item.is_cursed or item.is_broken)):
            junk = "cursed"
        # Identified egos that are not cursed stay (owner Q6 widened only the
        # cursed ones); a fine ego quiver is sale loot, not junk.
        elif item.is_ego:
            return None
        # Consumable kinds whose base value is 0 in lib/edit (poisonous
        # mushrooms included): no shop buys them and using them only harms.
        # The loaded definitions decide; ZERO_BASE_KINDS is their static copy.
        elif (item.aware
                and item.tval in {TVAL_STAFF, TVAL_WAND, TVAL_ROD, TVAL_SCROLL,
                                  TVAL_POTION, TVAL_FOOD}
                and (cost <= 0 if cost is not None
                     else (item.tval, item.sval) in ZERO_BASE_KINDS)):
            junk = "harmful-consumable"
        elif snapshot is None:
            return None
        elif item.is_spellbook and realm_books_unusable(snapshot.player.class_id):
            junk = "unusable-book"
        # Owner 2026-11-02: figurines, statues, capture balls and the cheap
        # books of other realms are never kept (unwanted_kinds).
        elif is_unwanted_kind(item, self.__dict__.get("_own_book_tvals")):
            junk = "unwanted-kind"
        # Owner 2026-11-02: the potions and scrolls the owner's table marks
        # 「捨てる」 (consumable_policy); a requirement keeps its reservation
        # through the gates below.
        elif consumable_policy.discarded(item):
            junk = "table-discard"
        # Owner 2026-11-13: a kind no consumer uses that no store buys (item_use_route).
        elif item_use_route.disposable(self, snapshot, item):
            junk = "no-use-route"
        elif self._ammo_unfired(snapshot, item):
            junk = "unused-ammo"
        # Owner Q1 2026-10-20: plain gear that is not needed is destroyed
        # after identification (#95 slice 1b-1; owner Q-A 2026-10-22 adds
        # {good} items: identified, worse than the optimizer's selected loadout).
        elif (self._is_plain_gear(item)
                and self._plain_gear_surplus(snapshot, item)):
            junk = "plain-gear"
        if junk is None or snapshot is None:
            return junk
        # One read-only predicate on one board: its purchase ladder asks the
        # supply ledger once per rung otherwise.
        with supply_ledger_observer_memo():
            if (any(item is worn for worn in snapshot.equipment)
                    or self._equipment_disposal_reserved(snapshot, item)
                    or self._item_is_procurement_protected(snapshot, item)):
                return None
        return junk
    def _is_worthless_junk(self, item: InventoryItem) -> bool:
        """Thin wrapper over `_junk_class` on the board a caller primed."""
        return self._junk_class(self.__dict__.get("_junk_board"), item) is not None
    @staticmethod
    def _floor_pile_is_worthless(grid) -> bool:
        """A visible pile of only skeletons / junk / remains is not loot (#70).

        Owner 2026-10-23 (#101): remains (tval 10) are told apart by the game's
        auto-pickup -- the character's picktype.prf picks up a wanted
        (賞金首の) corpse or skeleton when the bot steps on it
        (autopick_pickup_items, autopick.cpp) -- so the bot never walks to one.
        """
        return bool(grid.object_tvals) and all(
            tval in {1, 3, 10} for tval in grid.object_tvals)
    def _floor_pile_is_junk(self, snapshot: Snapshot, grid) -> bool:
        """A visible pile whose tvals alone are junk is not loot.

        The board shows only tvals, so beyond remains only the unused-ammo
        class and the unwanted tvals (statues, figurines, capture balls) can
        be decided before a pickup (2026-10-20, step 1a); the probe stands for
        any stack of that tval, whatever its unseen quality.
        """
        if self._floor_pile_is_worthless(grid):
            return True
        # Owner 2026-11-26 「外せない罠は開けない」: the chests alone that the chest pipeline left
        # on this floor (opened, or shut on a trap it could not remove) are not picked up to be
        # worked again.
        if (grid.position in getattr(self, "_processed_chest_positions", ())
                and grid.object_tvals
                and all(tval == TVAL_CHEST for tval in grid.object_tvals)):
            return True
        # Owner 2026-11-20 「捨てて帰還すること」: an artifact dropped on purpose is not picked up.
        if sellable_artifacts.dropped_here(self, snapshot, grid.position):
            return True
        # Supervisor 2026-11-28 (rule 4): held at the speed ceiling, plain gear whose one worth is
        # its sale is not picked up (hunt_items ``sale_only_gear``).
        if hunt_items.sale_only_gear(self, snapshot, grid.position):
            return True
        # Owner 2026-11-13: the Magic-Eater leaves copies of a power at its cap; 2026-11-16:
        # the one it destroys where it lies is walked to (me_capped_pickup.destroys).
        if (me_capped_pickup.capped_pile(self, snapshot, grid.position)
                and not me_capped_pickup.destroys(self, snapshot, grid.position)):
            return True
        # Owner 2026-11-23 「魔道具術師は決戦で矢は撃たない。全て自宅に預ける。」: a pile of
        # ammunition alone is not picked up in the finale (angband_finale ``no_ammunition``).
        if (grid.object_tvals
                and all(tval in {TVAL_SHOT, TVAL_ARROW, TVAL_BOLT, 1, 3, 10}
                        for tval in grid.object_tvals)
                and angband_finale.no_ammunition(self, snapshot)):
            return True
        # A town pile of kinds this visit sold on purpose (the ordinary sale's or the weight
        # relief's, town_parted_kinds) is not picked up again: n1-a life-547 2026-12-15 05:25,
        # the bolt fired in town picked up after the relief sold the bolts, stopped on
        # town:blocked:overweight-surplus-rebuy-loop.  The kit needed now is loot again.
        if town_parted_kinds.parted_floor_pile(self, snapshot, grid):
            return True
        return bool(grid.object_tvals) and all(
            tval in UNWANTED_TVALS or tval in {1, 3, 10} or
            decision_memo(self, "floor-unused-ammo", snapshot, tval, lambda tval=tval: (
                probe := InventoryItem(slot="floor", name="", count=1, tval=tval,
                                       sval=-1, aware=True, known=True,
                                       is_equipment=True)).is_ammo
                and self._junk_class(snapshot, probe) == "unused-ammo")
            for tval in grid.object_tvals)

    def _find_worthless_junk(self, snapshot: Snapshot) -> InventoryItem | None:
        return self._first_item(
            snapshot,
            lambda it: self._junk_class(snapshot, it) is not None
            and self._entire_stack_is_surplus(snapshot, it)
            and not self._item_is_procurement_protected(snapshot, it)
            and self._item_signature(it) not in self._undestroyable_sigs,
        )
    def _find_disposable_item(self, snapshot: Snapshot) -> InventoryItem | None:
        overflow_pressure = (
            snapshot.in_town and self._town_pack_space_shortage(snapshot)
        )
        # Carried oil refills a known lantern, so an empty one is not junk
        # while oil is carried and no lantern or better light is worn (#65).
        worn_light = next(
            (item for item in snapshot.equipment if item.is_light), None
        )
        oil_restores_lantern = (
            (worn_light is None or worn_light.sval == SV_LITE_TORCH)
            and self._first_item(
                snapshot, lambda it: it.is_oil and it.fuel > 0
            ) is not None
        )
        return self._first_item(
            snapshot,
            # The game refuses to destroy an artifact (cmd-destroy.cpp "は破壊不可能だ", no game turn),
            # and a stack already refused DESTROY_FAIL_LIMIT times is not offered again: n1-d life-017
            # 2026-12-22 12:55 (Angband 95F) sent the destroy for a cursed artifact pick, the surplus
            # digger, until the loop detector stopped the bot.
            lambda it: self._entire_stack_is_surplus(snapshot, it)
            and not it.is_artifact
            and self._item_signature(it) not in self._undestroyable_sigs
            and not self._item_is_procurement_protected(snapshot, it)
            and not (oil_restores_lantern and it.is_lantern and it.known)
            and (
                self._is_disposable_item(
                    it,
                    food_type=snapshot.player.food_type,
                    overflow_pressure=overflow_pressure,
                )
                or self._is_spare_lantern(snapshot, it)
                or (
                    overflow_pressure
                    and it.is_torch
                    and it.known
                    and it.fuel > 0
                    and self._retention_reservation(snapshot, it) == 0
                )
                # A weaker stack duplicating a better tool is surplus at pack
                # pressure; preserve the retained digger before Recall.
                or self._is_surplus_digging_tool(snapshot, it)
                # Ammo has no use without a launcher. Keep it whenever any bow is
                # carried or equipped; otherwise free the slot before town departure.
                or (
                    it.tval in {TVAL_SHOT, TVAL_ARROW, TVAL_BOLT}
                    and not any(
                        candidate.tval == TVAL_BOW
                        for candidate in (*snapshot.inventory, *snapshot.equipment)
                    )
                )
            ),
        )
    @staticmethod
    def _inventory_weight(snapshot: Snapshot) -> int:
        return sum(
            max(0, item.weight) * max(1, item.count)
            for item in (*snapshot.inventory, *snapshot.equipment)
        )
    def _inventory_signature_count(
        self, snapshot: Snapshot, signature: tuple[str, int, int]
    ) -> int:
        return sum(
            item.count
            for item in snapshot.inventory
            if self._item_signature(item) == signature
        )
    @staticmethod
    def _recall_cannot_reach(snapshot: Snapshot, dungeon_id: int) -> bool:
        """The recall prompt lists the entered dungeons only (choose_dungeon)."""
        return bool(snapshot.entered_dungeon_ids) and dungeon_id not in snapshot.entered_dungeon_ids

    def _is_active_dungeon_entrance(self, grid: GridState) -> bool:
        return (
            grid.has_entrance
            and grid.entrance_dungeon_id == self._active_dungeon_target()
        )
    def _curse_unremovable(self, item: InventoryItem | StoreItem) -> bool:
        """Single authority for confirmed heavy/permanent curse status."""
        return (
            HEAVY_CURSE_TAG in item.inscription
            or self._item_signature(item) in self._heavy_cursed_items
            or self._item_signature(item) in getattr(self, "_permanent_cursed_items", ())
        )
    @staticmethod
    def _profile_resistance_name(name: str) -> str:
        aliases = {
            "acid": "resist_acid", "electricity": "resist_elec",
            "fire": "resist_fire", "cold": "resist_cold",
            "poison": "resist_pois", "confusion": "resist_conf",
            "blindness": "resist_blind", "fear": "resist_fear",
            "nether": "resist_neth", "chaos": "resist_chaos",
        }
        return aliases.get(name, name)
    def _pick_alternate_dungeon(
        self,
        snapshot: Snapshot,
        *,
        max_entry_depth: int | None = None,
        prefer_deepest: bool = False,
        allow_yeek_cave: bool = False,
        require_shallower: bool = True,
        guardian_bounced_dungeon: int | None = None,
        refused_dungeon: int | None = None,
        depth_floor: bool = True,
        excluded: frozenset = frozenset(),
        guardian_climb: bool = False,
    ) -> int | None:
        """Choose a safe dungeon already available to Recall.

        ``excluded``: dungeons the caller has already turned down (town_end_dive's landings that
        cannot progress).  ``guardian_climb``: a pinned guardian floor's climb landing is a
        candidate (guardian_landing ``climb_landing``); only town_end_dive's last resort asks.

        ``depth_floor``: every landing is at least the fallback depth floor
        (owner 2026-11-13 「フォールバックは最新到達-20Fまでにする。」,
        ``fallback_depth_floor``); only the random-quest hold's deepest open
        floor, an intended destination rather than a fallback, passes False.

        ``refused_dungeon``: the unsafe-recall fallback's refused target.
        Owner 2026-11-10 (n1-b life-365, Castle 51 lacking *Destruction* and
        telepathy, every other fallback refused): 「入ったダンジョンのうち、深さ
        の条件を満たす帰還の階で一番深い所へ行く（11-10 の「収まる中で一番深い所
        へ」と同じ考え）。どこも満たさなければ資金集め。」  Angband is then a
        candidate like any entered dungeon (its recall landing as the save
        holds it, never lowered), unless it is the refused one; the refused
        dungeon itself never is.

        ``prefer_deepest`` takes the deepest landing that passes every check,
        else the shallowest one is taken.  Owner decision 2026-11-10 (n1-b
        life-362, Lv40, switched from the Mountain 50F to the Orc cave 23F and
        farmed it for hours): 「収まる中で一番深い所へ」 -- every switch made
        because a depth was too hard (the over-extended streak, the
        no-depth-progress valve, the unsafe-recall fallback) passes it, so the
        landing is the deepest entered one still shallower than that depth;
        Angband's recall depth is never lowered (「鉄獄の階は下げない」).
        The guardian valve and the excluded-destination fallback were not sent
        by a too-hard depth and keep the shallowest.

        ``guardian_bounced_dungeon``: the empty-dive valve fired on guardian
        bounces only, off this dungeon.  The depth was never the problem, so
        the candidate landing is not bounded by the bounced one (user decision
        2026-09-25, 「倒せない階でなければ深くても可」); the guardian-floor and
        required-ability checks below still apply, and the bounced dungeon
        itself is never a candidate (its guardian verdict can depend on
        consumables and read differently on the arrival board).

        Owner decision 2026-11-07 (n1-c life-159 bounced off the Castle and was
        sent to the Orc cave 23F): 「鉄獄の帰還の階が条件を満たすなら鉄獄へ行き、
        だめな時だけほかのダンジョンから選ぶ。」  The guardian valve therefore
        takes Angband first whenever its recall landing passes every check
        (``_guardian_valve_angband_acceptable``), and only otherwise chooses
        among the other entered dungeons.  The other alternate paths
        (over-extension, no depth progress, safe fallback) are unchanged.

        Owner 2026-11-19 「鉄獄50F以降は浅い階層へのフォールバックをやめる。行き先を変えるのは
        ダンジョンの主討伐のみとする。」: for a character held at Angband 50F+ (angband_hold) the
        pick is Angband or nothing.
        """
        if depth_floor and angband_hold.held(self, snapshot):
            return angband_hold.pick(
                left=(refused_dungeon if refused_dungeon is not None
                      else guardian_bounced_dungeon),
                valve=(require_shallower and refused_dungeon is None
                       and guardian_bounced_dungeon is None),
            )
        if (
            guardian_bounced_dungeon is not None
            and self._guardian_valve_angband_acceptable(
                snapshot, guardian_bounced_dungeon
            )
        ):
            return DUNGEON_ANGBAND
        # An already-unlocked dungeon — excluding the over-deep main one and the
        # Yeek Cave reserved for fundraising — whose floor is SHALLOWER than the
        # depth we could not loot at.  With ``prefer_deepest`` the
        # deepest-that-still-fits, the most rewarding available fallback;
        # re-running after another empty streak (with _last_overextended_depth now
        # the switched dungeon's depth, and the switched dungeon itself never
        # re-picked) steps down to the next shallower one.
        best: DungeonInfo | None = None
        for did in snapshot.entered_dungeon_ids:
            info = self._dungeon_knowledge.get(did)
            if info is None or did == refused_dungeon or did in excluded:
                continue
            if not self._fallback_destination_allowed(snapshot, did) and not (
                refused_dungeon is not None
                and did == DUNGEON_ANGBAND
                and snapshot.angband_recall_unlocked
                and self._destination_allowed(snapshot, did)
                and self._can_fight_in_dungeon(did)
            ):
                continue
            if did == DUNGEON_YEEK_CAVE and not allow_yeek_cave:
                continue
            if (
                did in snapshot.conquered_dungeon_ids
                and {"MAZE", "FORGET"}.issubset(info.flags)
            ):
                # A forgetting maze has high navigation cost, and its guardian
                # reward is gone after conquest. Never choose it as a farming
                # fallback merely because its recall floor is shallow.
                continue
            if did == self._alternate_dungeon:
                continue  # the one we are leaving — never re-pick it, always step down
            if did == guardian_bounced_dungeon:
                continue  # the guardian valve leaves the bounced dungeon too
            landing_depth = snapshot.dungeon_recall_depths.get(did, info.min_depth)
            if max_entry_depth is None:
                if (
                    guardian_bounced_dungeon is None
                    and require_shallower
                    and landing_depth >= self._last_overextended_depth
                ):
                    continue
            elif landing_depth > max_entry_depth:
                continue
            if not self._fallback_landing_allowed(
                snapshot, did, landing_depth, depth_floor=depth_floor,
                guardian_climb=guardian_climb,
            ):
                continue
            if best is None:
                best = info
                continue
            best_landing_depth = snapshot.dungeon_recall_depths.get(
                best.id, best.min_depth
            )
            better = (
                landing_depth > best_landing_depth
                if prefer_deepest
                else landing_depth < best_landing_depth
            )
            if better or (
                landing_depth == best_landing_depth and info.id < best.id
            ):
                best = info
        if best is not None:
            return best.id
        # Owner 2026-11-15 「想定は城か山。城29F、山29Fをターゲットにして、浅いところから潜って
        # 辿り着く。」: a switch made because a depth was too hard (the over-extension and the
        # no-depth-progress valves) dives the Castle or the Mountain to the floor (dive_floor).
        if (prefer_deepest and guardian_bounced_dungeon is None and refused_dungeon is None
                and depth_floor and require_shallower):
            too_hard = (max_entry_depth + 1 if max_entry_depth is not None
                        else self._last_overextended_depth)
            dived = dive_floor.pick(self, snapshot, too_hard=too_hard)
            if dived is not None:
                return dived
        # Owner decision 2026-10-27 (#47) sent the guardian valve to Angband
        # (via inn rumors when locked) once the entered alternatives were
        # exhausted; since 2026-11-07 Angband is asked first above, so an
        # acceptable Angband never reaches this point.
        return None

    def _guardian_valve_angband_acceptable(
        self, snapshot: Snapshot, guardian_bounced_dungeon: int
    ) -> bool:
        """Whether the guardian valve may send the character to Angband.

        Angband's recall landing must pass the same checks as any other
        destination: not a guardian floor the kit cannot pass and the
        required abilities for that depth (``_recall_destination_safe``, on
        the landing ``_dungeon_entry_depth`` expects -- the saved Angband depth,
        or its entry floor when it is still shut and an inn rumor opens it,
        store/rumor.cpp ``set_max_level(dungeon.mindepth)``), a dungeon this
        character can fight in, and not refused by the random-quest hold.  A
        bounced Angband dive is never sent straight back to its refused
        landing, nor is an Angband alternate re-picked when it is the one
        being left.

        A landing above the fallback depth floor passes when the dive reaches the floor
        (owner 2026-11-17 「下限まで潜れるなら鉄獄を選ぶ」, ``dive_floor.angband_valve_dive``).
        """
        landing = fallback_depth_floor.landing_depth(self, snapshot, DUNGEON_ANGBAND)
        return (
            guardian_bounced_dungeon != DUNGEON_ANGBAND
            and self._alternate_dungeon != DUNGEON_ANGBAND
            and DUNGEON_ANGBAND in self._dungeon_knowledge
            and not random_quest_hold.entry_refused(snapshot, DUNGEON_ANGBAND, self)
            and self._can_fight_in_dungeon(DUNGEON_ANGBAND)
            and self._recall_destination_safe(snapshot, DUNGEON_ANGBAND)
            and (
                fallback_depth_floor.landing_allowed(self, snapshot, landing)
                or dive_floor.angband_valve_dive(self, snapshot, landing)
            )
        )
    def _fallback_destination_allowed(self, snapshot: Snapshot, dungeon_id: int) -> bool:
        """Whether ``dungeon_id`` can ever be the fallback of ``_pick_alternate_dungeon``.

        A melee character is never switched into a no-melee dungeon, nor a Magic-Eater into a
        NO_MAGIC one (``_destination_allowed``).
        """
        return (self._destination_allowed(snapshot, dungeon_id)
                and dungeon_id not in (DUNGEON_ANGBAND, DUNGEON_CHAMELEON_CAVE)
                and self._can_fight_in_dungeon(dungeon_id))

    def _destination_allowed(self, snapshot: Snapshot, dungeon_id: int) -> bool:
        """Whether ``dungeon_id`` may be a voluntary destination of this character: not an
        excluded exploration dungeon (dungeon_knowledge, the Forest) and not a dungeon that
        absorbs the commands this class fights and escapes with (magic_absorption
        ``destination_refused``: a NO_MAGIC dungeon for the Magic-Eater, n1-e life-004
        2026-12-08).  Every destination pick asks this one question."""
        return (exploration_destination_allowed(dungeon_id)
                and not magic_absorption.destination_refused(
                    self, snapshot.player.class_id, dungeon_id))

    def _fallback_landing_allowed(
        self, snapshot: Snapshot, dungeon_id: int, landing_depth: int, *,
        depth_floor: bool = True, climb_landing: bool = False, guardian_climb: bool = False,
    ) -> bool:
        """Whether a fallback's recall landing is a floor this kit may arrive on.

        ``climb_landing`` (dive_floor.reaches_band, the unsafe-recall fallback's Castle): the
        Castle's 50F landing missing only the 50F row is one (deep_climb, owner 2026-11-22
        「城の50Fに帰還してすぐ38〜42Fへ登る」).

        Not shallower than the fallback depth floor (the deepest floor reached
        minus 20, ``fallback_depth_floor``) unless ``depth_floor`` is False.

        Its entry floor must be within our RESISTANCE safe band, or we just
        trade one under-resisted dungeon for another. The character lacking
        confusion resistance was sent to the Mountain (25F needs it), swarmed,
        and returned with zero loot after a very short dive; steer it instead
        to a dungeon whose landing depth its resistances actually cover
        (e.g. a sub-20F Orc cave with no resistance requirement).

        A recall that lands on a guardian floor the current kit cannot
        pass is answered by an immediate guardian-kit-insufficient return:
        switching there repeats the very town<->guardian bounce the switch
        exists to end (live 2026-09-25: Orc cave, landing 23 = its guardian
        floor, picked as the unsafe-recall fallback, 7 round trips).
        """
        if depth_floor and not fallback_depth_floor.landing_allowed(self, snapshot, landing_depth):
            return False
        missing = self._missing_required_abilities(snapshot, landing_depth, owned=True)
        if missing and not deep_admission.verdict(
                dungeon_id, landing_depth, "fallback-landing",
                climbing=lambda: climb_landing and deep_climb.admits(
                    missing, dungeon_id, landing_depth)).climb:
            return False
        # A landing the deep fall guard leaves at once (its trap door may land on 50F+ without
        # the means); the climb's landing is climbed from at once (deep_fall_guard
        # .landing_refused, n1-a life-535).
        if not climb_landing and deep_fall_guard.landing_refused(
                self, snapshot, dungeon_id, landing_depth):
            return False
        # ``guardian_climb``: a pinned guardian floor taken only to climb at once, asked by the
        # town end's dive as its last resort (guardian_landing ``climb_landing``).
        return (not self._recall_landing_guardian_blocked(snapshot, dungeon_id, landing_depth)
                or (guardian_climb and guardian_landing.climb_landing(
                    self, snapshot, dungeon_id, landing_depth)))

    def _can_fight_in_dungeon(self, dungeon_id: int) -> bool:
        """Whether this character can fight in ``dungeon_id`` (static data).

        The bot's characters fight in melee (the guardian and unique fight
        projections read the main-hand weapon; missiles are supplementary).
        A dungeon whose ``DungeonDefinitions.jsonc`` flags include NO_MELEE
        refuses every melee attack (cmd-attack.cpp: 「なぜか攻撃することが
        できない。」), so such a character cannot fight there: live
        2026-10-23 21:23, the Anti-melee cave 45F, a Lv40 warrior posted
        melee ~80 times while casters and breathers killed it.  NO_MAGIC only
        blocks spell casting (input-key-processor.cpp, action-limited.cpp),
        which a warrior never uses; the class whose fight is those commands
        (the Magic-Eater) is kept out by ``_destination_allowed``
        (magic_absorption).  Unknown dungeons answer True (the previous
        behaviour).
        """
        info = self._dungeon_knowledge.get(dungeon_id)
        return info is None or "NO_MELEE" not in info.flags
    def _is_completed_forgetting_maze(self, snapshot: Snapshot) -> bool:
        """Whether this forgetting maze no longer has a guardian objective."""
        if not self._is_forgetting_maze(snapshot):
            return False
        info = self._dungeon_knowledge.get(snapshot.floor_key[0])
        return (
            snapshot.floor_key[0] in snapshot.conquered_dungeon_ids
            or (info is not None and info.guardian_id <= 0)
        )
    @staticmethod
    def _speed_energy(speed: int) -> int:
        if speed < 90:
            return 3  # conservative upper bound for very slow actors
        if speed >= 200:
            return 49
        return SPEED_ENERGY_90[speed - 90]
    # The *Destruction* kinds and means are destruction_means' (maintainability review
    # 2026-11-16 R1): these names stay for their callers.
    _is_destruction_scroll = staticmethod(destruction_means.is_scroll)
    _is_destruction_staff = staticmethod(destruction_means.is_staff)
    _is_destruction_item = staticmethod(destruction_means.is_item)

    def _total_destruction_uses(self, snapshot: Snapshot) -> int:
        """destruction_means ``departure_uses``: class 16's absorbed staff at a displayed 80%+
        success (owner 2026-10-31 21:30, me_capability.REPLACES; in town the inn-refilled
        count) and, when the worn loadout makes the staff reliable, every carried staff's
        charges (user decision 2026-09-23).  A scroll counts nothing (owner 2026-11-16
        「深さの条件の定義に揃える」: the depth condition's definition, owner 2026-11-04)."""
        return destruction_means.Means(self, snapshot).departure_uses()

    def _supplies_destruction(self, snapshot: Snapshot, item) -> bool:
        """``item`` adds a *Destruction* means by the depth condition's definition
        (destruction_means ``supplies``: a staff the worn loadout makes reliable; a
        scroll never does): the departure buys, takes from the Home and counts it."""
        return destruction_means.Means(self, snapshot).supplies(item)

    def _has_destruction_method(self, snapshot: Snapshot) -> bool:
        """The depth condition's *Destruction* means (destruction_means ``depth_gate``,
        destruction_use.holds_means; owner 2026-11-16 「深さの条件の定義に揃える」)."""
        return destruction_means.Means(self, snapshot).depth_gate()

    def _release_warning_refusal(self, target: Position) -> None:
        """A trap's latch ends when its cell is crossed; an engagement claim on it stays."""
        self._warning_refused_cells.discard(target)
        if target not in self._engagement_owned_avoid_cells:
            self._engagement_avoid_cells.discard(target)

    def _latch_warning_refusal(self, target: Position) -> None:
        self._warning_refused_cells.add(target)
        self._engagement_avoid_cells.add(target)
        if self._loot_target == target:
            self._release_claim_goal("loot-warning-refused", target, owners=CLAIM_LOOT_OWNERS)
            self._loot_target = None
        if target in self._explore_path:
            self._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
