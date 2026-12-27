"""Steps back and forth between two cells: the move stays with the higher-priority reason.

Owner 2026-11-13 (「同型のループが多いが再発防止できないのか？」 -> 「1と2だけ」), part 2.  The left-cell
registry (left_cells, part 1) holds the cells the retreating owners record.  A pair of owners
neither of which retreats (seek-loot / explore, esp-threat:hunt-weak / explore, anaguma:walk /
seek-loot, quest25:walk / quest-patrol:walk, ...) still walked p->q, q->p, p->q, q->p until the
loop detector (cli ``_is_looping``) stopped the bot, and so did a retreating owner whose record
was not made.  One owner alone does it too: n1-b life-389 (2026-11-13 14:06, in town)
town:kill-mob-approach stepped '2' (23,59)->(24,59) and '8' back 180 times, its target flipping
as a third monster came into view (coordinator 2026-11-13: the guard is the safety net for a
same-reason alternation as well; the root is fixed in ``_town_kill_mob_key`` separately).  This
guard sees the alternation before the detector does.

Rule.  Every board (``observe``, before the ladder) reads the previous board's move: the cell
the player stood on, the cell it stands on now (the one step the previous decision's walk key
sent it, from that cell toward this one) and the previous decision's owner (its reason) and ladder rung.  When the last
``k * ROUND_TRIPS`` moves on the floor (the town included, a store not) are one round of ``k``
moves repeated, the round a closed walk back to its first cell over at most
``CYCLE_MAX_CELLS`` cells -- A p->q, B q->p twice for two cells (k = 2), wander 1->2, wander
2->3, retreat 3->2, wander 2->1 twice for three (n1-b life-401, k = 4), at most
``CYCLE_MAX_MOVES`` moves (n1-a life-550, 2026-12-27: 8 moves over 5 cells) -- keyed by the round's
owners in order (A, B, ...), the same reason more than once included (the shortest round is
read first, so a two-cell alternation is read as before):

- the winner is the move whose owner's rung ranks highest in the ladder (town_hold's rank: the
  ladder asks it first, so its reason is the higher-priority one; the first of equals); with a
  rank missing in the round (a rung the census does not know) it is the round's first move, A;
- the loser is the move that steps into the cell the winner left (the move before the winner's
  in the round; for two cells the other one);
- a survival reason (reasons.survival: the counted escapes and the walking retreats) is never
  the loser: such a round is left to the survival rungs, which always win;
- the cell the winner left is recorded in the registry for ``GUARD_BOARDS`` decisions, owner
  ``pingpong:<A>/<B>/...`` (left_cells ``leave`` with ``boards``, its only-way-out rule included),
  so the loser's walk refuses the step back for that window while the winner keeps its move;
- the event ``pingpong:<A>/<B>`` is this board's ``report`` (the decision log's ``pingpong``);
- inside the window the driver's loop detector does not stop the bot (``holds_loop_stop``).

The guard does not hide a stuck state.  The same pair alternating again on the same floor,
inside or after its window, is escalated (``pingpong-escalate:<A>/<B>``): its window ends, so
the driver's loop detector is free again, and the navigation is marked exhausted, so the
existing livelock leave (policy_navigation ``_navigation_livelock_key``: recall, up stairs,
teleport, else the visible ``livelock:exhausted`` stop) answers, on this board already unless
the ladder decided a survival reason (``after_ladder``).  No new leave.

**In town the guard's answer binds the town walk** (n1-a life-550, 2026-12-16 20:27-20:36: the
inn leg town:cross-town-bm-tour:travel-1 stepped (22,92) <-> (23,91) for 1500 decisions; the
guard saw it from the fourth step and escalated every fourth, and nothing changed: that leave
answers nothing in town, the driver's cell window does not count town boards
(cli ``_cell_loop_guard_applies``), and the town map route never read the left cell).  Every
town walk to a store, building, entrance or inn steps along the town map route (policy_town
``_town_map_goal_route``); that route asks ``town_route`` here:

- the route: the guard's own left cells (``left_cells.refused_by``) are kept off while a way
  avoids them (else the route is searched without them, and the alternation is read again);
- the goal: an escalation in town gives the walk's goal up for this town visit (the target the
  alternating moves were routed to, ``note_route``; event ``pingpong-give-up:<A>/<B>``): the
  route to it answers None, so its errand takes the answer it takes when no way leads there
  (the Black Market tour's leg closes ``travel-refused-<town>``) and the visit goes on;
- a walk the departure needs (``_departure_walk``: a departure claim's reason, the dungeon
  entrance, a store a departure shortage is bought at) is not given up: its escalation records
  the left cell again for another window (``pingpong-escalate``).  The driver's town-residence
  stop stays the last resort.

A normal tour, a queue at a shop door and the Black Market wait are no round (a wait is no
move, and a tour does not repeat its moves); a walk round a townsperson repeats its moves only
while the townsperson does, and its first answer is only a route that keeps off one cell.

GUARD_BOARDS is the loop detector's own window (loop_detection.LOOP_WINDOW, 40 decisions): the
time the driver already allows a confined walk before calling it stuck.  The guard holds the
step back that long and no longer; a pair that would alternate after it is the stuck state the
detector was for.  ROUND_TRIPS is the brief's "twice" (A p->q, B q->p, twice): one round trip is
an ordinary hand-over between owners.  CYCLE_MAX_CELLS is the loop detector's own bound
(loop_detection.LOOP_MAX_DISTINCT, 6 cells: owner 2026-11-15 「6マスまで広げる」, the
maintainability review's Q1, on 「往復の守りは2マスだけ。3マス以上の巡回で通り抜ける」).  No other
number.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from hengbot import left_cells, reasons
from hengbot.loop_detection import LOOP_MAX_DISTINCT, LOOP_WINDOW
from hengbot.model import Position
from hengbot.policy_constants import DIRECTION_KEYS

MEMORY = "_pingpong_guard"
EVENT = "pingpong"
ESCALATE_EVENT = "pingpong-escalate"
GIVE_UP_EVENT = "pingpong-give-up"
GUARD_BOARDS = LOOP_WINDOW
ROUND_TRIPS = 2
CYCLE_MAX_CELLS = LOOP_MAX_DISTINCT
# A closed walk over n cells takes at most 2(n - 1) moves (out along a line of cells and back).
CYCLE_MAX_MOVES = 2 * (CYCLE_MAX_CELLS - 1)
WALK_OFFSETS = {key: offset for offset, key in DIRECTION_KEYS.items()}


@dataclass(frozen=True)
class Move:
    origin: Position
    step: Position
    owner: str
    rank: int | None   # the owner's ladder rank (lower: asked first), None unknown
    goal: Position | None = None  # the town map route's target the step walked to (town)


@dataclass
class Guard:
    floor_key: tuple | None = None
    last: Position | None = None               # where the previous board stood
    moves: deque = field(default_factory=lambda: deque(maxlen=CYCLE_MAX_MOVES * ROUND_TRIPS))
    windows: dict = field(default_factory=dict)  # (A, B, ...) -> last decision of the round's window
    escalated: str | None = None               # this board's escalation event
    report: str | None = None                  # this board's event (decision log)
    # The previous decision's emitted key and the cell it was decided on (``note_emitted``):
    # the walk the board after reads, the post-ladder rewrites' included.
    emitted: tuple | None = None
    # This decision's town map routes, first step -> target (``note_route``).
    routed: dict = field(default_factory=dict)
    # The town goals given up on this visit: (town id, target) (``town_route``).
    given_up: set = field(default_factory=set)
    # The cells of the round escalated here while the player stands on them (``circled``).
    circled: frozenset = frozenset()


def _guard(policy, snapshot) -> Guard:
    guard = getattr(policy, MEMORY, None)  # restored checkpoints predate it
    if guard is None or guard.floor_key != snapshot.floor_key:
        guard = Guard(floor_key=snapshot.floor_key)
        setattr(policy, MEMORY, guard)
    return guard


def _previous_rank(policy) -> int | None:
    """The ladder rank of the previous decision's rung (town_hold), None when unknown."""
    from hengbot.town_hold import decision_rung, rung_named

    rung = rung_named(decision_rung(policy))
    return rung.rank if rung is not None and rung.rank >= 0 else None


