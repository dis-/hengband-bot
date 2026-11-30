"""A stage that no departure condition needs closes at its deadline instead of stopping the bot.

MAINTAINABILITY.md rule 2 (an unmeetable need does not stop the bot), coordinator 2026-12-01.
A town stage's deadline (town_visit_plan ``stage_deadline_stop``) detects a stage that does not
converge.  Selling is no departure condition (departure_leaf_classes: no leaf is "the sales are
done"), so the sell stage's deadline closes the stage for this visit and the visit goes on:

* on a shop page, the shop is settled for selling at this gold and pack (store_settlement, the
  one writer) and the page is left under ``CLOSED_REASON``; every sale walk reads the settlement;
* outside, the town end answers (town_terminal ``town_end_key``: its verdict departs, waives or
  names its own stop, MECHANISM leaves and mandatory leaves only);
* the last sale's bookkeeping ends, and a weight relief that was selling gives way when the load
  costs no speed (overweight_departure ``give_way``, the relief's own rule);
* the stage's count starts again, so a closure that still does not converge is closed again,
  one settled shop more each time.

The other stages keep the named stop: their work holds departure conditions (Home withdrawals,
identification, equipment, purchases, quests) or the departure itself.

n1-a life-546 (2026-12-01 00:53:56, build a29197ba4) stopped under
town:blocked:stage-deadline:sell after six unsellable rounds at the Weaponsmith.
"""
from __future__ import annotations

from typing import Any

from hengbot import overweight_departure, sale_progress, store_settlement
from hengbot.model import STORE_HOME
from hengbot.policy_constants import LEAVE_STORE_KEY
from hengbot.town_visit_plan import STAGE_DEADLINE_STOP_PREFIX

# The stages whose deadline closes the stage for the visit: no departure condition needs them.
CLOSABLE_STAGES: frozenset[str] = frozenset({"sell"})
CLOSED_REASON = "town:sell-stage-closed"


def close_key(policy: Any, board: Any, stop: str) -> str | None:
    """The key of a closable stage's deadline (``stop``), or None: the named stop stands."""
    stage = stop.removeprefix(STAGE_DEADLINE_STOP_PREFIX)
    if stage not in CLOSABLE_STAGES:
        return None
    from hengbot.town_visit import town_visit
    town_visit(policy).stage_decisions[stage] = 0
    sale_progress.end(policy, batch=True, attempt=True, stuck=True)
    if policy._overweight_surplus_disposal is not None:
        overweight_departure.give_way(policy, board, "sell-stage-closed")
    print(f"<stage-closed> stage={stage} turn={board.turn}", flush=True)
    if board.store is not None and board.store.store_type != STORE_HOME:
        store_settlement.settle(policy, board, store_settlement.SELL, stop)
        policy.last_reason = CLOSED_REASON
        return LEAVE_STORE_KEY
    from hengbot import town_terminal
    return town_terminal.town_end_key(policy, board)
