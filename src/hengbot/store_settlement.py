"""One answer to "has this shop nothing more to do for this purpose in this town visit" (class C6).

The 2026-11-30 town review's class C6: a shop attempt that ends without an operation was not
written to the visit's ledger, or a route that picks a shop did not read it, so the same shop was
entered again at the same state.  n1-b life-424 (2026-11-29, observe-and-leave rounds, settled by
``observed_settled``), the Home (2026-11-30, ``_note_home_entry``), and n1-a life-546
(2026-12-01 00:53:56, build a29197ba4): the weight relief (policy_home
``_overweight_surplus_sale_key``) walked six times into the Weaponsmith to sell 6 of 69 crossbow
bolts that the full Home's parked deposit owns (item_reservation ``home-full-retry``); the shop
page refused the sale (town_terminal ``verdict_store_sale``: sale-item-unavailable), left with
``shop:unsellable-leave``, wrote nothing, and the relief's next approach stepped off the entrance
('7') and back on ('3') until town:blocked:stage-deadline:sell.

The one writer is ``note_decision`` at the ``choose_key`` exit: a shop page (not the Home, whose
entries ``_note_home_entry`` settles) left with ``LEAVE_STORE_KEY`` under a reason of
``SETTLING_LEAVES`` settles that shop for the reason's purpose at the board's gold and pack.  A
reason that leaves a page without settling it is named in ``NON_SETTLING_LEAVES`` with why;
``scripts/store_attempt_ledger_lint.py`` fails on a leave reason in neither (a new reason must be
classified).  A refusal that belongs to the item, not the shop (the ware is reserved or retained,
so no shop buys it this visit) is settled for the item through ``settle_item`` by the page's
sale verdict (town_terminal ``_commit_store_sale``).

The readers: every walk to a shop (policy_shop ``_shopping_approach_step`` through
``_store_observed_unavailable``) asks ``settled`` with the requester's purpose
(``REQUESTER_PURPOSE``), and every sale planner that names a ware's buyers asks
``open_sale_stores`` (the weight relief's ware, its reserved quantities ``shed_candidates``).

A store settlement holds for this visit while the board's gold and pack are the settled ones
(an operation elsewhere can change the page's answer) and the shelf cannot have turned over
(STORE_RESTOCK_WAIT_TURNS); an item settlement holds for the visit (the ledger is the visit's).
"""
from __future__ import annotations

from typing import Any

from hengbot.model import STORE_HOME
from hengbot.policy_constants import LEAVE_STORE_KEY, STORE_RESTOCK_WAIT_TURNS

SELL = "sell"
BUY = "buy"

# The leave reasons that settle the shop page they leave, by purpose: the page refused the work
# that brought the bot in, and the same board composes the same refusal again.
SETTLING_LEAVES: dict[str, str] = {
    # The sale's page gate refused (town_terminal ``_commit_store_sale``, policy_shop
    # ``_store_sell_key``): the default and the finders' named refusals.
    "shop:unsellable-leave": SELL,
    "shop:unsellable-book-leave": SELL,
    "shop:unsellable-device-leave": SELL,
    "shop:unsellable-weapon-leave": SELL,
    "shop:unsellable-light-leave": SELL,
    "shop:unsellable-home-full-surplus-sale-refused": SELL,
    "equipment:sale-refused": SELL,
    "home-disposal:sale-refused": SELL,
    "shop:retain-standing-digging-tool": SELL,
    "shop:sale-unaccepted-leave": SELL,
    "shop:sale-requires-inscription-leave": SELL,
    "shop:sale-inscription-ambiguous-leave": SELL,
    "shop:sale-inscription-unavailable-leave": SELL,
    "shop:sale-inscription-unobserved-leave": SELL,
    "shop:sell-rebuy-churn-defect": SELL,
    # The weight relief's ware has no sale here (another buyer, or nothing composed).
    "shop:leave-overweight-surplus": SELL,
    # The sell stage's deadline closed the stage on this page (stage_closure).
    "town:sell-stage-closed": SELL,
    # The purchase's page gate refused: the purse buys no food, the buy did not take effect.
    "survival:no-affordable-food": BUY,
    "shop:stuck-leave": BUY,
    "shop:defective-target-leave": BUY,
}

