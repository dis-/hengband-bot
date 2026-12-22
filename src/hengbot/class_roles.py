"""Which way each supported class is played (one reading for every class check).

Owner 2026-11-26 (verbatim): 「n1-aとn1-bは自由なキャラクタと戦略で勝利を目指すこと。」
「1体は魔道具術師以外にして」.  The supervisor chose a Rogue (盗賊) played exactly like the
Warrior: melee, a launcher and the carried staffs, wands, rods, scrolls and potions (the
Rogue's magic-device skill, class-info.cpp ``c_dev 37 / x_dev 12`` against the Warrior's
``18 / 7``, makes the carried devices reliable; the device rules read the board's skill,
destruction_means.device_success), and its Sorcery spells as one more means of the
capabilities those rules already have (``casts_realm_spells``, realm_spells).

* ``plays_as_warrior``: the classes the Warrior's rules drive (the Home catalogue errands,
  the dominated-gear disposal, the Warrior's quest plan rows).  The Magic-Eater keeps its
  own rules (``PLAYER_CLASS_MAGIC_EATER`` checks); class-table numbers that really differ
  between Warrior and Rogue (blows, shots) live in equipment_class_profile.
* ``realm_books_unusable``: the classes whose realm books the bot never reads (the
  Warrior and the Berserker have no realm), so every book is an unusable book
  (policy_helpers ``unusable-book``).  The Magic-Eater (no realm) keeps its own book rules
  (unwanted_kinds, item_fate).
* ``casts_realm_spells``: the classes that cast their realm's book spells (the Rogue, owner
  2026-11-26 「盗賊は魔法を使える。無視する戦略ならばそれも良いが、多少なり使うと大きく助けになる。」).
  Its own realm's four books are kept and read (realm_spells, realm_spell_book; the third and
  fourth since the supervisor 2026-11-27); the other realms' cheap books stay unwanted
  (unwanted_kinds) and their third and fourth books sale loot (item_fate ``unused-book``).
* ``refused_by_anti_magic``: the classes whose ``m`` the bot uses (the realm casters' spells,
  the Magic-Eater's absorbed powers), so a worn NO_MAGIC (反魔法) takes a means away: the game
  refuses ``m`` under anti-magic for every class but the Berserker and the Smith
  (io/input-key-processor.cpp:424-455 「反魔法バリアが魔法を邪魔した！」, no turn passes; the
  Warrior's ``m`` is refused at :410 anyway); so is the Magic-Eater's powerful activation
  (racial/racial-switcher.cpp:208 cmd_limit_cast).  The study ``G`` (:372-383), the race powers,
  scrolls and devices are not (equipment_rules ``search_banned_flags``, item_fate
  ``anti-magic``, realm_spells ``anti_magic_worn``).
* ``plays_by_magic_commands``: the classes whose fight and escape are the commands a NO_MAGIC
  dungeon absorbs (the Magic-Eater: its attacks, detections, heals and escapes are the absorbed
  powers ``m`` and the Powerful Activation ``U``; n1-e life-004 2026-12-08 in the Anti-magic
  cave).  The Rogue plays as the Warrior (melee, scrolls, devices) and its spells are one more
  means, so it is not one.  Such a class takes no NO_MAGIC dungeon as a destination and leaves
  one (magic_absorption).
* ``keeps_device_staves``: the classes that use a staff as the carried item (coordinator
  2026-12-01, owner 「破壊の杖を守るような動きを入れる」): every class but the Magic-Eater, which
  absorbs it (its own rules: me_device_policy, the capped staff destroyed by home_fate), and the
  Berserker, which cannot use a device (destruction_means ``device_success`` 0).  Its Staff of
  *Destruction* is never sold, destroyed or dropped (never_dispose ``kept_staff``).
* ``fights_finale_with_devices``: the class whose 99F/100F finale is the absorbed devices' plan
  (the Magic-Eater); every other class the bot plays as the Warrior fights it in melee
  (finale_style, supervisor 2026-12-05).
* ``class_row``: a strategy's ``*_by_class`` row for the class, the Warrior's row for a
  class played as the Warrior when the file names no row of its own (strategy/quests).

The Warrior-Mage (魔法戦士, class 6; owner 2026-12-22 「n1-bはゴーレムやクラッコンではあまり差がない
ことが分かった。次から別の職業をトライする枠にして」, the supervisor's choice: realm1 Arcane, fixed for
the class by player/player-realm.cpp:59, realm2 Chaos, :77) answers each predicate as follows:

* ``plays_as_warrior`` yes: a melee class (class-info.cpp:112-115 c_thn 50 / x_thn 15, blows num 5,
  wgt 70, mul 3) whose fight is the Warrior's rules; its spells are one more means, as the Chaos
  Warrior's.  So ``class_row`` / ``class_listed`` fall back to the Warrior's rows.
* ``realm_books_unusable`` no: it reads both realms' books.
* ``casts_realm_spells`` yes: its Chaos realm2's escape, Teleport Other and Word of Destruction (the
  *Destruction* means without a staff stock, as the Chaos Warrior's) and its Arcane realm1's Blink
  and Teleport (realm_spells ARCANE, CHAOS_SECOND).
* ``refused_by_anti_magic`` yes: it casts ``m``, which input-key-processor.cpp:424-455 refuses
  under anti-magic as any caster's.
* ``plays_by_magic_commands`` no: melee, scrolls and devices are its fight; a NO_MAGIC dungeon
  takes only one more means.
* ``keeps_device_staves`` yes: its device skill (c_dev 35 / x_dev 10, near the Rogue's 37 / 12)
  uses a carried staff; a Staff of *Destruction* stays a means beside Word of Destruction.
* ``fights_finale_with_devices`` / ``fights_finale_with_spells`` no: this class's 99F/100F finale
  is not planned yet (stage 1), so finale_style gives it the melee finale of a class played as the
  Warrior.
"""
from __future__ import annotations

