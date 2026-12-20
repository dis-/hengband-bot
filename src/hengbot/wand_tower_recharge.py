"""Recharge the carried Stone to Mud wands at Morivant's Tower when gold allows (owner 2026-11-10).

Owner 2026-11-10, verbatim (the Anaguma stock answer, docs/anaguma-design.md section 9):
「資金に余裕があるとき魔法棒を塔でチャージする」.  The pocket (anaguma) spends one charge per
cell, four to eight against an animal pack; no wand is bought for it.

Who: a character that is not a Magic-Eater (its staff sequence already charges a carried
Stone to Mud wand to its maximum and absorbs it, me_staff_sequence "Extras"), carrying an
identified Stone to Mud wand that the Tower's recharge-all would fill (``short``:
morivant_tower.charges_after_recharge above the shown charges), or carrying as its one Teleport
Other device an empty Wand of Teleport Other (teleport_away_carry.recharge_due, owner 2026-11-14
「1本持ち歩く」 and 2026-11-16 「実際の成功率が高い方」: n1-a life-531's thirteen empty wands, 91%
once recharged against its rod's 26%), or carrying a Staff of *Destruction* the recharge adds
uses to while the owned charged staves are short of the uses wanted (owner 2026-11-28
「盗賊が破壊の杖をチャージして使い回せるようにして」, destruction_means ``recharge_short``: a
character using the staff as the item; the Magic-Eater absorbs it).  The Q2 Tower trip
(q2_tower_recharge) keeps its own errand while it applies.

The staves: the Home's empty ones are taken out for this stay's trip (policy_home's catalogue
take, destruction_means ``home_recharge_take``), the carried ones are kept in the pack for it
(``retained_for_recharge``), and while the trip covers the shortage no staff is bought for it
(``recharge_covers``: the Black Market's staff row and the departure's *Destruction* rung).  The
Tower's 'a' never fails (building-recharger.cpp building_recharge_all) and costs 750 gold a charge
(3750 an empty staff, against 70272-77196 for a 3-4 charge staff at n1-a life-545's Black Market);
a Scroll of Recharging would blow an empty staff up one read in 12 (magic-item-recharger.cpp), so
none is carried.

「資金に余裕」: after the trip -- the inn's fares to Morivant and back and the Tower's
whole-pack price (morivant_tower.expedition_cost) -- the gold still covers the same reserve
as the other optional spending (armor_smith.gold_line's: the full departure resupply and an
open gold target).  It never starts a fundraising run, and it never reads rumours: Morivant
must already be listed (the Q2 trip and the Magic-Eater sequence unlock it).

When and how, as the armour smith's errand (armor_smith): it starts at the recall read
(policy_town ``_town_special_key``), once per stay in town; while the trip is under way it is
the town's owner (``trip_key``, policy_quest).  The legs are the inn's teleport
(``_town_teleport_key``); at Morivant the Tower of Sorcery's 'a' recharges the whole pack
(lib/edit/towns/03_Morivant.jsonc building 8, market/building-recharger.cpp
building_recharge_all; observed_input answers its question, morivant_tower.RECHARGE_ALL_REASONS),
then the inn takes the player back to the town the trip started from.  Any leg that cannot go
on ends the errand for the stay and the read goes on: never a stop.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from hengbot import armor_smith, morivant_tower, teleport_away_carry
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.model import SV_WAND_STONE_TO_MUD, TVAL_WAND
from hengbot.policy_constants import MORIVANT_TOWN_ID, TOWN_TELEPORT_COST
from hengbot.protocol import PROTOCOL_LEGACY, PROTOCOL_SCREEN_PARITY

REASON = "town:wand-recharge:"
RECHARGE_REASON = REASON + "recharge-all"
APPROACH_REASON = REASON + "approach"
TRAVEL_REASON = REASON + "travel"
RETURN_REASON = REASON + "return"
PRODUCER = "cross-town"  # the claim family of every key of this owner
ATTEMPT_LIMIT = 2


@dataclass
class WandRechargeStay:
    """This stay in town's facts: the inn's hops stay in it, a dungeon floor ends it."""
    origin: int | None = None   # the town the trip started from: the trip is under way
    away: bool = False          # the trip has left ``origin``
    travelled: bool = False     # the stay's one trip has started
    recharged: bool = False     # the Tower's 'a' filled the wands
    closed: bool = False        # a leg failed: the read goes on
    attempts: int = 0
    progress: tuple | None = None
    positions: dict = field(default_factory=dict)


def state(policy) -> WandRechargeStay:
    record = getattr(policy, "_wand_recharge_stay", None)
    if record is None:
        record = policy._wand_recharge_stay = WandRechargeStay()
    return record


def observe(policy, snapshot) -> None:
    """Every decision: a dungeon floor ends the stay; a town board away from the town the trip
    started from marks the trip away, whichever owner's key took it there (armor_smith
    ``mark_away``; ``_errand_key`` ends the trip once it is back, so the stay's one trip is never
    started again).

    Supervisor 2026-12-20 (n1a-550-town-alternation-1220): n1-a life-550 (Lv49, 20:13-20:14) took
    the inn to Morivant for its wands; there the Zul trip's look at the Black Market and the fixed
    quest's prepare-return (its plain way back to the Outpost) answered before the trip's own key,
    which alone marked it away, so back home the trip read as not yet left and took the inn again:
    500 gold a leg, six rounds, until town:blocked:stage-deadline:buy."""
    if snapshot.floor_key[1] > 0:
        policy._wand_recharge_stay = None
        return
    armor_smith.mark_away(getattr(policy, "_wand_recharge_stay", None), policy, snapshot)


def holds_town(policy, snapshot) -> bool:
    """The stay's trip holds the town it travelled to (armor_smith ``away_from_origin``): the
    owners whose plain way back answers "not in the base town" wait for it (policy_town
    ``_cross_town_trip_holds_town``)."""
    return armor_smith.away_from_origin(getattr(policy, "_wand_recharge_stay", None),
                                        policy, snapshot)


# The trip that came back without the recharge (supervisor 2026-12-20, town-errand-trips-1220):
# (the short items' names and charges, the gold) of that trip.  A new trip starts only when one of
# them changed: other items, or more gold.
ABANDONED = "_wand_recharge_abandoned"


def _abandon_key(policy, snapshot) -> tuple:
    return (tuple(sorted((item.name, item.charges) for item in short(snapshot, policy))),
            snapshot.player.gold)


def _abandoned_unchanged(policy, snapshot) -> bool:
    """The last trip came back without the recharge and neither the items nor more gold changed."""
    held = getattr(policy, ABANDONED, None)
    if held is None:
        return False
    items, gold = _abandon_key(policy, snapshot)
    return items == held[0] and gold <= held[1]


def short(snapshot, policy=None) -> list:
    """The identified Stone to Mud wands the Tower's recharge-all would fill, the carried
    Teleport Other wand with no charge (teleport_away_carry.recharge_due) and, with ``policy``,
    the carried *Destruction* staves a recharge adds wanted uses to (destruction_means
    ``retained_for_recharge``)."""
    wands = [item for item in snapshot.inventory
             if item.tval == TVAL_WAND and item.sval == SV_WAND_STONE_TO_MUD and item.aware
             and item.known and morivant_tower.charges_after_recharge(item) > item.charges]
    away = teleport_away_carry.recharge_due(snapshot)
    if away is not None:
        wands.append(away)
    if policy is not None:
        from hengbot import destruction_means
        means = destruction_means.Means(policy, snapshot)
        wands.extend(item for item in snapshot.inventory if means.retained_for_recharge(item))
    return wands


def _trip_possible(policy, snapshot) -> bool:
    if (snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
            or getattr(snapshot, "protocol_version", PROTOCOL_LEGACY) < PROTOCOL_SCREEN_PARITY
            or not morivant_tower.morivant_unlocked(snapshot)):
        return False
    from hengbot import q2_tower_recharge
    return not q2_tower_recharge.applies(policy, snapshot)


def applies(policy, snapshot) -> bool:
    return bool(short(snapshot, policy)) and _trip_possible(policy, snapshot)


def staff_trip_open(policy, snapshot) -> bool:
    """The stay's trip can still recharge a *Destruction* staff: in town, the trip possible and
    not yet run or closed this stay (destruction_means ``recharge_open``)."""
    if not snapshot.in_town or not _trip_possible(policy, snapshot):
        return False
    record = state(policy)
    return not record.closed and not record.recharged and (
        not record.travelled or record.origin is not None)


def _fares(policy, snapshot) -> int:
    """The inn's fares of the trip from here (none at Morivant itself)."""
    return 0 if policy._effective_town_id(snapshot) == MORIVANT_TOWN_ID else 2


