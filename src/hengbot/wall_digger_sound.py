"""The game's wall-digging sound on 50F+: a monster the cheap senses do not show is moving here.

Coordinator 2026-12-19 (n1-b life-461, Golem Magic-Eater Lv41, max HP 791, permanent speed +0,
Angband 88F, turn 4847365): 『破壊スル者』 (race 855: level 94, speed +20, KILL_WALL, EMPTY_MIND, not
EVIL, blows 30d9 x4, about 940 a player turn at speed +0) killed it from full HP in one player
turn.  It was on no board until the last: the telepathy does not show EMPTY_MIND and Detect Evil
does not show a race without EVIL; only the full detection does.  The game had announced it: 「ギシ
ギシいう音が聞こえる。」 five times within 320 game turns (4847026-4847346), while the bot explored
on unhasted (the haste ran out at 4847081, renewed only for an awake hostile in view or sensed) and
the last full detection was about 710 game turns old, 10 cells from the death cell (re-detected by
the distance walked only, me_powers ``DEEP_REDETECT_WALK``).

The game (monster-floor/monster-move.cpp process_post_dig_wall :297-312): a monster that moved by
destroying a wall (KILL_WALL) prints, one time in 20 (``chance_sound``) and wherever it is,
「ギシギシいう音が聞こえる。」 / "There is a grinding sound.", or for a glass wall 「何かの砕ける音が
聞こえる。」 / "There is a crashing sound." (``SOUNDS``).  A board's new lines are read through
game_messages ``shows``: a line the game printed again right after itself comes back with its
「 <xN>」 mark (the counter went up, n1-b life-461's 「ギシギシいう音が聞こえる。 <x2>」 at 4847156), and
that is a new sound.

One fact, one owner (``observe`` every decision): the game turn of the floor visit's latest board
that showed a sound, on a floor of DEEP_FLOOR_DEPTH or deeper (the depth from which every character
carries the Rod of Detection, owner 2026-11-26 「50F以降は全感知のロッドを持つ」).  Two readers:

* the full detection (me_powers ``digger_detection_due``, deep_detection_rod ``key``): a sound heard
  after the floor's latest landed all-monster detection, with no awake hostile in view or sensed
  (``unanswered``), asks for the detection before the next step, by the existing means in their
  order (the carried rod, the absorbed rod); a detection that lands answers it, and only a later
  sound asks again.  What the detection shows goes to the existing verdicts unchanged.
* the haste upkeep (haste_sustain ``after_ladder``): a sound heard within threat_projection's
  pressure window (``PRESSURE_PLAYER_TURNS`` player turns at the player's speed, the window an
  unseen attacker's observed hit stands as a threat) is read as a sensed awake hostile
  (``pressing``).  Owner 2026-11-24 「探索中の加速は今のまま（戦闘時だけ）」: a wall-digger closing in
  unseen is a combat warning, not exploration.
"""
from __future__ import annotations

from hengbot import game_messages
from hengbot.deep_admission import DEEP_FLOOR_DEPTH

# monster-move.cpp:306-311, both languages.
SOUNDS = frozenset({"ギシギシいう音が聞こえる。", "There is a grinding sound.",
                    "何かの砕ける音が聞こえる。", "There is a crashing sound."})
# (floor key, game turn of the latest board of the floor visit that showed a sound).
MEMORY = "_wall_digger_sound"
# The decisions this fact made (deep_floor_tally ``wd`` ``a`` counts them): the detection cast,
# the carried rod's zap, the wait for the rod and the haste dose taken for a sound.
DETECT_TRIGGER = "deep-digger-heard"
ZAP_REASON = "deep-detection-rod:zap-digger"
WAIT_REASON = "deep-detection-rod:wait-digger"
HASTE_REASON = "haste-sustain:dose-digger"
REASONS = (DETECT_TRIGGER, ZAP_REASON, WAIT_REASON, HASTE_REASON)


def _deep(snapshot) -> bool:
    return not snapshot.in_town and snapshot.dungeon_level >= DEEP_FLOOR_DEPTH


def shows_sound(snapshot) -> bool:
    """The board's new lines have a wall-digging sound (its repeat mark aside)."""
    return game_messages.shows(snapshot.messages, SOUNDS)


def observe(policy, snapshot) -> None:
    """Every decision: remember this board's sound on a 50F+ floor, forget another floor's."""
    memory = getattr(policy, MEMORY, None)
    if memory is not None and memory[0] != snapshot.floor_key:
        memory = None
    if _deep(snapshot) and shows_sound(snapshot):
        memory = (snapshot.floor_key, snapshot.turn)
    setattr(policy, MEMORY, memory)


def heard_turn(policy, snapshot) -> int | None:
    """The game turn of the floor visit's latest sound, None without one (or off 50F+)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory[0] != snapshot.floor_key or not _deep(snapshot):
        return None
    return memory[1]


def unanswered(policy, snapshot, detected_turn: int | None) -> bool:
    """A sound heard after ``detected_turn`` (the floor's latest landed all-monster detection, None
    without one) while no awake hostile is in view or sensed: the full detection is due."""
    from hengbot.haste_sustain import _awake_hostile  # import cycle

    heard = heard_turn(policy, snapshot)
    return (heard is not None and (detected_turn is None or heard > detected_turn)
            and not _awake_hostile(snapshot))


def heard_since(policy, snapshot, turn: int | None) -> bool:
    """A sound heard after game turn ``turn`` (deep_detection_rod: after its wait was given up)."""
    heard = heard_turn(policy, snapshot)
    return heard is not None and turn is not None and heard > turn


def pressing(policy, snapshot) -> bool:
    """A sound heard within threat_projection's pressure window: the haste upkeep reads it as a
    sensed awake hostile."""
    from hengbot import threat_projection  # import cycle

    heard = heard_turn(policy, snapshot)
    return (heard is not None
            and 0 <= snapshot.turn - heard <= threat_projection.pressure_game_turns(policy, snapshot))