# The leave reasons that do not settle the page they leave, and why.  A Home page is the Home
# entries' (policy_shop ``_note_home_entry``); the others end a page whose work was done, hand
# the work to another owner or store, or are not a refusal of the page's work.
_HOME = "a Home page: settled by its entries (_note_home_entry)"
_DONE = "the page's work completed (an operation was observed)"
_HANDOFF = "hands the work to another owner, page or store"
_ORDINARY = "the page's ordinary end: a repeat is settled by the observe-and-leave rounds"
_MECHANISM = "a mechanism or interrupt leave, not a refusal of the page's work"
NON_SETTLING_LEAVES: dict[str, str] = {
    "home:": _HOME,
    "home-disposal:leave-with-approved-item": _HOME,
    "home-disposal:queue-withdraw-": _HOME,
    "home-disposal:scan-complete": _HOME,
    "leave-for-knowledge": _HOME,
    "stopped": _HOME,
    "target-unobserved": _HOME,
    "withdraw": _HOME,
    "queue-withdraw": _HOME,
    "filed": _HOME,
    "equipment-transaction:": "the equipment transaction's own session ledger",
    "equipment:leave-store-to-mark-heavy-curse": _HANDOFF,
    "equipment:sale-complete": _DONE,
    "shop:one-shot-sale-observed": _DONE,
    "shop:outpost-fare-earned-leave": _DONE,
    "shop:outpost-fare-seek-sale-leave": _HANDOFF,
    "shop:home-first-before-purchase": _HANDOFF,
    "survival:leave-wrong-store": _HANDOFF,
    "survival:mana-leave-wrong-store": _HANDOFF,
    "survival:mana-sell-to-afford": _HANDOFF,
    "survival:mana-home-before-purchase": _HANDOFF,
    "survival:mana-home-route-defect": _HANDOFF,
    "survival:mana-home-scan-before-purchase": _HANDOFF,
    "survival:ration-home-before-purchase": _HANDOFF,
    "bounty:leave-supplier": _HANDOFF,
    "shop:await-star-remove-curse-purchase": "a posted purchase's effect is awaited",
    "shop:leave": _ORDINARY,
    "shop:invalid": _MECHANISM,
    "no-wait:leave-store": _MECHANISM,
    "town:blocked:": _MECHANISM,
    "town:recall-stockout-mining": _HANDOFF,
    "town:wait-recall-leave": _MECHANISM,
}

# The purpose of a walk's requester (policy_shop ``_shopping_approach_step``): the settlements of
# that purpose refuse its walk.  The town plan's stop walks under its stop's family.
REQUESTER_PURPOSE: dict[str, str] = {"shop-sell": SELL, "shop-buy": BUY}


def classified(reason: str) -> bool:
    """Whether a leave reason (or a constant part of one) is in either table (the lint's test)."""
    return any(reason == name or (name.endswith((":", "-")) and reason.startswith(name))
               for name in (*SETTLING_LEAVES, *NON_SETTLING_LEAVES))


def purpose_of(requester: str | None) -> str | None:
    return REQUESTER_PURPOSE.get(requester or "")


def _board_state(board: Any) -> tuple:
    return (board.player.gold, tuple(repr(item) for item in board.inventory))


def _ledger(policy: Any) -> Any:
    return policy._town_visit_ledger


def settle(policy: Any, board: Any, purpose: str, cause: str) -> None:
    """Settle the open shop page of ``board`` for ``purpose`` at its gold and pack (the one
    writer of the store settlements)."""
    store = board.store
    if store is None or store.store_type == STORE_HOME:
        return
    _ledger(policy).settled_purposes[(store.store_type, purpose)] = (
        _board_state(board), board.turn, cause)
    print(f"<store-settled> store={store.store_type} purpose={purpose} cause={cause}", flush=True)


def settle_item(policy: Any, purpose: str, identity: tuple, cause: str) -> None:
    """Settle ``identity`` for ``purpose`` at every shop for this visit: the refusal is the
    item's (reserved, retained), not the shop's (the one writer of the item settlements)."""
    _ledger(policy).settled_items[(purpose, identity)] = cause
    print(f"<store-settled> item={identity[0]!s:.40} purpose={purpose} cause={cause}", flush=True)


def note_decision(policy: Any, board: Any, key: Any) -> None:
    """The ``choose_key`` exit: a shop page left under a settling reason settles the shop."""
    if key != LEAVE_STORE_KEY or board.store is None or board.store.store_type == STORE_HOME:
        return
    purpose = SETTLING_LEAVES.get(policy.last_reason or "")
    if purpose is not None:
        settle(policy, board, purpose, policy.last_reason)


def settled(policy: Any, board: Any | None, store_type: int, purpose: str | None) -> bool:
    """Whether ``store_type`` is settled for ``purpose`` at ``board``'s gold and pack."""
    if purpose is None or store_type == STORE_HOME:
        return False
    settlements = _ledger(policy).settled_purposes
    entry = settlements.get((store_type, purpose))
    if entry is None:
        return False
    state, turn, _cause = entry
    if board is None:
        return True
    if board.store is not None and board.store.store_type == store_type:
        # The page is open: the visit that settles it runs.
        return False
    if _board_state(board) != state or board.turn - turn >= STORE_RESTOCK_WAIT_TURNS:
        settlements.pop((store_type, purpose), None)
        return False
    return True


def item_settled(policy: Any, purpose: str, identity: tuple) -> bool:
    return (purpose, identity) in _ledger(policy).settled_items


def open_sale_stores(policy: Any, board: Any, item: Any, stores: tuple) -> tuple:
    """The shops of ``stores`` a sale of ``item`` may still walk to this visit: none when the
    item is settled for selling, else those not full (``store_full``) nor settled for selling."""
    if item_settled(policy, SELL, policy._sale_item_identity(item)):
        return ()
    return tuple(store for store in stores
                 if not policy.store_full(store) and not settled(policy, board, store, SELL))
