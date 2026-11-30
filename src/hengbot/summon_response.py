"""What the player does about the summons it receives; the one reader of summon messages.

Owner 2026-11-04 (summon-response-decision-20261104), 「案のとおり3つとも」:
 1. 「召喚した本人が見えて狙えるなら、隣に増援がいても先に撃つ。」 (``caster_shot_key``)
 2. 「姿の見えない敵の召喚が2回続いたら今いる場所から離れる。」 (``leave_key``)
 3. 「同じ階で召喚が3回あったら帰還を読む。一度きりのクエストの階は除く。」 (``recall_key``)

The rungs stand after the survival ladder (policy._choose_key): what threatens the
player's life answers first.  A floor with an engagement plan (quest_find_exit,
quest_room_sweep) answers before that ladder, so its fight asks ``key`` itself, after its own
survival rungs, and strikes by ``named_casters_first``: the rules outrank the plan's
``priority_targets`` while they apply, and no plan keeps a second copy of them.

A summon is recognised by the game's own strings (src/mspell/mspell-summon.cpp,
specified-summon.cpp; ``{}`` is ``monster_desc``, so an unseen caster is 何か / It):
the player's own summons have no subject and an item name (the auto-destroyed
魔法書[野性の召喚]) never ends in a cast, so neither is read as one.  The board's
messages are the new ones only (control_client merges a skipped board's into the next).

Blind, a cast prints only 「何かをつぶやいた」, which every spell prints; the line that
follows a summon with a monster in it is read as an unseen cast (``_BLIND_SOUNDS``).

"In a row" (rule 2), from n1-c life-130's decision logs (95 113 decisions, 115 unseen
casts): between consecutive unseen casts on a floor the gap ran 0-21 decisions with the
player within 5 cells (66 pairs), then 24+ decisions with the player 9+ cells away (one
exception, 54 decisions at 0 cells).  So the casts continue while the next comes within
``UNSEEN_CAST_WINDOW_DECISIONS`` and the player has not moved ``LEFT_SPOT_DISTANCE``
cells from the last one.  A seen cast in between does not end the run: the caster the
player cannot see is still there (n1-a life-475: unseen, seen, unseen at one cell).

Leaving is the existing escapes only: *Destruction* where destruction_use's gates pass,
else a Scroll of Teleportation, with an awake hostile in view; a floor whose strategy
forbids the scroll keeps its fight (quest_no_teleport).  The spot left stays out of
routes (the hold point's own veto) and the run ends once the player is away or the
flash has gone off, so a choke hold elsewhere needs two new casts to be left again.

Owner 2026-11-05 on rule 2 (``counter_shot_key``): 「周辺の脅威度と遠距離攻撃手段に寄る。脅威度が
高ければ離脱が先。脅威度が低く、かつ攻撃が届く相手が召還魔法を持っている場合のみ反撃。」  High is the
ladder's material threat (``_is_material_threat``): every visible hostile's three-turn operational
prediction at half the current HP or more, the owner's 「強い」 of 2026-09-22 and the measure of
melee-threat-p95-adjacency.  The target is an awake hostile whose race has a summon spell
(``can_summon``, the race data, not what was seen cast) that ``_shot_at`` can really shoot; a
monster beside the player is not one: 「近接できない時だけ使う」 (owner 2026-11-01).  It holds on
every floor rule 2 runs on, one shot per decision, and the leave comes when it no longer holds.

Rule 3 counts a cast only when its caster has a line of fire to the player (owner 2026-11-16,
verbatim 「術者から射線が通る時だけ数える」, on n1-c life-216's recalls of 2026-11-16: 18:39:47 a
デミリッチ, an アイアン・リッチ and a レッサー・バルログ 15-19 cells away and out of line, 19:08:50 two
ダークエルフ・ソーサラー and a 聖堂騎士 fighting each other, counted to three and recalled).  The game
prints the same line for a cast at a monster as at the player (mspell-util.cpp
monspell_message_base: a monster-to-monster cast is told whenever either side is seen), so the
line alone cannot tell them apart.  The caster is the monster the line names, found on the board
by that name among the monsters in view or sensed (telepathy names a caster out of view: 19:10:23
シャドウ・ロード was a ``detected_monsters`` row); a cast counts when one of them has
``line_of_fire.counting`` to the player (the game's ``projectable``, the counting reading of it;
the danger judgements read line_of_fire ``danger``, owner 2026-11-17 Q5).
An unseen caster (何か / It, a blind player's sound) or a name no monster on the board carries
cannot be identified, so it is not counted.  Rules 1 and 2 read every cast as before: rule 2's run
of unseen casts is its own count (``unseen_run``), and an unseen cast no longer joins rule 3's.
Recalls by rule 3 are not counted as over-extension (owner 2026-11-16).

``facing``: an identified cast out of the player's line of fire whose caster stands in the line of
a monster of the other side (GOOD against EVIL) on a floor whose plan splits the sides
(quest_alignment_split, QUEST_33); a plan that names ``facing_casts_to_abort`` reads the count and
gives the quest up (QUEST_33 no longer names it: owner 2026-11-19 「召喚を何度受けても放棄しない」).

``at_player``: the casters of the latest board whose cast counted for rule 3 (named, with a line of
fire to the player), the summons received on this board.  ``summoners_at_player`` finds them on the
board for a plan that answers each summon itself (quest_summon_answer, QUEST_33).  Such a plan
never abandons its floor for summons, so rule 3 does not read Recall there (``recall_due``).

Rule 3 reads through once_quest_recall.read_key, so every exit lock keeps its floor: a
kill quest's lock (a runtime RANDOM quest and Q14 until the 11-01 teleport reserve is
drawn down, random_quest_reserve) still holds such a floor and the read waits for the
lock's own release.  The read latches the return under a survival trigger, so the return
owner then waits and fights as for any emergency return; *Destruction* does not undo it.
Read before a shot and before leaving: its countdown runs whatever happens next.

Pickled checkpoints have no ``MEMORY`` attribute: it is created on first use.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import NamedTuple

from hengbot import return_start
from hengbot import (destruction_use, line_of_fire, me_ranged_first, once_quest_recall, ranged_progress,
                     return_yield)
from hengbot.model import Position
from hengbot.policy_constants import RANGED_MAX_DISTANCE, ExplorationPathOutcome


MEMORY = "_summon_response_memory"
CASTER_SHOT_REASON = "summoner:ranged-kill:named-caster"
COUNTER_SHOT_REASON = "summoner:ranged-kill:can-summon"
LEAVE_REASON = "summons:leave-teleport"
RECALL_REASON = "summons:recall"
# The prefix makes it a survival return (reasons.is_survival_return_trigger).
RETURN_TRIGGER = "emergency-summons"
# Owner 2026-11-04: 「3回」.
SUMMONS_TO_RECALL = 3
# Owner 2026-11-04: 「2回」.
UNSEEN_CASTS_TO_LEAVE = 2
# From the logs (module docstring): how far apart two unseen casts still run on.
UNSEEN_CAST_WINDOW_DECISIONS = 21
LEFT_SPOT_DISTANCE = 6
# ``monster_desc`` of a monster the player does not see.
UNSEEN_NAMES = frozenset({"何か", "It"})
# The tail of each cast, after the caster's name.
_CAST_TAILS_JA = (
    "がダンジョンの主を召喚した。",
    "が小さなペロロを吐き出した！",
    # S_KIN: MonraceDefinition::get_pronoun_of_summoned_kin
    "が魔法で手下を召喚した。", "が魔法で仲間を召喚した。", "が魔法でウサウサストライカーを召喚した。",
    "がサイバーデーモンを召喚した！",
    "が魔法で仲間を召喚した！",
    "が魔法でモンスターを召喚した！",
    "が魔法でアリを召喚した。",
    "が魔法でクモを召喚した。",
    "が魔法でハウンドを召喚した。",
    "が魔法でヒドラを召喚した。",
    "が魔法で天使を召喚した！",
    "は魔法で混沌の宮廷から悪魔を召喚した！",
    "が魔法でアンデッドの強敵を召喚した！",
    "が魔法でアンデッドを召喚した。",
    "が魔法でドラゴンを召喚した！",
    "が魔法で強力なアンデッドを召喚した！",
    "が魔法で古代ドラゴンを召喚した！",
    "がアンバーの王族を召喚した！",
    "が魔法で特別な強敵を召喚した！",
    "が魔法で特別な強敵を蘇らせた！",
    "が魔法で幽鬼戦隊を召喚した！",
)
# What a blind player hears after a summon (mspell-summon.cpp); it names no caster.
_BLIND_SOUNDS = frozenset({
    "多くのものが間近に現れた音がする。", "You hear many things appear nearby.",
    "重厚な足音が近くで聞こえる。", "You hear heavy steps nearby.",
    "何かが間近に現れた音がする。", "You hear something appear nearby.",
    "間近で何か多くのものが這い回る音が聞こえる。", "You hear many creepy things appear nearby.",
    "多くの力強いものが間近に現れた音が聞こえる。", "You hear many powerful things appear nearby.",
    "何者かが次元を超えて現れた気配がした。", "You feel shadow shifting by immortal beings.",
    "多くのものが間近に現れた音が聞こえる。",
    "多くの力強いものが間近に蘇った音が聞こえる。", "You hear many powerful things animate nearby.",
})
_CAST_RE_EN = re.compile(r"^(.+?) (?:magically (?:summons|animates) |vomits minion Peroros!)")
_REPEAT_RE = re.compile(r" <x([1-9]\d*)>$")


class Summon(NamedTuple):
    caster: str  # the name in the message; UNSEEN_NAMES when the player does not see it

    @property
    def seen(self) -> bool:
        return self.caster not in UNSEEN_NAMES


def _parse_cast(text: str) -> Summon | None:
    if text in _BLIND_SOUNDS:
        return Summon(next(iter(UNSEEN_NAMES)))
    for tail in _CAST_TAILS_JA:
        if text.endswith(tail) and len(text) > len(tail):
            return Summon(text[:-len(tail)])
    match = _CAST_RE_EN.match(text)
    return None if match is None else Summon(match.group(1))


def summons_of(message: str) -> tuple[Summon, ...]:
    """The casts one message line reports (the game's ``<xN>`` repeats a line)."""
    repeat = _REPEAT_RE.search(message)
    summon = _parse_cast(message if repeat is None else message[:repeat.start()])
    if summon is None:
        return ()
    return (summon,) * (1 if repeat is None else int(repeat.group(1)))


def _plain_name(name: str) -> str:
    """The English message says "The kobold", the board "Kobold"."""
    return re.sub(r"^the ", "", name, flags=re.IGNORECASE).casefold()


@dataclass
class Memory:
    floor: tuple | None = None
    board: tuple | None = None        # the last board read: a redraw is not read twice
    casters: set[str] = field(default_factory=set)  # plain names seen casting on this visit
    summons: int = 0                  # casts of this visit whose caster had a line of fire (rule 3)
    decisions: int = 0                # decisions of this visit
    unseen_run: int = 0               # unseen casts in a row (module docstring)
    last_unseen: tuple[int, Position] | None = None  # the decision and cell of the last
    leave_turn: int | None = None     # the board of the last leave: a redraw reads no second
    # Casts of this visit at a monster of the other side (quest_alignment_split.facing): the
    # caster named, out of the player's line of fire, in the line of a monster of the other side.
    facing: int = 0
    # The plain names of the casters of the latest board read whose cast counted for rule 3 (named,
    # in line of fire to the player): the summons received on that board (quest_summon_answer).
    at_player: tuple[str, ...] = ()


def _memory(policy) -> Memory:
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        memory = Memory()
        setattr(policy, MEMORY, memory)
    return memory


def forget_floor_visit(policy) -> None:
    """Called on every floor transition beside the other per-visit memories."""
    setattr(policy, MEMORY, Memory())


def observe(policy, snapshot) -> None:
    """Every decision: count this board's summons into this floor visit."""
    memory = _memory(policy)
    if memory.floor != snapshot.floor_key:
        memory = Memory(floor=snapshot.floor_key)
        setattr(policy, MEMORY, memory)
    board = (snapshot.turn, snapshot.messages)
    if board == memory.board:
        return
    memory.board = board
    memory.decisions += 1
    memory.at_player = ()
    if _run_ended(memory, snapshot):
        memory.unseen_run = 0
    for message in snapshot.messages:
        for summon in summons_of(message):
            in_fire = _in_fire(policy, snapshot, summon)
            _count(memory, summon, snapshot.player.position, in_fire)
            if in_fire and _plain_name(summon.caster) not in memory.at_player:
                memory.at_player = (*memory.at_player, _plain_name(summon.caster))
            if summon.seen and not in_fire and _facing(policy, snapshot, summon):
                memory.facing += 1


def _facing(policy, snapshot, summon: Summon) -> bool:
    from hengbot import quest_alignment_split

    return quest_alignment_split.facing(policy, snapshot, summon.caster, _plain_name)


def facing_casts(policy) -> int:
    """This floor visit's casts at a monster of the other side (quest_alignment_split)."""
    return int(getattr(_memory(policy), "facing", 0))


def summoners_at_player(policy, snapshot) -> list:
    """The monsters in view that summoned at the player on this board (``at_player``), nearest
    first; a caster known only by telepathy is not one (it cannot be struck or shot)."""
    memory = _memory(policy)
    names = getattr(memory, "at_player", ())
    if not names or memory.board != (snapshot.turn, snapshot.messages):
        return []
    here = snapshot.player.position
    return sorted((monster for monster in snapshot.visible_monsters
                   if monster.hostile and _plain_name(monster.name) in names),
                  key=lambda monster: here.distance_to(monster.position))


def _run_ended(memory: Memory, snapshot) -> bool:
    if memory.last_unseen is None:
        return False
    decision, cell = memory.last_unseen
    return (memory.decisions - decision > UNSEEN_CAST_WINDOW_DECISIONS
            or snapshot.player.position.distance_to(cell) >= LEFT_SPOT_DISTANCE
            or any(message in destruction_use.FLASH for message in snapshot.messages))


def _in_fire(policy, snapshot, summon: Summon) -> bool:
    """The caster the line names has a line of fire to the player on this board (module
    docstring); an unseen or unfound caster has none."""
    if not summon.seen:
        return False
    name = _plain_name(summon.caster)
    return any(_plain_name(monster.name) == name and line_of_fire.counting(policy, snapshot, monster)
               for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters))


