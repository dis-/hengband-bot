"""A counted rest in town, in place of the inn's night, for the absorbed *Destruction* before a
50F+ dive.

Supervisor decision 2026-12-03 (n1-c life-228, zombie Magic-Eater Lv50): the night before a 50F+
dive (me_inn_refill ``destruction_key``, owner 2026-11-15) was taken whenever the displayed
*Destruction* showed fewer uses than its count, 27 nights in 3.08 hours (8.8 an hour,
2026-12-03 03:06-06:10).  A night moves the game to the next 6:00 or 18:00
(world/world.cpp ``pass_game_turn_by_stay``): 40,075 game turns a night on average there (7,743 -
48,666), 77% of the window's 1.41 million game turns, and the Black Market's prices grow with the
game day (store/pricing.cpp: 2 x 1.01^(day - 1); life-228 day 373 -> 390 over the night of
2026-12-02/03).  The same uses come back resting: regenmagic (hpmp/hp-mp-regenerator.cpp:119-141)
adds ``regen * mult * (count + 13) / 240`` of the 0x10000 a use takes every world tick (10 game
turns), ``regen`` 197 doubled with Regeneration and doubled again resting (hp-mp-processor.cpp
:371-385), ``mult`` 30 + adj_mag_mana[INT] (rod_recharge ``absorbed_gain_per_tick``).  life-228
(INT index 32, adj_mag_mana 25, Regeneration, *Destruction* count about 45): one use in about 63
game turns resting; the replayed charges of the window were short by 12 uses on average at the
night (median 10, at most 34), about 800 game turns of rest (2,300 at most) for the 40,000 of a
night.

So the departure rests first (``key``): ``R`` with a count of player turns that covers the shortfall
at the board's speed (``rest_count``), on a cell with no adjacent hostile, while the regeneration
runs at its normal rate (not poisoned or cut: hp-mp-processor.cpp:397-402 sets it to 0; not weak,
fainting or starving: :357-365).  The lists shown before the rest are stale after it and read again
at the head of the next decision (me_inn_refill ``observe``, as after the night).  A rest the town
cuts short (a monster moving in view disturbs it, core/disturbance.cpp; the town at night) is tried
again up to ``REST_TRIES`` times a stay in town; past them, or when the regeneration does not run,
the inn's night answers as before.  The rest is the game's own wait, bounded by ``REST_TRIES``:
the town stage deadline does not count it (town_visit_plan ``is_game_wait``).
"""

from __future__ import annotations

from hengbot import ability_sources, rod_recharge
from hengbot.food_supply import speed_to_energy
from hengbot.model import STAT_NAMES

REST_REASON = "depart:destruction-rest"
# Counted rests a stay in town takes before the inn answers.  Three: the window above took no
# rest; a rest cut by a moving town monster (the night's town) is the expected failure, and one
# that keeps being cut is the inn's.
REST_TRIES = 3
# cmd-action/cmd-move.cpp:444-513: the count's prompt takes 0-9999.
REST_COUNT_MAX = 9999
# Player turns added to the computed count: the speed may drop mid-rest (a haste running out),
# which only lengthens each turn, and the list's whole uses hide part of a use.
REST_COUNT_MARGIN = 5
# The food states whose regeneration is the normal rate (hp-mp-processor.cpp:357-365).
REGEN_FOOD_STATES = frozenset({"normal", "full", "gorged", "hungry"})
_INT = STAT_NAMES.index("int")


def _int_index(player) -> int:
    indices = getattr(player, "stat_index", ()) or ()
    return int(indices[_INT]) if len(indices) > _INT else 0


def _regen(player) -> int | None:
    """The tick's regeneration while resting, None when it does not run at the normal rate."""
    if (player.poisoned or player.cut
            or getattr(player, "food_state", "unknown") not in REGEN_FOOD_STATES):
        return None
    regen = rod_recharge.PY_REGEN_NORMAL * rod_recharge.REST_FACTOR
    if ability_sources.ability_source_map(player).get("regenerate"):
        regen *= rod_recharge.REGENERATION_FACTOR
    return regen


def rest_count(player, count: int, shortfall: int) -> int | None:
    """The rest's count of player turns that refills ``shortfall`` uses of a power of ``count``
    copies, or None when the rest refills nothing (``_regen``)."""
    regen = _regen(player)
    if regen is None:
        return None
    ticks = rod_recharge.absorbed_refill_ticks(count, shortfall, _int_index(player), regen)
    if ticks is None:
        return None
    # A player turn takes 100 energy, a game turn gives speed_to_energy (player-processor.cpp:149).
    energy = speed_to_energy(player.speed)
    turns = -(-rod_recharge.game_turns(ticks) * energy // 100) + REST_COUNT_MARGIN
    return min(REST_COUNT_MAX, turns)


def key(policy, snapshot, record, *, count: int, shortfall: int) -> str | None:
    """The counted rest for ``shortfall`` uses of the absorbed *Destruction* (``count`` copies:
    only a Magic-Eater absorbs), else None (the inn answers): in town, off the store pages, no
    adjacent hostile, fewer than ``REST_TRIES`` rests this stay (``record``: me_inn_refill's
    stay)."""
    player = snapshot.player
    if (count <= 0 or not snapshot.in_town
            or snapshot.store is not None or player.recalling
            or record.rest_tries >= REST_TRIES
            or policy._physical_adjacent_hostiles(snapshot)):
        return None
    turns = rest_count(player, count, shortfall)
    if turns is None or turns <= 0:
        return None
    record.rest_tries += 1
    policy.last_reason = REST_REASON
    return f"R{turns}\r"
