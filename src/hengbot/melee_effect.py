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

Kills are read by game_messages ``killed`` (every kill line, 「せっかくだから」 and the explosions):
n1-a life-550 (Chaos Warrior Lv34, 2026-12-16, turns 4720769-4720804) killed eight イウォーク with
one blow each, 「イウォークを葬り去った。」, a line this module's own list lacked, so eight kills
became eight blows that did no damage and melee counted nothing for the rest of the life.

The struck monster is read only when it is the one: the blow line names a race, not a monster, so
with several of that name in reach (owner 2026-12-16 「集団の敵の評価がおかしく過剰に逃げを出して
いる」) a blow is not counted.  The candidates are the visible monsters of that name next to the
player on the board before the blow (where they stood when it was struck: a board is sent when the
player's turn comes) and on this board (a monster that moved after it); a blow is counted only
when that is one monster, by its index, and it is on this board.  Without the board before (the
first board of a process), the one visible monster of that name must be next to the player.
"""

from __future__ import annotations

import re

from hengbot import game_messages

FUTILE_LANDED = 8
# (worn weapon names, landed blows that did no damage in a row, the board's reach) -- the reach is
# ((player y, player x), ((index, name, y, x), ...)) of the visible monsters; an older 2-tuple
# record reads as no board before.
RECORD = "_melee_landed_unhurt"
REACH = 1  # a melee blow strikes a monster next to the player (Chebyshev 1)

_LANDED = re.compile(r"^(?P<name>.+?)を攻撃した。$")


def _weapons(snapshot) -> tuple:
    return tuple(item.name for item in snapshot.equipment if item.slot in ("main_hand", "sub_hand"))


def _reach(snapshot) -> tuple:
    player = snapshot.player.position
    return ((player.y, player.x),
            tuple((monster.index, monster.name, monster.position.y, monster.position.x)
                  for monster in snapshot.visible_monsters))


def _beside(reach, name) -> set:
    """The indices of the visible monsters named ``name`` next to the player on ``reach``."""
    (py, px), monsters = reach
    return {index for index, each, y, x in monsters
            if each == name and max(abs(y - py), abs(x - px)) <= REACH}


def _struck(snapshot, before, name):
    """The one visible monster the blows named ``name`` struck, else None (module text)."""
    seen = {monster.index: monster for monster in snapshot.visible_monsters if monster.name == name}
    candidates = _beside(_reach(snapshot), name)
    if before is not None:
        candidates |= _beside(before, name)
    elif len(seen) != 1:
        return None
    if len(candidates) != 1:
        return None
    return seen.get(next(iter(candidates)))


def _resists_all(policy, monster) -> bool:
    """The race holds RES_ALL (attack_expectation ``resists_all``; not imported: it reads here)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    return knowledge is not None and "RES_ALL" in knowledge.flags


def _landed(messages) -> dict:
    landed: dict = {}
    for message in messages:
        if (match := _LANDED.match(game_messages.line_text(message))) is not None:
            landed[match["name"]] = landed.get(match["name"], 0) + game_messages.repeats(message)
    return landed


def observe(policy, snapshot) -> None:
    """Fold this board's landed blows into the record (see the module text)."""
    weapons = _weapons(snapshot)
    record = getattr(policy, RECORD, None)
    count = record[1] if record is not None and record[0] == weapons else 0
    before = record[2] if record is not None and len(record) > 2 else None
    landed = {} if snapshot.player.hallucinated else _landed(snapshot.messages)
    if landed:
        killed = {victim[0] for message in snapshot.messages
                  if (victim := game_messages.killed(message)) is not None}
        for name, blows in landed.items():
            seen = [monster for monster in snapshot.visible_monsters if monster.name == name]
            if name in killed or any(monster.health not in (None, "unhurt") for monster in seen):
                count = 0  # the blows hurt or killed it: the melee works
                break
            struck = _struck(snapshot, before, name)
            if (struck is None or struck.health is None or struck.invulnerable
                    or _resists_all(policy, struck)):
                continue  # not one monster to read, or the game reduces the blows itself
            count += blows
    reach = _reach(snapshot)
    if record != (weapons, count, reach):
        setattr(policy, RECORD, (weapons, count, reach))


def futile(policy, snapshot) -> bool:
    """``FUTILE_LANDED`` landed blows of the worn weapons in a row did no damage."""
    record = getattr(policy, RECORD, None)
    return record is not None and record[0] == _weapons(snapshot) and record[1] >= FUTILE_LANDED
