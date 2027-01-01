"""The dungeon decision ladder, in order: one place that says who returns over whom.

``HengbotPolicy._decide`` asks its rungs top-down and the first key returned wins, so a
rung returns over every rung below it.  Nothing but that order of ``return`` stated the
priority, and the owner's rules were lost in it: the summon rules of 2026-11-04 never ran on
plan floors because quest_find_exit and quest_room_sweep return above them (4b04bafa56).

Why a table with a check, not only a list derived from the source: the order itself is
read from the AST (scripts/dungeon_ladder_lint.py), and the lint fails whenever this table
disagrees, so nobody keeps two lists by memory.  What the source cannot say is written here:
each rung's layer, what the layer returns over, where an owner rule stands in each floor
owner, and why a rung stands ahead of a rule.  A reorder is therefore a table diff in the
same commit, for a reviewer to see.

The table decides nothing about the order; the one thing read from it at run time is the
list of rungs survival_preemption refuses.  ``--print`` of the lint lists the rows.

Where the rungs are written: each layer of the table is a module of its own
(``LAYER_MODULES``), whose ``key`` asks the layer's rungs in order; ``_decide`` computes the
hostile views once and asks the layers in the table's order, returning a layer's answer unless
it is ``PASS``.  A new rung is written in its layer's module, and its row here.

Rows: ``entry`` goes through ``_town_producer_entry`` (named by its rung name), ``direct`` is
called without it (so no gate of the entry applies), ``inline`` is a reason set in the layer's
``key`` itself followed by a return.  A rung may have several rows.
"""
from __future__ import annotations

from typing import NamedTuple


class Rung(NamedTuple):
    name: str
    kind: str
    preempted: bool = False  # survival_preemption refuses it while a hostile attacks
    exempt: str = ""  # why it is not, for a rung the completeness check asks about


class Layer(NamedTuple):
    name: str
    returns_over: str
    rungs: tuple[Rung, ...]


def _rungs(kind, names, exempt):
    return tuple(Rung(name, kind, False, exempt) for name in names)


def E(*names, exempt=""):
    return _rungs("entry", names, exempt)


def D(*names, exempt=""):
    return _rungs("direct", names, exempt)


def I(*names, exempt=""):  # noqa: E743 (the row's kind, as E and D)
    return _rungs("inline", names, exempt)


def P(*names):
    """Through the entry, and refused by survival_preemption while a hostile attacks."""
    return tuple(Rung(name, "entry", True) for name in names)


# Why a rung above the combat rungs may take a board on which a hostile attacks.
ANSWERS_DANGER = "answers danger itself"
FIGHTS = "attacks, or arms for the fight in contact"
NO_ATTACKER = "its own test declines with a hostile about or a hit just taken"
QUEST_FLOOR = "a quest floor: survival_preemption.preempts never refuses there"
TOWN_ONLY = "town only: survival_preemption.preempts never refuses there"
WALK_OUT = "the approved walk-out past breeders (survival_preemption's docstring)"
MEANS_SPENT = "owner 2026-11-14 「敵への対処以前に手段が尽きた時点で帰還させる」: the Recall read first"
BREEDER_COMEBACK = ("owner 2026-11-22 「1度で消しきれないなら帰還を読む」: the Recall read where ranged "
                    "breeders came back after a *Destruction*")
# No rule says so: named for the owner's question (D21 asked of these, not answered).
NOT_DECIDED = "walks or shoots while attacked: not refused, and no rule decided it"


