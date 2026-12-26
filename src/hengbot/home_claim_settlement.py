"""A Home pass that composed nothing is not walked again on the same board.

Coordinator 2026-12-26: a Home route claim the visit already found unfulfillable is not walked
again unless the board changed in what made it unfulfillable.  The Home is one stock in every town
(store/cmd-store.cpp ``decide_store_town_index``), but the Home latch (``_town_store_attempted``)
is dropped by every change of town and every return from the Yeek cave's first floor, so the same
page was asked again for the same take the pack has no room for.

``note`` records the board a pass closed on (policy ``home:route-claim-unfulfilled`` and
``home:identify-staff-reserve-no-pack-space``): the pack and the Home's census.  While both stand,
``carry`` puts the Home latch back in the next town or visit of the stay, and the need registry
files no identification or catalogue stop there (``settled``).  A purchase, a sale, a deposit, a
take or another census opens the Home again; so does a dive (another floor than the Yeek cave's).
The gold is left out: no Home take costs gold, and every town teleport changes it.

n1-b life-472 2026-12-26 17:47-18:34: the mining kit's Home stop, once a trip to 1F, for a digger
the pack reserve refused.  n1-a life-550 2026-12-26 18:30: 22 of 23 slots used, the identification
stop once or twice in each town of the Black Market tour.
"""
from __future__ import annotations

from typing import Any

from hengbot.model import DUNGEON_YEEK_CAVE
from hengbot.policy_constants import STORE_HOME

STATE = "_home_claim_settled"
SITE = "home-claim-settled"
# The registry's Home stops that only take from the Home and do not read its latch themselves.
TAKE_CATEGORIES = frozenset({"identification-withdrawal", "equipment-catalog"})


def _board(policy: Any, snapshot: Any) -> tuple:
    """What a Home take is refused on: the pack's stacks and the Home's current census."""
    pack = tuple(sorted((item.tval, item.sval, item.count, item.weight, bool(item.known),
                         bool(item.fully_known), item.charges > 0) for item in snapshot.inventory))
    home = tuple((policy._item_signature(item), item.count) for item in policy._home_knowledge_items)
    return pack, home


def note(policy: Any, snapshot: Any) -> None:
    """The Home pass closes without an operation on this board."""
    setattr(policy, STATE, _board(policy, snapshot) if policy._home_knowledge_current else None)


def settled(policy: Any, snapshot: Any) -> bool:
    """Whether the stay's last fruitless Home pass read this same pack and Home."""
    record = getattr(policy, STATE, None)
    return bool(record is not None and snapshot.in_town and policy._home_knowledge_current
                and record == _board(policy, snapshot))


def carry(policy: Any, snapshot: Any) -> None:
    """Keep the Home latch over a town change or a 1F return while the board stands."""
    if getattr(policy, STATE, None) is None:
        return
    if not snapshot.in_town:
        if snapshot.floor_key[0] != DUNGEON_YEEK_CAVE:
            setattr(policy, STATE, None)
        return
    if snapshot.store is None and settled(policy, snapshot):
        policy._set_town_store_attempted(STORE_HOME, snapshot.turn, SITE, if_absent=True)
