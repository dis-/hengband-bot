"""The *Destruction* reserve: Word of Recall once the uses left run low on a 50F+ floor.

Supervisor 2026-12-21 (destruction-reserve-recall-1221, under the owner's standing grant of game
decisions; the owner confirmed it is within it), extending owner 2026-11-14 「敵への対処以前に手段が
尽きた時点で帰還させる。」 with an earlier trigger and the same response: n1-e life-022 (Magic-Eater
Lv40) explored Angband 79F with its absorbed *Destruction* at 5 of 15 (the recorded staff list,
turn 3051707) and spent it to 0 before the Recall (2026-12-21 02:16), with nothing left for the
way out.

The rule (``low``): on a floor the 50F+ rule refuses a character without the means (deep_admission
``stand``, the Castle's climb floor admitted as there), no quest floor, the means read, the
*Destruction* uses owned now (destruction_means ``owned_uses``: the absorbed charges available now
and the reliable carried staff charges; a scroll counts nothing) are 1 to
``DESTRUCTION_RESERVE_USES``.  Then the ordinary town return starts (policy_town
``_should_start_town_return``, ``RETURN_TRIGGER``): no descent, the return's own rung reads the
Recall below the emergency ladder, so the escapes and the fight stay as they are while it counts
down.  0 uses is the 11-14 rule's (destruction_use ``gap_here`` / ``means_spent_recall_key``).

Exempt: the finale (finale_descent's way down returns before this is asked; 99F/100F here) and a
character whose *Destruction* is the Chaos Warrior's spell: owned_uses counts its casts as the
mana above the escape reserve over the spell's cost, a pool a rest refills in a few hundred game
turns, so a reserve in casts would recall at every low-mana board.

The loop guard (town side): the departure asks one use for 50F+ (destruction_means
``departure_carried``; the depth table, policy_constants ``required_destruction_uses``, is the
purchase's target, not a gate), so a character may land with 6 uses or fewer.  The rule fires only
after the count fell during this trip: below the trip's highest count (``MEMORY``: reset in town,
seeded on the first board read in the dungeon).  Leaving town with 6 or fewer never fires it; the
11-14 rule ends that trip as before.  A restart forgets the highest count (the next board seeds it).

Absorbed charges come back with time; the rule reads the uses available now, and no rule rests
on the floor to regain them for this (owner 2026-11-25 「休憩で回数を戻せるなら休憩が先」 is the
stranded ranged means').
"""
from __future__ import annotations

from hengbot import deep_admission, destruction_means

# Supervisor 2026-12-21: n1-e life-022 had 5 left on 79F (one use more than the 50F row's 5).
DESTRUCTION_RESERVE_USES = 6
RETURN_TRIGGER = "destruction-reserve"
# {"peak": the trip's highest count, "fired": [dungeon, level, uses left] of the last firing}.
MEMORY = "_destruction_reserve"
FINALE_FIRST_DEPTH = 99   # angband_finale.FINALE_DEPTHS[0] (import cycle)


def _memory(policy) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None:
        memory = {"peak": None, "fired": None}
        setattr(policy, MEMORY, memory)
    return memory


def _counted(policy, snapshot) -> bool:
    """A board whose uses the rule reads: the dungeon, the means known, no *Destruction* spell."""
    from hengbot import destruction_use, realm_spells  # import cycle

    return (not snapshot.in_town and not destruction_use.means_unread(policy, snapshot)
            and realm_spells.destruction_spell(policy, snapshot) is None)


def observe(policy, snapshot) -> None:
    """Every decision: forget the trip in town, else raise the trip's highest count."""
    memory = _memory(policy)
    if snapshot.in_town:
        memory["peak"] = memory["fired"] = None
        return
    if _counted(policy, snapshot):
        uses = destruction_means.owned_uses(policy, snapshot)
        memory["peak"] = uses if memory["peak"] is None else max(memory["peak"], uses)


def applies_here(policy, snapshot) -> bool:
    """A floor the 50F+ rule refuses without the means, no quest floor, short of the finale."""
    from hengbot import deep_climb, destruction_use  # import cycle

    return (snapshot.dungeon_level < FINALE_FIRST_DEPTH
            and not destruction_use.quest_floor(policy, snapshot)
            and not deep_admission.verdict(
                snapshot.floor_key[0], snapshot.dungeon_level, "stand", False,
                lambda: deep_climb.on_floor(policy, snapshot)).admitted)


def low(policy, snapshot) -> bool:
    """The uses left are 1 to ``DESTRUCTION_RESERVE_USES``, below this trip's highest count."""
    if not _counted(policy, snapshot) or not applies_here(policy, snapshot):
        return False
    uses = destruction_means.owned_uses(policy, snapshot)
    peak = _memory(policy)["peak"]
    return (0 < uses <= DESTRUCTION_RESERVE_USES
            and peak is not None and peak > DESTRUCTION_RESERVE_USES)


def return_due(policy, snapshot) -> bool:
    """``low``, noted for the floor tally (``fired``: dungeon, level, uses left)."""
    if not low(policy, snapshot):
        return False
    _memory(policy)["fired"] = [snapshot.floor_key[0], snapshot.dungeon_level,
                                destruction_means.owned_uses(policy, snapshot)]
    return True
