"""The town end's mining cycle: unmet departure conditions are retried.

Owner 2026-11-02 「満たせなければ採掘を1サイクル行い再度トライ。条件未達の
出発は拒否する。」: a town visit that no owner can continue, with departure
conditions unmet, neither departs with them unmet nor stops.  It starts one
mining (fundraising) cycle through the existing fundraising owners and
retries the conditions when the run is back in town.  The mining departure
keeps its own gates (owner 2026-11-01 「採掘の要求品が優先」,
policy_fundraising._mining_departure_ready); only when the cycle itself cannot
leave does the town end stop by name (town_terminal.town_end_key).

The cycle is an ordinary one-run mining set opened in preparation mode (the
shape of the identify-staff and recall stockout runs).  Like those runs it
mines its floor out instead of returning on the gold target
(``_restock_time_pass_run``): the conditions it retries wait on shop restocks
as much as on gold.  The run's return to town ends the set; the next
unanswered board then retries the conditions, and starts the next cycle when
they are still unmet.  For conditions that are all non-mandatory
(departure_leaf_classes ``departs_when_spent``) the stay mines at most
TOWN_END_MINING_RUNS runs; then the town end departs without them and the next
visit retries them (owner 2026-11-30 「採掘をもう1回許す」).  Mandatory
conditions keep mining with no cap (the owner kept them as they were).

The record (the conditions unmet when the cycle started, how many cycles in
a row met the same conditions and the cycle's stage) is kept beside the
decision log, so a restart neither forgets an open cycle nor starts a second
one for the same attempt.  Like the other restart records (breeder_floor_
record, the town visit's purchases) the first board of a process restores it
only at the same or a later game turn.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import json
from pathlib import Path
from typing import Any

from hengbot.home_identification import rearmed_home_route_key
from hengbot.model import DUNGEON_YEEK_CAVE, STORE_HOME
from hengbot.policy_constants import WAIT_KEY

MINING_MODES = frozenset({"prepare", "mine", "scavenge"})
START_REASON = "town:end-mining-cycle"
ADOPT_REASON = "town:end-mining-adopt"
# Stages: prepared in town, on the run's floor, back in town (cycle done),
# or departed ordinarily because the retried conditions held in town.
STAGE_TOWN = "town"
STAGE_RUN = "run"
STAGE_RETURNED = "returned"
STAGE_DEPARTED = "departed"
OPEN_STAGES = frozenset({STAGE_TOWN, STAGE_RUN})
HOME_KIT_BOUND_RELEASE = ("home-mining-kit-bound-release",)
# The town end's 1F mining runs in one stay (from the visit's first cycle to the next ordinary
# departure) for non-mandatory conditions: the owner's 2026-11-02 cycle and one more run (owner
# 2026-11-30, question "when a non-mandatory provision (identify staff, spare food etc.) cannot be
# bought and 1F mining cannot be used, what to do?", answer 「採掘をもう1回許す」: one more 1F
# mining run in the same visit to raise funds; if still short, depart and retry next visit).
TOWN_END_MINING_RUNS = 2


@dataclass(frozen=True)
class TownEndMiningCycle:
    """One mining cycle the town end started for unmet departure conditions."""

    unmet: tuple[str, ...]
    cycles: int
    started_turn: int
    stage: str
    visit_epoch: int | None = None
    # The cycles of this stay: the runs since the last ordinary departure (TOWN_END_MINING_RUNS).
    chain: int = 1


def cycle(policy: Any) -> TownEndMiningCycle | None:
    return getattr(policy, "_town_end_mining_cycle", None)


def outstanding(policy: Any) -> bool:
    """Whether the town end's cycle still owns the open mining set."""
    record = cycle(policy)
    return (record is not None and record.stage in OPEN_STAGES
            and policy._fundraising_mode in MINING_MODES)


def mining_set_open(policy: Any) -> bool:
    """Whether any mining set (this cycle's or another owner's) is open."""
    return policy._fundraising_mode in MINING_MODES


def runs_spent(policy: Any) -> bool:
    """Whether this stay's town-end mining runs are used up (TOWN_END_MINING_RUNS): the last
    cycle came back from its run and was the stay's last."""
    record = cycle(policy)
    return (record is not None and record.stage == STAGE_RETURNED
            and record.chain >= TOWN_END_MINING_RUNS)