LADDER = (
    Layer("global-map", "everything: the global map is a distinct command space", (
        *D("zul_trip.global_key"),
        *E("_wilderness_survival_key"),
    )),
    Layer("plan-above-survival", "the emergency ladder and everything below; each answers "
          "survival and the summons inside itself (FLOOR_PLANS)", (
        *E("quest_find_exit.key", "quest25_battle.key", "quest_room_sweep.key",
           "angband_finale_battle.key"),
    )),
    Layer("above-emergency", "the emergency ladder and everything below", (
        # Owner 2026-11-14 「50F以降で破壊手段なしの探索は許可しない。敵への対処以前に手段が尽きた
        # 時点で帰還させる。」: the Recall read on a 50F+ floor without the means.
        # Owner 2026-11-22: the named stop of a 50F+ floor entered by a descent without it first.
        *D("deep_climb.stop_key", exempt=MEANS_SPENT),
        *D("destruction_use.means_spent_recall_key", exempt=MEANS_SPENT),
        # Owner 2026-11-22 「1度で消しきれないなら帰還を読む」: ranged breeders back after a use.
        *D("destruction_use.breeder_comeback_recall_key", exempt=BREEDER_COMEBACK),
    )),
    Layer("emergency", "the summons rules, floor avoidance, combat and all below", (
        # Owner 2026-11-21 「破壊が使えるなら破壊を優先。なければテレポート。」 (recall_wait_teleport).
        *D("recall_wait_teleport.big_hit_key", exempt=ANSWERS_DANGER),
        *E("_emergency_item", exempt=ANSWERS_DANGER),
        *D("return_yield.quiet_recall_key", exempt=NO_ATTACKER),
        # Owner 2026-11-09 B 「即死でない強敵は *破壊* 優先」 (n1-b life-377): the sensed T1
        # leave's *Destruction* before the THREAT powers and every layer below.
        *D("threat_tiers.sensed_t1_destruction_key", exempt=ANSWERS_DANGER),
        *D("me_powers.threat_key", exempt=ANSWERS_DANGER),
        # Owner 2026-11-22 「撃つ」: a sensed T1 in fire while the Recall is awaited, *Destruction* spent.
        *D("me_powers.sensed_threat_key", exempt=ANSWERS_DANGER),
        *E("_item_destroying_breeder_leave_key", "_mana_food_survival_override_key",
           "_paralyzer_prevention_key", exempt=ANSWERS_DANGER),
        # Owner 2026-11-14 「混乱する前に離れるだけ」 (n1-b life-392): above the summoner shots.
        *D("confuser_contact.leave_key", exempt=ANSWERS_DANGER),
    )),
    # Owner 2026-11-06 「命に関わる時の後へ回す」: below the emergency ladder.
    Layer("summoner-shots", "the summons rules, floor avoidance, combat and all below", (
        # Owner 2026-11-21 「着たまま帰還を読み、打撃の届く敵を寄せない」: a worn NO_AC piece
        # (no_ac_recall) after the emergency escapes, before everything else.
        *D("no_ac_recall.key", exempt=ANSWERS_DANGER),
        # Owner 2026-11-15 (maintainability review Q8 「緊急の逃げの後に回す」): the committed
        # STRONG-tier hunt (owner 2026-09-22) after the emergency escapes.
        *E("_esp_threat_hunt_key", exempt=FIGHTS),
        # Threat tiers plan step 11 (design 4.4, 10a): directly above the summoner shots (D2).
        *D("worsens_kill.key", exempt=FIGHTS),
        *E("_summoner_ranged_kill_key", exempt=FIGHTS),
    )),
    Layer("floor-avoidance", "light, the approved quest floor, combat and all below", (
        # Owner 2026-11-26 「戦士も光の巻物で部屋を照らす」 (n1-a life-538 Q32): a plan's dark summoner
        # room lit before the summons rules answer the unseen cast (quest_summoner_light).
        *D("quest_summoner_light.light_key", exempt=ANSWERS_DANGER),
        *D("summon_response.key", "destruction_use.sight_trigger_key", "resist_potion.ladder_key",
           exempt=ANSWERS_DANGER),
        # Owner 2026-12-01 「破壊の杖を守るような動き」: below the 11-05 drink and the tiers' leave.
        *D("destruction_staff_guard.oppose_key", "oneshot_breath.key", exempt=ANSWERS_DANGER),
        *D("immobile_ranged_kill.key", exempt=NOT_DECIDED),
        *E("_immobile_summoner_key", exempt=NOT_DECIDED),
        *D("immobile_threat_memory.step_out_key", exempt=NOT_DECIDED),
        *E("_unseen_retreat_intercept_key", exempt=FIGHTS),
        *E("_unseen_retreat_key", exempt=ANSWERS_DANGER),
        # Owner 2026-11-24 「決戦装備にしたら速やかに最下層まで降りること。寄り道は不要。」: the
        # finale expedition's way down (finale_descent) before the dug pocket, the detected
        # threat's hold and every layer below; the pocket and the hold are skipped on its floors.
        *P("finale_descent.key"),
        # Owner 2026-11-10 穴熊 「掘れるなら掘る」: the dug pocket before the existing chokes.
        *D("anaguma.key", exempt=FIGHTS),
        # n1-b life-377: on a board the pocket answers, the sensed T1 leave answers instead
        # (owner 2026-11-10 「高威力攻撃を持つ個体は通常の生存ルーチンで対応する」).
        *D("threat_tiers.sensed_t1_leave_key", exempt=ANSWERS_DANGER),
        *E("_detected_threat_preparation_key", exempt=NO_ATTACKER),
        *P("_return_to_town_key#1"),
    )),
    Layer("light", "the approved quest floor, combat and all below", (
        *E("_darkness_recovery_key", exempt=ANSWERS_DANGER),
        *D("me_powers.power_key:DARK", exempt=NO_ATTACKER),
        *P("_dark_locomotion_key"),
        *E("_town_light_restore_key", exempt=TOWN_ONLY),
    )),
    Layer("opening", "the approved quest floor, combat and all below", (
        *P("_opening_q34_town_key", "_dig_to_known_downstairs_key"),
        *E("_breakout_restore_weapon_key#1", exempt=FIGHTS),
    )),
    Layer("plan-approved-quest", "every layer below, unconditionally on an approved quest "
          "floor: navigator.decide's return ends the ladder there", (
        *E("_survival_gate_key#1", exempt=ANSWERS_DANGER),
        *I("refill-light", "quest:blocked:enter", exempt=QUEST_FLOOR),
        *P("_chest_processing_key#1"),
        *D("once_quest_recall.tick_rest_before_navigator", exempt=QUEST_FLOOR),
        *E("navigator.decide", exempt=QUEST_FLOOR),
    )),
    Layer("pre-combat", "the flee, melee and ranged rungs and all below", (
        *E("_mining_loadout_rollback_key", exempt=FIGHTS),
        *D("speed_dose.key", exempt=QUEST_FLOOR),
        *D("zul_trip.ambush_key", exempt=NO_ATTACKER),
        *E("_wilderness_survival_key", exempt=ANSWERS_DANGER),
        *E("_town_kill_mob_key", exempt=TOWN_ONLY),
        *I("confused:wait", exempt=NO_ATTACKER),
        *E("_breeder_breakthrough_key", exempt=WALK_OUT),
        *E("_choke_engagement_key", "_ranged_attack_key#1", exempt=FIGHTS),
        *E("_fruitless_disengage_key", "_mining_unbeatable_unique_abort_key",
           "_unprofitable_unique_disengage_key", exempt=NOT_DECIDED),
        *E("_fundraising_combat_equipment_key", exempt=FIGHTS),
        *P("_finish_mining_floor"),
        *E("_breeder_breakthrough_escape_key", exempt=WALK_OUT),
        *E("_melee_swarm_combat_key", exempt=FIGHTS),
    )),
    Layer("combat", "safe-now maintenance, objectives, rest, descent and idle", (
        *E("_escape_by_stairs"),
        *I("status-threat:stairs"),
        *D("destruction_use.key"),
        *I("status-threat:scroll"),
        *E("_flee_step#1"),
        *I("status-threat:retreat"),
        *D("destruction_use.key"),
        *I("status-threat:scroll"),
        # Cornered beside the threat: Teleport Other, then the fight (owner 2026-11-09, 2026-11-18).
        *D("cornered_key"),
        *I("status-threat:wait"),
        *E("_escape_by_stairs"),
        *I("flee:stairs-quest-fail|flee:stairs"),
        # Its reason (combat:disengage-clear-path, or the re-arm's) is set by the blow exit
        # (combat_answer.armed_blow_key), not inline.
        *E("_blocking_escape_melee_key"),
        *D("town_last_stand.key", "me_ranged_first.outpaced_afraid_key"),
        # n1-c life-209: a declared walk-out that wins the race to its up-stair walks on to it.
        *I("flee:seek-upstairs"),
        *E("_flee_step#2"),
        *I("flee"),
        *D("destruction_use.key"),
        *I("flee:scroll"),
        # n1-b life-472: a T1 engagement with no step and no teleport left: Recall, Teleport Other.
        *D("unbeatable_leave_key"),
        *D("combat_answer.adjacent_attack"),
        # n1-c life-193: an aborted mining run takes its exit instead of the wait.
        *E("_mining_abort_exit_key"),
        *I("flee:wait"),
        # Owner 2026-11-08: inside an awake T1 hostile's sensing radius, leave (never rest).
        *D("threat_tiers.sensed_t1_leave_key"),
        # Supervisor 2027-01-01: a dropper it fights is shot before the summoner retreat.
        *E("_ranged_attack_key#3"),
        *I("summoner:stairs-quest-fail|summoner:stairs", "summoner:retreat"),
        *E("_fundraising_combat_equipment_key"),
        *D("combat_answer.adjacent_attack", "disenchant_avoid.retreat_key"),
        *E("_ranged_attack_key#2"),
        *I("return:None"),
        *D("hold_key"),
        *E("_flee_step#3"),
        *I("threat:reposition"),
        *D("destruction_use.key"),
        *I("threat:scroll", "threat:wait"),
        *E("_hunt_step#1"),
        *I("hunt:quest-target"),
    )),
    Layer("safe-now", "objectives, rest, descent and idle", (
        *E("_survival_gate_key#2"),
        # Owner 2026-11-07 「敵がいなくなったら目が見えるまで休む。」 (n1-a life-504): it
        # declines with an attacker left, a hit taken or a hostile in sight.
        # Owner 2026-11-07 「分からない隣のマスにも攻撃する」: the blind board's unseen blow.
        *D("status_cure.dungeon_unseen_blow_key", exempt=FIGHTS),
        *D("status_cure.dungeon_wait_for_sight_key", exempt=NO_ATTACKER),
        # Owner 2026-11-15 「クエストの階は残って続ける」: the normal floor's Recall for a summoning
        # or drain-HP curse left without a means (curse_cure; the removal is asked at the
        # choose_key exit before a rest or a wait, owner 2026-11-15 Q4).
        *D("curse_cure.key", exempt=NO_ATTACKER),
        # Coordinator 2026-12-01: the one verdict on a known 50F+ T1 that can act (deep_t1_verdict).
        *D("deep_t1_verdict.key"),
        *E("_mana_food_loot_key"),
        *D("me_powers.power_key:FLOOR", "area_mapping.after_destruction_key",
           "area_mapping.picked_up_scroll_key", "quest_target_search.detection_key",
           "magic_eater.absorb_key"),
        *E("junk_destroy_now.destroy_now_key", "sellable_artifacts.drop_key",
           "consumable_policy.use_now_key"),
    )),
    Layer("objectives", "rest, descent and idle; town and dungeon rungs interleaved", (
        # Owner 2026-11-22 「そもそも50Fに降りない方をしっかり作ること」: trap detection first.
        *D("deep_fall_guard.key"),
        # Owner 2026-11-26 「50F以降は全感知のロッドを持つ」: the rod before a step out of the
        # trap-detected area, else the wait for its recharge.
        *D("deep_detection_rod.key"),
        # Owner 2026-11-22 「城の50Fに帰還してすぐ38〜42Fへ登る」: the climb before the loot.
        *D("deep_climb.key"),
        *P("_kill_quest_floor_recovery_key"),
        *D("hunt_target.route_key"),
        *E("_home_disposal_processing_key", "_town_cancel_unsafe_recall_key"),
        *I("town:wait-recall-step-off", "town:wait-recall", "town:eat-before-travel",
           "town:seek-shelter", "town:recover"),
        *E("_town_restore_weapon_key"),
        # The 99F/100F preparation phase's own keys (finale_prep: its Home read and the
        # filing of its Home withdrawals), before the ordinary town work.
        *D("finale_prep.town_key"),
        # Owner 2026-11-21 「フロア・リセットの巻物があれば使って95Fに戻す」 (reset_recall).
        *E("reset_recall.key"),
        # The Home relief's ware past a hostile the rungs above left alone (home_cap ``ware_goes_on``).
        *E("_home_full_relief_key"),
        *P("_fixed_quest_key#1"),
        *E("_town_space_deposit_key"),
        *P("_victory_loot_key", "_conquest_loot_key", "_fixed_quest_key#2"),
        *E("_stat_restore_quaff_key", "_experience_potion_quaff_key", "_stat_gain_quaff_key",
           "_town_order_step4_key#2"),
        *D("_dungeon_equipment_identify_key"),
        *P("_fundraising_key#1"),
        *E("_pack_pressure_identify_key", "_full_pack_destroy_key"),
        *P("full_pack_exchange.key", "hunt_items.walk_key"),
        # Supervisor 2026-12-15: the hunted item (hunted_fetch) above the loot, returns and explore.
        *P("hunted_fetch.key"),
        # Supervisor 2026-12-16: the walk to a detected good dropper (drop_seek), below the
        # hunted item and above the loot, returns and explore.
        *P("drop_seek.seek_key"),
        *P("_chest_processing_key#2", "_normal_loot_key#1"),
        *E("_navigation_livelock_key"),
        *P("_return_to_town_key#2"),
        *E("_worthless_junk_destroy_key"),
        *P("_return_to_town_key#3"),
        *E("_home_catalogue_work_key"),
        *I("equipment-transaction:acquire-home-catalog"),
        *E("_shopping_approach_key#1", "_town_equipped_identification_key",
           "_town_device_processing_key"),
        *D("_town_item_processing_key"),
        *E("_heavy_curse_inscription_key",
           "_town_remove_curse_key", "_town_enchant_launcher_key",
           "_town_random_teleport_suppression_key", "_equipment_transaction_town_key#2"),
        *P("_normal_loot_key#2"),
        *I("restore-lantern", "wield-light", "refill-light", "refill-light"),
        *E("_town_special_key", "_home_full_knowledge_key"),
        *I("shop:approach"),
        *E("_shopping_approach_key#2", "sellable_artifacts.town_drop_key", "_town_destroy_key",
           "_town_overflow_destroy_key",
           "_town_special_key"),
        *I("home:atomic-withdraw-pending-hold"),
        *P("_fundraising_key#2"),
        *I("fundraise:departure-shortage-mining"),
        *E("_released_restock_store_key", "_recall_restock_key"),
    )),
    Layer("rest", "descent and idle", (
        *E("_esp_threat_rest_key"),
        *D("me_powers.power_key:REST"),
        *I("rest"),
    )),
    Layer("descent", "idle", (
        *I("descend"),
        *E("direct-descent"),
        *I("return:None"),
        *D("_avoid_engagement_key"),
        *E("castle-climb"),
        *P("_descent_step"),
        *E("_hunt_step#2"),
        *I("clear-descent"),
        *E("_entrance_travel_key"),
        *D("_town_unseen_descent_wait_key"),
    )),
    Layer("idle", "the rest of this layer, in order", (
        *I("eat"),
        *E("_hunt_step#3"),
        *I("hunt"),
        *D("_stuck_escape_key", "sealed_pocket.after_destruction_key"),
        *E("oscillating-probe"),
        *I("probe"),
        # Owner 2026-11-23 「99F 100Fはサーチ禁止。必要なら感知すること。」: each search's door
        # detection on Angband 99F/100F (search_ban).
        *D("search_ban.detect_key"),
        *I("search"),
        *P("_explore_step#1"),
        *I("breakout:seek-frontier"),
        *D("town_end_key", "_stuck_escape_key", "search_ban.detect_key"),
        *I("search"),
        *P("_immobile_breeder_giveup_key", "_explore_step#2"),
        # Owner 2026-11-17 「探索が済んだら帰還する」: a floor the dive goes no deeper from,
        # its map no longer growing (explored_floor); remembered loot no walk reaches is
        # entered first by sealed_loot's ways.
        *D("explored_floor.unreachable_loot_key", "explored_floor.recall_key"),
        *I("explore"),
        *E("_immobile_summoner_exit_key"),
        *D("retreat_enclosure.route_veto_sealed_key"),
        *E("frontier-probe"),
        *I("probe"),
        *D("search_ban.detect_key"),
        *I("search"),
        *D("quest_target_search.loop_key", "me_powers.power_key:SECRET_SEARCH",
           "search_ban.detect_key"),
        *I("search", "seek-secret-wall"),
        *D("sealed_loot.key"),
        # Sealed in with no wall left to search (a door detection's range counts as searched,
        # door_detect_cover): the melt out, before the explored floor's Recall.
        *D("sealed_pocket.key"),
        # The same floor with nothing left to explore, after the walled-in loot's melt.
        *D("explored_floor.recall_key"),
        *E("_start_kill_quest_regeneration"),
        *I("stuck:ascend", "stuck:seek-stairs"),
        *D("immobile_ranged_kill.blocking_key"),
        *E("idle-fallback"),
    )),
)

