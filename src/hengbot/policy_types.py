"""Pure policy state types shared across policy domains."""

from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Literal

from hengbot.model import Position, Snapshot
from hengbot.policy_constants import (
    TOWN_STOP_PASS_LIMIT,
    TOWN_TRAVEL_STALL_LIMIT,
    TOWN_TRAVEL_TURN_STALL_LIMIT,
)

# This decision-count bound is independent of Hengband's variable game-turn
# cost: a mistaken expectation may delay an owner, but cannot deadlock it.
OWNER_EXPECTATION_MAX_TURNS = 10


class ProcurementHomeGate(Enum):
    """Explicit result of checking Home before composing a purchase."""

    ALLOW_PURCHASE = "allow-purchase"
    HOME_FIRST = "home-first"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class DecisionContext:
    """Immutable latch captured once at the public decision boundary."""

    equipment_transaction_owned: bool
    identity: int = 0


@dataclass(frozen=True)
class TownMapRoute:
    """Pure result of selecting one route through the remembered town graph."""

    target: Position
    first_step: Position
    remaining_edges: int


@dataclass(frozen=True)
class TownTeleportRoute:
    """A teleport-building route, or its structural unavailability category."""

    route: TownMapRoute | None = None
    failure: str | None = None
    key: str | None = None


@dataclass(frozen=True)
class QuestTravelDeclaration:
    quest_id: int
    quest_status: object
    stage: str
    source_town_id: int
    destination_town_id: int
    floor: tuple[int, int, int] | None
    goal: Position | None
    first_step: Position | None
    bfs_rank: int | None
    composed_key: str
    decision_identity: object
    candidate_identity: object
    producer_branch: str = "q22-travel"
    qualifying_quest_ids: tuple[int, ...] = ()


class DecisionCandidate(str):
    """A string-compatible immutable decision carrying unforgeable provenance."""

    __slots__ = (
        "reason",
        "identity",
        "decision_identity",
        "route_declaration",
    )

    def __new__(
        cls,
        key: str,
        *,
        reason: str,
        decision_identity: object,
        route_declaration: QuestTravelDeclaration | None = None,
        identity: object | None = None,
    ) -> "DecisionCandidate":
        value = str.__new__(cls, key)
        candidate_identity = object() if identity is None else identity
        value.reason = reason
        value.identity = candidate_identity
        value.decision_identity = decision_identity
        value.route_declaration = route_declaration
        return value

    def __reduce__(self):
        return (
            _restore_decision_candidate,
            (
                str(self),
                self.reason,
                self.decision_identity,
                self.route_declaration,
                self.identity,
            ),
        )


def _restore_decision_candidate(
    key: str,
    reason: str,
    decision_identity: object,
    route_declaration: QuestTravelDeclaration | None,
    identity: object,
    claim_id: int | None = None,
) -> DecisionCandidate:
    """Rebuild a candidate.

    A candidate pickled between the S1 claim register and structure stage 2 B
    slice 4 also carries the retired declaration token ``claim_id``; it is
    accepted and dropped.
    """
    return DecisionCandidate(
        key,
        reason=reason,
        decision_identity=decision_identity,
        route_declaration=route_declaration,
        identity=identity,
    )


@dataclass
class TownTravelProgress:
    goal: Position
    best_distance: int
    stalls: int
    turn_stalls: int
    last_turn: int

    def __getitem__(self, index: int) -> Position | int:
        """Retain the read-only tuple-style probes used by policy tests."""
        return (
            self.goal,
            self.best_distance,
            self.stalls,
            self.turn_stalls,
            self.last_turn,
        )[index]

    def record(self, distance: int, turn: int) -> Literal["reissue", "fallback"]:
        """Record one repeated travel decision using the current turn domain."""
        if distance < self.best_distance:
            self.best_distance = distance
            self.stalls = 0
            self.turn_stalls = 0
            self.last_turn = turn
        elif turn != self.last_turn:
            self.turn_stalls += 1
            self.stalls = 0
            self.last_turn = turn
            if self.turn_stalls >= TOWN_TRAVEL_TURN_STALL_LIMIT:
                return "fallback"
        else:
            self.stalls += 1
            if self.stalls >= TOWN_TRAVEL_STALL_LIMIT:
                return "fallback"
        return "reissue"


class StoreVisitPhase(str, Enum):
    APPROACHING = "approaching"
    ENTERING = "entering"
    OPERATING = "operating"
    LEAVING = "leaving"
    CLOSED = "closed"


