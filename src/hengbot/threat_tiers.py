"""Threat tiers, plan step 1 (docs/threat-tiers-design.md): observe only.

Owner 2026-11-07: 「敵の脅威度の判断をもう少し作り込む。『即死の危険がある』『物資を全て使っても
倒しきれない』『物資を使えば勝てる』『物資を使わなくても勝てる』この段階に分ける。」  The answers
(design section 0, 7 and 7.1) are implemented here as a pure classifier, ``assess``; its reader is
the decision-row telemetry (cli ``_capture_decision_facts``, next to ``threat_prediction``), which
runs inside the observer scope.  Plan step 4 acts on 3.1 alone (``instant_death``, the same code
``assess`` runs): ``instant_death_key`` is the quest plans' 即死 rung (answer 11).

What ``assess`` computes (the design's section numbers):

- 3.1 即死: the one-player-action operational (per-monster p95) projection of the engagement, with
  each monster at ``speed + 10*fast - 10*slow`` (a hasted monster after a SHRIEK counts its haste;
  ``threat_prediction`` alone reads the race speed), plus the observed unseen loss (the gating of
  ``_emergency_item``'s ``observed_loss_lethal``, x1 instead of x3), at least the current HP; also
  an awake unresisted paralyser in contact (``paralyzer_contact``) and the hallucination rule
  (``hidden_threat_lethal``), which the HP model cannot see.
- 3.2-3.4 T1/T2/T3: T3 when the free attacks clear the engagement before the projection over the
  turns to clear reaches the HP (today's ``_engagement_is_winnable`` criterion, no reserve); else
  T2 when a supply plan wins, the owner's order taken as prefixes (D7: Speed, good ammo,
  wand/staff charges, attack scrolls, resistance, healing; the shortest winning prefix), against
  the reserve max(10% max HP, the next-action p95); else T1 (not even every supply wins).
- 4.1-4.4 the four flags, per monster; the engagement's ``cannot_escape``.
- 3.4 the selection (answer 4): the active quest's target or the hunted guardian, a monster the
  player cannot escape (and cannot restore an escape from), the reward races (answer 5).

Fair play: the snapshot (visible and detected monsters, health-band HP estimate, the player's own
status, abilities and pack) plus the static race data (``policy._monrace_knowledge``, from
lib/edit/MonraceDefinitions.jsonc).  ``assess`` writes nothing; the one memory is the decided
side of the engagement (``decided``, owner 2026-11-08 「境に余裕を持たせる」).

The code is split by concern (maintainability review 2026-11-09, step 4); this module is the
façade that re-exports every name, so callers, tests and their ``patch.object(threat_tiers, ...)``
are unchanged.  Functions that call a name tests patch here (``tiered``, ``assess``, ``acts_here``,
``instant_death``, ...) stay in this module, so the patch still reaches them:

- ``threat_projection``: the results, the engagement, the attacks, ``Projection``, ``_plan``,
  ``_tier``.
- ``instant_death``: 3.1 即死 (``instant_death``; the plans' rung ``instant_death_key`` stays
  here: it calls ``instant_death``, which tests patch here).
- ``threat_escape``: the flags (4.1-4.4) and the escape means, ``blind_teleport_key``.
- ``supply_fight``: the selected supply fight's reasons and per-supply keys (the rung
  ``supply_fight_key`` and its gates stay here: they call ``tiered`` and ``acts_here``).
- ``threat_tier_memory``: the decided side's memory (``TierMemory``, ``held_tier``, owner
  2026-11-08); the hold ``decided`` and the worsening leave stay here (``leave_decided_here``).
- here: ``assess``, the selection (3.4) and acting on the tiers (steps 6-8).
"""

from __future__ import annotations

from hengbot import (
    destruction_means,
    destruction_use,
    disenchant_avoid,
    drop_hunt,
    hunt_target,
    left_cells,
    line_of_fire,
    retreat_veto_life,
    speed_dose,
    survival_preemption,  # noqa: F401 -- re-exported (tests patch threat_tiers.survival_preemption)
)
from dataclasses import replace

from hengbot.item_reservation import decision_memo
from hengbot.reasons import RELOCATING, ROWS as REASON_ROWS
# The façade (maintainability review 2026-11-09, step 4): every name of the split modules is
# re-exported here, so ``threat_tiers.X`` keeps working for callers, tests and their patches.
from hengbot.instant_death import (  # noqa: F401
    InstantDeath,
    NEXT_ACTION_P95,
    _instant_death,
    instant_death,
)
from hengbot.supply_fight import (  # noqa: F401
    SUPPLY_SPEED_REASON,
    SUPPLY_HEAL_REASON,
    SUPPLY_RESIST_REASON,
    SUPPLY_AMMO_REASON,
    SUPPLY_WAND_REASON,
    SUPPLY_STAFF_REASON,
    SUPPLY_SCROLL_REASON,
    HEAL_ORDER,
    _fight_target,
    supply_fight_stopped,
    ranged_plan,
    _aim,
    _spend,
    _heal_key,
    _resistance_key,
    _good_ammo_key,
    _charge_key,
    _scroll_key,
)
from hengbot.threat_escape import (  # noqa: F401
    SV_SCROLL_TELEPORT_LEVEL,
    STAFF_REASON_SUFFIX,
    STAT_DRAIN_BLOWS,
    ELEMENTS,
    irreversible_kinds,
    worsens_kinds,
    _stair_distance,
    escape_means,
    blind_teleport_key,
    ABSORBED,
    blind_teleport_means,
    blind_teleport_success,
    escape_restorable,
    need_not_fight,
    CANNOT_REACH,
    OUT_OF_REACH,
    UNREACHABLE,
    out_of_reach,
)
from hengbot.threat_projection import (  # noqa: F401
    T1,
    T2,
    T3,
    HEAL_AMOUNTS,
    SV_POTION_RESIST_HEAT,
    SPEED_BONUS,
    SPEED_DOSE_TURNS,
    RESERVE_HP_RATIO,
    SCROLL_BALL_RADIUS,
    PROJECTION_COST_BUDGET,
    AttackScroll,
    ATTACK_SCROLLS,
    MonsterAssessment,
    SupplyPlan,
    Assessment,
    adjusted_speed,
    _with_adjusted_speed,
    engagement,
    unseen_correction,
    _ranged_ready,
    _launcher_stacks,
    _race_flags,
    _missile_ready,
    _free_devices,
    _charge_supplies,
    free_damage,
    free_attack,
    _scroll_reads,
    scroll_damage_at,
    _self_damage,
    PLAN_ORDER,
    _attack_schedule,
    _hasted,
    _resistance_after,
    CostExceeded,
    Projection,
    plan_reserve,
    heal_credit,
    _heal_doses,
    _plan,
    _supplies_held,
    _path_memo,
    _tier,
)
from hengbot.threat_tier_memory import (  # noqa: F401
    TIER_MEMORY,
    TIER_ORDER,
    TIER_RANK,
    Decided,
    TierMemory,
    _tier_memory,
    observe,
    forget_floor_visit,
    engagement_reading,
    _past,
    held_tier,
    t3_entered,
    _as_held,
    worsens_left,
    decided_sides,
    MISSED_TURNS,
    observed_loss,
)

# monster-death.cpp:226-251 decide_drop_numbers; the owner's counts (OQ-8).
DROP_COUNTS = {"DROP_60": 0.6, "DROP_90": 0.9, "DROP_1D2": 1.5, "DROP_2D2": 3.0,
               "DROP_3D2": 4.5, "DROP_4D2": 6.0}
MANY_DROPS = 3.0
REWARD_EXP_SHARE = 0.10             # answer 5: 10% of the exp still needed
REWARD_EXP_KILL_FACTOR = 1.5        # OQ-11: 1.5 x level x mexp / (max_plv + 2)
SURFACE_EXP_DIVISOR = 5             # monster-damage.cpp:155


# ---------------------------------------------------------------- selection

def _quest_races(policy, snapshot) -> set:
    races = set()
    quest_id = policy._active_kill_quest_id(snapshot)
    quest = snapshot.quests.get(quest_id) if quest_id is not None else None
    if quest is not None and (race := policy._quest_target_race_id(quest)) is not None and race > 0:
        races.add(race)
    profile = policy.approved_quest_strategy(snapshot.floor_key[2])
    if profile is not None:
        races.update(int(race) for race in profile.engagement_plan.get(
            "immediate_priority_targets", ()))
    return races


