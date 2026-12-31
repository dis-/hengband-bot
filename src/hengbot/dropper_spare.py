"""A non-urgent *Destruction* does not erase a good dropper the bot itself would fight.

Owner 2026-12-14 (verbatim): 「これまでに複数回指摘していることであるが、80F以降探索の効率化を進める
必要がある。安全を損なわないことが前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り倒し、
アイテムの回収率を高めなければならない。」  2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」;
2026-12-10 「…破壊で対処できる場合に過剰な逃亡にならないか確認」.  The coordinator decides the rule under
the owner's delegation (fit-dropper-spared-1222).

Measured (good-dropper-fate-1222, Angband 80-90F below permanent +25, n1-d life-017 and n1-e
life-023 on 2026-12-22, 506 floors): of 3,737 good droppers known, 134 passed drop_seek's own fight
test on some board; 38 were killed, 74 erased by the bot's own *Destruction*, 22 alive at the leave.
A killed good dropper is where the Rings of Speed come from (49 kills gave 6 against 1 in 5,963
ordinary kills).  Of the 74 casts replayed through ``choose_key`` (55 reproduced), 33 were the
sensed T1 rules' uses (threat_tiers ``sensed_t1_destruction_key`` 29, ``remembered_approach_key``
4), 31 of them with no monster in view; drop_hunt's hold (2026-11-28) asked only a target in view
and only where no T1 could act (deep_t1_verdict ``loot_first``), so none of them was held.
The same replay with this rule: 8 of the 74 (7 casts) are not erased (4 walked to, 4 stepped away
from); of the other 27 erased by the sensed T1 rules' uses, the dropper was not known on the cast's
board 11 times, failed the fight test there (its company) 9 times, the gate refused 4 (a T1
threatening now) and drop_seek gave no step 3 times (a hostile adjacent, a summoner in view, no
route).  The
15 erased after the fight went wrong (the dropper in view 1-4 cells off) are the emergency
ladder's uses and stay.

The rule, asked by destruction_use ``loot_then_use`` (the one entry of the uses that wait for no
blow) right before the use, after the floor items' fetch:

- the droppers spared (``spared``): drop_seek ``known`` (in view, detected, sensed, or remembered
  on this floor visit at a cell still credible: a sleeper whose sleep holds, the walk's own target)
  inside the worst radius of the use due (destruction_use ``worst_radius``: 17, 22 powered) that
  pass the fight test now (drop_seek ``fit``: drop_hunt ``fight_holds`` with the company, the test
  drop_seek walks by; KILL_ACTIONS_MAX and the company reading unchanged);
- the gate (``refusal``): drop_hunt ``active`` (the speed row unmet, the tiers deciding: no quest
  plan), not the 99F/100F finale floors, the floor visit's bound (``HOLD_DECISIONS_MAX``, shared
  with drop_hunt's) not spent, and hunted_fetch ``refusal``: not 即死, no awake T1 in view in the
  line of fire, no T1 that can act threatening now (deep_t1_verdict ``threatens_now``) or come
  nearer.  A refused board casts as before;
- the answers, in this order: (a) ``MOVED``: a step to a cell within ``MOVE_STEPS`` of the player
  (committed for the scene) from which the use still reaches one of the monsters it is for (its
  sure radius, or the powered one where that is ready: destruction_use ``approach_cell``) and no
  spared dropper (nor destruction_use's own spared monsters) lies inside its worst radius, the walk
  survivable (destruction_loot ``survivable``, the floor items' walk's arithmetic); (b) the ordinary
  radius instead of the powered one is already the use's own order (destruction_use ``key`` casts the
  powered circle only where no subject is within the sure radius 13, so the ordinary circle cannot do
  what the cast is for there) and needs nothing here; (c) ``HELD``: the use held while the fight goes
  on -- a spared dropper in view (the combat ladder fights it, as drop_hunt's hold did), or the step
  of drop_seek's walk to a spared dropper (``seek_key``, its own gate and route).  Neither: the use.

Not asked (unchanged, they never come through here or say so): the 即死 board, the emergency and
retreat ladders, the flee and threat rungs, the Teleport Away's *Destruction*, the 11-08 leave's use
(threat_tiers ``sensed_t1_leave_key``: an awake T1 with the player inside its sensing radius) and
retreat_enclosure's sealers (``loot_then_use`` ``spare`` False), the finale floors and the quests.

A scene (consecutive decisions answered here) ends (``ENDS``, the arrival line's ``fs``): the kill of
a spared dropper (``kill``), the bound (``bound``), the board turning urgent (the refusal's reason),
the fight test failing or the dropper forgotten (``clear``: none spared is left in the circle and
none was killed), drop_seek giving no step to one (``no-walk``), or the use no longer due
(``undue``).  Record only: ``report``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from hengbot import drop_hunt, drop_seek
from hengbot.breeder_stalemate import shows_kill
from hengbot.item_reservation import decision_memo
from hengbot.model import game_distance

# "A few steps" (the brief): half of destruction_loot's clean place distance (PLACE_MAX_DISTANCE 8,
# "a short move beside the T1, not a second approach").
MOVE_STEPS = 4
HOLD_DECISIONS_MAX = drop_hunt.HOLD_DECISIONS_MAX
MOVED = "moved"
HELD = "held"
# {"floor", "decisions": int (the floor visit's moved and held decisions, ``HOLD_DECISIONS_MAX``),
#  "place": Position | None (the committed cell of a move), "scene": {(index, race): name} | None
#  (the droppers spared by the open scene), "asked": the game turn ``key`` was last asked on,
#  "seen": the game turn of the last board observed, "counts": Counter (``report``)}
MEMORY = "_dropper_spare_memory"


@dataclass(frozen=True)
class Spare:
    """``key``'s answer: the step (None: the use held for a fight in view) and how."""
    key: str | None
    how: str


