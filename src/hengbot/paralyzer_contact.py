"""D55: a paralyzer is in contact when its blow can land before our next action.

Recorded n1-a life-450 (Labyrinth 16F, 2026-10-31 14:47): the Lv24 warrior
without Free Action waited on Word of Recall carrying 12 Teleportation
scrolls.  An アイス・コボルド stepped beside it and a ランゴスタ (race 1252,
speed +10, STING/CRUSH PARALYZE) stood two cells away.  The paralyzer rung
(``_paralyzer_prevention_key``, which reads an escape scroll before a
paralyzer's blow lands) looked at adjacency only and saw none; the
status-threat rung below it then kept the fight already in contact.  The bot
meleed the kobold; the locust, with two actions per player action, closed and
stung, and the player died paralyzed at HP 213/419 (playrecord
「麻痺状態でランゴスタに殺された」).

Only the paralyzer rung reads contact.  When it has neither a scroll nor a
retreat step, the status-threat rung's "finish the fight already in contact"
still melees the adjacent enemy, which beats a status-threat wait.

Contact is the game's energy arithmetic, not a new margin: each game tick
the player and every monster lose ``speed_to_energy(speed)`` of their energy
need (core/player-processor.cpp:133, monster/monster-processor.cpp:677) and
every action costs ``ENERGY_NEED()`` = randnor(100, 25)
(core/speed-table.h:6), so between two player actions a monster takes on
average ``monster_energy // player_energy`` actions; one ``path`` steps away
needs ``path - 1`` moves and one blow.
"""

from __future__ import annotations

from hengbot import line_of_fire
from hengbot.equipment_rules import DEPTH_ABILITY_REQUIREMENTS
from hengbot.policy_constants import MONSTER_SPELL_MAX_RANGE


# Owner 2026-11-09 (question E of n1-b life-346, 鉄獄19階: クトーニアン, 1_IN_5 HOLD and
# BRAIN_SMASH, killed the player paralysed): 「麻痺知らずが無い時、HOLD・脳攻撃を持つ敵も麻痺
# させる敵に数え、視線が通れば 09-18 の決まりで離れる。」  Game: spell_RF5_HOLD paralyses
# unless free action or the saving throw (mspell/mspell-status.cpp:423-445, mod_paralysis
# 4-7); effect_player_brain_smash paralyses past the saving throw unless free action
# (effect/effect-player-spirit.cpp:103-136).  A monster casts only within the maximum range
# (mspell/mspell-attack.cpp:320, MAX_RANGE) and a projectable line (:326
# decide_lite_projection, mspell/mspell-lite.cpp:209-212); arena_odds._NEEDS reads the same
# two spells.
SPELL_PARALYSIS = frozenset({"HOLD", "BRAIN_SMASH"})


def paralyses_by_spell(knowledge) -> bool:
    """A race that casts one of the paralysing spells."""
    return (knowledge is not None and knowledge.spell_frequency > 0
            and bool(knowledge.abilities & SPELL_PARALYSIS))


def spell_contact(policy, snapshot, monster) -> bool:
    """Whether an awake spell paralyser has the player in sight: in range and a line of fire
    (the 09-18 leave's contact for a paralyser that needs no blow).

    The line is ``line_of_fire.danger``: an unknown grid is not a wall (owner 2026-11-08
    「未知のマスを壁と見ない」).  The board's straight line read an unexplored grid between a
    paralysing caster and the player as rock, so no leave was read while its HOLD could land
    (coordinator 2026-12-15, los-readers-1215: the shape of n1-a life-547's zone, 47F)."""
    if monster.asleep or not paralyses_by_spell(policy._monrace_knowledge.get(monster.race_id)):
        return False
    return (monster.distance <= MONSTER_SPELL_MAX_RANGE
            and line_of_fire.danger(policy, snapshot, monster))