def reward_reasons(policy, snapshot, monster) -> tuple:
    """Answer 5: DROP_GOOD / DROP_GREAT, exp >= 10% of the exp still needed, >= 3 drops."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is None or monster.can_multiply or "MULTIPLY" in knowledge.flags:
        return ()
    reasons = [flag.lower() for flag in ("DROP_GOOD", "DROP_GREAT") if flag in knowledge.flags]
    player = snapshot.player
    to_advance = player.exp_to_advance
    if to_advance is not None and to_advance > player.exp:
        max_level = player.max_level if player.max_level is not None else player.level
        gain = (REWARD_EXP_KILL_FACTOR * knowledge.level * knowledge.experience
                / (max_level + 2))
        if snapshot.dungeon_level <= 0:
            gain /= SURFACE_EXP_DIVISOR
        if gain >= REWARD_EXP_SHARE * (to_advance - player.exp):
            reasons.append("exp")
    if sum(DROP_COUNTS.get(flag, 0.0) for flag in knowledge.flags) >= MANY_DROPS:
        reasons.append("many-drops")
    return tuple(reasons)


# ---------------------------------------------------------------- assess

def instant_death_key(policy, snapshot, plan_escape=None) -> str | None:
    """A quest plan's 即死 rung (answer 11 「作戦が先・即死だけ例外」, OQ-2).

    Inside a plan (dungeon_ladder.FLOOR_PLANS) the plan's own order goes first; the one label
    that pre-empts it is 即死 (3.1): the next player action's p95 damage, each monster at its
    adjusted speed, plus the observed unseen loss, reaches the HP; or an awake unresisted
    paralyser in contact; or the hallucination rule.

    The answer (owner 2026-11-07 「即死の危険の時は、その作戦が決めている逃げ方（Q25 なら作戦の HP
    の線のテレポートなど）を先に使う。作戦に逃げ方が無ければ緊急の逃げ方。」): ``plan_escape``, the
    plan's own escape rung asked without its HP line, first; when the plan has none left, the
    escape ``_emergency_item`` runs when ``lethal`` holds (stairs, the blindness/confusion cure
    that owes the escape, the low-HP heal-first rule, *Destruction*, Teleportation, Recall, the
    walk to the stairs, the last stand).
    """
    hostiles = engagement(policy, snapshot)
    if not instant_death(policy, snapshot, hostiles).holds:
        return None
    if plan_escape is not None and (answer := plan_escape()) is not None:
        return answer
    return policy._emergency_item(snapshot, hostiles, instant_death=True)


def assess(policy, snapshot, hostiles=None, *, melee_slots=None, contact=False) -> Assessment:
    """Classify the engagement on ``snapshot`` (design 3 and 4); pure.

    ``melee_slots`` counts the melee slots elsewhere than at the player's cell, as
    ``threat_prediction`` does (the choke's origin, inventory 2.7).  ``contact``: every hostile
    judged as already beside the player (``threat_prediction(contact=True)``, as the detected-threat
    tiers judge a far monster "from contact")."""
    return _with_path_memo(policy, lambda: _assess(policy, snapshot, hostiles, melee_slots,
                                                   contact))


def tier_alone(policy, snapshot, hostiles, *, contact=False) -> str | None:
    """The tier (3.1-3.4) of ``hostiles`` on ``snapshot`` without 4.2 (the escape means): the
    tier is classified before the escape means and never reads them, so this is ``assess``'s
    ``tier``.  The guardian's landing tier (guardian_landing ``guardian_tier``) reads it: the
    escape means ask whether a Teleport Level goes down onto a guardian floor
    (deep_fall_guard ``guardian_floor_below``), which asks that guardian's tier again (n1-e
    life-022's RecursionError on the Dark cave 49F, 2026-12-20 23:03)."""
    return _with_path_memo(
        policy, lambda: _classified(policy, snapshot, hostiles, None, contact)[0].tier)


def _with_path_memo(policy, read):
    memoised = _path_memo(policy)
    if memoised is not None:
        policy._monster_path_distance = memoised
    try:
        return read()
    finally:
        if memoised is not None:
            del policy._monster_path_distance


def _classified(policy, snapshot, hostiles, melee_slots, contact):
    """(the Assessment with 3.1-3.4 read, the hostiles, their need-not-fight reasons, the quest
    races, the hunted race): ``_assess`` before 4.2."""
    if hostiles is None:
        hostiles = engagement(policy, snapshot)
    hostiles = [_with_adjusted_speed(monster) for monster in hostiles]
    player = snapshot.player
    result = Assessment()
    if not hostiles:
        return result, hostiles, {}, set(), None
    hp, max_hp = player.hp, max(1, player.max_hp)

    rows = {row_monster.index: row for row_monster, row in zip(
        hostiles, policy.threat_prediction(snapshot, hostiles, 3, melee_slots=melee_slots,
                                           contact=contact)["monsters"])}
    quest_races = _quest_races(policy, snapshot)
    hunted = hunt_target.target_race(policy, snapshot)
    reasons = {monster.index: need_not_fight(
        policy, snapshot, monster, rows.get(monster.index),
        protected=bool(monster.race_id in quest_races
                       or (hunted is not None and monster.race_id == hunted)))
        for monster in hostiles}
    # Owner 2026-11-14 「外す」 (4.3 ``out_of_reach``): 即死 and the tier are read without them.
    counted = [monster for monster in hostiles if reasons[monster.index] != OUT_OF_REACH]
    if counted:
        _classify(policy, snapshot, counted, rows, melee_slots, contact, result, hp, max_hp)
    return result, hostiles, reasons, quest_races, hunted


def _assess(policy, snapshot, hostiles, melee_slots=None, contact=False) -> Assessment:
    result, hostiles, reasons, quest_races, hunted = _classified(
        policy, snapshot, hostiles, melee_slots, contact)
    if not hostiles:
        return result

    # 4.2 逃げられるか
    result.escape_means = escape_means(policy, snapshot, hostiles)
    result.cannot_escape = not result.escape_means
    result.escape_restorable = result.cannot_escape and escape_restorable(policy, snapshot)

    # per monster: flags and the selection
    for monster in hostiles:
        entry = MonsterAssessment(index=monster.index, race_id=monster.race_id,
                                  name=monster.name, speed=monster.speed,
                                  free_damage=result.free_damage.get(monster.index, 0.0))
        entry.irreversible = irreversible_kinds(policy, snapshot, monster)
        entry.worsens_with_time = worsens_kinds(policy, monster)
        selected = []
        if monster.race_id in quest_races:
            selected.append("quest-target")
        if hunted is not None and monster.race_id == hunted:
            selected.append("hunted-guardian")
        if result.cannot_escape and not result.escape_restorable:
            selected.append("cannot-escape")
        entry.reward = reward_reasons(policy, snapshot, monster)
        if entry.reward:
            selected.append("reward")
        entry.selected = tuple(selected)
        entry.need_not_fight = reasons[monster.index]
        result.per_monster[monster.index] = entry
    return result


def _classify(policy, snapshot, hostiles, rows, melee_slots, contact, result, hp, max_hp) -> None:
    """3.1 即死 and 3.2-3.4 the tier of ``hostiles`` into ``result``."""
    # 3.1 即死
    death, one_turn = _instant_death(policy, snapshot, hostiles, melee_slots, contact)
    result.next_action_p95 = death.next_action_p95
    result.unseen_correction = death.unseen_correction
    result.instant_death = death.holds
    result.instant_death_reasons = death.reasons

    # 3.2-3.4 the tier
    # The budget read here, at call time: a patched threat_tiers.PROJECTION_COST_BUDGET applies.
    projection = Projection(policy, snapshot, hostiles, one_turn, melee_slots, contact,
                            budget=PROJECTION_COST_BUDGET)

    attacks = {monster.index: free_attack(policy, snapshot, monster, contact,
                                          row=rows.get(monster.index))
               for monster in hostiles}
    result.free_damage = {index: damage for index, (damage, _) in attacks.items()}
    result.free_self_damage = {index: cost for index, (_, cost) in attacks.items() if cost > 0}

    try:
        _tier(policy, snapshot, projection, result, hp, max_hp)
    except CostExceeded:
        result.tier, result.supply_plan, result.skipped = None, None, "cost"


# ---------------------------------------------------------------- acting on the tiers (steps 6-8)

def acts_here(policy, snapshot) -> bool:
    """Where the tiers act: a dungeon floor of the shared ladder.

    Not in town, a store, the arena or the wilderness (outside the design, as ``facts``), and not
    on a floor an approved quest strategy runs: inside a quest plan the plan's action goes first and
    only 即死 pre-empts it (answer 11, 2.5), so there every judgement keeps today's meaning (Q2's
    ``_q2_encounter_key`` reads ``_should_flee`` as today, inventory 2.7)."""
    return (snapshot.dungeon_level > 0 and not snapshot.in_town and snapshot.store is None
            and not snapshot.inside_arena
            and policy.approved_quest_strategy(snapshot.floor_key[2]) is None)


def tiered(policy, snapshot, hostiles, melee_slots=None, contact=False) -> Assessment:
    """``assess`` memoised for the decision (one assessment per hostile set and slot count),
    with the decided side held (``decided``) where the reading is the engagement's own."""
    key = (tuple(monster.index for monster in hostiles), melee_slots, contact)
    return decision_memo(policy, "threat_tiers.assess", snapshot, key,
                         lambda: _held_reading(policy, snapshot, hostiles, melee_slots, contact))


def _held_reading(policy, snapshot, hostiles, melee_slots, contact) -> Assessment:
    result = assess(policy, snapshot, hostiles, melee_slots=melee_slots, contact=contact)
    if melee_slots is None and not contact and engagement_reading(policy, snapshot, hostiles):
        return decided(policy, snapshot, hostiles, result)
    return result


def leave_decided_here(policy, snapshot) -> bool:
    """Where the tiers decide leaving: ``acts_here``, and not a floor that leaving fails the
    quest (a fixed quest, or a taken kill quest whose exit is locked,
    ``_floor_navigation_exit_locked``): there the quest's own rules decide (design 3.2 「On a
    quest floor where leaving fails the quest the plan decides」; the random quest's give-up)."""
    return acts_here(policy, snapshot) and not policy._floor_navigation_exit_locked(snapshot)


def destruction_only_here(policy, snapshot) -> bool:
    """A runtime RANDOM quest floor whose exit lock alone keeps the tiers from deciding leaving:
    there the sensed T1 rungs use *Destruction* on the T1s but the quest's target and never leave
    (no stairs, scroll, Recall or walk away; the random quest's own give-up rules decide that).

    Owner 2026-11-05 (``destruction_use``): 「ランダムクエストの階であってもターゲットでなければ
    *破壊*してよい」.  The target itself is no such T1: a QUESTOR is healed and teleported away by
    destroy_area (spells-floor.cpp:285-289).  n1-c life-205 (Angband 76F, RANDOM quest 42,
    2026-11-13): with Teleportation scrolls above the random-quest reserve the exit lock held, so
    ``leave_decided_here`` was false and the sensed T1 *Destruction* never asked."""
    return (acts_here(policy, snapshot) and not leave_decided_here(policy, snapshot)
            and policy._active_fixed_quest_id(snapshot) is None
            and policy._on_random_quest_floor(snapshot))


def leave_due(policy, snapshot, hostiles, melee_slots=None) -> bool | None:
    """Plan step 6 (answer 6, 3.2, 3.4): whether the tiers say leave this engagement.

    True: T1 (「物資を全て使っても倒しきれない」), or T2 with no selected target (answer 4: only the
    quest target, the hunted guardian, a monster the player cannot escape and the reward races
    are fought with supplies).  False: T2 with a selected target, which is not left.  None: the
    tiers do not decide here (T3, the tier past the cost cap, ``leave_decided_here`` false), and
    the caller keeps today's judgement."""
    if not hostiles or not leave_decided_here(policy, snapshot):
        return None
    if any(disenchant_avoid.exposes_gear(policy, snapshot, monster) for monster in hostiles):
        # OQ-3 「全部 11-05 のとおり」: an engagement with an unresisted disenchanter is the 11-05
        # rule's (it keeps away, and fights one striking from beside the player).
        return None
    result = tiered(policy, snapshot, hostiles, melee_slots)
    if cannot_reach_all(result, hostiles):
        # Design 4.3 「戦わなくてよい」: a monster that cannot reach the player does not hold
        # the floor.  n1-a life-518 (Yeek cave 1F, 2026-11-12 156220-156613): a grey mold
        # (NEVER_MOVE, no ranged attack) seven cells away read T1 against a bare hand, and
        # the flee rung, with no step farther and no scroll left, waited (flee:wait) until
        # the livelock stop.
        return False
    if result.tier == T1:
        return True
    # Owner 2026-11-09 「倒しきれない敵と同じに離れる」 (design 4.4): a summoner or shrieker left
    # as a T1 is (``_worsens_leave``, held by the decided side).
    # Owner 2026-11-09 「前からの2つを先に」: where the summoner cover step or the choke wait
    # answers, they do; the leave only where neither does.
    if (result.tier is not None and worsens_left(policy, snapshot, hostiles)
            and not policy._summoner_shelter_applies(snapshot, hostiles)):
        return True
    if result.tier == T2:
        return not result.selected
    return None


def cannot_reach_all(assessment, hostiles) -> bool:
    """Every hostile of the engagement reads 4.3 ``need_not_fight`` "cannot-reach" (or, never
    moving, "out-of-reach")."""
    return bool(hostiles) and all(
        (entry := assessment.per_monster.get(monster.index)) is not None
        and entry.need_not_fight in UNREACHABLE
        for monster in hostiles)


def walk_leaves(policy, snapshot, hostiles) -> bool:
    """Design 3.2's leave: 「walk while the monster is not faster and no ranged contact; else
    stairs / *Destruction* / Teleport / Recall in today's order」.  False when an awake hostile
    that can come to the player is faster (``speed + 10*fast - 10*slow`` against the player's
    speed) or one deals ranged damage before the player's next action."""
    speed = snapshot.player.speed
    awake = [monster for monster in hostiles if not monster.asleep]
    if any(adjusted_speed(monster) > speed and policy._monster_can_approach(snapshot, monster)
           for monster in awake):
        return False
    rows = policy.threat_prediction(
        snapshot, [_with_adjusted_speed(monster) for monster in awake], 1)["monsters"] if awake else []
    return not any(row.get("operational_ranged_prediction", 0) > 0 for row in rows)


SENSED_LEAVE_PREFIX = "sensed-t1:"
# The sensed leave's answers that leave the floor, and those that keep the player on it (the
# relocations): every RELOCATING row of this rule in the reason registry (reasons.py) but the two.
SENSED_LEAVES_FLOOR = frozenset(SENSED_LEAVE_PREFIX + name for name in ("stairs", "recall"))
SENSED_RELOCATIONS = frozenset(
    row.pattern for row in REASON_ROWS
    if row.kind == RELOCATING and row.pattern.startswith(SENSED_LEAVE_PREFIX)) - SENSED_LEAVES_FLOOR


def relocation_stayed(snapshot) -> bool:
    """This board is the landing of a relocation the sensed leave chose (``SENSED_RELOCATIONS``,
    the completed operation's owner), and the leave is asked again: the relocation left the player
    inside an awake T1's sensing radius, so it did not leave (owner 2026-11-08 「その敵の感知範囲内なら
    早急に離脱する」).  n1-b life-428 (迷宮 10F, 66x22, 2026-12-04): チーターマン『アリエス』 (vision
    20) in the middle of the floor; 14 Teleportation scrolls and 2 Phase Door scrolls were read
    one landing after another, each landing inside its radius again, and Word of Recall waited
    behind them until the unique stood beside the player."""
    return snapshot.completed_operation_owner in SENSED_RELOCATIONS


def sensing_distance(snapshot, monster) -> int:
    """The game's ``cdis`` (monster-update.cpp:193-204): max(dy, dx) + min(dy, dx) / 2, at least 1."""
    here, there = snapshot.player.position, monster.position
    dy, dx = abs(here.y - there.y), abs(here.x - there.x)
    return max(1, max(dy, dx) + min(dy, dx) // 2)


def inside_sensing(policy, snapshot, monster) -> bool:
    """The player stands inside the monster's sensing radius (``vision``, monrace.aaf): there it
    acts toward the player whatever the line of sight (monster-processor.cpp:708-710)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return knowledge is not None and sensing_distance(snapshot, monster) <= knowledge.vision


def cannot_win(assessment, hp: int) -> bool:
    """T1, or a tier the projection's cost cap left undecided (``skipped`` "cost") whose
    no-supply incoming damage is known to reach the HP: its lower bound is at least ``hp``
    (``free_incoming_bounds``), so T3 fails.  Owner 2026-11-08 (question 1 of the n1-c
    life-171 report, verbatim 「勝てないと分かれば離脱」): treated exactly as T1.  皇帝
    『レイザーク』 on 城65階 read None with bounds (1345, 19270) against HP 993.

    The free fight computed exactly (``free_incoming``, no bounds) that reaches the HP is the same
    fact: T3 failed and only the supply plan was past the cap.  Until 2026-11-29 only the bounds
    were read, so such a monster was no T1: せっかくだから『コンバット越前』 (L85, +60, ROCKET
    min(hp/4, 800)) sensed by telepathy at 16 cells read free incoming 1431 against HP 757 from
    contact, the supply plan past the cap, and the sensed-T1 *Destruction* and its approach did not
    ask (n1-b life-423, Angband 90F, 8970685); the ladder explored, and the rockets came a board
    after it came into view."""
    if assessment.tier == T1:
        return True
    if assessment.tier is not None or assessment.skipped != "cost":
        return False
    bounds = assessment.free_incoming_bounds
    if bounds is not None:
        return bounds[0] >= hp
    return assessment.free_incoming is not None and assessment.free_incoming >= hp


def alone_t1(policy, snapshot, monster, *, raw: bool = False, contact: bool = False) -> bool:
    """``monster`` on its own cannot be won against (``cannot_win``: T1, or the cost-capped
    reading whose damage lower bound reaches the HP, owner 2026-11-08 「勝てないと分かれば離脱」).

    The one reader of "is this one monster T1 alone"; its two axes are named: ``raw`` reads
    ``assess`` (no decided side held, sent_away_t1's 11-16 reading) instead of ``tiered``;
    ``contact`` judges it as already beside the player (a far or sensed monster, as the sensed
    T1 rules read one)."""
    reading = (assess(policy, snapshot, [monster], contact=contact) if raw
               else tiered(policy, snapshot, [monster], contact=contact))
    return cannot_win(reading, snapshot.player.hp)


def alone_t3(policy, snapshot, monster) -> bool:
    """``monster`` on its own, read raw (``assess``, no decided side held), is T3: the free
    attacks beat it.  The reader for "held at the leave only by the engagement's decided
    side" (me_powers ``_unbeatable_in_range``, n1-b life-454 2026-12-13: the summoned Mummy
    beside the Rotten beholder)."""
    return assess(policy, snapshot, [monster]).tier == T3


def sensed_t1_leave_key(policy, snapshot) -> str | None:
    """Owner 2026-11-08 (question 「感知で、起きている強い敵（倒しきれない段階の敵）が見えている時に
    休みますか？」, answer 「その敵の感知範囲内なら早急に離脱する」): an awake hostile, in view or
    detected, that is T1 on its own, with the player inside its sensing radius: leave now by step
    6's leave, never rest there.  The order is design 3.2's for a faster monster or one reaching at
    range: stairs underfoot, *Destruction*, a relocation scroll, Word of Recall; a walk only while
    no awake hostile is faster and none reaches at range.  On the landing of this leave's own
    relocation (``relocation_stayed``) Word of Recall goes before the next relocation (supervisor
    2026-12-05, n1-b life-428).  Outside the radius nothing changes.
    Where the tiers do not decide leaving (``leave_decided_here``: quest plans keep their order,
    only 即死 pre-empts it; a floor that leaving fails the quest; town) it does not apply, but
    for a random quest floor whose exit lock holds, where the approach and the use of
    *Destruction* answer and nothing leaves (``destruction_only_here``)."""
    destruction_only = destruction_only_here(policy, snapshot)
    if not destruction_only and not leave_decided_here(policy, snapshot):
        return None
    hostiles, strong = _sensed_strong(policy, snapshot)
    if not strong:
        # A T1 the approach walked toward and lost from detection is still gone to (n1-b
        # life-377, the remembered approach below).
        return remembered_approach_key(policy, snapshot)
    # The approach and the use take every sensed T1, awake or asleep, wherever it is (owner
    # 2026-11-17 「両方の条件を外して直して」); the leave below, by the stairs, a scroll, Recall or
    # a walk, stays the 2026-11-08 rule's (「感知で起きている倒しきれない敵が見えている時に休むか」→
    # 「その敵の感知範囲内なら早急に離脱する」): the awake T1s with the player inside their sensing
    # radius (``_sensed_strong`` ``leave``).
    # The floor given up for its quest target (``given_up_stairs``): the up staircase underfoot
    # first, before any walk off it toward a T1 (n1-b life-415).
    if (stairs := given_up_stairs(policy, snapshot)) is not None:
        note_line_of_fire(policy, snapshot, strong)
        policy.last_reason = SENSED_LEAVE_PREFIX + "stairs"
        return stairs
    # Owner 2026-11-10 (the n1-b life-367 report's P2, verbatim 「積極的に*破壊*で消しにいく」):
    # a T1 known only by detection is gone to and destroyed, not left (``approach_key``).
    if approach_owns(policy, snapshot, strong):
        # No known way toward the sensed ones: the remembered approach's targets lost from
        # detection still have their way (n1-b life-413, Angband 80F, 2026-11-22 04:07:09: at
        # (22,47) カオス・ワイアーム was sensed with no known cell in reach, the explore stepped
        # '6' to (22,48), out of the telepathy's range, where the remembered approach stepped
        # '4' back toward its targets, until the livelock's Recall).  None: no known way at all
        # yet (the circle just destroyed, say); the rungs below map and explore, and the next
        # board asks again.
        key = approach_key(policy, snapshot, strong)
        return key if key is not None else remembered_approach_key(policy, snapshot)
    if destruction_only:
        # The random quest floor (``destruction_only_here``): the use alone, never a leave.
        return destruction_use.key(policy, snapshot, leaving=strong)
    _, leaving = _sensed_strong(policy, snapshot, leave=True)
    if not leaving:
        # A sleeping T1, or one whose sensing radius the player stands outside: no leave (the
        # 11-08 rule), but the use in reach (sensed_t1_destruction_key asks it first), else the
        # remembered approach as with none sensed.  No blow waits on it: the remembered floor
        # items are kept out of its circle first (destruction_loot, owner 2026-11-17).
        answer = destruction_use.loot_then_use(policy, snapshot, strong)
        return answer.key if answer.key is not None else remembered_approach_key(policy, snapshot)
    strong = leaving
    # Supervisor 2026-12-15 (hunted_fetch): a hunted item still fetchable holds the leave while
    # every T1 it leaves stays put and has no line to the route, and nothing else is in reach.
    from hengbot import hunted_fetch  # import cycle
    held = hunted_fetch.key(policy, snapshot, hostiles, leaving=tuple(strong),
                            reason=hunted_fetch.SENSED_REASON)
    if held is not None:
        return held
    # Owner 2026-11-13 「射線にT1が入っていない=感知しただけはカウントしない」 (2026-11-14 for every
    # escape, line_of_fire): the leave below is counted as an escape (escape_count, the
    # two-escape return) only when a T1 it leaves is in the line of fire; policy_observation
    # reads this on the next board.
    note_line_of_fire(policy, snapshot, strong)
    stairs = policy._escape_by_stairs(snapshot)
    if stairs is not None:
        policy.last_reason = SENSED_LEAVE_PREFIX + "stairs"
        return stairs
    # Owner 2026-11-09 B 「射線が通っていないなど即死ではない場合は破壊による排除を優先する」: the
    # strong monster need not be awake in view for *Destruction* (destruction_use.key leaving).
    # Supervisor 2026-11-28: off the 即死 board the hunt piles in its circle are fetched first,
    # and one no way reaches holds it for the answers below that erase nothing (the scrolls,
    # Recall, the walk; destruction_loot ``holds``).
    # fit-dropper-spared-1222: the 11-08 leave's use is not held for a good dropper (dropper_spare):
    # the T1 is awake and the player inside its sensing radius.
    used = destruction_use.loot_then_use(policy, snapshot, strong, loot=False, spare=False).key
    if used is not None:
        return used
    # Word of Recall: the scroll, the rod, else the caster's spell (policy._recall_in_hand); none
    # while recalling, blind or confused.
    recall = None
    if not snapshot.player.recalling and not (snapshot.player.blind or snapshot.player.confused):
        recall = policy._recall_in_hand(snapshot)
        if recall is not None and not policy._can_read_scrolls(snapshot):
            recall = None
    # The relocation read on the board before landed inside the radius again (relocation_stayed):
    # Word of Recall leaves the floor before another relocation is read; the relocations below
    # keep the player away while it counts down (supervisor 2026-12-05, n1-b life-428).
    if recall is not None and relocation_stayed(snapshot):
        policy.last_reason = SENSED_LEAVE_PREFIX + "recall"
        return policy._read_key(snapshot, recall)
    # Blind: the teleport no scroll can give (blind_teleport_key), in the scroll's place.
    if (blind := blind_teleport_key(policy, snapshot, SENSED_LEAVE_PREFIX + "teleport")) is not None:
        return blind
    scroll = policy._escape_scroll(snapshot)
    if scroll is not None:
        policy.last_reason = SENSED_LEAVE_PREFIX + (
            "teleport" if scroll.is_teleport_scroll else "phase")
        return policy._read_key(snapshot, scroll)
    if recall is not None:
        policy.last_reason = SENSED_LEAVE_PREFIX + "recall"
        return policy._read_key(snapshot, recall)
    if walk_leaves(policy, snapshot, hostiles):
        with left_cells.walking_as(policy, SENSED_LEAVE_PREFIX + "walk"):
            step = policy._flee_step(snapshot, hostiles)
        if step is not None:
            policy.last_reason = SENSED_LEAVE_PREFIX + "walk"
            # The cell left, until the T1s are gone (left_cells).
            left_cells.leave(policy, snapshot, (snapshot.player.position,),
                             owner=policy.last_reason, threats=strong, step=step)
            return policy._step_toward(snapshot, step)
    return None


def note_line_of_fire(policy, snapshot, strong) -> None:
    """Whether a T1 the sensed leave leaves has a line of fire to the player on this board
    (line_of_fire, the escape count's one owner of it)."""
    line_of_fire.note(policy, snapshot, strong)


def _sensed_strong(policy, snapshot, *, leave: bool = False) -> tuple[list, list]:
    """(the engagement, its hostiles that are T1 alone, or else the strong ones among them that
    are T1 together), awake or asleep, wherever they are: the *Destruction* and its approach
    (owner 2026-11-17 「両方の条件を外して直して」: 11-04, 11-09 B, 11-10 and 11-14 never asked them
    awake or the player inside their sensing radius).  With ``leave``: only the awake ones with
    the player inside their sensing radius, the 2026-11-08 leave's own words (「感知で起きている
    倒しきれない敵」→「その敵の感知範囲内なら早急に離脱する」).

    Owner 2026-11-13 (the n1-b life-391 question, answer 「まとめて判定する」): sensed
    strong monsters are judged together as well; when no one of them is T1 alone but together
    they cannot be beaten, they are the sensed T1 (the leave of 2026-11-08, the approach to
    *Destruction* of 2026-11-10, the strong monster met on the way of 2026-11-12).  The members
    are the candidates that are strong alone from contact (``STRONG_ON_THE_WAY``, T2: beaten
    only with supplies; a monster the free fight beats, T3, is no 強敵), and only two or more of
    them make a group.  life-391 (Angband 80F): 竜の『ファフナー』 and 黄金竜『スマウグ』, each T2
    alone, together T1 (two resisted fire breaths, 311 + 226, against HP 533), killed the player.
    Owner 2026-11-22 「倒して利益のない場合は破壊する」: else the members T2 or T3 alone that killing
    yields nothing for, T1 together (``_unprofitable_group``).  Owner 2026-11-22 「群れの数に関わらず
    破壊対象とする。1度で消しきれないなら帰還を読む。」: on 50F+ the ranged breeders shown are added
    whatever their number (not to the ``leave`` set), and the races one *Destruction* did not clear
    are left out (destruction_use ``comeback_races``: the Recall is read instead).

    The *Destruction* thrift (supervisor 2026-12-13, destruction_means ``thrift_holds``): while
    the character's staff uses are not above the depth table's count for the floor, the two group
    rules (11-13 and 11-22) name no one; the lone T1s and the 50F+ ranged breeders stay.

    On a random quest floor whose exit lock holds (``destruction_only_here``) the quest's target
    is none of them: *Destruction* cannot remove it, and its own T1 verdict gives the floor up
    (hunt_target ``quest_target_unbeatable``), which releases the lock."""
    hostiles = engagement(policy, snapshot)
    candidates = hostiles
    if not leave:
        # The engagement leaves the sleeping detected ones out (design 3, the 即死 set); the use
        # and its approach take them as well (owner 2026-11-17).
        shown = {monster.index for monster in hostiles}
        candidates = [*hostiles, *(
            monster for monster in policy._strategic_subset(snapshot, snapshot.detected_monsters)
            if monster.asleep and monster.index not in shown)]
    spared = (destruction_use.quest_target_race(policy, snapshot)
              if destruction_only_here(policy, snapshot) else None)
    # Owner 2026-11-22 「1度で消しきれないなら帰還を読む」: the ranged breeders one *Destruction*
    # did not clear are no sensed T1 (destruction_use.breeder_comeback_recall_key reads Recall).
    comeback = destruction_use.comeback_races(policy, snapshot)
    sensing = [monster for monster in candidates
               if (not leave or (not monster.asleep and inside_sensing(policy, snapshot, monster)))
               and (spared is None or monster.race_id != spared)
               and monster.race_id not in comeback]
    hp = snapshot.player.hp
    # 「倒しきれない段階の敵」: T1 on its own, judged from contact (a detected monster far off
    # would otherwise read T3 only because it has not come yet).
    readings = [(monster, tiered(policy, snapshot, [monster], contact=True)) for monster in sensing]
    strong = [monster for monster, reading in readings if cannot_win(reading, hp)]
    # The *Destruction* thrift (destruction_means ``thrift_holds``, supervisor 2026-12-13, n1-a
    # life-546): with no spare staff use the two group rules below ask nothing; such a group is
    # answered by the ordinary combat rules, as a group these rules do not name.
    grouped = not strong and not destruction_means.thrift_holds(policy, snapshot)
    if grouped:
        group = [monster for monster, reading in readings if reading.tier in STRONG_ON_THE_WAY]
        if len(group) > 1 and cannot_win(tiered(policy, snapshot, group, contact=True), hp):
            strong = group
    if grouped and not strong:
        strong = _unprofitable_group(policy, snapshot, readings, hp)
    if not leave:
        # Owner 2026-11-22 「群れの数に関わらず破壊対象とする」: on 50F+ every ranged breeder shown
        # (destruction_use.ranged_breeders) is a target, whatever the group's size and tier.
        listed = {(monster.index, monster.race_id) for monster in strong}
        strong = [*strong, *(
            monster for monster in destruction_use.ranged_breeders(policy, snapshot)
            if (monster.index, monster.race_id) not in listed and monster.race_id not in comeback
            and (spared is None or monster.race_id != spared))]
    return hostiles, strong


# The tiers of a member of an unprofitable group (``_unprofitable_group``): beaten only with
# supplies (T2) or without them (T3), alone from contact.
UNPROFITABLE_GROUP_TIERS = (T2, T3)


def kill_profit(policy, snapshot, monster) -> tuple:
    """What killing ``monster`` yields, read from its race's drops alone (MonraceDefinitions):
    the drop half of answer 5's reward races (``reward_reasons``: DROP_GOOD / DROP_GREAT, or at
    least ``MANY_DROPS`` expected drops a kill, DROP_60 0.6 ... DROP_4D2 6.0).  The exp half is
    left out: it is read against the exp still needed for the next level, so the same race is a
    profit one board before a level-up and none after (owner question pending)."""
    return tuple(reason for reason in reward_reasons(policy, snapshot, monster) if reason != "exp")


def _unprofitable_group(policy, snapshot, readings, hp) -> list:
    """The sensed members that killing yields nothing for (``kill_profit`` empty), each T2 or T3
    alone from contact, when two or more of them together cannot be beaten (``cannot_win``,
    judged from contact); else [].

    Owner 2026-11-22 (the question 「11-13 の決まり『1体ずつは T2 以下でも、まとめて T1 の感知した
    群れは感知した T1 と同じに扱う』の『T2 以下』に T3 も含めるか」, verbatim answer 「倒して利益の
    ない場合は破壊する」): such a group is the sensed T1 (the approach to *Destruction* and its use,
    as ``_sensed_strong``'s 11-13 group); a member worth killing is left out of it and fought by
    the rules as before.  n1-c life-219 (Angband 80F, 2026-11-22): a hound pack (エア・ハウンド,
    エナジー・ハウンド, 重力ハウンド, ...; no drops) at 04:32:05 and nine モアイ (DROP_90, 0.9 a kill)
    at 05:08:20, each T3 alone and T1 together, were no *Destruction* target and the esp-threat
    rest left the floor by Recall.  Breeders are not members: the breeder rules (owner
    2026-11-08 「範囲で撃つ」) keep them."""
    group = [monster for monster, reading in readings
             if reading.tier in UNPROFITABLE_GROUP_TIERS and not monster.can_multiply
             and not kill_profit(policy, snapshot, monster)]
    if len(group) > 1 and cannot_win(tiered(policy, snapshot, group, contact=True), hp):
        return group
    return []


def _upstairs_underfoot(policy, snapshot) -> bool:
    """``_escape_by_stairs`` would take the stair (without its descent deferral)."""
    here = snapshot.grid_at(snapshot.player.position)
    return (here is not None and policy._is_upstairs_target(snapshot, here)
            and not policy._quest_floor_exit_locked(snapshot))


def given_up_stairs(policy, snapshot) -> str | None:
    """The up staircase underfoot (``_escape_by_stairs``) on a floor given up for its quest target
    (destruction_use ``target_given_up``: the Recall away from it decided), else None.  Asked by
    the sensed T1 rungs before the approach to *Destruction* steps off it.

    Owner 2026-11-13 (the n1-c life-205 question, 「T1 の標的と分かったら追わずに帰還を読み、
    クエストは失敗にする。標的が近づく前に離れる。」).  n1-b life-415 (Angband 76F, RANDOM quest
    42, 2026-11-22 17:08): arrived on the up staircase (24,102), the approach stepped off it
    toward a sleeping T1 for *Destruction* (decision 8019) while the quest list already named the
    T1 target 『タラスク』; the Recall read four decisions later was awaited 13 turns until its
    breaths killed the player."""
    if not destruction_use.target_given_up(policy, snapshot) or not _upstairs_underfoot(policy, snapshot):
        return None
    return policy._escape_by_stairs(snapshot)


def sensed_t1_destruction_key(policy, snapshot) -> str | None:
    """The sensed T1 leave's *Destruction* alone, asked in the emergency layer directly above
    the Magic-Eater's THREAT powers (dungeon_ladder); else None and the leave stays where it
    stands (``sensed_t1_leave_key``, the combat layer: its stairs, approach walk and scrolls).

    n1-b life-377 (Magic-Eater Lv46, Angband 80F, 2026-11-12 13:46): beside 世紀末覇者『ラオウ』
    (T1, known by telepathy) the sensed leave's *Destruction* (absorbed, usable) was due on
    boards 7965-7974, but the dug pocket (anaguma, the floor-avoidance layer) dug, stepped and
    held there, and on 7973 the THREAT occasion (me_powers ``unbeatable-in-range``) sent a
    summoned ボダック away instead; a plasma bolt then stunned the player (no *Destruction*
    while not clear-headed) and 混沌の王族 killed it.  Owner 2026-11-09 B
    「射線が通っていないなど即死ではない場合は破壊による排除を優先する」 and 2026-11-10
    「積極的に*破壊*で消しにいく」: where the leave would use *Destruction* now, no rung below
    the emergency consumables answers first.  The same order as the leave: an approach that
    owns the T1s uses it on them (``approach_key``); otherwise an up staircase underfoot is the
    leave's first answer, and this declines for it.  On a random quest floor whose exit lock
    holds (``destruction_only_here``) it asks as well, for the T1s but the target."""
    if not leave_decided_here(policy, snapshot) and not destruction_only_here(policy, snapshot):
        return None
    _, strong = _sensed_strong(policy, snapshot)
    if not strong:
        return None
    if destruction_use.target_given_up(policy, snapshot) and _upstairs_underfoot(policy, snapshot):
        # The floor given up for its quest target: the leave's up staircase first
        # (``given_up_stairs``), before an approach's use as well.
        return None
    approaching = approach_owns(policy, snapshot, strong)
    if approaching:
        targets = _approach_targets(policy, snapshot, strong)
        leaving = destruction_leaving(policy, snapshot, targets)
    elif _upstairs_underfoot(policy, snapshot):
        return None
    else:
        targets = leaving = strong
    # ``usable`` first: a failed or untaken use's fallback is the leave's own ask to consume
    # (destruction_use ``_falls_back``: its next answer, the scroll), not this one's.
    if not destruction_use.usable(policy, snapshot, leaving=leaving):
        return None
    # The approach's use and the one on a T1 the 11-08 rule does not leave (asleep, or the player
    # outside its sensing radius) wait for no blow: the remembered floor items are kept out of
    # its circle first (destruction_loot, owner 2026-11-17 「価値の高い品は先に拾ってから撃つ」).
    closing = () if approaching else tuple(_sensed_strong(policy, snapshot, leave=True)[1])
    answer = destruction_use.loot_then_use(policy, snapshot, leaving, loot=not closing,
                                           closing=closing)
    if approaching:
        _remember_answer(policy, snapshot, answer, targets)
    return answer.key


APPROACH_REASON = SENSED_LEAVE_PREFIX + "approach-destruction"
# The tiers of a 強敵 met on the way (``on_the_way``): T1, or T2 (beaten only with supplies).
STRONG_ON_THE_WAY = (T1, T2)


def strong_from_contact(policy, snapshot, monster, *, thrifty: bool) -> bool:
    """``monster`` on its own, judged from contact, cannot be won against, or (not under the
    *Destruction* thrift) is beaten only with supplies (``STRONG_ON_THE_WAY``): the one reading of
    a 強敵 a use is made for though it is not the T1 gone to (``on_the_way``,
    ``closing_summoner_destruction_key``), of the finale's strong non-targets
    (angband_finale_battle ``shunned``) and of 「他の強敵」 (``lone_good_drop_t2``)."""
    reading = tiered(policy, snapshot, [monster], contact=True)
    return cannot_win(reading, snapshot.player.hp) or (
        not thrifty and reading.tier in STRONG_ON_THE_WAY)


def closing_summoner_destruction_key(policy, snapshot, summoners) -> str | None:
    """*Destruction* on ``summoners`` (the awake sensed ones that would end the rest the caller
    wants, policy_combat ``_esp_threat_rest_key``) that are T1 or T2 alone from contact, while the
    use reaches one of them (destruction_use ``usable``: 13, or 18 through Powerful Activation);
    else None and the ESP tier answers.  Asked by the rest slot only: a T2 is no sensed T1
    (``_sensed_strong``), is not walked to and leaves no floor.

    Coordinator 2026-12-26 on the owner's 2026-11-09 「*破壊*>テレポートアウェイ>戦闘」 and
    2026-12-12 (the powered use on a dangerous enemy a little far).  n1-e life-028 (Angband 79F,
    3300608-3300652): 時空ワイアーム (T2 from contact, no line of fire) closed from 15 cells to 3
    beside eleven rests, the absorbed *Destruction* at 93%; its dragons killed the player.
    The gates and the entry are the sensed T1's (``sensed_t1_destruction_key``); the monsters a
    use spares and the thrift are ``on_the_way``'s."""
    if not summoners or not (leave_decided_here(policy, snapshot)
                             or destruction_only_here(policy, snapshot)):
        return None
    thrifty = destruction_means.thrift_holds(policy, snapshot)
    leaving = [monster for monster in summoners
               if not destruction_use.spares(policy, snapshot, monster)
               and strong_from_contact(policy, snapshot, monster, thrifty=thrifty)]
    if not leaving or not destruction_use.usable(policy, snapshot, leaving=leaving):
        return None
    return destruction_use.loot_then_use(policy, snapshot, leaving).key


def on_the_way(policy, snapshot, targets) -> list:
    """The strong monsters the approach meets on its way: awake or asleep (owner 2026-11-17), not
    one of ``targets``, within *Destruction*'s sure radius, and T1 or T2 on their own from contact
    (or ``cannot_win``).

    Owner 2026-11-12 (the n1-b life-377 question, verbatim): 「近づく過程で強敵に接触するので
    あれば、先にそちらを*破壊*で排除するべき。より近い敵をなぜ放置したか確認。」  On life-377's
    80F the approach toward 世紀末覇者『ラオウ』 used *Destruction* only for the T1s it walked to;
    混沌の王族 (T2 alone: supplies win, a reward race) closed from 17 to
    5 cells beside the dug pocket and was in no rung's *Destruction* set.  Now such a monster in
    the sure radius is destroyed first, with every target the same circle covers.  Spared as
    destruction_use spares them (``spares``: the active quest's target, and the floor's guardian
    unless it is T1 alone, owner 2026-11-17 Q3)."""
    walked_to = {(monster.index, monster.race_id) for monster in targets}
    # The *Destruction* thrift (destruction_means ``thrift_holds``, supervisor 2026-12-13): with
    # no spare staff use only a monster that cannot be won against alone is met on the way.
    thrifty = destruction_means.thrift_holds(policy, snapshot)
    met = []
    for monster in engagement(policy, snapshot):
        if ((monster.index, monster.race_id) in walked_to
                or not destruction_use.in_sure_radius(snapshot, monster)
                or destruction_use.spares(policy, snapshot, monster)):
            continue
        if strong_from_contact(policy, snapshot, monster, thrifty=thrifty):
            met.append(monster)
    return met


def destruction_leaving(policy, snapshot, targets) -> list:
    """The hostiles the approach's *Destruction* leaves (destruction_use ``key``'s ``leaving``):
    with a strong monster met on the way (``on_the_way``), it and the targets inside the sure
    radius (``_threat_in_reach`` asks whether any of them is in it); else the targets."""
    met = on_the_way(policy, snapshot, targets)
    if not met:
        return list(targets)
    return [monster for monster in targets if destruction_use.in_sure_radius(snapshot, monster)] + met


def _seen_and_projectable(policy, snapshot, monster) -> bool:
    """Seen, not only detected, and on a line it can project along to the player
    (line_of_fire ``projectable``), awake or asleep: a monster the telepathy shows behind rock
    is known only by detection.  return_yield.awake_visible_hostile_projectable reads the same
    line for an awake visible hostile, detection included (the "in view" readings are listed
    in line_of_fire)."""
    return (monster.perception != "detected"
            and line_of_fire.projectable(policy, snapshot, monster.position, snapshot.player.position))


def _approach_targets(policy, snapshot, strong) -> list:
    """The T1s ``approach_key`` goes to, else [] (its docstring's conditions)."""
    if any(_seen_and_projectable(policy, snapshot, monster) for monster in strong):
        return []
    if not destruction_use.approach_gates(policy, snapshot):
        return []
    # The quest's target is never gone to (destruction_use ``walk_spared_race``): spared before
    # the Recall away from it is decided, and after it 「近づかず」 (owner 2026-11-22, n1-b life-415).
    walk_spared = destruction_use.walk_spared_race(policy, snapshot)
    return [monster for monster in strong if not destruction_use.spares(policy, snapshot, monster)
            and monster.race_id != walk_spared]


def approach_subject(policy, snapshot, targets):
    """The monster the approach walks to: the one whose place the use asks (destruction_use
    ``reach_subject`` of the hostiles the use would leave, ``destruction_leaving``), else None.

    One reading for the walk, its ownership and the use.  n1-c life-216 (Angband 80F,
    2026-11-17 08:46-08:47, loop-detected): of two T1s, an awake ファナティック・ウォーモンガー
    (race 1227) 13-14 cells off and a sleeping 1188 20 off (the more dangerous from contact),
    the walk went to the nearer cell within 13 of either -- 1227's -- where the use, asking
    about 1188, declined; ``approach_owns`` (any target in reach) then gave the board up and the
    remembered approach stepped toward 1188, the next board's walk back toward 1227's radius:
    (36,79)-(37,78)-(36,77)-(37,78) until the loop detector."""
    leaving = destruction_leaving(policy, snapshot, targets)
    if not leaving:
        return None
    target = destruction_use.walk_spared_race(policy, snapshot)
    # n1-b life-413 (Angband 80F, 2026-11-22 04:03:42, pingpong-escalate then the livelock's
    # Recall): at (21,69) two T1s were sensed, 理想の戦士『ベネディクト』 (the most dangerous from
    # contact) and アイス・ワイアーム; no known cell had Benedict within the sure radius, so the
    # walk had no step, the explore stepped '9' to (20,70), where Benedict was out of the
    # telepathy's range and the approach walked to the wyrm, '1' back to (21,69).  The use fires
    # when any one of the leaving hostiles is in the sure radius (destruction_use
    # ``_threat_in_reach``, owner 2026-11-17 Q1 「脅威のどれか1体が半径13以内なら使う」): a subject
    # with no known way is passed over for the next most dangerous one with a way, the same
    # reading on every board.
    #
    # n1-b life-424 (Angband 81F, 2026-12-01 08:13, loop-detected): the subject was chosen afresh on
    # every board from the monsters the telepathy showed there: at (24,117) 眠りの主『ヒュプノス』
    # (asleep, 19 off) was sensed and no way led to it, and the walk went '9' toward the
    # remembered <コーン>の渇血悪魔; at (23,118) Hypnos was out of the telepathy, the demons were the
    # subject, no way led to them, and the remembered approach stepped '1' back, 36 times.  The
    # approach now commits to one subject for the floor visit (deep_t1_verdict
    # ``approach_commit``: its key and the cell it was last walked to from), looked up by identity
    # among the shown and the remembered T1s, until the floor no longer knows it.  When its walk
    # has no step another subject may be taken, but never one whose walk steps back to the cell the
    # committed walk came from (the turn back the 81F loop was made of); with none the approach has
    # no step and the verdict leaves.
    from hengbot import deep_t1_verdict  # import cycle

    here = snapshot.player.position
    committed = deep_t1_verdict.approach_commit(policy, snapshot)
    back = None
    if committed is not None:
        key, origin = committed
        current = None if key is None else _known_subject(policy, snapshot, key, leaving)
        if current is not None and _walkable(policy, snapshot, current):
            deep_t1_verdict.set_approach_commit(policy, snapshot, (key, here))
            return current
        # Lost its step (or none was left): the cell it came from stays barred until another
        # subject is walked to (``(None, origin)``).
        back = origin if current is not None or key is None else None
        deep_t1_verdict.set_approach_commit(policy, snapshot, None if back is None else (None, back))
    candidates, first = list(leaving), None
    while (subject := destruction_use.reach_subject(policy, snapshot, candidates, target)) is not None:
        if _walkable(policy, snapshot, subject) and (
                back is None or destruction_use.walk_step(policy, snapshot, subject) != back):
            deep_t1_verdict.set_approach_commit(policy, snapshot, ((subject.index, subject.race_id), here))
            return subject
        first = first or subject
        candidates = [monster for monster in candidates
                      if (monster.index, monster.race_id) != (subject.index, subject.race_id)]
    return first


def _known_subject(policy, snapshot, key, leaving):
    """The committed subject ``key`` as known now: among ``leaving`` (this board's), else the
    approach's remembered targets, else the floor's deep T1 memory at its last cell; None when
    the floor no longer knows it (destroyed, forgotten)."""
    from hengbot import t1_spell_range  # import cycle

    for monster in leaving:
        if (monster.index, monster.race_id) == key:
            return monster
    memory = getattr(policy, APPROACH_MEMORY, None)
    if memory is not None and memory[0] == snapshot.floor_key:
        for monster in memory[2]:
            if (monster.index, monster.race_id) == key:
                return monster
    # The 50F+ rule set's view of the memory (t1_spell_range ``deep_entries``): below 50F it is
    # read only for the recall wait and the rest (supervisor 2026-12-20).
    entry = t1_spell_range.deep_entries(policy, snapshot).get(key)
    return None if entry is None else entry[0]


def _walkable(policy, snapshot, subject) -> bool:
    """The approach has a place for the use on ``subject``: this cell is one (destruction_use
    ``approach_cell``: the powered circle's too where the powered use is available) or a known
    way leads to one (``walk_step``)."""
    return (destruction_use.approach_cell(snapshot, subject, destruction_use.spared_positions(policy, snapshot),
                                          powered=destruction_use.powered_available(policy, snapshot))
            or destruction_use.walk_step(policy, snapshot, subject) is not None)


def _in_reach(snapshot, subject) -> bool:
    return subject is not None and destruction_use.in_sure_radius(snapshot, subject)


def approach_owns(policy, snapshot, strong) -> bool:
    """The sensed T1 leave gives way to ``approach_key``: every T1 is known only by detection,
    the means are held, and the monster the use asks about (``approach_subject``) is not
    already in reach of a use the gates refuse, unless the use is refused only for this cell's
    place and the walk goes on to a cell where it is not (destruction_use ``walk_step``, the
    same reading as the walk's).

    n1-b life-411 (城65階, 2026-11-18 21:29, loop-detected): at (10,73) the ストーム・ワイアーム
    was 13 off, in reach, and the use refused (the guardian 皇帝『レイザーク』, kept, within the
    worst radius): the leave walked to (9,74), 14 off, where the approach owned the board again
    and walked back.  The walk's own reading now decides both boards."""
    targets = _approach_targets(policy, snapshot, strong)
    if not targets:
        return False
    subject = approach_subject(policy, snapshot, targets)
    return (not _in_reach(snapshot, subject)
            or destruction_use.usable(policy, snapshot,
                                      leaving=destruction_leaving(policy, snapshot, targets))
            or destruction_use.walk_step(policy, snapshot, subject) is not None)


def _verdict_leaves(policy, snapshot) -> bool:
    """The one 50F+ verdict leaves the floor (deep_t1_verdict ``LEAVE``, committed for the floor
    visit): no approach walks against it (n1-b life-424 66F 7611637-7611809: the approach to
    プラネター shown asleep and the leave's stuck walk alternated on two cells)."""
    from hengbot import deep_t1_verdict  # import cycle

    found = deep_t1_verdict.verdict(policy, snapshot)
    return found is not None and found.kind == deep_t1_verdict.LEAVE


def approach_pending(policy, snapshot) -> bool:
    """A sensed T1 the approach owns (``approach_owns``) where the tiers decide leaving: the
    floor is not left for it by a rung below the combat layer's (policy_combat
    ``_esp_threat_rest_key``).  Owner 2026-11-10 「積極的に*破壊*で消しにいく」: without a known
    way yet, the rungs below map and explore toward it (``sensed_t1_leave_key``)."""
    if not leave_decided_here(policy, snapshot):
        return False
    _, strong = _sensed_strong(policy, snapshot)
    return bool(strong) and approach_owns(policy, snapshot, strong)


def approach_key(policy, snapshot, strong) -> str | None:
    """While ``approach_owns``: the use of *Destruction* once a T1 is within its sure radius,
    else a step toward the nearest; else None (no known way yet: the rungs below map and
    explore, and the leave does not read).

    Owner 2026-11-10 (the n1-b life-367 report's P2, verbatim 「積極的に*破壊*で消しにいく」;
    the question named ハヤブサ (Ki-43, vision 100) and 大鷲王『ソロンドール』, whose sensing radius
    covers the floor: 29 leaves on 46F+ boards whose engagement was T3, each a Teleportation
    counted toward the two-escape return).

    Game (C:/hengband/src): spell-kind/spells-floor.cpp destroy_area deletes every monster
    in the circle but a QUESTOR (healed and teleported away), uniques too, and does nothing
    on a fixed quest floor or the surface; the radius is 13 + randint0(5) (staff,
    cmd-usestaff.cpp:282; scroll, scroll-read-executor.cpp:342), 18 + randint0(5) for the
    Powerful Activation (the absorbed power only).  The walk aims at the sure radius
    (destruction_use.GUARANTEED_RADIUS, 13); before any step the use itself is asked, and with a
    target beyond 13 but within 18 and nothing spared within 22 it is the powered one
    (destruction_use ``_powered_scene``, owner 2026-12-12), so no step is taken toward it.

    The means are destruction_use's (owner 2026-11-04 「杖と取り込んだ力だけ」, at 80%+ with a
    charge, ``holds_means``); the use is destruction_use's ``key`` with the T1s as the
    ``leaving`` hostiles, its gates unchanged.  Not here: a T1 seen with a line projectable
    to the player (``_seen_and_projectable``: the in-view rules answer it, as before), a floor
    *Destruction* does not touch, a confused player (blind, hallucinating or stunned it still
    goes, destruction_use ``_clear_headed``; the gates are destruction_use ``approach_gates``),
    the floor's own guardian unless it is T1 alone (destruction_use ``spares``: the 11-04 words
    do not cover it; owner 2026-11-17 Q3 「守護者が T1 なら守護者ごと消してよい」),
    the active quest's target.  The step is a walk, never an escape
    (reasons.WALK)."""
    targets = _approach_targets(policy, snapshot, strong)
    if not targets:
        return None
    # The remembered floor items out of the circle first (destruction_loot, owner 2026-11-17).
    answer = destruction_use.loot_then_use(policy, snapshot,
                                           destruction_leaving(policy, snapshot, targets))
    _remember_answer(policy, snapshot, answer, targets)
    if answer.key is not None:
        return answer.key
    # The walk goes to the monster the use asks about (``approach_subject``), not to the
    # nearest target: within reach of another the use still declines.  Never against the one
    # verdict's leave (the use above still answers: a leave is a walk, not a refusal to use).
    if _verdict_leaves(policy, snapshot):
        return None
    step = destruction_use.walk_step(policy, snapshot, approach_subject(policy, snapshot, targets))
    if step is None:
        return None
    # A begun loot walk is walked to its end before the approach steps (loot_walk
    # ``approach_yield_key``, owner 2026-11-18 Q3 「命の危険が無ければ取り終える」; n1-c life-217).
    setattr(policy, APPROACH_MEMORY, (snapshot.floor_key, snapshot.turn, tuple(targets)))
    if (held := _loot_walk_first(policy, snapshot)) is not None:
        return held
    policy.last_reason = APPROACH_REASON
    return policy._step_toward(snapshot, step)


# n1-b life-377 (Angband 80F, 2026-11-12 11:24, loop-detected): the ヴェノム・ワーム detected by
# telepathy 18 cells off was approached by the walk toward its sure radius, whose first step
# west put it 19 off, out of the telepathy's range; on that board no T1 was sensed, seek-loot
# stepped back east, the wyrm showed again and the approach stepped west: 20 alternations.
# Owner 2026-11-10 「積極的に*破壊*で消しにいく」: once the walk starts it goes on toward the
# targets' last detected cells while they are not shown (a target shown again is judged as
# shown), for as long as a hostile unseen is still where it was seen (monster_memory's window,
# owner 2026-11-02 「1,000ゲームターン」), until the player stands within the sure radius of
# every remembered cell (where it is known not to be), or the floor changes.  The gates of the
# approach (the means, a clear head, a floor *Destruction* touches) still apply; the use needs
# the target shown again (destruction_use's own gates).
APPROACH_MEMORY = "_sensed_approach_memory"


def _remember_answer(policy, snapshot, answer, targets, *, turn=None) -> None:
    """The use, or destruction_loot's place walk or fetch, answered for the approach (``answer``
    from destruction_use ``loot_then_use``): it is the approach's own, so it is remembered as the
    approach's walk is (``APPROACH_MEMORY``), and on the next board ``remembered_approach_key``
    asks again though the T1 reading is lost there; it holds until the use lands on a target
    (``forget_destroyed``) or the plan ends by destruction_loot's own bounds.

    The use ends the approach when it lands, not when its key is sent: n1-c life-259 (Angband 46F,
    2026-12-31 17:38, loop-detected) failed the powered cast (4440229, 81% a cast) with the
    approach already forgotten, and the rest's step-out walked away from the cell it was cast on.

    n1-c life-221 (Angband 80F, 2026-11-23 11:42, livelock:recall-escape): at (11,96) the sensed
    group read T1, the approach owned it, and destruction_loot stepped '6' toward its clean place
    (11,98); at (11,97) four of the group were past the telepathy's range, the group read T1 no
    more, no approach was remembered (only the walk and the use were), and explore stepped '4'
    straight back.  n1-b life-416 (Angband 95F, 2026-11-23 15:13): the same with the fetch toward
    the pile at (13,66), '3' from (10,63) and explore's '7' back, until the livelock's Recall."""
    if answer.key is None:
        return
    setattr(policy, APPROACH_MEMORY, (snapshot.floor_key, snapshot.turn if turn is None else turn,
                                      tuple(targets)))


def forget_approach(policy) -> None:
    setattr(policy, APPROACH_MEMORY, None)


def approach_committed(policy, snapshot) -> bool:
    """An approach to a *Destruction* is under way on this floor visit (``APPROACH_MEMORY``,
    within its window and gates, the reading ``remembered_approach_key`` starts with); no state
    is changed."""
    from hengbot.monster_memory import UNSEEN_GAME_TURNS

    memory = getattr(policy, APPROACH_MEMORY, None)
    return (memory is not None and memory[0] == snapshot.floor_key
            and snapshot.turn - memory[1] <= UNSEEN_GAME_TURNS
            and destruction_use.approach_gates(policy, snapshot))


def approach_unseen(policy, snapshot) -> tuple[int, frozenset]:
    """(the turn the approach last saw a target, the races of its targets not shown on this board
    that the use reaches from this cell at their last cell: destruction_use ``approach_cell``);
    the races empty with no approach under way.  me_powers ``_approach_target_unseen`` reads it.

    Supervisor 2026-12-31 (one answer for one T1 on one board: the approach goes on to its cast,
    and the step-out of a rest, remembered_t1_wait, answers only once the approach has ended).
    n1-c life-259 (Zombie Magic-Eater, no telepathy, Angband 46F, 2026-12-31 17:38,
    loop-detected): the rest's Detect Evil showed 手のドルジ (race 748, NEVER_MOVE) at (14,9), the
    approach walked to (23,23), 17 off, inside the powered circle's 18, and was dropped there with
    nothing shown; the rest there became the step out of the same monsters' spell range, whose
    end cell's Detect Evil started the approach again."""
    memory = getattr(policy, APPROACH_MEMORY, None)
    if memory is None or memory[0] != snapshot.floor_key:
        return 0, frozenset()
    shown = {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    spared = destruction_use.spared_positions(policy, snapshot)
    powered = destruction_use.powered_available(policy, snapshot)
    return memory[1], frozenset(
        monster.race_id for monster in memory[2] if monster.index not in shown
        and destruction_use.approach_cell(snapshot, monster, spared, powered=powered))


def approach_has_step(policy, snapshot) -> bool:
    """The committed approach (``approach_committed``) has a step on this board: a known way to a
    use cell for its committed subject (deep_t1_verdict ``approach_commit``, looked up as
    ``_known_subject`` does), else for the subject the use asks about among its targets (shown,
    else at their last cell).  No approach state is changed: deep_t1_verdict ``_committed`` asks
    it before it holds a committed ``CARRY_ON`` against the leave.

    n1-b life-424 (Angband 90F, 2026-12-01 13:40:04, loop-detected): at (26,136) the T1 (race
    1191) was shown asleep (``CARRY_ON``) and the approach stepped '1' to (27,135); there it was
    not shown, its sleep could no longer be assumed, the raw verdict was ``LEAVE``
    (leave-no-safe-approach: the zone refused every step), and the committed ``CARRY_ON`` was held
    (approach-held) although ``remembered_approach_key`` had no step: the rungs below stepped back
    ('9' explore / stuck:deep-walk), 40 decisions until the loop detector."""
    from hengbot import deep_t1_verdict  # import cycle

    if not approach_committed(policy, snapshot):
        return False
    shown = {(monster.index, monster.race_id): monster
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    current = [shown.get((monster.index, monster.race_id), monster)
               for monster in getattr(policy, APPROACH_MEMORY)[2]]
    leaving = destruction_leaving(policy, snapshot, current)
    if not leaving:
        return False
    committed = deep_t1_verdict.approach_commit(policy, snapshot)
    subject = (_known_subject(policy, snapshot, committed[0], leaving)
               if committed is not None and committed[0] is not None else None)
    if subject is None:
        subject = destruction_use.reach_subject(
            policy, snapshot, leaving, destruction_use.walk_spared_race(policy, snapshot))
    return destruction_use.walk_step(policy, snapshot, subject) is not None


def _loot_walk_first(policy, snapshot) -> str | None:
    """The begun loot walk's answer in place of the approach's step (loot_walk
    ``approach_yield_key``), asked only where the approach has a step: a board it leaves to the
    rungs below is not counted in destruction_loot's bound.  The approach's memory is noted
    first, as for its own step: it goes on once the loot walk ends.  Not on 50F+ where the one
    verdict puts the approach before any loot (deep_t1_verdict ``loot_first``, 2026-12-01)."""
    from hengbot import deep_t1_verdict, loot_walk  # import cycle

    if not deep_t1_verdict.loot_first(policy, snapshot):
        return None
    return loot_walk.approach_yield_key(policy, snapshot)


def remembered_approach_key(policy, snapshot) -> str | None:
    """The remembered approach (n1-b life-377, above): *Destruction* once a target shown again
    is within reach of its use, else the next step toward the targets not yet within the sure
    radius (a shown one at its cell, a lost one at its last detected cell); else None, and the
    memory is dropped."""
    from hengbot.monster_memory import UNSEEN_GAME_TURNS

    memory = getattr(policy, APPROACH_MEMORY, None)
    if memory is None:
        return None
    floor, turn, targets = memory
    if (floor != snapshot.floor_key or snapshot.turn - turn > UNSEEN_GAME_TURNS
            or not destruction_use.approach_gates(policy, snapshot)):
        forget_approach(policy)
        return None
    shown = {(monster.index, monster.race_id): monster
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    current = tuple(shown.get((monster.index, monster.race_id), monster) for monster in targets)
    seen = [monster for monster in current if (monster.index, monster.race_id) in shown]
    # A sleeper the telepathy does not show (EMPTY_MIND, WEIRD_MIND: hunt_target
    # ``telepathy_unsensed``) is not gone for being off the board: it is held at the cell the
    # detection showed it on, asleep, and the use asks it there (destruction_use
    # ``unsensed_sleeper``).  n1-c life-224 (Angband 95F, 2026-11-28): the absorbed detection
    # showed 巨大戦艦『グレート・シング』 (race 1345, EMPTY_MIND) asleep at (35,60) on turn 9050716,
    # the approach walked to (48,60), 13 off, and on 9050725 dropped it (no use: nothing shown,
    # no step: in reach); 201 game turns later the same monster, unseen, killed the player.
    held = [monster for monster in current
            if (monster.index, monster.race_id) not in shown
            and destruction_use.unsensed_sleeper(policy, snapshot, monster)]
    leaving = destruction_leaving(policy, snapshot, seen + held)
    # The targets lost from detection still ask destruction_loot (n1-b life-411, its module
    # docstring): the walk below is the same approach, so a begun fetch is walked to its end
    # first (owner 2026-11-17; 2026-11-18 Q3 holds it without them as well).
    lost = [monster for monster in current if (monster.index, monster.race_id) not in shown
            and monster not in held]
    answer = destruction_use.loot_then_use(policy, snapshot, leaving, loot=bool(leaving or lost),
                                           use=bool(leaving))
    _remember_answer(policy, snapshot, answer, current, turn=snapshot.turn if seen else turn)
    if answer.key is not None:
        return answer.key
    # The same walk as ``approach_key``'s: to the monster the use asks about, at its last cell;
    # within its reach (the use declined) the memory is dropped and the rungs below answer.
    # Never against the one verdict's leave (``approach_key``).
    if _verdict_leaves(policy, snapshot):
        return None
    step = destruction_use.walk_step(policy, snapshot, approach_subject(policy, snapshot, list(current)))
    if step is None:
        # On the use's cell with its target not shown: the detection that shows it again, for the
        # use on the next board (``approach_unseen``).  With none to make, or the target not where
        # it was, the approach ends.
        from hengbot import me_powers  # import cycle
        detected = destruction_use.detect_then_retry(
            policy, snapshot,
            lambda: me_powers.power_key(policy, snapshot, me_powers.APPROACH_UNSEEN))
        if detected is not None:
            return detected
        forget_approach(policy)
        return None
    setattr(policy, APPROACH_MEMORY, (floor, snapshot.turn if seen else turn, current))
    if (held := _loot_walk_first(policy, snapshot)) is not None:
        return held
    policy.last_reason = APPROACH_REASON
    return policy._step_toward(snapshot, step)


# ---------------------------------------------------------------- the decided side (step 6)
# The hold itself (owner 2026-11-08 「境に余裕を持たせる」; the memory and its design note are in
# threat_tier_memory).  ``decided`` and ``_worsens_leave`` stay here: the worsening leave
# reads ``leave_decided_here`` (``acts_here``, which tests patch here).

def decided(policy, snapshot, hostiles, raw: Assessment) -> Assessment:
    """The engagement's reading with its decided side held (「境に余裕を持たせる」); the memory
    is updated for its monsters."""
    if raw.tier is None:
        return raw  # past the cost cap: no reading to decide, or to hold against
    memory = _tier_memory(policy, snapshot)
    keys = [(monster.index, monster.race_id) for monster in hostiles]
    entries = [memory.decided.get(key) for key in keys]
    known = [entry for entry in entries if entry is not None]
    # A withheld T2 (``fear_cover.withheld``) is a hard override too: its margin is the winning
    # plan's, which the band would read as T2 (owner 2026-11-11 「T2 にしない」).
    # So is an Amberite's T1 while its kill's conditions are unmet (amberite_curse.t1_amberites,
    # owner 2026-11-17 and 2026-11-18).
    overridden = (raw.instant_death or bool(raw.t2_withheld) or bool(raw.amberite_t1)
                  or supply_fight_stopped(snapshot, hostiles))
    # The projection missed (owner 2026-11-12): the reading of the observed damage is taken
    # as read, as 即死 is (``_projection_missed``).
    if (missed := _projection_missed(policy, snapshot, hostiles, raw)) is not None:
        raw, overridden = missed, True
    tier = raw.tier
    if not known and not overridden and raw.tier == T3 and not t3_entered(raw):
        tier = T2  # 「T3 に入るのは見積りの余裕が予備以上ある時だけ」 (held_tier)
    if known and not overridden:
        here = set(keys)
        mates = set().union(*(entry.group for entry in known))
        tier = held_tier(
            next(tier for tier in TIER_ORDER if any(entry.tier == tier for entry in known)), raw,
            worse_as_read=len(known) < len(keys) or any(
                entry is not None and adjusted_speed(monster) > entry.speed
                for monster, entry in zip(hostiles, entries)),
            mates_in_view=all(key in here for key in mates if key in memory.decided))
    engagement_leave = tier == T1 or (tier == T2 and not raw.selected)
    worsening = _worsens_leave(policy, snapshot, hostiles, raw, entries)
    group, fought = frozenset(keys), []
    for monster, key, entry in zip(hostiles, keys, entries):
        leave = engagement_leave or key in worsening
        if entry is not None and entry.leave and not leave:
            fought.append(key)
        if entry is not None and entry.tier == tier and not overridden:
            entry.leave = leave  # the tier holds; the selection is read as it is
            entry.worsens = key in worsening
            continue
        memory.decided[key] = Decided(
            tier, leave, raw.free_margin, raw.supply_margin, raw.reserve,
            adjusted_speed(monster), group, retreat_veto_life.Threat(monster.name, snapshot.turn),
            key in worsening)
    if fought:
        retreat_veto_life.release(policy, snapshot, fought)
    return raw if tier == raw.tier else _as_held(raw, tier)


def _projection_missed(policy, snapshot, hostiles, raw):
    """The reading re-read from the observed damage when the HP lost over the last
    MISSED_TURNS boards is above the projection over as many turns, else None.

    Owner 2026-11-12 (n1-a life-514, 49F: 風の女王『アリエル』 read T3 at a 3-turn p95 of 192
    while the boards lost 274 in one turn and the warrior meleed on; 「物資の使用は生存判定に任せる。
    HPが減ったなら使うべきは回復テレポート破壊だったのではないのか？」): the projection that missed is
    not trusted.  At the observed damage per turn the free attacks clear the engagement before
    the HP runs out (T3 as read, still checked against its own margin), or the reading is T1,
    which the leave answers (``leave_due``).  ``projection_missed`` records (observed, projected)."""
    if raw.tier not in (T2, T3):
        return None
    if (missed := loss_beyond_projection(policy, snapshot, hostiles,
                                         observed_loss(policy, snapshot))) is None:
        return None
    observed, projected = missed
    per_turn = observed / MISSED_TURNS
    hp = snapshot.player.hp
    if raw.tier == T3 and raw.free_turns is not None and raw.free_turns * per_turn < hp:
        return None
    return replace(raw, tier=T1, raw_tier=raw.tier, supply_plan=None,
                   projection_missed=(observed, projected))


def loss_beyond_projection(policy, snapshot, hostiles, observed) -> tuple | None:
    """(observed, projected) when the HP loss ``observed`` is above the operational projection of
    ``hostiles`` over MISSED_TURNS turns (the threat prediction's own 3-turn window), else None:
    the one comparison of "did the projection miss what the boards show" (owner 2026-11-12).
    Read by the tiers' re-reading (``_projection_missed``, the loss of the last MISSED_TURNS
    boards) and by the emergency ladder's observed-loss test (``visible_loss_missed``)."""
    if not observed:
        return None
    projected = policy.threat_prediction(snapshot, hostiles, MISSED_TURNS)["operational_total"]
    return None if observed <= projected else (observed, projected)


def visible_loss_missed(policy, snapshot, hostiles) -> bool:
    """Whether the board's observed loss is one the projection of the hostiles in view did not
    explain: the loss of the last MISSED_TURNS boards (or, with fewer boards known, the last
    loss alone), whichever is larger, beyond ``loss_beyond_projection``.

    The emergency ladder's ``observed_loss_lethal`` (2026-10-03, 「One observed move that would
    kill us in three repeats」) is the fair-play correction for damage the projection cannot
    see; a loss inside the projection is already in the 3-turn test (``predicted >= hp``) and the
    即死 test.  n1-b life-426 (Angband 44F, 2026-12-02 07:48:07, HP 290/403): one mana bolt of
    113 from a ダークエルフ・ワーロック in view (BO_MANA 50+1d80, mspell-damage-calculator.cpp:288-291)
    read 113x3 >= 290 as lethal although the projection over 3 turns was 136 (T3, next-action p95
    104); the random Teleportation landed beside unknown dragons (デイドラ・ブラック・ドラゴン's acid,
    ドラコリスク's nether) and the character died on that turn."""
    observed = max(observed_loss(policy, snapshot) or 0, int(getattr(policy, "_last_damage_amount", 0)))
    return loss_beyond_projection(policy, snapshot, hostiles, observed) is not None


# A selection that makes the kill required (4.4 step 4: 「倒す必要があれば物資を使って早く倒す」);
# the reward selection does not (a T1 is left whatever it would drop).
KILL_REQUIRED = frozenset({"quest-target", "hunted-guardian", "cannot-escape"})


def _worsens_leave(policy, snapshot, hostiles, raw, entries) -> set:
    """Owner 2026-11-09 (Q1 of the n1-a life-500 report, verbatim 「倒しきれない敵と同じに離れる」:
    「脅威度の「離れる」と同じに扱い、一度離れると決めたら境に余裕を持って保つ。」), design 4.4
    「逃げて良いなら逃げる」: outside quests, an awake summoner or shrieker that is not killed
    被害無く (worsens_kill.harmless, OQ-1 option A) and whose kill is not required is left as a T1
    is.  Once left it stays left for the floor visit while it is remembered (the decided side;
    a reading that turns 被害無く does not bring it back).  Breeders keep their owner rules.
    The (index, race) keys left so."""
    player = snapshot.player
    if (snapshot.floor_key[2] != 0 or not leave_decided_here(policy, snapshot)
            # Below the low-HP line the 11-06 escape answers (OQ-10).
            or player.hp < policy._low_hp_walk_threshold(player.max_hp)):
        return set()
    from hengbot import worsens_kill

    # Owner 2026-11-23 (``kill_before_leave``): the lone T2 good-drop unique and the prepared
    # Amberite are killed, not left; a hold of an earlier board does not keep them left either.
    # So are the hunt targets (drop_hunt, supervisor 2026-11-28).
    kept = kill_before_leave(policy, snapshot, hostiles, raw)

    # The more specific owner rules keep their monsters (4.4 step 1): a paralyser is left by
    # the 09-18 / 11-09 E rules, a summoner that never approaches (NEVER_MOVE, or its choke wait
    # expired) by the immobile-summoner rules (owner 2026-10-27 「動かない召喚の敵は近づかずに避ける」).
    paralysers = {monster.index for monster in policy._paralyzing_monsters(snapshot, hostiles)}
    left = set()
    for monster, entry in zip(hostiles, entries):
        key = (monster.index, monster.race_id)
        if monster.index in kept:
            continue
        if entry is not None and getattr(entry, "worsens", False):
            left.add(key)  # held: 「一度離れると決めたら境に余裕を持って保つ」
            continue
        row = raw.per_monster.get(monster.index)
        if (monster.asleep or row is None or monster.index in paralysers
                or policy._summoner_never_approaches(snapshot, monster)
                or not set(row.worsens_with_time) - {"multiply"}
                or set(row.selected) & KILL_REQUIRED):
            continue
        if not worsens_kill.harmless(policy, snapshot, monster):
            left.add(key)
    return left


# ---------------------------------------------------------------- the kill before the leave

def good_drop_unique(policy, monster) -> bool:
    """A UNIQUE race whose drops are good (DROP_GOOD or DROP_GREAT, MonraceDefinitions.jsonc;
    monster-death.cpp:217-224 makes every drop of the kill good / great).  *Destruction* deletes
    it with no death processing (spells-floor.cpp destroy_area ``delete_monster``), so no drop."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return (knowledge is not None and "UNIQUE" in knowledge.flags
            and bool({"DROP_GOOD", "DROP_GREAT"} & knowledge.flags))


def lone_good_drop_t2(policy, snapshot, hostiles, raw: Assessment | None = None):
    """The good-drop unique fought with supplies before *Destruction*, else None.

    Owner 2026-11-23 (the question 「良い品を落とすユニーク（DROP_GOOD か DROP_GREAT を持つもの）が
    1体だけで脅威度が T2（物資を使えば勝てる）の時、*破壊* より先に、物資を使って倒しますか？」, the
    chosen answer, verbatim): 「T2 なら物資を使って倒す — 単独で T2 の良い品を落とすユニークは、加速・
    耐性の薬などの物資を使って倒す。即死の見込みや他の強敵がいれば今までどおり *破壊*。T1 なら今まで
    どおり。」  n1-b life-416 (Angband 80-95F): such uniques were killed 32 times and erased by
    *Destruction* 619 times; ドリードロード『ツエラクス』 (T2, a summoner: the 11-09 worsening leave)
    was erased at decision 957 (turn 4261811) beside one 半魔のオーク.

    The one good-drop unique of the engagement ``hostiles``, T2 on its own from contact (as
    ``on_the_way`` reads a 強敵), with no other monster of the engagement T1 or T2 on its own (「他の
    強敵」), on an engagement the supplies win (T2, or T3) and no 即死 (``raw.instant_death``), where
    the tiers decide leaving.  An Amberite keeps its own rule (amberite_curse: T1 until its kill's
    conditions hold, then ``kill_before_leave``)."""
    if not hostiles or not leave_decided_here(policy, snapshot):
        return None
    goods = [monster for monster in hostiles if good_drop_unique(policy, monster)]
    if len(goods) != 1:
        return None
    target = goods[0]
    from hengbot import amberite_curse  # import cycle

    if amberite_curse.is_amberite(policy, target):
        return None
    if raw is None:
        raw = tiered(policy, snapshot, hostiles)
    if raw.tier not in (T2, T3) or raw.instant_death:
        return None
    if tiered(policy, snapshot, [target], contact=True).tier != T2:
        return None
    for other in hostiles:
        if other.index != target.index and strong_from_contact(policy, snapshot, other, thrifty=False):
            return None
    return target


def kill_before_leave(policy, snapshot, hostiles, raw: Assessment | None = None) -> frozenset:
    """The indices of ``hostiles`` whose kill goes before the 11-09 worsening leave
    (``_worsens_leave``, which otherwise reads them left as a T1 is: the escapes and their
    *Destruction*), else an empty set.  On a 即死 board (``raw.instant_death``) none: the escape
    answers as before; below the low-HP line ``_worsens_leave`` leaves the 11-06 escape to answer
    and the Amberite's kill is refused (amberite_curse ``HP_LOW``).

    - Owner 2026-11-23 Decision 1: the lone T2 good-drop unique (``lone_good_drop_t2``).
    - Owner 2026-11-23 Decision 2 (the question 「アンバーの王族を倒す条件がそろい、加速と耐性の薬まで
      済ませた後に、「召喚で時間とともに悪くなる敵からは離れる」決まりが働いた時」, the chosen answer,
      verbatim): 「倒すことを先にする — 倒す準備（加速と耐性の薬）が済んだ王族には、離れる決まりより
      倒すことを先にする。即死の見込みや HP の線を割った時は今までどおり逃げる。」  The Amberite whose
      kill's conditions hold, hasted and covered by Resistance (amberite_curse ``prepared``).  n1-b
      life-416 (Angband 95F, turns 4077036-4077044): after the absorbed Speed and a Potion of
      Resistance against 陰謀家『ケイン』, the worsening leave held him left and the emergency
      ladder's *Destruction* erased him.
    - Supervisor 2026-11-28 (drop_hunt): a hunt target (a good dropper whose drop can be the Ring
      of Speed while the speed row is unmet, killed within drop_hunt.KILL_ACTIONS_MAX actions with
      the reserve kept), unique or not; this narrows the 2026-11-09 leave for them."""
    if not hostiles or not leave_decided_here(policy, snapshot):
        return frozenset()
    if raw is None:
        raw = tiered(policy, snapshot, hostiles)
    if raw.instant_death:
        return frozenset()
    from hengbot import amberite_curse  # import cycle

    kept = {monster.index for monster in hostiles if amberite_curse.prepared(policy, snapshot, monster)}
    if (target := lone_good_drop_t2(policy, snapshot, hostiles, raw)) is not None:
        kept.add(target.index)
    return frozenset(kept | drop_hunt.targets(policy, snapshot, hostiles))


def tier_of(policy, snapshot, hostiles) -> str | None:
    """The engagement's tier where the tiers act, else None."""
    if not hostiles or not acts_here(policy, snapshot):
        return None
    return tiered(policy, snapshot, hostiles).tier


def free_win(policy, snapshot, hostiles) -> bool:
    """Whether the free attacks win the engagement where the tiers act (``tier_of`` T3, its
    decided side held): the reading deep_t1_verdict ``walk_on`` gives the pack's choke owners."""
    return tier_of(policy, snapshot, hostiles) == T3


# ---------------------------------------------------------------- the supply fight (step 7)

def supply_fight_applies(policy, snapshot) -> bool:
    """Where the selected supply fight replaces today's supplied unique fight (step 7): the
    tiers' floors (``acts_here``); elsewhere the unique fight stays as it is."""
    return acts_here(policy, snapshot)


def committed_supply_fight_viable(policy, snapshot, hostiles) -> bool:
    """Plan step 7 (3.4, OQ-2, D4): a committed selected fight is not left while the projection
    with the remaining supplies still wins (T2, or T3: it wins with none), its target is still
    selected and in reach of the plan, and none of today's stop conditions holds.  Only the
    1-turn 即死 aborts it otherwise (``_emergency_item``'s ``lethal``)."""
    race = policy._unique_combat_committed_race_id
    if race is None:
        return False
    targets = [monster for monster in hostiles if monster.race_id == race]
    if len(targets) != 1 or supply_fight_stopped(snapshot, hostiles, targets[0]):
        return False
    target = targets[0]
    result = tiered(policy, snapshot, hostiles)
    if result.tier not in (T2, T3) or target.index not in result.selected:
        return False
    return target.distance <= 1 or ranged_plan(policy, snapshot, result, target)


def supply_fight_key(policy, snapshot, hostiles) -> str | None:
    """Plan step 7: spend the supplies of a selected T2 fight (answer 4, 3.4, D7).

    The engagement is T2 and holds a selected target (the active quest's target, the hunted
    guardian (D3), a monster the player cannot escape, a reward race; being UNIQUE alone is not
    one, OQ-4).  The cheapest winning plan (the shortest prefix of the owner's order 「加速を
    先に」 against the reserve max(10% max HP, the next-action p95), ``assess``) is spent: Speed
    first; Healing when today's supplied-fight rule says the dose is due; the planned
    resistance while its opposition is not on; then the attack supplies in the owner's order,
    good ammo, wand / staff charges, attack scrolls, each only where it out-damages the free
    attack.  A melee plan needs the target beside the player; a ranged plan does not (D4).  The
    fight is committed on the first supply spent (``_committed_unique_fight_viable``)."""
    if not hostiles:
        return None
    committed = policy._unique_combat_committed_race_id
    if committed is not None and not any(monster.race_id == committed for monster in hostiles):
        policy._unique_combat_committed_race_id = committed = None
    if committed is None and getattr(policy, "_returning_to_town", False):
        # The floor is being left (a latched return: the escape it reads is no fight to stay
        # for).  No new supply fight opens then; the design is silent here, and the acceptance
        # is that no escape becomes a stay (n1-c life-083's return:recall beside an ogre).
        return None
    result = tiered(policy, snapshot, hostiles)
    if result.tier != T2 or result.supply_plan is None:
        return None
    target = _fight_target(policy, hostiles, result)
    if target is None or supply_fight_stopped(snapshot, hostiles, target):
        return None
    if target.distance > 1 and not ranged_plan(policy, snapshot, result, target):
        return None
    plan = result.supply_plan
    if plan.speed_doses > 0 and not _hasted(policy, snapshot):
        key = speed_dose.key(policy, snapshot, SUPPLY_SPEED_REASON)
        if key is not None:
            policy._unique_combat_committed_race_id = target.race_id
            return key
    if plan.heals and (key := _heal_key(policy, snapshot, result, target)) is not None:
        return key
    if plan.resistance and (key := _resistance_key(policy, snapshot, target)) is not None:
        return key
    if plan.good_ammo and (key := _good_ammo_key(policy, snapshot, result, target)) is not None:
        return key
    if plan.charges and (key := _charge_key(policy, snapshot, result, target)) is not None:
        return key
    if plan.scrolls and (key := _scroll_key(policy, snapshot, result, target)) is not None:
        return key
    return None


def outside_design(snapshot) -> bool:
    """Town, a store and the arena: the boards the tiers' telemetry judges nothing on."""
    return snapshot.in_town or snapshot.store is not None or snapshot.inside_arena


def facts(policy, snapshot) -> dict:
    """The decision-row telemetry: the assessment, {} where the design does not apply."""
    if outside_design(snapshot):
        return {}
    try:
        from hengbot import deep_t1_verdict  # import cycle
        verdict = deep_t1_verdict.report(policy, snapshot)
        hostiles = engagement(policy, snapshot)
        if not hostiles:
            return {"deep_t1": verdict} if verdict else {}
        result = assess(policy, snapshot, hostiles).as_dict()
        if verdict:
            result["deep_t1"] = verdict
        result["decided"] = decided_sides(policy, snapshot, hostiles)
        return result
    except Exception as exc:  # noqa: BLE001 -- telemetry must never stop the decision writer
        return {"error": f"{type(exc).__name__}: {exc}"}


def forget_destroyed(policy, keys) -> None:
    """The monsters a *Destruction* deleted (``keys``: (index, race)) leave this memory
    (owner 2026-11-15, maintainability review Q6 「全部から消す」; monster_memory
    ``DESTRUCTION_FORGETS``): a use that deleted a target ends the approach (the others are
    sensed anew); one on a strong monster met on the way leaves the targets still gone to."""
    memory = getattr(policy, APPROACH_MEMORY, None)
    if memory is not None and any((target.index, target.race_id) in keys for target in memory[2]):
        forget_approach(policy)
