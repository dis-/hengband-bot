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
"""
from __future__ import annotations

from typing import Any

from hengbot.model import STORE_ALCHEMIST, STORE_TEMPLE
from hengbot.town_visit_plan import stage_of, stage_room

RECALL_STORES = (STORE_TEMPLE, STORE_ALCHEMIST)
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


def recall_wait_installed(policy: Any) -> bool:
    """The installed wait is the recall suppliers' (``_retry_after_store_restock``)."""
    return set(policy._town_restock_waiting_for or ()) == set(RECALL_STORES)


def drop_recall_wait(policy: Any) -> None:
    """Forget the recall restock cycle (its wait, its rechecks)."""
    policy._town_restock_waiting_for = ()
    policy._town_restock_wait_until = None
    policy._town_restock_rechecked.difference_update(RECALL_STORES)


def unwaitable_key(policy: Any, board: Any) -> str:
    """The recall may not wait: the town end answers the visit."""
    from hengbot.town_terminal import town_end_key  # import cycle
    drop_recall_wait(policy)
    print(f"<restock-unwaitable> recall adequate={policy._recall_adequate(board)} "
          f"purchase_after_wait={recall_purchase_after_wait(policy, board)} "
          f"gold={board.player.gold}", flush=True)
    return town_end_key(policy, board)
