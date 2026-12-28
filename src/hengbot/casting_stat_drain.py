"""A Magic-Eater whose drained INT leaves its absorbed offence or escape unreliable: one answer.

Supervisor 2026-12-05 (the owner delegated the in-game specs, 2026-11-26): n1-d life-001 (Zombie
Magic-Eater Lv31, HP 503, Angband 30F).  A マインド・フレイヤー's gaze drained the INT 12 -> 6 (stat
index 9 -> 3, turns 2131635-2131661).  At index 3 adj_mag_fail is 99 (player-status-table.cpp), so
every absorbed power sits at the game's cap of 95% failure (cmd-item/cmd-magiceat.cpp:482-496,
me_power_success): no offence and no escape (the absorbed Teleportation and *Destruction* fail too).
Two town visits followed (2132172-2133671 and 2139543-2141060).  The Alchemist, the one regular
seller of Restore Intelligence (store/articles-on-sale.cpp ALCHEMIST; the Black Market sells it at
random), had none either time (its page 2132843 and 2139580: Restore Constitution only), and the
visits departed for 30F again: a drained stat was no departure leaf, so nothing asked for the
Black Market or for another town (cross-town shopping already listed ``stat-restore:int`` among
its shortages, but only a departure leaf's rescue or the Recall stock-out starts a trip).  The
INT stayed drained 23,000 game turns (to 2154893, when the Alchemist had restocked).

The answers, all read from here:

* ``unreliable``: the INT (the Magic-Eater's spell stat, ClassMagicDefinitions.jsonc MAGIC_EATER
  "magic_status": "INT") is drained -- below its maximum, the board's ``drained`` (bot-json-output:
  stat_cur < stat_max) -- and for the absorbed attack powers or the absorbed escapes held
  (me_device_attacks.held_powers, me_loadout_offense.SURVIVAL_POWERS ESCAPE), none reaches
  me_capability.RELIABLE_MIN_SUCCESS now (me_power_success: the shown rate, else the game's formula
  at the board's INT index, no stun) while one would at the undrained INT (the board's ``top``,
  the character sheet's undrained value, as the game indexes it:
  player-basic-statistics.cpp update_index_status).  No new stat threshold: the game's rates.
* The departure leaf ``casting_stat_restored`` (policy_town ``_town_departure_conjuncts``): it
  holds the ordinary departure while ``unreliable``.  Its rescues (departure_rescues): the
  suppliers this visit has not tried (the Alchemist, the Black Market), then the cross-town
  shopping trip (owner 2026-11-17 「他の町に買いに行く。」, widened 2026-12-03 to the departure
  supplies).  When neither gives a key -- every supplier's page of this visit shows none, and no
  visited town is left to try or the trip cannot be paid -- the town end departs with the leaf
  recorded (``departure_block.town_end_waived``; departure_leaf_classes TOP_UP, adequate always:
  MAINTAINABILITY.md rule 2, a town end never halts on a stock-out).
* ``return_due``: in the dungeon, ``unreliable`` with no Restore Intelligence carried starts the
  ordinary return (trigger ``RETURN_TRIGGER``, policy_town ``_should_start_town_return``; the
  Recall is read from a scroll, which the INT does not touch).  Not again before the shops can
  have restocked since the character last left the town in that state (``LEFT_UNRESTORED``): a
  shop restocks only on an entry ``STORE_MAINTENANCE_INTERVAL_TURNS`` after its last visit
  (store/cmd-store.cpp:93-101), so a sooner return finds the same shelves.  A game window, not a
  count.
* ``RESERVE``: a Magic-Eater carries this many Restore Intelligence (the retention keeps them,
  the Home gives them back, a regular shop's shelf tops them up), so the first answer to a drain
  is the existing quaff on the floor (policy_shop ``_stat_restore_quaff_key``).
"""
from __future__ import annotations

from typing import Any