def _count(memory: Memory, summon: Summon, here: Position, in_fire: bool) -> None:
    if in_fire:
        memory.summons += 1
    if summon.seen:
        memory.casters.add(_plain_name(summon.caster))
    else:
        memory.unseen_run += 1
        memory.last_unseen = (memory.decisions, here)


# -- the shot -------------------------------------------------------------------

def _awake_in_reach(policy, snapshot, wanted) -> list:
    """The awake hostiles ``wanted`` picks in ranged reach and not beside the player, nearest first.
    A plan's summoner the walk and the blows out-damage is walked to, not shot (owner 2026-11-26
    「期待値の高い方（殴る）」, quest_summoner_light ``walks_to``).  A never-moving one the shots
    cannot kill before it regenerates or the rounds run out is not shot (ranged_progress
    ``finishable``): the ladder below answers it as a summoner that is not killed (n1-a life-546,
    Angband 58F, 2026-11-30)."""
    from hengbot import quest_summoner_light

    here = snapshot.player.position
    return sorted(
        (monster for monster in snapshot.visible_monsters
         if monster.hostile and not monster.asleep and wanted(monster)
         and 2 <= here.distance_to(monster.position) <= RANGED_MAX_DISTANCE
         and not quest_summoner_light.walks_to(policy, snapshot, monster)
         and ranged_progress.finishable(policy, snapshot, monster)),
        key=lambda monster: monster.distance)


