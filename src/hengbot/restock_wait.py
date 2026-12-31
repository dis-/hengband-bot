"""Whether a Word of Recall restock wait can end in a purchase the departure needs.

The one answer the recall restock wait reads before it passes time (``_recall_restock_key``, the
installed wait ``_town_restock_wait_key``) and the one key it gives when it may not wait
(MAINTAINABILITY.md rules 2 and 3).

n1-b life-427 (Magic-Eater Lv42, build bot-6680a7f3a) stopped on 2026-12-03 07:02:18 on
town:blocked:stage-deadline:buy.  It came home from 86F with 9 Word of Recall scrolls (the
target 11 at the 90F planned depth) and 86 gold (later 211); the Temple and the Alchemist both
sold the scroll at 214.  The recall leaf was the only unmet departure leaf, so the recall
departure owner (policy_town ``_town_special_key``) handed every board to the restock wait: it
passed time (``R300``) 13 times, re-observed the two suppliers, found nothing it could pay for and
waited again, until the buy stage's deadline stopped the visit.  A restocked shelf sells the
scroll at the same price, so no wait could end in a purchase; and 9 scrolls are far more than one
dive reads.  The 2026-11-30 owner rule (「町の終わりで必須でない用意が買えず採掘も使えない時は
採掘をもう1回許す・足りなければ出発」) and the 2026-11-17 one (a stock-out is bought in another town,
not waited out) both send such a visit on, not into a wait.

The wait is admissible only when all hold:

* the recall is below the dive's own line (policy ``_recall_adequate``): above it the town end
  departs with what is carried once its rescues give no key (departure_leaf_classes TOP_UP);
* the purchase can become possible by waiting: no shelf row of the scroll was seen this visit
  (a stock-out, whose turnover the wait observes), or a seen row is one this visit's composer
  buys (policy ``_shelf_row_composable``: the purse above the fare, the pack, the weight).  A
  turnover changes none of those, so a seen row the composer refuses stays refused;
* the wait's stage (buy: town_arbiter registers ``town:wait-restock`` under shop-buy) has room
  for one more cycle before its deadline (town_visit_plan ``stage_room``, ``RESTOCK_CYCLE``): a
  wait the deadline would turn into town:blocked:stage-deadline:buy is no wait.

The town end asks it once more before it departs below the line after a refused 1F adoption
(``town_end_key``, coordinator 2026-12-20): such a departure lands under the dungeon's own
recall-shortage line (ladder_objectives' return, ``_recall_shortage_retreat_threshold``), which
reads a scroll at once and brings the character straight back.  n1-a life-550 2026-12-20
15:07-15:19: Word of Recall 9 -> 3 in 30-second trips to Angband 90F while the Temple and the
Alchemist had none.  Only when the wait is not admissible does that departure stay (MAINTAINABILITY.md
rule 2: no stop).

Otherwise the town end answers (``town_terminal.town_end_key``): the leaf's rescues, then the
waiver at the adequacy line, the 1F mining cycle below it (which waits on Home's cash wares,
owner 2026-11-18), and the departure when that is spent (owner 2026-11-30).

The Cure Critical Wounds wait (policy_town ``_town_terminal_transitions``) uses the same two shops
and was dropped as an unneeded recall wait: n1-c life-250 2026-12-25 09:38:06, 1 potion of 10, sold
out, 58,518 gold, recall adequate, stopped town:blocked:departure-unsatisfiable.  The wait records
its ware (``wait_ware``).  The cure's answers after the supplier circuit has no town left (policy_town
``_town_restock_wait_key`` ``circuit_asked``) and under the same stage bound (``wait_bound_left``).
It runs to its own release, which opens both shops to the
errand plan again; the wait ends in the purchase, or in the town end's stop when the bound is spent.

The town end itself begins the wait for any sold-out supply before it stops on it
(``supply_town_end_key``, supervisor 2027-01-01), whatever kept the shop router from beginning it.
"""
from __future__ import annotations

from typing import Any

from hengbot.fundraising_survival import known_price
from hengbot.item_reservation import purse_pays
from hengbot.model import STORE_ALCHEMIST, STORE_HOME, STORE_TEMPLE
from hengbot.town_visit_plan import stage_of, stage_room

# The departure leaves a shop's restock can meet, waited for at the town end
# (``supply_town_end_key``).  The Identify staff and the curse's cure are waived there
# (departure_leaf_classes), never waited for.
RECALL_LEAF = "recall_departure_ready"
SUPPLY_LEAVES = frozenset({
    RECALL_LEAF, "food_ready", "light_ready", "teleport_ready", "cure_critical_ready"})

RECALL_STORES = (STORE_TEMPLE, STORE_ALCHEMIST)
# The wares a wait is told apart by (``wait_ware``).
RECALL = "recall"
CURE = "cure-critical"
# The stage the wait's operations count in (town_arbiter: ``town:wait-restock`` is shop-buy's).
WAIT_STAGE = stage_of("shop-buy")
# The counted operations of one restock cycle: the rest (RESTOCK_WAIT_MACRO) and the re-observed
# shelf page after it; the walks between are not counted (town_visit_plan ``is_walking``).
RESTOCK_CYCLE = 2


def _seen_recall_rows(policy: Any, board: Any) -> list:
    """The Word of Recall shelf rows of the recall suppliers seen this visit (and the open page)."""
    pages = policy._visit_supplier_pages(board)
    return [item for store_type in RECALL_STORES if store_type in pages
            for item in pages[store_type].items
            if policy._supply_ware(board, "recall", store_type, item)]