@dataclass
class StoreVisit:
    """The sole authority for one deliberate trip to one store."""

    owner: str
    purpose: str
    store_type: int
    phase: StoreVisitPhase = StoreVisitPhase.APPROACHING
    composed_key: str | None = None
    goal: Position | None = None
    opened_sequence: int = 0
    armed_sequence: int | None = None
    posted_sequence: int | None = None
    posted_turn: int | None = None
    operation_posted: bool = False
    operation_key: str | None = None
    operation_released: bool = False
    operation_effect_observed: bool = False
    outcome: str | None = None
    visit_origin: str | None = None
    claim_id: int | None = field(default=None, compare=False, repr=False)
    claim_owner: str | None = field(default=None, compare=False, repr=False)
    opened_producer_family: str | None = field(default=None, compare=False, repr=False)
    opened_for_family: str | None = field(default=None, compare=False, repr=False)
    requester_families: frozenset[str] = field(
        default_factory=frozenset, compare=False, repr=False
    )
    request_structure: str | None = field(default=None, compare=False, repr=False)
    operation_producer_family: str | None = field(default=None, compare=False, repr=False)
    exit_requester: str | None = field(default=None, compare=False, repr=False)
    claim_operation_identity: tuple | None = field(default=None, compare=False, repr=False)
    # The shelf ware a staged one-shot buy was composed for: (display
    # signature, price, stacked).  The entry page re-derives the letter from it
    # because entering a store can run its maintenance and reorder the shelf.
    operation_item_identity: tuple | None = field(default=None, compare=False, repr=False)

    def transition(self, phase: StoreVisitPhase, key: str | None = None) -> None:
        if self.phase == StoreVisitPhase.CLOSED:
            raise RuntimeError("closed store visit cannot transition")
        self.phase = phase
        if key is not None:
            self.composed_key = key

    def close(self, outcome: str) -> None:
        self.operation_posted = False
        self.operation_key = None
        self.operation_item_identity = None
        self.operation_released = False
        self.phase = StoreVisitPhase.CLOSED
        self.outcome = outcome


def in_flight_clause(visit: StoreVisit | None) -> str | None:
    """Name the first clause that makes a store visit in flight (None if none)."""
    if visit is None:
        return None
    if visit.operation_posted and not visit.operation_released:
        return "operation-posted-not-released"
    if visit.operation_released and not visit.operation_effect_observed:
        return "operation-released-effect-not-observed"
    if visit.phase == StoreVisitPhase.ENTERING and visit.posted_sequence is not None:
        return "entering-with-posted-sequence"
    if (
        visit.phase == StoreVisitPhase.LEAVING
        and (visit.posted_sequence is not None or visit.posted_turn is not None)
    ):
        return "leaving-with-posted-sequence"
    return None


@dataclass(frozen=True)
class EmissionState:
    """Observable state whose recurrence proves an emitted cycle made no progress."""

    floor: tuple[int, int, int] | None
    position: Position
    store_type: int | None
    inventory: tuple[tuple[object, ...], ...]
    equipment: tuple[tuple[object, ...], ...]
    # A restore potion bought and drunk leaves the pack as it was and the stat restored
    # (n1-b life-411 2026-11-21 04:56: the Black Market's Restore Intelligence, then its
    # door again, refused as a cycle).
    drained_stats: tuple[str, ...] = ()


@dataclass(frozen=True)
class OwnerProgressCore:
    """Durable progress facts an issued owner is allowed to wait for."""

    floor: tuple[int, int, int] | None
    position: Position
    store_type: int | None
    turn: int
    decision_sequence: int
    hp: int
    recalling: bool
    gold: int
    experience: int
    inventory: tuple[tuple[object, ...], ...]
    equipment: tuple[tuple[object, ...], ...]


@dataclass(frozen=True)
class OwnerExpectation:
    progress_core: OwnerProgressCore
    expected_changes: frozenset[str]


EXPECTATION_POP_SATISFIED = "satisfied"
EXPECTATION_POP_EXPIRED = "expired"
EXPECTATION_POP_FLOOR = "floor"
EXPECTATION_POP_RELEASED = "released"