class _Pass:
    """The type of ``PASS``: one instance, never a key."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "dungeon_ladder.PASS"


# What a layer module's ``key`` returns when none of its rungs acts: ``_decide`` asks the next
# layer.  Anything else, None included, is ``_decide``'s answer as it stands, so a block of
# ``_decide`` moves into a module verbatim: a ``return`` in it still ends the decision with
# that value (several rungs end it with None), and only falling off the block's end becomes
# ``return PASS``.
PASS = _Pass()

# The layers asked in a module of their own (maintainability review 2026-11-09, step 8): the
# module's ``key(policy, snapshot, ...)`` asks the layer's rungs in the table's order and
# ``_decide`` calls it where the layer's rows stand, returning what it returns unless PASS.
# The lint reads the rows inside the module in place of that call, and a module asks the rungs
# of its own layer only.
LAYER_MODULES = {
    "global-map": "ladder_global_map",
    "plan-above-survival": "ladder_plan_above_survival",
    "above-emergency": "ladder_above_emergency",
    "emergency": "ladder_emergency",
    "summoner-shots": "ladder_summoner_shots",
    "floor-avoidance": "ladder_floor_avoidance",
    "light": "ladder_light",
    "opening": "ladder_opening",
    "plan-approved-quest": "ladder_plan_approved_quest",
    "pre-combat": "ladder_pre_combat",
    "combat": "ladder_combat",
    "safe-now": "ladder_safe_now",
    "objectives": "ladder_objectives",
    "rest": "ladder_rest",
    "descent": "ladder_descent",
    "idle": "ladder_idle",
}

# After the ladder has answered, _choose_key passes its key through these, in order; each may
# put another in its place, so a rung's return is not always what is posted.
AFTER_DECIDE = (
    "_flee_sustain_key", "_strong_fight_speed_filter",
    # Supervisor 2026-11-27: the 70-90F haste upkeep of a character admitted by sustained doses.
    "haste_sustain.after_ladder",
    "heroism_potion.fight_filter", "me_powers.fight_key",
    # Owner 2026-11-17 「魔法防御上昇の装備がないときは破壊で消す。倒すときは…加速して耐性の薬を使用
    # して倒す。」: the one gate of a strike that can kill an Amberite (amberite_curse).
    "amberite_curse.after_ladder",
    "_periodic_game_save_key", "_periodic_character_dump_key",
    # Owner 2026-11-20 Q8: the small-floor option before the town's recall toward 99F/100F.
    "_angband_finale_small_floor_key", "periodic_magic_eater_powers_key",
    # Owner 2026-11-26 「盗賊は魔法を使える」: a caster's study and spell-list read (realm_spell_book).
    "realm_spell_book.periodic_key",
    # The ping-pong guard's escalation (owner 2026-11-13 「1と2だけ」): the existing livelock leave
    # in place of a key that is not a survival rung's, on the escalation board only.
    "pingpong_guard.after_ladder",
    "_break_positional_oscillation", "_break_livelock", "_bound_escape_wait",
    # Supervisor 2026-12-20: below 50F no rest or Recall wait in place in a remembered T1's lethal
    # spell range: the step out first (remembered_t1_wait).
    "remembered_t1_wait.after_ladder",
    # The stationary waits taken out of the loop guard stop by name past their bound (owner
    # 2026-11-23 (b)-1); never in town, where the wait leaves the key as it is.
    "stationary_bounds.bound",
    # Owner 2026-11-23 (b)-3 「作戦が名指しで許した時だけ」: on a quest plan's floor a generic walk, pickup
    # or exploration the plan does not name stops by name (plan_generic_gate).
    "plan_generic_gate.after_ladder",
    "_forbid_wait_on_town_entrance", "_suppress_pending_stair_command",
)

# What a rung of a floor plan is, in the rule check below.
SURVIVAL = "survival"  # answers danger to the player's life
SUMMONS = "summons"  # the owner's summon rules
FIRST = "first"  # stands ahead of the summons; says why at the plan
OWN = "own"  # the plan's own order and whatever else must come after both


class Branch(NamedTuple):
    """One key-returning branch of a plan's ``key``, its ``or`` operands in order."""
    board: str
    rungs: tuple[tuple[str, str], ...]
    enemy: bool = True  # False: no enemy to survive on this board, by the branch's own test