from typing import Any, Mapping

PLAYER_CLASS_WARRIOR = 0  # src/player-info/class-types.h
PLAYER_CLASS_ROGUE = 3
PLAYER_CLASS_WARRIOR_MAGE = 6
PLAYER_CLASS_CHAOS_WARRIOR = 7
PLAYER_CLASS_MAGIC_EATER = 16
PLAYER_CLASS_BERSERKER = 23

# The Chaos Warrior (supervisor 2026-12-14, owner 「n1-aは魔道具術師以外を選択する必要がある」): a
# melee class played as the Warrior, casting its Chaos realm's escape, Teleport Other and Word of
# Destruction (realm_spells CHAOS) as one more means of the rules that use them.
WARRIOR_PLAY_CLASSES = frozenset({PLAYER_CLASS_WARRIOR, PLAYER_CLASS_ROGUE,
                                  PLAYER_CLASS_WARRIOR_MAGE, PLAYER_CLASS_CHAOS_WARRIOR})
# Classes whose realm books the bot never reads.
BOOKLESS_PLAY_CLASSES = frozenset({PLAYER_CLASS_WARRIOR, PLAYER_CLASS_BERSERKER})
# Classes that cast their realm's book spells (realm_spells).
CASTER_PLAY_CLASSES = frozenset({PLAYER_CLASS_ROGUE, PLAYER_CLASS_WARRIOR_MAGE,
                                 PLAYER_CLASS_CHAOS_WARRIOR})


def plays_as_warrior(class_id: Any) -> bool:
    """The class the Warrior's rules drive (Warrior, Rogue, Warrior-Mage, Chaos Warrior)."""
    return class_id in WARRIOR_PLAY_CLASSES


def realm_books_unusable(class_id: Any) -> bool:
    """Every realm book is unusable to this class as the bot plays it."""
    return class_id in BOOKLESS_PLAY_CLASSES


def casts_realm_spells(class_id: Any) -> bool:
    """The class casts its realm's book spells as the bot plays it (the Rogue)."""
    return class_id in CASTER_PLAY_CLASSES


def refused_by_anti_magic(class_id: Any) -> bool:
    """A worn NO_MAGIC refuses this class's ``m`` as the bot plays it (a realm caster's spells,
    the Magic-Eater's absorbed powers)."""
    return casts_realm_spells(class_id) or class_id == PLAYER_CLASS_MAGIC_EATER


def casts_absorbed_powers(class_id: Any) -> bool:
    """The class casts the absorbed device powers (the Magic-Eater; its spell stat is the INT,
    ClassMagicDefinitions.jsonc MAGIC_EATER "magic_status")."""
    return class_id == PLAYER_CLASS_MAGIC_EATER


def plays_by_magic_commands(class_id: Any) -> bool:
    """The class's fight and escape are the commands a NO_MAGIC dungeon absorbs (the
    Magic-Eater)."""
    return casts_absorbed_powers(class_id)


def keeps_device_staves(class_id: Any) -> bool:
    """The class uses a staff as the carried item (not absorbed, not unusable)."""
    return class_id not in (PLAYER_CLASS_MAGIC_EATER, PLAYER_CLASS_BERSERKER)


def fights_finale_with_devices(class_id: Any) -> bool:
    """The class fights the 99F/100F finale with its absorbed devices (the Magic-Eater: the
    angband_finale plan, owner 2026-11-20); finale_style reads it."""
    return class_id == PLAYER_CLASS_MAGIC_EATER


def fights_finale_with_spells(class_id: Any) -> bool:
    """The class fights the 99F/100F finale with its realm's attack spell (the Chaos Warrior's
    Mana Storm, owner 2026-12-16 「最終戦を魔力の嵐で戦う」); finale_style reads it."""
    return class_id == PLAYER_CLASS_CHAOS_WARRIOR


def class_row(rows: Mapping[str, Any] | None, class_id: Any, default: Any = None) -> Any:
    """``rows[str(class_id)]``; a class played as the Warrior falls back to the Warrior's row."""
    if not rows:
        return default
    key = str(class_id)
    if key in rows:
        return rows[key]
    if plays_as_warrior(class_id) and str(PLAYER_CLASS_WARRIOR) in rows:
        return rows[str(PLAYER_CLASS_WARRIOR)]
    return default


def class_listed(classes, class_id: Any) -> bool:
    """``class_id`` in a strategy's class list; a class played as the Warrior is listed with it."""
    classes = tuple(classes or ())
    return class_id in classes or (plays_as_warrior(class_id) and PLAYER_CLASS_WARRIOR in classes)
