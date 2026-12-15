"""When a drained experience is worth a Potion of Restore Life Levels on its own.

Supervisor 2026-12-16 (in-game decision under the owner's 2026-12-15 delegation 「ゲームに関する決定は
君が判断してよい」), after n1-a life-550: exp 353,825 of max_exp 635,575 (44% below), Lv31 of the
Lv33 it had reached, drained by melee, gazes and nether breath, and never restored because the
restore (user 2026-09-22) was wanted only for a carried or stored Potion of Experience.

Game facts: while ``exp < max_exp`` a gain raises ``max_exp`` by only ``amount / 5``
(src/status/experience.cpp:22 gain_exp_64), so the drain slows growth as long as it stays;
``restore_level`` sets ``exp = max_exp`` (src/status/experience.cpp:56-66).  The potion is the
Temple's regular stock (src/store/articles-on-sale.cpp:316-318, base cost 400).

The one question here is the size of the drain; whether a restore is wanted now (the drain, or a
Potion of Experience waiting for it) is answered by ``HengbotPolicy._experience_restore_wanted``.
"""

from __future__ import annotations

from hengbot.model import PlayerState

# Below this share of max_exp (and with the level not lowered) the drain is left alone: no Temple
# look and no purchase for a few points that the next fights refill (supervisor 2026-12-16).
DRAIN_SHARE = 0.05


def drain_wants_restore(player: PlayerState) -> bool:
    """The printed drain is worth a restore by itself.

    A drain of at least ``DRAIN_SHARE`` of max_exp, or a level below the highest one reached
    (``level_drained``: bot-json-output.cpp ``player.lev < player.max_plv``).  The highest level
    reached is the printed stand-in for the level max_exp gives: they differ only after the
    DRAIN_EXP curse lowered max_exp itself (src/inventory/inventory-curse.cpp:248-265), which a
    restore cannot undo, so the exp drain is required as well.  None of the protocol-3 drain
    fields printed: False.
    """
    if not player.exp_drained or player.max_exp is None or player.max_exp <= 0:
        return False
    return bool(player.level_drained) or (
        player.max_exp - player.exp >= DRAIN_SHARE * player.max_exp)