def closed_in_town(policy: Any) -> bool:
    """Whether this visit's cycle was closed before it left town.

    Another owner (the opening Q34's torch purchase, a conquest departure)
    closing the set in town means the cycle cannot leave on this visit; a new
    cycle would only be closed again.
    """
    record = cycle(policy)
    return (record is not None and record.stage == STAGE_TOWN
            and record.visit_epoch == policy._town_visit_epoch
            and not mining_set_open(policy))


CLOSED_UNFINISHABLE = ("town-end-mining-set-closed",)


def close_unfinishable(policy: Any, board: Any) -> None:
    """Close an open mining set the town end can no longer complete (coordinator 2026-12-03 (c)).

    An open set never ends the visit in a stop: the town end closes it, marks the visit so no
    mining set starts again in it (``closed_unfinishable``), and reads its verdict again.  The
    set's kit is no longer ``mining_planned`` once the set ends, so the visit's own deposit owners
    stow it Home like any spare gear.  n1-a life-546 2026-12-03 17:14: the 1F mining set the town
    end opened could neither buy its Treasure Detection nor leave, the open set kept the verdict
    off ``mine``, and the visit stopped town:blocked:survival:cure_critical_ready.
    """
    print(f"<town-end-mining-close> mode={policy._fundraising_mode}", flush=True)
    record = cycle(policy)
    policy._end_mining_set()
    if record is not None and record.stage in OPEN_STAGES:
        _set(policy, board, replace(record, stage=STAGE_DEPARTED))
    policy._town_visit_ledger.rearmed_work_signatures.add(CLOSED_UNFINISHABLE)


def closed_unfinishable(policy: Any) -> bool:
    """Whether this visit closed a mining set it could not complete (``close_unfinishable``)."""
    return CLOSED_UNFINISHABLE in policy._town_visit_ledger.rearmed_work_signatures


ADOPTED = "town-end-mining-adopted"
# The adoptions of one open set in a visit on the same pack, gear and purse (``adoption_spent``):
# the one re-arm of the stores the set's departure waits on.  A second town end with nothing
# changed means those stores could not move the set (reasons.BOUNDED_WAITS).
ADOPTIONS_PER_STATE = 1


def _adoption_signature(policy: Any, board: Any) -> tuple:
    return (ADOPTED, policy._town_workflow_progress_state(board))


def adoption_spent(policy: Any, board: Any) -> bool:
    """Whether this visit already adopted the open set on the same pack, gear and purse.

    The adoption re-arms the stores the set's own departure waits on; when the town end comes back
    with nothing changed, those servers could not move the set, and it cannot leave town."""
    return _adoption_signature(policy, board) in policy._town_visit_ledger.rearmed_work_signatures


def adopt_open_set(policy: Any, board: Any, unmet: tuple[str, ...]) -> str:
    """Take an open mining set (any owner's) as the town end's own 1F cycle for ``unmet``.

    Coordinator 2026-12-15 (owner 2026-11-30 「採掘をもう1回許す・足りなければ出発（止まらない）」):
    the town end never closes a set that can still leave town.  The leaves the set was opened for
    are the leaves the town end would mine for, and a closed set left only the stop: n1-a
    life-546 2026-12-03, n1-d life-010 2026-12-14, n1-c life-239 and n1-a life-548/549/550
    2026-12-15, each a new way of opening the set.  The set keeps its mode and its kit; the record
    is the cycle's (``start``: the run mines its floor out, its return ends the set and the leaves
    are retried) and the stores the set's departure waits on are asked again
    (``_town_store_attempted``, the errand plan), once per state of the pack, gear and purse
    (``adoption_spent``).
    """
    _record_cycle(policy, board, unmet)
    policy._town_visit_ledger.rearmed_work_signatures.add(_adoption_signature(policy, board))
    print(f"<town-end-mining-adopt> mode={policy._fundraising_mode} unmet={','.join(unmet)}",
          flush=True)
    policy._town_store_attempted.clear()
    policy._retire_town_errand_plan_for_rebuild()
    release_home_for_kit(policy, board)
    policy.last_reason = ADOPT_REASON
    policy._offer_execution(
        WAIT_KEY, producer="fundraising", work_id="fundraise:town-end-mining-adopt",
        next_step="fundraising.prepare-one-mining-run",
        expected_effect="town-end-conditions-retried")
    return WAIT_KEY