class FloorPlan(NamedTuple):
    rung: str
    module: str
    branches: tuple[Branch, ...]


# The one survival rung of the threat tiers inside a plan (owner 2026-11-07, answer 11
# 「作戦が先・即死だけ例外」, OQ-2): the 1-turn 即死 heads every board with an enemy, after
# the FIRST rungs of a branch only (quest_find_exit's ``_step_on_exit`` is a branch of its own).
INSTANT_DEATH = "threat_tiers.instant_death_key"

# The survival stage every branch of every plan enters (quest_plan_base.survival_stage; whole-bot
# maintainability review 2026-11-23 K1, (a)-4): on an enemy board the cure, the Healing and the haste
# (a SURVIVAL rung, above the summons); on a quiet board the drained abilities' restore (an OWN rung
# where it stood as the plan's restore, after the summons).  Sensed shooters are the board's
# (``PLAN_BOARDS``: ``firing`` makes the board one with an enemy).
SURVIVAL_STAGE = "quest_plan_base.survival_stage"

# The quiet board's recovery of each plan, the rest below the contract's recovery line, and why
# that rung is it (the lint asks one of them in every quiet branch).
QUIET_RECOVERY = {
    "quest_plan_base._rest": "the room sweep's rest below its rest_below_ratio, however low",
    "_rest": "quest_find_exit's rest below its rest_below_ratio, off the shouted cells",
    "_out_of_fire_key": "QUEST_25 「一歩で安全圏に移動して休息できる」 (owner 2026-11-09): damaged in the fire "
                        "(below the room sweep plan's rest_below_ratio), out of it (one step, else the "
                        "least exposed walk, supervisor 2026-12-10 S3) and the rest there "
                        "(quest25_battle_walk._rest_out_of_fire)",
}

