"""A room sweep's floor left once its survival supplies are spent: the one reading of Word of Recall
for it, read while a reserve of teleports is left for the recall's countdown.

n1-c life-241 (Quest 33, 2026-12-17 14:45:40-14:54:30, Zombie Magic-Eater Lv46, max HP 982, +14):
the ten Potions of Healing were drunk by 14:48:16; from 14:48:22 the absorbed Teleportation and then
the Teleportation scrolls were spent one a board (quest_plan_base ``_below_line``: below the plan's
40% line with no potion it teleports again, quiet landing or not); the last scroll was read at
14:48:40, the absorbed staff was found empty at 14:53:25 on a landing with 103 hostiles in view, and
the player died there at 14:54:30 with a Scroll of Word of Recall in the pack.  QUEST_33 never reads
Recall for a shortage of Teleportation (``recall_below_teleports`` 0, owner 2026-11-19
「Q33内ではテレポートの巻物の不足による帰還は却下する」), and no rung looked at both supplies at once.
The same end, n1-b life-418 (2026-11-25): every scroll read under ``emergency:teleport``, the absorbed
power then empty, the death on a crowded board (quest_summon_answer ``emergency_scroll_substitute``).

The leave (coordinator 2026-12-17, q33-leave-when-spent-1217): on a room sweep's floor whose plan
has no scroll-count leave of its own (``recall_below_teleports`` 0; QUEST_25 keeps its own 5), once

 * no Potion of Healing or stronger is carried (quest_plan_base ``healing_potion_count`` 0), and
 * the teleports in hand -- the Teleportation scrolls plus the absorbed Staff of Teleportation's
   charges -- are down to ``LEAVE_TELEPORT_RESERVE``, and
 * a Scroll of Word of Recall can be read,

the floor is given up (quest_give_up ``leave_key``: the quest fails) and Recall is read at once, the
reserve kept for its countdown.  Without a readable Recall nothing changes: a walk over this floor to
the stair is no leave (owner 2026-11-19 「階段へ逃げず戦い続ける」).  n1-d life-012 won Quest 33 on
2026-12-17 with no Healing, no Teleportation scroll and no Recall in the pack (its 01:46-01:51
captures); with no Recall carried this leave does not touch such a run.

While the recall counts down (``countdown_key``) the plan neither walks, assaults nor sweeps: on a
board where something acts on the player (``threatened``) the plan's escape teleports (quest_plan_base
``_below_line``, ``line`` False: the absorbed power first, then a scroll, then a potion if one is left);
on a quiet board the player rests, else waits.  The 1-turn 即死 rung keeps its place above.
"""

from __future__ import annotations

import math

from hengbot import me_capability, me_device_attacks, quest_give_up, quest_plan_base
from hengbot.policy_constants import REST_MACRO

# The floor (``Snapshot.floor_key``) this module gave up: the countdown it answers is its own.
ATTRIBUTE = "_quest_supply_leave"
# Word of Recall's countdown: randint0(21) + 15 = 15..35 (object-use/read/scroll-read-executor.cpp),
# one off every 10 game turns (world/world-turn-processor.cpp execute_recall): at most 350 game turns.
RECALL_LONGEST_GAME_TURNS = 350
# The rate of the floor's teleports, recorded: n1-c life-241's Quest 33, every decision kept from the
# entry (turn 4652246) to the last board (4660563): 80 teleports (the absorbed power's casts and the
# scrolls, Teleport Away not counted) in 8317 game turns, 3.37 per countdown.  The reserve is twice
# that, rounded up: the fights the leave comes out of teleport more often than the floor's mean.
RECORDED_FLOOR_TELEPORTS = 80
RECORDED_FLOOR_GAME_TURNS = 8317
LEAVE_TELEPORT_RESERVE = math.ceil(
    2 * RECALL_LONGEST_GAME_TURNS * RECORDED_FLOOR_TELEPORTS / RECORDED_FLOOR_GAME_TURNS)  # 7

