"""The town visit's stages: one table, one trace (town rebuild stage 3-1).

Owner 2026-11-12 「1〜3まで一気に進める」, stage 3 「町の訪問を明示した計画（状態の流れ）に」:
the town visit becomes an explicit plan whose stages replace the hold flags
and the late rewrite layers, and the owner-retired burst becomes per-stage
deadlines.  Stage 3-1 names the stages and the stage of every town decision;
nothing decides from it yet, so no decision changes.

``STAGES`` is the visit's flow in its order; ``FAMILY_STAGE`` gives every
owner family (``town_arbiter.owner_families``, the one family list) its stage.
A family of the dungeon ladder that may still answer a town board (survival,
combat, escape, the detectors, bookkeeping ...) is an ``INTERRUPT``: it
answers inside the stage the plan is in and does not move it.  ``town-plan``
-- the progress seam ``_town_procurement_decision`` and the town end's
blocked keys -- is the ``REWRITE`` stage: the layer stage 3 retires, so the
trace counts how often it still answers.

``note_decision`` runs on the ``choose_key`` exit of a town board and keeps
the visit's trace (``TownVisit.plan_segments``): one segment per run of
decisions in one stage, ``[stage, first_sequence, last_sequence, decisions,
interrupts]``.  ``facts`` is the decision log's view of it.

scripts/town_visit_plan_lint.py fails on an owner family without a stage, a
stale row, or a stage outside ``STAGES`` (0 gaps).
"""
from __future__ import annotations

from hengbot.home_full_relief import relief_of
from typing import Any

# The visit's stages, in the order a visit flows through them.
STAGES: tuple[str, ...] = (
    "home",            # Home catalogue, withdrawals, deposits, disposal
    "identification",  # identification, curses and enchantment
    "equipment",       # the equipment optimizer and its transaction
    "sell",            # sales
    "buy",             # purchases and the store router's walks
    "quest",           # quest requests, rewards, bounties
    "travel",          # cross-town shopping and rumours
    "fundraising",     # a fundraising run decided in town
    "departure",       # leaving town (stairs, recall, wilderness)
)
INTERRUPT = "interrupt"
REWRITE = "rewrite"

FAMILY_STAGE: dict[str, str] = {
    "home-errand": "home",
    "home-scan": "home",
    "home-visit": "home",
    "identification": "identification",
    "curse-enchant": "identification",
    "equipment-opt": "equipment",
    "equipment-txn": "equipment",
    "shop-sell": "sell",
    "shop-buy": "buy",
    "store-router": "buy",
    "quest-request": "quest",
    "cross-town": "travel",
    "rumor": "travel",
    "fundraising": "fundraising",
    "departure": "departure",
    "town-plan": REWRITE,
    # The dungeon ladder's families: they answer inside the current stage.
    "survival": INTERRUPT,
    "detectors": INTERRUPT,
    "positioning": INTERRUPT,
    "esp-threat": INTERRUPT,
    "escape": INTERRUPT,
    "combat": INTERRUPT,
    "hunt": INTERRUPT,
    "explore": INTERRUPT,
    "floor-loot": INTERRUPT,
    "quest-sweep": INTERRUPT,
    "bookkeeping": INTERRUPT,
    "idle": INTERRUPT,
    "misc": INTERRUPT,
}

# The owners' stage transitions (town rebuild stage 3-3e).  After the owner of
# a town decision has spoken, the plan may move the visit to another owner's
# step: these are every replacement the progress step
# (``_town_procurement_decision``) makes, each named and owned by the family
# whose stage the result belongs to.  name -> (owner family, the TownMixin
# method that decides it), in the order the step consults them.  A method
# returns ``STAY`` when its transition does not apply (the step goes on), and
# declares its name with ``note_transition`` when it replaces the decision.
# scripts/town_visit_plan_lint.py fails on a family without a stage, the
# rewrite stage, or a method the policy lacks.
TRANSITIONS: dict[str, tuple[str, str]] = {
    # Closing equipment over an overweight pack shows Home's weight relief.
    "closing-equipment-weight": ("home-visit", "_closing_equipment_weight_transition"),
    # A Home sequence holding the store router keeps the holder's step.
    "holder-keeps-store-router": ("store-router", "_store_router_hold_transition"),
    # An admitted town-loot walk continues until the pickup.
    "committed-loot": ("floor-loot", "_committed_loot_transition"),
    # A repeated, ineffective step to a bounty's cell names its route.
    "bounty-route-nonprogress": ("quest-request", "_bounty_route_nonprogress_transition"),
    # A posted shop operation's await is its defect, not a new errand.
    "posted-shop-operation": ("shop-buy", "_posted_shop_operation_transition"),
    # The identify-staff shortage keeps its direct supplier route.
    "identify-staff-supplier": ("fundraising", "_identify_staff_supplier_transition"),
    # A town step that makes no progress hands over to the supplier walk.
    "progress-handover": ("store-router", "_progress_handover_transition"),
}
# A transition method's answer when its transition does not apply.
STAY = object()