def _round(moves) -> tuple | None:
    """The round of ``k`` moves (2 <= k <= CYCLE_MAX_MOVES, the shortest first) that the last
    ``k * ROUND_TRIPS`` moves repeat, a closed walk back to its first cell (A may be B)."""
    for k in range(2, CYCLE_MAX_MOVES + 1):
        if len(moves) < k * ROUND_TRIPS:
            return None
        tail = list(moves)[-k * ROUND_TRIPS:]
        model = tail[:k]
        if model[-1].step != model[0].origin:
            continue
        if len({move.origin for move in model}) > CYCLE_MAX_CELLS:
            continue
        if all((move.owner, move.origin, move.step)
               == (model[index % k].owner, model[index % k].origin, model[index % k].step)
               for index, move in enumerate(tail)):
            return tuple(model)
    return None


def _winner(round_: tuple) -> tuple[Move, Move]:
    """(winner, loser): the highest-ranked rung (the first of equals), else the first move; the
    loser is the move into the cell the winner left."""
    winner = 0
    if all(move.rank is not None for move in round_):
        for index, move in enumerate(round_):
            if move.rank < round_[winner].rank:
                winner = index
    return round_[winner], round_[winner - 1]


def observe(policy, snapshot) -> None:
    """Every board, before the ladder: read the previous board's move; on ROUND_TRIPS round
    trips, record the winner's left cell (or escalate a pair seen before)."""
    guard = _guard(policy, snapshot)
    guard.report = guard.escalated = None
    if snapshot.player.position not in getattr(guard, "circled", ()):  # restored checkpoints predate it
        guard.circled = frozenset()
    guard.routed = {}
    if snapshot.store is not None:
        guard.last = None
        guard.moves.clear()
        return
    here = snapshot.player.position
    previous, guard.last = guard.last, here
    if previous is None or previous == here:
        return  # no move: a wait, a cast, a bookkeeping key (the alternation goes on)
    owner = getattr(policy, "_decision_entry_reason", None) or ""
    # The previous decision's own walk: its emitted key from that cell, toward this one.  The
    # emitted key, not the ladder's (policy ``_break_livelock``'s ``_last_move_key``): a rewrite
    # after the ladder walks too.  n1-c life-217 (2026-11-18, Orc cave 20F): the ladder's WAIT
    # (status-threat:wait) became the damaged wait's least-visited step (policy_combat
    # ``_forbid_wait_while_damaged``), '2' and '8' in turn, and every one read as no walk here,
    # so the alternation was never seen until the loop detector stopped the bot.
    emitted = getattr(guard, "emitted", None)  # restored checkpoints predate it
    guard.emitted = None
    walked = (emitted is not None and emitted[0] == previous
              and WALK_OFFSETS.get(emitted[1]) == (here.y - previous.y, here.x - previous.x))
    if not owner or not walked:
        guard.moves.clear()  # a relocation, a move no owner named, or not the owner's walk
        return
    goal = emitted[2] if len(emitted) > 2 else None
    guard.moves.append(Move(previous, here, owner, _previous_rank(policy), goal))
    round_ = _round(guard.moves)
    if round_ is None:
        return
    winner, loser = _winner(round_)
    if reasons.survival(loser.owner):
        return  # the survival rungs always win; nothing is refused to them
    guard.moves.clear()
    names = tuple(move.owner for move in round_)
    label = "/".join(names)
    if names in guard.windows:
        guard.windows[names] = -1  # the window ends: the driver's loop detector is free again
        if snapshot.in_town:
            _town_escalation(policy, snapshot, guard, round_, winner, names)
            return
        guard.circled = frozenset(move.origin for move in round_)
        guard.report = guard.escalated = f"{ESCALATE_EVENT}:{label}"
        policy._nav_exhausted = True
        return
    _refuse_step_back(policy, snapshot, guard, winner, names)
    guard.report = f"{EVENT}:{label}"


