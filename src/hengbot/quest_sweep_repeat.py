"""The fixed quests' placement sweep walked again over cells it has seen: the bound of that repeat.

A sweep round walks every battlefield cell until each was seen empty (policy_quest's placement
sweep); a plan may walk ``max_sweep_rounds`` rounds (QUEST_31: 12, 「Huorns teleport, so one
battlefield pass cannot confirm extermination」).  The first round visits new cells.  A repeat round
walks the same remembered cells again: it is new only when something on the floor changed, a kill or a
hostile never shown on this floor before.  Neither the floor's no-progress invariant (policy
``_update_navigation_progress``: no new coverage, no first-visit cell) nor the sweep counted
the walk, so a repeat that found nothing walked on until the invariant's livelock stop.

n1-e life-015 (Zombie Magic-Eater Lv25, Quest 31, 2026-12-17 12:20:03-12:20:16): the last Huorn in
view died, the sweep (one ``placement-sweep-repeat`` at 12:19:55) walked row after row with no
hostile in view, the seven Teleport scrolls already read (the livelock escape's ``teleport-explore``
and the emergency teleports after the Huorns' TELE_TO), and the stop was ``loop-detected``.  The
Huorns the character had moved with its absorbed Teleport Away (「フオルンが消え去った！」 at turns
1276960, 1277539, 1277936 and 1277982) landed where no board showed them, and one (index 10) stood at
[1,28], seen down column 29 but never in a firing line.

The bound (``spent``): a repeat round goes ``IDLE_LIMIT`` sweep boards with no kill line and no
hostile index new to this floor, then the sweep is over on this floor.  A Huorn that blinks in and out
of view is no news (its index was seen), so it neither restarts the count nor the sweep.  Over, the
sweep first rests when hurt (ladder_rest, the dungeon ladder's own rest with its gates) and then hands
the floor to the KILL_ALL patrol (kill_all_patrol: the detection the character holds, absorbed powers
included, the hunt of what it shows or remembers, its rounds), whose spent rounds give the quest up by
the quest's own rule (quest_sweep_end ``give_up_key``, owner 2026-11-17 「固定クエストの失敗処理
（諦めて帰還）はそんなに手厚くしなくていい」; the 2026-12-07 decision for the end of the sweep).
"""

from __future__ import annotations

from hengbot import game_messages, ladder_rest
from hengbot.dungeon_ladder import PASS

ATTRIBUTE = "_quest_sweep_repeat"   # (floor_key, idle boards, hostile indices seen, over)
# A quarter of the floor's no-progress budget (policy NAV_NO_PROGRESS_LIMIT 400): a repeat round's
# boards bring no new coverage, so the sweep ends with most of that budget left for the patrol's
# detection, hunt and give-up.  n1-e life-015's last walk was stopped by the full budget.
IDLE_LIMIT = 100


def _memory(policy, snapshot) -> tuple:
    memory = getattr(policy, ATTRIBUTE, None)
    if memory is None or memory[0] != snapshot.floor_key:
        return (snapshot.floor_key, 0, frozenset(), False)
    return memory


def spent(policy, snapshot, hostiles, *, repeating: bool) -> bool:
    """Note one sweep board; True once the sweep is over on this floor (``IDLE_LIMIT`` repeat boards
    with no kill and no new hostile index, latched for the floor)."""
    floor, idle, seen, done = _memory(policy, snapshot)
    if done:
        return True
    indices = frozenset(monster.index for monster in hostiles)
    news = bool(indices - seen) or any(
        game_messages.killed(str(getattr(message, "text", message))) is not None
        for message in snapshot.messages)
    idle = 0 if news or not repeating else idle + 1
    done = idle >= IDLE_LIMIT
    setattr(policy, ATTRIBUTE, (floor, idle, seen | indices, done))
    return done


def rest_key(policy, snapshot) -> str | None:
    """The dungeon ladder's rest when hurt and quiet (ladder_rest's own gates), else None."""
    key = ladder_rest.key(policy, snapshot, strategic_hostiles=policy._strategic_hostiles(snapshot))
    return None if key is PASS else key