def home_kit_route_key(policy: Any, board: Any) -> str | None:
    """Route a tried Home for the kit an open mining set can still take there.

    Owner 2026-11-01 「採掘の要求品が優先」: the set's kit comes before the town
    end judges anything.  n1-b life-306 (2026-11-03 21:33, 22:11): a Home pass
    that took an identification candidate latched Home as tried with the
    digger and the detection on its shelf (and no room for them until the
    candidate was sold).  No owner answered, the open set made the verdict a
    stop, and the visit stopped under town:blocked:survival:cure_critical_ready.
    Each state of the visit re-arms Home once, so a take that still cannot be
    made ends in that named stop.
    """
    if (not mining_set_open(policy)
            or STORE_HOME not in policy._town_store_attempted
            or policy._fundraising_kit_secured(board)
            or not policy._has_withdrawable_digging_tool(board)
            or not policy._has_withdrawable_treasure_detection(board)):
        return None
    signature = ("home-mining-kit", policy._town_observable_effect_state(board))
    rearmed = policy._town_visit_ledger.rearmed_work_signatures
    if signature in rearmed:
        return None
    rearmed.add(signature)
    return rearmed_home_route_key(policy, board)


def release_home_for_kit(policy: Any, board: Any) -> None:
    """A set opened with its kit on Home's shelf is new work for Home.

    n1-a life-476 (2026-11-04 06:50, 07:23): the visit's earlier work had spent
    Home's pass bound when the no-safe-destination set opened.  Home held the
    detection scrolls, but its block hid the kit claim from every town owner,
    the destination gate became the blocked reason and the visit waited until
    owner-retired-burst.  The bound is released once a visit, so a take that
    still fails ends in the named stop.
    """
    if (policy._fundraising_kit_secured(board)
            or not policy._has_withdrawable_digging_tool(board)
            or not policy._has_withdrawable_treasure_detection(board)):
        return
    rearmed = policy._town_visit_ledger.rearmed_work_signatures
    if HOME_KIT_BOUND_RELEASE in rearmed:
        return
    rearmed.add(HOME_KIT_BOUND_RELEASE)
    policy._rearm_town_store_for_new_work(STORE_HOME, release_visit_bound=True)


def _record_cycle(policy: Any, board: Any, unmet: tuple[str, ...]) -> None:
    """Record a cycle of this stay for ``unmet`` in town (``start`` and ``adopt_open_set``)."""
    previous = cycle(policy)
    repeated = previous is not None and previous.unmet == unmet
    # A cycle back from its run is this stay's; one reopened in town has not run yet.
    chain = (previous.chain + 1 if previous is not None and previous.stage == STAGE_RETURNED
             else previous.chain if previous is not None and previous.stage == STAGE_TOWN
             else 1)
    _set(policy, board, TownEndMiningCycle(
        unmet=unmet, cycles=previous.cycles + 1 if repeated else 1,
        started_turn=board.turn, stage=STAGE_TOWN,
        visit_epoch=policy._town_visit_epoch, chain=chain))


def start(policy: Any, board: Any, unmet: tuple[str, ...]) -> str:
    """Open one mining cycle for ``unmet`` through the fundraising owners."""
    _record_cycle(policy, board, unmet)
    policy._open_one_mining_run()
    release_home_for_kit(policy, board)
    policy.last_reason = START_REASON
    policy._offer_execution(
        WAIT_KEY, producer="fundraising", work_id="fundraise:town-end-mining",
        next_step="fundraising.prepare-one-mining-run",
        expected_effect="town-end-conditions-retried")
    return WAIT_KEY


def finish_run(policy: Any, snapshot: Any) -> None:
    """The cycle's run is back in town: end its set so the conditions retry."""
    record = cycle(policy)
    if not outstanding(policy):
        return
    policy._end_mining_set()
    _set(policy, snapshot, replace(record, stage=STAGE_RETURNED))


def _on_run_floor(snapshot: Any) -> bool:
    floor = tuple(snapshot.floor_key)
    return not snapshot.in_town and floor[:2] == (DUNGEON_YEEK_CAVE, 1)


def _dive_floor(floor: Any) -> bool:
    """A dungeon floor outside the Yeek Cave: no mining set runs there (every run, mine or
    scavenge, is the Yeek Cave 1F; a deeper Yeek floor climbs back, policy_fundraising)."""
    return floor is not None and len(floor) >= 2 and floor[1] > 0 and floor[0] != DUNGEON_YEEK_CAVE