# The board class each plan reads its board with (the lint asks it to count the sensed shooters,
# ``firing``, and to carry the plan's contract, ``contract``).
PLAN_BOARDS = {
    "quest_find_exit": "quest_find_exit._Board",
    "quest25_battle": "quest_room_sweep._Board",
    "quest_room_sweep": "quest_room_sweep._Board",
}

# The modules of the floor plans' walks: none steps by ``_step_toward`` or a ``_walk*`` of the
# policy, nor composes a door's key, itself; every step goes through quest_plan_base.plan_walk and
# every door through quest_plan_base.plan_door (the lint).
PLAN_WALK_MODULES = (
    "quest_find_exit", "quest25_battle", "quest25_battle_attack", "quest25_battle_board", "quest25_battle_walk",
    "quest25_battle_hall", "quest25_battle_rooms", "quest_room_sweep", "quest25_sealed_room", "quest25_pocket",
    "quest25_presence", "quest_summon_answer", "quest_mixed_assault", "quest_detect_remaining",
    "quest_lure_approach", "quest_alignment_split", "quest_room_light",
)

# A plan rung returns above the emergency ladder, so the owner's rules must be asked inside it.
FLOOR_PLANS = (
    FloorPlan("quest_find_exit.key", "quest_find_exit", (
        # Leaving is the plan's end: "the quest is done and the danger behind".
        Branch("the exit is beside the player", (("_step_on_exit", FIRST),)),
        Branch("on a cell the casters reach", (
            (INSTANT_DEATH, SURVIVAL), ("_below_line_recall", SURVIVAL), (SURVIVAL_STAGE, SURVIVAL),
            # Owner 2026-11-22 「使う」: Teleport Away at what comes in the Recall's countdown.
            ("_recall_wait_away", SURVIVAL),
            ("summon_response.key", SUMMONS), ("resist_potion.key", OWN),
            # More than the strategy's max_simultaneous_melee beside the player: back to a choke.
            ("_melee_cap_retreat", OWN),
            # An enemy coming and a choke behind spent by its quiet wait: back to it (owner
            # 2026-11-12, n1-a life 515).
            ("_back_to_a_spent_choke", OWN),
            # A walk to a choke under way goes on before the exit walk (owner 2026-11-06).
            ("_choke_walk_under_way", OWN), ("_advance", OWN))),
        Branch("no enemy for the line", (
            ("summon_response.key", SUMMONS), ("resist_potion.key", OWN), (SURVIVAL_STAGE, OWN),
            ("_rest", OWN), ("_to_choke", OWN),
            ("_wait_after_fight", OWN), ("_advance", OWN)), enemy=False),
        Branch("an enemy for the line", (
            (INSTANT_DEATH, SURVIVAL), ("_below_line_recall", SURVIVAL), (SURVIVAL_STAGE, SURVIVAL),
            ("_recall_wait_away", SURVIVAL),
            ("summon_response.key", SUMMONS), ("resist_potion.key", OWN), ("_fight", OWN),
            # Owner 2026-11-22: the choke's wait after a fight or a shriek, as on a quiet board
            # (n1-b life-418: a sensed shooter made the board engaged and skipped it).
            ("_wait_after_fight", OWN),
            ("_choke_walk_under_way", OWN), ("_advance", OWN))),
    )),
    # Q25's revised plan: on its phase 2 and on the stairway the phase's own summons rule
    # (owner 2026-11-06) stands in the summons' place (``_summons``).
    FloorPlan("quest25_battle.key", "quest25_battle", (
        # Owner 2026-11-07: below the line with the druj's anti-teleport piece on, out of its
        # line and rest (``_druj_retreat``): Teleportation cannot be read then.
        Branch("no enemy", (
            # Owner 2026-11-04 「薬を使い切っていたら踏んで良い」 (``_leave_by_exit``).
            ("_druj_retreat", SURVIVAL), ("_leave_by_exit", SURVIVAL),
            # Supervisor 2026-12-10 (n1-e life-008, S2): the room sweep's unseen light (owner
            # 2026-11-05), the one implementation; the light may show the summons their caster.
            # Not on phase 2, whose summons the phase's own rule answers (owner 2026-11-06).
            ("_unseen_light", FIRST),
            ("_summons", SUMMONS),
            # The plan's restore potions, not while a summons it teleported from is remembered
            # (owner 2026-11-09 「起きた敵も最後の位置を覚える」, n1-c life-195 2026-11-11).
            ("resist_potion.drink_key", OWN), (SURVIVAL_STAGE, OWN),
            # Owner 2026-11-09 「一歩で安全圏に移動して休息できる」: damaged in the fire, one step out.
            ("_out_of_fire_key", OWN),
            # Owner 2026-11-16 「隘路で迎え撃ち尽きる前に帰還」: the restock leave, the plan's own count
            # on a quiet board (the healing floor in every phase, supervisor 2026-12-10 S4).
            ("_restock_recall", OWN),
            # Owner 2026-11-09 「段をやめ射線外で待つ」: Recall read, no phase step.
            ("_recall_wait", OWN), ("_phase_key", OWN),
            ("resist_potion.leave_key", OWN)), enemy=False),
        Branch("an enemy", (
            (INSTANT_DEATH, SURVIVAL),
            ("quest_plan_base._cure", SURVIVAL), ("_druj_retreat", SURVIVAL),
            ("_leave_by_exit", SURVIVAL), ("quest_plan_base._give_up", SURVIVAL),
            ("quest_plan_base._below_line", SURVIVAL),
            # Owner 2026-11-09 「成功率が80%以上なら体力回復は使っても良い」, 「即死の危険がないときは
            # 薬より優先する」: the absorbed Healing before the potion but at the instant death.
            ("_absorbed_heal", SURVIVAL), ("quest_plan_base._heal", SURVIVAL),
            # Owner 2026-11-16 「隘路で迎え撃ち尽きる前に帰還」: the restock leave, after the heal of this
            # board (the healing floor in every phase, supervisor 2026-12-10 S4).
            ("_restock_recall", SURVIVAL),
            (SURVIVAL_STAGE, SURVIVAL),
            # Supervisor 2026-12-10 (S2): the room sweep's unseen light, before the summons as there.
            ("_unseen_light", FIRST),
            ("_summons", SUMMONS),
            # Owner 2026-11-07 「Q25内部でのテレポートの優先度を下げる」: the Resistance potion's
            # no-chance leave goes below the phase's own step; its drink stays.
            ("resist_potion.drink_key", OWN), ("_out_of_fire_key", OWN), ("_recall_wait", OWN),
            ("_phase_key", OWN),
            ("resist_potion.leave_key", OWN))),
    )),
    FloorPlan("quest_room_sweep.key", "quest_room_sweep", (
        Branch("no enemy", (
            # n1-c life-241 (Q33, 2026-12-17): the Healing and the teleports spent, Recall read at once.
            ("quest_supply_leave.leave_key", SURVIVAL),
            # The plan's potion when due; the light may show the summons their caster.
            ("quest_room_light.floor_potion_key", FIRST), ("_unseen_light", FIRST),
            # QUEST_33: the GOOD and EVIL summoners have begun summoning at each other; the
            # quest is given up before the summon rules answer a single cast.
            ("quest_alignment_split.abort_key", FIRST),
            ("summon_response.key", SUMMONS), ("resist_potion.key", OWN),
            (SURVIVAL_STAGE, OWN),
            # Owner 2026-11-23 「数マス以内なら拾って飲む」: a drained ability's floor restore potion.
            ("quest_plan_base.floor_restore_key", OWN), ("_out_of_line", OWN),
            # QUEST_33, owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」: the sides mixed, the
            # assault (the rest first below the plan's ratio).
            ("quest_mixed_assault.key", OWN),
            # Supervisor 2026-12-03 (n1-a life-546): a breeder of a kill-all floor, seen or sensed, is
            # closed on before the steps' holds, the rest and the stands' waits.
            ("quest_summon_answer.breeder_hunt_key", OWN),
            # QUEST_33, owner 2026-11-19 「安全になったら休息してから…少しずつ釣りだして数を減らす」.
            ("quest_summon_answer.after_key", OWN),
            ("quest_plan_base._rest", OWN), ("_ambush_key", OWN), ("_advance", OWN)), enemy=False),
        Branch("an enemy", (
            # n1-e life-027 (Q33, coordinator 2026-12-26): no Healing left on an 即死 board, Recall read in
            # the place of the teleports the next two rungs would answer it with.
            ("quest_supply_leave.instant_death_leave_key", FIRST),
            # QUEST_33, owner 2026-11-19 「即死はテレポートで離脱。即死でなく、次の一行動で召喚主を
            # 倒す見込みがあるなら戦闘。無理なら離脱。」: the summon received is answered first.
            ("quest_summon_answer.key", FIRST),
            (INSTANT_DEATH, SURVIVAL),
            # n1-c life-241 (Q33, 2026-12-17): the Healing and the teleports spent, Recall read at once.
            ("quest_supply_leave.leave_key", SURVIVAL),
            ("quest_plan_base._cure", SURVIVAL), ("_leave_by_exit", SURVIVAL),
            # Below the line with no Healing and nothing acting: the rest, not another teleport.
            ("quest_plan_base._give_up", SURVIVAL), ("quest_plan_base.quiet_rest_key", SURVIVAL),
            ("quest_plan_base._below_line", SURVIVAL),
            (SURVIVAL_STAGE, SURVIVAL),
            # QUEST_33, owner 2026-11-23 「加速して向かい、強引に邪悪側を排除する。」: the sides mixed and
            # summoning at each other, the EVIL side killed by force under the survival rungs, ahead of
            # the summon rules (their summoner shot first would turn the bot on the GOOD side).
            ("quest_mixed_assault.key", FIRST),
            # QUEST_33, owner 2026-11-19 「予測被害が小さいうちは召還主の撃破を優先する」: the summoner
            # gone after on the boards after its summon.
            ("quest_summon_answer.chase_key", FIRST),
            ("quest_room_light.floor_potion_key", FIRST),
            ("_unseen_light", FIRST), ("quest_alignment_split.abort_key", FIRST),
            # The disengage walk held under the survival rungs.
            ("quest_summon_answer.walk_key", FIRST),
            ("summon_response.key", SUMMONS),
            ("resist_potion.key", OWN), ("_light_key", OWN),
            # QUEST_33, owner 2026-11-19 「召還持ちを優先して周辺のモンスターを倒す」.
            ("quest_summon_answer.after_key", OWN),
            # QUEST_33 段2, owner 2026-11-19 「ガチャピンを先に女王アリの範囲外まで誘導して処理」: a
            # Gachapin seen in the Queens' range, the step back before the fight.
            ("quest_lure_approach.key", OWN), ("_fight", OWN))),
    )),
)


