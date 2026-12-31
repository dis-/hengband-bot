"""The temporary mining loadout's combat hands (D45).

Mining and the dig-to-stairs breakout swap the combat hands for diggers in
several posts.  ``_wield_digging_tool_key`` strips every combat hand first
('ta', 'tb') and only then wields the digger(s) on the emptied board, because
do_cmd_wield's prompt chain depends on which hands are occupied
(cmd-item/cmd-equipment.cpp:170-196).  Between those posts a combat hand is
empty.

Recorded n1-c life-065 (2026-10-31, zombie Magic-Eater Lv9, Yeek cave 1F):
'ta' at game turn 778659 (fundraise:wield-digging-tool), a breeding worm mass
came into view at 778665, and fundraise:eliminate-multiplier, the
Magic-Eater's ranged fire and melee took every later turn bare-handed for
more than 11,900 game turns.  The re-arm (``_restore_mining_combat_hand_key``)
only ever replaces a digger, and the executor refuses a combat-loadout
request on the board the mining-loadout post left unchanged
("goal-already-superseded"), so an empty hand was never re-armed.

This module owns both ends of that window, with one predicate (an awake
hostile in view, ``awake``) so they can never alternate:

- ``strip_allowed``: a combat hand is stripped only while no awake hostile is
  in view (a mining run already waits MINING_THREAT_FREE_LIMIT quiet
  decisions, counted by the same predicate).  Owner 2026-10-31: 「眠っている
  敵なら外してよい」 -- a hostile that is asleep does not keep the weapon on;
- ``rollback_key``: while an awake hostile is in view, an empty combat hand
  is re-armed with the target's weapon (slot_lending) before any fight producer
  takes the turn -- at once when a sleeping one wakes or one comes into view
  awake.  Flight goes first (survival) only beside an awake hostile or
  below FLEE_HP_RATIO (``_flight_first``): elsewhere the empty hand is the
  flight's own cause (n1-a life-518, 2026-11-12: a Lv1 worm mass three
  cells away read T1 against the bare hand and the re-arm yielded to the
  flee rung for the rest of the run).  With nothing awake in view the hand
  is re-armed too once no swap owner will wield the digger
  (``swap_abandoned``: a latched return, no mining run, no dig route of
  the breakout's family on this floor).  The hand goes back to the target
  loadout's weapon, else the first usable melee weapon carried (the
  established fallback of every re-arm), never a digger: the swap remembers
  nothing it displaced (slot_lending, owner 2026-11-22 Q6 「各系統で元の武器を
  覚えるのをやめる」).

A digger in a hand keeps the approved mining-combat spec (ranged first,
re-arm after MINING_COMBAT_CONTACT_LIMIT contact decisions).

In town the emptied main hand is re-armed too (owner 2026-10-31 「町でも持た
せる」): ``empty_main_hand_weapon`` is the one choice both the town re-arm
(``_town_restore_weapon_key``) and the departure readiness
(``_combat_weapon_ready``) read, so readiness never waits on a weapon the
re-arm cannot wield.  The classes the game gives martial arts fight with the
main hand empty and are left as they are.
"""

from __future__ import annotations

from hengbot import slot_lending
from hengbot.equipment_mutation import EquipmentMutationResult
from hengbot.equipment_optimizer import equipment_move_identity
from hengbot.policy_constants import FLEE_HP_RATIO
from hengbot.town_pack_budget import free_slots


# Not one of the executor's opposing goals: undoing the swap's own strip is
# not a mining<->combat flip, so the supersession guard does not refuse it.
# The contact re-arm of a digger in hand (``_restore_mining_combat_hand_key``
# after MINING_COMBAT_CONTACT_LIMIT contact decisions) undoes the swap too: as
# combat-loadout it was refused while the fight changed neither gold, experience
# nor items (equipment_mutation.progress_core).  n1-a life-525 (2026-11-15 16:54,
# Lv37 Warrior, Yeek cave 1F) fought a 巨大ハツカネズミ swarm with the two diggers
# for 90 decisions (467 of 513 blows missed: the two-weapon penalty,
# player-status.cpp calc_double_weapon_penalty) until the loop detector stopped it.
ROLLBACK_GOAL = "mining-loadout-rollback"
REARM_REASON = "melee:rearm-empty-hand"
STRIP_DEFERRED_REPORT = "mining-loadout:strip-deferred-hostile-in-view"
# Every combat hand the strip takes off goes into the pack before the digger leaves it; with no
# free slot the game's pack overflow drops one stack on the floor (pack-overflow.cpp:29-33
# ``drop_near``).  Taking the main hand off moves an off-hand weapon to the main hand, so the
# strip takes off every combat hand and needs one free slot for each.  n1-a life-550 (2026-12-21
# 11:44:39, Angband 94F, 22 of 23 slots): Ringil fit, the Cutlass 『破凰』 overflowed onto the floor
# and the recall left it there -- its only confusion resistance, so the 94F gate held it in town.
STRIP_NO_PACK_ROOM_REPORT = "mining-loadout:strip-refused-no-pack-room"
# player-status.cpp is_martial_arts_mode: Monk (8), Force-trainer (20) and
# Berserker (23) fight with martial arts while the main hand is empty
# (player-info/class-types.h).
MARTIAL_ARTS_CLASS_IDS = frozenset({8, 20, 23})


