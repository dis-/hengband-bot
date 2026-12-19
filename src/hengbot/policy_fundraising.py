from __future__ import annotations
from hengbot import combat_answer, return_start, search_ban, unwieldable_digger
from hengbot import damaging_ground, locked_doors, me_capability, mining_loadout, status_cure, tunnel_feasibility, walkout_dig
from hengbot import item_reservation
from hengbot.item_reservation import reserved_item_command

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, replace
from heapq import heappop, heappush
from itertools import count

from hengbot.town_hold import (
    ENTRANCE_OWNERS as CLAIM_ENTRANCE_OWNERS,
    EXPLORE_GOAL_OWNERS as CLAIM_EXPLORE_GOAL_OWNERS,
    LOOT_OWNERS as CLAIM_LOOT_OWNERS,
)
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.model import (
    DUNGEON_YEEK_CAVE,
    STORE_ALCHEMIST,
    STORE_GENERAL,
    STORE_HOME,
    STORE_MAGIC,
    STORE_TEMPLE,
    SV_SCROLL_STAR_REMOVE_CURSE,
    TVAL_SCROLL,
    TVAL_STAFF,
    TVAL_WAND,
    TVAL_FOOD,
    GridState,
    InventoryItem,
    MonsterState,
    Position,
    Snapshot,
    StoreItem,
)
from hengbot.policy_constants import (
    BARREN_FLOOR_SKIP_THRESHOLD,
    DETECTION_SCROLL_BUFFER,
    DIGGER_WIELD_LIMIT,
    EAT_KEY,
    ExplorationPathOutcome,
    FOOD_MIN_SVAL,
    FOOD_TYPE_MANA,
    FUNDRAISING_DETECTION_BASE_PRICE,
    FUNDRAISING_DIGGER_BASE_PRICE,
    FUNDRAISING_GOLD_TARGET,
    FUNDRAISING_KIT_MARGIN,
    FUNDRAISING_UPSTAIRS_DOOR_ATTEMPT_LIMIT,
    MINING_ABORT_REASON_PREFIX,
    MINING_ABORT_UNIQUE_RACE_IDS,
    MINING_COMBAT_CONTACT_LIMIT,
    MINING_DETECTION_RADIUS,
    MINING_NAVIGATION_REVISIT_LIMIT,
    MINING_OSCILLATION_RETARGET_LIMIT,
    MINING_ROUTE_REVISIT_LIMIT,
    MINING_STALL_LIMIT,
    MINING_SWEEP_HARD_LIMIT,
    MINING_SWEEP_NO_PROGRESS_LIMIT,
    MINING_THREAT_FREE_LIMIT,
    NEIGHBOR_OFFSETS,
    OPEN_KEY,
    PACK_CAPACITY,
    RECALL_MIN_DEPTH,
    REFILL_KEY,
    SEARCH_KEY,
    SECRET_WALL_DETECT,
    SECRET_WALL_SEARCH,
    SECRET_WALL_WALK,
    STUCK_ESCAPE_LIMIT,
    TUNNEL_KEY,
    UP_STAIRS_KEY,
    WAIT_KEY,
)

SCAVENGE_RUN_TURN_LIMIT = 10_000
# A blind income run rests until it sees again (status_cure.wait_for_sight_key).
FUNDRAISING_WAIT_SIGHT_REASON = "fundraise:wait-sight"
# Owner decision 2026-10-15: after the 10,000-turn run, return to town promptly. A return that has
# not found the up staircase this many game turns later reads Recall instead of wandering on
# (Linux soak 2026-10-15 20:41-22:41: two hours of fundraise:seek-upstairs-wander on Yeek 1F).
SCAVENGE_RETURN_GRACE_TURNS = 2_000


def _exit_stairs_predicate(policy, snapshot, stairs: Position):
    """The latched return's staircase only (one goal kind for goal_route)."""
    def predicate(grid: GridState) -> bool:
        return grid.position == stairs and policy._is_upstairs_target(snapshot, grid)
    return predicate


@dataclass(frozen=True)
class FundraisingPurpose:
    identity: int
    mode: str
    # The run left without carried food (``food_waived``); the name is kept for the pickled
    # purposes of the town-arrival checkpoints.
    first_run_food_waiver: bool


@dataclass(frozen=True)
class FundraisingTransportChild:
    purpose_id: int
    direction: str
    from_floor: tuple[int, int, int]
    posted_sequence: int
    state: str = "posted"


@dataclass(frozen=True)
class FundraisingPurposeRecord:
    """Separate purpose ledger: floor-change claims cannot own economic work.

    The claim register holds only the currently selected Reach/Observe child.
    This record survives that child's completion; failed purposes retain their
    identity for the fundraising admission bar to read on the next town row.
    """

    purpose: FundraisingPurpose
    status: str = "active"
    child: FundraisingTransportChild | None = None
    failure: str | None = None


@dataclass(frozen=True)
class FundraisingFacts:
    carried_edible: bool
    hungry: bool
    light_ready: bool
    pack_full: bool
    objective_achieved: bool
    procurement_exhausted: bool
    first_run: bool
    known_treasure: bool
    mode: str


@dataclass(frozen=True)
class FundraisingVerdict:
    may_depart: bool
    may_continue: bool
    must_return: bool
    needs_procurement: bool


def food_waived(facts: FundraisingFacts) -> bool:
    """Whether a 1F run may leave town without carried food: the food is nowhere to be had this
    visit (``procurement_exhausted``: Home holds none and the food store's shelf has none the
    purse pays) and the character is not hungry, or it is the character's first run.

    The run's own survival return (``fundraising_run_verdict``: hungry with nothing edible) brings
    it back before the hunger matters, and the gold it digs buys the food on the return.
    MAINTAINABILITY.md rule 2: food the purse cannot buy is no reason to stand in town.  n1-e
    life-016 2026-12-17 12:26 (Zombie Magic-Eater Lv8, food normal, 20 gold, the Magic shop's
    cheapest device 341): the waiver was the first run's alone, the mining set refused
    ``fundraising-no-food`` and the town end stopped on town:blocked:survival:food_ready three
    times."""
    return facts.procurement_exhausted and (facts.first_run or not facts.hungry)


def fundraising_run_verdict(
    facts: FundraisingFacts, purpose: FundraisingPurpose | None
) -> FundraisingVerdict:
    """One food and survival decision for town admission and income floors."""
    waiver = ((purpose.first_run_food_waiver and (facts.first_run or not facts.hungry))
              if purpose is not None else food_waived(facts))
    food_admitted = facts.carried_edible or waiver
    survival_return = facts.hungry and not facts.carried_edible
    gold_return = (facts.objective_achieved
                   and (facts.mode == "scavenge" or not facts.known_treasure))
    must_return = (survival_return or facts.pack_full
                   or gold_return or not facts.light_ready)
    return FundraisingVerdict(
        may_depart=food_admitted and facts.light_ready and not facts.pack_full
        and not facts.hungry,
        may_continue=food_admitted and not must_return,
        must_return=must_return,
        needs_procurement=not facts.carried_edible and not waiver,
    )


