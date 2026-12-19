"""Leaving town over the weight limit when the weight relief has nothing legal left (MAINTAINABILITY.md 2).

Coordinator decision 2026-11-27 (under the owner's 2026-11-26 permission to change in-game
choices): an unmeetable "not over the weight limit" condition gives way.  n1-a life-545
(Amberite Rogue CL33) stopped in town 2026-11-27 10:28:49 under
``town:blocked:overweight-home-full-no-legal-relief`` at 164.6 lb of a 160.0 lb limit: 4.6 lb
over, which costs no speed at all in the game.

The game's facts (src of hengband):

* the limit: ``calc_weight_limit`` (player/player-status.cpp:2556-2563) is
  ``adj_str_wgt[STR] * 50`` tenths of a pound (x3/2 for the Berserker), ``_inventory_weight_limit``;
* the slowdown: ``calc_speed_bonus_by_weight`` (player-status/player-speed.cpp:43-51) is
  ``(weight - limit) / (limit / 5)`` over the limit (integer division): one speed for each fifth
  of the limit over it (32 lb at 160 lb), none for less (``angband_finale.slowdown``);
* the only other effect over the limit is drowning in deep water without levitation, swimming or
  water resistance (hpmp/hp-mp-processor.cpp:211-216), and navigation keeps off deep water
  whatever the player's state (``policy._is_avoidable_hazard_grid``: ``_damaging_terrain_ids``
  holds WATER + DEEP).

So the relief (Home deposit, then the sale or destruction of the unreserved surplus) runs first,
and when it has nothing legal left:

* a load whose slowdown is at most ``TOLERATED_SLOWDOWN`` departs (``give_way``);
* a heavier one sheds reserved quantities, the cheapest sale value per weight first, down to the
  tolerated weight (``shed_candidates``); what cannot be shed departs too (``give_way`` with
  ``force``): the excess is worn gear, which the equipment optimiser owns.

The same answer admits an equipment swap before it begins (``swap_departs``, read by
``equipment_swap_weight``): a swap whose load departs under this rule goes on, and one that would
not is dropped for the visit before anything is taken off.  n1-a life-545 2026-11-27 16:59: the
Home withdrawal of a 30.0 lb lance in place of a 25.0 lb axe was refused at 168.1 lb of a 165.0 lb
limit (no speed lost) after the axe was already deposited, and the visit re-entered Home for it
until livelock:exhausted.

The town end asks the same answer when the relief never opened (``relief_spent_key``, the last
rescue of the departure leaf ``inventory_weight_ready`` in departure_rescues).  n1-a life-545
2026-11-28 05:06: a Home withdrawal of four empty *Destruction* staffs (20.0 lb) took the pack to
181.4 lb of a 160.0 lb limit (no speed lost, the tolerated weight is 191.9 lb).  Every carried stack
was retained (the relief's route ``retained-only``), so no relief state was filed and ``give_way``
was never asked; the purchase deposit found no item held only by this visit's purchase, and the
visit stopped under town:blocked:survival:inventory_weight_ready.

The waiver holds for the rest of this town visit while the load stays within what it allowed;
``_inventory_overweight`` reads it (``limit``), so every town owner and the departure leaf
``inventory_weight_ready`` see one answer.  Every waiver is written to the overweight record
(``_overweight_surplus_record_path``) with its numbers.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from hengbot.angband_finale import slowdown

# The speed the departing load may cost: none.  player-speed.cpp:43-51 takes one speed for each
# fifth of the limit over it, so this allows up to limit + limit/5 - 1 tenths of a pound
# (160.0 lb limit: up to 191.9 lb).  n1-a life-545 2026-11-27 was 4.6 lb over.
TOLERATED_SLOWDOWN = 0

# The waiver of this town visit: {"epoch", "weight", "allowed", "limit", "cause"} (state_registry).
NAME = "_overweight_departure_waiver"

# The Home route's own terminal for the weight (policy_town ``_town_claims_active``): the sale and
# the waiver answer after it, so neither is refused by it.
HOME_ROUTE_TERMINAL = "overweight-home-unreachable"


def tolerated_weight(limit: int) -> int:
    """The heaviest load whose slowdown is at most ``TOLERATED_SLOWDOWN`` (player-speed.cpp:49)."""
    return limit + (TOLERATED_SLOWDOWN + 1) * (limit // 5) - 1


# How much more slowdown than at the waiver the waived load may reach before the waiver lapses:
# none.  The waiver is a fact about the speed lost, so it holds while the load costs no more
# speed than when it was given (a ration eaten or one potion bought changes nothing the game
# counts) and lapses once it costs more (player-speed.cpp:43-51: one speed per fifth of the
# limit).  n1-a life-545 2026-11-28 09:34: the forced waiver at 198.4 lb (slowdown 1) allowed
# exactly 198.4 lb, so any later purchase would have voided it.
WAIVER_EXTRA_SLOWDOWN = 0


def waiver_weight(limit: int, weight: int) -> int:
    """The heaviest load the waiver given at ``weight`` keeps: the top of its slowdown step plus
    ``WAIVER_EXTRA_SLOWDOWN``, at least the tolerated weight."""
    step = max(TOLERATED_SLOWDOWN, slowdown(weight, limit)) + WAIVER_EXTRA_SLOWDOWN
    return limit + (step + 1) * (limit // 5) - 1


def tolerated(policy: Any, snapshot: Any) -> bool:
    """Whether the board's load costs at most ``TOLERATED_SLOWDOWN`` speed."""
    limit = policy._inventory_weight_limit(snapshot)
    return (limit is not None and limit >= 5
            and slowdown(policy._inventory_weight(snapshot), limit) <= TOLERATED_SLOWDOWN)


