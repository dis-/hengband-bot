"""A guardian bounce with no alternate landing departs anyway: the Yeek cave, else the mining set.

Supervisor 2026-12-07 (n1-b life-435, Mindflayer Magic-Eater CL27, retired by the runner after
three ``town:blocked:guardian-bounce-no-alternate`` stops in 40 s): a trap door on the Labyrinth's
17F dropped the character onto 18F, the Labyrinth's last floor (lib/edit/DungeonDefinitions.jsonc
id 4, depth 10-18, guardian 迷宮のミノタウロス), which raised the Labyrinth's saved recall depth to
18 (dungeon-processor.cpp raises it on arrival).  Its kit could not pass the guardian, so the
dive returned at once (``guardian-kit-insufficient``) and every later Word of Recall would land
there again.  The guardian valve's pick (``_pick_alternate_dungeon``) found nothing: Angband was
shut before Q2 (random_quest_hold), the Forest is no exploration destination, the Orc cave 21,
the Castle 20, the Mountain 25 and R'lyeh 80 lacked free action or more, the Chameleon cave is
never a fallback and the Yeek cave is reserved; no inn rumor could open anything.  The town then
stopped (the 2026-09-25 「見える形で停止する」).  Owner 2026-11-30 「足りなければ出発（止まらない）」
and MAINTAINABILITY.md 2: a town visit never ends in a halt for a condition the character cannot
meet now; the supervisor's answer is to depart to a productive destination the existing owners
choose and to look at the guardian again on every return.

The recall depth cannot be moved off the guardian floor from town: the game asks to lower it only
when Word of Recall is read on a shallower floor of that dungeon (spells-world.cpp:427-434), and a
walk-in from a dungeon's entrance exists for the Yeek cave alone.  So after the guardian valve's
own pick and the inn rumor (guardian_rumor), ``switch`` gives the two answers the existing owners
already have:

1. The Yeek cave, by the same pick with the Yeek cave admitted (``allow_yeek_cave``; every landing
   check of the pick stays: a guardian floor the kit cannot pass, the depth requirements, the
   fallback depth floor).  It is the target the random-quest hold gives a character before Q2 and
   the first conquest target; for n1-b life-435 its 13F landing is the Yeek cave's own guardian
   floor, a guardian the kit beats (the conquest committed to it).
2. Else the no-safe-destination mining set (policy ``_start_no_safe_destination_fundraising``,
   owner 2026-11-10 「どこも満たさなければ資金集め」), which ends by its run count.

``settle`` ends the Yeek cave switch on the town board a dive ends on, so every return asks the
guardian again: the switch ends as a lease does (``alternate_lease.end``) and the ordinary
selection runs; while a selected landing is still a blocked guardian floor the recall read point
switches again (policy_town ``_guardian_blocked_recall_switch``).

The switch's wait is bounded (``SWITCH_WAITS``, n1-b life-443 2026-12-09).  Each switch the read
point makes is followed by one wait ('5', ``town:unsafe-recall-fallback``) so the next board sees
the selection; a selection that holds is never asked again on that visit (the recall is read, or
the rumor owner above the read point takes the board).  A selection that the next observation
undoes asks the switch again, and the wait had no producer: n1-b life-443's rumor work was
re-armed and released on every board (107 waits, town:blocked:stage-deadline:departure).  So the
waits are counted per town visit and bounced dungeon (``count``); once ``SWITCH_WAITS`` are spent
the switch takes its last answer, the mining set, directly (``spent_answer``), which no
observation undoes (it ends by its run count).
"""

from __future__ import annotations

from hengbot import alternate_lease, dive_floor, guardian_rumor
from hengbot.model import DUNGEON_YEEK_CAVE

# The switch has three answers (the valve's pick, the inn rumor, the Yeek cave or the mining set);
# each may need one board to be observed.  A fourth switch on one visit for one bounced dungeon
# means a selection did not hold (n1-b life-443 2026-12-09).
SWITCH_WAITS = 3
# (town visit epoch, bounced dungeon, switches made); life-long, keyed by the visit's epoch.
COUNT = "_guardian_switch_waits"


def _made(policy, snapshot, bounced_dungeon: int) -> int:
    record = getattr(policy, COUNT, None)
    epoch = getattr(policy, "_town_visit_epoch", None)
    if record is None or record[:2] != (epoch, bounced_dungeon):
        return 0
    return record[2]


def spent(policy, snapshot, bounced_dungeon: int) -> bool:
    """This visit's switch waits for ``bounced_dungeon`` are spent (``SWITCH_WAITS``)."""
    return _made(policy, snapshot, bounced_dungeon) >= SWITCH_WAITS


def count(policy, snapshot, bounced_dungeon: int) -> None:
    """One switch was made (its wait follows) for ``bounced_dungeon`` on this visit."""
    setattr(policy, COUNT, (getattr(policy, "_town_visit_epoch", None), bounced_dungeon,
                            _made(policy, snapshot, bounced_dungeon) + 1))


def spent_answer(policy, snapshot, bounced_dungeon: int) -> bool:
    """The switch's last answer once its waits are spent: the mining set (the rumor work, if
    armed, ends: the set owns the departure).  False: the caller stops visibly as before."""
    depth = policy._dungeon_entry_depth(snapshot, bounced_dungeon, via_recall=True)
    if not policy._start_no_safe_destination_fundraising(snapshot, depth, guardian_bounce=True):
        return False
    guardian_rumor.release(policy)
    return True


def switch(policy, snapshot, bounced_dungeon: int) -> bool:
    """The guardian switch's last answers for ``bounced_dungeon``.  True: a departure was set."""
    depth = policy._dungeon_entry_depth(snapshot, bounced_dungeon, via_recall=True)
    if policy._activate_safe_recall_fallback(
            snapshot, depth, guardian_bounced_dungeon=bounced_dungeon,
            allow_yeek_cave=True) is not None:
        return True
    return policy._start_no_safe_destination_fundraising(snapshot, depth, guardian_bounce=True)


def holds_yeek(policy) -> bool:
    """The held switch is the guardian valve's Yeek cave (the pick admits it only here)."""
    return (policy._alternate_dungeon == DUNGEON_YEEK_CAVE
            and policy._alternate_dungeon_reason in dive_floor.GUARDIAN_VALVE_REASONS)


def settle(policy, snapshot, dive_ended: bool) -> bool:
    """On the town board a dive ends on: end the Yeek cave switch the way a finished lease ends
    (``alternate_lease.end``: a conquest target the character may land on, else the deepest
    recall destination that passes every landing check -- the bounced one once its guardian is
    beatable -- else the ordinary selection).  True when it ended."""
    if not (snapshot.in_town and dive_ended and holds_yeek(policy)):
        return False
    alternate_lease.end(policy, snapshot)
    return True
