"""The answer beside a hostile, in one order.

Every rung that may hit an adjacent hostile asks ``adjacent_attack``; a rung
holding a target of its own asks ``strike_key``.  ``_MELEE_OPEN`` is the order
of answers while the game allows a blow: a new answer before melee is one row
there.  While the game refuses the blow, a carried Potion of Heroism answers a
refusing fear first (heroism_potion.afraid_key, owner 2026-11-11); else
``me_ranged_first.melee_refused_key`` owns the answer (fear and a NO_MELEE
dungeon refuse melee only), as it does
beside hostiles no worn weapon can hurt (attack_expectation.blows_cannot_hurt).

A rung declares only what differs: the reason of its blow, how the blow is sent
(a town producer entry or a walking step instead of ``direct_blow``) and what an
engagement completes.  The rung's own survival order stays in the rung: what it
asks before this answer is its ladder, not part of the answer.

``unseen_attacker_key`` is the same idea for the attacker the player cannot see.
"""

from __future__ import annotations

from typing import Callable, NamedTuple

from hengbot import attack_expectation, blind_strike, heroism_potion, me_ranged_first, mining_loadout


class Answer(NamedTuple):
    """The rung's answer.  ``key`` None is still an answer: a town hold refused
    the blow, and the rung returns that None instead of going on down its ladder."""

    key: str | None


class _Strike(NamedTuple):
    policy: object
    snapshot: object
    target: object
    reason: str
    blow: Callable | None


def direct_blow(policy, snapshot, target) -> str:
    """The melee blow at an adjacent ``target``; the caller holds the gates."""
    return policy._direction_key(snapshot.player.position, target.position)


def _ranged_first(strike: _Strike) -> Answer | None:
    key = me_ranged_first.attack_key(strike.policy, strike.snapshot, strike.target)
    return None if key is None else Answer(key)


def _digger_off(strike: _Strike) -> Answer | None:
    """A digger worn in a weapon hand goes back to the combat loadout before any blow.

    Two melee weapons in the hands put the two-weapon penalty on every blow
    (player-status.cpp calc_double_weapon_penalty: 100 - skill_exp[TWO_WEAPON] / 160 - (130 -
    weight) / 8 off the to-hit), and a digger is a melee weapon there; a shovel's own blow is
    1d2.  The mining loadout wears a digger in each hand (calc_skill_dig sums both hands'
    TUNNEL pval * 20 and weight / 10).  The re-arm (``_restore_mining_combat_hand_key``: the
    main hand's weapon back, then the off-hand digger off, one per board) answers first whenever
    it has a step, on every rung's blow.  The contact re-arm of the mining rungs waited
    MINING_COMBAT_CONTACT_LIMIT contacts and the survival rungs never asked it:
    n1-a life-548 (2026-12-15 14:13, Lv1 Chaos Warrior, Yeek cave 1F, to-hit (-73,+2)): 'wga' put
    the broad sword beside the shovel, then emergency:cornered-attack missed a 2d2 HP insect
    swarm on five boards, HP 41 -> 0.  n1-a life-549 (16:20, the same character class and floor):
    a shovel in each hand and the broad sword in the pack, emergency:cornered-attack swung nine
    times at 巨大ハツカネズミ, every blow missed, HP 51 -> 0.  With no weapon carried the restore
    has no step and the blow goes on."""
    if not any((worn := mining_loadout.worn_in_slot(strike.snapshot, slot)) is not None
               and worn.is_digging_tool for slot in mining_loadout.HANDS):
        return None
    key = strike.policy._restore_mining_combat_hand_key(
        strike.snapshot, DIGGER_OFF_REASON, goal=mining_loadout.ROLLBACK_GOAL)
    return None if key is None else Answer(key)


# The reason of ``_digger_off``'s re-arm (the contact re-arm's own reason).
DIGGER_OFF_REASON = "melee:restore-weapon"


def _melee(strike: _Strike) -> Answer:
    strike.policy.last_reason = strike.reason
    if strike.blow is not None:
        return Answer(strike.blow(strike.target))
    return Answer(direct_blow(strike.policy, strike.snapshot, strike.target))


# The blow's exit: what the hands hold is answered before any blow leaves (``armed_blow_key``).
_BLOW = (_digger_off, _melee)

# The answers in their order while the game allows a blow; melee always answers.
_MELEE_OPEN = (_ranged_first, *_BLOW)


def armed_blow_key(policy, snapshot, target, reason: str, blow: Callable | None = None) -> str:
    """The one exit of every melee blow a rung sends itself, without ``strike_key``'s ranged-first
    answer: the re-arm (``_digger_off``) while a digger is in a weapon hand, else the blow under
    ``reason``.  ``blow`` takes ``target`` (a monster, or the cell an unseen strike aims at) and
    sends it; default ``direct_blow``.  The caller holds the gates (fear, NO_MELEE).
    scripts/melee_site_lint.py fails a blow composed outside this module or a ``blow=`` lambda:
    n1-a life-548/549 (2026-12-15) died swinging shovels on rungs whose blow bypassed the re-arm."""
    strike = _Strike(policy, snapshot, target, reason, blow)
    return next(answer.key for provider in _BLOW
                if (answer := provider(strike)) is not None)


def strike_key(policy, snapshot, target, reason: str, blow: Callable | None = None) -> str | None:
    """``target``'s answer in the fixed order; the caller holds the gates."""
    strike = _Strike(policy, snapshot, target, reason, blow)
    return next(answer.key for provider in _MELEE_OPEN
                if (answer := provider(strike)) is not None)


def adjacent_attack(policy, snapshot, adjacent, reason: str, *,
                    blow: Callable | None = None,
                    on_engage: Callable[[], object] | None = None) -> Answer | None:
    """The answer to the weakest of ``adjacent``; None leaves the board to the rung.

    ``blow`` takes the target and sends the melee blow, ``on_engage`` runs before
    the first answer of a fight the game allows."""
    if not adjacent:
        return None
    if attack_expectation.melee_answers_none_of(policy, snapshot, adjacent):
        # Owner 2026-11-11 「恐怖になって殴れなくなった時に飲む」: the Potion of Heroism ends the
        # fear that refuses the blow, before any other answer.
        key = heroism_potion.afraid_key(policy, snapshot, adjacent)
        if key is not None:
            return Answer(key)
        key = me_ranged_first.melee_refused_key(policy, snapshot, adjacent)
        return None if key is None else Answer(key)
    if on_engage is not None:
        on_engage()
    hurtable = [monster for monster in adjacent
                if not attack_expectation.blows_cannot_hurt(policy, snapshot, monster)]
    return Answer(strike_key(policy, snapshot, policy._weakest(hurtable), reason, blow))


def unseen_attacker_key(policy, snapshot, speed: Callable, last: Callable[[], str | None]) -> str | None:
    """A survival ladder's answer to an attacker it cannot see: the rung's Speed
    dose, the blind strike at the remembered cell, then the rung's last answer."""
    key = speed(policy, snapshot)
    if key is None:
        key = blind_strike.emergency_key(policy, snapshot)
    return last() if key is None else key
