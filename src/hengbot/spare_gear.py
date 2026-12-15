"""Gear the next departure does not use waits at Home (one owning rule).

Owner 2026-11-04: 「使わない装備をキープしたままダンジョンに出発している。自宅に
仕舞うようにしたい。」 and 「採掘に行かない時はシャベルも仕舞う」.  n1-c life-130:
with the character sheet rejected no optimizer target ever released the pack's
armour, and a good weapon was released by nothing but pack pressure, so
identified gear left town on four departures.

Three questions, asked by Home's deposit finder, by the transaction plans and
by their Home executors:

* ``released``: may this pack item be shelved as spare gear?  What stays carried
  is item_need's ``carry_reason`` (equipment review E6, the one answer to 「要るか」):
  the target loadout's pieces, a good weapon while no real weapon is wielded
  (mining displaced it, and the re-arm needs it), Q25's druj piece and a launcher
  that only waits for its ammunition (launcher_upgrade).  With a target known the
  rest is spare; with the character sheet rejected no target is coming.
* ``digger_stays_carried``: a digging tool is carried only for mining.
* ``stow_pending``: the departure leaf.  True only while Home can still take
  the gear this visit, so it can delay a departure but never stop one.
* ``observe``: gear a Home take brought out this visit (``note_taken``) and
  nothing now uses re-arms an attempted Home once per piece, so it is put
  back before the departure (n1-c life-158 2026-11-07).
* ``light_released``: owner 2026-11-11 「使わない光源を自宅に仕舞う処理を追加」.
  A carried light goes to Home only while a permanent light that lights is
  worn; every deliberate spare light stays (see its docstring).

Gear picked up during a dive is not touched: it comes home on the next visit.
"""
from __future__ import annotations

from typing import Any

from hengbot import item_need, item_use_route
from hengbot.model import STORE_HOME, SV_LITE_FEANOR, lights_nothing
from hengbot.policy_constants import FUNDRAISING_START_GOLD

MINING_MODES = frozenset({"prepare", "mine", "scavenge"})


def mining_planned(policy: Any, snapshot: Any) -> bool:
    """A mining set is open, or this town's poverty is about to open one."""
    return policy._fundraising_mode in MINING_MODES or bool(
        snapshot.in_town
        and snapshot.player.class_id >= 0
        and snapshot.player.gold < FUNDRAISING_START_GOLD)


def mining_kit_piece(policy: Any, snapshot: Any, item: Any) -> bool:
    """A piece of the mining kit (a digging tool or a Treasure Detection scroll) while the kit is
    needed now (``mining_planned``).  Read only through pack_weight_answer ``weight_kit_categories``
    (the weight relief's holds, policy_home ``_weight_deposit_holds``, and the weight of an
    acquisition, ``weight_addition_admitted``), so the kit is one unit for the set.

    n1-a life-547 2026-12-15 13:11 (Amberite Chaos Warrior Lv34): a ``prepare`` set took five
    Treasure Detection from Home and bought five more, while the Home's Dwarven shovel (12.0 lb)
    was refused on the raw weight limit (about 170 lb of 170.0 lb), which the relief would have
    departed with at no speed lost; the set turned into the diggerless scavenge, read a scroll on
    Yeek 1F and walked past the 54 buried treasures it showed.
    """
    return bool((item.is_digging_tool or item.is_treasure_detection_scroll)
                and mining_planned(policy, snapshot))


def _breach_required(policy: Any, snapshot: Any) -> int:
    """The next quest's wall_breach carry (Q2's corridor), 0 without one.

    Read from the retention's plan (item_use_route.prepared_strategy), which
    keeps a taken quest's carry until its entrance: n1-a life-521 2026-11-14
    took Q2, the procurement plan (untaken heads only) went empty, the
    digger counted as spare gear went to Home, and the corridor's second
    wall stopped the quest at [7,47] (quest:blocked:q2-breach-tool).
    """
    if not snapshot.in_town:
        return 0
    strategy = item_use_route.prepared_strategy(policy, snapshot)
    tools = getattr(strategy, "required_force", {}).get("utility_tools", {}) if strategy else {}
    return int(tools.get("wall_breach", 0)) if isinstance(tools, dict) else 0


