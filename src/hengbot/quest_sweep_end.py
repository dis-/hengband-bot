"""A room sweep whose stops have nothing to do: wake the remaining sleepers it may not walk up to, then
give the quest up.  Never a stop of the bot.

n1-b life-424 (Quest 33, 2026-12-01 19:56:27-19:57:24, Klackon Magic-Eater Lv46, HP 646/687, +20):
the Its and the Bokrugs were killed (sweep-kills), and the powered Rod of Detection cast on [15,39]
showed the rest of the floor: the three 父なる『ダゴン』 (race 595, EVIL, vision 12) asleep in their
room [20-22,45-47], the Gachapins and the Queens in theirs.  The Dagons were the plan's to kill next
(段2's lure waits for every Dagon dead, ``lure_approach.after_races_dead`` [393, 595, 489]; 段3 waits
for the Queens), but

 * the wait reader awaits awake monsters only (quest_wait_placement ``awaited``): the stand [15,38]
   kept for the Dagons had nothing coming, every other stop waited for its phase, and a full pass of
   the stops found nothing to walk or hold (quest_room_sweep ``_nothing_comes``);
 * the hunt of a known member (quest_room_sweep ``_hunt_key``) walks beside it by the plan's walk, and
   every cell of the Dagon room lies within 30 of a living Queen (vision 30): a cell where a GOOD and
   an EVIL summoner both act, which the split refuses (quest_alignment_split, owner 2026-11-19
   「goodとevilの召喚持ちが相対するとお互いに召喚して収拾がつかなくなることに留意」);

so the sweep stopped by name on [14,35], ``quest:blocked:sweep-nothing-comes``, and the bot was halted
with 60-odd monsters left asleep.

What the game does with a sleeper (C:/hengband/src): a monster's sleep counter falls only while it is
processed (monster/monster-status.cpp:122-131: the player within its ``aaf``, the race's vision, or
within MAX_PLAYER_SIGHT 20 with its grid in his view), by MAX_MONSTER_SENSING / distance a notice
(:152), so the nearer the faster.  A Dagon is placed with ``alertness`` 50 (lib/edit/
MonraceDefinitions.jsonc id 595), a sleep of 100 + 1d500 (monster-floor/one-monster-placer.cpp:342-344).
Awake, it acts and comes like any other, and the stops' own waits take it (it is awaited then).

So, once the stops, the detection and the hunt have nothing (quest_room_sweep ``_advance``), in order:

 1. the wake (``wake_key``): a member of a hunted race (quest_room_sweep ``_hunted_races``: tracked,
    not the lure phase's own) shown asleep on the board, from a cell the plan's walk reaches (the split's
    refusal kept) where the game processes it (quest_wait_placement's ``acts``: its vision, or the
    player's line within 20).  The walk goes to such a cell nearest the sleeper; there the player waits
    (``WAKE_HOLD_REASON``), up to ``WAKE_HOLD_TURNS`` holds per sleeper.  The first board that shows it awake
    has the stops read again (``woken``, quest_room_sweep ``_nothing_comes``): they wait for it, or
    the fight takes it;
 2. the leave (``give_up_key``, quest_give_up, owner 2026-11-17 「固定クエストの失敗処理（諦めて帰還）は
    そんなに手厚くしなくていい」): nothing to wake, or every sleeper's holds spent: the floor is given up,
    Word of Recall is read (else the exit stair is taken) and the quest fails.

The other ends of the sweep that found the quest not winnable (its ``max_rounds`` walked, the patrol's
rounds spent with no monster found) leave by the same ``give_up_key``.
"""

from __future__ import annotations

from collections import defaultdict

from hengbot import quest_alignment_split, quest_exposure, quest_give_up, quest_plan_base, quest_wait_placement
from hengbot.model import Position
from hengbot.policy_constants import WAIT_KEY

WAKE_WALK_REASON = "quest-strategy:sweep-wake-walk"
WAKE_HOLD_REASON = "quest-strategy:sweep-wake-hold"
GIVE_UP_RECALL_REASON = "quest-strategy:sweep-give-up-recall"
GIVE_UP_STAIRS_REASON = "quest-strategy:sweep-give-up:stairs-quest-fail"
GIVE_UP_WALK_REASON = "quest-strategy:sweep-give-up-walk"
GIVE_UP_WAIT_REASON = "quest-strategy:sweep-give-up-wait"
# The holds spent waking one sleeper before it is given up: the plan's own longest wait for the same
# races (QUEST_33's [15,38] and [14,47] stands, ``meet_turns`` 300).  At +20 a hold is about 33 game
# turns, so 300 holds are some 10,000 game turns within its vision: a Dagon's sleep of at most 600
# falls by at least one a processed turn it notices the player at all (monster-status.cpp:146-160).
WAKE_HOLD_TURNS = 300