def spare(policy, snapshot, fares: int, extra: int = 0) -> bool:
    """「資金に余裕」: the trip leaves the optional-spending reserve in hand.  ``extra``: the
    price of what is still to be taken to the Tower (the Home's *Destruction* staves)."""
    reserve = policy._full_departure_resupply_reserve(snapshot)
    if reserve is None:
        return False
    target = getattr(policy, "_supply_stockout_gold_target", None) or 0
    cost = morivant_tower.recharge_cost(snapshot) + fares * TOWN_TELEPORT_COST + extra
    return snapshot.player.gold - cost >= max(reserve, target)


def staff_trip_spare(policy, snapshot, extra: int) -> bool:
    """``spare`` of the trip from here with ``extra`` gold of Home staves still to take."""
    return spare(policy, snapshot, _fares(policy, snapshot), extra)


def _close(record) -> None:
    record.closed = True
    record.origin = None


def _leg_key(policy, snapshot, record, destination: int, reason: str) -> str | None:
    if armor_smith.no_progress(record, snapshot):
        return _close(record)
    key = policy._town_teleport_key(snapshot, destination, producer=PRODUCER, reason=reason)
    return key if key is not None else _close(record)


def _recharge_key(policy, snapshot, record) -> str | None:
    if not short(snapshot, policy):
        record.recharged = True
        return None
    if record.attempts >= ATTEMPT_LIMIT or armor_smith.no_progress(record, snapshot):
        return _close(record)
    step, enters = morivant_tower.building_step(
        policy, snapshot, morivant_tower.TOWER_OF_SORCERY, family=PRODUCER)
    if step is None:
        return _close(record)
    if not enters:
        key = morivant_tower.approach_key(
            policy, snapshot, morivant_tower.TOWER_OF_SORCERY, step, APPROACH_REASON)
        return key if key is not None else _close(record)
    record.attempts += 1
    policy.last_reason = RECHARGE_REASON
    return policy._step_toward(snapshot, step, tail=morivant_tower.RECHARGE_ALL_TAIL)