class OwnerExpectationRegistry:
    """Yield result-waiting owners until their issuing progress core changes.

    S2a.1 (design rev 9 item 3): every pop also records *why* -- the expected
    change arrived (``satisfied``), ``OWNER_EXPECTATION_MAX_TURNS`` decisions
    passed (``expired``), the floor changed (``floor``) or the owner released
    it (``released``).  The record is read only by the claim register's
    declaration point, which completes an ``Observe`` claim on ``satisfied``
    alone; no selection reads it.  A registry pickled before S2a.1 has no
    ``_pops``; ``_record_pop`` and ``drain_pops`` create it on first use.
    """

    def __init__(self) -> None:
        self._pending: dict[str, OwnerExpectation] = {}
        self._pops: list[tuple[str, str]] = []

    def _record_pop(self, owner: str, why: str) -> None:
        self.__dict__.setdefault("_pops", []).append((owner, why))

    def drain_pops(self) -> list[tuple[str, str]]:
        """The ``(owner, why)`` pops since the last drain, oldest first."""
        pops = self.__dict__.setdefault("_pops", [])
        drained = list(pops)
        pops.clear()
        return drained

    def post(
        self,
        owner: str,
        progress_core: OwnerProgressCore,
        *expected_changes: str,
    ) -> None:
        if not expected_changes:
            raise ValueError("an owner expectation must name an observable change")
        valid_changes = frozenset(OwnerProgressCore.__dataclass_fields__)
        unknown = frozenset(expected_changes) - valid_changes
        if unknown:
            raise ValueError(
                "unknown owner expectation progress field(s): "
                + ", ".join(sorted(unknown))
            )
        self._pending[owner] = OwnerExpectation(
            progress_core, frozenset(expected_changes)
        )

    @staticmethod
    def _verdict_of(
        pending: OwnerExpectation, progress_core: OwnerProgressCore
    ) -> str | None:
        """The satisfaction test: why this expectation is over, or ``None``."""
        if pending.progress_core.floor != progress_core.floor:
            return EXPECTATION_POP_FLOOR
        if (
            progress_core.decision_sequence - pending.progress_core.decision_sequence
            >= OWNER_EXPECTATION_MAX_TURNS
        ):
            return EXPECTATION_POP_EXPIRED
        if any(
            getattr(pending.progress_core, component)
            != getattr(progress_core, component)
            for component in pending.expected_changes
        ):
            return EXPECTATION_POP_SATISFIED
        return None

    def may_select(self, owner: str, progress_core: OwnerProgressCore) -> bool:
        pending = self._pending.get(owner)
        if pending is None:
            return True
        verdict = self._verdict_of(pending, progress_core)
        if verdict is None:
            return False
        self._pending.pop(owner, None)
        self._record_pop(owner, verdict)
        return True

    def verdict(self, owner: str, progress_core: OwnerProgressCore) -> str | None:
        """Rev 9.2 (O): the same test, read-only -- nothing is popped.

        The claim register's declaration point asks it for an ``Observe``
        claim's own expectation, which may be posted under a name no producer
        queries again (so ``may_select`` never pops it).
        """
        pending = self._pending.get(owner)
        return None if pending is None else self._verdict_of(pending, progress_core)

    def yield_owner(self, owner: str) -> None:
        """Keep an already-posted owner yielded after sender refusal."""
        # The pending expectation already contains the issuing observation.
        # This named operation makes refusal migration explicit without a
        # second owner-specific latch.
        if owner not in self._pending:
            return

    def is_pending(self, owner: str) -> bool:
        return owner in self._pending

    def pending(self, owner: str) -> OwnerExpectation | None:
        """The posted expectation of one owner, for readers.

        The claim register's ``Observe`` goal copies the expectation a producer
        already posted rather than inventing one; this is the read-only way in.
        """
        return self._pending.get(owner)

    def release(self, owner: str) -> None:
        if self._pending.pop(owner, None) is not None:
            self._record_pop(owner, EXPECTATION_POP_RELEASED)

    def withdraw_unposted(self, decision_sequence: int) -> None:
        """Release the expectations posted by a decision whose key was replaced.

        A later rung (bookkeeping's save or dump) may replace the producer's
        key after the producer posted what it waits for; that key never
        reaches the game, so the board cannot change for it and the owner
        would yield on an unchanged board (n1-c life-104 2026-11-02 13:49:
        fixedquest:request:approach under periodic:game-save, then
        quest:blocked:opening-route).
        """
        for owner, pending in tuple(self._pending.items()):
            if pending.progress_core.decision_sequence == decision_sequence:
                self.release(owner)

@dataclass(frozen=True)
class TownNeed:
    store_type: int
    category: str
    ordering_class: str


@dataclass(frozen=True)
class NeedSpec:
    category: str
    store_type: int | Callable[[Snapshot], int]
    ordering_class: str
    produces: Callable[[Snapshot], bool]
    satisfied: Callable[[Snapshot], bool]
    departure_blocking: bool
    budget: int = TOWN_STOP_PASS_LIMIT

    def resolve_store_type(self, snapshot: Snapshot) -> int:
        return self.store_type(snapshot) if callable(self.store_type) else self.store_type


