"""The walk to a good dropper known by detection or telepathy, to fight it where it stands.

Owner 2026-12-14 (verbatim): 「これまでに複数回指摘していることであるが、80F以降探索の効率化を進める
必要がある。安全を損なわないことが前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、
アイテムの回収率を高めなければならない。」

Measured (supervisor 2026-12-16, 4-5 hours a slot of decision logs, 463 floor visits at 80F+,
15.4 hours on the floor; server ~/hengbot-soak/_tmp/deep-loss-1216): of 2,054 good droppers
(drop_hunt ``race_qualifies``) 92 were killed, at least 472 erased by the bot's own *Destruction*
and 1,490 left alive.  Of the 409 that a measurement filter (no unique, no summons, HP 3500 or
less, speed +10 or less, none of the worst breaths) kept, 271 were left alive and 244 of those
were only ever detected: no walk went toward them, so no reading of the fight was ever made.  The
filter is a measuring aid, not a rule here; the rule is drop_hunt's own reading.

The rule (supervisor 2026-12-16, under the owner's 2026-12-02 delegation of in-game choices;
DECISIONS.md): on 50F+ (the walker's own depth, hunt_items ``walk_key``), a good dropper shown on
the floor visit but not in view is walked to while drop_hunt would fight it in view:

- the memory ``DROP_SEEK`` (monster_memory): every hostile shown on the visit (in view, detected,
  telepathy) at its last shown cell, forgotten when gone, after monster_memory's window
  (``UNSEEN_GAME_TURNS``) unseen, or erased by *Destruction*.  A detection shows a monster for one
  board; the memory keeps the company of a later board's reading.
- the candidates (``_candidates``): the good droppers of that memory not in view and not ended on
  this visit.  One shown on this board
  (detection, telepathy) is read as shown.  One not shown is read only when it was shown asleep and
  its sleep still holds (t1_spell_range ``sleep_holds``): a walk is not started to an awake one
  not shown.  Its HP is then read as full (it may have regenerated).
- the walk's own target (supervisor drop-seek-lost-1216): once walked to, it is read at its last
  shown cell, awake and with its HP full, while the memory keeps it -- not shown, and its sleep
  no longer assumed.  Measured on n1-b life-458 (Angband 88-90F, 2026-12-16 06:42-09:59, the 34
  floor visits with walks replayed through ``choose_key``): 25 of 39 walks ended "lost", 19 of
  them on the step the player entered the sleeper's own sensing radius (``sleep_holds`` gives the
  sleep up there, the race's ``vision``), 15-38 cells off and out of sight; each of the 14 shown
  again later was asleep on the same cell.  The bound is the memory's own: the cell seen
  empty, a kill line, *Destruction* or monster_memory's window (``UNSEEN_GAME_TURNS``) forget it.
- the test (``_fit``): drop_hunt's (``active``: the speed row unmet and the tiers deciding;
  ``race_qualifies``; not ``dropped``) and the fight's (drop_hunt ``fight_holds``: the kill's
  actions within ``KILL_ACTIONS_MAX`` and the p95 below the HP less the reserve, from contact --
  so asleep or awake, near or far, is read as beside the player and awake), with the company: every
  other hostile known (in view, detected, remembered here, the remembered T1s of t1_spell_range
  ``known_t1s``) with a line to the dropper's cell (line_of_fire ``projectable``, the unknown
  grids open), projected together from contact over the same actions.  The reading depends on the
  player's HP, speed, MP, charges and status, so a "fight" answer is never kept past its board:
  the walk's own target is read again on every board.  Only a "no fight" answer is kept, while the
  target and its company read the same and the player's HP, MP and speed are not higher than when
  it was read (``_fit``).
- the gate, every board (hunted_fetch ``step_refusal``: 即死, an awake T1 in line, a T1 that
  threatens or came nearer, the loot owner's block), and no walk while a town return or a Recall
  is under way (``returning``).
- the route (hunted_fetch ``safe_route``): to a cell beside the dropper, the cells near or in line
  of a known T1 refused, over unmapped cells (recall_wait_unknown_path, the loot goal left unset).

An ``unfit`` board (the test fails on the walk's own target) pauses the walk, it does not end it
(supervisor 2027-01-01, dropper-walk-loss-0101; ``_pause``): the test reads this board's HP, MP,
speed and company, and 414 of the 1,119 walks abandoned from 2026-12-22 to 2027-01-01 ended on one
such board (n1-d life-033, Angband 90F, 4529548-4529567: passed at 11 cells, failed for three
boards, passed again at 8, 6 and 5 cells, no walk).  The walk starts again when the dropper passes
again and its safe route is shorter than the shortest one the walk had (``_nearer``).  Owner
2026-11-13 (no loop walking toward and away): each start needs a shorter route than the last, so a
pass/unfit flicker with another owner's step away between them cannot repeat, and the visit's
steps stay within ``hunt_items.WALK_DECISIONS_MAX``.  A paused dropper that is not nearer leaves
the turn to the next candidate.

The walk ends (``_end``), the reason kept, and is never started again for that monster on the
visit: ``reached`` (in view, or beside the player),
``gone`` (the memory forgot it), ``not-there`` (the player beside its last shown cell, it not
shown), ``no-route``, ``no-walk``,
``no-progress`` (no shorter route for ``STALL_DECISIONS`` decisions), the gate's reason, ``returning``,
and ``budget`` (``hunt_items.WALK_DECISIONS_MAX`` steps a visit, the hunt walker's bound).  A gate
finding of danger (hunted_fetch ``DANGER``) after a step ends the walk for the whole visit, as the
hunted item's fetch does.

Order (dungeon_ladder): the objectives layer, right below the hunted item's fetch (the known Ring
of Speed goes first) and above the ordinary loot, the returns, rest, descent and the explore;
below every survival, emergency and combat rung.  The fight itself is the existing ladder's once
the dropper is in view (drop_hunt holds the leave and the non-urgent *Destruction* for it).
Nothing here changes when *Destruction* is used.

``seek_observe`` (every decision, policy_observation) keeps the memory and the visit's counts the
arrival line reads (``ds``, arrival_record ``note_drop_seek``): walks started, reached, the started
ones killed (a kill line naming the race), the abandons by reason (a walk paused and not started
again is an ``unfit`` one), the walks started again, and the shots fired where the summoner
retreat would have gone (``fight_first``).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import replace

from hengbot import drop_hunt, hunt_items, hunted_fetch, monster_memory
from hengbot.breeder_stalemate import shows_kill
from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.model import Position, game_distance
from hengbot.policy_constants import HUNT_RANGE

REASON = "drop-seek"
DROP_SEEK = monster_memory.DROP_SEEK
# The decisions without a nearer step that end a walk: the hunt rung's own patience (policy_combat
# ``_hunt_step``: ``progress["steps"] >= HUNT_RANGE`` cools a target that does not come nearer).
STALL_DECISIONS = HUNT_RANGE
REACHED = "reached"
UNFIT = "unfit"  # paused, not ended (``_pause``)
# The walk's own target out of sight ends: its memory forgot it (its cell seen empty, its kill
# line, *Destruction*, or monster_memory's window ``UNSEEN_GAME_TURNS``) -- GONE; or the player
# stands beside its last shown cell and it is not shown, the cell not seen empty (an invisible
# race is never seen gone, t1_spell_range ``gone_from_cell``) -- NOT_THERE.
GONE = "gone"
NOT_THERE = "not-there"
# {"floor", "walking": key | None, "best": int, "stall": int, "steps": int, "stopped": str | None,
#  "ended": {key: reason}, "started": set, "reached": set, "killed": set, "names": {key: name},
#  "paused": {key: the shortest route its walk had}, "restarted": int, "shots": int,
#  "why": Counter of the started walks' abandon reasons (a paused one: "unfit"),
#  "verdicts": {key: (turn, sign, (hp, mp, speed), bool)}}
MEMORY = "_drop_seek_memory"


def _seek_visit(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        memory = {"floor": tuple(snapshot.floor_key), "walking": None, "best": 0, "stall": 0,
                  "steps": 0, "stopped": None, "ended": {}, "started": set(), "reached": set(),
                  "killed": set(), "names": {}, "why": Counter(), "verdicts": {},
                  "paused": {}, "restarted": 0, "shots": 0}
        setattr(policy, MEMORY, memory)
    return memory


def _seek_applies(snapshot) -> bool:
    return not snapshot.in_town and snapshot.dungeon_level >= DEEP_FLOOR_DEPTH


def _remember_hostiles(_policy, snapshot) -> list:
    if not _seek_applies(snapshot):
        return []
    return [monster for monster in monster_memory.shown_by_index(snapshot).values()
            if monster.hostile]


def _droppers(policy, snapshot) -> dict:
    """The good droppers of the memory: {(index, race): (MonsterState, last shown turn)}."""
    return {key: entry for key, entry in monster_memory.entries(policy, snapshot, DROP_SEEK).items()
            if drop_hunt.race_qualifies(policy, snapshot, entry[0])}


def seek_observe(policy, snapshot) -> None:
    """Every decision: the droppers at their last shown cell, the walk's arrival, the kills of
    the droppers walked to."""
    from hengbot import t1_spell_range  # import cycle

    monster_memory.observe(policy, snapshot, DROP_SEEK, _remember_hostiles,
                           t1_spell_range.gone_from_cell)
    if not _seek_applies(snapshot):
        return
    memory = _seek_visit(policy, snapshot)
    shown = monster_memory.shown_by_index(snapshot)
    for key in memory["started"] - memory["killed"]:
        monster = shown.get(key[0])
        if (monster is None or monster.race_id != key[1]) and shows_kill(snapshot, memory["names"][key]):
            memory["killed"].add(key)
    walking = memory["walking"]
    if walking is None:
        return
    in_view = {(monster.index, monster.race_id): monster for monster in snapshot.visible_monsters}
    near = shown.get(walking[0])
    if walking in in_view or (near is not None and near.race_id == walking[1]
                              and game_distance(near.position, snapshot.player.position) <= 1):
        memory["reached"].add(walking)
        _end(memory, walking, REACHED)
        return
    if near is None or near.race_id != walking[1]:
        remembered = monster_memory.entries(policy, snapshot, DROP_SEEK).get(walking)
        if remembered is not None and game_distance(
                remembered[0].position, snapshot.player.position) <= 1:
            _end(memory, walking, NOT_THERE)


def _end(memory, key, why: str) -> None:
    """``key``'s walk ends for the visit; a started one's abandon is counted by ``why``."""
    memory["ended"][key] = why
    if memory["walking"] == key:
        memory["walking"] = None
    if key in memory["started"] and why != REACHED:
        memory["why"][why] += 1


def _pause(memory, key) -> None:
    """``key``'s walk stops on an ``unfit`` board (the module's docstring): counted an abandon
    until it starts again."""
    memory["walking"] = None
    memory["paused"][key] = memory["best"]
    if key in memory["started"]:
        memory["why"][UNFIT] += 1


def _resume(memory, key) -> None:
    """``key``'s paused walk goes on: its ``unfit`` abandon is taken back."""
    del memory["paused"][key]
    if key in memory["started"]:
        memory["restarted"] += 1
        memory["why"][UNFIT] -= 1
        if not memory["why"][UNFIT]:
            del memory["why"][UNFIT]