def _visit(policy, snapshot) -> dict:
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        memory = {"floor": tuple(snapshot.floor_key), "decisions": 0, "place": None,
                  "scene": None, "counts": Counter()}
        setattr(policy, MEMORY, memory)
    return memory


def spared(policy, snapshot, radius, centre=None) -> list:
    """The good droppers known (drop_seek ``known``) within ``radius`` of ``centre`` (the player's
    cell) that pass drop_seek's fight test now (drop_seek ``fit``)."""
    origin = snapshot.player.position if centre is None else centre
    return [monster for monster in drop_seek.known(policy, snapshot).values()
            if game_distance(origin, monster.position) <= radius
            and drop_seek.fit(policy, snapshot, monster)]


def refusal(policy, snapshot, memory) -> str | None:
    """Why this board casts as before (the module's gate), else None."""
    from hengbot import angband_finale, hunted_fetch  # import cycle

    if not drop_hunt.active(policy, snapshot):
        return "inactive"
    if angband_finale.on_finale_floor(snapshot):
        return "finale"
    if memory["decisions"] >= HOLD_DECISIONS_MAX:
        return "bound"
    return hunted_fetch.refusal(policy, snapshot)


def _subjects(snapshot, leaving) -> list:
    """The monsters of ``leaving`` the board shows (the use's own subjects, destruction_use
    ``_threat_in_reach``)."""
    shown = {monster.index for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)
             if monster.hostile}
    return [monster for monster in leaving if monster.index in shown]


def spare_step(policy, snapshot, leaving, positions, place) -> tuple:
    """(the cell within ``MOVE_STEPS`` from which the use spares ``positions``, the first step to
    it): the committed ``place`` first; (None, None) with none.  Asked for the good droppers here
    and for the hunted items by hunted_fetch ``before_cast``."""
    from hengbot import destruction_loot, destruction_use  # import cycle

    subjects = _subjects(snapshot, leaving)
    if not subjects:
        return None, None
    here = snapshot.player.position
    keep = [*destruction_use.spared_positions(policy, snapshot), *positions]
    powered = destruction_use.powered_available(policy, snapshot)
    survives = {}

    def good(cell) -> bool:
        steps = game_distance(here, cell)
        if steps > MOVE_STEPS or not any(
                destruction_use.approach_cell(snapshot, subject, keep, centre=cell, powered=powered)
                for subject in subjects):
            return False
        if steps not in survives:
            survives[steps] = destruction_loot.survivable(policy, snapshot, cell)
        return survives[steps]

    if place is not None and place != here and good(place):
        found = policy._nearest_goal_and_step(snapshot, lambda grid: grid.position == place)
    else:
        found = policy._nearest_goal_and_step(snapshot, lambda grid: good(grid.position))
    return found if found is not None else (None, None)