def _errand_key(policy, snapshot, record) -> str | None:
    town = policy._effective_town_id(snapshot)
    if record.origin is not None:
        if town != record.origin:
            record.away = True
        if town == MORIVANT_TOWN_ID and not record.recharged:
            key = _recharge_key(policy, snapshot, record)
            if key is not None or record.closed:
                return key
        if town == MORIVANT_TOWN_ID and record.origin != MORIVANT_TOWN_ID:
            return _leg_key(policy, snapshot, record, record.origin, RETURN_REASON)
        if town == record.origin and (record.away or record.recharged):
            record.origin = None  # back where the trip started
            # Back without the recharge: not started again until something changed.
            setattr(policy, ABANDONED, None if record.recharged else _abandon_key(policy, snapshot))
            return None
        # The walk to the inn takes many boards; each asks the leg again.
        return _leg_key(policy, snapshot, record, MORIVANT_TOWN_ID, TRAVEL_REASON)
    if record.travelled or not applies(policy, snapshot) or _abandoned_unchanged(policy, snapshot):
        return None
    if town == MORIVANT_TOWN_ID:
        if not spare(policy, snapshot, 0):
            return None
        record.origin, record.travelled = town, True
        return _recharge_key(policy, snapshot, record)
    if not spare(policy, snapshot, 2):
        return None
    key = _leg_key(policy, snapshot, record, MORIVANT_TOWN_ID, TRAVEL_REASON)
    if key is not None:
        record.origin, record.travelled = town, True
    return key


def trip_key(policy, snapshot) -> str | None:
    """While the trip is under way this owner holds the town's board."""
    record = state(policy)
    if record.origin is None or record.closed or not armor_smith.board_allows(policy, snapshot):
        return None
    return _errand_key(policy, snapshot, record)


def town_key(policy, snapshot) -> str | None:
    """At the recall read: the next key of the errand, or None for the read."""
    record = state(policy)
    if record.closed or not armor_smith.board_allows(policy, snapshot):
        return None
    return _errand_key(policy, snapshot, record)


def staff_departure_key(policy, snapshot) -> str | None:
    """At the town end's forced departure read (policy_town ``_town_blocked_key``): ``town_key``
    only while the trip recharges a *Destruction* staff (destruction_means ``recharge_planned``).

    n1-a life-546 (2026-12-13 05:25-06:05): every visit ended in the forced departure, which never
    asked this errand, and the emptied staff rode 12 Mountain 45F dives with 16.2M gold.  The wands'
    own trip (Stone to Mud, Teleport Other) stays the ordinary read's: before the Black Market tour
    of a character with no staff it would take the board from the staff's purchase (owner
    2026-12-11; tests/test_n1a_546_staff_acquire_1211_recorded.py).  The trip, once started,
    recharges the whole pack, wands included."""
    from hengbot import destruction_means

    if not destruction_means.Means(policy, snapshot).recharge_planned:
        return None
    return town_key(policy, snapshot)