def fight_first(policy, snapshot, summoners) -> bool:
    """The awake summoners the summoner retreat would leave (ladder_combat) are all droppers the bot
    fights: hunt targets, the emergency ladder's own exemption (drop_hunt ``covers``), and each
    still passes with its company (``fit``), so once its summons turn the fight the retreat answers
    as before (supervisor 2027-01-01, dropper-walk-loss-0101)."""
    return (drop_hunt.covers(policy, snapshot, summoners)
            and all(fit(policy, snapshot, monster) for monster in summoners))


def note_shot(policy, snapshot) -> None:
    """A shot answered a board the summoner retreat would have (``fight_first``; ``ds`` ``rx``)."""
    _seek_visit(policy, snapshot)["shots"] += 1


def known(policy, snapshot) -> dict:
    """The good droppers of the floor visit as this module reads them, {(index, race): monster}:
    shown on this board (in view, detected, telepathy) as shown; else at their last shown cell, a
    sleeper whose sleep holds (t1_spell_range ``sleep_holds``) with its HP full, or the walk's own
    target, awake with its HP full (the module's docstring).  An awake one not shown and not walked
    to is not read: its cell is no longer credible.  Read by ``_candidates`` and by dropper_spare
    (the droppers a non-urgent *Destruction* spares, fit-dropper-spared-1222)."""
    from hengbot import t1_spell_range  # import cycle

    if not _seek_applies(snapshot):
        return {}
    memory = _seek_visit(policy, snapshot)
    shown = monster_memory.shown_by_index(snapshot)
    found = {}
    for monster in shown.values():
        if monster.hostile and drop_hunt.race_qualifies(policy, snapshot, monster):
            found[(monster.index, monster.race_id)] = monster
    for key, (monster, _turn) in _droppers(policy, snapshot).items():
        now = shown.get(key[0])
        if key in found or (now is not None and now.race_id == key[1]):
            continue
        if monster.asleep and t1_spell_range.sleep_holds(policy, snapshot, monster):
            found[key] = replace(monster, hp=monster.max_hp)
        elif key == memory["walking"]:
            # The walk's own target out of sight (the module's docstring, "the walk's own
            # target"): read awake at its last shown cell with its HP full.
            found[key] = replace(monster, hp=monster.max_hp, asleep=False)
    return found