class OwnerRule(NamedTuple):
    """A rule that must run before a plan's own order, and where it stands.

    ``rung`` is the rule on the shared ladder.  Each rung of ``ahead`` returns over it there,
    with the reason.  Each plan of FLOOR_PLANS asks the rule inside itself; a plan rung of the
    ladder not in FLOOR_PLANS must stand below ``rung`` (``below_rule``).
    """
    name: str
    said: str
    rung: str
    role: str
    ahead: dict[str, str]
    below_rule: tuple[str, ...]


_ABOVE_EMERGENCY = {
    "recall_wait_teleport.big_hit_key": "owner 2026-11-21 「破壊が使えるなら破壊を優先。なければテレポート。」: "
                                        "while Recall counts down, an unseen attacker's hit of a "
                                        "third of the maximum HP is itself the survival answer "
                                        "(*Destruction*, else Teleportation)",
    "deep_climb.stop_key": "owner 2026-11-22, the net under 2026-11-18 「破壊を持っていないのに"
                           "50F以降にいるのが不具合」: a 50F+ floor entered by a descent without "
                           "the means stops the bot under a name (no key is answered there)",
    "destruction_use.means_spent_recall_key": "owner 2026-11-14 「50F以降で破壊手段なしの探索は"
                                              "許可しない。敵への対処以前に手段が尽きた時点で帰還"
                                              "させる。」: a Recall read, before any enemy is "
                                              "answered",
    "destruction_use.breeder_comeback_recall_key": "owner 2026-11-22 「群れの数に関わらず破壊対象とする。"
                                                   "1度で消しきれないなら帰還を読む。」: a Recall read "
                                                   "where ranged breeders came back after a landed "
                                                   "*Destruction*; on the 50F+ 即死 board it answers "
                                                   "nothing and the survival rung reads first",
    "zul_trip.global_key": "the Zul trip's global-map walk (owner 2026-11-07): the global map "
                           "shows no monster; an ambush leaves it for a local map",
    "_wilderness_survival_key": "the global map's own survival rung",
    "quest_find_exit.key": "a plan answers survival inside itself (FLOOR_PLANS)",
    "quest25_battle.key": "a plan answers survival inside itself (FLOOR_PLANS)",
    "quest_room_sweep.key": "a plan answers survival inside itself (FLOOR_PLANS)",
    # Not a FLOOR_PLANS row: the owner's 99F/100F directive names its own survival and summons
    # rules in place of the shared ones (and of the 1-turn instant-death rung FLOOR_PLANS heads
    # each enemy board with); its order is angband_finale_battle's docstring.
    "angband_finale_battle.key": "owner 2026-11-20, the 99F/100F battle: its own survival (*Healing* "
                                 "below 400 after a hit, Teleportation below 800 after a hit or a "
                                 "summon or with the target closer than 2) and summons (every other "
                                 "monster destroyed while the target is outside the circle) rules, "
                                 "asked inside it; on any other floor it answers nothing but the "
                                 "small-floor option before the descent",
}

