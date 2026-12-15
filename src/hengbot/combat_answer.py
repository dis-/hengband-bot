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


def _stray_digger_off(strike: _Strike) -> Answer | None:
    """A digger left in the off hand beside a main-hand weapon comes off before any blow.

    Two melee weapons in the hands put the two-weapon penalty on every blow
    (player-status.cpp calc_double_weapon_penalty: 100 - skill_exp[TWO_WEAPON] / 160 - (130 -
    weight) / 8 off the to-hit), and a digger is a melee weapon there.  The contact re-arm of a
    mining run (``_restore_mining_combat_hand_key``) wields the weapon into the main hand on one
    board and takes the off-hand digger off on the next; a survival rung that took that next
    board struck with the penalty on.  n1-a life-548 (2026-12-15 14:13, Lv1 Chaos Warrior, Yeek
    cave 1F, to-hit (-73,+2)): 'wga' put the broad sword beside the shovel, then
    emergency:cornered-attack missed a 2d2 HP insect swarm on five boards, HP 41 -> 0.
    The takeoff is the restore's own (one turn); the blow follows on the next board."""
    if mining_loadout.stray_off_hand_digger(strike.snapshot) is None:
        return None
    key = strike.policy._restore_mining_combat_hand_key(
        strike.snapshot, STRAY_DIGGER_REASON, goal=mining_loadout.ROLLBACK_GOAL)
    return None if key is None else Answer(key)


# The reason of ``_stray_digger_off``'s takeoff (the contact re-arm's own reason).
STRAY_DIGGER_REASON = "melee:restore-weapon"


def _melee(strike: _Strike) -> Answer:
    strike.policy.last_reason = strike.reason
    if strike.blow is not None:
        return Answer(strike.blow(strike.target))
    return Answer(direct_blow(strike.policy, strike.snapshot, strike.target))


# The answers in their order while the game allows a blow; melee always answers.
_MELEE_OPEN = (_ranged_first, _stray_digger_off, _melee)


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