from hengbot.class_roles import casts_absorbed_powers
from hengbot.model import (
    STAT_NAMES, STORE_BLACK, SV_POTION_RESTORE_CON, SV_POTION_RESTORE_INT, TVAL_POTION,
)
from hengbot.policy_constants import RELIABLE_MIN_SUCCESS_PERCENT, STORE_MAINTENANCE_INTERVAL_TURNS

# The Magic-Eater's spell stat (ClassMagicDefinitions.jsonc MAGIC_EATER "magic_status": "INT").
CASTING_STAT = "int"
# The departure leaf (policy_town ``_town_departure_conjuncts``) and the return trigger.
LEAF = "casting_stat_restored"
RETURN_TRIGGER = "casting-stat-drained"
# The retention branch of the carried reserve (policy_home ``_retention_reservation_detail``).
RETENTION_BRANCH = "casting-stat-restore-reserve"
# Restore Intelligence carried by a Magic-Eater.  Measured 2026-12-05 over the bot-decisions logs
# kept on the server (the INT drain message 「無知になった」 to the next ``restore:quaff-int``):
# n1-b life-429 14 drains in about 2.7 hours, two of them on one trip (10:28:11 and 10:29:16;
# 11:12:59 and 11:16:28), n1-e life-001 3 in 30 minutes, n1-d life-001 3, n1-c life-231 2.  One
# potion restores the stat to its maximum (status/base-status.cpp do_res_stat), so the second
# potion answers a second drain before the next town visit.
RESERVE = 2
# The finale's carry (coordinator 2026-12-17, finale-int-drain-1217) while the character prepares
# (angband_finale ``preparing``): three Restore Intelligence and two Restore Constitution, wanted,
# never required -- the same retention, Home take and regular shop's top-up as ``RESERVE``, no
# departure leaf and no tour.  n1-e life-013 (Angband 100F, 2026-12-17, death) had INT drained 19
# times and CON 14 times (max HP 1128 -> 915) on the Serpent's floor with one Restore Intelligence
# carried and no Restore Constitution; the Alchemist sells both (store/articles-on-sale.cpp).  The
# Mana Storm finale carries the same (supervisor 2026-12-27): INT sets its failure and MP, CON the HP.
FINALE_RESERVE = {SV_POTION_RESTORE_INT: 3, SV_POTION_RESTORE_CON: 2}
# The state of the last town board (``observe``): {"turn": game turn} when the character stood in
# the town ``unreliable`` with no Restore Intelligence carried, else None.
LEFT_UNRESTORED = "_casting_stat_left_unrestored"
RELIABLE_LINE = RELIABLE_MIN_SUCCESS_PERCENT


def applies(snapshot: Any) -> bool:
    return casts_absorbed_powers(snapshot.player.class_id)


def is_restore(item: Any) -> bool:
    """An aware Restore Intelligence (fair play: an unknown potion has no emitted sval)."""
    return (getattr(item, "tval", None) == TVAL_POTION and item.sval == SV_POTION_RESTORE_INT
            and getattr(item, "aware", True) and getattr(item, "count", 0) > 0)


def carried_count(snapshot: Any) -> int:
    return sum(item.count for item in snapshot.inventory if is_restore(item))


def stat_index_of(value: int) -> int:
    """The game's stat index of a stat value (player-basic-statistics.cpp update_index_status)."""
    if value <= 18:
        return max(0, value - 3)
    if value <= 18 + 219:
        return 15 + (value - 18) // 10
    return 37


def _undrained_index(player: Any, stat: str = CASTING_STAT) -> int | None:
    at = STAT_NAMES.index(stat)
    if len(player.stat_top) <= at or player.stat_top[at] <= 0:
        return None
    return stat_index_of(int(player.stat_top[at]))