def _refuse_step_back(policy, snapshot, guard: Guard, winner: Move, names: tuple) -> None:
    """Record the cell the winner left for the window (the loser's walk keeps off it)."""
    left_cells.leave(policy, snapshot, (winner.origin,), owner=f"{EVENT}:{'/'.join(names)}",
                     boards=GUARD_BOARDS, step=winner.step)
    guard.windows[names] = left_cells.decision_of(policy) + GUARD_BOARDS


def _town_escalation(policy, snapshot, guard: Guard, round_: tuple, winner: Move,
                     names: tuple) -> None:
    """The same round again in town, its route refusal past: give the walk's goal up for this
    visit, unless the departure needs that walk (then refuse the step back again)."""
    label = "/".join(names)
    goals = frozenset(move.goal for move in round_ if move.goal is not None)
    if goals and not _departure_walk(policy, snapshot, round_, goals):
        town = policy._effective_town_id(snapshot)
        if getattr(guard, "given_up", None) is None:  # restored checkpoints predate it
            guard.given_up = set()
        guard.given_up.update((town, goal) for goal in goals)
        guard.report = f"{GIVE_UP_EVENT}:{label}"
        return
    _refuse_step_back(policy, snapshot, guard, winner, names)
    guard.report = f"{ESCALATE_EVENT}:{label}"