def _cell(position) -> tuple[int, int]:
    return position.y, position.x


def sleepers(policy, snapshot, navigator, plan) -> dict:
    """index -> the board's monster: the hunted races' members shown asleep."""
    from hengbot import quest_room_sweep  # it calls this module

    races = quest_room_sweep._hunted_races(policy, snapshot, navigator, plan)
    return {monster.index: monster for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
            if monster.hostile and monster.asleep and monster.race_id in races}


def woken(snapshot, navigator) -> bool:
    """A sleeper the sweep held for (``sweep_wake``) is shown awake for the first time: noted
    (``sweep_woken``), and True once, so the stops are read again (quest_room_sweep ``_nothing_comes``)."""
    held = navigator.sweep_wake
    new = frozenset(monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
                    if monster.index in held and not monster.asleep) - navigator.sweep_woken
    if not new:
        return False
    navigator.sweep_woken = navigator.sweep_woken | new
    return True


def _vision(policy, race: int) -> int:
    return int(getattr(policy._monrace_knowledge.get(race), "vision", 0) or 0)


def wake_key(policy, snapshot, navigator, plan, blocked=()) -> str | None:
    """The walk to the cell nearest an unspent sleeper where it is processed, and the hold there; None
    with no sleeper left to wake or no walk to one (module docstring)."""
    from hengbot import quest_room_sweep  # it calls this module

    spent = navigator.sweep_wake
    targets = {index: monster for index, monster in sleepers(policy, snapshot, navigator, plan).items()
               if spent.get(index, 0) < WAKE_HOLD_TURNS}
    if not targets:
        return None
    read = quest_wait_placement.reader(policy, snapshot, navigator, plan)
    here = _cell(snapshot.player.position)
    ground = quest_plan_base._terrain_of(navigator, snapshot, water=False)
    refused = quest_alignment_split.refused_cells(policy, snapshot, navigator, plan)
    for _index, monster in sorted(targets.items(),
                                  key=lambda item: quest_exposure.game_distance(here, _cell(item[1].position))):
        cell, vision = _cell(monster.position), _vision(policy, monster.race_id)
        reach = max(vision, quest_wait_placement.MAX_PLAYER_SIGHT)
        tiers = defaultdict(set)
        for spot, kind in ground.items():
            distance = quest_exposure.game_distance(spot, cell)
            if (0 < distance <= reach and (spot == here or (kind in quest_exposure.STAND_KINDS
                                                             and spot not in refused))
                    and read.acts_at(cell, vision, spot)
                    and not quest_alignment_split.wakes_into_contact(policy, snapshot, navigator, plan,
                                                                     monster, spot)):
                tiers[distance].add(spot)
        # The nearest cells first: the sleep falls by MAX_MONSTER_SENSING / distance a notice.
        for distance in sorted(tiers):
            if here in tiers[distance]:
                return _hold(policy, snapshot, navigator, read, targets, here)
            path = quest_room_sweep._path(policy, navigator, plan, snapshot,
                                          {Position(*spot) for spot in tiers[distance]}, blocked)
            stepped = quest_plan_base._path_step(policy, snapshot, path, WAKE_WALK_REASON)
            if stepped is not None:
                return stepped
    return None


def _hold(policy, snapshot, navigator, read, targets, here) -> str:
    """One hold, spent on every unspent sleeper processed where the player stands."""
    holds = dict(navigator.sweep_wake)
    for index, monster in targets.items():
        if read.acts_at(_cell(monster.position), _vision(policy, monster.race_id), here):
            holds[index] = holds.get(index, 0) + 1
    navigator.sweep_wake = holds
    policy.last_reason = WAKE_HOLD_REASON
    return WAIT_KEY


def give_up_key(policy, snapshot) -> str | None:
    """The sweep's leave of the floor (quest_give_up); the quest fails.  While the recall read counts
    down the player waits where he stands (``GIVE_UP_WAIT_REASON``): the plan's walks, waits and
    detections are over on a floor given up (quest_room_sweep ``walk_key``)."""
    left = quest_give_up.leave_key(policy, snapshot, recall_reason=GIVE_UP_RECALL_REASON,
                                   stairs_reason=GIVE_UP_STAIRS_REASON, walk_reason=GIVE_UP_WALK_REASON)
    if left is None and snapshot.player.recalling:
        policy.last_reason = GIVE_UP_WAIT_REASON
        return WAIT_KEY
    return left


def key(policy, snapshot, navigator, plan, blocked=()) -> str | None:
    """The stops have nothing to do and no known member is hunted: the wake, else the leave."""
    return wake_key(policy, snapshot, navigator, plan, blocked) or give_up_key(policy, snapshot)
