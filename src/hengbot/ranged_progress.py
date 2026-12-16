"""Two answers about a ranged fight held from one cell.

``shot_landed``: is the repeated shot making progress?  The board's messages are the new ones
only, so they report what the previous decision's shot did.  A shot that found its mark prints
exec_shoot's line (combat/shoot.cpp:747/755, and a throw object-use/throw-execution.cpp:479):
「{ammo}が{monster}に命中した。」 / "The {ammo} hits {monster}.", or for an unseen monster
「{ammo}が敵を捕捉した。」 / "The {ammo} finds a mark."  A bolt that stops on a wall or on glass, or
misses, prints none of them.  The driver's cell window (cli ``_cell_loop_guard_applies``) reads a
landed shot as progress, not as a confined decision: the target lost HP and the shot spent a round,
so the volley ends by the kill or by the ammunition.  The glass wall still counts: n1-c life-216
(Glass castle 60F, 2026-11-18 01:10, line_of_fire ``player_path``) fired 40 bolts that all stopped
on the glass, and no board named a hit.  n1-a life-546 (Angband 58F, 2026-11-30 23:32) is the case
the window stopped although it was winning: 37 bolts at 忍耐強きもの『イブ=ツトゥル』 (race 706, 3025
HP), nearly every one 「…に命中した。」, the health bar from 10 stars to 2.

``finishable``: can the shots kill a target that never moves, with what the player carries?  A
monster below its maximum regains maxhp / 100 (at least 1 half the time), twice that with
REGENERATE, every 100 game turns (hpmp/hp-mp-regenerator.cpp:166-196 regenerate_monsters, called
when game_turn % (TURNS_PER_TICK * 10) == 0, world/world-turn-processor.cpp:265-267,
system/gamevalue.h:13 TURNS_PER_TICK 10).  Read per 10 game turns, the scale of every attack-power
figure (attack_expectation ``per_10_game_turns``, owner 2026-11-19 「10ゲームターンあたりのダメージで
評価」): the worn launcher's rounds kill it when their expected damage, less what it regains while
they are fired, reaches its HP (the board's health band, an upper bound); an attack device (an
absorbed power or a carried wand or rod: attack_expectation ``devices_against``) when its damage
per 10 game turns outruns the regeneration (its charges are not counted).  A monster that moves is
not judged here: it comes to the blows, and the fight is not the shots' alone.
"""
from __future__ import annotations

import re

from hengbot import attack_expectation, game_messages

# exec_shoot / ThrowCommand's hit lines (module docstring).
HIT_LINES = ("に命中した。", "が敵を捕捉した。", "finds a mark.")
_HIT_EN = re.compile(r"^The .+ hits (?!you\.$).+\.$")
# regenerate_monsters: the period and the share of the maximum regained (module docstring).
REGEN_PERIOD_GAME_TURNS = 100
REGEN_DIVISOR = 100
REGEN_MULTIPLIER = 2       # MonsterMiscType::REGENERATE
REGEN_SMALL_CHANCE = 0.5   # frac 0 becomes 1 when one_in_(2)
PER_10_GAME_TURNS = 10     # attack_expectation's time unit


def shot_landed(snapshot) -> bool:
    """The board reports that the previous shot or throw hit a monster (module docstring)."""
    return any(line.endswith(HIT_LINES) or _HIT_EN.match(line)
               for line in map(game_messages.line_text, getattr(snapshot, "messages", ())))


def regeneration_per_10_game_turns(max_hp: int, flags) -> float:
    """The HP a monster of ``max_hp`` and race ``flags`` regains per 10 game turns while hurt."""
    regained = max_hp // REGEN_DIVISOR or REGEN_SMALL_CHANCE
    if "REGENERATE" in flags:
        regained *= REGEN_MULTIPLIER
    return regained * PER_10_GAME_TURNS / REGEN_PERIOD_GAME_TURNS


def _launcher_kills(policy, snapshot, target, regained: float) -> bool:
    launcher = attack_expectation.launcher_usable(policy, snapshot)
    if launcher is None:
        return False
    distance = snapshot.player.position.distance_to(target.position)
    damage = time = 0.0
    for ammo in snapshot.inventory:
        per_10 = attack_expectation.per_10_game_turns(policy, snapshot, attack_expectation.ammo_against(
            policy, snapshot, target.race_id, ammo, distance))
        if per_10 <= 0:
            continue
        shots_10 = attack_expectation.per_10_game_turns(
            policy, snapshot, attack_expectation.shots_per_action(launcher, ammo))
        spent = ammo.count / shots_10  # the stack's firing time, in 10 game turns
        damage += per_10 * spent
        time += spent
    return damage - regained * time >= target.hp


def finishable(policy, snapshot, target) -> bool:
    """The shots can kill ``target`` (module docstring); always for a monster that moves."""
    knowledge = attack_expectation.race_knowledge(policy, target.race_id)
    if knowledge is None or "NEVER_MOVE" not in knowledge.flags:
        return True
    regained = regeneration_per_10_game_turns(target.max_hp, knowledge.flags)
    devices = attack_expectation.per_10_game_turns(
        policy, snapshot, attack_expectation.devices_against(policy, snapshot, target.race_id))
    return devices > regained or _launcher_kills(policy, snapshot, target, regained)
