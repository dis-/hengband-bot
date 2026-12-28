"""The floors where the game absorbs the magic commands (NO_MAGIC), one answer for every producer.

n1-e life-004 (Magic-Eater CL33, 2026-12-08 02:53 JST, bot-cf1e6a8e6): the over-extension valve
switched the dives to the Anti-magic cave (dungeon 16, lib/edit/DungeonDefinitions.jsonc
``NO_MAGIC``).  On 43F the new floor's detection (``me-power:new-floor:detect-all:powerful``,
key ``UCg``) was posted 81 times between turns 3162333 and 3162905: each answered
「ダンジョンが魔法を吸収した！」 with no game turn, the refusal flag of the menu walk
(``magic_eater_command_refused``) lasted one board, and the steps between the refusals
oscillated until loop-detected.

Game facts (C:/hengband/src):

* io/input-key-processor.cpp:404-423: ``m`` underground in a NO_MAGIC dungeon prints
  「ダンジョンが魔法を吸収した！」 / "The dungeon absorbs all attempted magic!", ``msg_erase``
  and breaks before any question, so no game turn passes, for every class but the Berserker and
  the Smith (the Warrior, the Archer and the Cavalry are refused earlier at :410).  That is the
  realm casters' spells and the Magic-Eater's absorbed powers (do_cmd_magic_eater at :469).
* racial/racial-switcher.cpp:201 and :211-220: the class power ``U`` of the Magic-Eater's
  Powerful Activation (command -4) and the Red-Mage's casts call action/action-limited.cpp:25-31
  cmd_limit_cast, which prints the same message and refuses.  The Magic-Eater's Absorb Magic
  (command -3, the bot's ``G`` walk), the race powers, the other classes' class powers, the study
  ``G`` and the browse ``b`` are not refused.
* cmd-item/cmd-read.cpp:31, cmd-quaff.cpp:34, cmd-usestaff.cpp:316, cmd-zaprod.cpp:295,
  cmd-zapwand.cpp:331, cmd-item.cpp:239/295 (activation): the scrolls, potions, staffs, rods,
  wands and activations test only action-limited.cpp:77-85 cmd_limit_arena (「アリーナが魔法を
  吸収した！」, inside the arena).  A NO_MAGIC dungeon lets every item command through, the
  Word of Recall included.

The rule (one place): ``refused_here(snapshot)`` is the board's answer, set at the decision's start
by ``annotate`` from the dungeon's static NO_MAGIC flag (the floor underground) or the absorption
message the game printed on this dungeon (``observe``: defence in depth, an absorbed command
spends no game time and is never posted again on the next decision).  The class gates read it:
magic_eater_devices ``power_command_refused`` (every absorbed-power producer), me_power_success
``fail_percent`` (the powers' success), anti_magic_watch ``spells_blocked`` (realm_spells: every
realm cast).  ``scripts/magic_command_lint.py`` fails on a composer of an ``m`` / ``U`` key whose
function reads none of them.

The destinations (``destination_refused``): a class whose fight and escape are the absorbed powers
(class_roles ``plays_by_magic_commands``, the Magic-Eater) never takes a NO_MAGIC dungeon as a
recall destination (policy_helpers ``_destination_allowed``: the static exclusion and this, the one
question every destination pick asks; a held alternate it refuses is released by the observation
as an excluded one is), and on such a floor it starts the return to town (``RETURN_TRIGGER``,
policy_town ``_should_start_town_return``; the Word of Recall scroll is not refused there).
"""
from __future__ import annotations

from dataclasses import replace

from hengbot.class_roles import plays_by_magic_commands

# action/action-limited.cpp:29 (also io/input-key-processor.cpp:419) and :80.
DUNGEON_MESSAGES = ("ダンジョンが魔法を吸収した！", "The dungeon absorbs all attempted magic!")
ARENA_MESSAGES = ("アリーナが魔法を吸収した！", "The arena absorbs all attempted magic!")
# The commands a NO_MAGIC dungeon refuses, as the menu walks' compiled command
# (me_menu_uses.compile_menu_key's prefix): the cast / absorbed-power ``m`` and the class power ``U``.
REFUSED_COMMANDS = frozenset({"m", "U"})
NO_MAGIC = "NO_MAGIC"
# The return a magic-dependent class starts on such a floor (policy_town ``_should_start_town_return``).
RETURN_TRIGGER = "magic-absorbed-dungeon"

STATE = "_magic_absorbed"