def _shot_at(policy, snapshot, target) -> str | None:
    """The ranged order at ``target`` past any nearer body.

    A device needs the ray ``_ranged_target`` proves clear (me_ranged_first aims by
    direction); the bow names the cell and refuses a blocked bolt path
    (``_ranged_attack_key``), where off the rays the Magic-Eater's absorbed power is aimed at the
    cell too, rounds or none (me_ranged_first.stronger_than_launcher_key).  Blindness and confusion refuse both there, fear neither.
    """
    player = snapshot.player
    if (not (player.blind or player.confused)
            and policy._ranged_target(snapshot, [target]) is target):
        device = me_ranged_first.attack_key(policy, snapshot, target)
        if device is not None:
            return device
    return policy._ranged_attack_key(snapshot, [target], [])


def _first_shot(policy, snapshot, targets, reason) -> str | None:
    """The first of ``targets`` that can be shot; a bow's shot is told by ``reason``."""
    for target in targets:
        key = _shot_at(policy, snapshot, target)
        if key is not None:
            if (policy.last_reason or "").startswith("ranged:fire"):
                policy.last_reason = reason
            return key
    return None


# -- 1. the caster in view ------------------------------------------------------

def caster_shot_key(policy, snapshot) -> str | None:
    """Shoot the monster named casting a summon on this visit, nearest first; a
    caster beside the player is the melee rungs' (they strike summoners first)."""
    casters = _memory(policy).casters
    targets = _awake_in_reach(policy, snapshot, lambda monster: _plain_name(monster.name) in casters)
    return _first_shot(policy, snapshot, targets, CASTER_SHOT_REASON)


