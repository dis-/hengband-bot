"""One Staff of Teleportation carried where blinding casters live, by a character with no other
blind-usable teleport and no blindness protection (supervisor 2026-11-29).

Owner 2026-11-29 (verbatim), on a 40F blindness-resistance gate after n1-b life-421's death:
「盲目耐性の入手率はあまり高くないので、40Fのゲートにするとそれなりの遅延を生じる。一部の強敵に合わせて
ゲートを作ると全体の進行が遅れるので天秤にかけること。」  The supervisor weighed it: no depth row; this
cheap carry answers the failure itself instead (blind => no scroll is read => no escape).

n1-b life-421 (Klackon Magic-Eater CL36, Angband 49F, 2026-11-28 23:26): 『影のジャック』's darkness
storms (BA_DARK 50+4*level+10d10, mspell-damage-calculator.cpp:216-219) blinded it
(effect-player-resist-hurt.cpp:447-453: without resist_blind, resist_dark or the immunity) with 14
Teleportation scrolls in the pack, none readable blind (cmd-read.cpp:37, action-limited.cpp:88-93).

Game (C:/hengband/src):

* a staff is used blind: ObjectUseEntity::check_can_use (object-use/use-execution.cpp:133-140)
  refuses only the time-walk and the stun, do_cmd_use_staff (cmd-item/cmd-usestaff.cpp:309-332)
  nothing else; SV_STAFF_TELEPORTATION is teleport_player 100 (cmd-usestaff.cpp:101-105).
  threat_tiers.blind_teleport_means already uses a carried one, and policy_combat
  ``_teleport_before_heal`` casts it before the heal when an unseen attacker hit the blind player.
* the Magic shop stocks it at random (store/articles-on-sale.cpp:104 ``store_sale_table``, its MAGIC
  list from :410, rows 442-445: four of the list's entries); BaseitemDefinitions.jsonc id 303,
  level 20.

The rule (``applies``): the character's recall depth, or the floor it stands on, is
``BLINDING_DEPTH`` or deeper; it has neither blindness protection (resist_blind, or resist_dark,
which the darkness storm reads, effect-player-resist-hurt.cpp:447-449) nor an absorbed Teleportation
(a Magic-Eater's, me_capability: the other blind-usable means).  Then, as deep_detection_rod:

* the carried staff is kept (``retained_count``, the retention authority: never shelved, sold or
  destroyed);
* with none carried, a Home one is taken out (``home_missing``);
* with none carried or at Home, a shelved one is bought (bm_destruction_fund's "blind-staff"
  row of PRIORITY_WARES, unfunded: only from the gold above the departure resupply).

It is no departure requirement (MAINTAINABILITY 2): without one the character departs as before.
"""

from __future__ import annotations

from hengbot import ability_sources, fundraising_route, me_capability
from hengbot.model import SV_STAFF_TELEPORTATION, TVAL_STAFF

RETENTION_BRANCH = "blind-teleport-staff"
# The first native darkness storms (BA_DARK): Claus Rosenberg L40, 『影のジャック』 L42 (speed +40,
# 1_IN_3), Imhotep L43, King Boo L44, the Depraved monk lich L46; the darkness breaths of
# min(hp/6, 400) (mspell-damage-calculator.cpp:107-109): the Ethereal dragon L41, the Large basilisk
# L42 (lib/edit/MonraceDefinitions.jsonc).
BLINDING_DEPTH = 40
PROTECTIONS = ("resist_blind", "resist_dark")


def is_staff(item) -> bool:
    """An identified Staff of Teleportation."""
    return (getattr(item, "tval", None) == TVAL_STAFF and item.sval == SV_STAFF_TELEPORTATION
            and getattr(item, "aware", False) and getattr(item, "count", 0) > 0)


def protected(snapshot) -> bool:
    """Darkness does not blind the character now (resist_blind or resist_dark worn or innate)."""
    return any(ability_sources.has_ability(snapshot.player, name) for name in PROTECTIONS)


def absorbed(policy, snapshot) -> bool:
    """A Magic-Eater's absorbed Teleportation (the other blind-usable teleport)."""
    return me_capability.has(policy, snapshot, "staff", SV_STAFF_TELEPORTATION)


def applies(policy, snapshot) -> bool:
    """At or below ``BLINDING_DEPTH`` (the recall depth or the floor), unprotected, nothing absorbed."""
    deep = (fundraising_route.recall_depth(snapshot) >= BLINDING_DEPTH
            or (not snapshot.in_town and snapshot.dungeon_level >= BLINDING_DEPTH))
    return deep and not protected(snapshot) and not absorbed(policy, snapshot)


def carried(snapshot):
    """The pack's first Staff of Teleportation stack, or None."""
    return next((item for item in snapshot.inventory if is_staff(item)), None)


def owned(policy, snapshot) -> bool:
    """A staff carried or at Home."""
    home = getattr(policy, "_home_knowledge_items", ()) or ()
    return carried(snapshot) is not None or any(is_staff(item) for item in home)


def purchase_wanted(policy, snapshot) -> bool:
    """bm_destruction_fund's "blind-staff" row: the rule applies and none is owned."""
    return applies(policy, snapshot) and not owned(policy, snapshot)


def retained_count(policy, snapshot, item) -> int:
    """The carried staff stack is kept while the rule applies."""
    return item.count if item is carried(snapshot) and applies(policy, snapshot) else 0


def home_missing(policy, snapshot, item) -> int:
    """1 when ``item`` is the Home staff to take out: the rule applies and none is carried."""
    if not is_staff(item) or not applies(policy, snapshot):
        return 0
    home = [stock for stock in (getattr(policy, "_home_knowledge_items", ()) or ()) if is_staff(stock)]
    if not home or item is not home[0]:
        return 0
    return int(carried(snapshot) is None)
