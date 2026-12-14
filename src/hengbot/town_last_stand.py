"""Fight an adjacent town attacker when nothing else is carried (#47, 死2).

USER DECISION 2026-10-31: 「店の中では時間経過しないので逃げ込む行動に意味は
ない。本当に物資がなく、街の敵にも勝てないくらい弱いなら先はないので諦めて
戦闘を試みる。」

In town, with no healing potion and no escape scroll carried, a step away from
an adjacent attacker only donates its next blows: n1-c life-056 (2026-10-31)
fled a step from a Scruffy-looking horse, walked back, and fled again until it
died.  The flee rungs ask this module first and attack instead.  The hunt
itself never walks toward a monster it cannot beat
(``TownMixin._town_monster_unbeatable``).

D55 (n1-c life-077, 2026-11-01 03:25): the stand is the town fight of the
owner rule 2026-10-31 「近接以外の攻撃手段も街で使う」, so it answers with the
Magic-Eater's ranged order first (``me_ranged_first``) and melees only when
that order has nothing.  The Lv8 Magic-Eater, cornered by 見習戦士 with its
teleport scrolls spent, meleed at to-hit -63 and missed every blow until it
died, carrying the absorbed Magic Missile and sixteen spare lit torches.
"""

from __future__ import annotations

from hengbot import attack_expectation, combat_answer, me_ranged_first


def target(policy, snapshot, hostiles):
    """The adjacent attacker to fight instead of a bare flee step, or None."""
    player = snapshot.player
    if (
        # Only the emitter's town flag: the surface wilderness shares the
        # town's floor key and is not covered by the decision.
        snapshot.town_flag is not True
        or snapshot.dungeon_level != 0
        or player.afraid
        or not policy._can_fight_in_dungeon(0)
        or policy._find_heal_potion(snapshot) is not None
        or policy._escape_scroll(snapshot) is not None
    ):
        return None
    adjacent = [
        monster for monster in hostiles
        if player.position.distance_to(monster.position) <= 1
    ]
    return policy._weakest(adjacent) if adjacent else None


def key(policy, snapshot, hostiles, reason: str) -> str | None:
    """Fight that attacker: the ranged order first, else melee.

    A blow that does nothing (attack_expectation ``blows_cannot_hurt``, the measured zero of
    melee_effect among them) is no fight: the ranged order alone answers, else None and the
    flee rung's step goes on.  n1-c life-238 (2026-12-14 16:51, Lv7, HP 43 of 117): 20 more
    blows at a 貧しげな傭兵 its 44 landed blows had never hurt, to the death."""
    monster = target(policy, snapshot, hostiles)
    if monster is None:
        return None
    if attack_expectation.blows_cannot_hurt(policy, snapshot, monster):
        return me_ranged_first.melee_refused_key(policy, snapshot, [monster])
    return combat_answer.strike_key(policy, snapshot, monster, reason)


def fights_beside(policy, snapshot) -> bool:
    """A hostile beside the player that the town-fight rules fight: one the character
    can beat (the hunt's own test), or any attacker when nothing else is carried.
    A friendly is no hostile here, so 「勝てない時は攻撃しない」 is untouched."""
    player = snapshot.player
    adjacent = [monster for monster in snapshot.visible_monsters
                if monster.hostile and not monster.pet
                and player.position.distance_to(monster.position) <= 1]
    return bool(adjacent) and (
        any(not policy._town_monster_unbeatable(snapshot, monster) for monster in adjacent)
        or target(policy, snapshot, adjacent) is not None)
