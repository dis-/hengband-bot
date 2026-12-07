"""Anti-magic the board does not show: the barrier message, the culprit, and the ban of it.

n1-a life-546 (Amberite Rogue CL32, Sorcery, 2026-11-29): the town visit of 07:56:38 wore
☆金属帽子『忍び足』 [3,+15] (+4隠密) {.} (a random artifact, not fully known: its ``known_flags``
were empty) at 07:56:49 (turn 3776315).  From the first cast on dungeon 2 1F (07:56:58, turn
3777320) every ``m`` answered 「反魔法バリアが魔法を邪魔した！」 without a game turn; the bot kept
choosing spells (each spell's failures per place, me_powers FAILURES_PER_PLACE, then the next
spell), went up and down the stairs, and repeated, 112 messages, until loop-detected (07:57:14).

Game facts (C:/hengband/src):

* io/input-key-processor.cpp:424-455: under ``player_ptr->anti_magic`` the ``m`` command (the realm
  spells of every class but the Berserker and the Smith, the Magic-Eater's absorbed powers) is
  refused before any question: 「反魔法バリアが{}を邪魔した！」 / "An anti-magic shell disrupts your
  {}!" ({} 魔法 / magic for the Rogue and the Magic-Eater), ``reset_player_turn`` (no game turn);
  action/action-limited.cpp:34-36 cmd_limit_cast prints 「反魔法バリアが魔法を邪魔した！」 for the
  Red-Mage's and the Magic-Eater's racial ``U`` path (racial/racial-switcher.cpp:208-227).  The
  study ``G``, the browse ``b``, scrolls, staffs, wands, rods and activations are not refused
  (their command cases and cmd-item/ have no anti-magic test).
* player/player-status.cpp:287 and player-status-flags.cpp:809-812: ``anti_magic`` is TR_NO_MAGIC
  of a worn item (common_cause_flags, or the race's or class's own flags); player-status.cpp:
  1135-1137 it raises the saving throw to 90 + level.  The status bar shows no sign of it
  (window/main-window-stat-poster.cpp:424-426 BAR_ANTIMAGIC is the Hex spell's).
* system/item/item-entity.cpp:902-927 get_flags_known (the board's ``known_flags``): an aware
  item's base flags, an identified ego's ego flags, and the artifact's and the random extra
  flags (``art_flags``) only once fully known.  So a worn piece hides a NO_MAGIC only when it is
  an artifact or an ego and not fully known: artifact/random-art-characteristics.cpp:95-97 (a
  cursed random artifact, 1 in 3 for a non-soldier), artifact/random-art-misc.cpp:362,
  artifact/fixed-art-generator.cpp:91-93 (Muramasa), lib/edit/EgoDefinitions.jsonc extra_flags
  (``"chance": 11`` / ``33`` ``NO_MAGIC``).

The rule (one place, ``spells_blocked``): the character's ``m`` is refused now when a worn
item's known flags hold NO_MAGIC (realm_spells.anti_magic_worn), when a worn item is a
remembered culprit, or when the game printed the barrier message and nothing worn has changed
since.  realm_spells.success reads it, so every producer of a realm cast (me_powers' rows,
the map, the detections, the escape stand-in, Identify, Recall, Teleport Level, the mining
detection) reads the spell as unavailable and falls to its scroll, rod, staff or walk.

The culprit, at the barrier message: the worn pieces that can hide a NO_MAGIC (the game facts
above), less those worn when a cast last passed a game turn (anti-magic is checked before the
cast: a cast that took time, a fumble included, cleared every piece then worn).  When more than
one is left the first in ``_suspect_order`` is taken: an artifact before an ego (an artifact's
hidden flags are all of its ``art_flags``; an ego's only its extra picks, NO_MAGIC in four
egos' tables), then the equipment's order.  The next town's loadout search leaves a culprit
out (``excluded_ids``), so it is taken off one at a time: the next cast either passes (the
others clear) or meets the barrier again with the culprit gone (the next suspect is taken).  A
cast that passes clears every piece then worn, a culprit included (it was not the one).
A culprit is remembered by its move identity (equipment_optimizer.equipment_move_identity) for
the life, in the record beside the decision log; it is not sold or destroyed by this rule.
Taking it off in the dungeon is not done: the scrolls, rods and staffs still answer there, and
the town's swap is the transaction that owns a slot change (no swap of a hand-held slot is
composed outside it).
"""
from __future__ import annotations