# -- the plan's rows on the claim ladder (town rebuild stage 3-4) ----------
# town_hold's ladder, town_arbiter's family registration and the reasons the
# transitions write read these names here.  The ranks are unchanged.
# The progress step itself: the ``town-plan`` family's rung in the ladder's
# rewrite section (``town_hold._RUNGS``), ranked after the detectors.
STEP_RUNG: tuple[str, str] = ("_town_procurement_decision", "town-plan")
# The progress invariant's reasons, which the transitions (and the shop
# owner's continuation of an observed shelf) write.  They belong to the
# detectors' family and rank at the detectors' rewrite rank, where they ranked
# as the cycle detector's ordinary rung; the ladder names their rung after
# the plan (``PROGRESS_INVARIANT_RUNG``: producer label, family).
PROGRESS_INVARIANT_PREFIX = "town-progress-invariant:"
PROGRESS_INVARIANT_RUNG: tuple[str, str] = ("town-visit-plan:progress-invariant", "detectors")
PROGRESS_DEFECT_PREFIX = PROGRESS_INVARIANT_PREFIX + "defect:"
PROGRESS_APPROACH_REASON = PROGRESS_INVARIANT_PREFIX + "approach"
CONTINUE_OBSERVED_SHOP_REASON = PROGRESS_INVARIANT_PREFIX + "continue-observed-shop"
# The town repetition cycle's one-turn break (_town_special_key): a detectors'
# reason of the visit too, ranked at the same plan rung (stage 3-4b).
CYCLE_BREAK_REASON = "town:cycle-break"
# The reasons the plan's detector-family rung ranks.
PLAN_DETECTOR_REASONS: tuple[str, ...] = (PROGRESS_INVARIANT_PREFIX, CYCLE_BREAK_REASON)


def progress_defect_reason(winner: str, progress: str) -> str:
    """The reason of a decision the progress invariant names a defect: the
    producer's reason ``winner`` and the progress action that replaced it."""
    return f"{PROGRESS_DEFECT_PREFIX}{winner}=>{progress}"