def carry(policy: Any, snapshot: Any, first_board: bool, previous_floor: Any = None) -> None:
    """Observation: restore on the process's first board, then record.

    Any open mining set (this cycle's or another owner's) is moot once the character is on a
    dive floor, or back in town from one: the visit left by the ordinary departure, so the set's
    cause (a missing ability, a stockout) no longer held when it left.  It ends there, as this
    cycle's own set always did.  n1-a life-546 2026-12-02 20:18: the no-safe-destination set opened
    in town (``_start_no_safe_destination_fundraising``), the equipment swap then met the depth
    abilities and the visit dove to 45F instead; the set stayed open through five dives, kept two
    diggers retained (spare_gear ``mining_planned``), let the second one take the pack's reserve
    slot at Home (``_queue_home_catalogue_shortages``) and at 20:39 the Word of Recall and Cure
    Critical Wounds purchases were refused for the pack and the weight
    (town:blocked:survival:recall_departure_ready).
    """
    if first_board:
        _restore(policy, snapshot)
    record = cycle(policy)
    if mining_set_open(policy) and (
            _dive_floor(tuple(snapshot.floor_key))
            or (snapshot.in_town and _dive_floor(previous_floor))):
        print(f"<mining-set-moot> mode={policy._fundraising_mode} "
              f"floor={tuple(snapshot.floor_key)} previous={previous_floor}", flush=True)
        policy._end_mining_set()
        if record is not None and record.stage in OPEN_STAGES:
            _set(policy, snapshot, replace(record, stage=STAGE_DEPARTED))
        return
    if (record is not None and record.stage == STAGE_RETURNED and snapshot.dungeon_level > 0
            and not _on_run_floor(snapshot)):
        # The stay ended in an ordinary departure: the next visit's cycles count from one.
        _set(policy, snapshot, replace(record, stage=STAGE_DEPARTED))
        return
    if record is None or record.stage != STAGE_TOWN or not outstanding(policy):
        return
    if _on_run_floor(snapshot):
        _set(policy, snapshot, replace(record, stage=STAGE_RUN))
    elif snapshot.dungeon_level > 0:
        # The retried conditions held in town and the visit departed by the
        # ordinary departure: the cycle is moot and its set ends.
        policy._end_mining_set()
        _set(policy, snapshot, replace(record, stage=STAGE_DEPARTED))


def _restore(policy: Any, snapshot: Any) -> None:
    path = getattr(policy, "_town_end_mining_path", None)
    if path is None or cycle(policy) is not None:
        return
    try:
        stored = json.loads(Path(path).read_text(encoding="utf-8"))
        turn = int(stored["turn"])
        record = TownEndMiningCycle(
            unmet=tuple(str(name) for name in stored["unmet"]),
            cycles=int(stored["cycles"]), started_turn=int(stored["started_turn"]),
            stage=str(stored["stage"]), visit_epoch=stored.get("visit_epoch"),
            chain=int(stored.get("chain", 1)))
    except (OSError, ValueError, KeyError, TypeError):
        return
    if snapshot.turn < turn:
        return
    policy._town_end_mining_cycle = record
    if record.stage not in OPEN_STAGES or mining_set_open(policy):
        return
    if record.stage == STAGE_TOWN and snapshot.in_town:
        # The cycle was opened in town and had not left: open it again.
        policy._open_one_mining_run()
    elif record.stage == STAGE_RUN and _on_run_floor(snapshot):
        # The restart came during the run: it continues as the mining run.
        policy._open_one_mining_run()
        policy._fundraising_mode = "mine"
    elif record.stage == STAGE_RUN and snapshot.in_town:
        # The run returned while no process watched: the cycle is done.
        _set(policy, snapshot, replace(record, stage=STAGE_RETURNED))


def _set(policy: Any, board: Any, record: TownEndMiningCycle) -> None:
    policy._town_end_mining_cycle = record
    path = getattr(policy, "_town_end_mining_path", None)
    if path is None:
        return
    stored = {**asdict(record), "unmet": list(record.unmet), "turn": board.turn}
    try:
        Path(path).write_text(json.dumps(stored) + "\n", encoding="utf-8")
    except OSError:
        pass
