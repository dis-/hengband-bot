"""70-90F's speed +10: held permanently, or sustained for the dive (supervisor 2026-11-27).

Owner 2026-11-27 (verbatim): 「70Fより上で加速+10を得るのはそれなりに困難である。もしもそれに拘るのであれば
どうやって加速+10を得るのか明確にする必要がある。」 and 「大きく加速を得るためにはスピードの指輪が一番簡単だが、
これの生成階層は80Fである。私の指定でリスクを取って80Fに行かせていたのはこのためである。」  The 2026-11-26
row (policy_constants ``MID_SPEED_GATE_*``: permanent +10 from 70F) had no dependable source shallower
than 70F (lib/edit: the Speed boots ego of EgoDefinitions id 59 rolls randint1(pval) below 50F,
object-ego.cpp:347; the Ring of Speed is a level-80 kind, BaseitemDefinitions id 136; the +10
artifacts are rarity 15-120), so it parked such characters at Angband 69F (angband_cap's speed ceiling)
where the ring is out of depth.  Of the nine 76-80F deaths at permanent +9 or less behind that row,
all carried absorbed Speed (35-99 charges); five died hasted, four unhasted.

The row now reads (``row_met``, the one answer the depth gates and the speed ceiling read): the
permanent speed meets it, or the character holds enough Speed doses for the dive (``uses``: the
Magic-Eater's absorbed Speed while reliable, me_capability; and the carried Potions of Speed -- the
two the one dose, speed_dose, takes).  The town departs with ``DIVE_HASTE_USES``; on the floor the row
holds down to ``RETURN_RESERVE_USES``, below which the floor's gap starts the ordinary resist-gap town
return (policy_town).  91F+ keeps its permanent +25 (angband_cap's ceiling at 90F; the row covers 80-90F since owner 2026-11-28 「80Fから90Fまでは危険度に大きな変化はない。」).

The doses (cmd-usestaff.cpp:240 / cmd-zaprod.cpp:147 set_acceleration(randint1(30) + 15) for the staff
the Magic-Eater casts, quaff-effects.cpp:382 set_acceleration(randint1(25) + 15) for the potion, one
tick per TURNS_PER_TICK 10 game turns, system/gamevalue.h:13) last at least 16 ticks, 160 game turns
(me_powers ``HASTE_MIN_GAME_TURNS``).  The upkeep (``after_ladder``) keeps the haste up on such a floor:
with an awake hostile in view or sensed, a decided ordinary action (a fight, a walk, a rest, a wait) gives way
(and so does an attack on sleepers, which wakes them) to the dose when the haste is off, and to a
recast of the absorbed power once the shortest haste of the last dose has run (a potion drunk while
hasted adds only 5 ticks, quaff-effects.cpp:378, so it waits for the haste to end).
Escapes, heals and cures keep their boards.
"""
from __future__ import annotations

import math

from hengbot import haste_read, me_capability, reasons, speed_dose, wall_digger_sound
from hengbot.model import SV_POTION_SPEED, SV_STAFF_SPEED

# The p90 length of a dive at Angband 70-80F, recall down to recall up: 191 game minutes of the 133
# such dives in n1-b life-419 (75) and n1-c life-222 (58) playrecord-SOAK.txt (median 56, p75 122);
# a game day is TURNS_PER_TICK x TOWN_DAWN = 100,000 game turns (system/gamevalue.h:12-13).
DIVE_GAME_TURNS = 191 * 100_000 // 1440
# Doses the upkeep cadence asked on n1-c life-223's Angband 61-69F decisions (2026-11-27, 112,933
# game turns): one per board with a hostile in view or predicted, at most one per HASTE_MIN_GAME_TURNS.
MEASURED_DOSES = 163
MEASURED_GAME_TURNS = 112_933
# The doses one p90 dive takes: 20.
DIVE_HASTE_USES = math.ceil(DIVE_GAME_TURNS * MEASURED_DOSES / MEASURED_GAME_TURNS)
# On the floor the row holds down to this many doses (the town return's own haste).
RETURN_RESERVE_USES = 2
# me_powers HASTE_MIN_GAME_TURNS: the shortest haste of a dose, in game turns.
RENEW_GAME_TURNS = 160
REASON = "haste-sustain:dose"
MEMORY = "_haste_sustain_last_dose"
# The decided actions the upkeep's dose takes the place of (``takes_place_of``): a fight or an
# ordinary step.  These prefixes, and besides them every reason the registry (hengbot.reasons)
# knows as an attack or as a walk (``WALK``: a step toward an exit, a wait), the one table a new
# reason is declared in.  An escape, a walking retreat, a heal, a cure and a return keep their board.
ORDINARY_PREFIXES = ("melee", "ranged:", "hunt", "summoner:ranged-kill", "explore", "seek-",
                     "search", "rest", "descend", "deep-stairs", "loot", "pickup", "walk")