def digger_needed(policy: Any, snapshot: Any, item: Any) -> bool:
    """A retained tool of a planned mining run, or the next quest's breach tool.

    The carry's retention counts a spent Stone to Mud wand as its one item, so
    it alone would let the tool go to Home and quest_digger_at_home take it back.
    """
    if not item.is_digging_tool:
        return False
    if mining_planned(policy, snapshot) and not policy._is_surplus_digging_tool(snapshot, item):
        return True
    return bool(policy._is_quest_wall_breach_item(item) and _breach_required(policy, snapshot) > 0)


def digger_stays_carried(policy: Any, snapshot: Any, item: Any) -> bool:
    """A digger no Home deposit may take: the plans ask what Home refuses."""
    return bool(item.is_digging_tool and (
        policy._fundraising_mode in MINING_MODES
        or digger_needed(policy, snapshot, item)))


def home_breach_digger(policy: Any) -> Any:
    """A Home tool strong enough for a quest's wall_breach carry, else None."""
    return next((item for item in policy._home_knowledge_items
                 if item.is_digging_tool and policy._is_quest_wall_breach_item(item)
                 and not policy._equip_blocked_by_identification(item)
                 and policy._item_signature(item) not in policy._deferred_home_items), None)


def quest_digger_at_home(policy: Any, snapshot: Any) -> Any:
    """The Home tool the next quest's unmet wall_breach carry takes back.

    The carry counts only what is carried (the quest walks the corridor with
    it).  Once carried, digger_needed keeps it from Home again.
    """
    required = _breach_required(policy, snapshot)
    if required <= 0 or policy._quest_carry_count(
            snapshot, "utility_tools", "wall_breach", required) >= required:
        return None
    return home_breach_digger(policy)


def light_released(policy: Any, snapshot: Any, item: Any) -> bool:
    """A carried light the worn permanent light leaves unused (owner 2026-11-11).

    n1-b life-370 2026-11-11: ★知識の石 worn, ★ガラドリエルの玻璃瓶 and
    ★火消しライター carried on every departure, because Home's spare-gear shape
    left every light out.  The spare lights the bot keeps on purpose stay:

    * torches: the torch carry (fuel spares, throwing torches) and the General
      Store sale own them;
    * a plain lantern a worn light replaces: the General Store sale owns it
      (``_is_spare_lantern``); a lantern the departure needs is retained
      (``light:departure-lantern``);
    * any light while the worn one burns fuel, is dark or is missing: the light
      wield, refill and darkness recovery take their spare from the pack, and
      a carried permanent light waives the oil (``_owns_usable_permanent_light``);
    * an unidentified light: the identification flow owns it;
    * any light while a mining run is planned (the mining kit's light).
    """
    if snapshot is None or not item.is_light or item.is_torch or not item.known:
        return False
    worn = policy._worn_light(snapshot)
    if (worn is None or worn.sval < SV_LITE_FEANOR or lights_nothing(worn)
            or worn.is_cursed or worn.is_broken):
        return False
    if policy._is_spare_lantern(snapshot, item) or mining_planned(policy, snapshot):
        return False
    return policy._retention_surplus(snapshot, item) > 0


def released(policy: Any, snapshot: Any, item: Any) -> bool:
    """Whether this pack item is spare gear Home may take."""
    if item.is_light:
        if not light_released(policy, snapshot, item):
            return False
    elif (not policy._spare_equipment_deposit_shape(item)
            or item.is_digging_tool or item.is_ammo):
        return False
    if item_need.carry_reason(policy, snapshot, item) is not None:
        return False
    return policy._target_loadout_known() or policy._calibration_rejection is not None


