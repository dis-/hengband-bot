"""No staircase while Word of Recall counts down on a dungeon floor (recall-stair-guard-1218).

A bug of the game itself, reproduced on the real binary: a staircase taken to a saved floor on
the game turn the Recall countdown ends puts the character on a floor of dungeon id 0
(Wilderness) at the old level (the status line 「荒野 5階」).  Dungeon 0's record then holds a max
level and every later save of the character fails to load (std::logic_error
dungeon-record.cpp:44 "Invalid dungeon level: 0"); nothing in the game repairs it.  n1-e life-019
(2026-12-18 12:53:12, Mountain 39F, ``return:wait-recall`` pending): ``flee:stairs`` '<', and the
next board was dungeon 0 level 38; at 14:06 the town even picked dungeon 0 as its alternate
(``town:recall-to-alt-dungeon``, 'rha').  A stair taken while the recall counts down hits it about
one time in ten.

One answer, ``refuses(policy, snapshot)``: on a dungeon floor (dungeon id and level above 0, not a
fixed quest's floor: its exit is the quest's own way out, and quest25_battle's recall exit is the
owner's 2026-11-09 rule) while ``player.recalling``, no decision takes a staircase, up, down or
shaft.  Read by the stair answers, so each decision falls to its own next answer (the walk, the
fight, the teleport, the recall's wait):

* policy ``_is_upstairs_target`` and ``_remembered_stair_goals`` (every up stair, walked to or
  underfoot);
* policy ``_is_descent_target``, policy_navigation ``_usable_downstairs`` (every down stair walked
  to), policy ``_escape_by_stairs`` and ``_down_stairs_underfoot_key`` (the escapes' '>');
* ``guard``, the decision's envelope (policy ``choose_key``, right after refused_step): a producer
  that posts '<' or '>' without those answers gets the recall's own wait in its place.

The one exception, ``lethal``: the stair is the only escape from death this turn -- threat 3.1
即死 (instant_death ``instant_death(...).holds``: the next action's p95 damage reaches the HP, a
paralyser in contact, the hallucination rule) while threat_escape ``escape_means`` lists no means
that leaves this turn (a teleport, Teleport Level, *Destruction*).  A one-in-ten unloadable save
is better than a certain death.
"""
from __future__ import annotations

from weakref import WeakKeyDictionary

from hengbot.policy_constants import DOWN_STAIRS_KEY, UP_STAIRS_KEY

# The backstop's wait (``guard``): the recall's own wait under its own name (reasons registry).
WAIT_REASON = "recall-stairs:wait-recall"
STAIR_KEYS = (UP_STAIRS_KEY, DOWN_STAIRS_KEY)
# threat_escape ``escape_means`` names that leave the cell on this turn.  "recall" is the
# countdown already running (reading another cancels it) and "walk" is a walk to a stair.
SAME_TURN_MEANS = frozenset({"teleport-scroll", "teleport-spell", "teleport-level",
                             "teleport-staff", "absorbed-teleport", "destruction"})

# policy -> (board identity, verdict): ``lethal`` is read by the stair predicates once per grid of
# a walk's search; the verdict of one board is computed once.  Not policy state.
_lethal_memo: WeakKeyDictionary = WeakKeyDictionary()


def applies(snapshot) -> bool:
    """The board is one where a stair must not be taken now: a dungeon floor (not a fixed
    quest's) with the recall counting down."""
    if not snapshot.player.recalling:
        return False
    dungeon_id, level, quest_id = snapshot.floor_key
    if dungeon_id <= 0 or level <= 0:
        return False
    quest = snapshot.quests.get(quest_id) if quest_id else None
    return not (quest is not None and quest.fixed)


def refuses(policy, snapshot) -> bool:
    """No staircase may be taken on this board (the module's one answer)."""
    return applies(snapshot) and not lethal(policy, snapshot)


def lethal(policy, snapshot) -> bool:
    """The stair is the only escape from death this turn: 3.1 即死 holds and no same-turn
    escape means is left."""
    identity = (id(snapshot), snapshot.turn, snapshot.floor_key, snapshot.player.position,
                snapshot.player.hp)
    memo = _lethal_memo.get(policy)
    if memo is not None and memo[0] == identity:
        return memo[1]
    from hengbot import instant_death, threat_escape, threat_projection  # import cycle

    # The verdict's own readings may ask a stair answer again: they read "not lethal" meanwhile.
    _lethal_memo[policy] = (identity, False)
    hostiles = threat_projection.engagement(policy, snapshot)
    verdict = (instant_death.instant_death(policy, snapshot, hostiles).holds
               and not SAME_TURN_MEANS & set(threat_escape.escape_means(policy, snapshot, hostiles)))
    _lethal_memo[policy] = (identity, verdict)
    return verdict


def guard(policy, snapshot, key):
    """The decision's key: the recall's wait in place of a stair key ``refuses`` forbids."""
    if not isinstance(key, str) or not key or key[0] not in STAIR_KEYS:
        return key
    if not refuses(policy, snapshot):
        return key
    from hengbot import recall_wait_rest  # leaf

    print(f"<recall-stairs> refused {key!r} ({policy.last_reason}) at "
          f"{snapshot.floor_key} turn {snapshot.turn}", flush=True)
    policy.last_reason = WAIT_REASON
    wait = recall_wait_rest.key(policy, snapshot)
    policy._offer_execution(
        wait, producer="departure", work_id=WAIT_REASON,
        next_step="recall.observe-arrival", expected_effect="floor-change",
    )
    return wait