# A quest plan's floor keeps its own order (as before: none of its reasons was ordinary).
QUEST_PREFIX = "quest"
# The emergency ladder's last answer, a turn spent in place because no rung answered (policy_combat
# ``_emergency_item``, policy ``_decide``'s end): a wait, not an escape, a heal or a cure, so the
# owner's 2026-11-27 「逃げ・回復・治療の手はそのまま」 does not keep it.  The registry reads it as a
# survival reason (the ladder's), which kept it from the dose: n1-d life-006 (Angband 90F,
# 2026-12-09 22:54:57, permanent speed +2, absorbed Speed 43 charges) waited two boards unhasted
# while Recall counted down and the awake 『タラスク』 (speed +20, sensed, no line of fire) closed
# from 16 to 11, then read Teleportation at speed +2 and died on the landing.
# Owner 2026-12-10 「待つだけの手は全部置き換える」: every pure wait, whatever its reason (flee:wait,
# return:wait, status-threat:wait, combat:disengage-wait, the Recall waits, the holds, ...).  The rows
# are the wait table's (reasons.WAIT_ROWS, ``haste_dose_replaces``); the switch is read by the key
# composed (reasons.replaces_idle_key: the idle key itself, never a rest, a read or a quaff).
IDLE_WAITS = frozenset(row.pattern for row in reasons.WAIT_ROWS if row.haste_dose_replaces)


def uses(policy, snapshot) -> int:
    """The Speed doses the one dose (speed_dose) can take: the absorbed Speed's charges while the
    power is reliable, and the carried Potions of Speed."""
    absorbed = (me_capability.charges(policy, snapshot, "staff", SV_STAFF_SPEED)
                if me_capability.reliable(policy, snapshot, ("staff", SV_STAFF_SPEED)) else 0)
    return absorbed + policy._exact_potion_count(snapshot, SV_POTION_SPEED)


def sustained(policy, snapshot) -> bool:
    """Enough doses for the row: ``DIVE_HASTE_USES`` in town, ``RETURN_RESERVE_USES`` on a floor."""
    need = DIVE_HASTE_USES if getattr(snapshot, "in_town", False) else RETURN_RESERVE_USES
    return uses(policy, snapshot) >= need


def row_met(policy, snapshot, row, speed: int | None = None) -> bool:
    """A depth speed row (policy_constants ``SPEED_GATES``: (label, permanent speed)) is met: the
    permanent speed reaches it, or, for the 70-90F row, the haste is sustained (``sustained``).

    ``speed`` reads the row for another permanent speed than the board's (depth_gap_gear
    ``gate_floor``: the speed without the worn speed pieces)."""
    from hengbot.speed_valuation import permanent_player_speed

    held = permanent_player_speed(snapshot) if speed is None else speed
    # The doses are counted only where the permanent speed does not answer (as before).
    return row_met_by(row, held, False) or (
        policy is not None and row_met_by(row, held, sustained(policy, snapshot)))


def row_met_by(row, speed: int, doses_sustained: bool) -> bool:
    """``row_met``'s answer from its facts: the permanent ``speed`` reaches the row, or the row is
    the 70-90F one and the doses are sustained (``sustained``).  The loadout search reads a set's
    permanent speed through this one answer too (equipment_optimizer ``speed_row_met``, supervisor
    2026-11-29: it read the permanent speed alone while the gate counted the doses, and n1-c
    life-225 found no set of a band from 70F and sat on 69F)."""
    from hengbot.policy_constants import MID_SPEED_GATE_LABEL  # import cycle

    label, need = row
    return speed >= need or (label == MID_SPEED_GATE_LABEL and doses_sustained)


def _relies_on_doses(policy, snapshot) -> bool:
    """On a floor of the 70-90F row whose permanent speed the row does not meet."""
    from hengbot.policy_constants import MID_SPEED_GATE_LABEL, speed_gate
    from hengbot.speed_valuation import permanent_player_speed

    if getattr(snapshot, "in_town", True) or snapshot.dungeon_level <= 0:
        return False
    row = speed_gate(snapshot.dungeon_level)
    return (row is not None and row[0] == MID_SPEED_GATE_LABEL
            and permanent_player_speed(snapshot) < row[1])


