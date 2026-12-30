"""Where a hostile was last shown, remembered once it is out of sight.

Several owners judge a hostile out of sight at its last shown cell for a while (the routes'
veto of a strong sleeper or an awake threat, sleeper_reach_memory; the avoided disenchanter's
area, disenchant_avoid; the loot block of a sleeping group, sleeper_loot_block).  Each grew its
own copy of the same store (maintainability review 2026-11-09, problem 1: the third recurrence
of one shape is fixed at its root).  This module is that store, once:

    policy.<Kind.attribute> = (floor_key, {(index, race): (MonsterState, last shown turn)})

The attribute names are the owners' old ones, so a policy pickled before this module (the
town-arrival checkpoints, the recorded tests' fixtures) still loads into the same memory.

A monster is the game's own (index, race): the floor's monster list index the board reports
(MonsterState.index) with its race.  The window is the retreat veto's (UNSEEN_GAME_TURNS, the
hunt's redetect window, owner 2026-11-02 「1,000ゲームターン」): a hostile not shown for as long is
no longer where it was shown.  No new number.

What differs between the owners is a parameter here, not a copy: which hostiles are remembered
and which are gone (the callers' predicates), whether the window also ends an entry whose index
is shown on the board (``Kind.window_while_shown``), and whether an older pickled shape is read
(``Kind.group_turn``).  The readers call no predicate of theirs (the owner filters what
``remembered`` returns), so a town producer reaching them stays provably data
(scripts/town_work_data_proof.py: a call of a parameter is unproved).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from hengbot.breeder_stalemate import shows_kill
from hengbot.me_powers import HUNT_REDETECT_GAME_TURNS
from hengbot.model import game_distance
from hengbot.unseen_strike import message_text

UNSEEN_GAME_TURNS = HUNT_REDETECT_GAME_TURNS
# The game's shape-change lines, as (prefix, suffix) around the monster's name.
SHAPE_CHANGE_LINES = (("", "が変身した！"), ("突然", "が変身した。"), ("", "は変化した！"))


@dataclass(frozen=True)
class Kind:
    """One owner's memory.

    ``attribute``: the policy attribute holding it (the owner's old name, kept for pickles).
    ``window_while_shown``: the window ends an entry even while its index is on the board
    (else only an entry not shown expires; a shown one is judged by the owner's ``gone``).
    ``group_turn``: a policy pickled before this module may hold the group shape
    (floor_key, {(index, race): MonsterState}, turn), read as entries all with that turn."""
    attribute: str
    window_while_shown: bool = True
    group_turn: bool = False


def _one_turn_group(memory):
    """sleeper_loot_block's shape before this module: (floor_key, {key: MonsterState}, turn)."""
    if len(memory) == 3:
        floor, blockers, turn = memory
        return floor, {key: (monster, turn) for key, monster in blockers.items()}
    return memory[0], memory[1]


# The owners' memories.  Their predicates stay in the owners' modules.
SLEEPER_REACH = Kind("_sleeper_reach_memory")
# A group remembered together: every entry has the board that stored the group.
LOOT_BLOCK = Kind("_sleeper_loot_block", group_turn=True)
# An entry whose index is on the board with its race stays, however old its last sighting.
DISENCHANT = Kind("_disenchant_avoid_seen", window_while_shown=False)
# The floor's guardian a *Destruction* must not reach, judged at its last shown cell while out of
# detection by the walk toward a use only (destruction_use ``_walk_spared_positions``, owner
# 2026-11-25 answer (b)-4; the use itself reads the board): n1-c life-222 (Mountain 50F,
# 2026-11-25 13:21, loop-detected), the approach's verdict on its use cells flipped with
# 大鷲王『ソロンドール』 entering and leaving the telepathy's range.
KEPT_GUARDIAN = Kind("_kept_guardian_seen")
# The monsters T1 alone from contact, at their last shown cell (t1_spell_range: the deep
# all-detect shows them for one board, n1-c life-226, coordinator 2026-11-30).  Written wherever the
# tiers act; below 50F read only by the recall wait and the rest (supervisor 2026-12-20, n1-b
# life-463).
DEEP_T1 = Kind("_deep_t1_seen")
# The hostiles shown on the floor visit at their last shown cell: the good droppers (drop_hunt
# ``race_qualifies``) are the goals of the walk to a detected one, every one is company of the
# fight read at a goal (drop_seek, supervisor 2026-12-16).
DROP_SEEK = Kind("_drop_seek_seen")
KINDS = (SLEEPER_REACH, LOOT_BLOCK, DISENCHANT, KEPT_GUARDIAN, DEEP_T1, DROP_SEEK)
# The breeder quest's memory (breeder_quest re-exports it).
BREEDER_SEEN = Kind("_breeder_quest_seen")


@dataclass(frozen=True)
class Forgotten:
    """One memory a *Destruction* forgets: ``attribute`` on the policy, owned by ``module``,
    ``how``: ``kind`` (a Kind of this module: the entries within the circle),
    ``visit`` (the module's ``forget_floor_visit``: the whole floor-visit memory), or ``keys``
    (the module's ``forget_destroyed(policy, keys[, names])``: the deleted monsters)."""
    attribute: str
    module: str
    how: str


# Every memory of monsters (and the holds round them) the player's own *Destruction* touches:
# the one registry (owner 2026-11-15, maintainability review Q6 「全部から消す・標的は残す」, and the
# 2026-11-16 rule 「新しい状態は宣言簿に」).  scripts/cross_rule_lint.py fails when a monster memory
# of the source is missing here.
DESTRUCTION_FORGETS = (
    Forgotten("_sleeper_reach_memory", "monster_memory", "kind"),
    Forgotten("_sleeper_loot_block", "monster_memory", "kind"),
    Forgotten("_disenchant_avoid_seen", "monster_memory", "kind"),
    Forgotten("_breeder_quest_seen", "monster_memory", "kind"),
    Forgotten("_kept_guardian_seen", "monster_memory", "kind"),
    Forgotten("_deep_t1_seen", "monster_memory", "kind"),
    Forgotten("_drop_seek_seen", "monster_memory", "kind"),
    Forgotten("_immobile_summoner_memory", "summoner_wait", "visit"),
    Forgotten("_detected_hold_outwaited", "summoner_wait", "visit"),
    Forgotten("_immobile_threat_memory", "immobile_threat_memory", "visit"),
    Forgotten("_hunt_target_memory", "hunt_target", "visit"),
    Forgotten("_left_cells", "left_cells", "visit"),
    Forgotten("_pingpong_guard", "pingpong_guard", "visit"),
    Forgotten("_quest_target_search", "quest_target_search", "visit"),
    Forgotten("_proven_stops", "proven_stops", "visit"),
    Forgotten("_oneshot_breath_visit", "oneshot_breath", "keys"),
    Forgotten("_retreat_veto_life", "retreat_veto_life", "keys"),
    Forgotten("_summon_response_memory", "summon_response", "keys"),
    Forgotten("_threat_tier_memory", "threat_tier_memory", "keys"),
    Forgotten("_sensed_approach_memory", "threat_tiers", "keys"),
    Forgotten("_sent_away_t1", "sent_away_t1", "keys"),
    Forgotten("_deep_teleport_landing", "deep_teleport", "keys"),
    Forgotten("_blind_strike_monsters", "blind_strike", "keys"),
    Forgotten("_deep_t1_commit", "deep_t1_verdict", "keys"),
)
_KIND_BY_ATTRIBUTE = {kind.attribute: kind for kind in (*KINDS, BREEDER_SEEN)}


def entries(policy, snapshot, kind: Kind) -> dict:
    """{(index, race): (MonsterState, last shown turn)} remembered on this floor (a copy)."""
    memory = getattr(policy, kind.attribute, None)  # restored checkpoints may predate it
    if memory is not None and kind.group_turn:
        memory = _one_turn_group(memory)
    if memory is None or memory[0] != snapshot.floor_key:
        return {}
    return {**memory[1]}


def forget_floor(policy, kind: Kind) -> None:
    setattr(policy, kind.attribute, None)


def forget_within(policy, snapshot, centre, radius: int, spared: Callable) -> None:
    """Every owner's memory (``KINDS``): drop the hostiles whose last shown cell lies within
    ``radius`` of ``centre`` (the game's distance), but those ``spared(monster)`` keeps.

    The player's own *Destruction* deletes every monster in its circle without a line
    (spell-kind/spells-floor.cpp destroy_area: delete_monster), so a remembered cell inside it no
    longer holds the monster (destruction_use ``observe``, owner of the circle)."""
    for kind in KINDS:
        kept = {key: (monster, turn) for key, (monster, turn) in entries(policy, snapshot, kind).items()
                if game_distance(centre, monster.position) > radius or spared(monster)}
        if kept != entries(policy, snapshot, kind):
            put(policy, snapshot, kind, kept)


def forget_destroyed(policy, snapshot, centre, radius: int, spared: Callable,
                     keys=frozenset(), names=frozenset()) -> frozenset:
    """A *Destruction* flashed at ``centre``: every registered memory (``DESTRUCTION_FORGETS``)
    forgets what it deleted.  ``keys``/``names``: the deleted monsters known otherwise (the
    board it was used on); the kinds' own entries within ``radius`` but those ``spared``
    (a quest's target, a QUESTOR) are added to them.  Returns the keys forgotten."""
    from importlib import import_module

    deleted = set(keys)
    for row in DESTRUCTION_FORGETS:
        if row.how == "kind":
            kind = _KIND_BY_ATTRIBUTE[row.attribute]
            for key, (monster, _turn) in entries(policy, snapshot, kind).items():
                if game_distance(centre, monster.position) <= radius and not spared(monster):
                    deleted.add(key)
    deleted = frozenset(deleted)
    for row in DESTRUCTION_FORGETS:
        if row.how == "kind":
            kind = _KIND_BY_ATTRIBUTE[row.attribute]
            kept = {key: entry for key, entry in entries(policy, snapshot, kind).items()
                    if key not in deleted}
            if kept != entries(policy, snapshot, kind):
                put(policy, snapshot, kind, kept)
        elif row.how == "visit":
            import_module(f"hengbot.{row.module}").forget_floor_visit(policy)
        elif row.module == "summon_response":
            import_module("hengbot.summon_response").forget_destroyed(policy, deleted, names)
        else:
            import_module(f"hengbot.{row.module}").forget_destroyed(policy, deleted)
    return deleted


def put(policy, snapshot, kind: Kind, seen: dict) -> None:
    """Set this floor's entries to ``seen`` ({(index, race): (MonsterState, turn)})."""
    setattr(policy, kind.attribute, (snapshot.floor_key, seen))


def store(policy, snapshot, kind: Kind, monsters) -> None:
    """Remember exactly ``monsters`` at their cells on this board (what was remembered before
    is replaced)."""
    put(policy, snapshot, kind, {
        (monster.index, monster.race_id): (monster, snapshot.turn) for monster in monsters})


def expired(snapshot, turn: int) -> bool:
    """The window passed since the board of ``turn``."""
    return snapshot.turn - turn > UNSEEN_GAME_TURNS


def observe(policy, snapshot, kind: Kind, remember: Callable, gone: Callable) -> None:
    """Every board: forget the remembered hostiles that are gone, remember the new ones.

    In town or on the surface the memory is forgotten.  An entry ends after the window (also
    while shown when ``kind.window_while_shown``) or when ``gone(policy, snapshot, monster)``;
    then each of ``remember(policy, snapshot)`` is (re)remembered at its cell on this board."""
    if snapshot.in_town or snapshot.dungeon_level <= 0:
        forget_floor(policy, kind)
        return
    shown = {monster.index for monster in snapshot.visible_monsters}
    seen = {key: (monster, turn) for key, (monster, turn) in entries(policy, snapshot, kind).items()
            if not (expired(snapshot, turn)
                    and (kind.window_while_shown or key[0] not in shown))
            and not gone(policy, snapshot, monster)}
    for monster in remember(policy, snapshot):
        seen[(monster.index, monster.race_id)] = (monster, snapshot.turn)
    setattr(policy, kind.attribute, (snapshot.floor_key, seen))


def remembered(policy, snapshot, kind: Kind) -> list:
    """The remembered hostiles out of sight (their index not on the board), at their last
    shown cell with the distance from the player's cell."""
    shown = {monster.index for monster in snapshot.visible_monsters}
    here = snapshot.player.position
    return [replace(monster, distance=here.distance_to(monster.position))
            for (index, _race), (monster, _turn) in entries(policy, snapshot, kind).items()
            if index not in shown]


# Who a monster is and when it ended, for the owners that keep their own store (the retreat
# veto's life, retreat_veto_life; the never-moving monsters of the floor visit,
# immobile_threat_memory; the threat tiers' decided sides; the one-shot breath).  ``threat`` is
# retreat_veto_life.Threat (its name and the last board that showed it).

def _shows_shape_change(snapshot, name: str) -> bool:
    lines = {prefix + name + suffix for prefix, suffix in SHAPE_CHANGE_LINES}
    return any(message_text(message) in lines for message in snapshot.messages)


def shown_by_index(snapshot) -> dict:
    """The board's monsters (in view, or shown by a detection) by their floor list index."""
    return {monster.index: monster
            for monster in (*snapshot.visible_monsters, *snapshot.detected_monsters)}


def seen_or_ended(snapshot, key, threat, shown: dict, last_turn) -> bool | None:
    """False: shown on this board (its last sighting moves to this board).  True: it
    died or changed shape (its index shows another race, or its kill or shape-change
    line follows a board it was shown on).  None: not shown, and no line ended it.

    Shared with the never-moving monster memory (immobile_threat_memory), which keeps
    a monster not shown -- it cannot have left its cell."""
    index, race = key
    monster = shown.get(index)
    if monster is not None:
        if monster.race_id == race:
            threat.last_seen = snapshot.turn
            return False
        return True
    if threat.last_seen == last_turn and (
            shows_kill(snapshot, threat.name) or _shows_shape_change(snapshot, threat.name)):
        return True
    return None


def gone(snapshot, key, threat, shown: dict, last_turn) -> bool:
    """Died, changed shape, or not shown for UNSEEN_GAME_TURNS (the retreat veto's life and the
    decided side of the threat tiers, threat_tiers.observe).  At the window's turn already, as
    the veto always was (the store above ends an entry one turn later, ``expired``)."""
    ended = seen_or_ended(snapshot, key, threat, shown, last_turn)
    if ended is not None:
        return ended
    return snapshot.turn - threat.last_seen >= UNSEEN_GAME_TURNS


# Per-floor marks: (floor_key, frozenset({(index, race)})), the monsters an owner marked on this
# floor.  The status threats the survival rung latched (policy ``_status_threat_latch``) and the
# paralysers the 09-18 rung left (sleeper_reach_memory) are judged out of sight at their last
# shown cell in the memory above while marked.
STATUS_THREAT_LATCH = "_status_threat_latch"
PARALYSER_LEFT = "_paralyser_left"


def floor_marks(policy, snapshot, attribute: str):
    """The keys marked under ``attribute`` on this floor (empty on another floor)."""
    marks = getattr(policy, attribute, None)  # restored checkpoints may predate it
    return marks[1] if marks is not None and marks[0] == snapshot.floor_key else frozenset()


def marked(policy, snapshot, attribute: str, monster) -> bool:
    return (monster.index, monster.race_id) in floor_marks(policy, snapshot, attribute)


def mark(policy, snapshot, attribute: str, monsters) -> None:
    """Add ``monsters`` to this floor's marks (another floor's are dropped)."""
    setattr(policy, attribute, (snapshot.floor_key, floor_marks(policy, snapshot, attribute) | {
        (monster.index, monster.race_id) for monster in monsters}))