# scripts/magic_command_lint.py: the functions that build an ``m`` / ``U`` key ("module:qualname";
# a builder decides nothing, the producers that call it consult ``refused_here``) ...
COMPOSERS = frozenset({
    "arena:_power_key",
    "me_device_attacks:_prefix",
    "me_device_attacks:device_key",
    "me_device_attacks:device_target_key",
    "me_powerful_activation:racial_key",
    "me_powerful_activation:Effect.key",
    "me_powers:Power.key",
    "me_ranged_first:_fire_missile",
    "me_staff_sequence:<module>",
    "realm_spells:cast_key",
    # A stand-in spell's cast (a ``SpellMeans`` is made only by the realm_spells ``*_means``
    # factories, each behind ``castable``).
    "realm_spells:means_cast_key",
})
# ... and the producers whose gate the lint's call resolution cannot see, with where it is.
PRODUCERS_GATED_ELSEWHERE = frozenset({
    # The rows it sends are realm_attack_spells ``castable`` ones: ``held`` asks realm_spells ``success``.
    "realm_attack_spells:_cast",
})


def _fresh() -> dict:
    # dungeons: the dungeon ids whose absorption message the game printed in this life;
    # floor: the floor key of an arena refusal of a magic command (None: none).
    return {"dungeons": [], "floor": None}


def state(policy) -> dict:
    learned = getattr(policy, STATE, None)
    if learned is None:
        learned = _fresh()
        setattr(policy, STATE, learned)
    return learned


def dungeon_refuses_magic(policy, dungeon_id) -> bool:
    """``dungeon_id``'s definition has NO_MAGIC (static data; an unknown dungeon does not)."""
    info = (getattr(policy, "_dungeon_knowledge", None) or {}).get(dungeon_id)
    return info is not None and NO_MAGIC in info.flags


def destination_refused(policy, class_id, dungeon_id) -> bool:
    """``dungeon_id`` is no destination for this class: its fight and escape are the commands the
    dungeon absorbs."""
    return plays_by_magic_commands(class_id) and (
        dungeon_refuses_magic(policy, dungeon_id)
        or dungeon_id in state(policy)["dungeons"])


def _underground(snapshot) -> bool:
    return snapshot.dungeon_level > 0 and not snapshot.in_town


def _shows(snapshot, texts) -> bool:
    return any(text in line for line in snapshot.messages or () for text in texts)


def _completed_command(snapshot) -> str:
    receipt = snapshot.completed_operation_receipt or {}
    segments = receipt.get("accepted_segments") or ()
    return str(segments[0].get("keys", ""))[:1] if segments else ""


def observe(policy, snapshot) -> None:
    """Every board: learn the dungeon (or the arena floor) whose absorption message the game
    printed for a magic command."""
    learned = state(policy)
    if _underground(snapshot) and _shows(snapshot, DUNGEON_MESSAGES):
        dungeon = snapshot.floor_key[0]
        if dungeon not in learned["dungeons"]:
            learned["dungeons"].append(dungeon)
    elif (_shows(snapshot, ARENA_MESSAGES)
            and _completed_command(snapshot) in REFUSED_COMMANDS):
        learned["floor"] = list(snapshot.floor_key)


def refuses_magic(policy, snapshot) -> bool:
    """The game refuses ``m`` and ``U`` on this board's floor (the module docstring's rule)."""
    learned = getattr(policy, STATE, None) or _fresh()
    if learned["floor"] is not None and tuple(learned["floor"]) == tuple(snapshot.floor_key):
        return True
    return _underground(snapshot) and (
        dungeon_refuses_magic(policy, snapshot.floor_key[0])
        or snapshot.floor_key[0] in learned["dungeons"])


def annotate(policy, snapshot):
    """The board with ``magic_refused_here`` set (the decision's start, policy ``choose_key``)."""
    refused = refuses_magic(policy, snapshot)
    if refused == snapshot.magic_refused_here:
        return snapshot
    return replace(snapshot, magic_refused_here=refused)


def refused_here(snapshot) -> bool:
    """THE board predicate: the game refuses the magic commands (``m``, ``U``) here."""
    return bool(getattr(snapshot, "magic_refused_here", False))


def return_due(policy, snapshot) -> bool:
    """A magic-dependent class stands in a dungeon that absorbs its commands: go back to town."""
    return (_underground(snapshot) and snapshot.floor_key[2] == 0
            and destination_refused(policy, snapshot.player.class_id, snapshot.floor_key[0]))