def waiver(policy: Any, snapshot: Any) -> dict | None:
    """This visit's waiver while the board's load stays within it, else None.

    Within it is both the weight it allowed and the speed it lost (``WAIVER_EXTRA_SLOWDOWN``): a
    lower limit (a worn strength item swapped off) makes the same load cost more speed, and the
    waiver lapses.  n1-a life-545 2026-11-28 (fixture n1a-545-shop-travel-empty-1128): the waiver
    given at 170.3 lb on a 170.0 lb limit (no speed lost, 203.9 lb allowed) still held 198.4 lb
    after the limit fell to 165.0 lb, one speed lost.
    """
    held = getattr(policy, NAME, None)
    if (not held or not snapshot.in_town
            or held.get("epoch") != getattr(policy, "_town_visit_epoch", None)):
        return None
    weight = policy._inventory_weight(snapshot)
    if weight > held.get("allowed", -1):
        return None
    if not waived_speed_holds(held, weight, policy._inventory_weight_limit(snapshot)):
        return None
    return held


def waived_speed_holds(held: dict, weight: int, raw: int | None) -> bool:
    """Whether ``weight`` on the raw limit ``raw`` costs no more speed than the waiver ``held``
    lost when it was given (plus ``WAIVER_EXTRA_SLOWDOWN``)."""
    if raw is None or "weight" not in held or "limit" not in held:
        return True
    step = max(TOLERATED_SLOWDOWN, slowdown(held["weight"], held["limit"]))
    return slowdown(weight, raw) <= step + WAIVER_EXTRA_SLOWDOWN


def limit(policy: Any, snapshot: Any, current: int | None) -> int | None:
    """``current`` raised to the waiver's allowed weight (``_inventory_overweight``)."""
    held = None if current is None else waiver(policy, snapshot)
    return current if held is None else max(current, held["allowed"])


def give_way(policy: Any, snapshot: Any, cause: str, *, force: bool = False) -> bool:
    """Waive the weight for this visit when the load is tolerated (or ``force``); True if waived.

    The relief's state ends, and the Home route's terminal with it: the visit goes on to its
    ordinary departure.
    """
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None or not snapshot.in_town or not (force or tolerated(policy, snapshot)):
        return False
    weight = policy._inventory_weight(snapshot)
    allowed = max(waiver_weight(raw, weight), weight)
    record = dict(time=datetime.now(timezone.utc).isoformat(),
                  reason="town:overweight-departure-waived", cause=cause, forced=force,
                  weight=weight, limit=raw, allowed=allowed,
                  slowdown=slowdown(weight, raw), visit_epoch=policy._town_visit_epoch)
    setattr(policy, NAME, {"epoch": policy._town_visit_epoch, "weight": weight,
                           "allowed": allowed, "limit": raw, "cause": cause})
    path = policy._overweight_surplus_record_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"<overweight-departure-waived> cause={cause} weight={weight} limit={raw} "
          f"allowed={allowed} forced={force}", flush=True)
    policy._overweight_surplus_disposal = None
    release_home_route_terminal(policy)
    return True


def release_home_route_terminal(policy: Any) -> None:
    """End the weight's own stops: Home's route terminal (``HOME_ROUTE_TERMINAL``) and the town
    end's stop naming the weight leaf (``WEIGHT_LEAF``).  The waiver, or the relief's sale walking
    to a buyer (policy_home ``_overweight_surplus_sale_key``), answers after them.  The town end's
    ``survival:inventory_weight_ready`` refused that walk (policy_shop ``_shopping_approach_step``
    returns no step while a stop is named), and the sale fell to destroying the ware: replayed
    from n1-a life-546 2026-12-11 05:37:53 (tests/test_n1a_546_rod_hoard_1211_recorded.py), the 43
    surplus Rods of Teleport Other (store value 1,400 each) were destroyed beside a Magic shop."""
    if policy._town_blocked_reason in (HOME_ROUTE_TERMINAL, f"survival:{WEIGHT_LEAF}",
                                       f"unmet:{WEIGHT_LEAF}"):
        policy._town_blocked_reason = None