# -- the stages' deadlines (town rebuild stage 3-5) --------------------------
# Owner 2026-11-12 (the owner-retired burst becomes per-stage deadlines),
# 2026-11-13 「測った最大の2倍を期限に」, 2026-11-14 「ループと止まり以外の全訪問で測る」,
# 2026-11-14 「歩きは数えない」 and 2026-11-15 (a deadline catches a stuck stage,
# not one that keeps completing its work): a visit's own operations in one
# stage (no interrupt, no walk: is_walking) since the stage last completed an
# observed unit of its work (note_observed_progress) past the stage's deadline
# stop the visit under the stage's name (STAGE_DEADLINE_STOP_PREFIX + stage).
# Each deadline is twice the largest of three measurements of the stage's
# per-visit maximum of that count, all taken 2026-11-15 under this counting
# and over the visits that did not end in a loop or a stop:
#   journals: the 280 recorded town-arrival journals under C:\hengband-backups
#     (2026-11-03 .. 11-15), scripts/town_stage_deadline_measure.py: 95 visits
#     (86 that reached their departure, counted up to the recall read or the
#     stairs and through the recall countdown; 6 that ended in the player's
#     death; the 3 Zul round trips).  Excluded are the 185 visits that ended
#     in a town loop (loop-detected, stuck-prompt, a forced repetition
#     departure) or a named stop (town:blocked:*, quest:blocked:*,
#     departure-unsatisfiable, owner-retired-burst, no-key-exhausted ...).
#   replay: the same 95 visits replayed through choose_key (this counting on
#     main 5602f6e110, deadlines lifted) until they left the record.
#   recorded tests: the town visits of the 583 *_recorded test modules (2887
#     passing tests) run with the deadlines lifted, the 634 visits of passing
#     tests that did not end in a loop or a stop.  Left out are n1-b
#     life-300's visit (tests/test_n1b_300_identification_wait_recorded),
#     which ends in a forced repetition departure when driven to its end.
# The first deadlines (2026-11-13/14 morning) counted walks too: n1-a life-522
# and n1-b life-395/396 stopped at town:blocked:stage-deadline:equipment while
# walking to Home (approach-home, town:kill-mob-approach).  The deadlines of
# 2026-11-14 counted every operation of the visit: n1-b life-397 2026-11-15
# 00:48:40 stopped at town:blocked:stage-deadline:sell in a run of sales
# (tests/test_stage_deadline_sell_1115_recorded).  Their measurements, the
# whole visit's operations, were (journals, replay, recorded tests): home
# (30, 8, 26), identification (13, 4, 10), equipment (14, 6, 30), sell (12, 5,
# 6), buy (18, 8, 17), quest (14, 8, 7), travel (1, 1, 1), fundraising (0, 0,
# 1), departure (55, 1, 9).
# 2026-11-13 の再生の測り×2、観戦のボットが超えたら見直す
STAGE_MEASURED: dict[str, tuple[int, int, int]] = {
    # stage: (journals, replay, recorded tests), 2026-11-15, the count since
    # the stage's last observed unit of work, walks not counted
    "home": (8, 3, 11),
    "identification": (2, 1, 6),
    "equipment": (5, 4, 9),
    "sell": (2, 2, 3),
    "buy": (9, 5, 6),
    "quest": (2, 2, 6),
    "travel": (1, 1, 2),
    "fundraising": (0, 0, 1),
    "departure": (65, 42, 22),
}
# Owner 2026-11-14 「期限を付けず数が貯まったら測る」: the travel (cross-town,
# rumor) and fundraising stages have no deadline yet: the records hold too few
# of their visits (2026-11-15: travel 2 journal visits, fundraising none).
# Their walking ping-pong and loops are the ping-pong guard's and the loop
# detector's.  Once each has MEASURE_AT_VISITS visits that did not end in a
# loop or a stop (scripts/town_stage_deadline_measure.py prints the count),
# its deadline becomes twice that measurement.
UNMEASURED_STAGES: frozenset[str] = frozenset({"travel", "fundraising"})
MEASURE_AT_VISITS = 5
STAGE_DEADLINES: dict[str, int | None] = {
    stage: None if stage in UNMEASURED_STAGES else 2 * max(measured)
    for stage, measured in STAGE_MEASURED.items()
}
STAGE_DEADLINE_STOP_PREFIX = "town:blocked:stage-deadline:"
# Owner 2026-11-14 「歩きは数えない」: a stage's deadline counts the stage's
# own operations only.  A walk (a step or a native travel toward a store, the
# Home, an entrance or a monster; its approach, travel, seek, step-off or walk
# reason) is not counted and is never the deadline's stop; walking ping-pong
# is the ping-pong guard's and the loop detector's.
WALKING_REASON_MARKERS: tuple[str, ...] = ("approach", "travel", "seek-", "step-off", "walk")


# A read Word of Recall's countdown is the game's, not a stage's work: it runs
# randint0(21) + 15 ticks of 10 game turns, and a fast character waits through
# many more decisions than a slow one (n1-b life-411 2026-11-21 05:51:37, 130
# town:wait-recall decisions in 318 game turns stopped the visit under
# town:blocked:stage-deadline:departure before the recall fired).  The wait is
# bounded by the countdown itself; no stage deadline counts it or stops it.
RECALL_WAIT_REASONS: frozenset[str] = frozenset({"town:wait-recall"})


def is_recall_wait(snapshot: Any, reason: str | None) -> bool:
    """Whether a town decision waits for a Word of Recall already counting down."""
    return reason in RECALL_WAIT_REASONS and bool(snapshot.player.recalling)


RESTOCK_WAIT_REASON_PREFIX = "town:wait-restock:"


