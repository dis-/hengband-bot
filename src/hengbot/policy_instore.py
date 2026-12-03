"""In-store shop operations and shelf evidence.

SOL-DESIGN-store-reentry-20261003 (revision 2), user decisions 2026-10-03:
「入り直しの仕組みも含めて見直す」 / final spec 「承認・自宅も段階2で変える」.

Part A (IST, section 3.1): on an ordinary shop's observed page the bot buys,
sells or inscribes right there, one operation per barrier board, instead of
observing, leaving and composing a one-shot outside.  Every operation is
selected from the board the executor observed now: the letter is that board's
emitted row, the executor's slot-by-slot screen check passed for that board,
and the page is page one.  Anything else falls back to the existing
observe-and-leave path unchanged.

Part B (section 3.3): an ordinary shop's shelf, observed while the game cannot
have restocked it, proves a planned stop fruitless; the stop is not added.

Phase 0 (section 3.6) runs both parts as a log-only shadow with pure
selectors (section 3.0); Phase 1 acts behind ``--in-store-shop-ops``.
Home (Phase 2) is not part of this module.
"""

from __future__ import annotations
from hengbot.item_reservation import reserved_item_command
from hengbot.item_identity import shelf_identity, without_any_block
from hengbot.town_hold import open_execution_delegation as town_open_execution_delegation
from hengbot.town_visit import town_visit
from hengbot import sale_progress

from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
import time

from hengbot.model import Snapshot, StoreState, TVAL_WAND
from hengbot.policy_constants import (
    BUY_KEY,
    IN_STORE_BREAKER_REASON_PREFIX,
    IN_STORE_BUY_REASON,
    IN_STORE_DONE_REASON,
    IN_STORE_INSCRIBE_REASON,
    IN_STORE_OPERATION_REASONS,
    IN_STORE_SELL_REASON,
    LEAVE_STORE_KEY,
    SELL_KEY,
    STORE_HOME,
    STORE_MAINTENANCE_INTERVAL_TURNS,
    STORE_RETRY_TURNS,
    STORE_STUCK_LIMIT,
)
from hengbot.policy_types import ProcurementHomeGate, StoreVisitPhase
from hengbot.town_pack_budget import assuming_room, room_assumed

# A shelf observation's ``cause`` when its page gives no operation (``_shelf_evidence_entry``).
SHELF_UNAFFORDABLE = "unaffordable"
SHELF_NOT_ON_SHELF = "not-on-shelf"
# The page holds a ware the visit wants, refused only by the pack's room: no absence.
SHELF_PACK_REFUSED = "pack-refused"
# The purse the unaffordable check gives the dry run: every shelf price is below it.
_UNBOUNDED_GOLD = 10**9


def shelf_item_name(name: str) -> str:
    """The emitted name without inscriptions (owner change: {売出中}, discounts)."""
    return without_any_block(name)


def shelf_signature(store: StoreState) -> tuple[tuple[str, int, int, int], ...]:
    """Design 3.3.1: page-one stock without price and inscription."""
    return tuple(sorted(
        (shelf_item_name(item.name), item.tval, item.sval, item.count)
        for item in store.items
    ))


def _row_identity(item) -> tuple:
    return (item.name, item.tval, item.sval, item.count, item.price,
            getattr(item, "charges", 0))


def expected_buy_confirmation(price: int, quantity: int, *, wand_stack: bool) -> str | None:
    """purchase-order.cpp prompt_to_buy: price x amount; None for a wand stack."""
    if wand_stack:
        return None
    return f"買値 ${price * quantity} で買いますか？[Y/n]"