def index_row(player: Any, stat: str) -> dict:
    """``stat``'s table index on the board against its undrained one, as a readiness row.  Every
    table the stat feeds (adj_mag_stat, adj_mag_fail and adj_mag_mana of INT, adj_con_mhp of CON)
    reads the index, so a drain inside it (INT 243 of 248: both 37) changes no figure and is
    ready, as is a board with no undrained value (an emitter before protocol 3)."""
    undrained = _undrained_index(player, stat) if stat in player.drained_stats else None
    if undrained is None:
        return {"ready": True}
    now = stat_index_of(int(player.stat_use[STAT_NAMES.index(stat)]))
    return {"measured": now, "required": undrained, "ready": now >= undrained}


def _held(policy: Any) -> dict[str, list[tuple[str, int, dict | None]]]:
    """The held absorbed attack powers and escapes: category -> [(kind, base level, shown row)]."""
    from hengbot import me_capability, me_device_attacks
    from hengbot.me_loadout_offense import ESCAPE, SURVIVAL_POWERS
    held: dict[str, list[tuple[str, int, dict | None]]] = {"attack": [], "escape": []}
    for power, row in me_device_attacks.held_powers(policy):
        if not power.group_only:
            held["attack"].append((power.kind, power.level, row))
    for (kind, sval), (category, level, _names) in SURVIVAL_POWERS.items():
        if category != ESCAPE:
            continue
        row = me_capability.observed_row(policy, kind, sval)
        if row is not None:
            held["escape"].append((kind, level, row))
    return held


def unreliable(policy: Any, snapshot: Any) -> bool:
    """The drained INT leaves the held absorbed attack powers or escapes below the reliability
    line, which the undrained INT would reach (see the module note)."""
    if not applies(snapshot) or CASTING_STAT not in snapshot.player.drained_stats:
        return False
    undrained = _undrained_index(snapshot.player)
    if undrained is None:
        return False
    from hengbot import me_power_success
    player = snapshot.player
    flags = me_power_success.worn_flags(snapshot)
    for rows in _held(policy).values():
        if not rows:
            continue
        now = [me_power_success.success_percent(policy, snapshot, kind, level, row=row, stun=0)
               for kind, level, row in rows]
        if any(rate is None or rate >= RELIABLE_LINE for rate in now):
            continue
        if any(100 - me_power_success.fail_percent_at_index(
                kind, level, player.level, undrained, personality_id=player.personality_id,
                flags=flags) >= RELIABLE_LINE for kind, level, _row in rows):
            return True
    return False


def departure_ready(policy: Any, snapshot: Any) -> bool:
    """The departure leaf ``LEAF``, every class: no drained stat lacks its carried Restore potion
    (policy_shop ``_needs_stat_restore``, the one answer the Alchemist's stop reads too; a
    carried potion is drunk by the town's ``_stat_restore_quaff_key``).

    Coordinator 2026-12-21 (owner 「n1-a 下がった能力値を直さずダンジョンに潜った」 and
    「呪文に使う能力値も戻ってない」): n1-a life-550, an Amberite Chaos-Warrior, left the town
    several times with all six stats drained (INT 18/130 shown as 16, CON 18/120 -> max HP 797 of
    1007) while the Alchemist's page (turn 13530722) sold Restore STR/INT/DEX/CON/CHR at 435 gold
    and it held 27,894: this leaf read only a Magic-Eater's absorbed powers (``unreliable``,
    ``applies``), so for every other class it was always met.  The Magic-Eater's narrower
    condition is contained in this one (its drained INT with no potion is a drained stat with no
    potion); ``unreliable`` stays the dungeon's return trigger (``return_due``)."""
    return not policy._needs_stat_restore(snapshot)


