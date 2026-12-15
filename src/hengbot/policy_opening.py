"""The Q34 reward -> mining kit -> Q1 transaction.

Shelf observations and the existing quest contract are the only price/count sources.
The route retains its kit choice across purchases and checkpoints.

Every stop of the route releases the character from it (``OPENING_Q1_RELEASED``): a requirement
of Q1 the route cannot meet with the money at hand (the force's DPS or HP, a carry the shelves or
the purse cannot fill, another readiness rejection after the route's shopping is done), another
quest at the head, and a step of the route's own that cannot be done (a full pack for the kit,
no progress, no route to a supplier).  The ordinary town (fundraising, the first dungeon levels)
goes on and Q1 is taken later in the ordinary fixed-quest order once its requirements are met
(MAINTAINABILITY.md rule 2).  Supervisor 2026-11-26 (owner delegation 「自由なキャラクタと戦略で
勝利を目指すこと」), n1-a life-543/544: a CL6 Amberite Rogue after Q34 measured DPS 12.7/13.17
against the Warrior row's 13.23 and stopped as quest:blocked:opening-route on every restart.
2026-11-29, n1-b life-424 (Klackon Magic-Eater CL15, 18:13:25 and 18:13:5x): after the Q34 report
the kit's detection scroll found the pack full (``purchase-pack-full:fundraising-detection``) and
the Magic-Eater, then kept on its designed stops, stopped as quest:blocked:opening-route; the
Magic-Eater exception is gone.
"""
from hengbot.model import (
    STORE_GENERAL, STORE_WEAPON, STORE_BLACK, STORE_ALCHEMIST, STORE_TEMPLE,
    StoreState,
    SV_POTION_SPEED, TVAL_POTION,
)
from hengbot.policy_types import TownNeed
from hengbot.policy_constants import (
    STORE_STUCK_LIMIT, REST_MACRO,
    FUNDRAISING_DIGGER_BASE_PRICE, FUNDRAISING_DETECTION_BASE_PRICE,
    QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN, QUEST_STATUS_REWARDED,
    QUEST_STATUS_FINISHED,
)
from hengbot.item_reservation import decision_memo
from hengbot import approach_answer, combat_answer, line_of_fire, me_capability, me_ranged_first
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.quest_strategies import (
    acceptance_dps_floor, acceptance_hp_floor, carry_floor, is_heal_potion_for,
)
from hengbot.permanent_max_hp import permanent_max_hp
from hengbot.town_arbiter import ClaimOwner, claims
from hengbot.protocol import PROTOCOL_LEGACY, PROTOCOL_SCREEN_PARITY


# Requirement category -> the required_force carry it counts (carry_floor).
Q1_CARRIES = {"quest-throwing-items": "lit_torch", "quest-healing": "heal_potions",
              "quest-speed": "speed_potions"}


def _q1_offer(matches, item):
    """A shelf row that serves a requirement (a torch only with fuel)."""
    return item.count > 0 and matches(item) and not (item.is_torch and item.fuel <= 0)


def _q1_reserve(requirements, offers):
    """(gold to buy every missing unit, first purchase, unstocked category)."""
    reserve, first = 0, None
    for category, target, current, matches in requirements:
        missing = max(0, target - current)
        for store, item in sorted(offers, key=lambda row: row[1].price):
            if not missing or not _q1_offer(matches, item):
                continue
            quantity = min(missing, item.count)
            reserve += quantity * item.price
            missing -= quantity
            if first is None:
                first = (category, store, item, quantity)
        if missing:
            return reserve, first, category
    return reserve, first, None