def named_casters_first(policy, monsters) -> list:
    """The blow's order on a plan floor: who was named casting, then as given."""
    casters = _memory(policy).casters
    return sorted(monsters, key=lambda monster: _plain_name(monster.name) not in casters)


# -- 2. the caster out of view --------------------------------------------------

def leave_due(policy, snapshot) -> bool:
    """The unseen casts ran on and the window is still open on this board.  Not while the
    summoner a plan lights its room for is in view (owner 2026-11-26 「見えた召喚者には…を当てない」,
    quest_summoner_light ``spares_leave``)."""
    from hengbot import quest_summoner_light

    memory = _memory(policy)
    return (memory.unseen_run >= UNSEEN_CASTS_TO_LEAVE and not _run_ended(memory, snapshot)
            and not quest_summoner_light.spares_leave(policy, snapshot))


def end_unseen_run(policy) -> None:
    """The unseen casts counted so far are ended: their dark room was lit (quest_summoner_light)."""
    memory = _memory(policy)
    memory.unseen_run = 0
    memory.last_unseen = None


def counter_shot_key(policy, snapshot) -> str | None:
    """Rule 2's answer before the leave: with the threat around low, shoot the nearest
    monster in reach whose race can summon (module docstring), else None."""
    if policy._is_material_threat(snapshot, policy._physical_hostiles(snapshot)):
        return None
    targets = _awake_in_reach(policy, snapshot, lambda monster: monster.can_summon)
    return _first_shot(policy, snapshot, targets, COUNTER_SHOT_REASON)


