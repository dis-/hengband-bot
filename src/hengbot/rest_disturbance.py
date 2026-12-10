"""Whether a hostile known only by telepathy or detection can end the player's rest.

The ESP-threat rest rule (policy_combat ``_esp_threat_assess``, user 2026-09-21/22) answers the
rest that "awake monsters known only through telepathy/detection interrupt".  The game ends a rest
(core/disturbance.cpp ``disturb``) on a moving monster the player perceives (``monster.ml``,
telepathy included) only when (monster-floor/monster-move.cpp:457-463):

* ``disturb_move`` (off by default, game-option/option-types-table.cpp:235) -- any move;
* ``disturb_near`` (on, :243) and the monster is in the player's view and projectable -- the
  same holds when it comes into view (monster/monster-update.cpp:505-508);
* ``disturb_high`` (on, :237) and the race was killed before and its level is the player's level
  or above;
* ``disturb_unknown`` (on, :240) and the race was never killed.

The board prints a monster's level only once its race was killed and never for a kage
(bot/bot-json-output.cpp:401-405, ``MonsterState.displayed_level``), so a sensed hostile out of
the player's line whose printed level is below the player's moves without ending the rest: the
rest is not interrupted by it, and the ESP-threat rule has nothing to replace.  When it comes into
the player's view the rest ends (``disturb_near``) and the board's visible-hostile rules answer it,
as for a character without telepathy.  Shallower than 50F only (``ends_rest``).  The options are read at their defaults, as recall_wait_rest
and deep_detection_rod read them.

Coordinator 2026-12-10 (owner request 2026-12-10, the Mind Flayer Magic-Eater's slow dives):
n1-b life-444 (Lv20-35, innate telepathy) read the esp-threat Recall 67 times in its life.  Of its
277 in-dungeon Recall reads at 15-39F (the snapshots' boards before each), 66 were the ESP-threat
leave (rest wanted, strong tier, no feasible fight).  With the monsters that cannot end the rest
left out, 52 of the 66 no longer leave (25 rest, 20 explore, 7 hunt); none of the 66 had tiered
monsters that could act on the player before its next decision (a line of fire, or a path within
its moves) for half its HP (tests/test_n1b_444_esp_quiet_rest_1210_recorded.py).
"""

from __future__ import annotations

from hengbot import line_of_fire
from hengbot.deep_admission import DEEP_FLOOR_DEPTH


def ends_rest(policy, snapshot, monster) -> bool:
    """``monster`` (a sensed hostile) can end a rest the player takes now: its race never killed
    or a kage (no printed level, ``disturb_unknown``), of the player's level or above
    (``disturb_high``), or with a line to the player (``disturb_near``; the ``danger`` reading,
    the unknown grids open for an awake monster).

    On a 50F+ floor every sensed hostile is read as ending the rest, as before 2026-12-10: the
    order of 2026-12-10 leaves the 50F+ rules unchanged (the deep floors' sensed-T1, teleport and
    *Destruction* rules, and the 80F+ work in progress, read this rest slot as it was)."""
    if snapshot.dungeon_level >= DEEP_FLOOR_DEPTH:
        return True
    level = monster.displayed_level
    if level is None or level >= snapshot.player.level:
        return True
    return line_of_fire.danger(policy, snapshot, monster)
