"""An approved quest's offence row met by an absorbed attack power (``required_force.absorbed_attack``).

Owner 2026-11-29 (verbatim): 「魔道具術師は開始直後にマジックミサイルを取り込むだけでQ34をクリアできる。
後回しにする理由は薄い。」  This narrows the 2026-10-29 decision (the Magic-Eater's Q34 rows count no
device: 「魔道具の威力は数えない」) for the quest whose profile names the row.

The row ``{"race": <r_idx>, "uses": <n>}``: a character holding absorbed attack uses that hurt
``race`` (me_device_attacks.held_powers / devices_against: the board's own lists, any class that
absorbs) meets the offence floor by the absorbed attack's expected damage per action against that
race, as its blows would (attack_expectation.devices_against), while those uses number at least
``uses``.  Short of them the blows alone are measured, as before.

QUEST_34 (strategy/quests/QUEST_34.jsonc): the offence floor is the melee row against the mobile
Killer bee (r_idx 174, lib/edit/MonraceDefinitions.jsonc: hit_point 2d4, at most 8); the
stationary death swords and cloaker are the plan's thrown torches' (or its
quest-strategy:ranged-fire:magic-eater shots').  Magic Missile (src/cmd-item/cmd-zapwand.cpp:202-203,
``Dice::roll(2 + lev / 10, 6)``: 2d6 at CL1-9, at least 2 a hit) kills the bee in ceil(8 / 2) = 4
uses at worst.  The Magic-Eater's birth outfit carries a Wand of Magic Missile
(src/birth/initial-equipments-table.cpp:135-139) with 9-17 charges (BaseitemDefinitions.jsonc:10005
parameter_value 17, src/object-enchant/others/apply-magic-others.cpp:83-87 pval/2 + 1d((pval+1)/2)),
which the first town decision absorbs (``magic-eater:absorb``); the Magic shop sells the wand too
(src/store/articles-on-sale.cpp:427, base cost 200, BaseitemDefinitions.jsonc:10008).  Absorbed
wand charges come back with game time (me_device_attacks.restorable_powers).
"""

from __future__ import annotations

from hengbot import attack_expectation, me_device_attacks


def requirement(force) -> dict | None:
    row = force.get("absorbed_attack") if isinstance(force, dict) else None
    return row if isinstance(row, dict) else None


def uses(policy, snapshot, race_id: int) -> int:
    """The charged absorbed attack uses that hurt ``race_id`` (rods count one when ready)."""
    flags = me_device_attacks.race_id_flags(policy, race_id)
    level, total = snapshot.player.level, 0
    for power, row in me_device_attacks.held_powers(policy):
        if (power.group_only or power.shape == "sight"
                or me_device_attacks.expected_damage(power, level, flags) <= 0):
            continue
        if power.kind == "rod":
            total += int(me_device_attacks._available(power, row))
        elif isinstance(row.get("current"), int):
            total += max(0, row["current"])
    return total


def per_action(policy, snapshot, force) -> float:
    """The absorbed attack's expected damage per action against the row's race, when the uses
    held reach the row (else 0: the blows alone are measured)."""
    row = requirement(force)
    if row is None:
        return 0.0
    race_id = int(row["race"])
    if uses(policy, snapshot, race_id) < int(row["uses"]):
        return 0.0
    return attack_expectation.devices_against(policy, snapshot, race_id)