OWNER_RULES = (
    OwnerRule(
        "survival", "生存処理を優先しなければキャラクタは死亡する。当然の結果。 (2026-10-30)",
        "_emergency_item", SURVIVAL, _ABOVE_EMERGENCY, ("navigator.decide",)),
    OwnerRule(
        "summons", "召喚した本人を先に撃つ・見えない召喚が2回で離れる・同じ階で3回で帰還 (2026-11-04)",
        "summon_response.key", SUMMONS, {
            **_ABOVE_EMERGENCY,
            "_emergency_item": "survival first (summon_response's docstring)",
            "return_yield.quiet_recall_key": "the owner's emergency recall when nothing awake is in view",
            "threat_tiers.sensed_t1_destruction_key": "*Destruction* on a T1 inside whose sensing "
                                                      "radius the player stands, which also "
                                                      "removes the summons (owner 2026-11-09 B "
                                                      "「即死でない強敵は *破壊* 優先」)",
            "me_powers.threat_key": "sends away what cannot be beaten: survival",
            "me_powers.sensed_threat_key": "sends away a T1 in fire known only by detection while "
                                           "the Recall is awaited (owner 2026-11-22 「撃つ」): survival",
            "_item_destroying_breeder_leave_key": "leaves a breeder that destroys the kit: survival",
            "_mana_food_survival_override_key": "starvation: survival",
            "_paralyzer_prevention_key": "the blow that ends the game: survival",
            "confuser_contact.leave_key": "leaves a faster confuser before its blow takes the "
                                          "scrolls away: survival (owner 2026-11-14 "
                                          "「混乱する前に離れるだけ」)",
            "no_ac_recall.key": "a worn NO_AC piece (AC 0): the instant-death roll of every blow "
                                "(owner 2026-11-21 「AC0では打撃を受けると即死抽選がある。優先対処。」"
                                "「着たまま帰還を読み、打撃の届く敵を寄せない」): survival",
            "_esp_threat_hunt_key": "a committed STRONG-tier hunt fights its target (owner "
                                    "2026-09-22); it stood above the summons rule before and "
                                    "only went after survival (owner 2026-11-15 Q8)",
            "worsens_kill.key": "kills a summoner / breeder / shrieker that dies 被害無く, after "
                                "survival (threat tiers design 4.4, 10a); a summons rule due "
                                "on the board skips it",
            "quest_summoner_light.light_key": "lights a plan's dark summoner room, so the caster is "
                                              "seen and walked to (owner 2026-11-26 「戦士も光の巻物で"
                                              "部屋を照らす」); the casts counted in the dark end "
                                              "with the read",
            "_summoner_ranged_kill_key": "shoots the summoner itself, after survival "
                                         "(owner 2026-11-06 「命に関わる時の後へ回す」); "
                                         "a summons rule due on the board skips it",
        }, ("navigator.decide",)),
)


# From the emergency ladder to the combat rungs: every rung here is refused while a hostile
# attacks, or says why not.  The survival rule of D21, as a check instead of a hand list.
SURVIVAL_CHECKED_LAYERS = (
    "emergency", "summoner-shots", "floor-avoidance", "light", "opening", "plan-approved-quest", "pre-combat",
)


def preempted_names() -> frozenset[str]:
    """survival_preemption.PREEMPTED_RUNGS: the rungs its gate refuses."""
    return frozenset(rung.name for rung in rows() if rung.preempted)


def rows() -> tuple[Rung, ...]:
    """Every rung of the ladder in order."""
    return tuple(rung for layer in LADDER for rung in layer.rungs)


def returns_over(rung_name: str) -> tuple[Rung, ...]:
    """What the first row of ``rung_name`` returns over: every row below it."""
    ladder = rows()
    first = next(index for index, rung in enumerate(ladder) if rung.name == rung_name)
    return ladder[first + 1:]