def awake(hostiles) -> list:
    """The hostiles that keep the combat hands on (every one not asleep)."""
    return [monster for monster in hostiles if not monster.asleep]


def worn_in_slot(snapshot, slot: str):
    return next((item for item in snapshot.equipment if item.slot == slot), None)


HANDS = slot_lending.HANDS
# The causes the town's two hand owners name when the lending holds them (policy_equipment).
LENT_CAUSE = "hands-lent-to-mining"
SESSION_CAUSE = "hands-owned-by-transaction"
# A mining set open: the next departure is the mining walk-in.
LENDING_MODES = frozenset({"prepare", "mine"})
# A mining run came back to this town visit with a digger in a hand (state_registry row).
RETURN_STATE = "_mining_hands_returned"


def _digger_in_hand(snapshot) -> bool:
    return any(item.is_digging_tool and item.slot in HANDS
               for item in getattr(snapshot, "equipment", ()))


def note_run_return(policy, snapshot) -> None:
    """A mining run came back to town (policy_observation ``returned_from_fundraising``) with a
    digger in a hand: the hands stay lent through this town visit (``hands_lent``)."""
    if _digger_in_hand(snapshot):
        setattr(policy, RETURN_STATE, True)


def end_lending(policy) -> None:
    """The lending of a run's return ends: the town left (policy_observation), or an ordinary
    (not mining) departure asked for the weapon (``departure_asks_weapon``)."""
    setattr(policy, RETURN_STATE, False)


def hands_lent(policy, snapshot) -> bool:
    """In town, the combat hands are lent to the mining fundraise: one owner for them.

    Owner 2026-11-22 Q6 (verbatim choice): after a temporary swap (mining, a quest, Zul) the
    visit's target-loadout weapon is worn -- after the swap, not during it.  The mining
    fundraise runs its Yeek cave 1F floors through town: the restock-wait owners (the
    Magic-Eater's staff stock-out, the Identify-staff and recall stock-outs, the town end's
    cycle) open a one-run set, its return to town ends the set (policy_observation, the run
    count), and the visit opens the next one-run set late in its errands.  Each such visit took
    the hands back first -- the town re-arm (``_town_restore_weapon_key``) or the visit's
    equipment swap wielded the weapon, took the diggers off and even deposited them in the Home,
    and the mining kit withdrew one again -- and the next floor's ``_wield_digging_tool_key``
    stripped the weapon: n1-c life-220 (2026-11-22 06:04-06:13, build 56fa91268, Lv8
    Magic-Eater, me-staff:fundraise:staff-stockout) wore ロング・ソード in town and シャベル on 1F
    by turns every few seconds (equipment-visit.jsonl, decisions 269/328/407/421/429/444 ...).

    So in town, with a digger in a hand, the hands are lent while a mining set is open (mode
    "prepare" or "mine": the next departure is the mining walk-in) or while the visit a run
    came back to has not asked for an ordinary departure (``note_run_return`` /
    ``end_lending``): neither town owner touches them, nor starts the visit's swap.  An
    ordinary departure asks for the weapon (policy ``_combat_weapon_ready``, the walk-in's
    ``_descent_is_blocked``: ``departure_asks_weapon``) and ends the lending, so the visit's
    target loadout is worn before it leaves.  The dungeon's own fight rules still re-arm on
    contact (MINING_COMBAT_CONTACT_LIMIT)."""
    if not (getattr(snapshot, "in_town", False) or getattr(snapshot, "store", None) is not None):
        return False
    if not _digger_in_hand(snapshot):
        return False
    epoch = getattr(policy, "_town_visit_epoch", None)
    if epoch is not None and getattr(policy, RECLAIM_STATE, None) == epoch:
        # The town end took the hands back for this visit (``reclaim_at_town_end``).
        return False
    mode = getattr(policy, "_fundraising_mode", None)
    if mode in LENDING_MODES:
        return True
    # A scavenging set does not dig: its departure is no mining walk-in.
    return mode is None and getattr(policy, RETURN_STATE, False) is True