# The relief routes (policy_home ``_weight_relief_selection``) with nothing legal left for the
# weight: every carried item retained, or Home's deposits unreachable and the surplus short.
SPENT_ROUTES = frozenset({"retained-only", "home-unreachable"})
# The routes the relief's sale answers itself (it gives way inside when nothing legal is left).
SALE_ROUTES = frozenset({"sell-or-destroy"})
# The relief state's mark (``_overweight_surplus_disposal``) that the halt's relief filed it after
# every other owner gave no key: the sale does not hand the weight back to an owner-pending route.
OWNERS_SPENT = "owners_spent"
# The relief routes that are Home's (a deposit, Home's own relief).  Once Home's route for the
# weight is spent (``HOME_ROUTE_TERMINAL``: Home cannot take the weight this visit) the relief
# reads its order without Home: the surplus sale, else nothing legal is left.  n1-a life-546
# 2026-11-30 08:51: the route named a deposit of 16 spare arrows into a Home that composed none,
# so the load of 178.1 lb (175.0 lb limit, 209.9 lb tolerated) was never relieved.
HOME_ROUTES = frozenset({"deposit", "home-relief"})


def home_deposit_composes(policy: Any, board: Any) -> bool:
    """Whether Home's page composes a deposit on ``board``: the deposit composer's own answer
    (policy_home ``_find_home_deposit``), which the relief's sale reads too.

    The relief's route reads Home's room and passes (``_weight_relief_selection``), not the
    composer, which offers nothing while a full-Home relief holds Home (``relief_of``), even
    one waiting for its own town.  n1-a life-546 2026-12-01 03:38: the route named a deposit of
    the spare 30.0 lb lance (190.1 lb of a 180.0 lb limit, 215.9 lb tolerated), the Home page
    composed none under the cap tidy of town 2 (policy:none-store-exit twice), and the town end
    stopped town:blocked:survival:inventory_weight_ready.
    """
    return policy._find_home_deposit(board) is not None


def relief_spent_key(policy: Any, snapshot: Any, cause: str = "town-end-relief-spent", *,
                     home_spent: bool = False, owners_spent: bool = False) -> str | None:
    """The weight's answer once Home and the purchase deposit gave the town nothing: the town
    end's last rescue of ``inventory_weight_ready`` (departure_rescues ``overweight-give-way``)
    and Home's spent route (town_terminal ``overweight_home_key``).

    A sellable surplus is the relief's sale (``_overweight_surplus_sale_key``, its state filed
    here when no owner filed one).  A route with nothing legal left (``SPENT_ROUTES``) gives way
    at once when the load is tolerated (``give_way``); a heavier load goes to the same sale, which
    sheds reserved quantities (``shed_candidates``) or, with nothing to shed, gives way with
    ``force``.  Another route (a deposit, Home's relief, an owner still taking items) is that
    owner's: None -- except Home's routes (``HOME_ROUTES``) once Home's route is spent
    (``home_spent``), which read the relief's order without Home (the sale, else spent).  None
    also when the load is within the limit or the waiver was given (the caller reads the leaf
    again); else the relief's key.

    Home's routes are spent too when Home's page composes no deposit (``home_deposit_composes``).
    ``owners_spent`` (the halt, ``blocked_relief``): every other owner had its turn and gave no
    key, so any route left to one (Home's, ``owner-pending``) reads the order without it.
    """
    if not snapshot.in_town or not policy._inventory_overweight(snapshot):
        return None
    relief = policy._weight_relief_selection(snapshot)
    route = relief.route
    if (route in HOME_ROUTES
            and (home_spent or owners_spent or not home_deposit_composes(policy, snapshot))) or (
            owners_spent and route not in SALE_ROUTES | SPENT_ROUTES):
        # Home (or the owner the route names) cannot take the weight: the relief's own order
        # without it -- the sale when the surplus clears the excess, else nothing legal is left.
        route = ("sell-or-destroy"
                 if sum(entry[2].weight * entry[3] for entry in relief.surplus) >= relief.excess
                 else "home-unreachable")
    if route not in SALE_ROUTES | SPENT_ROUTES:
        return None
    if route in SPENT_ROUTES and give_way(policy, snapshot, cause):
        return None
    if policy._overweight_surplus_disposal is None:
        policy._overweight_surplus_disposal = {"town": policy._effective_town_id(snapshot)}
    if owners_spent:
        # The sale does not hand the weight back to an owner that already gave no key.
        policy._overweight_surplus_disposal[OWNERS_SPENT] = True
    return policy._town_producer_entry(
        "_overweight_surplus_sale_key", lambda: policy._overweight_surplus_sale_key(snapshot),
        family="shop-sell")


# ---------------------------------------------------------------------------------------------
# The one entry of every weight-caused town halt (maintainability review 2026-11-30).
#
# Six town stops in three days (2fd370ac32, 1a3ecaa31d, e870d5e3c9, 137f43deac, 580af1ccb6,
# 24091cc3af) were a route that halted for the weight without asking the weight's one answer
# above.  Every weight-caused town halt is now named here (``name_halt``) and raised here
# (``halt_or_relief``); ``policy_town._town_blocked_key`` asks ``blocked_relief`` before it names
# any stop, so a weight halt named earlier (the need router's ``_town_claims_active``) passes the
# same chain.  scripts/weight_halt_lint.py fails on a weight reason assigned anywhere else.

