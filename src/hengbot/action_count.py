"""The p95 count of a monster's actions before the player's next action, by the game's energy law.

Game (C:/hengband/src): every game turn a monster gains ``speed_to_energy(speed)``
(core/speed-table.cpp:32-60) and acts when its ``energy_need`` reaches 0, which then grows by
``ENERGY_NEED()`` (monster/monster-processor.cpp:675-681); the player alike
(core/player-processor.cpp:149-152), an ordinary action adding ``energy_use * ENERGY_NEED() / 100``
with ``energy_use`` 100 (:376-378).  ``ENERGY_NEED()`` is ``randnor(100, 25)``
(core/speed-table.h:6): an action costs a normal draw, not a flat 100.

``policy._monster_actions`` capped one player action's count at the energy ratio's floor plus one
boundary-phase action, as if every action cost 100, and reads this count since 2026-11-29 (the one
count of a monster's actions; supervisor 2026-11-29).  With the draws the count goes past the cap: せっかくだから『コンバット越前』 (speed +60, 47 energy a game turn) against n1-b life-423
(+14, 24) takes 2 actions by that cap, but 3 or more in 21% of the player's actions (0: 1%, 1: 25%,
2: 52%, 3: 20%, 4: 2%; ``p95`` 3).  On 2026-11-29 16:56 three of its rockets of 250 (min(hp/4, 800)
halved by the worn shard resistance, mspell-damage-calculator.cpp:81-83) landed between the player's
Word of Recall and its next action, at HP 507.

``p95``: the smallest count whose share of the player's actions is at least ``SHARE``, sampled
over ``SAMPLED_ACTIONS`` player actions from a fixed seed (deterministic; one sampling per pair of
energies, memoised).  The draw is Python's normal law for the game's table-driven ``randnor``.
"""

from __future__ import annotations

import random
from functools import lru_cache

# core/speed-table.h:6 ENERGY_NEED() randnor(100, 25).
ENERGY_NEED_MEAN = 100
ENERGY_NEED_SPREAD = 25
# The share of the player's actions the count covers (the 即死 test's p95).
SHARE = 0.95
# Player actions sampled per pair of energies: the p95 count of the pair of 2026-11-29 (47 against
# 24) is the same 3 from 2,000 to 200,000 samples; 20,000 costs about 40 ms once per pair.
SAMPLED_ACTIONS = 20000
SEED = 0


@lru_cache(maxsize=None)
def p95_by_energy(monster_energy: int, player_energy: int) -> int:
    draw = random.Random(SEED).gauss
    monster_need = draw(ENERGY_NEED_MEAN, ENERGY_NEED_SPREAD)
    player_need = draw(ENERGY_NEED_MEAN, ENERGY_NEED_SPREAD)
    counts: dict[int, int] = {}
    taken = sampled = 0
    while sampled < SAMPLED_ACTIONS:
        monster_need -= monster_energy
        if monster_need <= 0:
            monster_need += draw(ENERGY_NEED_MEAN, ENERGY_NEED_SPREAD)
            taken += 1
        player_need -= player_energy
        if player_need <= 0:
            player_need += draw(ENERGY_NEED_MEAN, ENERGY_NEED_SPREAD)
            counts[taken] = counts.get(taken, 0) + 1
            taken = 0
            sampled += 1
    covered = 0
    for count in sorted(counts):
        covered += counts[count]
        if covered >= SHARE * SAMPLED_ACTIONS:
            return count
    return max(counts)


def p95(policy, monster_speed: int, player_speed: int) -> int:
    """The p95 count of the monster's actions before the player's next action (module docstring)."""
    return p95_by_energy(policy._speed_energy(monster_speed), policy._speed_energy(player_speed))