def stow_pending(policy: Any, snapshot: Any) -> bool:
    """Spare gear in the pack that a Home visit can still shelve this visit."""
    if STORE_HOME in policy._town_store_attempted or not _home_can_stow(policy, snapshot):
        return False
    deposit = policy._find_home_deposit(snapshot)
    return deposit is not None and (
        released(policy, snapshot, deposit) or deposit.is_digging_tool)


def _home_can_stow(policy: Any, snapshot: Any) -> bool:
    return not (not snapshot.in_town
                or policy._fundraising_mode in MINING_MODES
                or policy._identification_need is not None
                or not policy._home_available(snapshot)
                or policy._town_store_blocked_under_applicable_bound(STORE_HOME)
                or policy._home_is_full(snapshot))


# Per town visit: (visit epoch, signatures of gear Home takes brought out,
# signatures Home was re-armed for).
TAKEN = "_spare_gear_taken"


def _taken_record(policy: Any) -> tuple[set, set]:
    epoch = getattr(policy, "_town_visit_epoch", None)
    record = getattr(policy, TAKEN, None)
    if record is None or record[0] != epoch:
        record = (epoch, set(), set())
        setattr(policy, TAKEN, record)
    return record[1], record[2]


def note_taken(policy: Any, item: Any) -> None:
    """A Home take of this visit brought ``item`` (equipment) into the pack."""
    if item.is_equipment and not item.is_ammo:
        _taken_record(policy)[0].add(policy._item_signature(item))


def taken_from_home(policy: Any) -> frozenset:
    """Signatures of the gear Home takes brought out on this visit."""
    return frozenset(_taken_record(policy)[0])


def taken_back(policy: Any, snapshot: Any, signature: tuple) -> bool:
    """A Home take of this visit brought ``signature`` out and it is no longer carried.

    Its work did not hold it (the name is unchanged: an *identified* piece is
    a new name), so the same take on the same visit would only put it back
    again.  n1-c life-223 (2026-11-26 19:16-19:17): the *Identify* takes of
    ☆陣笠『太陽の衣』 and 電撃の魔法を防ぐクローク went out and back eleven
    times until town:blocked:stage-deadline:home.
    """
    return (signature in _taken_record(policy)[0]
            and not any(policy._item_signature(item) == signature
                        for item in snapshot.inventory))


def observe(policy: Any, snapshot: Any) -> None:
    """Re-arm Home once for gear a take brought out and nothing now uses.

    n1-c life-158 02:20: Home takes (full-home-sale, identification-catalog)
    brought weapons out; once *identified* they were spare gear, but Home was
    already attempted, so ``stow_pending`` was false and the character left
    with all of them; at 02:33 the pack had no room for the town work and the
    town stopped (overflow-no-legal-disposal).  Gear brought out of Home goes
    back unless the loadout uses it: the Home stop is released once per piece
    and visit (_rearm_town_store_for_new_work keeps its own Home visit bound),
    so the stow can still delay a departure but never stop one.
    """
    if not snapshot.in_town or snapshot.store is not None:
        return
    if STORE_HOME not in policy._town_store_attempted:
        return
    taken, rearmed = _taken_record(policy)
    if not taken or not _home_can_stow(policy, snapshot):
        return
    for item in snapshot.inventory:
        signature = policy._item_signature(item)
        if (signature in taken and signature not in rearmed
                and released(policy, snapshot, item)):
            rearmed.add(signature)
            policy._rearm_town_store_for_new_work(STORE_HOME)
            return


def carried_names(policy: Any, snapshot: Any) -> list[str]:
    """The decision log's view: spare gear still in the pack in town."""
    if not snapshot.in_town:
        return []
    return [item.name for item in snapshot.inventory
            if released(policy, snapshot, item)
            or (item.is_digging_tool and not digger_stays_carried(policy, snapshot, item))]