# The town visit epoch whose town end took the lent hands back (state_registry row).
RECLAIM_STATE = "_mining_hands_reclaimed"


def reclaim_at_town_end(policy, snapshot) -> bool:
    """The town end would stop on the combat hands while a mining set holds them: take them back.

    The town end is reached only when no owner answered, the mining walk-in included: a set in
    "prepare" whose kit is not carried (its fallback exhausted, ``fundraise:fallback-exhausted-
    plan``) still lent the hands, the town re-arm declined (``hands_lent``), and the departure
    minimum's combat_weapon_ready (departure_leaf_classes MUST_HAVE, its rescue the re-arm) named
    the survival halt with the weapon in the pack.  n1-b life-426 2026-12-01 23:29:22 (Klackon
    Magic-Eater Lv5): シャベル in both hands, ショート・ソード in the pack, Treasure Detection 0
    of 5, town:blocked:survival:combat_weapon_ready.  The lending ends for this visit and the
    re-arm answers; a mining cycle the town end starts wields its digger again on 1F
    (``_wield_digging_tool_key``).  True when the hands were lent and are taken back now."""
    if not hands_lent(policy, snapshot):
        return False
    setattr(policy, RECLAIM_STATE, getattr(policy, "_town_visit_epoch", None))
    return True


def departure_asks_weapon(policy, snapshot) -> bool:
    """An ordinary departure (not the mining walk-in) asks for the weapon: the lending of a run's
    return ends here, and True says the hands were still lent (the caller's departure waits one
    decision for the town re-arm or the visit's swap to wear the target's weapon)."""
    lent = hands_lent(policy, snapshot) and getattr(policy, "_fundraising_mode", None) not in LENDING_MODES
    if lent:
        # Ended by this decision's departure question (``lending_ended_now``), not by the town
        # left: the decision sequence is kept in place of True.
        setattr(policy, RETURN_STATE, getattr(policy, "_decision_sequence", None))
    return lent


def lending_ended_now(policy) -> bool:
    """A departure question of this decision ended the lending: the hands' owners declined
    this board's earlier rungs while the hands were lent (town_terminal ``town_end_key``)."""
    ended = getattr(policy, RETURN_STATE, False)
    return (ended is not True and ended is not False and ended is not None
            and ended == getattr(policy, "_decision_sequence", None))


def strip_allowed(policy, snapshot) -> bool:
    """A combat hand may be emptied for the digger only with no awake hostile in view."""
    return not awake(policy._physical_hostiles(snapshot))


def deferred_strip() -> EquipmentMutationResult:
    return EquipmentMutationResult(None, STRIP_DEFERRED_REPORT)


def strip_fits(snapshot, combat_hands) -> bool:
    """The pack holds every combat hand the strip takes off (``STRIP_NO_PACK_ROOM_REPORT``)."""
    return free_slots(snapshot) >= len(combat_hands)


def refused_strip() -> EquipmentMutationResult:
    """No strip: the dig goes on with the worn weapon (walkout_dig ``dig_step_key``)."""
    return EquipmentMutationResult(None, STRIP_NO_PACK_ROOM_REPORT)


def main_hand_weapon(policy, snapshot):
    """The carried weapon an empty main hand takes, or None: the lending's return
    (slot_lending ``return_item``), the target's weapon, else any usable melee weapon
    carried (owner 2026-10-31: 「最適化の結果→最初の近接武器」 「これでよい」).
    """
    return slot_lending.return_item(policy, snapshot, "main_hand")


def stray_off_hand_digger(snapshot):
    """The digger worn in the off hand beside a main-hand combat weapon, else None.

    The restore takes it off (``_restore_mining_combat_hand_key``); when the
    town pack budget refuses that takeoff, wielding a pack weapon into the
    main hand only displaced the worn one into the pack: n1-c life-113
    (2026-11-03 01:34) swapped タルワール and サーベル beside the off-hand
    穴掘りのドワーフのつるはし until stall:town:restore-combat-weapon, twice.
    """
    main, sub = worn_in_slot(snapshot, "main_hand"), worn_in_slot(snapshot, "sub_hand")
    if (sub is None or not sub.is_digging_tool or main is None
            or main.is_digging_tool or not main.is_melee_weapon):
        return None
    return sub