# Home's passes are spent (``HOME_ROUTE_TERMINAL`` above) and every carried item is retained or
# still owned (``record_retained_only``): named stops the relief answers before they halt.
RETAINED_ONLY = "overweight-retained-only"
# Broken mechanisms of the relief's own sale (designed_stop_lint_sites.json: mechanism): a posted
# destruction the board never shows, and the same ware sold twice in one visit.
DESTROY_UNOBSERVED = "overweight-surplus-destroy-unobserved"
REBUY_LOOP = "overweight-surplus-rebuy-loop"
MECHANISM_HALTS = frozenset({DESTROY_UNOBSERVED, REBUY_LOOP})
WEIGHT_HALTS = frozenset({HOME_ROUTE_TERMINAL, RETAINED_ONLY}) | MECHANISM_HALTS
# The halts the relief chain answers first while the load is over the limit, with the cause each
# waiver and forced departure records: Home's spent route, and the departure minimum no town owner
# satisfies (policy_town ``_town_departure_unsatisfiable``), whose weight is the relief's.
RELIEF_CAUSES = {HOME_ROUTE_TERMINAL: "home-route-spent",
                 "departure-unsatisfiable": "departure-unsatisfiable"}
# The departure leaf of the weight (departure_leaf_classes): the town end names its stop
# ``survival:<leaf>`` or ``unmet:<leaf>`` (town_terminal ``town_end_stop_reason``), a weight halt
# that is answered by the same chain.  n1-a life-546 2026-12-01 03:38:54 stopped under
# town:blocked:survival:inventory_weight_ready at 190.1 lb of a 180.0 lb limit (no speed lost):
# the chain answered only the two causes above.
WEIGHT_LEAF = "inventory_weight_ready"
LEAF_CAUSE = "town-end-weight-leaf"


def relief_cause(reason: str | None) -> str | None:
    """The cause the relief chain records for the halt ``reason``, or None: not the weight's."""
    if reason in RELIEF_CAUSES:
        return RELIEF_CAUSES[reason]
    if reason is not None and reason.rpartition(":")[2] == WEIGHT_LEAF:
        return LEAF_CAUSE
    return None
# ``blocked_relief`` left the halt to ``_town_blocked_key`` (no key of its own).
UNANSWERED = object()


def name_halt(policy: Any, reason: str) -> None:
    """Name the weight halt ``reason`` (one of ``WEIGHT_HALTS``) for ``_town_blocked_key``, which
    raises it only after ``blocked_relief`` (the need router names Home's terminal and goes on)."""
    if reason not in WEIGHT_HALTS and relief_cause(reason) is None:
        raise ValueError(f"not a weight halt: {reason}")
    policy._town_blocked_reason = reason


def halt_or_relief(policy: Any, board: Any, cause: str) -> str | None:
    """The one entry of a weight-caused town halt: name ``cause`` and hand it to the town's blocked
    key, which asks the relief chain (``blocked_relief``) first.  A mechanism halt
    (``MECHANISM_HALTS``) is not relieved: it stops as the broken mechanism it is."""
    name_halt(policy, cause)
    return policy._town_blocked_key(board)


def blocked_relief(policy: Any, board: Any):
    """The relief ladder in its one order, before ``_town_blocked_key`` names a stop.

    Asked for every weight halt the chain relieves (``relief_cause``: Home's spent route, the
    departure minimum, the town end's weight leaf) while the load is over the limit (else
    ``UNANSWERED``).  Every other town owner has had its turn on this board and given no key, so
    the ladder reads the routes left to them as spent (``owners_spent``):

    1. the weight's answer (``relief_spent_key``): the surplus sale, the give-way at the tolerated
       weight, the shedding of reserved quantities and the forced give-way with nothing to shed;
    2. the give-way of the load it leaves (``give_way``: tolerated, or ``force`` when nothing is
       left to shed, the 2026-11-27 rule), then the visit's departure (the departure minimum's
       other causes stay its own halt).

    The halt is named only past both: a load the sale could still shed on a later board (the
    sale composes nothing now: the hit points, a hostile, an owner holding the items), recorded
    as ``RETAINED_ONLY`` when every carried item is retained or owned.

    A weight halt named on an earlier board whose load is no longer over the limit (the relief
    shed it, or this visit's waiver holds again) is settled (``settled_halt``): it is released
    and the visit departs, as after the ladder's own give-way.
    """
    reason = policy._town_blocked_reason
    cause = relief_cause(reason)
    if cause is None:
        return UNANSWERED
    if not policy._inventory_overweight(board):
        return settled_halt(policy, board, cause)
    key = relief_spent_key(policy, board, cause, home_spent=reason == HOME_ROUTE_TERMINAL,
                           owners_spent=True)
    if key is not None:
        if reason != HOME_ROUTE_TERMINAL:
            policy._town_blocked_reason = None
        return key
    if (policy._inventory_overweight(board)
            and not give_way(policy, board, cause, force=not sheddable(policy, board))):
        if record_retained_only(policy, board):
            name_halt(policy, RETAINED_ONLY)
        return UNANSWERED
    # The weight is settled (relieved or waived; the waiver ended Home's terminal): the town
    # end's weight leaf is no halt any more, and the visit departs.  The departure minimum's
    # other causes, if any, are its own halt.
    if relief_cause(policy._town_blocked_reason) == LEAF_CAUSE:
        policy._town_blocked_reason = None
    if policy._town_blocked_reason is None:
        return policy.force_visit_departure(board, cause)
    return UNANSWERED