def _q1_affordable_targets(requirements, offers, gold, floor):
    """carry name -> lowered target: the floor, then what the rest of ``gold`` buys.

    Owner 2026-10-31 「Q1の要求値を下げ、受注可能にする」: each category is
    first bought up to its floor (``carry_floor``, never above its full
    target); the gold left then buys further units toward the full targets in
    requirement order, cheapest first, as far as the shelves hold them.  None
    when the floors cost more than ``gold`` or the shelves cannot fill them.
    """
    left = {id(item): item.count for _, item in offers}
    rows = sorted(offers, key=lambda row: row[1].price)

    def buy(matches, units, budget):
        bought = spent = 0
        for _, item in rows:
            while (bought < units and left[id(item)] > 0 and _q1_offer(matches, item)
                   and (budget is None or spent + item.price <= budget)):
                left[id(item)] -= 1
                bought, spent = bought + 1, spent + item.price
        return bought, spent

    targets, budget = {}, gold
    for category, target, current, matches in requirements:
        name = Q1_CARRIES[category]
        lowest = min(target, floor.get(name, target))
        bought, spent = buy(matches, max(0, lowest - current), None)
        targets[name], budget = current + bought, budget - spent
        if targets[name] < lowest:
            return None
    if budget < 0:
        return None
    for category, target, current, matches in requirements:
        name = Q1_CARRIES[category]
        bought, spent = buy(matches, max(0, target - targets[name]), budget)
        targets[name] += bought
        budget -= spent
    return targets


# The policy attribute: why the route released this character (None: not released).
OPENING_Q1_RELEASED = "_opening_q1_released"
OPENING_Q1_RELEASED_REASON = "opening-q1:released"