def is_restock_window_wait(policy: Any, snapshot: Any, reason: str | None) -> bool:
    """Whether a town decision is the stock-turnover rest inside its open window: the window is
    game time (policy_shop ``_retry_after_store_restock``: ``STORE_RESTOCK_WAIT_TURNS`` from its
    start), and the wait's key gives way once the board's turn reaches its end (policy_town
    ``_town_restock_wait_key``), so the window bounds the wait, not a count of decisions.

    n1-a life-550 2026-12-21 00:35:30-43 (build bot-240922dd1): 16 ``R300`` rests of
    town:wait-restock:magic (Identify staff 17/20 charges) each ended within one player turn
    (6-14 game turns; an awake ズアオアトリ known by telepathy, race never killed, ends a rest:
    rest_disturbance), so 416 of the window's 1000 game turns had passed when the buy stage's
    deadline (18) named town:blocked:stage-deadline:buy."""
    if policy is None or not (reason or "").startswith(RESTOCK_WAIT_REASON_PREFIX):
        return False
    until = getattr(policy, "_town_restock_wait_until", None)
    return until is not None and snapshot.turn < until


def is_game_wait(snapshot: Any, reason: str | None, policy: Any = None) -> bool:
    """Whether a town decision is one of the game's own waits that bound themselves, which no
    stage deadline counts: the recall countdown (``is_recall_wait``), the counted rest for the
    absorbed *Destruction* in place of the inn's night (me_town_rest, at most ``REST_TRIES`` a stay
    in town; supervisor 2026-12-03), and the stock-turnover rest inside its window
    (``is_restock_window_wait``, bounded by game time)."""
    from hengbot.me_town_rest import REST_REASON
    return (is_recall_wait(snapshot, reason) or reason == REST_REASON
            or is_restock_window_wait(policy, snapshot, reason))


def is_walking(key: Any, reason: str | None) -> bool:
    """Whether a town decision is a walk, which no stage deadline counts."""
    from hengbot.policy_constants import DIRECTION_KEYS
    from hengbot.town_travel import is_travel_macro
    if isinstance(key, str) and (key in DIRECTION_KEYS.values() or is_travel_macro(key)):
        return True
    return any(marker in (reason or "") for marker in WALKING_REASON_MARKERS)

# 2026-11-15 (n1-b life-397's stop; a deadline catches a stage that is stuck,
# not one that keeps completing its work): a stage's deadline counts
# its operations since the stage last completed a unit of its work, judged
# from the observed game state, not from the bot's own claim.  A board whose
# work state (the gold, the pack and the equipment: work_state) the visit has
# not seen before is the completed unit of the decision before it (an item
# sold, bought, identified, deposited, withdrawn, worn or taken off): when
# that decision belonged to a stage (not an interrupt), the stage's count
# starts again.  A state the visit already saw (an item bought back, a pack
# toggled between two shapes) is no progress, so a stage going round in a
# circle still spends its deadline.  n1-b life-397 2026-11-15 00:48:40: the
# sell stage stopped at its deadline in the middle of a run of sales that
# each raised the gold.


def work_state(snapshot: Any) -> tuple:
    """The observed state a town stage's work changes: the gold and every
    carried and worn item's identity, count and identification.  Neither an
    inscription (the sale's preparation) nor a device's charges or a light's
    fuel (spent by an operation that may complete nothing) is part of it."""
    def items(entries: Any) -> tuple:
        return tuple(sorted(
            (item.tval, item.sval, item.count, item.aware, item.known, item.fully_known,
             item.is_ego, item.artifact_id, item.is_cursed, item.pval,
             item.to_h, item.to_d, item.to_a)
            for item in entries or ()))
    return (snapshot.player.gold, items(snapshot.inventory), items(snapshot.equipment))


# The stages the Home cap tidy's decisions belong to (home_cap): its census and takes (home),
# its walks and store leaves (store-router, shop-buy: buy) and its sales (sell).
CAP_TIDY_STAGES: tuple[str, ...] = ("home", "buy", "sell")
# The stages of the Magic-Eater's Home absorption (me_device_policy.absorb_errand_open): its
# census and takes (home) and the absorption itself (magic_eater.absorb_key, quest-request).
ABSORB_STAGES: tuple[str, ...] = ("home", "quest")