def ladder(policy: Any, board: Any, cause: str, *, home_spent: bool = False):
    """The relief ladder's steps 1 and 2 (``blocked_relief``) once every other owner gave no key:
    the weight's key (``relief_spent_key`` with ``owners_spent``), None when the weight is settled
    (within the limit, or given way: tolerated, or forced with nothing left to shed), or
    ``UNANSWERED`` when the load stays over the limit (a sale that composes nothing now).

    For a town-end stop named on another leaf (town_end_dive ``stop_key``): ``blocked_relief`` asks
    the same two steps in place for a stop named on the weight, where scripts/weight_halt_lint.py
    reads the halt as the ladder's last step."""
    key = relief_spent_key(policy, board, cause, home_spent=home_spent, owners_spent=True)
    if key is not None:
        return key
    if (policy._inventory_overweight(board)
            and not give_way(policy, board, cause, force=not sheddable(policy, board))):
        return UNANSWERED
    return None


def settled_halt(policy: Any, board: Any, cause: str):
    """The answer to a weight halt on a board whose load is within the limit or this visit's
    waiver (``_inventory_overweight`` False): the weight is settled, so Home's route terminal and
    the town end's weight leaf are released and the visit departs (``force_visit_departure``, as
    at the end of ``blocked_relief``).  The departure minimum's own halt
    (``departure-unsatisfiable``) has causes besides the weight and stays ``UNANSWERED``.

    Home's terminal is a permanent latch value (policy ``_cross_decision_latches``), so a halt
    named while the load was over stays named on every later board.  n1-a life-546 2026-12-14
    10:13 (bot-04840b922, tests/test_n1a_overweight_home_1214.py): the waiver given at 220.5 lb
    (185.0 lb limit, 221.9 lb allowed) lapsed when the visit's purchase made 222.5 lb, Home's
    terminal was named, the relief destroyed the unsellable 3.0 lb 歌集 (219.5 lb, inside the
    waiver again), and the still-named terminal stopped the bot
    town:blocked:overweight-home-unreachable at a load that costs no speed.
    """
    if cause not in (RELIEF_CAUSES[HOME_ROUTE_TERMINAL], LEAF_CAUSE):
        return UNANSWERED
    release_home_route_terminal(policy)
    if policy._town_blocked_reason is not None:
        return UNANSWERED
    return policy.force_visit_departure(board, cause)


def sheddable(policy: Any, board: Any) -> bool:
    """Whether the relief can still shed weight from ``board``: an unreserved surplus row, or a
    quantity ``shed_candidates`` names that the relief's disposal composes (``composable_quantity``).

    A reserved quantity the reservation refuses to dispose of is not sheddable: the relief's
    sale and destruction (``_overweight_surplus_sale_key``) compose no key for it, so a ladder
    that counted it never reached the forced give-way (n1-a life-546 2026-12-04 12:47, below)."""
    relief = policy._weight_relief_selection(board)
    return bool(relief.surplus or shed_candidates(policy, board, list(relief.surplus),
                                                  composable=True))


# The relief's own disposal of a shed row: the destruction ``_overweight_surplus_sale_key`` composes
# outside a store (``_town_item_command_entry_key`` with this sink and owner).  Its serializer
# (item_reservation ``item_command``) destroys the reservation's verdict quantity, the retention
# surplus, and composes nothing for a reserved quantity (the in-store sale is refused the same way,
# 2026-11-28 shed-sale-uncomposable).
DISPOSAL_OWNER = "shop-sell"
DISPOSAL_SINK = "overweight-surplus"


def composable_quantity(policy: Any, snapshot: Any, item: Any) -> int:
    """How many of ``item`` the relief's disposal composes on ``snapshot``: the reservation's verdict
    quantity for the relief's sink (``DISPOSAL_SINK``), 0 when another owner holds it.

    n1-a life-546 2026-12-04 12:47 (turn 12449217): ``shed_candidates`` named 15 Potions of Heroism
    (``heroism-carry``) and the mining set's Dwarven pick (``mining:digging-tool``); both are
    reserved, the destruction's serializer refused them (``ownership:item-reserved:
    overweight-surplus:serializer-error``), and the town stopped
    town:blocked:survival:inventory_weight_ready at 219.9 lb of a 175.0 lb limit."""
    from hengbot.item_reservation import reservation_verdict
    verdict = reservation_verdict(policy, snapshot, item, DISPOSAL_OWNER, DISPOSAL_SINK)
    if verdict.owner is not None:
        return 0
    return max(0, int(verdict.quantity if verdict.quantity is not None else item.count))