# Owner 2026-11-09 (n1-a life-501, イークの洞穴13階: a ゲイザー and ボルドールの息子『オルファックス』
# behind a door chain-paralysed the Lv17 warrior without Free Action to death), verbatim:
# 「浅い階で要求しても達成できないので要求階層は今のまま。浅い階層で見かけたら逃げる。」
# The depth requirement (DEPTH_ABILITY_REQUIREMENTS) is unchanged; above it, a paralyser in
# view is left at sight.  The game asks for no command while paralysed
# (core/player-processor.cpp:309-316), so the contact of the 09-18 rule comes too late there.
SHALLOW_SIGHT_REASON_PREFIX = "shallow-paralyzer:"
# Owner 2026-11-16 (n1-c life-215, 迷宮17階: the 邪悪感知 on arrival showed a sleeping ゲイザー
# eight cells away; it was never in view, a later Teleportation landed beside it, awake after a
# shriek, and it chain-paralysed the Lv25 Magic-Eater to death), verbatim: 「見かけたと同じに扱い
# 階を離れる」.  A paralyser only sensed (``detected_monsters``: detection or telepathy, asleep
# too) counts as a sighted one; with none in view the floor is left by the up stairs underfoot,
# else Word of Recall: a Teleportation stays on the floor the sensed paralyser is on.
SHALLOW_SENSED_RECALL_REASON = SHALLOW_SIGHT_REASON_PREFIX + "recall"
SHALLOW_SENSED_RETURN_TRIGGER = "shallow-sensed-paralyzer"


def free_action_depth() -> int:
    """The first floor whose depth requirement asks for Free Action."""
    return min(first for first, adds in DEPTH_ABILITY_REQUIREMENTS if "free_action" in adds)


def shallow_sighted(policy, snapshot, threats) -> list:
    """The paralysers of ``threats`` (``_paralyzing_monsters``: in view, no Free Action) and the
    sensed ones (``detected_monsters`` not in view, read by the same ``_paralyzing_monsters``;
    owner 2026-11-16 「見かけたと同じに扱い階を離れる」) that the shallow-floor rule leaves at
    sight: on a dungeon floor above ``free_action_depth()``, outside quests
    (``floor_key[2] == 0``; a quest floor keeps the 09-18 contact rule), asleep or awake, at any
    distance.  A never-moving melee paralyser (Floating Eye) reaches only a player who steps
    beside it, which the paralyser ring veto already refuses; one that casts HOLD / BRAIN_SMASH
    still counts."""
    if (snapshot.in_town or snapshot.inside_arena or snapshot.floor_key[2] != 0
            or not 0 < snapshot.dungeon_level < free_action_depth()):
        return []
    shown = {monster.index for monster in snapshot.visible_monsters}
    sensed = policy._paralyzing_monsters(
        snapshot, [monster for monster in snapshot.detected_monsters
                   if monster.hostile and monster.index not in shown])
    sighted = []
    for monster in (*threats, *sensed):
        knowledge = policy._monrace_knowledge.get(monster.race_id)
        if (knowledge is not None and "NEVER_MOVE" in knowledge.flags
                and not paralyses_by_spell(knowledge)):
            continue
        sighted.append(monster)
    return sighted


def in_contact(policy, snapshot, monster) -> bool:
    """Whether ``monster``'s melee can reach the player before its next action."""
    if monster.distance <= 1:
        return True
    if monster.asleep:
        return False
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is not None and "NEVER_MOVE" in knowledge.flags:
        return False
    path = policy._monster_path_distance(snapshot, monster.position)
    if path is None:
        return False
    actions = policy._speed_energy(monster.speed) // policy._speed_energy(
        snapshot.player.speed
    )
    return actions >= path


def follows_walk(policy, snapshot, monster) -> bool:
    """Whether a walking retreat cannot leave ``monster`` behind: awake, it
    moves and gains at least one action per player step.

    n1-a life-470 (イークの洞穴13階, 2026-11-03 09:50): without Free Action
    the Lv15 warrior walked away (``status-threat:retreat``) from an awake
    ゲイザー (race 218, speed +0, GAZE:PARALYZE, HOLD) two cells away carrying
    14 Teleportation scrolls; the gazer kept pace, the player was paralyzed
    and the yeeks around it killed it from HP 234/310.  Owner 2026-11-03
    「階段が隣などとても近くにある場合を除き徒歩での逃走は絶対に間に合わ
    ない。」  A stationary monster (Floating Eye) or a slower one is still
    walked away from."""
    if monster.asleep:
        return False
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is not None and "NEVER_MOVE" in knowledge.flags:
        return False
    return policy._speed_energy(monster.speed) >= policy._speed_energy(
        snapshot.player.speed
    )


def sensed_only(snapshot, sighted) -> bool:
    """None of ``sighted`` is in view: the paralysers are only sensed (owner 2026-11-16)."""
    shown = {monster.index for monster in snapshot.visible_monsters}
    return bool(sighted) and not any(monster.index in shown for monster in sighted)