def _awake_hostile(snapshot) -> bool:
    return any(monster.hostile and not monster.asleep
               for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters))


def takes_place_of(reason: str | None, key: str | None = None) -> bool:
    """The upkeep's dose may take the place of the action decided under ``reason``: a fight or an
    ordinary step (``ORDINARY_PREFIXES``, or the registry's attack (``strikes``) and ``WALK``
    rows), but not an escape, a walking retreat or a relocation (reasons ``survival`` /
    ``is_survival`` and the registry's relocating kinds: a staircase taken, a Recall read,
    *Destruction*; owner 2026-11-27 「逃げ・回復・治療の手はそのまま」) nor a quest plan's step.
    ``deep-stairs:ascend`` (an ``EXCLUDED`` row) began with the ``deep-stairs`` prefix.

    Coordinator 2026-12-04 (n1-c life-230, Angband 89F, permanent speed +0, the row met by 35
    absorbed Speed charges): the deep_t1_verdict leave walk ``stuck:deep-walk`` was in no prefix
    and none of the floor's 32 decisions was hasted; the leave walk is a ``WALK`` row now.
    A wait (``IDLE_WAITS``, the wait table's rows) is replaced when ``key``, the key composed under
    ``reason``, is the idle key itself (2026-12-09 n1-d life-006; owner 2026-12-10 「どの理由でも」);
    without ``key`` (unknown) or with another key (a rest, a read, a quaff under the same name) the
    reason's other rows answer as before."""
    reason = reason or ""
    if reasons.replaces_idle_key(reason, key, IDLE_WAITS):
        return True
    if reason.startswith(QUEST_PREFIX) or reasons.survival(reason) or reasons.is_survival(reason):
        return False
    row = reasons.lookup(reason)
    if row is not None and row.kind in (reasons.EMERGENCY, reasons.RELOCATING, reasons.EXCLUDED):
        return False
    return (_ordinary_prefix(reason) or reasons.strikes(reason)
            or (row is not None and row.kind == reasons.WALK))


def _ordinary_prefix(reason: str) -> bool:
    """``reason`` is one of ``ORDINARY_PREFIXES``' families: the prefix ends in ':' or '-', or the
    reason ends there or goes on with one.  A bare ``startswith`` read ``restore:quaff-wis`` (the
    stat potion, a cure) as a ``rest``."""
    return any(reason.startswith(prefix) and (
        prefix[-1] in ":-" or len(reason) == len(prefix) or reason[len(prefix)] in ":-")
        for prefix in ORDINARY_PREFIXES)


def _fight_starts(reason: str) -> bool:
    """The decided action is an attack (the registry's ``strikes``): it wakes the floor."""
    return reasons.strikes(reason)


def after_ladder(policy, snapshot, key):
    """The upkeep's dose in place of the decided ordinary action (module docstring), else ``key``.

    Asked with an awake hostile in view or sensed, or when the decided action is an attack
    (coordinator 2026-12-04, n1-c life-229, Angband 88F: the absorbed Powerful Activation at a
    sleeping ストーム・ジャイアント went unhasted, and the next board was the fight with
    『フェミン』's slowing breath at speed -7), or within the pressure window of a wall-digging
    sound (wall_digger_sound ``pressing``, coordinator 2026-12-19, n1-b life-461 88F: 『破壊スル者』,
    on no board, dug toward the unhasted explorer; owner 2026-11-24 「探索中の加速は今のまま（戦闘時
    だけ）」: a wall-digger closing in unseen is a combat warning, not exploration)."""
    reason = policy.last_reason or ""
    if key is None or not _relies_on_doses(policy, snapshot) or not takes_place_of(reason, key):
        return key
    sensed = _awake_hostile(snapshot) or _fight_starts(reason)
    digger = not sensed and wall_digger_sound.pressing(policy, snapshot)
    if not (sensed or digger):
        return key
    last = getattr(policy, MEMORY, None)
    if haste_read.hasted(policy, snapshot):
        recent = (last is not None and last[0] == snapshot.floor_key
                  and snapshot.turn - last[1] < RENEW_GAME_TURNS)
        if last is None or recent or not speed_dose.cast_available(policy, snapshot):
            return key
    dose = speed_dose.key(policy, snapshot, wall_digger_sound.HASTE_REASON if digger else REASON)
    if dose is None:
        return key
    setattr(policy, MEMORY, (snapshot.floor_key, snapshot.turn))
    return dose