class FundraisingMixin:

    def _fundraising_gold_target(self) -> int:
        target = getattr(self, "_supply_stockout_gold_target", None)
        return FUNDRAISING_GOLD_TARGET if target is None else target

    def _fundraising_gold_return_applies(self) -> bool:
        """Whether reaching the gold target is a return trigger for this run.

        A no-safe-destination set has no gold objective (2026-10-19), and a
        restock time-pass mines its floor out (``_restock_time_pass_run``).
        """
        if getattr(self, "_no_safe_destination_set", False):
            return False
        return not self._restock_time_pass_run()

    def _restock_time_pass_run(self) -> bool:
        """Whether this run exists to pass a shop's restock time, not for gold.

        The Identify-staff and recall stock-out runs ("one Yeek Cave 1F mining
        run, then retry") and the Magic-Eater staff sequence's stock-out run
        (D35, me_staff_sequence.mines_floor_out) are ordinary mining runs: a
        shelf restocks only after 10,000 game turns (store/cmd-store.cpp:94,
        STORE_TICKS), so a run that returns on the gold target as it lands
        passes no time.  n1-a life-453 (2026-11-01 00:57, 20,202 gold) took
        the Identify-staff run's stairs down and straight back up, found Magic
        still sold out and stopped as town:blocked:departure-unsatisfiable.
        """
        from hengbot.me_staff_sequence import mines_floor_out
        from hengbot.town_end_mining import outstanding
        return bool(getattr(self, "_identify_staff_mining_plan", False)
                    or getattr(self, "_recall_stockout_mining_plan", False)
                    or mines_floor_out(self)
                    # The town end's retry cycle (town_end_mining).
                    or outstanding(self))

    def _open_one_mining_run(self) -> None:
        """Open a one-run mining set in preparation mode.

        The preparation owners fetch or buy the kit; the mining departure
        keeps its own gates (``_mining_departure_ready``).  Its one caller is
        the town end's retry cycle (town_end_mining), a departure that cannot
        leave.  The town end starts it only when its ``mining_startable`` holds, which reads the
        one rule (fundraising_route ``dives`` for ``TOWN_END_CYCLE``: a 50F+ character with gold
        does not mine); here, with no board, the gate keeps the set.
        """
        from hengbot import fundraising_route
        fundraising_route.open_set(self, None, fundraising_route.TOWN_END_CYCLE)
        self._planned_mining_runs = 1
        self._identify_staff_mining_plan = False
        self._recall_stockout_mining_plan = False
        self._no_safe_destination_set = False
        self._mining_runs_completed = 0
        self._town_store_attempted.clear()
        self._retire_town_errand_plan_for_rebuild()

    def _post_fundraising_departure(self, snapshot: Snapshot) -> None:
        """Open the run's purpose and post its departure at the walk-in's envelope.

        Every walk-in from town into the mining floor (``WALK_IN_DEPARTURE_REASONS``) opens
        it here, whichever rung chose the entrance: the ordinary descent, and the repetition
        remedy's entry (policy_town).  It was opened only by the descent rung, so the remedy's
        entry reached the floor with no purpose and stopped there as a contract conflict
        (n1-a life-531 2026-11-18 18:15).  An active purpose continues; otherwise a new one
        is opened from this board's facts.
        """
        facts = self._fundraising_facts(snapshot)
        prior = self._fundraising_purpose_record
        self._fundraising_run_purpose = (
            prior.purpose
            if prior is not None and prior.status == "active"
            else FundraisingPurpose(
                identity=self._decision_sequence,
                mode=self._fundraising_mode,
                first_run_food_waiver=not facts.carried_edible and food_waived(facts),
            )
        )
        self._fundraising_runs_started = (self._fundraising_runs_started or 0) + 1
        self._post_fundraising_transport(snapshot, "depart")

    def _post_fundraising_transport(
        self, snapshot: Snapshot, direction: str
    ) -> None:
        purpose = getattr(self, "_fundraising_run_purpose", None)
        if purpose is None:
            return
        record = getattr(self, "_fundraising_purpose_record", None)
        if record is None or record.purpose != purpose:
            record = FundraisingPurposeRecord(purpose)
        self._fundraising_purpose_record = replace(
            record, child=FundraisingTransportChild(
                purpose.identity, direction, tuple(snapshot.floor_key),
                self._decision_sequence,
            ),
        )

    def _observe_fundraising_transport(self, snapshot: Snapshot) -> bool:
        """Complete only the matching transport child, never its purpose."""
        if not getattr(self, "_crossarea_fundraising_enforced", False):
            return True
        record = getattr(self, "_fundraising_purpose_record", None)
        if record is None:
            return True
        child = record.child
        if child is not None and child.state == "posted":
            if tuple(snapshot.floor_key) != child.from_floor:
                if (child.direction == "return" and not snapshot.in_town
                        and snapshot.floor_key[0] == child.from_floor[0]
                        and 0 < snapshot.dungeon_level < child.from_floor[1]):
                    # A return that starts below Yeek 1F climbs one floor at a time
                    # (2026-10-15 soak: 2F -> 1F stopped as wrong-destination). A
                    # shallower floor of the same dungeon is progress: the return
                    # stays posted from here.
                    self._fundraising_purpose_record = replace(
                        record, child=replace(child, from_floor=tuple(snapshot.floor_key)),
                    )
                    return True
                expected = (snapshot.in_town if child.direction == "return"
                            else snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
                            and snapshot.dungeon_level == 1)
                if not expected or child.purpose_id != record.purpose.identity:
                    self._fundraising_purpose_record = replace(
                        record, status="failed", failure="wrong-destination",
                    )
                    return False
                record = replace(record, child=replace(child, state="complete"))
        if (record.status == "active"
                and snapshot.player.gold >= self._fundraising_gold_target()):
            record = replace(record, status="complete")
        self._fundraising_purpose_record = record
        return record.status != "failed"

    def _fundraising_facts(self, snapshot: Snapshot) -> FundraisingFacts:
        food_store = (STORE_MAGIC if snapshot.player.food_type == FOOD_TYPE_MANA
                      else STORE_GENERAL)
        home_known = (not self._home_available_for_probe(snapshot)
                      or self._home_knowledge_current)
        home_edible = self._home_food_candidate(snapshot) is not None
        # The food store's shelf of this visit (the open page, or the page seen this visit before
        # its restock) answers whether the purse buys food now; the life's latch of an affordable
        # shelf seen once answers only while no page of this visit is known.  n1-e life-016
        # 2026-12-17: the latch and the store attempt the town end's adoption clears
        # (town_end_mining ``adopt_open_set``) kept the food "procurable" with 20 gold against a
        # 341-gold shelf.
        page = (self._current_town_supplier_page(snapshot, food_store)
                if snapshot.in_town else None)
        if page is not None:
            shop_affordable = any(
                self._fundraising_food_ware(snapshot, item)
                and item_reservation.purchase_funded(self, snapshot, item, 1)
                for item in page.items)
        else:
            shop_affordable = getattr(self, "_fundraising_affordable_food_seen", False)
        exhausted = (home_known and not home_edible and not shop_affordable
                     and (page is not None or food_store in self._town_store_attempted))
        runs_started = getattr(self, "_fundraising_runs_started", None)
        first_departure_proven = (
            runs_started == 0
            or (runs_started is None
                and getattr(snapshot, "protocol_version", 0) >= 3
                and getattr(snapshot, "visited_town_ids", None) is not None
                and DUNGEON_YEEK_CAVE not in snapshot.entered_dungeon_ids)
        )
        return FundraisingFacts(
            carried_edible=self._find_edible(snapshot) is not None,
            hungry=snapshot.player.hungry,
            light_ready=self._fundraising_light_ready(snapshot),
            pack_full=len(snapshot.inventory) >= PACK_CAPACITY,
            objective_achieved=(snapshot.player.gold >= self._fundraising_gold_target()
                                and self._fundraising_gold_return_applies()),
            procurement_exhausted=exhausted,
            first_run=(first_departure_proven if snapshot.in_town
                       else runs_started == 1),
            known_treasure=(bool(self._known_treasure)
                            and getattr(self, "_supply_stockout_gold_target", None) is None),
            mode=self._fundraising_mode,
        )

    def _fundraising_food_ware(self, snapshot: Snapshot, item) -> bool:
        """A shelf row the run's food procurement buys as food: a ration-class food, or for a mana
        eater a device the food count credits (magic_eater_devices ``is_mana_food_ware``)."""
        if snapshot.player.food_type == FOOD_TYPE_MANA:
            from hengbot.magic_eater_devices import is_mana_food_ware  # import cycle
            return is_mana_food_ware(self, snapshot, item)
        return item.tval == TVAL_FOOD and item.sval >= FOOD_MIN_SVAL

    def _fundraising_kit_secured(self, snapshot: Snapshot) -> bool:
        """Whether the minimum mining kit is physically in the pack/equipment."""
        return (
            self._has_digging_tool(snapshot)
            and self._count_treasure_detection_scrolls(snapshot) > 0
        )

    def _fundraising_kit_reserve(self, snapshot: Snapshot) -> int:
        """Gold to retain for whichever minimum mining-kit pieces are missing."""
        if (
            self._has_withdrawable_digging_tool(snapshot)
            and self._has_withdrawable_treasure_detection(snapshot)
        ):
            return 0
        digger_price = FUNDRAISING_DIGGER_BASE_PRICE
        detection_price = FUNDRAISING_DETECTION_BASE_PRICE
        if snapshot.store is not None:
            observed_diggers = [
                it.price for it in snapshot.store.items if it.is_digging_tool
            ]
            observed_detection = [
                it.price
                for it in snapshot.store.items
                if it.is_treasure_detection_scroll
            ]
            if observed_diggers:
                digger_price = min(observed_diggers)
            if observed_detection:
                detection_price = min(observed_detection)
        needed = FUNDRAISING_KIT_MARGIN
        if not self._has_withdrawable_digging_tool(snapshot):
            needed += digger_price
        if not self._has_withdrawable_treasure_detection(snapshot):
            needed += detection_price
        return needed

    def _has_known_fundraising_detection(self, snapshot: Snapshot) -> bool:
        # An open Home page does not erase detection known on its other pages.
        return self._has_withdrawable_treasure_detection(snapshot) or any(
            item.is_treasure_detection_scroll for item in self._home_knowledge_items
        )

    def _detectionless_scavenge_allowed(self, snapshot: Snapshot) -> bool:
        """Allow scavenge for dear offers or a fully observed stock-out."""
        has_known_detection = self._has_known_fundraising_detection(snapshot)
        pages = dict(self._town_supplier_stock)
        if snapshot.store is not None and snapshot.store.store_type != STORE_HOME:
            pages[snapshot.store.store_type] = snapshot.store
        prices = [
            item.price for page in pages.values() for item in page.items
            if item.is_treasure_detection_scroll and item.count > 0
        ]
        if prices:
            return (
                not has_known_detection
                and min(prices) > snapshot.player.gold
            )
        page = (
            snapshot.store
            if snapshot.store is not None
            and snapshot.store.store_type == STORE_ALCHEMIST
            else self._town_supplier_stock.get(STORE_ALCHEMIST)
        )
        observation = self._town_supplier_stock_observations.get(
            STORE_ALCHEMIST
        )
        supplier_observed = bool(
            (
                snapshot.store is not None
                and snapshot.store.store_type == STORE_ALCHEMIST
            )
            or (
                observation is not None
                and observation[0] == self._effective_town_id(snapshot)
                and observation[1] <= snapshot.turn
            )
        )
        return bool(
            not has_known_detection
            and supplier_observed
            and page is not None
            and self._home_knowledge_current
            and not self._home_knowledge_invalidated
        )

    def _diggerless_scavenge_allowed(self, snapshot: Snapshot) -> bool:
        """Scavenge 1F with the carried detection: no digger can be had.

        Owner 2026-10-23 (c4-a life-016): when the recall cannot be bought and
        mining is impossible, sell the surplus, then use the carried Treasure
        Detection to walk 1F and come back by the stairs (the 10,000-turn
        scavenge bound).  n1-a life-454 (2026-11-01, Lv8 after Q1, 189 gold)
        held eight scrolls, no digger, and the General store sold none it
        could pay for; fundraising waited in ``prepare`` until the town
        owners retired.  In town this visit's General page decides; on the
        floor the run keeps what town decided (``_scavenge_without_digger``).
        """
        if self._has_withdrawable_digging_tool(snapshot):
            return False
        if not snapshot.in_town:
            return bool(getattr(self, "_scavenge_without_digger", False))
        page = (self._current_town_supplier_page(snapshot, STORE_GENERAL)
                or self._general_shelf_evidence_page(snapshot))
        # "Can a digger be had" is the composer's answer (policy_supply ``_shelf_row_composable``
        # and, above, ``_home_digger_takeable``): the purse above the fare, the pack, the weight.
        return bool(
            self._count_treasure_detection_scrolls(snapshot) > 0 and page is not None
            and not any(item.is_digging_tool and self._shelf_row_composable(snapshot, item)
                        for item in page.items))

    def _general_shelf_evidence_page(self, snapshot: Snapshot):
        """The General store's remembered page the town plan trusts, else None.

        The need registry skips a stop whose shelf was observed within its
        restock window (policy_instore ``_shelf_evidence_skips_need``, design
        3.3.3), so a General shelf seen on the previous visit is never seen
        again on this one.  n1-c life-210 (2026-11-15 04:58, Lv8 after Q1, 481
        gold, no digger, 11 Treasure Detection): the General page of 100978
        (シャベル 1,186, no affordable digger) kept the General stop out of the
        104379 visit, ``_current_town_supplier_page`` found no page of this
        visit, the set stayed in ``prepare`` and stopped on
        town:blocked:survival:recall_departure_ready (1 of 9).  The same
        evidence that drops the stop answers this question.
        """
        record = self._in_store_attribute("_shelf_evidence").get("pages", {}).get(
            (self._effective_town_id(snapshot), STORE_GENERAL))
        if record is None or not self._shelf_evidence_valid(record, snapshot.turn):
            return None
        return self._shelf_page_after_trades(record)

    def _settle_diggerless_scavenge(self, snapshot: Snapshot) -> bool:
        """Turn a mining set that cannot have a digger into the 1F scavenge (one answer).

        Owner 2026-10-23 (``_diggerless_scavenge_allowed``): with no digger to be had, the carried
        Treasure Detection walks 1F instead.  The question "can a digger be had" is that
        predicate's alone: the mining departure's own fallback (Home and General attempted in
        this set) never came for a General shelf seen before the set opened, which the town plan
        then skipped on its shelf evidence.  n1-b life-420 (2026-11-28 08:31, Klackon Magic-Eater
        Lv1): Q34 bought 16 torches and released the character (strategy-force:dps), the poverty
        set bought 3 Treasure Detection with 52 gold, the General page (Pick 155) had no digger
        for it, and ``mine`` waited for the General store's attempt until the town end stopped
        as town:blocked:unmet:food_ready, three times in 35 seconds.
        """
        if (self._fundraising_mode not in {"prepare", "mine"}
                or self._has_digging_tool(snapshot)
                or not self._diggerless_scavenge_allowed(snapshot)):
            return False
        self._settle_fundraising_detection(snapshot)
        return self._fundraising_mode == "scavenge"

    def _scavenge_allowed(self, snapshot: Snapshot) -> bool:
        """The fundraising poverty exceptions that walk 1F instead of mining."""
        return (self._detectionless_scavenge_allowed(snapshot)
                or self._diggerless_scavenge_allowed(snapshot))

    def _settle_fundraising_detection(self, snapshot: Snapshot) -> int | None:
        """Select the poverty exception or retain the existing kit supplier."""
        if self._scavenge_allowed(snapshot):
            if self._fundraising_mode != "scavenge" or snapshot.in_town:
                self._scavenge_run_start_turn = None
            if snapshot.in_town:
                self._scavenge_without_digger = not self._detectionless_scavenge_allowed(snapshot)
            self._fundraising_mode = "scavenge"
            self._scavenge_entry_gold = snapshot.player.gold
            return None
        self._scavenge_without_digger = False
        self._fundraising_mode = "prepare"
        self._planned_mining_runs = None
        if self._count_treasure_detection_scrolls(snapshot) > 0:
            self._activate_partial_mining_plan(snapshot)
            return None
        supplier = (
            STORE_HOME if self._has_known_fundraising_detection(snapshot)
            else STORE_ALCHEMIST
        )
        self._town_restock_suppressed = False
        page = self._current_town_supplier_page(snapshot, supplier)
        if (page is not None and not any(
                item.is_treasure_detection_scroll and item.count > 0
                and item.price <= snapshot.player.gold for item in page.items)):
            self._retry_after_store_restock(snapshot, (supplier,))
        else:
            self._rearm_town_store_for_new_work(supplier)
        return supplier

    def _fundraising_food_ready(self, snapshot: Snapshot) -> bool:
        """Carry edible food; waive only a proven first run after Home/shop."""
        if self._find_edible(snapshot) is not None:
            return True
        return not fundraising_run_verdict(
            self._fundraising_facts(snapshot), None
        ).needs_procurement

    def _fundraising_supplies_ready(self, snapshot: Snapshot) -> bool:
        scrolls_needed = self._mining_detection_scroll_target(snapshot)
        return (
            self._fundraising_food_ready(snapshot)
            and self._count_treasure_detection_scrolls(snapshot)
            >= scrolls_needed
            and self._has_digging_tool(snapshot)
        )

    def _mining_detection_scroll_target(self, snapshot: Snapshot) -> int:
        remaining_runs = max(
            0,
            self._effective_mining_run_target() - self._mining_runs_completed,
        )
        return remaining_runs

    def _mining_detection_stock_target(self, snapshot: Snapshot) -> int:
        """Scroll count shared by town purchasing and pack retention."""
        return self._mining_detection_scroll_target(snapshot) + DETECTION_SCROLL_BUFFER

    def _fundraising_light_ready(self, snapshot: Snapshot) -> bool:
        """Whether level-one fundraising can start with a working light."""
        if self._expedition_light_ready(snapshot):
            return True
        return self._fundraising_wieldable_light(snapshot) is not None

    def _fundraising_wieldable_light(
        self, snapshot: Snapshot
    ) -> InventoryItem | None:
        """Return a carried light that can satisfy expedition readiness."""
        candidate = self._find_light(snapshot, include_unknown=False)
        if candidate is not None:
            return candidate if self._is_usable_light(candidate) else None
        if not self._unknown_light_last_resort(snapshot):
            return None
        candidate = self._find_light(snapshot)
        if (
            candidate is not None
            and candidate.is_lantern
            and not self._oil_below_departure_target(snapshot)
        ):
            return candidate
        return None

    def _fundraising_wield_light_key(self, snapshot: Snapshot, light) -> str | None:
        self.last_reason = "fundraise:wield-light"
        key = self._equipment_wield(snapshot, "light-loadout", light, "light")
        if key is not None:
            self._offer_execution(
                key, producer="fundraising",
                work_id="fundraise:wield-light",
                next_step="fundraising.wield-light",
                expected_effect="light-equipped",
            )
        else:
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:wield-light",
                cause="light-wield-unavailable",
            )
        return key

    def _fundraising_mining_requirements(
        self, snapshot: Snapshot
    ) -> tuple[int, int] | None:
        """Share the mining-only requirement targets with procurement."""
        if self._fundraising_mode not in {"prepare", "mine", "scavenge"}:
            return None
        return self._mining_detection_scroll_target(snapshot), 2

    def _affordable_star_remove_curse(self, snapshot: Snapshot) -> StoreItem | None:
        store = snapshot.store
        if store is None or store.store_type != STORE_TEMPLE:
            return None
        ware = next(
            (
                item for item in store.items
                if item.tval == TVAL_SCROLL
                and item.sval == SV_SCROLL_STAR_REMOVE_CURSE
                and item.price <= snapshot.player.gold
                and not me_capability.replaced_by_absorbed(
                    self, snapshot, item, me_capability.PURCHASE)
            ),
            None,
        )
        if ware is not None:
            self._star_remove_curse_shelf_seen = True
        if (
            ware is None
            or self._star_remove_curse_reserve_buy_inflight is not None
            or (
                not self._has_unremovable_curse_target(snapshot)
                and not self._star_remove_curse_reserve_purchase_needed(snapshot)
            )
            or (
                self._has_unremovable_curse_target(snapshot)
                and bool(self._home_star_remove_curse_count)
            )
        ):
            return None
        return ware

    def _mining_departure_ready(self, snapshot: Snapshot) -> bool:
        """Whether a mining trip in town passes its own departure gates.

        The descent gate is the one owner of what a mining departure needs
        (return ticket, food, light, the mining kit and health); asked here
        without disturbing the refusal the next descent records.
        """
        if not snapshot.in_town or self._fundraising_mode != "mine":
            return False
        reason = self._descent_refusal_reason
        try:
            return not self._descent_is_blocked(snapshot)
        finally:
            self._descent_refusal_reason = reason

    def _fundraising_departure_ready(self, snapshot: Snapshot) -> bool:
        if getattr(self, "_crossarea_fundraising_enforced", False):
            record = getattr(self, "_fundraising_purpose_record", None)
            if record is not None and record.status == "failed":
                return False
            facts = self._fundraising_facts(snapshot)
            if not fundraising_run_verdict(facts, None).may_depart:
                return False
        player = snapshot.player
        base_ready = (
            self._fundraising_food_ready(snapshot)
            and not self._remove_curse_service_available(snapshot)
            and not player.hungry
            and self._fundraising_light_ready(snapshot)
            and player.hp >= player.max_hp
            and player.mp >= player.max_mp
            and self._temporary_status_clear(snapshot)
        )
        if not base_ready:
            return False
        if self._fundraising_mode == "mine":
            if any(item.slot == "main_hand" and item.is_cursed
                   for item in snapshot.equipment):
                return False
            detection_count = self._count_treasure_detection_scrolls(snapshot)
            # The mining kit's target is the readiness table's mining row
            # (_fundraising_mining_requirements, departure_readiness).
            detection_target, _digger_target = self._fundraising_mining_requirements(snapshot)
            detection_ready = (
                detection_count >= detection_target
                or (
                    detection_count > 0
                    and STORE_HOME in self._town_store_attempted
                    and STORE_ALCHEMIST in self._town_store_attempted
                )
            )
            food_ready = self._fundraising_food_ready(snapshot)
            digger_ready = self._has_digging_tool(snapshot) or (
                STORE_HOME in self._town_store_attempted
                and STORE_GENERAL in self._town_store_attempted
            )
            return detection_ready and food_ready and digger_ready
        return True

    def _fundraising_combat_equipment_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        if (
            self._fundraising_mode not in {"mine", "scavenge"}
            or snapshot.floor_key[0] != DUNGEON_YEEK_CAVE
            or snapshot.dungeon_level != 1
        ):
            return None
        active_adjacent = [
            monster for monster in hostiles
            if monster.distance <= 1 and not monster.asleep
        ]
        if self._equipped_digging_tool(snapshot) is not None:
            ranged = self._ranged_attack_key(snapshot, hostiles, active_adjacent)
            if ranged is not None:
                return ranged
        if (
            not active_adjacent
            or self._mining_combat_contact_streak < MINING_COMBAT_CONTACT_LIMIT
        ):
            return None
        restore = self._restore_mining_combat_hand_key(
            snapshot, "melee:restore-weapon", goal=mining_loadout.ROLLBACK_GOAL
        )
        if restore is not None:
            return restore
        return None

    @claims(ClaimOwner.FUNDRAISING)
    def _mining_unbeatable_unique_abort_key(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> str | None:
        """End a mining run on sighting a unique the owner rules out.

        Owner 2026-10-31: 「採掘中に『グレーター・ヘル=ビースト』に出会ったら
        採掘を切り上げて地上に戻る。序盤の攻撃力では倒せないし非効率。」
        (n1-c life-045 threw torches, fired devices and meleed one for
        thousands of turns on Yeek cave 1F.)  Seen or detected, it latches
        the ordinary fundraising return and takes that run's exit; ordinary
        flight still owns the turn when it applies (survival first).
        """
        if (
            self._fundraising_mode not in {"mine", "scavenge"}
            or snapshot.floor_key[0] != DUNGEON_YEEK_CAVE
            or snapshot.dungeon_level != 1
            or not any(
                monster.hostile
                and monster.race_id in MINING_ABORT_UNIQUE_RACE_IDS
                for monster in (*snapshot.visible_monsters,
                                *snapshot.detected_monsters)
            )
        ):
            return None
        self._mining_abort_floor = snapshot.floor_key
        return_start.start(self)
        if self._should_flee(snapshot, hostiles, adjacent):
            return None
        key = self._leave_fundraising_floor(snapshot)
        exit_reason = self.last_reason.removeprefix("fundraise:")
        self.last_reason = f"{MINING_ABORT_REASON_PREFIX}:{exit_reason}"
        return key

    def _mining_abort_latched(self, snapshot: Snapshot) -> bool:
        """The ruled-out unique ended the mining run on this floor (the abort above)."""
        return (
            getattr(self, "_mining_abort_floor", None) == snapshot.floor_key
            and snapshot.dungeon_level > 0
        )

    @claims(ClaimOwner.FUNDRAISING)
    def _mining_abort_exit_key(
        self, snapshot: Snapshot, threats: list[MonsterState]
    ) -> str | None:
        """The aborted run's exit where the flight could only wait in place.

        n1-c life-193 (Lv8, Yeek cave 1F, 2026-11-10 19:3x): the abort latched
        the return on sighting a sleeping Greater Hell-Beast 17-18 cells away,
        then the flight owned every board (owner 2026-11-07 「眠っている敵でも
        強い敵からは離れる」), found no cell farther from it and no escape scroll
        (Recall is not one), and waited 194 times at a dead end 5 cells from the
        known up stairs with 9 Recall scrolls, until the loop detector.  The
        exit is already decided (owner 2026-10-31 「採掘を切り上げて地上に戻る」),
        so the wait takes it instead: the stairs underfoot, else a step toward
        them that comes no nearer any threat (a nearer step is the one the
        flight walks back), else a Recall read (owner 2026-11-04 「視界内に起きた
        敵がいなければ撃つより先に帰還を読む」), else the wait.  An active
        recall is waited for under the abort's name.
        """
        if not self._mining_abort_latched(snapshot):
            return None
        player = snapshot.player
        here = snapshot.grid_at(player.position)
        prefix = MINING_ABORT_REASON_PREFIX
        if here is not None and self._is_upstairs_target(snapshot, here):
            self.last_reason = f"{prefix}:ascend"
            self._offer_execution(
                UP_STAIRS_KEY, producer="fundraising",
                work_id=f"fundraise:abort:ascend:{snapshot.floor_key}",
                next_step="fundraising.ascend.send",
                expected_effect="floor-change",
                continuation="fundraising.observe-town-arrival",
            )
            return UP_STAIRS_KEY
        if player.recalling:
            self.last_reason = f"{prefix}:wait-recall"
            from hengbot import recall_wait_rest  # leaf
            wait = recall_wait_rest.key(self, snapshot)
            self._offer_execution(
                wait, producer="fundraising",
                work_id="fundraise:abort:recall-wait",
                next_step="fundraising.observe-recall-arrival",
                expected_effect="floor-change",
            )
            return wait
        step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
        if step is not None and all(
            self._monster_cast_distance(step, monster.position)
            >= self._monster_cast_distance(player.position, monster.position)
            for monster in threats
        ):
            self.last_reason = f"{prefix}:seek-upstairs"
            self._declare_reach(step)
            return self._fundraising_return_route_key(
                self._step_toward(snapshot, step),
                step="fundraising.seek-upstairs",
                work_id="fundraise:abort:upstairs-step",
            )
        recall = self._find_recall_scroll(snapshot)
        if (
            recall is not None
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
        ):
            self.last_reason = f"{prefix}:recall"
            key = self._town_producer_entry(
                "_read_dungeon_recall_scroll_key",
                lambda: self._read_key(snapshot, recall), family="departure", board=snapshot)
            self._offer_execution(
                key, producer="fundraising",
                work_id="fundraise:abort:recall",
                next_step="fundraising.recall.send",
                arguments=(recall.slot,), expected_effect="recall-activated",
                continuation="fundraising.observe-recall-arrival",
            )
            return key
        return None

    def _update_mining_combat_streaks(
        self,
        snapshot: Snapshot,
        hostiles: list[MonsterState],
        adjacent: list[MonsterState],
    ) -> None:
        """Advance mining re-arm hysteresis exactly once per decision."""
        mining = (
            self._fundraising_mode in {"mine", "scavenge"}
            and snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and snapshot.dungeon_level == 1
        )
        if not mining:
            self._mining_combat_contact_streak = 0
            self._mining_threat_free_streak = 0
            return
        if mining_loadout.awake(adjacent):
            self._mining_combat_contact_streak += 1
            self._mining_threat_free_streak = 0
        elif not mining_loadout.awake(hostiles):
            # A sleeping hostile does not keep the weapon on (the strip and
            # its rollback read the same predicate, mining_loadout.awake).
            self._mining_combat_contact_streak = 0
            self._mining_threat_free_streak += 1
        else:
            self._mining_combat_contact_streak = 0
            self._mining_threat_free_streak = 0

    def _fundraising_return_route_key(
        self, key: str | None, *, step: str, work_id: str,
        expected_effect: str = "upstairs-route-progress",
        continuation: str = "fundraising.return-to-town",
    ) -> str | None:
        """The income return producer names its chosen escape step."""
        if key is None:
            self._offer_execution_no_step(
                producer="fundraising", work_id=work_id,
                cause=f"{step}-unavailable",
            )
        else:
            self._offer_execution(
                key, producer="fundraising", work_id=work_id,
                next_step=step, expected_effect=expected_effect,
                continuation=continuation,
            )
        return key

    @claims(ClaimOwner.FUNDRAISING)
    def _leave_fundraising_floor(
        self, snapshot: Snapshot, *, allow_recall: bool = True
    ) -> str:
        player = snapshot.player
        if player.recalling:
            # An active recall ends the floor by itself, at every depth and
            # whoever read it.  Above RECALL_MIN_DEPTH this return reads none
            # itself, but the livelock leave does: n1-a life-525 (2026-11-15
            # 12:47, Yeek cave 1F, Lv37 Warrior) walked fundraise:seek-upstairs
            # back and forth between (41,22) and (42,23) as a 白イモムシの大群
            # stepped in and out of sight across the corridor to the stairs; the
            # ping-pong guard escalated, livelock:recall-escape read Recall, and
            # the walk went on alternating until the loop detector stopped the
            # bot 25 decisions later, before the countdown ended.
            self.last_reason = "fundraise:wait-recall"
            from hengbot import recall_wait_rest  # leaf
            wait = recall_wait_rest.key(self, snapshot)
            self._offer_execution(
                wait, producer="fundraising",
                work_id="fundraise:return:recall-wait",
                next_step="fundraising.observe-recall-arrival",
                expected_effect="floor-change",
            )
            return wait
        if allow_recall and snapshot.dungeon_level >= RECALL_MIN_DEPTH:
            recall = self._find_recall_scroll(snapshot)
            if (
                recall is not None
                and not player.blind
                and not player.confused
                and self._can_read_scrolls(snapshot)
            ):
                self.last_reason = "fundraise:recall"
                key = self._town_producer_entry(
                    "_read_dungeon_recall_scroll_key",
                    lambda: self._read_key(snapshot, recall), family="departure", board=snapshot)
                self._offer_execution(
                    key, producer="fundraising",
                    work_id="fundraise:return:recall",
                    next_step="fundraising.recall.send",
                    arguments=(recall.slot,), expected_effect="recall-activated",
                    continuation="fundraising.observe-recall-arrival",
                )
                return key
        here = snapshot.grid_at(player.position)
        if here is not None and self._is_upstairs_target(snapshot, here):
            self.last_reason = "fundraise:ascend"
            self._offer_execution(
                UP_STAIRS_KEY, producer="fundraising",
                work_id=f"fundraise:return:ascend:{snapshot.floor_key}",
                next_step="fundraising.ascend.send",
                expected_effect="floor-change",
                continuation="fundraising.observe-town-arrival",
            )
            return UP_STAIRS_KEY
        # The exit this return already chose keeps the floor's return (n1-b
        # life-365, _fundraising_exit_latch_key).
        latched = self._fundraising_exit_latch_key(snapshot)
        if latched is not None:
            return latched
        # Before the confined-cycle break below: picking a lock holds the
        # player on one cell, which that break would read as an oscillation.
        door_key = self._upstairs_door_key(snapshot)
        if door_key is not None:
            return door_key
        # The remembered route to a distant staircase can change as mining
        # reveals terrain, making BFS alternate between two equally short first
        # steps at a junction.  Break that confined cycle before asking BFS for
        # the same step again; the next decision resumes the staircase route.
        # A walk-out dig holds one cell over several decisions: that is no cycle.
        oscillation_cells = (
            set(self._recent)
            if self._is_oscillating() and self.last_reason not in walkout_dig.REASONS
            else set()
        )
        if oscillation_cells:
            step = self._least_visited_neighbor(snapshot)
            if step is not None and step not in oscillation_cells:
                self.last_reason = "fundraise:seek-upstairs"
                self._declare_reach(step)
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, step),
                    step="fundraising.seek-upstairs",
                    work_id="fundraise:return:upstairs-step",
                )
        self._claim_target_capture = []
        try:
            step = self._nearest_goal_step(snapshot, self._upstairs_goal(snapshot))
        finally:
            step_target = self._take_claim_target()
        if step is not None:
            if step_target is not None:
                self._fundraising_exit_latch = (snapshot.floor_key, step_target, None)
            self.last_reason = "fundraise:seek-upstairs"
            self._declare_reach(step_target)
            return self._fundraising_return_route_key(
                self._step_toward(snapshot, step),
                step="fundraising.seek-upstairs",
                work_id="fundraise:return:upstairs-route",
            )
        # The bump leaves by the blow exit: the re-arm first while the mining loadout's digger is
        # in a weapon hand (combat_answer.armed_blow_key), else the bump named as this return's step.
        blocker = self._blocking_escape_melee_key(
            snapshot, self._physical_hostiles(snapshot), self._upstairs_goal(snapshot),
            "fundraise:clear-escape-path",
            blow=lambda target: self._fundraising_return_route_key(
                combat_answer.direct_blow(self, snapshot, target),
                step="fundraising.clear-escape-path",
                work_id="fundraise:return:escape-blocker",
                expected_effect="escape-path-cleared",
            ),
        )
        if blocker is not None:
            return blocker
        run_start = getattr(self, "_scavenge_run_start_turn", None)
        scavenge_return_overdue = (
            self._fundraising_mode == "scavenge" and run_start is not None
            and snapshot.turn - run_start >= SCAVENGE_RUN_TURN_LIMIT + SCAVENGE_RETURN_GRACE_TURNS
            and self._find_recall_scroll(snapshot) is not None
        )
        upstairs_search_expired = (self._stuck_escape_streak >= STUCK_ESCAPE_LIMIT
                                   or scavenge_return_overdue)
        recall = (
            self._find_recall_scroll(snapshot)
            if upstairs_search_expired and allow_recall else None
        )
        if (
            recall is not None
            and not player.blind
            and not player.confused
            and self._can_read_scrolls(snapshot)
        ):
            self._stuck_escape_streak = 0
            return_start.start(self)
            self.last_reason = "fundraise:recall-stuck"
            return self._fundraising_return_route_key(
                self._town_producer_entry(
                    "_read_dungeon_recall_scroll_key",
                    lambda: self._read_key(snapshot, recall), family="departure", board=snapshot),
                step="fundraising.recall-stuck.send",
                work_id="fundraise:return:recall-stuck",
                expected_effect="recall-activated",
            )
        else:
            step = self._explore_step(snapshot)
            if step is not None:
                self.last_reason = "fundraise:seek-upstairs-explore"
                self._declare_explore_goal()
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, step),
                    step="fundraising.explore-for-upstairs",
                    work_id="fundraise:return:explore",
                )
            # No walk reaches a staircase and nothing is left to explore: a carried
            # digger digs out (owner 2026-11-02 「掘って進む」, walkout_dig).
            dig = walkout_dig.key(self, snapshot)
            if dig is not None:
                return self._fundraising_return_route_key(
                    dig, step="fundraising.walkout-dig",
                    work_id="fundraise:return:walkout-dig",
                    expected_effect="escape-tunnel-progress",
                )
            # This owner answers above the ladder's _navigation_livelock_key, so a
            # walker here would never reach it: the no-progress bound is asked
            # before the wander (recall, stairs, a Teleportation, the visible stop).
            if self._nav_exhausted:
                livelock = self._navigation_livelock_key(snapshot)
                if livelock is not None:
                    return livelock
            # Nothing left to explore, no dig, the bound not reached: the up staircase may
            # be behind a secret door, searched as the ordinary return searches it
            # (``_secret_wall_exit``).  n1-a life-537 (2026-11-24 20:55-21:03, Yeek cave 3F,
            # Lv8 Warrior, no Recall) fell through a trap door into two rooms whose exits
            # were secret doors and wandered 1,432 decisions: the search below was asked
            # only while the walk oscillated.
            wall_exit = self._secret_wall_exit(snapshot)
            if wall_exit is not None:
                kind, value, target = wall_exit
                if kind == SECRET_WALL_DETECT:
                    return value
                if kind == SECRET_WALL_SEARCH:
                    self.last_reason = "fundraise:search"
                    return self._fundraising_return_route_key(
                        value, step="fundraising.search-for-upstairs",
                        work_id="fundraise:return:search",
                        expected_effect="wall-observation",
                    )
                self.last_reason = "fundraise:seek-secret-wall"
                self._declare_reach(target)
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, value),
                    step="fundraising.seek-secret-wall",
                    work_id="fundraise:return:secret-wall-route",
                )
            if self._is_oscillating():
                step = self._probe_unknown_step(snapshot)
                if step is not None:
                    self.last_reason = "fundraise:probe"
                    return self._fundraising_return_route_key(
                        self._step_toward(snapshot, step),
                        step="fundraising.probe-for-upstairs",
                        work_id="fundraise:return:probe",
                    )
                here_key = (snapshot.player.position.y, snapshot.player.position.x)
                if (self._search_counts[here_key] < self._secret_search_limit()
                        and not search_ban.banned(snapshot)):
                    self._search_counts[here_key] += 1
                    self.last_reason = "fundraise:search"
                    return self._fundraising_return_route_key(
                        SEARCH_KEY, step="fundraising.search-for-upstairs",
                        work_id="fundraise:return:search",
                        expected_effect="wall-observation",
                    )
            searched_out = self._searched_out_escape(snapshot)
            if searched_out is not None:
                return searched_out
            step = self._least_visited_neighbor(snapshot)
            if step is not None and (
                not oscillation_cells or step not in oscillation_cells
            ):
                self.last_reason = "fundraise:seek-upstairs-wander"
                self._declare_reach(step)
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, step),
                    step="fundraising.wander-for-upstairs",
                    work_id="fundraise:return:wander",
                )
        # Terminal: no reachable up-stairs, nothing to explore, and no walkable
        # neighbour that escapes a confined cycle (a mining tunnel can wall us into a
        # pocket). A miner DIGS out rather
        # than spending a scarce Teleport/Recall scroll — tunnel toward the nearest known
        # up-stairs, or failing that toward the nearest remembered floor (back the way we
        # dug in). Survival escapes are handled upstream, before fundraising.
        if not player.blind and not player.confused:
            goal = self._nearest_upstairs(snapshot)
            if goal is None:
                goal = self._nearest_remembered_floor(snapshot)
            if goal is not None:
                dig = self._tunnel_step_toward(snapshot, goal)
                if dig is not None:
                    self.last_reason = "fundraise:tunnel-out"
                    return self._fundraising_return_route_key(
                        dig, step="fundraising.tunnel-out",
                        work_id="fundraise:return:tunnel-out",
                        expected_effect="escape-tunnel-progress",
                    )
        self.last_reason = "fundraise:upstairs-not-found"
        self._offer_execution(
            WAIT_KEY, producer="fundraising",
            work_id="fundraise:return:no-upstairs",
            next_step="fundraising.wait-for-exit-route",
            expected_effect="exit-route-available",
        )
        return WAIT_KEY

    @claims(ClaimOwner.FUNDRAISING)
    def _fundraising_exit_latch_key(self, snapshot: Snapshot) -> str | None:
        """Keep walking to the up staircase (and through the door) this return chose.

        n1-b life-365 (Lv32, Yeek cave 1F, 2026-11-10 15:09): the return's two
        exits disagreed cell by cell.  At [24,47] no door route was needed and
        the stairs walk stepped '8' to [23,47]; there the door route (the walk
        veto of that cell cut the remembered way) led through the closed door
        at [27,47] and stepped '2' back, 40 decisions until the loop detector.
        The first exit chosen on the floor -- a staircase and, when the route
        crosses one, its door -- is now kept while it is still reachable the
        same way: the door route through that door only, toward that
        staircase only (a staircase reached without the door does not replace
        it), and once the door is open (an open door is floor) the walk to
        that staircase only.  Released when the floor changes, the staircase
        stops being a target, or the chosen way no longer reaches it; then the
        ordinary order chooses again.
        """
        latch = getattr(self, "_fundraising_exit_latch", None)
        if latch is None:
            return None
        floor_key, stairs, door = latch
        grid = snapshot.grid_at(stairs)
        if floor_key != snapshot.floor_key or (
            grid is not None and not self._is_upstairs_target(snapshot, grid)
        ):
            self._fundraising_exit_latch = None
            return None
        if door is not None and (door.y, door.x) in self._remembered_door_t:
            route = self._upstairs_door_route(
                snapshot, only_door=door, only_goal=stairs)
            if route is None:
                self._fundraising_exit_latch = None
                return None
            return self._upstairs_door_route_key(snapshot, *route, goal=stairs)
        self._fundraising_exit_latch = (floor_key, stairs, None)
        self._claim_target_capture = []
        try:
            step = self._nearest_goal_step(
                snapshot, _exit_stairs_predicate(self, snapshot, stairs))
        finally:
            self._take_claim_target()
        if step is None:
            self._fundraising_exit_latch = None
            return None
        self.last_reason = "fundraise:seek-upstairs"
        self._declare_reach(stairs)
        return self._fundraising_return_route_key(
            self._step_toward(snapshot, step),
            step="fundraising.seek-upstairs",
            work_id="fundraise:return:upstairs-route",
        )

    def _upstairs_door_route(
        self, snapshot: Snapshot, *,
        only_door: Position | None = None,
        only_goal: Position | None = None,
    ) -> tuple[Position, list[Position]] | None:
        """The closed door through which the known map leads to a known up staircase.

        D19 (2026-10-30 n1-c, Yeek cave 1F): the corridor behind a closed door
        was never remembered, so no route over remembered terrain reached the
        known up staircase; after DOOR_OPEN_LIMIT failed picks the door also
        stopped being a frontier, and the return wandered for hours.  This
        search walks remembered terrain without entering any closed door, may
        step orthogonally into a closed door that is neither stuck nor out of
        picks, and past that door may also cross unremembered cells.  Returns
        ``(door, approach)``, ``approach`` being the remembered steps to the
        cell beside the door (empty when the player stands there), or None when
        a staircase is reachable without a door or not even through one.

        ``only_door`` / ``only_goal``: the exit the return already chose
        (``_fundraising_exit_latch_key``): only that door is crossed, only that
        staircase is a goal, and a staircase reached without the door does not
        end the search (the choice is kept, not traded for another exit).
        """
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        goals = {
            position for position, grid in snapshot.grids.items()
            if grid.has_up_stairs and self._is_upstairs_target(snapshot, grid)
            and (only_goal is None or position == only_goal)
        }
        start = snapshot.player.position
        if not goals or start in goals:
            return None
        stuck = locked_doors.stuck(self, snapshot)
        attempts = self._fundraising_upstairs_door_attempts
        doors = {
            yx for yx in self._remembered_door_t
            if yx not in stuck
            and attempts[yx] < FUNDRAISING_UPSTAIRS_DOOR_ATTEMPT_LIMIT
            and (only_door is None or yx == (only_door.y, only_door.x))
        }
        known = self._remembered_known_t

        def unremembered(position: Position) -> bool:
            key = (position.y, position.x)
            return (
                key not in known
                and key not in self._blocked_unknown
                and snapshot.in_bounds(position)
            )

        # ``beyond`` is the first door crossed, or None on the remembered side.
        # The remembered side is searched to exhaustion first, so a staircase
        # reachable without a door is never traded for a shorter door route.
        parent: dict[Position, Position | None] = {start: None}
        beyond: dict[Position, Position | None] = {start: None}
        remembered_side: deque[Position] = deque([start])
        door_side: deque[Position] = deque()
        while remembered_side or door_side:
            position = (remembered_side or door_side).popleft()
            door = beyond[position]
            if position in goals and (door is not None or only_door is None):
                if door is None:
                    return None
                path: list[Position] = []
                node: Position | None = position
                while node is not None and node != start:
                    path.append(node)
                    node = parent[node]
                path.reverse()
                # The staircase behind the door, for the exit latch.
                self._upstairs_door_route_goal = position
                return door, path[: path.index(door)]
            walkable = set() if door is not None else {
                neighbor
                for neighbor in self._walkable_neighbors(
                    snapshot, position, allow_damaging=True
                )
                if (neighbor.y, neighbor.x) not in self._remembered_door_t
            }
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if neighbor in parent or neighbor in walk_veto:
                    continue
                key = (neighbor.y, neighbor.x)
                if key in doors and (door is not None or dy == 0 or dx == 0):
                    next_door = neighbor if door is None else door
                elif door is None:
                    if neighbor not in walkable:
                        continue
                    next_door = None
                elif (
                    key in self._floor_t or neighbor in goals
                    or unremembered(neighbor)
                ):
                    next_door = door
                else:
                    continue
                parent[neighbor] = position
                beyond[neighbor] = next_door
                (remembered_side if next_door is None else door_side).append(neighbor)
        return None

    @claims(ClaimOwner.FUNDRAISING)
    def _upstairs_door_key(self, snapshot: Snapshot) -> str | None:
        """Walk to, then pick, the door that leads to a known up staircase."""
        route = self._upstairs_door_route(snapshot)
        if route is None:
            return None
        return self._upstairs_door_route_key(snapshot, *route)

    def _upstairs_door_route_key(
        self, snapshot: Snapshot, door: Position, approach: list[Position],
        goal: Position | None = None,
    ) -> str | None:
        """Walk to, then pick, ``door``; the exit is latched (_fundraising_exit_latch_key)."""
        if goal is None:
            goal = getattr(self, "_upstairs_door_route_goal", None)
        if goal is not None:
            self._fundraising_exit_latch = (snapshot.floor_key, goal, door)
        if approach:
            self.last_reason = "fundraise:seek-upstairs-door"
            self._declare_reach(approach[-1])
            return self._fundraising_return_route_key(
                self._step_toward(snapshot, approach[0]),
                step="fundraising.seek-upstairs-door",
                work_id="fundraise:return:upstairs-door-approach",
            )
        self._fundraising_upstairs_door_attempts[(door.y, door.x)] += 1
        self.last_reason = "fundraise:open-upstairs-door"
        return self._fundraising_return_route_key(
            self._step_toward(snapshot, door),
            step="fundraising.open-upstairs-door",
            work_id="fundraise:return:upstairs-door-open",
            expected_effect="door-opened",
        )

    def _tunnel_step_toward(
        self,
        snapshot: Snapshot,
        target: Position,
        diggable: Callable[[GridState], bool] = lambda grid: grid.can_dig,
    ) -> str | None:
        """Tunnel one step toward ``target`` through an adjacent diggable wall/vein.

        A miner reaches a walled-off vein by digging, not by relocating — so when
        the walk pathfinder is bouncing (oscillating) we dig straight at the vein
        instead of burning a scarce Teleport scroll. Prefer the direct (diagonal)
        approach, then its cardinal components, taking the first diggable neighbour
        that heads toward the target. Returns None when no adjacent cell in a useful
        direction can be dug (the caller then gives up and ascends)."""
        pos = snapshot.player.position
        dy = max(-1, min(1, target.y - pos.y))
        dx = max(-1, min(1, target.x - pos.x))
        candidates: list[tuple[int, int]] = []
        if dy or dx:
            candidates.append((dy, dx))
        if dx:
            candidates.append((0, dx))
        if dy:
            candidates.append((dy, 0))
        for cy, cx in candidates:
            cell = snapshot.grids.get(Position(pos.y + cy, pos.x + cx))
            if (
                cell is not None
                and diggable(cell)
                and cell.position not in self._mining_unmarkable_grids
                and not tunnel_feasibility.not_dug(self, snapshot, cell)
            ):
                return self._mining_tunnel_key(snapshot, cell.position)
        return None

    @claims(ClaimOwner.FUNDRAISING)
    def _mining_tunnel_key(
        self,
        snapshot: Snapshot,
        grid_position: Position,
        *,
        vein: Position | None = None,
    ) -> str | None:
        """Mark an adjacent mining wall before issuing Hengband's tunnel key."""
        if grid_position in self._mining_unmarkable_grids:
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:tunnel",
                cause="wall-unmarkable",
            )
            return None
        grid = snapshot.grids.get(grid_position)
        if (grid is None or not grid.tunnel or grid.enterable
                or tunnel_feasibility.not_dug(self, snapshot, grid)):
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:tunnel",
                cause="no-diggable-wall",
            )
            return None
        direction = self._direction_key(snapshot.player.position, grid_position)
        if grid.marked:
            self._mining_mark_bumps.pop(grid_position, None)
            key = TUNNEL_KEY + direction
            self._offer_execution(
                key, producer="fundraising",
                work_id=f"fundraise:tunnel:{grid_position.y},{grid_position.x}",
                next_step="fundraising.tunnel-wall",
                arguments=(grid_position.y, grid_position.x),
                expected_effect="wall-dug",
            )
            return key

        self._mining_mark_bumps[grid_position] += 1
        if self._mining_mark_bumps[grid_position] >= DIGGER_WIELD_LIMIT:
            self._mining_mark_bumps.pop(grid_position, None)
            self._mining_unmarkable_grids.add(grid_position)
            if vein is not None:
                self._drop_mining_vein(vein)
            self._offer_execution_no_step(
                producer="fundraising",
                work_id=f"fundraise:tunnel:{grid_position.y},{grid_position.x}",
                cause="wall-mark-bump-limit",
            )
            return None
        self.last_reason = "fundraise:dig-mark-bump"
        self._offer_execution(
            direction, producer="fundraising",
            work_id=f"fundraise:mark-wall:{grid_position.y},{grid_position.x}",
            next_step="fundraising.mark-wall",
            arguments=(grid_position.y, grid_position.x),
            expected_effect="wall-marked",
        )
        return direction

    def _dig_to_known_downstairs_key(self, snapshot: Snapshot) -> str | None:
        """Route toward a known descent, allowing only known diggable terrain."""
        targets = set(self._remembered_downstairs)
        targets.update(
            grid.position for grid in snapshot.grids.values() if grid.has_down_stairs
        )
        # Match the mining tunneller's terrain authority: this breakout digs
        # only cells the emitter marks can_dig (rubble and treasure veins).
        def can_dig(grid: GridState) -> bool:
            return grid.can_dig

        first = self._dig_route_first_step(snapshot, targets, can_dig)
        return None if first is None else self._dig_step_key(snapshot, first, can_dig)

    def _dig_step_key(
        self,
        snapshot: Snapshot,
        first: Position,
        diggable: Callable[[GridState], bool],
    ) -> str | None:
        """Tunnel into the adjacent dig-route step ``first``, or walk onto it."""
        first_grid = snapshot.grids.get(first)
        if first_grid is not None and diggable(first_grid):
            return self._tunnel_step_toward(snapshot, first, diggable)
        return self._step_toward(snapshot, first)

    def _dig_route_first_step(
        self,
        snapshot: Snapshot,
        targets: set[Position],
        diggable: Callable[[GridState], bool],
        *,
        walking_wins: bool = True,
        tunnelled: bool = True,
    ) -> Position | None:
        """The first step of ``_dig_route``, else None."""
        route = self._dig_route(snapshot, targets, diggable,
                                walking_wins=walking_wins, tunnelled=tunnelled)
        return None if route is None else route[0]

    def _dig_route(
        self,
        snapshot: Snapshot,
        targets: set[Position],
        diggable: Callable[[GridState], bool],
        *,
        walking_wins: bool = True,
        tunnelled: bool = True,
    ) -> tuple[Position, int] | None:
        """(first step, cells tunnelled) of the shortest known route to a target through
        floor and ``diggable`` cells, the target counted when it is one of them.

        With ``walking_wins`` it is None when a walking route reaches a
        target, so the dig is solely for targets whose known approach needs
        at least one cell tunnelled.  ``tunnelled`` walls are dug with a
        digger and bounded by tunnel_feasibility.not_dug; a route melted
        with Stone to Mud (retreat_enclosure) passes False, since the beam
        does not depend on the digging skill.  Pure (no offer, no bump
        count), so a caller may ask whether a dig route still exists.
        """
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        origin = snapshot.player.position
        targets = set(targets)
        targets.discard(origin)
        if not targets:
            return None
        if walking_wins and self._nearest_goal_step(
            snapshot, lambda grid: grid.position in targets
        ):
            return None

        # Fewest cells tunnelled, then fewest steps: granite takes some eighty
        # turns a cell (tunnel-execution.cpp: skill_dig > 40 + randint0(1600)),
        # a step one.  The walkable floor includes a magic mapping's blank
        # corridor grids, which have no grid on the board.
        settled: set[Position] = set()
        order = count()
        frontier = [(0, 0, next(order), origin, None)]
        while frontier:
            digs, steps, _, position, first = heappop(frontier)
            if position in settled:
                continue
            settled.add(position)
            if position in targets and position != origin:
                return first, digs
            walkable = self._walkable_neighbors(snapshot, position)
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if (
                    neighbor in settled
                    or neighbor in self._mining_unmarkable_grids
                    # Avoided cells carry lethal-danger weight in every
                    # routing BFS; a dig-breakout route walking one would
                    # repeat _step_toward's refusal forever on this static
                    # floor.
                    or neighbor in walk_veto
                ):
                    continue
                grid = snapshot.grids.get(neighbor)
                if grid is not None and grid.has_monster:
                    continue
                dug = 0
                if neighbor not in walkable:
                    # Digging is permitted diagonally (do_cmd_tunnel takes any
                    # of the eight directions).
                    if (grid is None or not grid.known or not diggable(grid)
                            or tunnelled and tunnel_feasibility.not_dug(self, snapshot, grid)):
                        continue
                    dug = 1
                heappush(frontier, (digs + dug, steps + 1, next(order), neighbor,
                                    neighbor if first is None else first))
        return None

    def _dig_reachable_goal_and_step(
        self, snapshot: Snapshot, goals: set[Position]
    ) -> tuple[Position, Position] | None:
        """Return the nearest goal and first step through floor, tunnels, or fog.

        Detection bounds the optimistic unseen search: cells outside every
        detection radius cannot contain one of this mining pass's targets and
        must not provide an infinite route around known permanent rock.
        """
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        if not goals:
            return None
        start = snapshot.player.position
        centers = self._mining_detection_centers or [start]
        seen = {start}
        queue: deque[tuple[Position, Position | None, int]] = deque(
            [(start, None, 0)]
        )
        while queue:
            position, first, distance = queue.popleft()
            if position in goals and position != start:
                assert first is not None
                self._mining_target_distance = distance
                return position, first
            for dy, dx in NEIGHBOR_OFFSETS:
                neighbor = Position(position.y + dy, position.x + dx)
                if (
                    neighbor in seen
                    or neighbor in walk_veto
                    or neighbor in self._mining_unmarkable_grids
                    or not snapshot.in_bounds(neighbor)
                    or all(
                        neighbor.distance_to(center)
                        > MINING_DETECTION_RADIUS
                        for center in centers
                    )
                ):
                    continue
                grid = snapshot.grids.get(neighbor)
                if grid is None and (snapshot.width <= 0 or snapshot.height <= 0):
                    # Legacy/synthetic snapshots without map dimensions cannot
                    # bound an optimistic fog search. Treat absent cells as
                    # outside their represented map.
                    continue
                if grid is not None and grid.known:
                    if grid.permanent or grid.has_monster:
                        continue
                    if not (grid.enterable or grid.tunnel):
                        continue
                    if not grid.enterable and tunnel_feasibility.not_dug(self, snapshot, grid):
                        continue
                    if grid.is_closed_door and (
                        snapshot.floor_key, (neighbor.y, neighbor.x)
                    ) in getattr(self, "_stuck_doors", ()):
                        # A closed door counts as enterable and a locked one
                        # may open on a later try, but a stuck door never
                        # does: routing the sweep through it re-posted the
                        # refused open forever (c4-a 20261016-193532).
                        continue
                seen.add(neighbor)
                queue.append(
                    (
                        neighbor,
                        neighbor if first is None else first,
                        distance + 1,
                    )
                )
        return None

    @claims(ClaimOwner.FUNDRAISING)
    def _mining_closure_key(self, snapshot: Snapshot) -> str:
        """Collect or permanently drop every detected target on this floor."""
        if self._mining_sweep_steps >= MINING_SWEEP_HARD_LIMIT:
            result = self._finish_mining_floor(snapshot)
            self.last_reason = "fundraise:mining-hard-limit"
            return result

        centers = self._mining_detection_centers
        targets = {
            target
            for target in self._known_treasure - self._mining_dropped_veins
            if not centers
            or any(
                target.distance_to(center) <= MINING_DETECTION_RADIUS
                for center in centers
            )
        }
        while targets:
            previous_distance = self._mining_target_distance
            route = self._dig_reachable_goal_and_step(snapshot, targets)
            if route is None:
                for target in targets:
                    self._drop_mining_vein(target)
                self._release_claim_goal(
                    "treasure-unreachable", self._treasure_target, owners=("fundraising",)
                )
                self._treasure_target = None
                self._mining_stall_turns = 0
                return self._finish_mining_floor(snapshot)
            target, step = route
            distance = self._mining_target_distance
            step_grid = snapshot.grids.get(step)
            step_is_dig = (
                step_grid is not None
                and step_grid.known
                and step_grid.tunnel
                and not step_grid.enterable
            )
            if target != self._treasure_target:
                self._treasure_target = target
                self._mining_stall_turns = 0
                self._mining_target_revealed_grids = len(snapshot.grids)
                self._mining_target_collected = self._mining_veins_collected
                previous_distance = None
            # Actively tunnelling a hard but reachable tile is forward progress
            # even though position, revealed grids, and collection are unchanged;
            # only a non-digging navigation stall may burn the per-target leash.
            # The global MINING_SWEEP_HARD_LIMIT backstop still bounds a tile that
            # never breaks through.
            progressed = (
                step_is_dig
                or previous_distance is None
                or (distance is not None and distance < previous_distance)
                or len(snapshot.grids) > self._mining_target_revealed_grids
                or self._mining_veins_collected > self._mining_target_collected
            )
            if progressed:
                self._mining_stall_turns = 0
            else:
                self._mining_stall_turns += 1
            self._mining_target_revealed_grids = max(
                self._mining_target_revealed_grids, len(snapshot.grids)
            )
            self._mining_target_collected = self._mining_veins_collected
            if self._mining_stall_turns >= MINING_STALL_LIMIT:
                self._drop_mining_vein(target)
                self._release_claim_goal("treasure-stalled", target, owners=("fundraising",))
                self._treasure_target = None
                self._mining_target_distance = None
                self._mining_stall_turns = 0
                targets.discard(target)
                continue

            self._mining_sweep_steps += 1
            if step_is_dig:
                self.last_reason = "fundraise:dig-to-treasure"
                key = self._mining_tunnel_key(snapshot, step, vein=target)
                if key is not None:
                    self._declare_reach(target)
                    return key
                self._release_claim_goal("treasure-untunnelable", target, owners=("fundraising",))
                self._treasure_target = None
                self._mining_target_distance = None
                targets.discard(target)
                continue
            self.last_reason = "fundraise:seek-treasure"
            self._declare_reach(target)
            key = self._step_toward(snapshot, step)
            if key is not None and key.startswith(OPEN_KEY):
                # D31 (n1-c life-007/009, n1-a life-441/446): the route crosses
                # a locked door, and each pick holds the cell.  The picks are
                # bounded by this target's MINING_STALL_LIMIT leash above (a
                # pick moves no closer) and by MINING_SWEEP_HARD_LIMIT; the
                # CLI cell guard exempts this label, as for the D19 door.
                self.last_reason = "fundraise:seek-treasure:open-door"
            return self._fundraising_return_route_key(
                key,
                step="fundraising.seek-treasure",
                work_id=f"fundraise:treasure:{target.y},{target.x}",
                expected_effect="treasure-reached",
                continuation="fundraising.resume-run",
            )

        return self._finish_mining_floor(snapshot)

    def _mining_sweep_step(self, snapshot: Snapshot) -> Position | None:
        """One exploration step inside the detected area (phase 1 of the user's
        mining design): mapping the area first gives every cheap vein a known
        walkable approach, so the collection walk can actually reach it. None
        means that no in-radius frontier remains; transient oscillation is a
        caller-managed pause, not completion."""
        centers = self._mining_detection_centers
        if not centers:
            return None
        result = self._nearest_goal_and_step(
            snapshot,
            lambda grid: grid.position not in self._mining_swept_dead_targets
            and self._is_frontier(snapshot, grid)
            and any(
                grid.position.distance_to(center)
                <= MINING_DETECTION_RADIUS
                for center in centers
            ),
        )
        if result is None:
            self._mining_sweep_goal = None
            self._mining_sweep_goal_distance = None
            return None
        goal, step = result
        if goal != self._mining_sweep_goal:
            self._mining_sweep_goal_distance = None
        self._mining_sweep_goal = goal
        return step

    def _record_mining_sweep_step(self, snapshot: Snapshot) -> None:
        """Account for one sweep move without spending the collection leash."""
        self._mining_sweep_steps += 1
        revealed = len(snapshot.grids)
        goal = self._mining_sweep_goal
        distance = (
            snapshot.player.position.distance_to(goal) if goal is not None else None
        )
        approached_goal = (
            goal is not None
            and self._mining_sweep_goal_distance is not None
            and distance < self._mining_sweep_goal_distance
        )
        if revealed > self._mining_sweep_revealed_grids or approached_goal:
            self._mining_sweep_no_progress = 0
        else:
            self._mining_sweep_no_progress += 1
        self._mining_sweep_goal_distance = distance
        self._mining_sweep_revealed_grids = max(
            self._mining_sweep_revealed_grids, revealed
        )
        if (
            self._mining_sweep_no_progress >= MINING_SWEEP_NO_PROGRESS_LIMIT
            or self._mining_sweep_steps >= MINING_SWEEP_HARD_LIMIT
        ):
            self._mining_sweep_done = True
            self._mining_grids_at_sweep_done = max(
                len(snapshot.grids), self._mining_sweep_revealed_grids
            )

    @claims(ClaimOwner.FUNDRAISING)
    def _mining_tapped_out_key(self, snapshot: Snapshot) -> str:
        """No distance-1 vein is reachable right now. Mining opens new floor, so
        first resume the sweep if fresh in-radius frontiers appeared (a dug vein
        chain can unseal a whole pocket); once neither a vein nor a frontier
        remains, the cheap treasure really is collected and the floor is done."""
        was_done = self._mining_sweep_done
        self._mining_sweep_revealed_grids = max(
            self._mining_sweep_revealed_grids, len(snapshot.grids)
        )
        if self._is_oscillating():
            # Waiting cannot drain _recent: choose_key appends our unchanged
            # position on every decision, so a stationary pause would keep the
            # oscillation predicate true forever.  Drop the stale combat jitter
            # and let the resumed sweep make a real move below.
            self._recent.clear()
        sweep = self._mining_sweep_step(snapshot)
        if sweep is not None:
            if (
                was_done
                and self._mining_grids_at_sweep_done > 0
                and self._mining_sweep_revealed_grids
                <= self._mining_grids_at_sweep_done
            ):
                # The sweep finished and NOTHING has been exposed since (no
                # vein was dug, no new floor revealed): resuming would re-run
                # the exact sweep that just dead-ended — the observed
                # done→resume macro-cycle that bounced a junction until the
                # loop guard stopped the bot. The cheap treasure here is
                # done; leave for a fresh floor instead.
                self._mining_stall_turns = MINING_STALL_LIMIT
                return self._finish_mining_floor(snapshot)
            self._mining_sweep_done = False
            if was_done:
                self._reset_mining_sweep_progress(snapshot)
                # The reset clears the freshly selected goal; select it again.
                sweep = self._mining_sweep_step(snapshot)
                assert sweep is not None
            self._record_mining_sweep_step(snapshot)
            self.last_reason = "fundraise:sweep-explore"
            self._declare_reach(self._mining_sweep_goal)
            return self._fundraising_return_route_key(
                self._step_toward(snapshot, sweep),
                step="fundraising.sweep-explore",
                work_id="fundraise:mining-sweep",
                expected_effect="mining-frontier-reached",
                continuation="fundraising.resume-run",
            )
        self._mining_stall_turns = MINING_STALL_LIMIT
        return self._finish_mining_floor(snapshot)

    def _detect_treasure_read_key(self, snapshot: Snapshot, scroll) -> str:
        """Read one carried Treasure Detection scroll on this floor."""
        self.last_reason = "fundraise:detect-treasure"
        key = self._read_key(snapshot, scroll)
        self._offer_execution(
            key, producer="fundraising",
            work_id="fundraise:detect-treasure",
            next_step="fundraising.detect-treasure",
            arguments=(scroll.slot,),
            expected_effect="treasure-locations-observed",
        )
        return key

    @claims(ClaimOwner.FUNDRAISING)
    def _start_fundraising_return(self, snapshot: Snapshot) -> str:
        """Record an ordinary return before leaving the income floor."""
        return_start.start(self)
        return self._leave_fundraising_floor(snapshot)

    @claims(ClaimOwner.FUNDRAISING)
    def _fundraising_key(
        self, snapshot: Snapshot, hostiles: list[MonsterState]
    ) -> str | None:
        if self._opening_q1_active(snapshot) and not snapshot.in_town:
            if getattr(self, "_opening_q1_funding", None) is None:
                # Resume an older income run by returning to the fixed route.
                return self._start_fundraising_return(snapshot)
            self._opening_q1_funding_left = True
        if self._fundraising_mode not in {"mine", "scavenge"}:
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:run",
                cause="fundraising-mode-inactive",
            )
            return None
        if (sight := status_cure.wait_for_sight_key(
                self, snapshot, FUNDRAISING_WAIT_SIGHT_REASON,
                producer="fundraising")) is not None:
            return sight
        if self._returning_to_town and snapshot.dungeon_level > 0:
            return self._leave_fundraising_floor(snapshot)
        if (self._fundraising_mode == "scavenge"
                and not self._scavenge_allowed(snapshot)):
            self._settle_fundraising_detection(snapshot)
            if not snapshot.in_town:
                return self._start_fundraising_return(snapshot)
            return None
        if (
            snapshot.floor_key[0] == DUNGEON_YEEK_CAVE
            and snapshot.dungeon_level != 1
        ):
            return_start.start(self)
            return self._return_to_town_key(snapshot, hostiles)
        if (
            snapshot.floor_key[0] != DUNGEON_YEEK_CAVE
            or snapshot.dungeon_level != 1
        ):
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:run",
                cause="outside-mining-floor",
            )
            return None
        if self._fundraising_mode == "scavenge":
            run_start_turn = getattr(self, "_scavenge_run_start_turn", None)
            if run_start_turn is None:
                self._scavenge_run_start_turn = snapshot.turn
            elif (
                snapshot.turn - run_start_turn
                >= SCAVENGE_RUN_TURN_LIMIT
            ):
                return_start.start(self)
                return self._leave_fundraising_floor(snapshot)
        if getattr(self, "_crossarea_fundraising_enforced", False):
            purpose = getattr(self, "_fundraising_run_purpose", None)
            record = getattr(self, "_fundraising_purpose_record", None)
            child = None if record is None else record.child
            if (purpose is None or record is None
                    or record.purpose != purpose or record.status == "failed"
                    or child is None or child.purpose_id != purpose.identity
                    or not ((child.direction == "depart"
                             and child.state == "complete")
                            or (child.direction == "return"
                                and child.state == "posted"))):
                # A bot restart mid-run: the purpose lives only in the process
                # that posted the departure, and this process has posted none
                # (``prime`` re-adopted the mode from the board).  Without a
                # purpose to continue, leave the floor and let town re-plan
                # (live 2026-10-03 04:52: every resume stopped here).  A record
                # that exists but failed/mismatched stays a contract conflict.
                restarted_without_purpose = (
                    purpose is None and record is None
                    and getattr(self, "_fundraising_runs_started", None) is None
                )
                if restarted_without_purpose or (
                    snapshot.player.hungry and self._find_edible(snapshot) is None
                ):
                    return self._leave_fundraising_floor(snapshot)
                self.last_reason = (
                    "ownership:contract-conflict:fundraising:missing-purpose"
                )
                self._offer_execution(
                    WAIT_KEY, producer="fundraising",
                    work_id="fundraise:purpose-conflict",
                    next_step="fundraising.contract-conflict-stop",
                    expected_effect="purpose-conflict-recorded",
                )
                return WAIT_KEY
        mining_hostiles = self._physical_hostiles(snapshot)
        combat_equip = self._fundraising_combat_equipment_key(
            snapshot, mining_hostiles
        )
        if combat_equip is not None:
            self._offer_execution(
                combat_equip, producer="fundraising",
                work_id="fundraise:combat-equipment",
                next_step="fundraising.equip-for-combat",
                expected_effect="combat-loadout-ready",
            )
            return combat_equip
        if self._breeder_breakthrough_floor == snapshot.floor_key:
            return self._finish_mining_floor(snapshot)
        if (
            self._returning_to_town
            or self._should_start_town_return(snapshot)
        ):
            # Fundraising normally owns dungeon movement before the generic
            # town-return router.  Once an emergency latches a return, or normal
            # supply accounting says the expedition is exhausted, continuing a
            # remembered multiplier pursuit shadows that router: the bot walks
            # back into the same swarm after every teleport.  Drop the stale
            # combat destination and let the fundraising floor-exit procedure
            # carry out the return.
            return_start.start(self)
            return self._leave_fundraising_floor(snapshot)
        if (
            snapshot.player.gold >= self._fundraising_gold_target()
            and self._fundraising_gold_return_applies()
            and (
                getattr(self, "_supply_stockout_gold_target", None) is not None
                or self._fundraising_mode == "scavenge"
                or not self._known_treasure
            )
        ):
            return_start.start(self)
            return self._leave_fundraising_floor(snapshot)

        if getattr(self, "_crossarea_fundraising_enforced", False):
            facts = self._fundraising_facts(snapshot)
            no_food_left = not fundraising_run_verdict(
                facts, purpose
            ).may_continue
        else:
            no_food_left = self._find_edible(snapshot) is None and snapshot.player.food_state not in {
                "full", "gorged",
            }
        if no_food_left:
            return self._leave_fundraising_floor(snapshot)
        if not self._expedition_light_ready(snapshot):
            if self._fundraising_wieldable_light(snapshot) is None:
                return self._leave_fundraising_floor(snapshot)
            # A carried spare keeps the run going; which light to wear is the
            # one light-quality rule's (_light_to_wield).  A burning lantern
            # {average} is never swapped for a torch (owner 2026-10-31, #47
            # n1-c life-053/055 「そもそもなぜ松明を装備する？」).
            light = self._light_to_wield(snapshot)
            if light is not None:
                return self._fundraising_wield_light_key(snapshot, light)
            # The worn light is not worse than any spare: the run goes on.

        if snapshot.player.hungry:
            food = self._find_edible(snapshot)
            if food is not None:
                self.last_reason = "fundraise:eat"
                key = reserved_item_command(self, snapshot, "eat", food)
                self._offer_execution(
                    key, producer="fundraising", work_id="fundraise:eat",
                    next_step="fundraising.eat",
                    arguments=(food.slot,), expected_effect="hunger-reduced",
                )
                return key

        refill = self._light_refill_item(snapshot)
        if refill is not None:
            self.last_reason = "fundraise:refill-light"
            key = reserved_item_command(self, snapshot, "refill", refill)
            self._offer_execution(
                key, producer="fundraising", work_id="fundraise:refill-light",
                next_step="fundraising.refill-light",
                arguments=(refill.slot,), expected_effect="light-fuel-increased",
            )
            return key

        if self._escape_state.owner == "disengage":
            # A declared walk-out owns movement until EscapeState releases it.
            # Adjacent combat has already run in _decide, so yielding here still
            # permits bump-attacking a blocker while preventing multiplier,
            # loot, mining, and exploration routes from pulling against the
            # disengage direction.
            self._offer_execution_no_step(
                producer="fundraising", work_id="fundraise:run",
                cause="disengage-owns-movement",
            )
            return None
        multipliers = [monster for monster in hostiles if monster.can_multiply]
        if multipliers:
            target = min(multipliers, key=lambda monster: monster.distance)
            self._multiplier_target = target.position
            self._multiplier_target_grace = 10
            step = self._nearest_goal_step(
                snapshot,
                lambda grid: grid.position.distance_to(target.position) <= 1,
            )
            if step is not None:
                # S2b.1b, for the town hold: fundraising's own order puts the
                # multiplier first; the loot or treasure walk it held ends.
                self._release_claim_goal(
                    "loot-yield:eliminate-multiplier", self._loot_target,
                    owners=("fundraising",),
                )
                self._release_claim_goal(
                    "treasure-yield:eliminate-multiplier", self._treasure_target,
                    owners=("fundraising",),
                )
                self.last_reason = "fundraise:eliminate-multiplier"
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, step),
                    step="fundraising.approach-multiplier",
                    work_id=f"fundraise:multiplier:{target.index}:{target.race_id}",
                    expected_effect="multiplier-adjacent",
                    continuation="fundraising.resume-run",
                )
        elif self._multiplier_target is not None and self._multiplier_target_grace:
            self._multiplier_target_grace -= 1
            if snapshot.player.position == self._multiplier_target:
                self._multiplier_target = None
                self._multiplier_target_grace = 0
            else:
                step = self._nearest_goal_step(
                    snapshot,
                    lambda grid: grid.position == self._multiplier_target,
                )
                if step is not None:
                    self.last_reason = "fundraise:eliminate-multiplier-last-seen"
                    return self._fundraising_return_route_key(
                        self._step_toward(snapshot, step),
                        step="fundraising.approach-last-seen-multiplier",
                        work_id="fundraise:multiplier:last-seen",
                        expected_effect="last-seen-cell-reached",
                        continuation="fundraising.resume-run",
                    )
        # Do not chase distant weak monsters during a fundraising run. Global
        # survival handling already escaped dangerous threats and normal melee
        # already attacked adjacent ones; hunting here makes the bot alternate
        # between a flickering monster and its treasure target.

        current_loot = self._current_floor_item_key(
            snapshot,
            pickup_reason="fundraise:pickup",
            trigger_reason="fundraise:trigger-autodestroy",
        )
        if current_loot is not None:
            self._offer_execution(
                current_loot, producer="fundraising",
                work_id="fundraise:floor-loot",
                next_step="fundraising.collect-current-loot",
                expected_effect="floor-loot-collected",
            )
            return current_loot

        visible_loot_step = None
        if len(snapshot.inventory) < PACK_CAPACITY:
            # Mined gold piles inherit Hengband's `unsafe` cave flag even when no
            # monster is visible. Survival and adjacent combat have already run,
            # so do not leave those drops behind merely because of that flag.
            # The route keeps the floor under visible hostiles, as
            # _normal_loot_key's does (_loot_route_hostile_cells).
            visible_loot_step = self._loot_step(
                snapshot, include_unsafe=True,
                through=self._loot_route_hostile_cells(hostiles),
            )

        # A floor item is already realised value. Collect the nearest reachable
        # one before detecting, mining, or exploring for another vein.
        if visible_loot_step is not None:
            self._mining_stall_turns = 0
            self._mining_route_visits.clear()
            self._mining_navigation_visits.clear()
            self._mining_oscillation_retargets = 0
            # S2b.1b, for the town hold: realised loot comes before the vein (the
            # comment above); the treasure walk it held ends here.
            self._release_claim_goal(
                "treasure-yield:seek-loot", self._treasure_target,
                owners=("fundraising",),
            )
            self.last_reason = "fundraise:seek-loot"
            self._declare_reach(self._loot_target)
            return self._fundraising_return_route_key(
                self._step_toward(snapshot, visible_loot_step),
                step="fundraising.approach-loot",
                work_id="fundraise:loot-route",
                expected_effect="floor-loot-reached",
                continuation="fundraising.resume-run",
            )

        if self._fundraising_mode == "scavenge":
            if len(snapshot.inventory) >= PACK_CAPACITY:
                return self._leave_fundraising_floor(snapshot)
            if (
                not self._has_digging_tool(snapshot)
                and self._count_treasure_detection_scrolls(snapshot) > 0
                and bool(self._known_treasure)
                and not self._diggerless_scavenge_allowed(snapshot)
            ):
                # This is a recoverable mining run with its tool left in town,
                # not a loot-only poverty run. Return and let the town plan
                # withdraw/buy the tool instead of walking past known veins.
                return_start.start(self)
                return self._leave_fundraising_floor(snapshot)
            if (self._diggerless_scavenge_allowed(snapshot)
                    and self._mining_scroll_used_floor != snapshot.floor_key):
                scroll = self._first_item(
                    snapshot, lambda it: it.is_treasure_detection_scroll)
                if scroll is not None:
                    # The carried detection shows this floor's treasure for the
                    # loot walk (owner 2026-10-23).
                    self._mining_scroll_used_floor = snapshot.floor_key
                    return self._detect_treasure_read_key(snapshot, scroll)
            if self._is_oscillating():
                # Loot-only exploration can exhaust the useful frontier while
                # a stale committed path keeps circling a small open pocket.
                # Mining has its own oscillation recovery, but scavenging used
                # to continue until the broader CLI loop guard stopped the bot.
                # Treat the floor as spent and hand the still-populated recent
                # cycle to the exit router, which prefers a known staircase or
                # a least-visited step outside the cycle.
                return_start.start(self)
                self._clear_explore_path(ExplorationPathOutcome.ABANDON)
                return self._leave_fundraising_floor(snapshot)
            step = self._explore_step(snapshot)
            if step is not None:
                self.last_reason = "fundraise:scavenge"
                return self._fundraising_return_route_key(
                    self._step_toward(snapshot, step),
                    step="fundraising.scavenge-explore",
                    work_id="fundraise:scavenge-route",
                    expected_effect="scavenge-frontier-reached",
                    continuation="fundraising.resume-run",
                )
            return self._leave_fundraising_floor(snapshot)

        desired_diggers = min(2, self._digging_tool_count(snapshot))
        equipped_diggers = sum(
            1 for item in snapshot.equipment if item.is_digging_tool
        )
        if equipped_diggers < desired_diggers:
            # Do not oscillate weapon<->digger around a wandering monster.
            # Re-enter the mining loadout only after the same bounded quiet
            # streak used by the wield transaction has elapsed.
            if self._mining_threat_free_streak < MINING_THREAT_FREE_LIMIT:
                self._offer_execution_no_step(
                    producer="fundraising", work_id="fundraise:wield-digger",
                    cause="combat-quiet-streak-insufficient",
                )
                return None
            if not self._has_digging_tool(snapshot):
                self._town_blocked_reason = "digging-tool-lost"
                self.last_reason = "fundraise:digging-tool-lost"
                self._offer_execution(
                    WAIT_KEY, producer="fundraising",
                    work_id="fundraise:digging-tool-lost",
                    next_step="fundraising.wait-for-digging-tool",
                    expected_effect="digging-tool-restored",
                )
                return WAIT_KEY
            if any(item.slot == "main_hand" and item.is_cursed
                   for item in snapshot.equipment):
                return_start.start(self)
                leave = self._leave_fundraising_floor(snapshot)
                if not self.last_reason.startswith("fundraise:recall"):
                    self.last_reason = "fundraise:return-cursed-weapon"
                self._offer_execution(
                    leave, producer="fundraising",
                    work_id="fundraise:return-cursed-weapon",
                    next_step="fundraising.return-for-remove-curse",
                    expected_effect="town-arrival",
                )
                return leave
            # Backstop: the wield below normally takes on the first try (answering the
            # hand prompt when needed). If it still keeps not taking — a genuinely stuck
            # or cursed main weapon that cannot be removed — mining is impossible, so
            # abandon the run and leave rather than re-issuing the wield until the loop
            # guard stops the bot.
            wield = self._wield_digging_tool_key(
                snapshot, "fundraise:wield-digging-tool"
            )
            if wield is None:
                report = self._equipment_mutation_result.report
                if report is not None:
                    # Supersession keeps mining on the current loadout.  An
                    # unobserved post retries this same ladder without taking
                    # ownership away from unrelated town/floor work.
                    self.last_reason = report
                    if (
                        report != "goal-already-superseded"
                        and self._digger_wield_attempts >= DIGGER_WIELD_LIMIT
                    ):
                        self._digger_wield_attempts = 0
                        unwieldable_digger.note_abandoned(self, snapshot, report)
                        return_start.start(self)
                        leave = self._leave_fundraising_floor(snapshot)
                        if not self.last_reason.startswith("fundraise:recall"):
                            self.last_reason = "fundraise:abandon-unwieldable-digger"
                        self._offer_execution(
                            leave, producer="fundraising",
                            work_id="fundraise:abandon-unwieldable-digger",
                            next_step="fundraising.return-without-digger",
                            expected_effect="town-arrival",
                        )
                        return leave
                    self._offer_execution_no_step(
                        producer="fundraising", work_id="fundraise:wield-digger",
                        cause=f"wield-deferred:{report}",
                    )
                    return None
                # A cursed hand that cannot be emptied, or no digger the wield may take: the
                # run leaves undug like the abandon above.
                unwieldable_digger.note_abandoned(self, snapshot, "no-wield-composable")
                return_start.start(self)
                return self._leave_fundraising_floor(snapshot)
            self._offer_execution(
                wield, producer="fundraising", work_id="fundraise:wield-digger",
                next_step="fundraising.wield-digger",
                expected_effect="digging-tool-equipped",
            )
            return wield
        self._digger_wield_attempts = 0
        if equipped_diggers:
            unwieldable_digger.note_wielded(self)

        needs_initial_detection = self._mining_scroll_used_floor != snapshot.floor_key
        if needs_initial_detection:
            from hengbot.me_staff_sequence import (
                DETECT_REASON, SV_STAFF_DETECT_GOLD, power_key,
            )
            # Class 16 detects with the absorbed power before any scroll, a caster with its
            # Detect items and Treasure (realm_spells.detect_objects_key; the supervisor
            # 2026-11-27, the third book).
            power, power_reason = power_key(self, snapshot, SV_STAFF_DETECT_GOLD), DETECT_REASON
            if power is None:
                from hengbot import realm_spells
                power = realm_spells.detect_objects_key(self, snapshot)
                power_reason = "fundraise:detect-treasure"
            scroll = self._first_item(
                snapshot, lambda it: it.is_treasure_detection_scroll
            )
            if scroll is None and power is None:
                # Out of treasure-detection scrolls: return to town to restock
                # rather than WAIT on the mining floor forever (the loop detector
                # then stops the bot). Leaving clears any town block on the floor
                # change, and the town purchase logic re-buys the scrolls before
                # the next mining run.
                if needs_initial_detection:
                    return self._leave_fundraising_floor(snapshot)
            else:
                self._mining_scroll_used_floor = snapshot.floor_key
                self._mining_detection_centers.append(snapshot.player.position)
                # Fresh detection = a fresh sweep of the (extended) area and a
                # fresh chance for veins whose walk failed before.
                self._mining_sweep_done = False
                if needs_initial_detection:
                    self._mining_viability_pending_floor = snapshot.floor_key
                self._reset_mining_sweep_progress(snapshot)
                self._mining_swept_dead_targets.clear()
                self._mining_grids_at_sweep_done = 0
                self._mining_dropped_veins.clear()
                self._mining_mark_bumps.clear()
                self._mining_unmarkable_grids.clear()
                if power is not None:
                    self.last_reason = power_reason
                    return power
                return self._detect_treasure_read_key(snapshot, scroll)

        # The detection command's snapshot does not contain its effect yet.  Assess
        # exactly once on the following decision, after _observe has incorporated
        # the revealed veins, and reroll a clear dry outlier before paying for the
        # thorough radius sweep.  Dropped veins are excluded for consistency with
        # the phase-2 yield accounting (normally this set is empty after detection).
        if self._mining_viability_pending_floor == snapshot.floor_key:
            self._mining_viability_pending_floor = None
            detected_total = len(self._known_treasure - self._mining_dropped_veins)
            has_spare_detection_scroll = (
                self._count_treasure_detection_scrolls(snapshot)
                > self._mining_detection_scroll_target(snapshot)
            )
            if detected_total == 0:
                self._mining_stall_turns = MINING_STALL_LIMIT
                return self._finish_mining_floor(snapshot)
            if (
                detected_total <= BARREN_FLOOR_SKIP_THRESHOLD
                and has_spare_detection_scroll
            ):
                self._mining_stall_turns = MINING_STALL_LIMIT
                key = self._finish_mining_floor(snapshot)
                self.last_reason = "fundraise:skip-barren-floor"
                return key

        # Loot, equipment, detection, and combat remain handled above. Consume
        # the detected set itself as one dig-aware reachable-treasure closure.
        return self._mining_closure_key(snapshot)

        adjacent_gold = min(
            (
                grid
                for grid in snapshot.grids.values()
                if grid.has_gold
                and snapshot.player.position.distance_to(grid.position) == 1
            ),
            key=lambda grid: (
                abs(snapshot.player.position.y - grid.position.y)
                + abs(snapshot.player.position.x - grid.position.x)
                != 1,
                grid.position.y,
                grid.position.x,
            ),
            default=None,
        )
        if self._mining_sweep_done:
            self._mining_sweep_revealed_grids = max(
                self._mining_sweep_revealed_grids, len(snapshot.grids)
            )
        # Floor loot is handled above before chasing
        # veins — it is walkable gold we would otherwise leave behind.
        # Productivity leash: MINING_STALL_LIMIT turns with no gold collected means the
        # remaining veins are effectively out of reach — leave for a fresh floor. Not reset
        # here, so once tripped we keep heading out (still grabbing any adjacent gold / loot
        # above on the way) until we collect again or change floor.
        if (
            self._mining_stall_turns >= MINING_STALL_LIMIT
            and adjacent_gold is None
        ):
            return self._finish_mining_floor(snapshot)
        # Phase 1 (user design): SWEEP the detected area before collecting — map
        # the terrain so every cheap vein gains a known walkable approach
        # (upstream steps already killed monsters and grabbed loot on the way).
        # The old routine skipped this and burned its leash tunneling toward one
        # deep vein, leaving most of the detection uncollected.
        if not self._mining_sweep_done:
            oscillating = self._is_oscillating()
            sweep = self._mining_sweep_step(snapshot)
            if oscillating and self._mining_sweep_goal is not None:
                goal = self._mining_sweep_goal
                position = snapshot.player.position
                oscillation_cells = set(self._recent)
                self._mining_sweep_escape_pairs.append((position, goal))
                escape_goals = {
                    escape_goal
                    for _, escape_goal in self._mining_sweep_escape_pairs
                }
                # A frontier that retargets to a cell in the stationary output
                # cycle (especially the adjacent tile just left) is view flicker,
                # not exploration. The three-escape fallback also catches an
                # alternating pair just outside the sampled position set.
                flickering = goal in oscillation_cells
                repeated_small_set = (
                    len(self._mining_sweep_escape_pairs) == 3
                    and len(escape_goals) <= 2
                )
                if flickering or repeated_small_set:
                    self._mining_swept_dead_targets.update(escape_goals)
                    sweep = self._mining_sweep_step(snapshot)
                # Keep the evidence while the replacement route still takes
                # us through the same output cycle.  Clearing it here made
                # each bad frontier consume another full STUCK_WINDOW; the
                # CLI's broader 40-decision guard could stop the bot before
                # phase 1 blacklisted enough flickering goals to escape.
                if sweep is None or sweep not in oscillation_cells:
                    self._recent.clear()
            if sweep is not None:
                self._record_mining_sweep_step(snapshot)
                self.last_reason = "fundraise:sweep-explore"
                self._declare_reach(self._mining_sweep_goal)
                return self._step_toward(snapshot, sweep)
            self._mining_sweep_done = True
            self._mining_grids_at_sweep_done = self._mining_sweep_revealed_grids
        # Phase 2: collect distance-1 veins (walk to a floor tile beside the
        # vein, dig it directly) until none qualify. A dug vein becomes floor,
        # which can expose the vein behind it — the walk picks that up next
        # iteration, peeling whole clusters without ever digging blank rock.
        if adjacent_gold is not None:
            self._mining_stall_turns = 0
            self._mining_route_visits.clear()
            self._mining_navigation_visits.clear()
            self._mining_oscillation_retargets = 0
            self.last_reason = "fundraise:mine-treasure"
            key = self._mining_tunnel_key(
                snapshot, adjacent_gold.position, vein=adjacent_gold.position
            )
            if key is not None:
                return key
        osc = self._is_oscillating()
        if osc and self._treasure_target is not None:
            self._mining_oscillation_retargets += 1
            self._drop_mining_vein(self._treasure_target)
            self._release_claim_goal(
                "treasure-oscillation", self._treasure_target, owners=("fundraising",)
            )
            self._treasure_target = None
            self._mining_route_visits.clear()
            if (
                self._mining_oscillation_retargets
                >= MINING_OSCILLATION_RETARGET_LIMIT
            ):
                self._mining_stall_turns = MINING_STALL_LIMIT
                return self._finish_mining_floor(snapshot)
            self._recent.clear()
            osc = False
        if not osc:
            step = self._treasure_step(snapshot)
            if step is not None:
                if self._mining_navigation_stalled(snapshot):
                    return self._finish_mining_floor(snapshot)
                self._mining_route_visits[snapshot.player.position] += 1
                if (
                    self._mining_route_visits[snapshot.player.position]
                    >= MINING_ROUTE_REVISIT_LIMIT
                ):
                    failed_target = self._treasure_target
                    if failed_target is not None:
                        self._drop_mining_vein(failed_target)
                    self._release_claim_goal(
                        "treasure-route-revisited", failed_target, owners=("fundraising",)
                    )
                    self._treasure_target = None
                    self._mining_route_visits.clear()
                    step = self._treasure_step(snapshot)
                    if step is not None:
                        self.last_reason = "fundraise:seek-treasure"
                        self._declare_reach(self._treasure_target)
                        return self._step_toward(snapshot, step)
                    return self._mining_tapped_out_key(snapshot)
                self._mining_stall_turns += 1
                self.last_reason = "fundraise:seek-treasure"
                self._declare_reach(self._treasure_target)
                return self._step_toward(snapshot, step)
        # No distance-1 vein is walkable-reachable. Never tunnel through blank
        # rock toward a far vein — the user's design trades those few for
        # reliably collecting every cheap one before leaving.
        return self._mining_tapped_out_key(snapshot)

    def _mining_navigation_stalled(self, snapshot: Snapshot) -> bool:
        position = snapshot.player.position
        self._mining_navigation_visits[position] += 1
        if (
            self._mining_navigation_visits[position]
            < MINING_NAVIGATION_REVISIT_LIMIT
        ):
            return False
        self._mining_stall_turns = MINING_STALL_LIMIT
        return True

    def _secret_wall_exit(
        self, snapshot: Snapshot
    ) -> tuple[str, str | Position, Position | None] | None:
        """The next step of a walk out whose floor shows no stair and nothing to explore.

        One ladder for the town return and the income run's floor exit: (SECRET_WALL_DETECT,
        key, None) the door detection of a floor where the search is banned (search_ban);
        (SECRET_WALL_SEARCH, SEARCH_KEY, None) a search of the walls beside the player, counted;
        (SECRET_WALL_WALK, first step, wall cell) the walk to the next wall to search; else
        None (blind, confused, a forgetting maze, or every reachable wall searched)."""
        player = snapshot.player
        if self._is_forgetting_maze(snapshot) or player.blind or player.confused:
            return None
        if search_ban.banned(snapshot):
            # 99F/100F (search_ban): a door detection instead, never the search.
            detected = search_ban.detect_key(self, snapshot)
            if detected is not None:
                return SECRET_WALL_DETECT, detected, None
        elif self._undersearched_walls(player.position):
            self._record_wall_search(player.position)
            return SECRET_WALL_SEARCH, SEARCH_KEY, None
        self._claim_target_capture = []
        try:
            step = self._secret_wall_search_step(snapshot)
        finally:
            target = self._take_claim_target()
        return None if step is None else (SECRET_WALL_WALK, step, target)

    def _searched_out_escape(self, snapshot: Snapshot) -> str | None:
        """The no-progress escape of a walk out whose secret-wall search is spent.

        Asked where ``_secret_wall_exit`` answered None with nothing left to explore and no dig:
        every reachable wall has its rounds (``secret_search_limit``), so a least-visited wander
        only circles the known cells.  The navigation bound's escape answers at once (recall, an
        up stair, a Teleportation, else the visible ``livelock:exhausted``) instead of after the
        driver's loop guard.  n1-b life-433 (2026-12-07, Yeek cave 2F, no Recall, no Teleportation,
        no digger): ``fundraise:seek-upstairs-wander`` circled a sealed room until loop-detected
        and the character was replaced.  None where the search was not spent but refused (blind,
        confused, a forgetting maze, the 99F/100F search ban), in town, or where the escape
        stands down (a recall counting down): the walk goes on as before."""
        player = snapshot.player
        if (snapshot.in_town or player.blind or player.confused
                or self._is_forgetting_maze(snapshot) or search_ban.banned(snapshot)):
            return None
        self._nav_exhausted = True
        return self._navigation_livelock_key(snapshot)

    def _secret_wall_search_step(self, snapshot: Snapshot) -> Position | None:
        if search_ban.banned(snapshot):
            # 99F/100F: no walk to a wall to search it (search_ban, owner 2026-11-23 「サーチ禁止」).
            capture = self.__dict__.get("_claim_target_capture")
            if capture is not None:
                capture.append(None)
            return None
        # Every walker's one veto (policy _walk_veto, owner 2026-11-09 「退却・逃げ・狩り以外を揃える」).
        walk_veto = self._walk_veto(snapshot)
        candidates = {
            Position(y, x)
            for y, x in self._remembered_floor_t
            if self._undersearched_walls(Position(y, x))
            # Its search would be replaced by the step off (damaging_ground).
            and not damaging_ground.hurts_at(self, snapshot, Position(y, x))
        }
        start = snapshot.player.position
        seen = {start}
        queue: deque[tuple[Position, Position | None, int]] = deque(
            [(start, None, 0)]
        )
        best: tuple[tuple[int, int, int, int], Position] | None = None
        while queue:
            pos, first_step, distance = queue.popleft()
            if pos != start and pos in candidates and first_step is not None:
                # Secret exits are most likely at corridor ends. Prefer fewer
                # walkable neighbors before path distance so large room
                # perimeters do not consume the no-progress budget first.
                score = (
                    len(self._walkable_neighbors(snapshot, pos)),
                    distance,
                    pos.y,
                    pos.x,
                )
                if best is None or score < best[0]:
                    best = (score, first_step)
            for neighbor in self._walkable_neighbors(snapshot, pos):
                if (neighbor in seen or neighbor in walk_veto
                        # Owner 2026-10-19: nothing in the direction retreated from.
                        or self._in_unseen_attack_area(snapshot, neighbor)):
                    continue
                seen.add(neighbor)
                queue.append(
                    (
                        neighbor,
                        neighbor if first_step is None else first_step,
                        distance + 1,
                    )
                )
        # For the town hold (rev 9.3 R2): the chosen wall cell is in the score
        # (``pos.y, pos.x``); an armed claim site receives it.
        capture = self.__dict__.get("_claim_target_capture")
        if capture is not None:
            capture.append(
                Position(best[0][2], best[0][3]) if best is not None else None
            )
        return best[1] if best is not None else None