def off_hand_weapon_beside_digger(policy, snapshot):
    """The combat weapon worn in the off hand beside a main-hand digger, else None.

    Taking the digger off the main hand is the whole re-arm: do_cmd_takeoff ends with
    verify_equip_slot(INVEN_MAIN_HAND), which moves an uncursed melee weapon from the sub hand
    into the emptied main hand (action/weapon-shield.cpp:23-51).  A cursed one stays (no move),
    and an anti-teleport one is no weapon to depart on.  n1-a life-546 2026-12-05 03:12: the
    ドワーフのつるはし in the main hand, the war hammer worn in the sub hand and none carried;
    the re-arm read only the pack, and the town end stopped on
    town:blocked:survival:combat_weapon_ready."""
    main, sub = worn_in_slot(snapshot, "main_hand"), worn_in_slot(snapshot, "sub_hand")
    if (main is None or not main.is_digging_tool or sub is None or not sub.is_melee_weapon
            or sub.is_cursed or sub.is_broken or policy._blocks_teleport(sub)):
        return None
    return sub


def spare_digger_debts(snapshot, owned) -> list:
    """The ``(move identity, slot)`` debts of ``owned`` that a carried digging tool names while the
    main hand holds a combat weapon: no hand waits for them, so nothing restores them.

    An equipment swap records each piece it takes off, to wear it again if the swap fails.  A
    digger comes off for good: the mining set wields its own (``_wield_digging_tool_key``), and
    beside the combat weapon it only costs that weapon its two-handed grip
    (cmd-item/cmd-equipment.cpp:302 asks for an empty sub hand) or adds the two-weapon penalty.
    With the main hand empty the debt stands (the digger may be the only thing to wield), and a
    digger that is not carried is not answered here (deposited: the deposit released the debt;
    gone: the restore terminal names it).  n1-c life-257 2026-12-31 12:11:11: both shovels off, the
    Lochaber Axe held in both hands, the last shovel's deposit refused because the set keeps one
    (retain-reserved), and the bot stopped owing that shovel to the sub hand."""
    main = worn_in_slot(snapshot, "main_hand")
    if main is None or not main.is_melee_weapon or main.is_digging_tool:
        return []
    diggers = {equipment_move_identity(item)
               for item in snapshot.inventory if item.is_digging_tool}
    return [debt for debt in owned if debt[0] in diggers and debt[1] in HANDS]


def empty_main_hand_weapon(policy, snapshot):
    """The carried weapon an empty main hand takes, or None (no digger held).

    Owner 2026-10-31 「町でも持たせる」; a martial-arts class keeps its hand
    empty (MARTIAL_ARTS_CLASS_IDS).
    """
    if (snapshot.player.class_id in MARTIAL_ARTS_CLASS_IDS
            or worn_in_slot(snapshot, "main_hand") is not None
            or any(item.is_digging_tool for item in snapshot.equipment)):
        return None
    return main_hand_weapon(policy, snapshot)


def _rearm_target(policy, snapshot):
    """(slot, item) the rollback wields next, main hand first, or None."""
    main = worn_in_slot(snapshot, "main_hand")
    for slot in HANDS:
        if worn_in_slot(snapshot, slot) is not None:
            continue
        if slot == "main_hand":
            item = main_hand_weapon(policy, snapshot)
        elif (main is None or main.is_digging_tool
              or slot_lending.target_piece(policy, slot) is None):
            # An empty off hand is an ordinary loadout unless the target
            # fills it; it never goes beside a digger.
            continue
        else:
            item = slot_lending.return_item(policy, snapshot, slot)
        if item is not None:
            return slot, item
    return None


def begin_swap(policy, snapshot, reason: str) -> None:
    """The digger swap stripped a combat hand for ``reason``'s digger (policy_equipment
    ``_wield_digging_tool_key``): the swap is in progress until its digger is worn or it aborts."""
    policy._digger_swap = (snapshot.floor_key, reason)