@dataclass
class TownVisitLedger:
    store_visits: Counter[int] = field(default_factory=Counter)
    need_attempts: dict[str, int] = field(default_factory=dict)
    approach_fails: Counter[int] = field(default_factory=Counter)
    unsatisfied_passes: Counter[int] = field(default_factory=Counter)
    # Of ``unsatisfied_passes``, the Home passes charged while the equipment
    # allowance (CALIBRATION_HOME_VISIT_LIMIT) applied: they are that work's
    # and are not counted against the ordinary TOWN_STOP_PASS_LIMIT of the
    # Home work after it (n1-a life-531 2026-11-19 14:17).
    allowance_passes: Counter[int] = field(default_factory=Counter)
    blocked_stores: set[int] = field(default_factory=set)
    blocked_store_limits: dict[int, int] = field(default_factory=dict)
    blocked_store_work_signatures: dict[int, tuple[object, ...] | None] = field(
        default_factory=dict
    )
    rearmed_work_signatures: set[tuple[object, ...]] = field(default_factory=set)
    passes_since_progress: int = 0
    drift_warnings: list[str] = field(default_factory=list)
    satisfied_needs: set[tuple[int, str]] = field(default_factory=set)
    shelf_observations: dict[
        tuple[int, str], tuple[tuple[int, int], ...]
    ] = field(default_factory=dict)
    pending_store_transaction: tuple[int, int] | None = None
    pending_store_context_waits: int = 0
    nonhome_attempted_without_effect: dict[int, tuple[object, ...]] = field(
        default_factory=dict
    )
    pending_nonhome_effect_observation: set[int] = field(default_factory=set)
    # The observe-and-leave rounds of a shop at one gold and pack ((gold, pack), count), and the
    # shops settled by them for the visit (store -> (gold, turn, free pack slots) at the settlement,
    # (gold, turn) in a checkpoint before 2026-12-29): every route that walks into a shop reads the
    # settlement (policy_shop ``_store_settled_for_visit``); it holds until the purse or the free
    # slots grow or the shelf can have turned over, not on a message.
    observed_without_operation: dict[int, tuple[object, int]] = field(default_factory=dict)
    observed_settled: dict[int, tuple[int, ...]] = field(default_factory=dict)
    # The shops a page left without an operation settled for one purpose ((store, purpose) ->
    # ((gold, pack), turn, reason)), and the wares settled for one purpose at every shop
    # ((purpose, sale identity) -> reason): store_settlement, the one writer and reader.
    settled_purposes: dict[tuple[int, str], tuple[tuple, int, str]] = field(default_factory=dict)
    settled_items: dict[tuple[str, tuple], str] = field(default_factory=dict)
    # Whether the previous board was an open Home page: the next Home page after another board is
    # an entry, counted in ``observed_without_operation`` at its (gold, pack, Home listing)
    # (policy_shop ``_note_home_entry``).
    home_page_open: bool = False
    # Rejected purchase candidates share the confirmed-sale floor epoch.
    purchase_churn_exclusions: set[tuple[int, tuple[str, int, int]]] = field(
        default_factory=set
    )
    purchase_churn_class_exclusions: set[tuple[int, int, int]] = field(
        default_factory=set
    )
    # Terminal admission (town_terminal.may_take_board): yields per refused
    # terminal, the terminals closed this visit, and the server evidence.
    terminal_yields: Counter[tuple] = field(default_factory=Counter)
    closed_terminals: dict[tuple, str] = field(default_factory=dict)
    terminal_route_edges: dict[tuple, int] = field(default_factory=dict)
    terminal_server_vectors: dict[tuple, object] = field(default_factory=dict)

    def __setstate__(self, state: dict) -> None:
        """Migrate ledgers captured before ``allowance_passes`` existed."""
        self.__dict__.update(state)
        self.__dict__.setdefault("allowance_passes", Counter())
        self.__dict__.setdefault("observed_without_operation", {})
        self.__dict__.setdefault("observed_settled", {})
        self.__dict__.setdefault("settled_purposes", {})
        self.__dict__.setdefault("settled_items", {})
        self.__dict__.setdefault("home_page_open", False)


@dataclass
class CrossTownShoppingExpedition:
    trigger_town_id: int
    blocking_categories: tuple[str, ...]
    shortage_costs: dict[str, int]
    reserve: int
    required_gold: int
    candidate_order: tuple[int, ...]
    tried_towns: list[int] = field(default_factory=list)
    target_town_id: int | None = None


