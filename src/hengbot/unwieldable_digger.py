"""Mining runs that left their floor without the digger in hand: counted, and bounded.

A 1F mining run (policy_fundraising ``_fundraising_key``) whose digger wield does not take
leaves its floor (``fundraise:abandon-unwieldable-digger``, or the run's leave when a cursed
hand cannot be emptied).  Nothing dug, so the set's cause stands on the return: the poverty set
(gold under FUNDRAISING_START_GOLD) reopened on every visit and sent the next run down to fail
the same way.  n1-b life-435 (Mindflayer Magic-Eater Lv8, 2026-12-07 14:41-17:08): 56 runs
abandoned, the town re-arming the two tulwars each time and each run taking one off.

The answer is one question, "can this stay mine?" (``refuses``): after ``RUN_LIMIT``
consecutive runs that left without wielding, no mining set opens (fundraising_route
``open_set``, the one gate) and the open set ends on the return, so the town end reads its
mining as unable to start (town_terminal ``mining_startable``) and departs without a provision
or names the mandatory leaf (owner 2026-11-30, 「採掘をもう1回許す」: the cycle and one more run,
then depart; MAINTAINABILITY.md rule 2).  The count restarts when a run wears its digger, and
when the character reaches a dive floor (the ordinary departure ends the stay, as the town end's
own run count does: town_end_mining ``carry``).
"""
from __future__ import annotations

from typing import Any

from hengbot.model import DUNGEON_YEEK_CAVE

# The town end's runs in one stay (town_end_mining.TOWN_END_MINING_RUNS, owner 2026-11-30): the
# first run that could not wield and one more, then mining is not offered again in the stay.
RUN_LIMIT = 2
REFUSED_REASON = "mining-refused:digger-unwieldable"


def runs(policy: Any) -> int:
    return int(getattr(policy, "_unwieldable_digger_runs", 0) or 0)


def refuses(policy: Any) -> bool:
    """Whether this stay's mining runs could not wield their digger ``RUN_LIMIT`` times in a row."""
    return runs(policy) >= RUN_LIMIT


def note_abandoned(policy: Any, snapshot: Any, cause: str) -> None:
    """A mining run leaves its floor without the digger in hand."""
    policy._unwieldable_digger_runs = runs(policy) + 1
    print(f"<mining-run-unwieldable> runs={policy._unwieldable_digger_runs} cause={cause} "
          f"floor={tuple(snapshot.floor_key)} turn={snapshot.turn}", flush=True)


def note_wielded(policy: Any) -> None:
    """A mining run wears its digger: the hands can take it."""
    policy._unwieldable_digger_runs = 0


def observe(policy: Any, snapshot: Any) -> None:
    """A dive floor (a dungeon level outside the Yeek Cave) ends the stay's count."""
    floor = tuple(snapshot.floor_key)
    if runs(policy) and not snapshot.in_town and len(floor) >= 2 and floor[1] > 0 \
            and floor[0] != DUNGEON_YEEK_CAVE:
        policy._unwieldable_digger_runs = 0


def close_on_return(policy: Any) -> bool:
    """End the open mining set a refused stay's run came back with (True when it ended)."""
    if not refuses(policy) or policy._fundraising_mode not in {"prepare", "mine", "scavenge"}:
        return False
    print(f"<mining-set-closed> {REFUSED_REASON} runs={runs(policy)}", flush=True)
    policy._end_mining_set()
    return True