import json
from pathlib import Path

from hengbot import magic_absorption
from hengbot.class_roles import refused_by_anti_magic

STATE = "_anti_magic_watch"
RECORD = "_anti_magic_watch_record"
RECORD_PATH = "_anti_magic_watch_record_path"
FILE_NAME = "anti-magic-watch.json"

# io/input-key-processor.cpp:452 and action/action-limited.cpp:35 (the game's message log adds
# `` <xN>`` to a repeat).  The monster-spell lines of melee/melee-spell.cpp:50 and
# mspell/mspell-attack.cpp:199 (「…の呪文をかき消した。」) are not the player's command.
BARRIER_PREFIXES = ("反魔法バリアが", "An anti-magic shell disrupts your")
BARRIER_ENDINGS = ("を邪魔した！",)
CAST_PREFIX = "m"


def _fresh() -> dict:
    # culprits: move identities banned for the life; blocked_worn: the worn identities when the
    # barrier was last met (None: not met since the last cast that passed); worked_worn: the worn
    # identities when a cast last passed a game turn (None: none seen in this life's record).
    return {"culprits": [], "blocked_worn": None, "worked_worn": None, "turn": None}


def state(policy) -> dict:
    watch = getattr(policy, STATE, None)
    if watch is None:
        watch = _fresh()
        setattr(policy, STATE, watch)
    return watch


def _identity(item) -> str:
    from hengbot.equipment_optimizer import equipment_move_identity
    return equipment_move_identity(item)


def _worn(snapshot) -> list:
    return [item for item in snapshot.equipment if getattr(item, "is_equipment", True)]


def worn_identities(snapshot) -> list[str]:
    return sorted(_identity(item) for item in _worn(snapshot))


def barrier_message(snapshot) -> bool:
    """The board shows the game's refusal of ``m`` under anti-magic."""
    for line in snapshot.messages or ():
        text = line.strip()
        if text.startswith(BARRIER_PREFIXES[1]) or (
                text.startswith(BARRIER_PREFIXES[0])
                and any(ending in text for ending in BARRIER_ENDINGS)):
            return True
    return False


def _cast_passed(snapshot, previous_turn) -> bool:
    """The completed operation was an ``m`` command and a game turn passed."""
    receipt = snapshot.completed_operation_receipt or {}
    segments = receipt.get("accepted_segments") or ()
    if not segments or not str(segments[0].get("keys", "")).startswith(CAST_PREFIX):
        return False
    return previous_turn is not None and snapshot.turn > previous_turn


def hidden_capable(item) -> bool:
    """A worn piece whose NO_MAGIC the board may not show (item-entity.cpp:902-927)."""
    if not item.known:
        return True
    return not item.fully_known and (item.is_artifact or item.is_ego)


def _suspect_order(item) -> tuple:
    return (0 if item.is_artifact else 1 if item.is_ego else 2,)


def suspects(snapshot, worked_worn) -> list:
    """The worn pieces that may carry the hidden NO_MAGIC, the likeliest first."""
    cleared = set(worked_worn or ())
    worn = _worn(snapshot)
    found = [item for item in worn if hidden_capable(item) and _identity(item) not in cleared]
    return sorted(found, key=_suspect_order)