@dataclass
class MorivantFullIdentifyExpedition:
    origin_town_id: int
    target_signatures: tuple[tuple[str, int, int], ...]
    home_target_signatures: tuple[tuple[str, int, int], ...] = ()
    temporary_deposits: list[tuple[tuple[str, int, int], int]] = field(
        default_factory=list
    )
    phase: str = "travel"
    home_inflight: tuple[str, tuple[str, int, int], int, int] | None = None
    home_failures: Counter[tuple[str, tuple[str, int, int]]] = field(
        default_factory=Counter
    )
    seen_home_pages: set[tuple[tuple[str, int, int], ...]] = field(
        default_factory=set
    )
    returning: bool = False


@dataclass
class EscapeState:
    """Single owner and decision ledger for escape-family policy."""

    floor: tuple[int, int, int] | None = None
    owner: str | None = None
    rung: str | None = None
    stable_decisions: int = 0
    budgets: Counter[str] = field(default_factory=Counter)
    decision_token: int | None = None
    ledger: dict[str, object] = field(default_factory=dict)

    def begin_decision(self, snapshot: Snapshot, decision_token: int) -> None:
        floor_key = getattr(snapshot, "floor_key", None)
        if floor_key is not None and self.floor != floor_key:
            self.floor = floor_key
            self.owner = None
            self.rung = None
            self.stable_decisions = 0
            self.budgets.clear()
        if decision_token != self.decision_token:
            self.decision_token = decision_token
            self.ledger.clear()

    def read_once(
        self, snapshot: Snapshot, key: str, producer: Callable[[], object]
    ) -> object:
        if key not in self.ledger:
            self.ledger[key] = producer()
        return self.ledger[key]

    def enter(self, owner: str, rung: str) -> None:
        self.owner = owner
        self.rung = rung
        self.stable_decisions = 0

    def release(self) -> None:
        self.owner = None
        self.rung = None
        self.stable_decisions = 0


@dataclass
class ChokeEngagementPlan:
    """Persistent owner for one validated melee-swarm engagement."""

    floor: tuple[int, int, int]
    phase: str
    destination: Position
    covered_retreat_direction: tuple[int, int]
    trigger_last_seen: dict[int, Position]
    start_exp: int
    start_gold: int
    start_breeder_count: int
    last_player_hp: int
    closest_destination_distance: int = 0
    decisions_consumed: int = 1
    last_movement: tuple[Position, Position] | None = None
    sight_loss_decisions: int = 0
    no_progress_decisions: int = 0
    release_cause: str | None = None
    # melee-threat-p95-adjacency / user 2026-09-22 「構えない場合（開けた場所）
    # の予測で判定（推奨）」: the cell where the plan was decided.  The
    # choke's own 10%/50% checks cap melee adjacency at THIS cell, never at
    # the choke itself.  None (a plan restored from before this field) means
    # unknown -> K = 8.
    origin: Position | None = None


@dataclass(frozen=True)
class CrossDecisionLatch:
    """Declared owner and per-decision release evaluator for a policy latch."""

    owner: str
    release_evaluator: str
    permanent_values: tuple[str, ...] = ()
    retained_values: tuple[str, ...] = ()
    retained_prefixes: tuple[str, ...] = ()
    release_sites: tuple[str, ...] = ()


@dataclass(frozen=True)
class SupplyStatus:
    kind: str
    count: int
    required_return: int
    required_departure: int
    obtainable: bool
    stores: tuple[int, ...]


@dataclass
class TownErrandPlan:
    stops: list[int]
    need_categories: dict[int, tuple[str, ...]] = field(default_factory=dict)
    index: int = 0
    inserted_this_visit: list[int] | None = None
    skipped_latched: list[int] | None = None
    completed_this_visit: list[int] | None = None
    blocked_this_visit: list[int] | None = None
    current_stop_passes: int = 0
    requester_families: dict[int, frozenset[str]] = field(default_factory=dict)

    def __setstate__(self, state: dict) -> None:
        """Migrate plans captured before requester attribution existed."""
        self.__dict__.update(state)
        self.__dict__.setdefault("requester_families", {})

    def __post_init__(self) -> None:
        if self.inserted_this_visit is None:
            self.inserted_this_visit = []
        if self.skipped_latched is None:
            self.skipped_latched = []
        if self.completed_this_visit is None:
            self.completed_this_visit = []
        if self.blocked_this_visit is None:
            self.blocked_this_visit = []
