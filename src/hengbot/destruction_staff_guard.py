"""The carried Staff of *Destruction* kept out of fire and acid (owner 2026-12-01).

Owner, verbatim: 「n1-a 破壊の杖を何本失ったか数えて、破壊の杖を守るような動きを入れる必要がある」.

The count (n1-a life-546, Rogue CL47-48, 2026-11-28 22:51 to 12-01 07:36; the messages of the
124 snapshot archives): 30 staves bought (2,313,988 gold) and 6 picked up; 34 lost -- 15 empty
ones sold by the bot (answered by never_dispose ``kept_staff``) and 19 destroyed in the pack by
an attack, one in 21 of the 403 trips that left town with a staff (18 of them at 40F or deeper).
Of the 19: fire 13 (fire bolts and balls, a half-orc's burning blow, a fire trap's board), acid 4
(three acid breaths, a shoggoth's acid touch), chaos 1 (純ログルス), 1 whose cause the board did
not show; 15 of them had charges (57 charges lost).  On every one of the 19 boards the character
had the fire and acid resistance of its equipment and no opposition (the status bar's
resist_fire / resist_acid never shown on those boards).  The attacker was in view on 12, an
unseen caster ("何かが...") on 5.

The game (C:/hengband/src): a staff hates fire and acid (object-broken.cpp BreakerFire::hates,
BreakerAcid::hates; not cold, not lightning).  fire_dam / acid_dam (player-damage.cpp:131-232)
roll each staff of the pack at 1% / 2% / 3% for damage below 30 / below 60 / from 60
(inventory-damage.cpp:29-60, ``evaluate_percent`` per unit), unless the player is immune
(the damage is 0 first) or has both the lasting resistance and the opposition
(``!(double_resist && has_resist_*)``).  Monster blows of FIRE / ACID go through the same calls
(monster-attack-switcher.cpp:416,439), as do the fire and acid traps (trap.cpp:364,370); chaos
rolls fire at 2% unless the chaos resistance (then 1 in 9, effect-player-resist-hurt.cpp:263-266),
which no opposition answers.

The answer (``oppose_key``): while the pack holds a charged staff of a class that uses it
(class_roles ``keeps_device_staves``; a Magic-Eater's absorbed power has no item to lose), an
element of the two is exposed (not immune, the lasting resistance held so one drink closes the
pair, the opposition not running: oneshot_breath ``opposed``), and a shown hostile that is awake
(t1_spell_range ``can_act``) has that element's bolt, ball or breath within the spell range
(``SPELL_RANGE``), or its blow within ``BLOW_REACH``, or this board shows an unseen caster's
fire or acid spell (``UNSEEN_MARKS``): drink the opposition.  Resist Heat (30 gold,
BaseitemDefinitions sval 30) answers fire alone; the Potion of Resistance both, down to
``RESISTANCE_KEPT`` carried for the 2026-11-05 rule (resist_potion).  No potion, no drink: the
rung never stops anything.  The rung stands right below resist_potion's (dungeon_ladder,
floor-avoidance), so the 11-05 drink and the threat tiers' leave answer first; an approved quest
plan's floor is its plan's (as oneshot_breath).
"""

from __future__ import annotations

from hengbot import ability_sources, healing_reserve, monster_memory, t1_spell_range
from hengbot.class_roles import keeps_device_staves
from hengbot.destruction_means import charged_staves
from hengbot.item_reservation import reserved_item_command
from hengbot.model import SV_POTION_RESISTANCE, TVAL_POTION, game_distance
from hengbot.oneshot_breath import LASTING_SOURCES, SV_POTION_RESIST_HEAT, ULTIMATE_RESISTANCE, opposed

QUAFF_REASON = "staff-guard:oppose"

# The two elements whose damage rolls a carried staff (object-broken.cpp hates).
ELEMENTS = ("fire", "acid")
SPELLS = {"fire": frozenset({"BO_FIRE", "BA_FIRE", "BR_FIRE"}),
          "acid": frozenset({"BO_ACID", "BA_ACID", "BR_ACID"})}
BLOW_EFFECTS = {"fire": "FIRE", "acid": "ACID"}
# The game's spell range (t1_spell_range: angband-system.cpp:45-48, mspell-attack.cpp:320).
SPELL_RANGE = t1_spell_range.SPELL_RANGE
# A blow reaches from contact; two cells leaves the monster a step before its blow (a monster
# faster than the player moves and hits before the next board: n1-a life-546 8442758).
BLOW_REACH = 2
# An unseen caster's fire or acid on this board (mspell messages, "何か" is the unseen name).
UNSEEN_NAMES = ("何か", "Something", "It ")
UNSEEN_MARKS = {"fire": ("ファイア・ボルト", "ファイア・ボール", "火炎のブレス",
                         "fire bolt", "fire ball", "breathes fire"),
                "acid": ("アシッド・ボルト", "アシッド・ボール", "酸のブレス",
                         "acid bolt", "acid ball", "breathes acid")}