def leave_key(policy, snapshot) -> str | None:
    """Rule 2: the counter-shot, else leave the spot by the existing escapes (module
    docstring), else None."""
    memory = _memory(policy)
    if (not leave_due(policy, snapshot) or memory.leave_turn == snapshot.turn
            or not return_yield.awake_visible_hostile_projectable(policy, snapshot)):
        return None
    shot = counter_shot_key(policy, snapshot)
    if shot is not None:
        return shot
    used = destruction_use.key(policy, snapshot)
    if used is not None:
        memory.leave_turn = snapshot.turn
        return used
    from hengbot import quest_summon_answer

    # Owner 2026-11-19 「Q33では離脱に取り込んだテレポートの杖の使用を許可する」: on its floors the
    # absorbed Teleportation before the scroll (quest_summon_answer.ABSORBED_FIRST_QUESTS).
    key = quest_summon_answer.absorbed_teleport_key(policy, snapshot, LEAVE_REASON)
    if key is None:
        scroll = policy._escape_scroll(snapshot, teleport_only=True)
        if scroll is None:
            return None
        policy.last_reason = LEAVE_REASON
        key = policy._read_key(snapshot, scroll)
    here = snapshot.player.position
    policy._claim_engagement_avoid_cells((here,), owner=LEAVE_REASON)
    if here in policy._explore_path:
        policy._clear_explore_path(ExplorationPathOutcome.INVALIDATE)
    memory.leave_turn = snapshot.turn
    return key


# -- 3. too many on one floor ---------------------------------------------------

def _once_floor(policy, snapshot) -> bool:
    """A fixed quest's floor with the ONCE flag: leaving it fails the quest for good."""
    quest_id = snapshot.floor_key[2]
    if not quest_id or policy._on_random_quest_floor(snapshot):
        return False
    return policy._fixed_quest_is_once(quest_id)


def recall_due(policy, snapshot) -> bool:
    """The floor visit's casts reached the count and a Recall can be read for it.  A plan that
    answers each summon itself never abandons its floor for them (quest_summon_answer)."""
    from hengbot import quest_summon_answer

    return (_memory(policy).summons >= SUMMONS_TO_RECALL
            and snapshot.dungeon_level >= 1
            and not snapshot.player.recalling
            and not _once_floor(policy, snapshot)
            and not quest_summon_answer.never_abandons(policy, snapshot)
            and not policy._quest_floor_exit_locked(snapshot)
            and policy._find_recall_scroll(snapshot) is not None)


def recall_key(policy, snapshot) -> str | None:
    """Read Word of Recall, the one emergency read, and latch the return."""
    if not recall_due(policy, snapshot):
        return None
    read = once_quest_recall.read_key(policy, snapshot, RECALL_REASON)
    if read is not None:
        return_start.start(policy, RETURN_TRIGGER)
    return read


def key(policy, snapshot) -> str | None:
    """The owner's answer to the summons on this visit, else None."""
    return (recall_key(policy, snapshot) or leave_key(policy, snapshot)
            or caster_shot_key(policy, snapshot))


def action_due(policy, snapshot) -> bool:
    """A rule outranks the older three-shot summoner rung below the emergency ladder."""
    return recall_due(policy, snapshot) or leave_due(policy, snapshot)


def forget_destroyed(policy, keys, names=frozenset()) -> None:
    """The casters a *Destruction* deleted leave this visit's casters (owner 2026-11-15,
    maintainability review Q6 「全部から消す」): a caster is remembered by its name, so the names of
    the deleted monsters (``names``) leave it; the counts of the visit stay."""
    memory = getattr(policy, MEMORY, None)
    if memory is not None and memory.casters and names:
        memory.casters = set(memory.casters) - set(names)