def note_observed_progress(policy: Any, snapshot: Any) -> None:
    """Restart the deadline count of the stage whose decision this board shows
    completed: a town board with a work state the visit has not seen.  Runs
    on every town decision before the deadline is read (stage_deadline_stop)."""
    if not (snapshot.in_town or snapshot.store is not None):
        return
    from hengbot.town_visit import town_visit
    visit = town_visit(policy)
    state = work_state(snapshot)
    if state in visit.observed_work_states:
        return
    visit.observed_work_states.add(state)
    if visit.previous_decision_stage in visit.stage_decisions:
        visit.stage_decisions[visit.previous_decision_stage] = 0
    relief = relief_of(policy)
    if relief is not None and relief.cap:
        # The Home cap tidy's unit of work (a take, a sale) spans the Home, the store
        # router and the sale: each one observed restarts all of their counts, so a tidy
        # that keeps moving wares never spends a deadline, while one going round in a circle
        # (no new work state) still does (owner 2026-11-19 「一気に片づける」; n1-c life-217
        # 2026-11-19 16:16, town:blocked:stage-deadline:buy after 18 wares sold, each sale's
        # leave-and-re-enter counted to the buy stage and never restarted).
        for stage in CAP_TIDY_STAGES:
            if stage in visit.stage_decisions:
                visit.stage_decisions[stage] = 0
    from hengbot import me_device_policy
    if me_device_policy.absorb_errand_open(policy, snapshot):
        # The same for the Home absorption (owner 2026-11-19 「魔法道具を自宅にため込んでいる。
        # 魔道具術師の処理ルールに従って処分」): a device taken or absorbed is new work, so an
        # absorption that keeps going never spends a deadline; one making none still does (n1-c
        # life-217 2026-11-19 17:53, town:blocked:stage-deadline:quest after twelve absorptions:
        # each absorption's board was seen after the next wait, an interrupt).
        for stage in ABSORB_STAGES:
            if stage in visit.stage_decisions:
                visit.stage_decisions[stage] = 0


def restart_stages(policy: Any, stages: tuple[str, ...]) -> None:
    """Restart the deadline counts of ``stages``: an owner's own unit of work, observed in the
    game, that spans them (the 99F/100F Restore Mana circuit's next Black Market or next lap,
    finale_bm_tour; n1-b life-416 2026-11-23 23:40:51 stopped under
    town:blocked:stage-deadline:buy in its sixth lap, each market's leave counted to the buy
    stage and never restarted, as the Home cap tidy's sales were)."""
    from hengbot.town_visit import town_visit
    counts = town_visit(policy).stage_decisions
    for stage in stages:
        if stage in counts:
            counts[stage] = 0


# The stages a multi-town errand's leg starts again in a town it had not reached (``note_errand_town``):
# each new town is the ordinary town flow on shelves the visit has not looked at, so its buy stage
# (shop:observe-and-leave, the restock wait) is the leg's own work.  n1-a life-546 2026-12-13
# 22:09:41 stopped under town:blocked:stage-deadline:buy at 18 (2 x 9, STAGE_MEASURED) in the
# fifth inn town of two errands that each reached a new town on every leg: the cross-town
# shopping circuit for identification-source:full (towns 0, 1, 3) and the Black Market tour
# (towns 0, 1), 4 counted buy decisions per town, none of them a purchase.
ERRAND_TOWN_STAGES: tuple[str, ...] = ("buy",)


def note_errand_town(policy: Any, errand: str, town: int) -> None:
    """A leg of the multi-town ``errand`` (``cross-town-shopping``, ``bm-tour``) reached ``town``:
    the first time this visit, the errand's stages count again (``ERRAND_TOWN_STAGES``).

    Credited once per errand and town a visit, so the restarts are bounded by the towns
    (CROSS_TOWN_TOWN_IDS) and an errand stuck in one town, or going round towns it already
    reached, still spends the deadline (finale_bm_tour's rule for its circuit)."""
    from hengbot.town_visit import town_visit
    visit = town_visit(policy)
    reached = (errand, town)
    if reached in visit.errand_towns_reached:
        return
    visit.errand_towns_reached.add(reached)
    restart_stages(policy, ERRAND_TOWN_STAGES)


# A visit's trace keeps its newest segments only.
SEGMENT_LIMIT = 200
# A visit keeps its newest seam replacements and transitions only.
REWRITE_LIMIT = 100


def stage_of(family: str | None) -> str:
    """The stage of an owner family; an unknown family interrupts."""
    return FAMILY_STAGE.get(family or "", INTERRUPT)