class InStoreMixin:
    """Section 3 of SOL-DESIGN-store-reentry-20261003 (Phase 0 and Phase 1)."""

    # ------------------------------------------------------------ switches
    def observe_store_screen(self, verified: bool | None) -> None:
        """CLI: whether the executor's screen shows this board's page slot by slot.

        ``input_executor._store_page_is_on_screen`` on the ready screen and the
        ready board's store record (design 3.1 condition 3); ``None`` when the
        decision board did not come from the executor's barrier.
        """
        self._in_store_screen_verified = verified

    def _in_store_ops_active(self) -> bool:
        return bool(getattr(self, "_in_store_ops_enabled", False)) and (
            getattr(self, "_in_store_breaker", None) is None
        )

    def load_in_store_breaker(self, path: Path | None) -> dict | None:
        """CLI start: a tripped breaker stays off until a human removes the file."""
        self._in_store_breaker_path = path
        if path is None or not path.exists():
            return None
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            record = {"cause": "unreadable-breaker-file"}
        if not isinstance(record, dict):
            record = {"cause": "unreadable-breaker-file"}
        self._in_store_breaker = (
            str(record.get("cause", "unknown")),
            record.get("decision_sequence"),
        )
        return record

    def trip_in_store_breaker(self, cause: str) -> dict:
        """Disable IST for this process and every restart (design 3.1, Q4/Q5)."""
        record = {
            "cause": cause,
            "decision_sequence": self._decision_sequence,
            "time": datetime.now().astimezone().isoformat(),
            "reason": IN_STORE_BREAKER_REASON_PREFIX + cause,
        }
        self._in_store_breaker = (cause, self._decision_sequence)
        path = getattr(self, "_in_store_breaker_path", None)
        if path is not None:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(record, ensure_ascii=False) + "\n",
                                encoding="utf-8")
            except OSError as error:
                record["write_error"] = str(error)
        self._in_store_note("breaker", record)
        return record

    def _in_store_attribute(self, name: str) -> dict:
        """A dict attribute a restored older checkpoint may lack (design 3.2)."""
        return self.__dict__.setdefault(name, {})

    def _in_store_best_effort(self, name: str, *args, **kwargs):
        """Keep advisory IST work from interrupting the ordinary decision path."""
        reason = self.last_reason
        try:
            return getattr(self, name)(*args, **kwargs)
        except Exception as error:
            self.last_reason = reason
            # Do not depend on the failed shadow's telemetry helper to report it.
            telemetry = getattr(self, "_in_store_telemetry", None)
            if not isinstance(telemetry, dict) or telemetry.get(
                    "decision_sequence") != self._decision_sequence:
                telemetry = {"decision_sequence": self._decision_sequence}
                self._in_store_telemetry = telemetry
            telemetry[name.removeprefix("_in_store_").lstrip("_") + "_error"] = {
                "type": type(error).__name__, "message": str(error),
            }
            return None

    # ------------------------------------------------------------ telemetry
    def _in_store_note(self, name: str, value) -> None:
        telemetry = getattr(self, "_in_store_telemetry", None)
        if not isinstance(telemetry, dict) or telemetry.get(
                "decision_sequence") != self._decision_sequence:
            telemetry = {"decision_sequence": self._decision_sequence}
            self._in_store_telemetry = telemetry
        telemetry[name] = value

    # ------------------------------------------------------------ purity
    @contextmanager
    def _in_store_pure_scope(self):
        """Design 3.0: selectors run here leave no attribute rebound behind.

        ``_next_purchase`` and the sale finders are the pure selectors the
        design names; they still write diagnostics (and, in the mana-food
        branch, a Home request).  Every rebinding and the diagnostics dict
        are put back so the shadow cannot change a later decision.
        """
        # The town visit's fields were policy attributes: their rebindings
        # are put back the same way.
        visit = town_visit(self)
        visit_before = dict(visit.__dict__)
        before = dict(self.__dict__)
        diagnostics = dict(getattr(self, "_shop_selector_diagnostics", {}) or {})
        try:
            yield
        finally:
            for name in tuple(self.__dict__):
                if name not in before:
                    del self.__dict__[name]
            for name, value in before.items():
                if self.__dict__.get(name, value) is not value or name not in self.__dict__:
                    self.__dict__[name] = value
            visit.__dict__.update(visit_before)
            current = self.__dict__.get("_shop_selector_diagnostics")
            if isinstance(current, dict):
                current.clear()
                current.update(diagnostics)

    def _in_store_selection(self, snapshot: Snapshot) -> dict | None:
        """The pure answer to "is there an operation on this page" (design 3.0).

        Mirrors ``_shop_core``'s order: a pending disposal, then sales, then
        the next purchase.  Returns the would-be key; it never calls ``_shop``.
        """
        store = snapshot.store
        if store is None or store.store_type == STORE_HOME:
            return None
        with self._in_store_pure_scope():
            if snapshot.player.hungry and self._find_edible(snapshot) is None:
                return {"op": "survival", "would_key": None}
            pending_disposal = getattr(self, "_pending_disposal_item", None)
            completed_disposal_successor = None
            if (pending_disposal is not None
                    and not self._pending_disposal_completed(snapshot)):
                return {"op": "disposal", "would_key": None}
            if pending_disposal is not None:
                completed_disposal_successor = (
                    self._departure_blocking_page_purchase(snapshot)
                )
            if self._home_disposal_pending is not None:
                return {"op": "disposal", "would_key": None}
            ledger = getattr(self, "_in_store_entry_ledger", None)
            if ledger is not None and ledger.get("ops", 0) > 0:
                required = self._departure_blocking_page_purchase(snapshot)
                if required is not None:
                    item = required.item
                    quantity = required.quantity
                    from hengbot.item_reservation import store_item_key
                    purchase = store_item_key(self, snapshot, "buy", item, "shop-buy",
                                              quantity=quantity)
                    if purchase is not None:
                        return {"op": "buy", "would_key": purchase,
                                "letter": item.letter, "identity": _row_identity(item),
                                "target": {"letter": item.letter, "name": item.name,
                                           "price": item.price, "count": item.count},
                                "quantity": quantity,
                                "expected_confirm": expected_buy_confirmation(
                                    item.price, quantity,
                                    wand_stack=item.tval == TVAL_WAND and item.count > 1)}
            pending = self._batch_sell_pending
            if (pending is not None and pending.get("store_type") == store.store_type
                    and pending.get("phase") == "await-inscription"):
                # Re-address the inscribed item on this post-op pack. The
                # stateful batch seller will validate the same row once.
                entries = pending["entries"]
                if len(entries) != 1:
                    return None
                entry = entries[0]
                sale = next((item for item in snapshot.inventory
                             if self._sale_item_identity(item) == entry["signature"]
                             and self._item_has_sale_tag(item, str(entry["tag"]))), None)
                if (sale is None
                        or not self._store_accepts_sale(store.store_type, sale)
                        or not self._sale_tag_is_unique(snapshot, sale, str(entry["tag"]))):
                    return None
                surplus = self._retention_surplus(snapshot, sale)
                quantity = sale.count if surplus <= 0 else min(sale.count, surplus)
                from hengbot.item_reservation import store_item_key
                sell = store_item_key(self, snapshot, "sell", sale, "shop-sell",
                                      quantity=quantity, address=str(entry["tag"]))
                if sell is None:
                    return None
                return {"op": "sell", "pending_sale": True, "would_key": sell}
            sales = (self._current_store_sale_candidates(snapshot)
                     if self._batch_sell_pending is None else [])
            if sales:
                sale = sales[0]
                digit = self._unique_sale_tag(snapshot, sale)
                target = {"slot": sale.slot, "name": sale.name,
                          "count": sale.count, "tval": sale.tval,
                          "sval": sale.sval}
                if digit is None:
                    return {"op": "sell", "would_key": None, "target": target}
                if self._item_has_sale_tag(sale, digit):
                    surplus = self._retention_surplus(snapshot, sale)
                    quantity = sale.count if surplus <= 0 else min(sale.count, surplus)
                    from hengbot.item_reservation import store_item_key
                    key = store_item_key(self, snapshot, "sell", sale, "shop-sell",
                                         quantity=quantity, address=digit)
                    if key is None:
                        return None
                    return {"op": "sell", "would_key": key, "target": target}
                prefix = reserved_item_command(self, snapshot, "inscribe", sale, "shop-sell")
                if prefix is None:
                    return None
                return {"op": "inscribe",
                        "would_key": prefix + self._sale_tag_text(sale, digit) + "\r",
                        "target": target}
            item = (
                completed_disposal_successor.item
                if completed_disposal_successor is not None
                else self._next_purchase(snapshot)
            )
            if item is None:
                return None
            # Use the existing pure Home gate, never its stateful wrapper.
            # Running _shop's Home rearm here would change the outside
            # fallback's owner before the original composition boundary.
            home_gate = self._evaluate_purchase_home_gate(snapshot, item)
            home_first = ("home-first-purchase", store.store_type,
                          *self._item_signature(item))
            if (home_gate is ProcurementHomeGate.BLOCKED
                    or (home_gate is ProcurementHomeGate.HOME_FIRST
                        and home_first not in self._town_visit_ledger.rearmed_work_signatures)):
                return {"op": "home-first", "would_key": None}
            quantity = self._purchase_quantity(snapshot, item)
            wand_stack = item.tval == TVAL_WAND and item.count > 1
            from hengbot.item_reservation import store_item_key
            purchase = store_item_key(self, snapshot, "buy", item, "shop-buy",
                                      quantity=quantity)
            if purchase is None:
                return None
            return {
                "op": "buy",
                "would_key": purchase,
                "letter": item.letter,
                "identity": _row_identity(item),
                "target": {"letter": item.letter, "name": item.name,
                           "price": item.price, "count": item.count},
                "quantity": quantity,
                "expected_confirm": expected_buy_confirmation(
                    item.price, quantity, wand_stack=wand_stack),
            }

    def _in_store_preconditions(self, snapshot: Snapshot, selection: dict | None,
                                *, continuing: bool = False) -> dict:
        """Design 3.1 trigger and letter/page conditions, each by name.

        ``continuing``: a later page of an entry that already emitted IST
        operations; its own inscribed sale awaiting this page is not an
        old-path operation.
        """
        store = snapshot.store
        visit = self._store_visit
        sale_pending = self._batch_sell_pending
        own_inscription = bool(
            continuing and sale_pending is not None
            and sale_pending.get("store_type") == store.store_type
            and sale_pending.get("phase") == "await-inscription"
        )
        # The purchase watch this very decision's ``_shop`` set for the row it emitted is that
        # emission, not an old-path operation: the emitted-row check after ``_shop`` read it as
        # one and refused every continuation whose emitted row was not the selection's (n1-b
        # life-424 2026-11-29 16:58: the selection wanted a ration, ``_shop`` emitted the second
        # shovel, its own watch failed the check, town:blocked:shop-required-operation-uncomposable).
        inflight = self._store_buy_inflight
        own_buy = bool(
            continuing and inflight is not None
            and inflight[0] == store.store_type and inflight[-1] == self._decision_sequence
        )
        row_ok = True
        if selection is not None and selection.get("op") == "buy":
            row = next((item for item in store.items
                        if item.letter == selection["letter"]), None)
            row_ok = row is not None and _row_identity(row) == selection["identity"]
        return {
            "flag": bool(getattr(self, "_in_store_ops_enabled", False)),
            "breaker_clear": getattr(self, "_in_store_breaker", None) is None,
            "visit_ready": bool(
                visit is not None and visit.store_type == store.store_type
                and visit.phase != StoreVisitPhase.CLOSED),
            "no_old_path_operation": bool(
                (inflight is None or own_buy)
                and (sale_pending is None or own_inscription)
                and not (visit is not None and visit.operation_posted)),
            "page_one": store.page_top == 0,
            "identity": row_ok,
            "screen_on_page": getattr(self, "_in_store_screen_verified", None) is True,
        }

    # ------------------------------------------------------------ Phase 0
    def _in_store_shadow(self, snapshot: Snapshot) -> None:
        """Log what IST would do on this observe-and-leave page (no effect)."""
        started = time.perf_counter()
        selection = self._in_store_selection(snapshot)
        conditions = self._in_store_preconditions(snapshot, selection)
        shadow = {
            "store": snapshot.store.store_type,
            "op": None if selection is None else selection.get("op"),
            "would_key": None if selection is None else selection.get("would_key"),
            "target": None if selection is None else selection.get("target"),
            "expected_confirm": (
                None if selection is None else selection.get("expected_confirm")),
            "preconditions": conditions,
        }
        shadow["ms"] = round((time.perf_counter() - started) * 1000, 3)
        self._in_store_note("shadow", shadow)
        if selection is not None and selection.get("would_key"):
            self._in_store_attribute("_in_store_shadow_last")[snapshot.store.store_type] = {
                "sequence": self._decision_sequence,
                "would_key": selection["would_key"],
                "target": selection.get("target"),
            }
        else:
            self._in_store_attribute("_in_store_shadow_last").pop(snapshot.store.store_type, None)

    def _in_store_shadow_agreement(self, snapshot: Snapshot, released: str) -> None:
        """Phase 0: compare a stage-2 release with the shadow of its page."""
        shadow = self._in_store_attribute("_in_store_shadow_last").pop(snapshot.store.store_type, None)
        if shadow is None:
            return
        body = released[:-1] if released.endswith(LEAVE_STORE_KEY) else released
        same_identity = None
        target = shadow.get("target") or {}
        if body.startswith(BUY_KEY) and len(body) > 1:
            row = next((item for item in snapshot.store.items
                        if item.letter == body[1]), None)
            same_identity = row is not None and (
                row.name, row.price, row.count) == (
                target.get("name"), target.get("price"), target.get("count"))
        self._in_store_note("agreement", {
            "store": snapshot.store.store_type,
            "shadow_sequence": shadow["sequence"],
            "shadow_key": shadow["would_key"],
            "released_key": released,
            "same_body": shadow["would_key"] == body,
            "same_identity": same_identity,
        })

    # ------------------------------------------------------------ Phase 1
    def _in_store_try_start(self, snapshot: Snapshot) -> str | None:
        """The observe-and-leave page: start an IST entry, or fall back (None)."""
        if not self._in_store_ops_active():
            return None
        selection = self._in_store_selection(snapshot)
        if selection is None or not selection.get("would_key"):
            return None
        conditions = self._in_store_preconditions(snapshot, selection)
        self._in_store_note("start", {"op": selection["op"], "preconditions": conditions})
        if not all(conditions.values()):
            return None
        visit = self._store_visit
        self._in_store_entry_ledger = {
            "store": snapshot.store.store_type,
            "opened_sequence": visit.opened_sequence,
            "ops": 0,
            "pending": None,
            "ended": False,
        }
        key = self._in_store_emit(snapshot, selection, first=True)
        if key is None:
            self._in_store_entry_ledger = None
        return key

    def _in_store_entry_key(self, snapshot: Snapshot) -> str | None:
        """An entry that emitted an IST operation continues IST or leaves."""
        ledger = getattr(self, "_in_store_entry_ledger", None)
        if ledger is None:
            return None
        visit = self._store_visit
        if (
            snapshot.store.store_type != ledger["store"]
            or visit is None
            or visit.opened_sequence != ledger["opened_sequence"]
            or visit.store_type != ledger["store"]
        ):
            self._in_store_entry_ledger = None
            return None
        if visit.operation_posted and not visit.operation_released:
            # An outside one-shot composed this visit's operation (a Home
            # relief sale commits it on the observed page while outside), but
            # only its entry key has been sent.  Its bound tail is released
            # on this page, so the ledger's pending operation was never
            # posted and its missing effect proves nothing yet.
            return None
        breaker = getattr(self, "_in_store_breaker", None)
        if breaker is not None:
            return self._in_store_leave(
                snapshot, IN_STORE_BREAKER_REASON_PREFIX + str(breaker[0]))
        pending = ledger["pending"]
        if pending is not None and self._decision_sequence > pending["sequence"]:
            if pending["kind"] == "inscribe" and self._in_store_inscription_observed(snapshot):
                self._in_store_effect_confirmed(snapshot)
            else:
                # Buy/sell confirmation ran on this board already
                # (policy.py one-shot confirmation); still pending means the
                # state-bound post-operation board shows no effect: no
                # in-store retry, the entry ends (design 3.1).
                ledger["ended"] = True
        if ledger["ended"]:
            pending = ledger.get("pending")
            # F3's visible defect stop covers an unconfirmed release sale
            # blocking its same-entry required purchase. Preserve the ordinary
            # no-retry exit for an unconfirmed buy.
            if pending is not None and pending.get("kind") == "sell":
                required = self._departure_blocking_page_operation(snapshot)
                if required is not None:
                    return self._in_store_required_operation_stop(
                        snapshot, "sale-no-effect", required,
                    )
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        if ledger["ops"] >= STORE_STUCK_LIMIT:
            # Every operation so far took effect (an unconfirmed one ended the
            # entry above), so a spent budget is no defect: the visit's owners
            # take the rest from the outside.  n1-a life-477 2026-11-04 08:54: a
            # 30000-gold book sold and an Identify staff swap, row k still wanted.
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        selection = self._in_store_selection(snapshot)
        if selection is None or not selection.get("would_key"):
            # Pure end-of-visit selection: _shop is reserved for an actual
            # operation, not run again merely to compute a leave command.
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        conditions = self._in_store_preconditions(snapshot, selection, continuing=True)
        self._in_store_note("continue", {
            "op": None if selection is None else selection.get("op"),
            "ops": ledger["ops"], "preconditions": conditions,
        })
        if not all(conditions.values()):
            required = self._unfinished_required_page_operation(snapshot)
            if required is not None:
                self._drop_required_page_operation(
                    snapshot, "selection-emission-mismatch", required)
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        key = self._in_store_emit(snapshot, selection, first=False)
        if key is None:
            required = self._unfinished_required_page_operation(snapshot)
            if required is not None:
                self._drop_required_page_operation(
                    snapshot, "selection-emission-mismatch", required)
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        return key

    def _unfinished_required_page_operation(self, snapshot: Snapshot) -> dict | None:
        """The page's required operation an entry that cannot go on leaves undone.

        The preflight predicts a departure's blocker; the ordinary order may
        rank another purchase first, but a purchase it does not want at all is
        no unfinished work of this entry (the third such stop: n1-b life-276
        2026-10-31, n1-c life-106 2026-11-02, n1-a life-476 2026-11-04 02:30, an
        Identify staff the open mining set's order does not buy).  The entry
        leaves and the visit's owners take it from the outside.
        """
        required = self._departure_blocking_page_operation(snapshot)
        if required is None or required["op"] != "buy":
            return required
        with self._in_store_pure_scope():
            return required if self._next_purchase(snapshot) is not None else None

    def _required_page_operation_record(self, snapshot: Snapshot, cause: str,
                                        operation: dict) -> None:
        """The decision row's record of a required page operation the entry cannot finish."""
        self._shop_selector_diagnostics["required-page-continuation"] = {
            "cause": cause,
            "store": snapshot.store.store_type if snapshot.store else None,
            "operation": operation.get("op"),
            "signature": (self._item_signature(operation["purchase"].item)
                          if operation.get("purchase") is not None
                          else self._item_signature(operation["item"])
                          if operation.get("item") is not None else None),
            "row": (operation["purchase"].item.letter
                    if operation.get("purchase") is not None
                    else getattr(operation.get("item"), "slot", None)),
            "quantity": (operation["purchase"].quantity
                         if operation.get("purchase") is not None
                         else operation.get("quantity")),
            "generation": self._decision_sequence,
            "budget_identity": (getattr(self, "_store_visit", None).opened_sequence
                                if getattr(self, "_store_visit", None) is not None else None),
        }

    def _in_store_required_operation_stop(self, snapshot: Snapshot, cause: str,
                                          operation: dict) -> str:
        """Publish a typed stop when the screen refused the entry's operation (a sale that took
        no effect blocking its same-entry required purchase: a mechanism)."""
        self._required_page_operation_record(snapshot, cause, operation)
        self._town_blocked_reason = "shop-required-operation-uncomposable"
        return self._town_blocked_key(snapshot)

    def _drop_required_page_operation(self, snapshot: Snapshot, cause: str,
                                      operation: dict) -> None:
        """A required page operation this entry cannot compose is dropped for this visit
        (MAINTAINABILITY.md rule 2): the shop is settled as composing nothing until the game
        shows a different state (``nonhome_attempted_without_effect``) and the visit's plan goes
        on; the departure's own leaves then answer the requirement (its rescues, the town end's
        waiver or the 1F mining cycle).  Before 2026-11-29 this was the stop
        town:blocked:shop-required-operation-uncomposable."""
        self._required_page_operation_record(snapshot, cause, operation)
        self._shop_selector_diagnostics["required-page-continuation"]["dropped"] = True
        store_type = snapshot.store.store_type if snapshot.store is not None else None
        if store_type is None:
            return
        self._set_town_store_attempted(store_type, snapshot.turn, "required-operation-uncomposable")
        self._town_visit_ledger.pending_nonhome_effect_observation.add(store_type)
        record = self._shop_selector_diagnostics["required-page-continuation"]
        print(f"<required-operation-dropped> store={store_type} cause={cause} "
              f"row={record.get('row')} quantity={record.get('quantity')}", flush=True)

    def _in_store_emit(self, snapshot: Snapshot, selection: dict | None, *,
                       first: bool) -> str | None:
        """Call ``_shop`` once for this page; emit only p/d/{ (design 3.1).

        A first page whose ``_shop`` result is anything else falls back to
        observe-and-leave; its result is kept for the outside composition so
        ``_shop`` is not run twice for the same page (design 3.0).
        """
        store = snapshot.store
        # The ordinary selector's answer for this page, read before ``_shop`` binds its
        # purchase: once bound, the bought unit counts as carried and the pure selector no
        # longer wants it (the last unit of a need: n1-b life-424 2026-11-29 16:58, the second
        # shovel of the digger target 2 read as unwanted after its own emission).
        ordinary_before = None
        if not first:
            with self._in_store_pure_scope():
                ordinary_before = self._next_purchase(snapshot)
        key = self._shop(snapshot)
        if key == LEAVE_STORE_KEY and (
                (self.last_reason or "").startswith(("shop:buy", "shop:in-store-buy"))
                or (not first
                    and self.last_reason == "shop:home-first-before-purchase")):
            # The stateful selector may discover after the pure preflight that
            # the purchase is no longer wanted. Preserve that leave as the end
            # of this visit instead of handing it off with a stale buy reason.
            # A leave with its own reason (a refusal or defect) keeps the
            # first-page fallback so the outside composition still sees it.
            # The stateful Home gate can send a later page's required buy Home
            # first after the pure gate admitted it; _shop has already re-armed
            # Home for that one detour, so the leave ends this entry (n1-b
            # life-276 2026-10-31 08:49, shop-required-operation-uncomposable).
            self._in_store_note("fallback", {
                "shop_key": key, "shop_reason": self.last_reason,
            })
            return self._in_store_leave(snapshot, IN_STORE_DONE_REASON)
        if not key or not key.startswith((BUY_KEY, SELL_KEY, "{")):
            if first:
                self._in_store_shop_fallback = {
                    "store": store.store_type,
                    "generation": self._decision_sequence,
                    "key": key,
                    "reason": self.last_reason,
                }
            self._in_store_note("fallback", {"shop_key": key, "shop_reason": self.last_reason})
            return None
        if key.startswith(BUY_KEY) and (
                selection is None or selection.get("op") != "buy"
                or key[1:2] != selection.get("letter")):
            # The continuation preflight can prefer a departure blocker while
            # the ordinary shop selector prefers an earlier quest purchase.
            # Re-address that emitted row from this visible page before
            # accepting it; never trust the key by itself.
            row = (next((item for item in store.items
                         if item.letter == key[1:2]), None)
                   if not first else None)
            quantity = 0
            ordinary = None
            rebuilt_key = None
            if row is not None:
                # Same standard as a first operation: the pure ordinary
                # selector must pick this row and rebuild this exact key.
                ordinary = ordinary_before
                with self._in_store_pure_scope():
                    quantity = self._purchase_quantity(snapshot, row)
                    from hengbot.item_reservation import store_item_key
                    rebuilt_key = store_item_key(
                        self, snapshot, "buy", row, "shop-buy", quantity=quantity,
                    )
            emitted_selection = (None if row is None else {
                "op": "buy", "letter": row.letter,
                "identity": _row_identity(row),
            })
            emitted_conditions = self._in_store_preconditions(
                snapshot, emitted_selection, continuing=not first,
            )
            emitted_row_verified = bool(
                not first
                and row is not None
                and sum(item.letter == key[1:2] for item in store.items) == 1
                and ordinary is not None
                and (ordinary.letter, _row_identity(ordinary))
                == (row.letter, _row_identity(row))
                and key == rebuilt_key
                and emitted_conditions["page_one"]
                and emitted_conditions["identity"]
                and emitted_conditions["screen_on_page"]
                and quantity >= 1
                and quantity <= row.count
                and row.price * quantity <= snapshot.player.gold
            )
            if not emitted_row_verified:
                # A first page hands ``_shop``'s own result to the outside
                # composition path. Its purchase watch must survive until
                # outside confirmation. A continuation with an unverified
                # row ends here and retains the visible uncomposable stop.
                if not first:
                    self._store_buy_inflight = None
                self._in_store_note("fallback", {"shop_key": key, "identity": False})
            if first:
                self._in_store_shop_fallback = {
                    "store": store.store_type,
                    "generation": self._decision_sequence,
                    "key": key,
                    "reason": self.last_reason,
                }
            if not emitted_row_verified:
                return None
            self._in_store_note("emitted-buy-verified", {
                "letter": row.letter,
                "identity": _row_identity(row),
                "quantity": quantity,
                "preconditions": emitted_conditions,
            })
        return self._in_store_commit_operation(snapshot, key)

    def _in_store_commit_operation(self, snapshot: Snapshot, key: str) -> str:
        """Bind every direct store-page operation, including Home surplus sales."""
        store = snapshot.store
        visit = self._store_visit
        ledger = self._in_store_entry_ledger
        # A direct Home-relief operation can start a new visit before the
        # ordinary entry handler has discarded the previous visit's ledger.
        # Bind the inscription and its sale continuation to this exact visit.
        if (ledger is None or ledger["store"] != store.store_type
                or ledger["opened_sequence"] != visit.opened_sequence):
            self._in_store_entry_ledger = {
                "store": store.store_type, "opened_sequence": visit.opened_sequence,
                "ops": 0, "pending": None, "ended": False,
            }
        reason = (
            IN_STORE_BUY_REASON if key.startswith(BUY_KEY)
            else IN_STORE_SELL_REASON if key.startswith(SELL_KEY)
            else IN_STORE_INSCRIBE_REASON
        )
        family = "shop-buy" if key.startswith(BUY_KEY) else "shop-sell"
        visit = self._store_visit
        visit.transition(StoreVisitPhase.OPERATING)
        visit.operation_posted = True
        visit.operation_released = True
        visit.operation_effect_observed = False
        visit.operation_producer_family = family
        visit.operation_key = key
        visit.claim_operation_identity = (store.store_type, visit.opened_sequence, key)
        visit.posted_sequence = self._decision_sequence
        visit.posted_turn = snapshot.turn
        town_open_execution_delegation(
            self, family, family,
            ("shop-operation", visit.opened_sequence, store.store_type, key),
            ("plan-stop-operation", store.store_type,
             tuple(sorted(getattr(visit, "requester_families", ())))),
            "inventory/gold-effect", "shop-one-shot-existing-budget",
        )
        ledger = self._in_store_entry_ledger
        ledger["pending"] = {
            "kind": ("buy" if key.startswith(BUY_KEY)
                     else "sell" if key.startswith(SELL_KEY) else "inscribe"),
            "key": key,
            "sequence": self._decision_sequence,
            "turn": snapshot.turn,
        }
        # Observation ownership (design 3.1, review change 2): a page IST
        # acted on never leaves a composable observation behind.
        if (self._shop_observation is not None
                and self._shop_observation[0].store_type == store.store_type):
            self._shop_observation = None
        self._in_store_shop_fallback = None
        self.last_reason = reason
        self._offer_execution(
            key, producer=family,
            work_id=f"store-page:{store.store_type}:{self._decision_sequence}:{reason}",
            next_step=("shop.purchase.send" if key.startswith(BUY_KEY)
                       else "shop.sale.send" if key.startswith(SELL_KEY) else "shop.page.send"),
            arguments=(store.store_type,),
            expected_effect="store-page-effect" if key.startswith("{") else "inventory/gold-effect",
            continuation="shop.page.observe", budget_ref="store-visit-existing-budget")
        self._record_shop_selector_diagnostics(snapshot, key)
        self._in_store_note("operation", {"key": key, "reason": reason,
                                          "ops": ledger["ops"]})
        return key

    def _in_store_leave(self, snapshot: Snapshot, reason: str) -> str:
        """End an IST entry with the operation's own exit (no observation)."""
        ledger = self._in_store_entry_ledger
        if ledger is not None:
            ledger["ended"] = True
        visit = self._store_visit
        if visit is not None:
            # The executor has completed this input operation, including
            # when its fresh board shows no business effect. Its remaining
            # buy/sell watch belongs to the outside confirmation budget;
            # it must not advertise an input tail still owning this exit.
            visit.operation_posted = False
        self.last_reason = reason
        family = (visit.operation_producer_family
                  if reason == IN_STORE_DONE_REASON and visit is not None
                  and visit.operation_producer_family in {"shop-buy", "shop-sell"}
                  else "shop-buy" if reason == IN_STORE_DONE_REASON else "store-router")
        self._offer_execution(
            LEAVE_STORE_KEY,
            producer=family,
            work_id="shop:in-store-leave",
            next_step="store.leave.send",
            arguments=(snapshot.store.store_type,),
            expected_effect="outside-store",
        )
        self._in_store_note("leave", {"reason": reason})
        return LEAVE_STORE_KEY

    def _in_store_post_op_board(self, snapshot: Snapshot) -> bool:
        """The state-bound STORE board after this entry's posted buy/sell."""
        ledger = getattr(self, "_in_store_entry_ledger", None)
        if ledger is None or snapshot.store is None:
            return False
        visit = getattr(self, "_store_visit", None)
        pending = ledger.get("pending")
        return bool(
            visit is not None
            and visit.opened_sequence == ledger["opened_sequence"]
            and visit.store_type == ledger["store"]
            and pending is not None
            and pending["kind"] in {"buy", "sell"}
            and snapshot.store.store_type == ledger["store"]
            and self._decision_sequence > pending["sequence"]
        )

    def _in_store_inscription_observed(self, snapshot: Snapshot) -> bool:
        pending = self._batch_sell_pending
        if pending is None or pending.get("phase") != "await-inscription":
            return False
        return all(
            any(
                self._sale_item_identity(current) == entry["signature"]
                and self._item_has_sale_tag(current, str(entry["tag"]))
                for current in snapshot.inventory
            )
            for entry in pending["entries"]
        )

    def _in_store_effect_confirmed(self, snapshot: Snapshot) -> None:
        """Design 3.2: effect seen on the open page; the visit keeps operating."""
        ledger = self._in_store_entry_ledger
        ledger["ops"] += 1
        ledger["pending"] = None
        visit = self._store_visit
        if visit is not None:
            visit.transition(StoreVisitPhase.OPERATING)
            visit.operation_posted = False
            visit.operation_released = False
            visit.operation_effect_observed = False
            visit.operation_key = None
            visit.claim_operation_identity = None

    def _in_store_reconcile(self, owner: str, business_outcome: str | None) -> None:
        """Executor-proven results of an IST operation (design 3.1 refusals)."""
        if owner not in IN_STORE_OPERATION_REASONS or business_outcome is None:
            return
        ledger = getattr(self, "_in_store_entry_ledger", None)
        if owner == IN_STORE_BUY_REASON and business_outcome == "failed:purchase-refused":
            self._store_buy_inflight = None
            self._in_store_entry_ledger = None
            self._close_store_visit("in-store-buy-refused")
            return
        if business_outcome == "refused:store-full":
            # The store has no room (store/sell-order.cpp): no sale happened, the
            # in-store path is sound.  The store is full for this visit; the ware
            # goes to another buyer (``note_store_full``), the breaker stays clear.
            self.note_store_full(None)
            return
        cause = {
            "failed:price-mismatch": "price-mismatch",
            "refused:store-command": "store-command-refused",
            "failed:unowned-screen": "unowned-screen",
            "failed:terminal": "terminal",
        }.get(business_outcome)
        if cause is None:
            return
        # The operation did not happen: its watches end with it.
        if owner == IN_STORE_BUY_REASON:
            self._store_buy_inflight = None
        elif self._batch_sell_pending is not None:
            self._batch_sell_pending = None
        if ledger is not None:
            ledger["pending"] = None
        visit = self._store_visit
        if visit is not None and visit.operation_posted:
            visit.operation_posted = False
            visit.operation_released = False
            visit.operation_key = None
            visit.claim_operation_identity = None
        self.trip_in_store_breaker(cause)

    def note_store_full(self, store_type: int | None) -> None:
        """A sale refused by a full store: the store takes no more sales this visit.

        The sale's watches end with the operation that did not happen, the store visit
        stops holding it, and the store joins the visit's refused stores
        (``_store_sale_refused``), so every sale path picks another buyer.
        """
        pending = self._batch_sell_pending
        visit = self._store_visit
        if store_type is None:
            store_type = (int(pending["store_type"]) if pending is not None
                          else visit.store_type if visit is not None else None)
        if store_type is not None:
            self._store_sale_refused.add(store_type)
        self._batch_sell_pending = None
        sale_progress.end(self, batch=True, stuck=True)
        ledger = getattr(self, "_in_store_entry_ledger", None)
        if ledger is not None:
            ledger["pending"] = None
        if visit is not None and visit.operation_posted:
            visit.operation_posted = False
            visit.operation_released = False
            visit.operation_key = None
            visit.claim_operation_identity = None
        self._in_store_note("store-full", {"store": store_type,
                                           "decision_sequence": self._decision_sequence})

    def _in_store_cached_shop(self, observation) -> tuple[bool, str | None]:
        """The in-store ``_shop`` result of this observed page, if IST ran it."""
        cached = getattr(self, "_in_store_shop_fallback", None)
        self._in_store_shop_fallback = None
        if (
            cached is None
            or observation is None
            or cached["store"] != observation[0].store_type
            or cached["generation"] != observation[1]
        ):
            return False, None
        self.last_reason = cached["reason"]
        return True, cached["key"]

    # ------------------------------------------------------------ Part B
    def _observe_shelf_evidence(self, snapshot: Snapshot) -> None:
        """Design 3.3.2: record page one and what is known about last_visit."""
        started = time.perf_counter()
        store = snapshot.store
        if store is None or store.store_type == STORE_HOME or store.page_top != 0:
            return
        town = self._effective_town_id(snapshot)
        pages = self._in_store_attribute("_shelf_evidence").setdefault("pages", {})
        key = (town, store.store_type)
        signature = shelf_signature(store)
        previous = pages.get(key)
        restock = None
        window = None
        opened = getattr(getattr(self, "_store_visit", None), "opened_sequence", None)
        entering = previous is not None and opened != previous.get("opened_sequence")
        if previous is not None:
            if entering and snapshot.turn - previous["turn"] >= STORE_MAINTENANCE_INTERVAL_TURNS:
                restock = "elapsed"
            elif entering and self._shelf_changed_beyond_trades(previous, signature):
                restock = "changed"
            if restock is not None:
                window = snapshot.turn
            elif (previous["window"] is not None
                  and snapshot.turn < previous["window"] + STORE_MAINTENANCE_INTERVAL_TURNS):
                window = previous["window"]
        # Dry runs are keyed by the shelf signature; a new observation of any
        # shelf starts a fresh cache so it never outgrows one town stay.
        self._in_store_attribute("_shelf_evidence_cache").clear()
        pages[key] = {
            "opened_sequence": opened,
            "turn": snapshot.turn,
            "signature": signature,
            "page": store,
            "stock_num": store.stock_num,
            "page_size": store.page_size,
            "window": window,
            "restock": restock,
            "trades": [],
        }
        # A no-operation verdict is conservative for every ordinary-shop
        # category: if any purchase or sale is possible, keep every stop.
        # Populate the category ledger on every observed board, including
        # categories whose needs will only be armed after a later purchase.
        with self._in_store_pure_scope():
            absent = self._shelf_dry_run_absent(snapshot, store)
            categories = {spec.category for spec in self._town_need_registry()
                          if spec.ordering_class not in {"home-first", "post-alchemist-home"}}
        ledger = self._in_store_attribute("_shelf_evidence").setdefault("ledger", {})
        for category in categories:
            ledger[(town, store.store_type, category)] = (snapshot.turn, signature, absent)
        outcome = self._in_store_attribute("_plan_shadow_pending").pop(key, None)
        if outcome is not None:
            self._in_store_attribute("_plan_shadow_visits")[key] = {
                **outcome, "visited_turn": snapshot.turn, "productive": False}
        self._in_store_note("shelf_observe_ms", round((time.perf_counter() - started) * 1000, 3))

    def _in_store_shadow_visit_outcome(self, snapshot: Snapshot) -> None:
        """Audit would-skip visits after their actual confirmed trades/exit."""
        if snapshot.store is not None:
            return
        audits = self._in_store_attribute("_plan_shadow_visits")
        if audits:
            self._in_store_note("plan_shadow_outcomes", [
                {**entry, "exited_turn": snapshot.turn,
                 "fruitless": not entry["productive"]} for entry in audits.values()])
            audits.clear()

    @staticmethod
    def _shelf_changed_beyond_trades(previous: dict, signature) -> bool:
        """Rule (a): a change the bot's own trades since then cannot explain.

        Only (tval, sval) groups the bot did not trade are compared: a bought
        stack's display name can change with its count.  A sale, or a
        purchase on a multi-page shelf (rows shift between pages), leaves (a)
        unestablished.
        """
        trades = previous["trades"]
        if any(trade[0] == "sell" for trade in trades):
            return False
        multi_page = (
            isinstance(previous.get("stock_num"), int)
            and isinstance(previous.get("page_size"), int)
            and previous["stock_num"] > previous["page_size"]
        )
        if trades and multi_page:
            return False
        traded = {(trade[2], trade[3]) for trade in trades}

        def groups(rows) -> Counter:
            counts: Counter = Counter()
            for name, tval, sval, count in rows:
                if (tval, sval) not in traded:
                    counts[(name, tval, sval)] += count
            return counts

        return groups(previous["signature"]) != groups(signature)

    def _note_shelf_trade(self, snapshot: Snapshot, store_type: int, kind: str,
                          signature: tuple, quantity: int, gold_spent: int = 0) -> None:
        """A confirmed own trade with this shelf since its last observation.

        A purchase confirmed by gold alone (the carried name differs from the
        shelf name) counts the units its gold paid for at the observed price.
        """
        record = self._in_store_attribute("_shelf_evidence").get("pages", {}).get(
            (self._effective_town_id(snapshot), store_type))
        if record is None:
            return
        name, tval, sval = signature[:3]
        name = shelf_item_name(str(name))
        if kind == "buy" and quantity <= 0:
            row = next((item for item in record["page"].items
                        if shelf_identity(item) == (name, tval, sval)), None)
            quantity = (
                max(1, gold_spent // row.price)
                if row is not None and row.price > 0 and gold_spent > 0 else 1
            )
        record["trades"].append((kind, name, tval, sval, quantity))
        audit = self._in_store_attribute("_plan_shadow_visits").get(
            (self._effective_town_id(snapshot), store_type))
        if audit is not None:
            audit["productive"] = True

    @staticmethod
    def _shelf_page_after_trades(record: dict) -> StoreState:
        """The observed page minus what the bot bought from it since then.

        Without a restock the shelf changes only by the player's own trades
        (design 3.3.2); a one-shot buy happens after its page was observed, so
        the bought units are taken off that page.  A sold item's shelf row
        cannot be predicted and is not added.
        """
        page = record["page"]
        bought: Counter = Counter()
        for kind, name, tval, sval, quantity in record["trades"]:
            if kind == "buy":
                bought[(name, tval, sval)] += quantity
        if not bought:
            return page
        items = []
        for item in page.items:
            identity = shelf_identity(item)
            taken = min(bought[identity], item.count)
            bought[identity] -= taken
            if item.count - taken > 0:
                items.append(replace(item, count=item.count - taken) if taken else item)
        return replace(page, items=items)

    @staticmethod
    def _shelf_evidence_valid(record: dict, turn: int) -> bool:
        """Hard window [E, E+10000) when last_visit is known, else the 5000 rule."""
        if record["window"] is not None:
            return turn < record["window"] + STORE_MAINTENANCE_INTERVAL_TURNS
        return turn - record["turn"] < STORE_RETRY_TURNS

    def _shelf_dry_run_absent(self, snapshot: Snapshot, page: StoreState) -> bool:
        """Pure dry run (design 3.0): would this remembered page give no operation?"""
        view = replace(snapshot, store=page)
        with self._in_store_pure_scope():
            if snapshot.player.hungry and self._find_edible(snapshot) is None:
                return False
            if (getattr(self, "_pending_disposal_item", None) is not None
                    or self._home_disposal_pending is not None):
                return False
            pending = self._batch_sell_pending
            if pending is not None and pending.get("store_type") == page.store_type:
                return False
            if self._next_purchase(view) is not None:
                return False
            return not self._current_store_sale_candidates(view)

    def _shelf_evidence_page(self, snapshot: Snapshot, store_type: int):
        """The shop's page as this town's last sight of it, until the stock can change."""
        record = self._in_store_attribute("_shelf_evidence").get("pages", {}).get(
            (self._effective_town_id(snapshot), store_type))
        if record is None or not self._shelf_evidence_valid(record, snapshot.turn):
            return None
        return self._shelf_page_after_trades(record)

    def _shelf_evidence_entry(self, snapshot: Snapshot, store_type: int,
                              category: str) -> dict | None:
        """The (town, store, category) ledger entry for a planned stop."""
        started = time.perf_counter()
        town = self._effective_town_id(snapshot)
        record = self._in_store_attribute("_shelf_evidence").get("pages", {}).get((town, store_type))
        if record is None or not self._shelf_evidence_valid(record, snapshot.turn):
            return None
        pack = (
            snapshot.player.gold,
            tuple(repr(item) for item in snapshot.inventory),
            tuple(repr(item) for item in snapshot.equipment),
            snapshot.player.food_type, self._planned_depth(),
            getattr(self, "_identification_need", None),
            getattr(self, "_fundraising_mode", None),
            getattr(self, "_home_knowledge_scan_epoch", None),
            getattr(self, "_home_knowledge_current", False),
            repr(getattr(self, "_equipment_transaction_owned_items", ())),
            repr(getattr(self, "_unsellable_items", ())),
            repr(getattr(self, "_deferred_device_items", ())),
            # A question asked as if the pack had room has its own answer.
            room_assumed(),
        )
        cache_key = (town, store_type, record["signature"], tuple(record["trades"]),
                     pack, category)
        cached = self._in_store_attribute("_shelf_evidence_cache").get(cache_key)
        if not isinstance(cached, tuple):
            # (A checkpoint of an older build cached the bare verdict.)
            page = self._shelf_page_after_trades(record)
            absent = self._shelf_dry_run_absent(snapshot, page)
            # Why the page gives no operation: the wanted ware stands on the shelf at a
            # price the purse does not reach, or it is not there (n1-a life-541: the
            # General Store's rations at $4 read as missing with $1 in hand).
            cause = None
            if absent and not room_assumed():
                # The skip is per ware, not per shop (coordinator 2026-12-03 (b)): a page whose
                # wanted ware only the pack refuses is no absence; the shop is visited and the
                # pack's own relief (town_pack_headroom) answers there.  n1-a life-546
                # 2026-12-03 17:14: the Temple's two Cure Critical Wounds and the Alchemist's
                # Treasure Detection read not-on-shelf with 19 of 23 slots used, and the plan
                # skipped both shops.
                with assuming_room():
                    if not self._shelf_dry_run_absent(snapshot, page):
                        absent, cause = False, SHELF_PACK_REFUSED
            if absent:
                rich = replace(snapshot, player=replace(
                    snapshot.player, gold=max(snapshot.player.gold, _UNBOUNDED_GOLD)))
                cause = (SHELF_UNAFFORDABLE if not self._shelf_dry_run_absent(rich, page)
                         else SHELF_NOT_ON_SHELF)
            cached = (absent, cause)
            self._in_store_attribute("_shelf_evidence_cache")[cache_key] = cached
        absent, cause = cached
        # Include cache hits and key construction, not only selector time.
        telemetry = getattr(self, "_in_store_telemetry", None)
        spent = (time.perf_counter() - started) * 1000
        if isinstance(telemetry, dict) and telemetry.get(
                "decision_sequence") == self._decision_sequence:
            spent += float(telemetry.get("dry_run_ms", 0.0))
        self._in_store_note("dry_run_ms", round(spent, 3))
        ledger = self._in_store_attribute("_shelf_evidence").setdefault("ledger", {})
        ledger[(town, store_type, category)] = (record["turn"], record["signature"], absent)
        return {
            "store": store_type,
            "category": category,
            "observed_turn": record["turn"],
            "window": record["window"],
            "restock": record["restock"],
            "absent": absent,
            "cause": cause,
        }

    def _shelf_evidence_skips_need(self, snapshot: Snapshot, store_type: int,
                                   category: str) -> bool:
        """Design 3.3.3: skip ``add(store, category)`` on valid absence evidence."""
        if store_type == STORE_HOME:
            return False
        entry = self._shelf_evidence_entry(snapshot, store_type, category)
        if entry is None or not entry["absent"]:
            # The shadow audits only a would-be skip that still stands.
            self._in_store_attribute("_plan_shadow_pending").pop(
                (self._effective_town_id(snapshot), store_type), None)
            return False
        if self._in_store_ops_active():
            skips = self._in_store_decision_list("shelf_evidence_skips")
            if entry not in skips:
                skips.append(entry)
            return True
        # Phase 0: record the would-be skip and audit the next visit.  A
        # planner run on the shop's own page belongs to the visit in progress.
        would = self._in_store_decision_list("plan_shadow_would_skip")
        if entry not in would:
            would.append(entry)
        if snapshot.store is None:
            self._in_store_attribute("_plan_shadow_pending").setdefault(
                (self._effective_town_id(snapshot), store_type),
                {"store": store_type, "category": category,
                 "would_skip_sequence": self._decision_sequence,
                 "observed_turn": entry["observed_turn"]},
            )
        return False

    def _shelf_stop_tried(self, snapshot: Snapshot, store_type: int, category: str) -> bool:
        """Whether this visit has tried ``store_type`` for ``category``.

        The stop was attempted, or a shelf observed within its restock window
        proves it fruitless and the need registry skips it
        (``_shelf_evidence_skips_need``, the same call ``add`` makes).  A
        reader that waits for a supplier's attempt reads this, so it never
        waits for a stop no owner will make (#47 D54, n1-a life-453).  A shop
        settled by its fruitless rounds (``_store_settled_for_visit``) is tried:
        no route walks into it again this visit.
        """
        return (store_type in self._town_store_attempted
                or self._store_settled_for_visit(store_type, snapshot)
                or bool(self._in_store_best_effort(
            "_shelf_evidence_skips_need", snapshot, store_type, category)))

    def _in_store_decision_list(self, name: str) -> list:
        telemetry = getattr(self, "_in_store_telemetry", None)
        if not isinstance(telemetry, dict) or telemetry.get(
                "decision_sequence") != self._decision_sequence:
            self._in_store_note(name, [])
            telemetry = self._in_store_telemetry
        return telemetry.setdefault(name, [])

    def in_store_decision_telemetry(self) -> dict | None:
        """CLI: this decision's IST/shelf-evidence record, if any."""
        telemetry = getattr(self, "_in_store_telemetry", None)
        if not isinstance(telemetry, dict) or telemetry.get(
                "decision_sequence") != self._decision_sequence:
            return None
        return telemetry
