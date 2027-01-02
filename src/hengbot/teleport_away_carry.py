"""One Teleport Other device carried by every character but the Magic-Eater (owner 2026-11-14).

Owner 2026-11-14, verbatim: 「1本持ち歩く」 -- the answer to n1-a life-522's death (warrior Lv40,
鉄獄49階, 2026-11-14 19:35): beside 魔王『マレキス』 (a teleport follower, teleport_follower) the
emergency ladder's answer after *Destruction* is Teleport Other (``teleport_follower.away_key``),
and the character had none on it: its Rod of Teleport Other and two Wands of Teleport Other
(24 charges) were on the Home shelf, the rod shelved by the bot itself (2026-11-13 08:32: a rod
is no charged wand or staff, so the idle-item rule, policy_home ``_idle_deposit_protected``,
let the deposit take it).

The rule, through the carry tables every keeper already reads (no special case):

* ``carried_device``: the device the pack keeps -- the one whose actual success (``success``, the
  worn loadout's device skill) is the highest, a rod first on a tie (it recharges; the rods of one
  kind stack), then the most charges.  Owner 2026-11-16 (n1-a life-528, a Lv41 warrior at device
  skill 33 carried the rod, 3%, with seven wands, 85%, on the Home shelf), verbatim
  「実際の成功率が高い方」.
  The retention authority (policy_home ``_retention_reservation_baseline_detail``) reserves of
  that stack ``CARRY_RODS`` rods (a wand stack whole) under ``RETENTION_BRANCH``, so no deposit,
  sale or destruction selector picks them: the carried rod is never shelved.  The rods past it
  are surplus, sold by the weight relief (2026-12-11, ``CARRY_RODS``).
* ``home_missing``: the Home item to take out (policy_home ``_home_procurement_batch_member`` /
  policy_supply ``_procurement_missing_amount``, the Home catalogue shortage binder): the Home
  device ``_best`` picks while the pack keeps none or one ``_best`` ranks below it.  Nothing is
  bought for it (the owner asked to carry one, not to buy one).
* ``usable``: a device below ``USABLE_MIN_SUCCESS`` is no Teleport Other means (owner 2026-11-16
  「成功率50%未満は使える手に数えない」); teleport_follower reads it for every carried aim.
* An empty Wand of Teleport Other the Tower's recharge-all fills (``rechargeable``: Morivant listed,
  wand_tower_recharge's trip) is one of the devices ranked, at the success it has once recharged
  (a wand's success is the skill's against the kind's level, whatever its charges); of two
  devices of one success and kind, the ready one first.  While the kept device is such a wand
  (``recharge_due``) the Tower's trip fills it (wand_tower_recharge ``short``) and the best ready
  device is kept beside it (``retained_count``).  n1-a life-531 (Lv50 Warrior, device skill 42,
  2026-11-22) carried the Rod of Teleport Other at 26% (below the 50%, so no means) while thirteen
  empty Wands of Teleport Other (91% once recharged) stayed on the Home shelf: a wand with no
  charge was no device here, so nothing took one out, and the visit's Tower trip (for the Stone to
  Mud wand, 13:39) recharged the pack without it.

The Magic-Eater is outside the rule: its devices are the absorption's (me_device_policy,
item_use_route), and the absorbed Teleport Other is cast first (teleport_follower.ABSORBED).
"""

from __future__ import annotations

from hengbot import destruction_means, morivant_tower
from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
from hengbot.model import SV_ROD_TELEPORT_AWAY, SV_WAND_TELEPORT_AWAY, TVAL_ROD, TVAL_WAND

RETENTION_BRANCH = "away-device-carry"
# The rods of the kept stack the retention keeps: the owner's 「1本」.  A rod stack of N zaps N times
# a recharge (inventory/recharge-processor.cpp:81-100: each charging rod of a stack takes one off the
# stack's timeout a turn), so the rods past one were extra zaps nobody asked for, and the whole stack
# kept was a hoard: n1-a life-546 (Rogue Lv50) carried 1 rod on 2026-11-30 and 44 (66.0 lb) on
# 2026-12-11, every one picked up on the Mountain 45F dives and none sellable (the stack reserved
# whole), at 332.4 lb of a 185.0 lb limit (3 speed).  Its realm's Teleport Other spell answered
# the threats meanwhile (realm-spell:unbeatable-in-range:teleport-away).  The rods past it are
# surplus: the weight relief sells them (item_fate, policy_home ``_overweight_surplus_candidates``).
CARRY_RODS = 1
# BaseitemDefinitions.jsonc: Rod of Teleport Other id 364 level 45, Wand id 285 level 20.
LEVELS = {TVAL_ROD: 45, TVAL_WAND: 20}
USABLE_MIN_SUCCESS = 50.0


