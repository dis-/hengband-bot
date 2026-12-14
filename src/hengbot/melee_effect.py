"""The measured effect of the character's landed melee blows (n1-c life-238, 2026-12-14).

The melee expectation (attack_expectation ``melee``, the duel and unique fight projection's
``_main_hand_dps``) is the game's arithmetic on the worn weapon.  This module measures what the
blows did: every board names the blows that landed (``<name>を攻撃した。``, mind-ninja.cpp:245
``print_surprise_attack``, ``<xN>`` for N of them) and the visible monster's health band
(bot-json-output.cpp:360 ``monster_health_band``, model ``MonsterState.health``: ``unhurt`` only
while hp >= maxhp, so a blow of 1 damage already leaves it).  A landed blow whose target is still ``unhurt`` on the next board did
no damage.  When ``FUTILE_LANDED`` such blows follow one another with no blow in between hurting or
killing its target, the measured melee is nothing, and ``attack_expectation.blows_cannot_hurt``
answers so for every target: the projections and the strike order read the measured zero
instead of the weapon's arithmetic.

Evidence: n1-c life-238 (Zombie Magic-Eater Lv5-7, ショート・ソード (1d7) with to-dam +3, two
blows, bot-a5b8789e3, 2026-12-14 16:49-16:51).  Its blows landed 54 times on a 汚いイタズラ小僧
(race 1, 1d4 HP) and 44 times on a 貧しげな傭兵 (race 17, 5d8 HP, one 1d10 blow); neither was
ever hurt (the board's band and the screen's health bar stayed full) while the projection counted
18.4 damage an action (strategy_force dps).  The town hunt walked to the mercenary, meleed it from
HP 117 to 43, and the town last stand meleed on to the death.  Why the game dealt no damage is not
known here (not reproduced); the measure does not depend on it.

``FUTILE_LANDED``: a damaging landed blow shows at once; only a monster's regeneration (one tick
every 100 game turns, hpmp/hp-mp-regenerator.cpp regenerate_monsters) can hide it, and eight landed
blows at two an action span four player actions, under one tick.  Life-238 crossed it on the
fourth board of the mercenary's fight (HP 102 of 117) and within its first urchin fight.

The record resets when the worn weapons change (the measure belongs to the weapons the blows were
struck with) and on a landed blow that hurts or kills its target.  Monsters the game says are
invulnerable and RES_ALL races (their damage is divided by 100, attack_expectation
``res_all_landing``) are not measured.
"""

from __future__ import annotations

import re

FUTILE_LANDED = 8
RECORD = "_melee_landed_unhurt"  # (worn weapon names, landed blows that did no damage in a row)

_LANDED = re.compile(r"^(?P<name>.+?)を攻撃した。(?: <x(?P<count>\d+)>)?$")
_KILLED = re.compile(r"^(?P<name>.+?)(?:を倒した。|を殺した。|は死んだ。|を破壊した。|は破壊された。)")


def _weapons(snapshot) -> tuple:
    return tuple(item.name for item in snapshot.equipment if item.slot in ("main_hand", "sub_hand"))


def _resists_all(policy, monster) -> bool:
    """The race holds RES_ALL (attack_expectation ``resists_all``; not imported: it reads here)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return knowledge is not None and "RES_ALL" in knowledge.flags


def _landed(messages) -> dict:
    landed: dict = {}
    for message in messages:
        if (match := _LANDED.match(message)) is not None:
            landed[match["name"]] = landed.get(match["name"], 0) + int(match["count"] or 1)
    return landed


def observe(policy, snapshot) -> None:
    """Fold this board's landed blows into the record (see the module text)."""
    weapons = _weapons(snapshot)
    record = getattr(policy, RECORD, None)
    count = record[1] if record is not None and record[0] == weapons else 0
    landed = {} if snapshot.player.hallucinated else _landed(snapshot.messages)
    if landed:
        killed = {match["name"] for message in snapshot.messages
                  if (match := _KILLED.match(message)) is not None}
        for name, blows in landed.items():
            seen = [monster for monster in snapshot.visible_monsters if monster.name == name]
            if name in killed or any(monster.health not in (None, "unhurt") for monster in seen):
                count = 0  # the blows hurt or killed it: the melee works
                break
            if not seen or any(
                    monster.health is None or monster.invulnerable
                    or _resists_all(policy, monster)
                    for monster in seen):
                continue  # nothing to read the blows from, or the game reduces them itself
            count += blows
    if record != (weapons, count):
        setattr(policy, RECORD, (weapons, count))


def futile(policy, snapshot) -> bool:
    """``FUTILE_LANDED`` landed blows of the worn weapons in a row did no damage."""
    record = getattr(policy, RECORD, None)
    return record is not None and record[0] == _weapons(snapshot) and record[1] >= FUTILE_LANDED
