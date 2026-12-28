"""O3: reserve the birth wand, absorb it safely, and use it at Q34's stands.

``absorb_key`` absorbs whatever the device policy table absorbs on the spot
(me_device_policy.absorb_candidate), the birth Magic Missile wand included, and in town a
Home copy taken out to be absorbed (me_device_policy.town_absorb_candidate, owner 2026-11-19).
"""

from hengbot.model import TVAL_WAND
from hengbot.town_arbiter import claims
from hengbot.magic_eater_devices import (
    PLAYER_CLASS_MAGIC_EATER, is_absorption_device, power_command_refused,
)
from hengbot.me_device_attacks import mark_stale
from hengbot.me_device_policy import KINDS as DEVICE_KINDS, absorb_candidate, town_absorb_candidate
from hengbot.policy_constants import MAGIC_MISSILE_REASON


MAGIC_MISSILE = 15  # sv-definition/sv-wand-types.h
ABSORB_REASON = "magic-eater:absorb"
MISSILE_REASON = MAGIC_MISSILE_REASON


@claims("quest-request")
def absorb_key(policy, snapshot, hostiles):
    player = snapshot.player
    if (snapshot.store is not None or hostiles or player.hungry
            or player.blind or player.confused or player.poisoned or player.cut
            or player.stunned or player.paralyzed or player.hallucinated
            or player.hp < player.max_hp):
        return None
    # The device policy table's absorb_now rows; me_device_policy keeps the
    # conditions.  「その場で取り込む」 is on the floor where the device was
    # found: in town only the birth Magic Missile wand (O3).
    candidate = absorb_candidate(
        policy, snapshot, only=((TVAL_WAND, MAGIC_MISSILE),) if snapshot.in_town else None)
    home_copy = False
    if candidate is None and snapshot.in_town:
        # Owner 2026-11-19 「魔法道具を自宅にため込んでいる。魔道具術師の処理ルールに従って処分」:
        # a Home copy the table absorbs is taken out (item_fate ABSORB) and absorbed here,
        # once no other Home take is in flight.
        candidate = town_absorb_candidate(policy, snapshot)
        if candidate is not None and not policy._home_takes_let_drink(policy._item_signature(candidate)):
            return None
        home_copy = candidate is not None
    if candidate is not None and not is_absorption_device(player.class_id, candidate):
        candidate = None
    if candidate is None:
        return None
    policy.last_reason = ABSORB_REASON
    key = "G" + candidate.slot
    # The absorbed kind gains uses (mind/mind-magic-eater.cpp gain_magic): its displayed list is
    # stale until the game shows it again (me_powers_refresh ``resume_read_key`` reads it on the
    # next board).  n1-b life-438 (Mindflayer Magic-Eater CL1, 2026-12-08 17:53): the lists were
    # read at the birth, before the birth wand (17 uses) was absorbed, and never again; Q34's
    # readiness measured the blows alone (0.86 against 3.5, quest_absorbed_attack).
    mark_stale(policy, {DEVICE_KINDS[candidate.tval]})
    if snapshot.in_town:
        policy._offer_execution(
            key, producer="quest-request", work_id=ABSORB_REASON,
            next_step="home.absorb-home-device" if home_copy else "quest.absorb-birth-wand",
            arguments=(policy._item_signature(candidate),),
            expected_effect="device-absorbed")
    return key


def q34_missile_key(policy, snapshot, profile, target, direction, *, armed=True):
    if profile.quest_id != 34 or snapshot.player.class_id != PLAYER_CLASS_MAGIC_EATER:
        return None
    from hengbot.q34_recharge import recharge_decision

    rest, follow_up = recharge_decision(policy, snapshot, profile, target, armed=armed)
    if rest is not None:
        policy.last_reason = MISSILE_REASON
        return rest
    recheck = follow_up == "recheck"
    # A zero is observed in the power list, never inferred from an inventory
    # wand or decremented speculatively after a failed spell. Permit a throw
    # on this board, then reopen the list after time advances so regeneration
    # is observed rather than estimated.
    empty = getattr(policy, "_q34_empty_magic_board", None)
    board_key = (target.position, snapshot.turn)
    if follow_up == "fallback":
        policy._q34_empty_magic_board = board_key
        return None
    if not recheck and snapshot.magic_eater_wand_charges in {0, -1}:
        empty = board_key
        policy._q34_empty_magic_board = empty
    if (not recheck and empty == board_key) or power_command_refused(snapshot):
        return None
    policy.last_reason = MISSILE_REASON
    policy._quest_strategy_throw_exp[34] = (
        (target.race_id, target.position.y, target.position.x), snapshot.player.exp)
    return "mBp" + direction