def supplies_drained_stat(policy: Any, snapshot: Any, item: Any) -> bool:
    """``item`` is an aware Restore potion of a drained stat the pack has no potion for, within
    the departure's gold (the departure rescue's ``_store_may_supply`` reads a seen shelf)."""
    from hengbot.item_reservation import purchase_funded
    from hengbot.model import RESTORE_POTION_SVAL_BY_STAT
    if getattr(item, "tval", None) != TVAL_POTION or not getattr(item, "aware", True):
        return False
    return any(RESTORE_POTION_SVAL_BY_STAT.get(stat) == item.sval
               and policy._carried_restore_potion(snapshot, stat) is None
               for stat in snapshot.player.drained_stats) and purchase_funded(policy, snapshot, item, 1)


def observe(policy: Any, snapshot: Any) -> None:
    """Every decision: remember whether the town board stands ``unreliable`` with no potion."""
    if not snapshot.in_town:
        return
    setattr(policy, LEFT_UNRESTORED,
            {"turn": snapshot.turn} if unreliable(policy, snapshot) and not carried_count(snapshot)
            else None)


def return_due(policy: Any, snapshot: Any) -> bool:
    """In the dungeon: ``unreliable``, no Restore Intelligence carried, and the shops may have
    restocked since the town was last left in this state (``LEFT_UNRESTORED``)."""
    if snapshot.in_town or carried_count(snapshot) or not unreliable(policy, snapshot):
        return False
    left = getattr(policy, LEFT_UNRESTORED, None)
    return left is None or snapshot.turn >= left["turn"] + STORE_MAINTENANCE_INTERVAL_TURNS


def reserve(snapshot: Any, sval: int) -> int:
    """The Restore potions of ``sval`` carried: ``FINALE_RESERVE`` while the finale is prepared
    (angband_finale ``preparing``) by a style whose attack reads INT (the Magic-Eater's; the Mana
    Storm's, supervisor 2026-12-27), else a Magic-Eater's ``RESERVE`` of Restore Intelligence."""
    from hengbot import angband_finale, finale_style  # import cycle
    if (applies(snapshot) or finale_style.spell(snapshot)) and angband_finale.preparing(snapshot):
        return FINALE_RESERVE.get(sval, 0)
    return RESERVE if applies(snapshot) and sval == SV_POTION_RESTORE_INT else 0


def _reserved_kind(snapshot: Any, item: Any) -> int:
    """``item``'s reserve (``reserve``) when it is an aware Restore potion, else 0."""
    if (getattr(item, "tval", None) != TVAL_POTION or not getattr(item, "aware", True)
            or getattr(item, "count", 0) <= 0):
        return 0
    return reserve(snapshot, item.sval)


def _carried_kind(snapshot: Any, sval: int) -> int:
    return sum(stack.count for stack in snapshot.inventory
               if stack.tval == TVAL_POTION and stack.sval == sval and getattr(stack, "aware", True))


def retained_count(snapshot: Any, item: Any) -> int:
    """The Restore potions the retention keeps on a Magic-Eater's pack (``reserve``)."""
    return min(getattr(item, "count", 0), _reserved_kind(snapshot, item))


def reserve_shortage(snapshot: Any, item: Any) -> int:
    """The Restore potions of ``item``'s kind the pack still wants up to its ``reserve``."""
    wanted = _reserved_kind(snapshot, item)
    return max(0, wanted - _carried_kind(snapshot, item.sval)) if wanted else 0


def home_missing(policy: Any, snapshot: Any, item: Any) -> int:
    """The Home Restore potions to take out: up to the ``reserve`` carried."""
    return min(getattr(item, "count", 0), reserve_shortage(snapshot, item))


def is_reserved(snapshot: Any, item: Any) -> bool:
    """A Restore potion the Magic-Eater's reserve counts (``reserve``)."""
    return _reserved_kind(snapshot, item) > 0


def reserve_purchase(snapshot: Any, store_type: int, item: Any) -> bool:
    """A regular shop's Restore potion tops the reserve up (the Black Market's, at several times
    the price, is bought only for a drained stat: policy_shop ``_restore_potion_purchase``)."""
    return store_type != STORE_BLACK and reserve_shortage(snapshot, item) > 0