def _candidates(policy, snapshot, memory) -> list:
    """The droppers to read (the module's docstring), nearest first, each as ``known`` reads it,
    but the ones in view (the fight is the combat ladder's) and the ones ended on this visit."""
    in_view = {monster.index for monster in snapshot.visible_monsters}
    found = [monster for key, monster in known(policy, snapshot).items()
             if key not in memory["ended"] and key[0] not in in_view]
    here = snapshot.player.position
    return sorted(found, key=lambda monster: game_distance(here, monster.position))


def fit(policy, snapshot, target) -> bool:
    """drop_hunt would fight ``target`` at its cell with its company (``_fit``, the one reading of
    the fight test for the walk here and for dropper_spare)."""
    if not _seek_applies(snapshot):
        return False
    return _fit(policy, snapshot, _seek_visit(policy, snapshot), target)


def walking(policy, snapshot):
    """The (index, race) the walk of this floor visit goes to, else None."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        return None
    return memory["walking"]


def _company(policy, snapshot, target) -> list:
    """The other hostiles known with a line to ``target``'s cell (the module's docstring)."""
    from hengbot import line_of_fire, t1_spell_range  # import cycle

    others = {}
    remembered = [monster for monster, _turn in
                  monster_memory.entries(policy, snapshot, DROP_SEEK).values()]
    for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters, *remembered,
                    *t1_spell_range.known_t1s(policy, snapshot)):
        if monster.index != target.index and monster.hostile and monster.index not in others:
            others[monster.index] = monster
    return [monster for monster in others.values()
            if line_of_fire.projectable(policy, snapshot, target.position, monster.position)]


def _fit(policy, snapshot, memory, target) -> bool:
    """drop_hunt would fight ``target`` at its cell with its company (the module's docstring).

    fight_holds reads the player's HP, speed, MP, charges and status, so the kept answer is
    compared with them: on the same board (the same turn) with the same target and company either
    answer is reused; on a later board a "fight" answer is read again (the player may have lost HP,
    speed, MP or charges on the way), and a "no fight" one is reused only while the target and its
    company (index, race, cell, HP, asleep) read the same and none of the player's HP, MP and speed
    is higher than when it was read (a recovery may turn it into a fight)."""
    if (not drop_hunt.active(policy, snapshot) or not drop_hunt.race_qualifies(policy, snapshot, target)
            or drop_hunt.dropped(policy, snapshot, target)):
        return False
    company = _company(policy, snapshot, target)
    sign = tuple((monster.index, monster.race_id, monster.position, monster.hp, monster.fast,
                  monster.asleep) for monster in (target, *sorted(company, key=lambda m: m.index)))
    player = snapshot.player
    held = (player.hp, player.mp, player.speed)
    key = (target.index, target.race_id)
    kept = memory["verdicts"].get(key)
    if kept is not None and kept[1] == sign:
        turn, _sign, then, verdict = kept
        if turn == snapshot.turn and then == held:
            return verdict
        if not verdict and all(now <= before for now, before in zip(held, then)):
            return False
    verdict = drop_hunt.fight_holds(policy, snapshot, target, company)
    memory["verdicts"][key] = (snapshot.turn, sign, held, verdict)
    return verdict


def _goals(snapshot, target) -> frozenset:
    """The cells beside ``target`` on the floor's bounds (the fight's place)."""
    cells = set()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cell = Position(target.position.y + dy, target.position.x + dx)
            if (dy or dx) and snapshot.in_bounds(cell):
                cells.add(cell)
    return frozenset(cells)


def seek_key(policy, snapshot, hostiles=None) -> str | None:
    """The step toward a good dropper drop_hunt would fight (the module's docstring), else None."""
    if not _seek_applies(snapshot):
        return None
    memory = _seek_visit(policy, snapshot)
    if memory["stopped"] is not None:
        return None
    walking = memory["walking"]
    if memory["steps"] >= hunt_items.WALK_DECISIONS_MAX:
        memory["stopped"] = "budget"
        if walking is not None:
            _end(memory, walking, "budget")
        return None
    if walking is None and not any(
            key not in memory["ended"] for key in _droppers(policy, snapshot)):
        return None
    if hostiles is None:
        hostiles = policy._strategic_hostiles(snapshot)
    why = ("returning" if policy._returning_to_town or snapshot.player.recalling
           else hunted_fetch.step_refusal(policy, snapshot, hostiles))
    if why is not None:
        if walking is not None:
            _end(memory, walking, why)
            if why in hunted_fetch.DANGER:
                memory["stopped"] = why
        return None
    candidates = _candidates(policy, snapshot, memory)
    target = _target(policy, snapshot, memory, candidates, hostiles)
    if target is None:
        return None
    return _seek_step(policy, snapshot, memory, hostiles, target)


def _nearer(policy, snapshot, memory, hostiles, monster) -> bool:
    """``monster``'s walk may start: it was not paused, or its safe route is shorter now than the
    shortest one the paused walk had (the module's docstring)."""
    best = memory["paused"].get((monster.index, monster.race_id))
    if best is None:
        return True
    # The route ends beside the monster, so it is never shorter than the distance less one.
    if snapshot.player.position.distance_to(monster.position) - 1 >= best:
        return False
    route, _avoid = hunted_fetch.safe_route(
        policy, snapshot, hostiles, _goals(snapshot, monster), (), None)
    return bool(route) and len(route) < best


def _target(policy, snapshot, memory, candidates, hostiles):
    """The dropper walked to: the walk's own while it still passes, else the nearest that does and
    whose walk may start (``_nearer``)."""
    walking = memory["walking"]
    if walking is not None:
        current = next((monster for monster in candidates
                        if (monster.index, monster.race_id) == walking), None)
        if current is not None and _fit(policy, snapshot, memory, current):
            return current
        if current is not None:
            _pause(memory, walking)
        else:
            _end(memory, walking, GONE)
    return next((monster for monster in candidates if _fit(policy, snapshot, memory, monster)
                 and _nearer(policy, snapshot, memory, hostiles, monster)), None)


def _seek_step(policy, snapshot, memory, hostiles, target) -> str | None:
    from hengbot import recall_wait_unknown_path  # import cycle

    key = (target.index, target.race_id)
    if key in memory["paused"]:
        _resume(memory, key)
    goals = _goals(snapshot, target)
    route, avoid = hunted_fetch.safe_route(policy, snapshot, hostiles, goals, (), None)
    if not route:
        _end(memory, key, "no-route")
        return None
    distance = len(route)  # the walk's own measure: a detour round a wall is progress
    if memory["walking"] != key:
        memory["walking"], memory["best"], memory["stall"] = key, distance, 0
    elif distance < memory["best"]:
        memory["best"], memory["stall"] = distance, 0
    else:
        memory["stall"] += 1
        if memory["stall"] >= STALL_DECISIONS:
            _end(memory, key, "no-progress")
            return None
    answer = recall_wait_unknown_path.walk(policy, snapshot, hostiles, None, REASON,
                                           candidates=goals, avoid_more=avoid, loot=False)
    if answer is None:
        _end(memory, key, "no-walk")
        return None
    memory["started"].add(key)
    memory["names"][key] = target.name
    memory["steps"] += 1
    return answer


def seek_report(policy, snapshot) -> dict | None:
    """The arrival line's counts of this floor visit (``ds``, written on every 50F+ line, zeros
    too): ``st`` walks started, ``re`` reached, ``ki`` started ones killed, ``ab`` abandoned,
    ``why`` the abandons by reason, ``rs`` the times a paused walk started again, ``rx`` the shots
    where the summoner retreat would have gone (``fight_first``)."""
    if not _seek_applies(snapshot):
        return None
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        return {"st": 0, "re": 0, "ki": 0, "ab": 0, "why": {}, "rs": 0, "rx": 0}
    return {"st": len(memory["started"]), "re": len(memory["reached"]),
            "ki": len(memory["killed"]), "ab": sum(memory["why"].values()),
            "why": dict(memory["why"]), "rs": memory["restarted"], "rx": memory["shots"]}