def observe(policy, snapshot) -> None:
    """Every board: adopt the record once, settle a passed cast, learn from a barrier message."""
    if getattr(policy, STATE, None) is None:
        restore(policy, snapshot)
    watch = state(policy)
    previous_turn = watch["turn"]
    watch["turn"] = snapshot.turn
    if not refused_by_anti_magic(snapshot.player.class_id):
        return
    worn = worn_identities(snapshot)
    if _cast_passed(snapshot, previous_turn):
        # Every piece worn now is cleared, a suspect taken earlier included.
        watch["worked_worn"] = worn
        watch["blocked_worn"] = None
        watch["culprits"] = [each for each in watch["culprits"] if each not in worn]
    elif barrier_message(snapshot) and watch["blocked_worn"] != worn:
        watch["blocked_worn"] = worn
        from hengbot.realm_spells import anti_magic_worn
        if not anti_magic_worn(snapshot) and not _wears_culprit(watch, snapshot):
            found = suspects(snapshot, watch["worked_worn"])
            if found:
                watch["culprits"].append(_identity(found[0]))
    record(policy, snapshot)


def _wears_culprit(watch, snapshot) -> bool:
    culprits = set(watch["culprits"])
    if not culprits:
        return False
    return any(_identity(item) in culprits for item in _worn(snapshot))


def spells_blocked(policy, snapshot) -> bool:
    """The character's ``m`` is refused on this board (the module docstring's rule, and a
    NO_MAGIC dungeon's: magic_absorption ``refused_here``)."""
    from hengbot.realm_spells import anti_magic_worn
    if magic_absorption.refused_here(snapshot) or anti_magic_worn(snapshot):
        return True
    watch = getattr(policy, STATE, None)
    if watch is None or (not watch["culprits"] and watch["blocked_worn"] is None):
        return False
    return (_wears_culprit(watch, snapshot)
            or (watch["blocked_worn"] is not None
                and watch["blocked_worn"] == worn_identities(snapshot)))


def excluded_ids(policy, snapshot, catalog) -> frozenset:
    """The owned pieces the loadout search leaves out: the remembered culprits, for a class whose
    ``m`` a worn NO_MAGIC refuses."""
    watch = getattr(policy, STATE, None)
    if not watch or not watch["culprits"] or not refused_by_anti_magic(snapshot.player.class_id):
        return frozenset()
    culprits = set(watch["culprits"])
    return frozenset(owned.id for owned in catalog if _identity(owned.item) in culprits)


def search_key(policy) -> tuple:
    """The culprits as an input of the loadout search memo (policy_equipment)."""
    watch = getattr(policy, STATE, None)
    return tuple(sorted(watch["culprits"])) if watch else ()


def restore(policy, snapshot) -> None:
    """The process's first board: adopt the previous process's watch (same or later turn)."""
    path = getattr(policy, RECORD_PATH, None)
    if path is None:
        return
    try:
        stored = json.loads(Path(path).read_text(encoding="utf-8"))
        turn = int(stored["turn"])
        carried = stored["state"]
        watch = {
            "culprits": [str(each) for each in carried["culprits"]],
            "blocked_worn": (None if carried["blocked_worn"] is None
                             else [str(each) for each in carried["blocked_worn"]]),
            "worked_worn": (None if carried["worked_worn"] is None
                            else [str(each) for each in carried["worked_worn"]]),
            "turn": None,
        }
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return
    if snapshot.turn < turn:
        return
    setattr(policy, STATE, watch)
    setattr(policy, RECORD, {key: watch[key] for key in ("culprits", "blocked_worn", "worked_worn")})


def record(policy, snapshot) -> None:
    """Rewrite the record when the carried part changed."""
    path = getattr(policy, RECORD_PATH, None)
    if path is None:
        return
    watch = state(policy)
    carried = json.loads(json.dumps(
        {key: watch[key] for key in ("culprits", "blocked_worn", "worked_worn")}))
    if getattr(policy, RECORD, None) == carried:
        return
    setattr(policy, RECORD, carried)
    try:
        Path(path).write_text(json.dumps({"turn": snapshot.turn, "state": carried},
                                         ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        pass