def _expect_kill(policy, snapshot, profile, target) -> None:
    """Remember the target and the experience shown before this attack: a gain on the next board
    while the target vanishes is player-visible proof of the kill."""
    policy._quest_strategy_throw_exp[profile.quest_id] = (
        (target.race_id, target.position.y, target.position.x), snapshot.player.exp)


def _q34_spell_key(policy, snapshot, profile, target, torch, direction):
    """A realm caster's attack spell at Q34's stand, when it is worth more per action than the torch
    in hand (realm_attack_spells ``options`` against attack_expectation ``torch_throw``: the success
    rate, the hit chance and the target's immunities); None leaves the turn to the torch.

    n1-b life-473 (Warrior-Mage CL1, 2026-12-28) threw 21 torches at the cloaker without a hit and
    life-474 18 at the first death sword for two, Magic Missile learned and the mana unspent."""
    if profile.quest_id != 34:
        return None
    from hengbot import attack_expectation, realm_attack_spells

    options = realm_attack_spells.options(policy, snapshot, target, direction)
    if not options:
        return None
    thrown = 0 if torch is None else attack_expectation.torch_throw(policy, snapshot, target, torch)
    if (attack_expectation.per_10_game_turns(policy, snapshot, options[0][0])
            <= attack_expectation.per_10_game_turns(policy, snapshot, thrown)):
        return None
    _expect_kill(policy, snapshot, profile, target)
    return options[0][1]()


def planned_throw_key(policy, snapshot, profile, planned_throw, torch, *, suffix):
    """Share the approved stand and kill evidence between missiles, spells and torches."""
    from hengbot.model import Position
    from hengbot.policy_constants import WAIT_KEY
    from hengbot.item_reservation import reserved_item_command

    plan, target_monster = planned_throw
    stand = Position(*plan["stand"])
    if snapshot.player.position != stand:
        step = policy._quest_strategy_route_step(
            snapshot, profile, stand
        )
        if step is None:
            policy.last_reason = (
                "quest:blocked:q34-throw-point-unreachable"
                if profile.quest_id == 34
                else "quest-strategy:throw-point-unreachable"
            )
            return WAIT_KEY
        policy.last_reason = "quest-strategy:approach-throw-point"
        policy._declare_reach(stand)
        return policy._step_toward(snapshot, step)
    magic = q34_missile_key(policy, snapshot, profile, target_monster, suffix,
                            armed=torch is not None)
    if magic is not None:
        return magic
    spell = _q34_spell_key(policy, snapshot, profile, target_monster, torch, suffix)
    if spell is not None:
        return spell
    if torch is not None:
        policy.last_reason = "quest-strategy:throw-torch"
        _expect_kill(policy, snapshot, profile, target_monster)
        return (
            reserved_item_command(policy, snapshot, "throw", torch, suffix=suffix)
        )
    if profile.quest_id == 34:
        from hengbot.q34_recharge import mana_rest_key

        rest = mana_rest_key(policy, snapshot, profile, target_monster)
        if rest is not None:
            return rest
        # Nothing to throw (none carried, none on the stand: the caller's pickup comes first)
        # and no missile, spell or counted rest left (q34_recharge): the quest is given up as the
        # sweep's end gives it up (quest_sweep_end ``give_up_key``, quest_give_up; a failed Q34
        # loses the Ring of Warning only, quest_opening_light).  n1-b life-453 2026-12-11.
        from hengbot import quest_sweep_end
        return quest_sweep_end.give_up_key(policy, snapshot)
    return None