def swap_in_progress(policy, snapshot) -> bool:
    """A combat hand is off for the digger and the digger is not worn yet: the hand is the swap's.

    One owner for the weapon slot (n1-b life-413, Angband 12F, 2026-11-21 19:02:06,
    stall:floor-dwell): stuck:walled-off-wield-digger took the Long Sword off ('ta'); on the next
    board the breakout's restore rung read "no digger worn" as the swap over and cleared the dig
    floor, so ``swap_abandoned`` held and the re-arm wielded the sword back ('wq') before the
    digger's wield -- 97 times each.  The swap ends by the game's state, never by a count of
    moves: the digger worn (done), the floor left, or the swap's own abort (``finish_swap_key``)."""
    swap = getattr(policy, "_digger_swap", None)
    if swap is None:
        return False
    if swap[0] != snapshot.floor_key or policy._equipped_digging_tool(snapshot) is not None:
        policy._digger_swap = None
        return False
    return True


def finish_swap_key(policy, snapshot) -> str | None:
    """The swap's second post, by the swap itself: the digger wielded on the emptied hand, else
    (an awake hostile in view: ``strip_allowed``, or no digger left to wield) the abort, the
    hand returned to the target's weapon (slot_lending).  Asked before any other rung that would act on the hand."""
    if not swap_in_progress(policy, snapshot):
        return None
    reason = policy._digger_swap[1]
    if strip_allowed(policy, snapshot):
        key = policy._wield_digging_tool_key(snapshot, reason)
        if key is not None:
            return key
    policy._digger_swap = None
    target = _rearm_target(policy, snapshot)
    if target is None:
        return None
    slot, item = target
    key = slot_lending.wield_back(policy, snapshot, ROLLBACK_GOAL, item, slot)
    if key is not None:
        policy.last_reason = REARM_REASON
    return key


def swap_abandoned(policy, snapshot) -> bool:
    """No owner of the digger swap will wield the digger on this board.

    The mining run wields it only while it goes on (mode "mine", no return
    latched: policy_fundraising ``_fundraising_key`` hands a latched return
    to the floor exit at once); the dig-to-stairs breakout, the walk-out dig
    and the enclosure dig mark their floor (``_breakout_dig_floor``) when
    they strip, and the breakout's restore rung clears it once no dig route
    is left.  n1-a life-518 (2026-11-12, Yeek cave 1F): 'ta' at 139869, a
    worm mass, two Teleportation scrolls, then the return walked
    bare-handed from 139938 to the stop at 156613 with nothing in view.
    """
    if policy._breakout_dig_floor == snapshot.floor_key or swap_in_progress(policy, snapshot):
        return False
    return policy._returning_to_town or policy._fundraising_mode != "mine"


def _flight_first(policy, snapshot, hostiles) -> bool:
    """Flight goes before the re-arm only where the turn the wield costs is not free.

    An awake hostile beside the player strikes during the wield, and below
    FLEE_HP_RATIO no turn is spent before leaving; otherwise the empty hand
    is the flight's own cause (a free damage of 0 reads every monster T1:
    n1-a life-518 fled a Lv1 white worm mass three cells away at 139876 and
    read ten Teleportation scrolls), so the weapon goes back first and the
    flight is judged again with it.
    """
    adjacent = policy._physical_adjacent_hostiles(snapshot)
    if not policy._should_flee(snapshot, hostiles, adjacent):
        return False
    return bool(awake(adjacent)) or snapshot.player.hp_ratio < FLEE_HP_RATIO


def rollback_key(policy, snapshot) -> str | None:
    """Re-arm a combat hand the digger swap left empty before a fight, or
    while no swap owner will wield the digger (``swap_abandoned``)."""
    if snapshot.in_town or getattr(snapshot, "store", None) is not None:
        return None
    if swap_in_progress(policy, snapshot):
        # The emptied hand is the swap's: it wields the digger, or aborts and re-arms itself.
        return finish_swap_key(policy, snapshot)
    if not any(item.is_digging_tool for item in snapshot.inventory):
        return None
    hostiles = policy._physical_hostiles(snapshot)
    if not awake(hostiles):
        if (snapshot.player.class_id in MARTIAL_ARTS_CLASS_IDS
                or not swap_abandoned(policy, snapshot)):
            return None
    target = _rearm_target(policy, snapshot)
    if target is None:
        return None
    if awake(hostiles) and _flight_first(policy, snapshot, hostiles):
        return None
    slot, item = target
    key = slot_lending.wield_back(policy, snapshot, ROLLBACK_GOAL, item, slot)
    if key is not None:
        policy.last_reason = REARM_REASON
    return key