# Potions of Resistance left for the 2026-11-05 rule (resist_potion: a breath or ball fight whose
# three turns take half the HP); EMERGENCY_POTION_CARRY_TARGET 10 are carried.  Constructed:
# three keeps a drink for the 11-05 rule through the potion's 21-40 turns twice over.
RESISTANCE_KEPT = 3
DRINKS = ((SV_POTION_RESIST_HEAT, frozenset({"fire"})),
          (SV_POTION_RESISTANCE, frozenset(ELEMENTS)))


def applies(policy, snapshot) -> bool:
    """A dungeon floor that is not an approved quest plan's (as oneshot_breath)."""
    if (snapshot.in_town or snapshot.store is not None or snapshot.inside_arena
            or snapshot.dungeon_level <= 0):
        return False
    quest_id = snapshot.floor_key[2]
    return not (quest_id and policy.approved_quest_strategy(quest_id) is not None)


def guarded(snapshot) -> tuple:
    """The carried charged Staves of *Destruction* of a class that uses them as items."""
    if not keeps_device_staves(snapshot.player.class_id):
        return ()
    return charged_staves(snapshot.inventory)


def exposed(player) -> frozenset:
    """The elements whose next hit rolls the staff and one drink would close: not immune, the
    lasting resistance held (the drink adds the second layer), the opposition not running."""
    sources = ability_sources.ability_source_map(player)
    ultimate = player.status_bar is not None and ULTIMATE_RESISTANCE in player.status_bar
    running = opposed(player)
    return frozenset(
        element for element in ELEMENTS
        if element not in player.immunities and element not in running
        and (ultimate or sources.get(f"resist_{element}", frozenset()) & LASTING_SOURCES))


def _race_elements(knowledge, distance: int) -> set:
    found = set()
    for element in ELEMENTS:
        if distance <= SPELL_RANGE and SPELLS[element] & knowledge.abilities:
            found.add(element)
        if distance <= BLOW_REACH and any(blow.effect == BLOW_EFFECTS[element]
                                          for blow in knowledge.blows):
            found.add(element)
    return found


def threatened(policy, snapshot) -> frozenset:
    """The elements an attacker can bring on the player before the next board: a shown awake
    hostile's spell or blow in reach, or an unseen caster's line on this board."""
    found = set()
    knowledge = policy._monrace_knowledge
    player_at = snapshot.player.position
    for monster in monster_memory.shown_by_index(snapshot).values():
        race = knowledge.get(monster.race_id)
        if (race is None or not monster.hostile
                or not t1_spell_range.can_act(policy, snapshot, monster)):
            continue
        found |= _race_elements(race, game_distance(monster.position, player_at))
    for message in snapshot.messages:
        if message.startswith(UNSEEN_NAMES):
            found.update(element for element, marks in UNSEEN_MARKS.items()
                         if any(mark in message for mark in marks))
    return frozenset(found)


def _drink(policy, snapshot, needed: frozenset):
    """The carried potion that closes ``needed`` (Resist Heat first for fire alone), else one that
    closes part of it; a Potion of Resistance only above ``RESISTANCE_KEPT`` and the finale's carry
    (healing_reserve ``withheld``)."""
    held = []
    for sval, elements in DRINKS:
        potion = next((item for item in snapshot.inventory
                       if item.tval == TVAL_POTION and item.sval == sval and item.aware
                       and item.count > (RESISTANCE_KEPT if sval == SV_POTION_RESISTANCE else 0)
                       and not healing_reserve.withheld(policy, snapshot, item)),
                      None)
        if potion is not None:
            held.append((potion, elements))
    whole = next((potion for potion, elements in held if needed <= elements), None)
    return whole or next((potion for potion, elements in held if elements & needed), None)


def oppose_key(policy, snapshot) -> str | None:
    """The drink that keeps the carried staff out of the next fire or acid hit, else None."""
    if not applies(policy, snapshot) or not guarded(snapshot):
        return None
    needed = exposed(snapshot.player) & threatened(policy, snapshot)
    if not needed:
        return None
    potion = _drink(policy, snapshot, needed)
    if potion is None:
        return None
    policy.last_reason = QUAFF_REASON
    return reserved_item_command(policy, snapshot, "quaff", potion)