def _departure_walk(policy, snapshot, round_: tuple, goals: frozenset) -> bool:
    """Whether the departure needs the alternating walk: a departure claim's reason, or a goal
    that is the dungeon entrance or the door of a store a departure shortage is bought at (the
    supplier answer ``_actionable_departure_supplier`` and the supply ledger's obtainable
    shortages, the stores ``_break_town_cycle`` also keeps)."""
    from hengbot.town_hold import claim_family_of

    if any(claim_family_of(policy, move.owner) == "departure" for move in round_):
        return True
    town_map = policy._town_map if policy._town_map_active(snapshot) else None
    if town_map is None:
        return False
    stores = set()
    supplier = policy._actionable_departure_supplier(snapshot)
    if supplier is not None:
        stores.add(supplier)
    ledger = policy._supply_ledger(snapshot, policy._planned_depth())
    for status in policy._ledger_departure_shortages(ledger):
        if status.obtainable:
            stores.update(status.stores)
    needed = {town_map.store_position(store) for store in stores} | {town_map.entrance}
    return bool(goals & needed)


def town_route(policy, snapshot, target: Position) -> tuple[frozenset, bool]:
    """The town map route's question (module docstring): (the cells it keeps off while a way
    avoids them, whether ``target`` is given up on this visit)."""
    guard = getattr(policy, MEMORY, None)
    if guard is None or guard.floor_key != snapshot.floor_key or not snapshot.in_town:
        return frozenset(), False
    if (policy._effective_town_id(snapshot), target) in getattr(guard, "given_up", ()):
        return frozenset(), True
    return left_cells.refused_by(policy, snapshot, f"{EVENT}:"), False


def note_route(policy, snapshot, route) -> None:
    """A town map route of this decision: its first step and target (the goal of the step)."""
    if route is None or not snapshot.in_town:
        return
    guard = _guard(policy, snapshot)
    if getattr(guard, "routed", None) is None:  # restored checkpoints predate it
        guard.routed = {}
    guard.routed[route.first_step] = route.target


def note_emitted(policy, snapshot, key) -> None:
    """The decision's final key (policy ``choose_key``'s last seam), its cell and the town map
    route's target that key steps toward (``note_route``), for the next board's ``observe``."""
    guard = _guard(policy, snapshot)
    here = snapshot.player.position
    offset = WALK_OFFSETS.get(key)
    goal = None
    if offset is not None:
        goal = (getattr(guard, "routed", None) or {}).get(
            Position(here.y + offset[0], here.x + offset[1]))
    guard.emitted = (here, key, goal)


def after_ladder(policy, snapshot, key):
    """On an escalation board, the existing livelock leave answers in place of a key that is
    not a survival rung's (the survival rungs always win)."""
    guard = getattr(policy, MEMORY, None)
    if (guard is None or guard.escalated is None or guard.floor_key != snapshot.floor_key
            or reasons.survival(policy.last_reason)):
        return key
    leave = policy._navigation_livelock_key(snapshot)
    return key if leave is None else leave


def holds_loop_stop(policy, snapshot) -> bool:
    """Whether a pair's window holds on this floor: the loop detector does not stop the bot."""
    guard = getattr(policy, MEMORY, None)
    if guard is None or guard.floor_key != snapshot.floor_key:
        return False
    decision = left_cells.decision_of(policy)
    return any(decision <= end for end in guard.windows.values())


def report(policy) -> str | None:
    """This board's event for the decision log (``pingpong`` / ``pingpong-escalate``)."""
    guard = getattr(policy, MEMORY, None)
    return None if guard is None else guard.report


def circled(policy, snapshot) -> bool:
    """The player stands in a round this guard escalated (the same round twice on this floor visit),
    and has neither left its cells nor destroyed the ground since (a *Destruction* forgets the
    guard, monster_memory ``DESTRUCTION_FORGETS``): no walk leads out of here, whatever the map
    shows beside it.

    Asked by the 99F/100F battle's way out of a closed region (angband_finale_battle
    ``pocket_key``) and by the search lap there (quest_target_search ``loop_key``).  The livelock
    leave (``after_ladder``) answers nothing after a search walk: the walk itself takes the
    ``_nav_exhausted`` mark off (quest_target_search ``_walk_key``) before that leave reads it.
    n1-a life-550 (Angband 99F, 2026-12-28 07:19:16-07:19:23): escalated on 25209334 and 25209370,
    and the lap walked on until the loop detector stopped the run."""
    guard = getattr(policy, MEMORY, None)
    return (guard is not None and guard.floor_key == snapshot.floor_key
            and snapshot.player.position in getattr(guard, "circled", ()))


def forget_floor_visit(policy) -> None:
    setattr(policy, MEMORY, None)