def recall_purchase_after_wait(policy: Any, board: Any) -> bool:
    """Whether a stock turnover could end in a Word of Recall purchase this visit."""
    rows = _seen_recall_rows(policy, board)
    return not rows or any(policy._shelf_row_composable(board, item) for item in rows)


def wait_bound_left(policy: Any) -> bool:
    """Whether the wait's stage has room for one more restock cycle before its deadline."""
    room = stage_room(policy, WAIT_STAGE)
    return room is None or room > RESTOCK_CYCLE


def recall_wait_admissible(policy: Any, board: Any) -> bool:
    """Whether the recall restock wait may pass time on ``board``."""
    return (not policy._recall_adequate(board)
            and recall_purchase_after_wait(policy, board)
            and wait_bound_left(policy))


def town_end_key(policy: Any, board: Any) -> str | None:
    """The recall restock wait in place of the town end's departure below the recall line (the
    module docstring), or None when it is not admissible."""
    if not recall_wait_admissible(policy, board):
        return None
    print(f"<restock-before-departure> recall={policy._dungeon_recall_units(board)} "
          f"line={policy._recall_adequate_line()} gold={board.player.gold}", flush=True)
    return policy._recall_restock_key(board)


def supply_town_end_key(policy: Any, board: Any, conditions) -> str | None:
    """The restock wait in place of the town end's stop on sold-out supplies (``SUPPLY_LEAVES``)
    alone, or None.  The town end's rescues (departure_rescues ``cross-town``) have asked the
    supplier circuit by then.

    It begins the wait where the shop router did not, and ends it as the router does.  The router
    (policy_town ``_town_terminal_transitions``) answers one owner a board, and an item to identify
    comes before every supply: n1-b life-476 2027-01-01 06:43:04, a full identification pending that
    the Home's *Identify* was to serve (home_identify_backlog ``home_serves``), so it returned before
    Cure Critical (1 of 10, 62,020 gold, both shops sold out) and the visit stopped 3 seconds later
    under town:blocked:survival:cure_critical_ready."""
    from hengbot import departure_rescues  # import cycle
    leaves = tuple(conditions)
    if not leaves or not SUPPLY_LEAVES.issuperset(leaves):
        return None
    if RECALL_LEAF in leaves:
        # Its own cycle; the other supplies follow once it is met.
        return town_end_key(policy, board)
    if "food_ready" in leaves and board.player.hungry:
        return None
    supplies = [supply for leaf in leaves
                for supply in departure_rescues.short_supplies(policy, board, leaf)]
    if not supplies or not wait_bound_left(policy) or not _wait_can_supply(policy, board, supplies):
        return None

    def not_known_sold_out() -> list:
        return [store for _kind, category, stores in supplies for store in stores
                if store != STORE_HOME and not policy._shelf_stop_tried(board, store, category)]

    reopened = not_known_sold_out()
    if not reopened:
        stores = tuple(dict.fromkeys(
            store for _kind, _category, suppliers in supplies for store in suppliers
            if store != STORE_HOME))
        ware = CURE if any(category == CURE for _kind, category, _stores in supplies) else None
        released = policy._retry_after_store_restock(board, stores, ware=ware)
        reopened = [] if released is None else not_known_sold_out()
        if not reopened:
            if released is not None:
                # The window ended and the shelves still cannot have turned over: the wait goes on.
                policy._retry_after_store_restock(board, stores, ware=ware)
            print(f"<restock-before-stop> leaves={','.join(leaves)} "
                  f"until={policy._town_restock_wait_until} gold={board.player.gold}", flush=True)
            return policy._town_restock_wait_key(board, circuit_asked=True)
    policy._reopen_supply_shops(reopened)
    return departure_rescues.first_approach(policy, board, reopened)


def _wait_can_supply(policy: Any, board: Any, supplies) -> bool:
    """Whether a turnover can end in each supply's purchase: the purse pays its known price, and no
    shelf offers it now (a ware refused for the pack, the load or the churn is refused after the
    turnover too)."""
    for _kind, category, stores in supplies:
        known = known_price(policy, category)
        if known is not None and not purse_pays(policy, board, known[0]):
            return False
        for store in stores:
            rows = (None if store == STORE_HOME
                    else policy._cross_town_shelf_evidence(board, store, category))
            if any(purse_pays(policy, board, price) for price, _units in rows or ()):
                return False
    return True


def wait_ware(policy: Any) -> str | None:
    """The ware the installed restock wait is for: the one answer to "whose wait is this"
    (``_retry_after_store_restock`` records it; its stores do not say it, Word of Recall and Cure
    Critical wait on the same two).  ``RECALL``, ``CURE``, or None: no wait installed, or one no
    reader tells apart (light, food, Teleportation, the Identify and mining wares, the gate's)."""
    return policy._town_restock_waiting_ware if policy._town_restock_waiting_for else None


def recall_wait_installed(policy: Any) -> bool:
    """The installed wait is Word of Recall's (``wait_ware``)."""
    return wait_ware(policy) == RECALL


def drop_wait(policy: Any) -> None:
    """Forget the restock cycle of the Temple and the Alchemist (its wait, its rechecks)."""
    policy._town_restock_waiting_for = ()
    policy._town_restock_wait_until = None
    policy._town_restock_rechecked.difference_update(RECALL_STORES)


def unwaitable_key(policy: Any, board: Any) -> str:
    """The recall may not wait: the town end answers the visit."""
    from hengbot.town_terminal import town_end_key  # import cycle
    drop_wait(policy)
    print(f"<restock-unwaitable> recall adequate={policy._recall_adequate(board)} "
          f"purchase_after_wait={recall_purchase_after_wait(policy, board)} "
          f"gold={board.player.gold}", flush=True)
    return town_end_key(policy, board)