def note_decision(policy: Any, snapshot: Any, key: Any = None) -> None:
    """Record the stage of the town decision just made: the visit's trace, and
    the stage's count of its own operations (a walk is not counted) that the
    stage deadlines read."""
    if not (snapshot.in_town or snapshot.store is not None):
        return
    from hengbot.town_hold import claim_family_of
    from hengbot.town_visit import town_visit
    stage = stage_of(claim_family_of(policy, policy.last_reason))
    sequence = getattr(policy, "_decision_sequence", None)
    visit = town_visit(policy)
    visit.previous_decision_stage = stage
    segments = visit.plan_segments
    if stage == INTERRUPT:
        if segments:
            segments[-1][2] = sequence
            segments[-1][4] += 1
        else:
            segments.append([INTERRUPT, sequence, sequence, 0, 1])
        return
    if not (is_walking(key, policy.last_reason)
            or is_game_wait(snapshot, policy.last_reason, policy)):
        visit.stage_decisions[stage] = visit.stage_decisions.get(stage, 0) + 1
    if segments and segments[-1][0] in {stage, INTERRUPT} and segments[-1][3] == 0:
        # The visit opened on interrupts: they belong to its first stage.
        segments[-1][0] = stage
    if segments and segments[-1][0] == stage:
        segments[-1][2] = sequence
        segments[-1][3] += 1
    else:
        segments.append([stage, sequence, sequence, 1, 0])
        del segments[:-SEGMENT_LIMIT]


def stage_deadline_stop(policy: Any, snapshot: Any, key: Any = None) -> str | None:
    """The named stop of a town decision whose stage spent its deadline.

    The decision about to be made belongs to the stage of its reason; when
    the visit already made that stage's deadline of decisions, this one is the
    stage's stop instead (STAGE_DEADLINE_STOP_PREFIX + stage).  An interrupt,
    the rewrite stage, a walk, the game's own wait (``is_game_wait``) and a dungeon board have no
    deadline.
    """
    if not (snapshot.in_town or snapshot.store is not None):
        return None
    if is_walking(key, policy.last_reason) or is_game_wait(snapshot, policy.last_reason, policy):
        return None
    from hengbot.town_hold import claim_family_of
    from hengbot.town_visit import town_visit
    stage = stage_of(claim_family_of(policy, policy.last_reason))
    deadline = STAGE_DEADLINES.get(stage)
    if deadline is None or town_visit(policy).stage_decisions.get(stage, 0) < deadline:
        return None
    return STAGE_DEADLINE_STOP_PREFIX + stage


def stage_room(policy: Any, stage: str) -> int | None:
    """The operations ``stage`` may still make in this visit before its deadline names the stop
    (``stage_deadline_stop``), None for a stage with no deadline."""
    from hengbot.town_visit import town_visit
    deadline = STAGE_DEADLINES.get(stage)
    if deadline is None:
        return None
    return deadline - town_visit(policy).stage_decisions.get(stage, 0)


def note_transition(policy: Any, name: str) -> None:
    """Declare that this decision's owner transition ``name`` replaces it."""
    from hengbot.town_visit import town_visit
    town_visit(policy).transition_declared = name


def note_seam(policy: Any, snapshot: Any, before: tuple, key: Any) -> None:
    """Record a town decision the progress step (``_town_procurement_decision``)
    replaced: its key or its reason changed across the step (stage 3-3a).

    A replacement an owner's transition declared (``note_transition``, stage
    3-3e) is that owner's stage transition (``plan_transitions``); any other is
    a seam rewrite (``plan_rewrites``), the late layer stage 3 retires.  The
    ``town-plan`` family counts only the decisions whose reason was renamed
    into its own family; a replacement that keeps the producer's reason and
    changes the key, or relabels under another family, is counted here.
    Nothing decides from it.
    """
    from hengbot.town_visit import town_visit
    visit = town_visit(policy)
    declared, visit.transition_declared = visit.transition_declared, None
    if not (snapshot.in_town or snapshot.store is not None):
        return
    if (key, policy.last_reason) == before:
        return
    sequence = getattr(policy, "_decision_sequence", None)
    if declared is not None:
        visit.plan_transitions.append([sequence, declared, before[1], policy.last_reason])
        del visit.plan_transitions[:-REWRITE_LIMIT]
        return
    visit.plan_rewrites.append([sequence, before[1], policy.last_reason])
    del visit.plan_rewrites[:-REWRITE_LIMIT]


def facts(policy: Any) -> dict:
    """The decision log's view: the current stage and the visit's flow."""
    from hengbot.town_visit import town_visit
    visit = town_visit(policy)
    segments = visit.plan_segments
    if not segments:
        return {}
    stage, since, _last, decisions, interrupts = segments[-1]
    return {
        "stage": stage,
        "since": since,
        "decisions": decisions,
        "interrupts": interrupts,
        "flow": [segment[0] for segment in segments[-12:]],
        "seam_rewrites": len(visit.plan_rewrites),
        "stage_transitions": len(visit.plan_transitions),
    }