def applies(snapshot) -> bool:
    return snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER


def is_device(item) -> bool:
    """An identified Rod of Teleport Other, or a charged identified Wand of Teleport Other."""
    if not getattr(item, "aware", False) or getattr(item, "count", 0) <= 0:
        return False
    if item.tval == TVAL_ROD:
        return item.sval == SV_ROD_TELEPORT_AWAY
    return item.tval == TVAL_WAND and item.sval == SV_WAND_TELEPORT_AWAY and item.charges > 0


def rechargeable(snapshot, item) -> bool:
    """An identified Wand of Teleport Other with no charge that the Tower's recharge-all fills
    (morivant_tower.charges_after_recharge), Morivant listed (wand_tower_recharge's trip)."""
    return (getattr(item, "aware", False) and getattr(item, "known", False)
            and getattr(item, "count", 0) > 0
            and item.tval == TVAL_WAND and item.sval == SV_WAND_TELEPORT_AWAY and item.charges <= 0
            and morivant_tower.morivant_unlocked(snapshot)
            and morivant_tower.charges_after_recharge(item) > item.charges)


def candidate(snapshot, item) -> bool:
    """A device ``_best`` ranks: a ready one (``is_device``) or a ``rechargeable`` wand."""
    return is_device(item) or rechargeable(snapshot, item)


def success(player, item) -> float:
    """The device's actual success percent (destruction_means.device_success)."""
    return destruction_means.device_success(
        player, "rod" if item.tval == TVAL_ROD else "wand", LEVELS[item.tval])


def usable(player, item) -> bool:
    """A Teleport Other device that counts as a means (``USABLE_MIN_SUCCESS``)."""
    return success(player, item) >= USABLE_MIN_SUCCESS


def _rank(player, item) -> tuple:
    ready = is_device(item)
    return (success(player, item), item.tval == TVAL_ROD, ready,
            item.charges if ready else morivant_tower.charges_after_recharge(item))


def _best(items, snapshot, *, ready_only: bool = False):
    """The highest actual success, a rod on a tie, a ready device on a tie, then the most charges
    (an empty wand's once recharged); the earliest on a tie."""
    devices = [item for item in items
               if (is_device(item) if ready_only else candidate(snapshot, item))]
    return max(devices, key=lambda item: _rank(snapshot.player, item), default=None)


def carried_device(snapshot):
    """The pack's kept Teleport Other device (``_best``), or None."""
    return _best(snapshot.inventory, snapshot) if applies(snapshot) else None


def recharge_due(snapshot):
    """The kept device when it is an empty wand the Tower's trip fills (``rechargeable``)."""
    kept = carried_device(snapshot)
    return kept if kept is not None and not is_device(kept) else None


def retained_count(snapshot, item) -> int:
    """The count the retention keeps of ``item``: of the ``carried_device`` stack, and while that
    is an empty wand (``recharge_due``) of the best ready device's stack too, ``CARRY_RODS`` of a
    rod stack and the whole of a wand stack (its charges are the stack's); else 0."""
    if not candidate(snapshot, item):
        return 0   # ``_best`` ranks no other; the retention asks this of every stack
    best = carried_device(snapshot)
    kept = (best is item or (best is not None and recharge_due(snapshot) is not None
                             and _best(snapshot.inventory, snapshot, ready_only=True) is item))
    if not kept:
        return 0
    return min(item.count, CARRY_RODS) if item.tval == TVAL_ROD else item.count


def home_missing(policy, snapshot, item) -> int:
    """1 when ``item`` (a Home shelf item) is the device to take out, else 0."""
    if not applies(snapshot) or not candidate(snapshot, item):
        return 0
    home = [stock for stock in policy._home_knowledge_items if candidate(snapshot, stock)]
    if item is not _best(home, snapshot):
        return 0
    have = carried_device(snapshot)
    if have is None or _rank(snapshot.player, have)[:3] < _rank(snapshot.player, item)[:3]:
        return 1
    return 0