class OpeningRouteMixin:
    def _opening_q1_active(self, snapshot):
        """The route owns the town: Q1 is pending (``_opening_q1_pending``) and not released."""
        return (getattr(self, OPENING_Q1_RELEASED, None) is None
                and self._opening_q1_pending(snapshot))

    def _opening_q1_pending(self, snapshot):
        """Q34 is done and Q1, approved, is untaken or taken (not completed, failed or skipped).

        The route's own state (released or not) is not read: what Q1 still asks of the
        character (its throwing torches, ``_opening_q1_torches_reserved``) stands after the
        route has released it to the ordinary town (supervisor 2026-12-11, n1-b life-450).
        """
        # The transaction needs protocol-3 stock/skill/light observations.
        # Legacy checkpoints retain their existing, independent town owners.
        if (getattr(snapshot, "protocol_version", PROTOCOL_LEGACY) < PROTOCOL_SCREEN_PARITY
                or not getattr(snapshot, "quests", None)):
            return False
        quests = self._known_fixed_quests(snapshot)
        q34, q1 = quests.get(34), quests.get(1)
        return bool(
            snapshot.player.class_id >= 0
            and q34 is not None
            and q34.status in {QUEST_STATUS_REWARDED, QUEST_STATUS_FINISHED}
            and q1 is not None
            and q1.status in {QUEST_STATUS_UNTAKEN, QUEST_STATUS_TAKEN}
            and self.approved_quest_strategy(1) is not None
        )

    def _opening_q1_shopping(self, snapshot):
        return snapshot.in_town and self._opening_q1_active(snapshot)

    def _opening_q1_requirements(self, snapshot):
        """The Q1 carries, at the counts the route lowered them to (if it did)."""
        full = self._opening_q1_full_requirements(snapshot)
        carry = getattr(self, "_quest_carry_lowered", None)
        if carry is None or carry[0] != 1:
            return full
        return tuple((category, min(target, carry[1].get(Q1_CARRIES[category], target)),
                      current, matches)
                     for category, target, current, matches in full)

    def _opening_q1_full_requirements(self, snapshot):
        return decision_memo(
            self, "opening-q1-requirements", snapshot, (),
            lambda: self._opening_q1_requirements_uncached(snapshot),
        )

    def _opening_q1_requirements_uncached(self, snapshot):
        profile = self.approved_quest_strategy(1)
        force = self._strategy_force_for_snapshot(snapshot, profile, lowered=False)
        # Ask the same DPS/HP calculation as readiness. Carries may still fail;
        # its measurements are nevertheless populated before that rejection.
        previous = self._fixed_quest_readiness
        self._fixed_quest_readiness = {}
        try:
            self._approved_strategy_force_ready(snapshot, profile)
            measured = self._fixed_quest_readiness["strategy_force"]
        finally:
            self._fixed_quest_readiness = previous
        # The same class-resolved tier floors as readiness (QUEST_1 class 16).
        tier = force.get("no_healing_tier", {})
        class_id = snapshot.player.class_id
        no_heal = bool(tier and permanent_max_hp(snapshot.player) >= acceptance_hp_floor(tier, class_id)
                       and measured["dps"]["measured"] >= acceptance_dps_floor(tier, class_id))
        return (
            ("quest-throwing-items", int(force.get("throwing_items", {}).get("lit_torch", 0)),
             self._count_throwing_torches(snapshot), lambda item: item.is_torch),
            ("quest-healing", 0 if no_heal else int(force.get("heal_potions", 0)),
             self._strategy_heal_potion_count(snapshot, force),
             lambda item: is_heal_potion_for(item, force)),
            ("quest-speed", 0 if no_heal else me_capability.force_count(
                self, snapshot, force, "speed_potions"),
             self._exact_potion_count(snapshot, SV_POTION_SPEED),
             lambda item: item.tval == TVAL_POTION and item.sval == SV_POTION_SPEED),
        )

    def _opening_q1_pages(self, snapshot):
        pages = {}
        for store, page in self._town_supplier_stock.items():
            observed = self._town_supplier_stock_observations.get(store)
            if (observed is not None and observed[0] == self._effective_town_id(snapshot)
                    and (page.stock_num is None or page.stock_num <= len(page.items))):
                pages[store] = page
        for store, census in getattr(self, "_opening_q1_shelves", {}).items():
            if census["town"] == self._effective_town_id(snapshot) and census["complete"]:
                items = [item for top, page in sorted(census["pages"].items()) for item in page.items]
                pages[store] = StoreState(store, items)
        if (snapshot.store is not None
                and (snapshot.store.stock_num is None or snapshot.store.stock_num <= len(snapshot.store.items))):
            pages[snapshot.store.store_type] = snapshot.store
        return pages

    @claims(ClaimOwner.SHOP_BUY, census_only=True)
    def _opening_q1_store_key(self, snapshot):
        """Survey every emitted shelf page before choosing the affordable kit."""
        page = snapshot.store
        if page is None or not self._opening_q1_active(snapshot):
            return None
        if page.stock_num is None or page.page_size is None or page.page_top is None:
            return None
        shelves = getattr(self, "_opening_q1_shelves", None)
        if shelves is None:
            shelves = self._opening_q1_shelves = {}
        entry = getattr(self._store_visit, "opened_sequence", self._decision_sequence)
        census = shelves.get(page.store_type)
        town = self._effective_town_id(snapshot)
        if (census is None or census["town"] != town or census["entry"] != entry
                or census["stock_num"] != page.stock_num):
            census = shelves[page.store_type] = dict(
                town=town, entry=entry, stock_num=page.stock_num, pages={}, complete=False,
                visits={},
            )
        census["pages"][page.page_top] = page
        census["complete"] = all(top in census["pages"]
                                 for top in range(0, page.stock_num, page.page_size))
        stage, store, ware, _, _ = self._opening_q1_plan(snapshot)
        needs_page = (not census["complete"] or
                      (store == page.store_type and ware is not None and ware not in page.items))
        if needs_page:
            count = census["visits"].get(page.page_top, 0) + 1
            census["visits"][page.page_top] = count
            if count >= STORE_STUCK_LIMIT:
                return self._opening_q1_stop("shelf-page-no-progress:" + str(page.store_type))
            self.last_reason = "shop:opening-route-page"
            return " "
        if store == page.store_type and ware is not None and page.page_top > 0:
            # IST and one-shot composition intentionally admit page one only.
            # Never silently buy a weaker first-page tool instead.
            return self._opening_q1_stop("purchase-requires-first-page:" + stage)
        return None

    def _opening_q1_plan(self, snapshot):
        """Return (stage, supplier, ware, quantity, missing-gold).

        A plan is a pure projection, so the router, purchase selector and
        retention can all read it without advancing the transaction.
        """
        # Acceptance commits the optional kit shopping. Mandatory quest
        # reserves still get replenished if they become short before entry.
        quest = self._known_fixed_quests(snapshot).get(1)
        accepted = quest is not None and quest.status == QUEST_STATUS_TAKEN
        requirements = self._opening_q1_full_requirements(snapshot)
        pages = self._opening_q1_pages(snapshot)
        suppliers = []
        if requirements[0][1] > requirements[0][2]:
            suppliers.append((STORE_GENERAL, "quest-throwing-items"))
        # Optional kit surveys must never displace Q1 on an empty purse.
        # Known offers take precedence over the existing base-price estimates.
        if (not accepted and not getattr(self, "_opening_q1_kit_bought", False)
                and not any(target > current for _, target, current, _ in requirements)):
            for store, category, floor in (
                (STORE_GENERAL, "fundraising-digger", FUNDRAISING_DIGGER_BASE_PRICE),
                (STORE_WEAPON, "fundraising-digger", FUNDRAISING_DIGGER_BASE_PRICE),
                (STORE_BLACK, "fundraising-digger", FUNDRAISING_DIGGER_BASE_PRICE),
                (STORE_ALCHEMIST, "fundraising-detection", FUNDRAISING_DETECTION_BASE_PRICE),
            ):
                if (store in pages or snapshot.player.gold >= floor):
                    suppliers.append((store, category))
        if requirements[1][1] > requirements[1][2]:
            suppliers.append((STORE_TEMPLE, "quest-healing"))
            suppliers.append((STORE_BLACK, "quest-healing"))
        if requirements[2][1] > requirements[2][2]:
            suppliers.append((STORE_BLACK, "quest-speed"))
        reachable = [(store, category) for store, category in suppliers
                     if self._town_need_supplier_reachable(snapshot, TownNeed(store, category, "normal"))]
        for store, category in reachable:
            if store not in pages:
                return "observe:" + category, store, None, 0, 0
        offers = [(store, item) for store, _ in reachable
                  for item in pages[store].items if item.count > 0]
        diggers = [(store, item) for store, item in offers
                   if item.is_digging_tool and not self._equip_blocked_by_identification(item)]
        owned = [item for item in (*snapshot.inventory, *snapshot.equipment)
                 if item.is_digging_tool and not self._equip_blocked_by_identification(item)]
        reserve, first, unstocked = _q1_reserve(requirements, offers)
        self._quest_carry_lowered = None
        if unstocked is not None or reserve > snapshot.player.gold:
            # 「Q1の要求値を下げ、受注可能にする」 (owner 2026-10-31; QUEST_1
            # carry_floor 「携行品を全部は買えない時の下限」): buy what the gold
            # and the shelves allow down to the strategy's carry floor; readiness
            # and entry read the same lowered counts (_strategy_force_for_snapshot).
            # A short shelf is one way of not being able to buy them all (n1-b
            # life-387 2026-11-13 12:30: 14 torches, four on the General Store's
            # shelf, Magic-Eater floor 9, stopped as stop:stock).
            lowered = _q1_affordable_targets(
                requirements, offers, snapshot.player.gold,
                carry_floor(self.approved_quest_strategy(1).required_force,
                            snapshot.player.class_id))
            if lowered is None and unstocked is not None:
                return "stop:stock:" + unstocked, None, None, 0, 0
            if lowered is None:
                return ("stop:unaffordable-quest-reserve", None, None, 0,
                        reserve - snapshot.player.gold)
            self._quest_carry_lowered = (1, lowered)
            reserve, first, _ = _q1_reserve(self._opening_q1_requirements(snapshot), offers)
        if first is not None:
            category, store, item, quantity = first
            return category, store, item, quantity, 0
        if not getattr(self, "_opening_q1_kit_bought", False):
            affordable = [(store, item) for store, item in diggers
                          if item.price <= snapshot.player.gold]
            if affordable:
                store, item = max(affordable, key=lambda row: self._digging_tool_sale_quality(row[1]))
                if not owned or self._digging_tool_sale_quality(item) > max(
                        self._digging_tool_sale_quality(it) for it in owned):
                    return "fundraising-digger", store, item, 1, 0
            second = self._opening_q1_second_digger(snapshot, diggers, owned, offers)
            if second is not None:
                store, item = second
                return "fundraising-digger", store, item, 1, 0
            detection = sorted(((store, item) for store, item in offers
                                if item.is_treasure_detection_scroll
                                and item.price <= snapshot.player.gold),
                               key=lambda row: row[1].price)
            if detection:
                store, item = detection[0]
                quantity = (snapshot.player.gold // item.price if item.price > 0 else item.count)
                return "fundraising-detection", store, item, min(item.count, quantity), 0
        return "quest", None, None, 0, 0

    def _opening_q1_second_digger(self, snapshot, diggers, owned, offers):
        """A Magic-Eater's second kit digger, or None.

        Digging power counts each wielded TR_TUNNEL pval*20 and each hand's
        non-heavy weapon weight/10 (calc_skill_dig), so mining wields a
        digger in both hands (fundraise:wield-digger).  The Q1 reserves are
        already met before the kit is considered; the second digger keeps
        the price of one Treasure Detection scroll for the minimum kit.  An
        unaffordable second digger is left to the next town visit (the
        fundraising two-digger target).  Owner 2026-10-30: one shovel made
        the Magic-Eater's first mining run slow.
        """
        if snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER:
            return None
        carried = sum(max(1, item.count) for item in owned)
        if carried != 1:
            return None
        reserve = 0
        if self._count_treasure_detection_scrolls(snapshot) <= 0:
            prices = [item.price for _, item in offers if item.is_treasure_detection_scroll]
            if not prices:
                return None
            reserve = min(prices)
        affordable = [(store, item) for store, item in diggers
                      if item.price + reserve <= snapshot.player.gold]
        if not affordable:
            return None
        return max(affordable, key=lambda row: (self._digging_tool_sale_quality(row[1]),
                                                -row[1].price))

    def _opening_q1_purchase(self, snapshot):
        if snapshot.store is None:
            return None
        _, store, ware, _, _ = self._opening_q1_plan(snapshot)
        if store != snapshot.store.store_type:
            return None
        # A cached letter is never an address on a different observed page.
        return next((item for item in snapshot.store.items if item == ware), None)

    def _opening_q1_strike(self, snapshot, adjacent):
        """The weakest adjacent hostile, in the dungeon's order: the Magic-Eater's
        ranged answer first (me_ranged_first; owner 2026-10-31 「近接以外の攻撃
        手段も街で使う」), else melee."""
        return combat_answer.strike_key(self, snapshot, self._weakest(adjacent), "melee")

    def _opening_q1_shot(self, snapshot, hostiles):
        """The ranged answer (me_ranged_first) to the nearest hostile on a clear
        row, column or diagonal in view, else None."""
        here = snapshot.player.position
        for monster in sorted(hostiles, key=lambda each: each.distance):
            dy, dx = abs(monster.position.y - here.y), abs(monster.position.x - here.x)
            if not (dy == 0 or dx == 0 or dy == dx) or not line_of_fire.known_sight(
                    snapshot, here, monster.position):
                continue
            key = me_ranged_first.attack_key(self, snapshot, monster)
            if key is not None:
                return key
        return None

    @claims(ClaimOwner.QUEST_REQUEST, census_only=True)
    def _opening_q1_stop(self, detail, snapshot=None):
        """End the route as ``detail``: the character is released from it (module docstring)
        and None is returned, so the rungs below answer this board."""
        setattr(self, OPENING_Q1_RELEASED, detail)
        self._opening_q1_failure = None
        self._quest_carry_lowered = None
        self.last_reason = OPENING_Q1_RELEASED_REASON
        return None

    def _opening_q1_route_stalled(self, snapshot, stage) -> bool:
        """Whether the route's own next step repeats on one cell of one state.

        No-progress purchases and multi-cell town oscillation share the store
        retry bound; real inventory/gold progress resets it.  Only the route's
        own steps count.  A town fight is decided before this (n1-c life-127
        2026-11-04 07:31: eight actions killing a mercenary on one cell stopped
        the bot as no-progress:quest), and an equipment transaction in flight
        answers the route's approach with its own wait under its own bound
        (life-128 07:38: no-progress:observe:fundraising-digger on the seven
        waits for a cloak whose curse changed its name).
        """
        session = self._equipment_transaction_session
        if session is not None and not session.complete:
            return False
        progress = (stage, snapshot.player.gold,
                    tuple((it.slot, it.name, it.count) for it in snapshot.inventory))
        if getattr(self, "_opening_q1_progress", None) != progress:
            self._opening_q1_progress = progress
            self._opening_q1_positions = {}
        position = snapshot.player.position
        visits = self._opening_q1_positions
        visits[position] = visits.get(position, 0) + 1
        return visits[position] >= STORE_STUCK_LIMIT

    def _opening_q1_light_to_wield(self, snapshot):
        """The light to wear before Q1, or None to keep the worn one.

        The Q1 visit-fuel estimate only asks whether a change is wanted; the
        light to wear is the one light-quality rule's (_light_to_wield), so a
        burning lantern is never swapped for a torch.  An unidentified lantern
        shows no fuel (D48, n1-c life-069 2026-10-31 19:42: 真鍮のランタン
        {並, Q34} gave way to a torch; owner 「Q1の段階でランタンを松明に持ち
        替えている」).  A torch kept for Q1's throwing carry is not worn.
        """
        judgment = self._light_judgment(snapshot)
        worn = judgment.worn
        if judgment.one_shot_quest_entry_ready or (
                worn is not None and worn.known
                and worn.fuel >= self._q1_visit_light_fuel(snapshot)):
            return None
        light = self._light_to_wield(snapshot)
        if light is None or light.is_cursed or light.is_broken:
            return None
        torch_reserve = self._opening_q1_requirements(snapshot)[0][1]
        if light.is_torch and self._count_throwing_torches(snapshot) <= torch_reserve:
            return None
        return light

    @claims(ClaimOwner.QUEST_REQUEST, census_only=True)
    def _opening_q1_town_key(self, snapshot, hostiles):
        if not self._opening_q1_active(snapshot) or not snapshot.in_town:
            return None
        if getattr(self, "_opening_q1_failure", None):
            return self._opening_q1_stop(self._opening_q1_failure, snapshot)
        if self._effective_town_id(snapshot) != 0:
            return self._opening_q1_stop("not-in-outpost")
        # Finish the reward pickup transaction (the latch rebuilt after a
        # restart, town_quest_reward) before spending its proceeds.
        from hengbot import town_quest_reward
        if town_quest_reward.pending(self, snapshot) is not None:
            key = self._fixed_quest_key(snapshot, hostiles)
            if key is not None:
                return key
            # A completed pickup clears the latch and yields no key of its
            # own; the purchases for Q1 continue on this same board.
            if self._fixed_quest_reward_pending is not None:
                return self._opening_q1_stop("reward-unavailable")
        head = self._fixed_quest_head(snapshot)
        if head is not None and head.id != 1:
            return self._opening_q1_stop("competing-quest:" + str(head.id), snapshot)
        self._opening_q1_funding = None
        self._opening_q1_funding_left = False
        self._supply_stockout_gold_target = None
        self._fundraising_mode = None
        self._planned_mining_runs = None
        stage, store, ware, quantity, debt = self._opening_q1_plan(snapshot)
        if stage.startswith("stop:"):
            return self._opening_q1_stop(stage, snapshot)
        if ware is not None and not self._store_purchase_fits_pack(snapshot, ware):
            return self._opening_q1_stop("purchase-pack-full:" + stage)
        if snapshot.player.afraid and self._physical_adjacent_hostiles(snapshot):
            # Fear forbids melee (「恐くて…を攻撃できない！」, cmd-attack.cpp):
            # the ordinary survival ladder answers this board (flee, ranged),
            # and it is not a no-progress visit of the route (D49 n1-c
            # life-066: seven futile melee keys, then no-progress:quest).
            return None
        # Settle town combat before shopping travel can pull us away again.
        # Otherwise the shop step and mob approach undo one another forever.
        if store is not None or self._physical_adjacent_hostiles(snapshot):
            combat = self._town_kill_mob_key(snapshot)
            if combat is not None:
                return combat
            adjacent = [monster for monster in hostiles
                        if snapshot.player.position.distance_to(monster.position) <= 1
                        and not self._step_raises_unintended_confirm(snapshot, monster.position)]
            if adjacent and self._can_fight_in_dungeon(0):
                return self._opening_q1_strike(snapshot, adjacent)
        if self._opening_q1_route_stalled(snapshot, stage):
            return self._opening_q1_stop("no-progress:" + stage)
        if store is not None:
            step = self._shopping_approach_step(snapshot, store_type=store,
                                                requester="quest-request")
            if step is None:
                return self._opening_q1_stop("supplier-route-unavailable:" + stage)
            self.last_reason = "shop:approach"
            site = "supplier-operation-unavailable:" + stage
            before = approach_answer.answer_stamp(self)
            key = self._shopping_approach_key(snapshot, step, "shop:travel")
            if key is not None:
                return key
            # Owner 2026-11-18 Q2: a yield to the town's holder waits for it (None this
            # board), then stops named after it; no route stops as before.
            verdict = approach_answer.after_empty(self, site, approach_answer.since(self, before))
            if verdict == approach_answer.WAIT:
                return None
            key = self._opening_q1_stop(verdict or site)
            if verdict is not None:
                self.last_reason = verdict
            return key
        self._opening_q1_kit_bought = True
        light = self._opening_q1_light_to_wield(snapshot)
        if light is not None:
            self.last_reason = "opening-q1:equip-light"
            key = self._equipment_wield(snapshot, "light-loadout", light, "light")
            return key if key is not None else self._opening_q1_stop("light-equip-unavailable")
        # Readiness refuses Q1 below full HP and under a temporary status
        # (not-full-hp / temporary-status); rest-as-needed waits out both
        # (PlayerType::is_fully_healthy, player-type-definition.cpp:75-91).
        # n1-b life-385 2026-11-13 08:44: afraid at full HP in the Outpost,
        # the route stopped as readiness:temporary-status on every board.
        if (snapshot.player.hp < snapshot.player.max_hp
                or not self._temporary_status_clear(snapshot)):
            if not hostiles:
                self.last_reason = "town:recover"
                return REST_MACRO
            combat = self._town_kill_mob_key(snapshot)
            if combat is not None:
                return combat
            adjacent = [monster for monster in hostiles
                        if snapshot.player.position.distance_to(monster.position) <= 1
                        and not self._step_raises_unintended_confirm(snapshot, monster.position)]
            if adjacent and self._can_fight_in_dungeon(0):
                return self._opening_q1_strike(snapshot, adjacent)
            # A hostile in view, not beside the player, that the hunt does not
            # walk to never stops the route (n1-b life-336 2026-11-07 09:05: a
            # veteran fled from the Magic Missile to 2 cells, and every board
            # after the restart stopped as recovery-hostile-unreachable).  A
            # clear shot is taken; else the walk to the Q1 entrance goes on
            # (owner 2026-10-26).
            shot = self._opening_q1_shot(snapshot, hostiles)
            if shot is not None:
                return shot
            if adjacent:
                # Beside the player where the town refuses melee (NO_MELEE): the
                # walk would pass it on every step (test_opening_route_r3_recorded).
                return self._opening_q1_stop("recovery-hostile-unreachable")
        # Taken quests are checked at the entrance by the same safety gate,
        # rather than rebuilding their combat model on every town step.
        if (head is None or head.status != QUEST_STATUS_TAKEN) and not self._fixed_quest_ready(snapshot, 1):
            return self._opening_q1_stop("readiness:" + str(self._fixed_quest_readiness), snapshot)
        key = self._fixed_quest_key(snapshot, hostiles)
        if key is not None:
            return key
        operation = "quest-entry-unavailable" if head is not None and head.status == QUEST_STATUS_TAKEN else "quest-request-unavailable"
        return self._opening_q1_stop(operation)