def _move_key(policy, snapshot, memory, leaving, droppers) -> str | None:
    """(a): the step to a cell within ``MOVE_STEPS`` the use spares the droppers from (the
    module's docstring), the committed one first; None with none."""
    memory["place"], step = spare_step(policy, snapshot, leaving,
                                       [monster.position for monster in droppers], memory["place"])
    if step is None:
        return None
    policy.last_reason = "dropper-spare:move"
    return policy._step_toward(snapshot, step)


def _end(memory, why: str) -> None:
    if memory["scene"] is not None:
        memory["counts"]["e:" + why] += 1
        memory["scene"] = None
    memory["place"] = None


def _answer(memory, droppers, how: str, step) -> Spare:
    if memory["scene"] is None:
        memory["counts"]["s"] += 1
        memory["scene"] = {}
    memory["scene"].update({(monster.index, monster.race_id): monster.name for monster in droppers})
    memory["decisions"] += 1
    memory["counts"]["m" if how == MOVED else "h"] += 1
    return Spare(step, how)


def key(policy, snapshot, leaving) -> Spare | None:
    """The answer in place of the use that leaves ``leaving`` (the module's docstring), else None
    and the use is made.  Once a decision for the same ``leaving``."""
    leaving = list(leaving or ())
    sign = tuple(sorted((monster.index, monster.race_id) for monster in leaving))
    return decision_memo(policy, "dropper-spare", snapshot, sign,
                         lambda: _decide(policy, snapshot, leaving))


def _decide(policy, snapshot, leaving) -> Spare | None:
    from hengbot import destruction_use  # import cycle

    memory = _visit(policy, snapshot)
    memory["asked"] = snapshot.turn
    if not drop_seek.known(policy, snapshot):
        _end(memory, "clear")
        return None
    droppers = spared(policy, snapshot, destruction_use.worst_radius(policy, snapshot, leaving))
    if not droppers:
        _end(memory, "clear")
        return None
    why = refusal(policy, snapshot, memory)
    if why is not None:
        _end(memory, why)
        return None
    step = _move_key(policy, snapshot, memory, leaving, droppers)
    if step is not None:
        return _answer(memory, droppers, MOVED, step)
    keys = {(monster.index, monster.race_id) for monster in droppers}
    in_view = {(monster.index, monster.race_id) for monster in snapshot.visible_monsters}
    if keys & in_view:
        return _answer(memory, droppers, HELD, None)
    walk = drop_seek.seek_key(policy, snapshot)
    if walk is not None and drop_seek.walking(policy, snapshot) in keys:
        return _answer(memory, droppers, HELD, walk)
    _end(memory, "no-walk")
    return None


def observe(policy, snapshot) -> None:
    """Every board (policy_observation, after drop_seek's): an open scene ends with the kill of a
    dropper it spared (a kill line naming it while it is not shown), else as ``undue`` when the
    last board decided asked nothing here (the walk took the player out of the use's scene, the T1
    it was for gone)."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key):
        return
    previous, memory["seen"] = memory.get("seen"), snapshot.turn
    if memory["scene"] is None:
        return
    shown = {monster.index: monster
             for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}
    for (index, race), name in memory["scene"].items():
        monster = shown.get(index)
        if (monster is None or monster.race_id != race) and shows_kill(snapshot, name):
            _end(memory, "kill")
            return
    if previous is not None and memory.get("asked") != previous:
        _end(memory, "undue")


def report(policy, snapshot) -> dict | None:
    """The arrival line's ``fs`` (written when not empty): ``s`` scenes, ``m`` moved decisions,
    ``h`` held decisions, and the ends ``e`` by reason."""
    memory = getattr(policy, MEMORY, None)
    if memory is None or memory.get("floor") != tuple(snapshot.floor_key) or not memory["counts"]:
        return None
    counts = memory["counts"]
    out = {name: counts[name] for name in ("s", "m", "h") if counts[name]}
    ends = {name[2:]: count for name, count in counts.items() if name.startswith("e:") and count}
    if ends:
        out["e"] = ends
    return out or None