def record_retained_only(policy: Any, board: Any) -> bool:
    """Record a departure held by retained weight alone, with its numbers; True if recorded.

    No retained item is chosen here: the record shows which retention reasons hold the weight
    over the limit (owner 2026-10-10: always record).  A block reached while held items still have
    a pending owner (``owner-pending``) is recorded the same way, with its route: those owners did
    not act before the block.
    """
    relief = policy._weight_relief_selection(board)
    if relief.route not in ("retained-only", "owner-pending"):
        return False
    record = dict(
        time=datetime.now(timezone.utc).isoformat(),
        reason="town:blocked:" + RETAINED_ONLY,
        route=relief.route,
        weight=relief.weight, limit=relief.limit, excess=relief.excess,
        retained=[list(entry) for entry in relief.retained],
        visit_epoch=policy._town_visit_epoch,
    )
    path = policy._overweight_surplus_record_path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
    return True


def sale_uncomposed(key: str | None) -> bool:
    """Whether the relief's in-store sale composed no key (None or the empty ``""`` of
    ``_batch_sell_key``): the relief then gives way with ``force`` and leaves the page, so no
    empty key reaches the driver (n1-a life-545 2026-11-28 08:43, no-key-exhausted)."""
    return not key


def shed_candidates(policy: Any, snapshot: Any, chosen: list, *, extra: int = 0,
                    composable: bool = False) -> list:
    """Reserved quantities to shed after ``chosen`` (the relief's surplus rows), cheapest first.

    Rows in the relief's shape (value, signature, item, count, stores).  Kept out: artifacts,
    the rows ``chosen`` already sheds, the copy of a book the character casts from
    (``realm_spell_book.retained_count``), and any count whose removal leaves a departure supply
    short (``_carried_disposal_preserves_departure``, the relief's own test).  The order is the sale
    value per tenth of a pound, cheapest first; the counts stop at the tolerated weight.
    ``extra`` is weight a planned change adds to the board's load (``swap_departs``).

    ``composable``: only the quantities the relief's disposal composes on this board (the module
    function ``composable_quantity``).  The relief itself (its sale, ``sheddable``) and a Home take
    (``take_departs``) read it so: what the reservation refuses is never shed on this board.  An
    equipment swap (``swap_departs``, 2026-11-27) reads every reserved quantity: its load is judged
    before the swap, and the pack's retention after it (the ammunition the overweight pack keeps,
    ``_ammo_carry_target``) is not this board's.
    """
    from hengbot import realm_spell_book, store_settlement
    from hengbot.baseitem_knowledge import item_base_cost
    from hengbot.never_dispose import disposal_refused
    from hengbot.model import (STORE_ALCHEMIST, STORE_ARMOURY, STORE_BLACK, STORE_BOOK, STORE_GENERAL,
                               STORE_MAGIC, STORE_TEMPLE, STORE_WEAPON)
    from hengbot.store_sale import known_sale_value
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return []
    need = (policy._inventory_weight(snapshot) + extra - tolerated_weight(raw)
            - sum(entry[2].weight * entry[3] for entry in chosen))
    taken = {entry[2].slot for entry in chosen}
    rows = []
    for item in snapshot.inventory:
        if item.slot in taken or item.weight <= 0 or item.count <= 0 or item.is_artifact:
            continue
        if disposal_refused(snapshot, item) or realm_spell_book.own_book(policy, snapshot, item):
            # The reservation refuses its sale and destroy (never_dispose; owner 2026-12-01
            # 「破壊の杖を守るような動き」): a shed row for it would be composed and refused.
            # The character's own realm books are never shed (2026-12-07, realm_spell_book
            # ``own_book``).
            continue
        value = max(0, known_sale_value(item, item_base_cost(item, policy._baseitem_costs)) or 0)
        spare = item.count - realm_spell_book.retained_count(policy, snapshot, item)
        if composable:
            spare = min(spare, composable_quantity(policy, snapshot, item))
        if spare > 0:
            rows.append((value / item.weight, item, value, spare))
    shed = []
    for _, item, value, spare in sorted(rows, key=lambda row: (row[0], row[1].slot)):
        if need <= 0:
            break
        count = min(spare, -(-need // item.weight))
        if not policy._carried_disposal_preserves_departure(snapshot, item, count):
            continue
        # The buyers a sale may still walk to this visit (store_settlement, class C6).
        stores = store_settlement.open_sale_stores(policy, snapshot, item, tuple(
            store for store in (STORE_ALCHEMIST, STORE_MAGIC, STORE_WEAPON,
                                STORE_ARMOURY, STORE_GENERAL, STORE_TEMPLE, STORE_BOOK, STORE_BLACK)
            if policy._store_accepts_sale(store, item)))
        shed.append((value * count, policy._item_signature(item), item, count, stores))
        need -= item.weight * count
    return shed


def addition_departs(policy: Any, snapshot: Any, added: int, *, item: Any = None) -> bool:
    """The one weight answer of a town acquisition (a purchase, a Home take, the mining kit):
    whether the load after adding ``added`` tenths of a pound departs by the relief's ladder.

    It departs when it is within the tolerated weight (``tolerated_weight``: no speed lost), when
    the relief can shed what lies above it (``swap_departs``), or when what the relief cannot shed
    stays over the tolerated weight and the addition stays within the slowdown step the forced
    give-way departs with (``forced_step_admits``, ``forced_residual``).
    The pack's composers ask it through their admissions (town_pack_budget ``purchase_fits`` /
    ``home_take_fits``) and ``pack_weight_answer.weight_addition_admitted``, so no planner adds
    weight the ladder cannot leave town with (scripts/weight_halt_lint.py).
    """
    if added <= 0 or not getattr(snapshot, "in_town", False):
        return True
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return True
    load = policy._inventory_weight(snapshot) + added
    if load <= tolerated_weight(raw):
        return True
    return (swap_departs(policy, snapshot, load, [])
            or forced_step_admits(policy, snapshot, added, item=item))


def forced_step_admits(policy: Any, snapshot: Any, added: int, *, item: Any = None) -> bool:
    """Whether ``added`` tenths of a pound depart with a load the ladder already leaves with by force.

    A load over the tolerated weight once the relief has shed what it can (``forced_residual``)
    departs by the forced give-way (``give_way`` with ``force``, the 2026-11-27 rule), whose waiver keeps the load up to
    the top of its slowdown step (``waiver_weight``: player-speed.cpp:43-51 counts only the step).
    An addition within that step costs no speed the departure does not already lose, so the ladder
    departs with it too.  Refusing it left a mandatory supply unbuyable for good: n1-b life-450
    2026-12-10 22:46 (Mindflayer Magic-Eater Lv17, bot-17c6b11a8), strength drained 13 -> 3,
    carried 82.9 lb of a 50.0 lb limit (59.9 lb tolerated, 89.9 lb the step's top), worn gear and
    reserved supplies only; the Alchemist's Restore Strength (0.4 lb, 364 gold), the Temple's 18
    Word of Recall scrolls (0.5 lb, 220 gold) and the Home's 6 were refused with 11823 gold, every
    forced departure read one more scroll, and at 2 of 10 the town end stopped
    town:blocked:survival:recall_departure_ready
    (tests/test_n1b_450_overweight_recall_1210_recorded.py).

    The step is spent in order (town_pack_budget ``forced_step_claims``): the addition of ``item``
    leaves free the weight the claims ahead of it still need (``forced_step_reserve``): the
    Restore Strength that lifts the limit, then the mandatory supplies to their adequacy, then to
    their targets with Word of Recall first; an optional item leaves room for all of them.  The
    first admission, without the order, let the Home's oil, 12 Teleportation and a ration take the
    step's 8.0 lb before the Temple's Word of Recall: n1-b life-450 2026-12-11 01:35:50 stopped
    town:blocked:survival:recall_departure_ready again at 89.9 lb with 2 scrolls
    (tests/test_n1b_450_recall_order_1211_recorded.py).
    """
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return False
    residual = forced_residual(policy, snapshot)
    if residual is None:
        return False
    from hengbot.town_pack_budget import forced_step_reserve
    return residual + added + forced_step_reserve(policy, snapshot, item, added) <= waiver_weight(
        raw, residual)


def forced_residual(policy: Any, snapshot: Any) -> int | None:
    """The load the forced give-way departs with, or None when the ladder departs without force.

    The relief first sheds what it can on this board (``sheddable``: the unreserved surplus rows
    and the quantities ``shed_candidates`` names that its disposal composes); when what is left
    is still over the tolerated weight, nothing legal is left to shed and the ladder gives way by
    force (``blocked_relief``) with that residual load.  None when the load is tolerated or the
    shed reaches the tolerated weight (``swap_departs`` answers then).

    Before 2026-12-11 any sheddable row closed the forced step, so a load the relief can lighten
    only partly refused every addition, the mandatory supplies too, though the ladder departs
    with it by force once the row is shed.  n1-a life-546 2026-12-11 17:24:20 (bot-92de2bd20):
    243.4 lb of a 185.0 lb limit (221.9 lb tolerated, 258.9 lb the step's top) with seven kept
    artifacts (owner 2026-11-20: only the named ones are sold) and the Home full (240/240); the one
    sheddable row was a 3.0 lb crown, so 2 Rations (2.0 lb, stacking) were refused at both towns'
    General Stores with 91-99 on the shelf, and the town end stopped
    town:blocked:survival:food_ready (tests/test_n1a_546_packfull_food_1211_recorded.py).

    None too while the shed lowers the load's slowdown step (``waiver_weight`` of the residual below
    that of the load): the relief's sale goes first, and the step the departure keeps is read on the
    load it leaves.  Admitting by the residual's step before the sale bought the rations one at a
    time, each eaten before the next, while the step was still the load's; the relief's walk to a
    buyer came after the sell stage and destroyed a *Destruction* scroll the Magic shop buys
    (n1-a life-546 2026-12-11 05:37:53, 332.4 lb of a 185.0 lb limit, the shed of 61 rods and the
    scroll from slowdown 3 to 1; tests/test_n1a_546_rod_hoard_1211_recorded.py).
    """
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return None
    weight = policy._inventory_weight(snapshot)
    if weight <= tolerated_weight(raw):
        return None
    relief = policy._weight_relief_selection(snapshot)
    chosen = list(relief.surplus)
    residual = weight - sum(entry[2].weight * entry[3] for entry in (
        *chosen, *shed_candidates(policy, snapshot, chosen, composable=True)))
    if residual <= tolerated_weight(raw) or waiver_weight(raw, residual) < waiver_weight(raw, weight):
        return None
    return residual


def forced_step_units(policy: Any, snapshot: Any, item: Any, quantity: int) -> int:
    """The units of a ``quantity`` purchase of ``item`` the forced slowdown step admits
    (``forced_step_admits``), at least one: outside a forced step, ``quantity`` itself.  A stack
    the step cannot take whole is bought in the part it can (n1-b life-450 2026-12-11: after
    Word of Recall's 4.0 lb, 2.0 lb of the step's 8.0 lb was left for the Teleportation short of
    their adequacy, and 12 of them refused the whole purchase)."""
    raw = policy._inventory_weight_limit(snapshot)
    weight = getattr(item, "weight", 0) or 0
    if (quantity <= 1 or raw is None or weight <= 0
            or forced_residual(policy, snapshot) is None):
        return quantity
    return next((units for units in range(quantity, 0, -1)
                 if forced_step_admits(policy, snapshot, weight * units, item=item)), 1)


def take_departs(policy: Any, snapshot: Any, added: int, *, item: Any = None,
                 quantity: int = 1) -> bool:
    """The weight answer of a Home take (town_pack_budget ``home_take_fits``): ``addition_departs``
    with only what the relief composes on this board shed (``shed_candidates`` ``composable``).

    ``item``/``quantity``: the take itself.  The full-Home relief's round-trip ware
    (item_fate ``relief_round_trip``) is taken out only to be sold or destroyed at once, so the
    relief's own disposal of it (``composable_quantity``) is shed first.  n1-a life-546 2026-12-01
    (fixture n1a-546-equipment-home-terminal-1201, step 85): the relief took a 100.0 lb chest from
    the 240/240 Home at 179.5 lb of a 221.9 lb tolerated weight and destroyed it at once (steps 89-90,
    owner 2026-11-22: sell what has a price, destroy only what does not); counting only the pack's
    composable shed refused the take, and the full Home was never relieved.

    A Home take is never worth shedding reserved supplies for: the take is left in Home instead,
    and the relief cannot shed them anyway (the reservation refuses).  n1-a life-546 2026-12-04
    12:47 (turn 12449217, journal row 169): the mining set's second digger ★ナイン (25.0 lb) was
    admitted at 194.9 lb of a 175.0 lb limit (209.9 lb tolerated) because 15 Potions of Heroism and
    the set's first digger were counted as shed; the take made 219.9 lb (one speed), nothing was
    shed, and the town stopped town:blocked:survival:inventory_weight_ready.  An equipment swap's
    own withdrawal keeps ``addition_departs``: the swap was admitted before its first step
    (``swap_departs``, 2026-11-27), and refusing a step half-way leaves the character half-swapped.
    """
    if added <= 0 or not getattr(snapshot, "in_town", False):
        return True
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return True
    load = policy._inventory_weight(snapshot) + added
    if item is not None:
        from hengbot import item_fate
        if item_fate.relief_round_trip(policy, item):
            load -= max(0, getattr(item, "weight", 0) or 0) * min(
                max(1, quantity), composable_quantity(policy, snapshot, item))
    if load <= tolerated_weight(raw):
        return True
    shed = shed_candidates(policy, snapshot, [], extra=added, composable=True)
    return (load - sum(entry[2].weight * entry[3] for entry in shed) <= tolerated_weight(raw)
            or forced_step_admits(policy, snapshot, added, item=item))


def swap_departs(policy: Any, snapshot: Any, load: int, chosen: list) -> bool:
    """Whether ``load`` (this board's load after a planned change, ``chosen`` shed) departs.

    ``chosen`` holds the rows the change already leaves behind (the relief's shape); ``load`` is
    the board's weight less them plus what the change adds.  The load departs when it is within
    the tolerated weight once ``shed_candidates`` sheds what it may: the relief sheds exactly that
    after the change, and gives way at the tolerated weight (``give_way``).
    """
    raw = policy._inventory_weight_limit(snapshot)
    if raw is None:
        return True
    if load <= tolerated_weight(raw):
        return True
    remaining = policy._inventory_weight(snapshot) - sum(
        entry[2].weight * entry[3] for entry in chosen)
    shed = shed_candidates(policy, snapshot, chosen, extra=load - remaining)
    return load - sum(entry[2].weight * entry[3] for entry in shed) <= tolerated_weight(raw)