RECALL_REASON = "quest-strategy:supplies-spent-recall"
STAIRS_REASON = "quest-strategy:supplies-spent:stairs-quest-fail"
WALK_REASON = "quest-strategy:sweep-give-up-walk"
REST_REASON = "quest-strategy:supplies-spent-rest"


def _plan_profile(policy, snapshot):
    """The approved room sweep and its strategy, when this floor's plan has no scroll-count leave."""
    from hengbot import quest_room_sweep  # it calls this module

    plan = quest_room_sweep._plan(policy, snapshot)
    if plan is None:
        return None
    profile = policy.approved_quest_strategy(snapshot.floor_key[2])
    if profile is None or profile.abort_conditions.get("recall_below_teleports") != 0:
        return None
    return profile


def teleports_left(policy, snapshot) -> int | None:
    """The Teleportation scrolls carried plus the absorbed Staff of Teleportation's charges; None
    while a Restore Mana made the staff list stale (its charges are there until it is read again)."""
    from hengbot.me_absorbed_substitutes import TELEPORTATION

    if "staff" in me_device_attacks.stale_kinds(policy):
        return None
    scrolls = sum(item.count for item in snapshot.inventory if item.is_teleport_scroll)
    charges = (max(0, me_capability.charges(policy, snapshot, *TELEPORTATION))
               if me_capability.has(policy, snapshot, *TELEPORTATION) else 0)
    return scrolls + charges


def spent(policy, snapshot) -> bool:
    """The module docstring's three conditions, on a floor this leave applies to."""
    if snapshot.player.recalling or _plan_profile(policy, snapshot) is None:
        return False
    if quest_plan_base.healing_potion_count(policy, snapshot) > 0:
        return False
    left = teleports_left(policy, snapshot)
    if left is None or left > LEAVE_TELEPORT_RESERVE:
        return False
    return policy._can_read_scrolls(snapshot) and policy._find_recall_scroll(snapshot) is not None


def leave_key(policy, snapshot) -> str | None:
    """Give the floor up and read Recall (quest_give_up ``leave_key``) once the supplies are spent;
    None otherwise."""
    if not spent(policy, snapshot):
        return None
    setattr(policy, ATTRIBUTE, snapshot.floor_key)
    return quest_give_up.leave_key(policy, snapshot, recall_reason=RECALL_REASON,
                                   stairs_reason=STAIRS_REASON, walk_reason=WALK_REASON)


def counting_down(policy, snapshot) -> bool:
    """This module's Recall counts down on the floor it gave up."""
    return (snapshot.player.recalling and getattr(policy, ATTRIBUTE, None) == snapshot.floor_key
            and quest_give_up.given_up(policy, snapshot))


def threatened(policy, snapshot, acting) -> bool:
    """Something acts on the player within three of his turns (``threat_prediction``), or an unseen
    attacker hits him."""
    from hengbot import once_quest_recall

    return (once_quest_recall._hit_by_unseen(policy, snapshot)
            or policy.threat_prediction(snapshot, list(acting), turns=3)["operational_total"] > 0)


def countdown_key(policy, snapshot, profile, navigator, acting) -> str | None:
    """The board while this leave's Recall counts down (module docstring): the escape when threatened,
    else the rest, else the wait of a given-up floor (quest_sweep_end ``give_up_key``)."""
    from hengbot import quest_sweep_end

    if threatened(policy, snapshot, acting):
        escaped = quest_plan_base._below_line(policy, snapshot, profile, navigator, line=False)
        if escaped is not None:
            return escaped
        return None  # nothing left to escape with: the shared ladders answer the board
    player = snapshot.player
    if (player.hp < player.max_hp and not player.confused
            and player.food_state in {"normal", "full", "gorged"}):
        policy.last_reason = REST_REASON
        return REST_MACRO
    return quest_sweep_end.give_up_key(policy, snapshot)
