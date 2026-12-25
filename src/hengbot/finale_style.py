"""How a character fights the 99F/100F finale: the one class seam of the finale modules.

Supervisor 2026-12-05 (stage S1 of the melee finale design, jsonlog/n1a-melee-finale-design-1205.md
section 8), after the owner's 2026-12-05 「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、必要な
ステータスや物資を逆算する時期」: the finale was written for the Magic-Eater alone, and every finale
module asked ``class_id == 16`` on its own (angband_finale ``magic_eater``).  A second way to fight
it (n1-a's melee Rogue) needs one place that says which way a character fights, so the finale
modules read this and never the class (scripts/finale_style_lint.py).

* ``DEVICE``: the Magic-Eater's plan -- the absorbed Rockets from a stand, teleport on a summon or
  a hit below 800 (angband_finale, angband_finale_battle; owner 2026-11-20).
* ``MELEE``: the classes the bot plays as the Warrior (class_roles ``plays_as_warrior``: the
  Warrior, the Rogue) -- adjacent to the target, *Healing* below 800 (the design's sections 3-7).
* ``SPELL``: the Chaos Warrior (class_roles ``fights_finale_with_spells``; owner 2026-12-16
  「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすいことが多い」) -- the DEVICE
  plan with Mana Storm as the attack (mana_storm: the figures; spell_finale: the town side).  A
  Chaos Warrior of the Demon realm is SPELL too and never ready (spell_finale's ``realm`` row).
* None: no finale plan for the class.

``ACTIVE_STYLES`` are the styles whose finale is played: the 95F exploration's preparation, the
cap's lift, the descent and the battle.  The melee battle loop (stage S4) is not written, so
``MELEE`` is not among them: a melee character stays under the 95F cap exactly as before, and
only the town-side readiness and keeps of stage S2 read ``MELEE`` (melee_finale).  ``SPELL`` is
not among them either until its preparation phase is written (spell_finale
``PREPARATION_IMPLEMENTED``; its battle is written): its readiness is reported, its stock kept
and its book bought and learned; the character explores under the 95F cap and fights in melee
below it.
"""
from __future__ import annotations

from hengbot.class_roles import (fights_finale_with_devices, fights_finale_with_spells,
                                 plays_as_warrior)

DEVICE = "device"
MELEE = "melee"
SPELL = "spell"
STYLES = (DEVICE, MELEE, SPELL)
# The styles whose finale is played (prepared, lifted, descended to and fought).  MELEE joins
# only with its battle loop (stage S4: scripts/finale_style_lint.py checks the two together);
# SPELL with its preparation phase and every readiness row met (spell_finale
# ``PREPARATION_IMPLEMENTED``).
ACTIVE_STYLES = frozenset({DEVICE})


def finale_style(snapshot) -> str | None:
    """``DEVICE``, ``SPELL``, ``MELEE`` or None for the character of ``snapshot``."""
    class_id = getattr(getattr(snapshot, "player", None), "class_id", None)
    if fights_finale_with_devices(class_id):
        return DEVICE
    if fights_finale_with_spells(class_id):
        return SPELL
    if plays_as_warrior(class_id):
        return MELEE
    return None


def attacks_beside_melee(snapshot) -> bool:
    """The character has a main attack other than the blow: the absorbed devices (``DEVICE``) or
    the finale's attack spell (``SPELL``).  Its reader is the town search's destination floor
    (destination_band_floor)."""
    return finale_style(snapshot) in (DEVICE, SPELL)


def spell(snapshot) -> bool:
    """The Mana Storm plan (spell_finale: its readiness, its kept stock)."""
    return finale_style(snapshot) == SPELL


def device(snapshot) -> bool:
    """The Magic-Eater's plan (the device battle, its supplies and its loadout)."""
    return finale_style(snapshot) == DEVICE


def active(snapshot) -> bool:
    """The character's finale is played (``ACTIVE_STYLES``)."""
    return finale_style(snapshot) in ACTIVE_STYLES
