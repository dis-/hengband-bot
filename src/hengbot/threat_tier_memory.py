"""Threat tiers: the decided side of the engagement (owner 2026-11-08 「境に余裕を持たせる」).

Split out of ``threat_tiers`` (maintainability review 2026-11-09, step 4): the per-floor-visit
memory of each monster's decided tier and side (``TierMemory``, ``Decided``), its forgetting
(``observe``) and the hold (``held_tier``, ``decided``).  ``threat_tiers`` re-exports every
name here.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace

from hengbot import monster_memory, retreat_veto_life
from hengbot.threat_projection import T1, T2, T3, Assessment, SupplyPlan


# ---------------------------------------------------------------- the decided side (owner 2026-11-08)
#
# Owner 2026-11-08 (the bear pack: T2 by about 3 HP, left when seen and walked back to when hidden;
# the HP moved the reading across the T3/T2 boundary as well), answer 「境に余裕を持たせる」: once a
# monster's tier is decided, small changes of the HP or of the estimates do not flip it; fight or
# leave stays on the side decided first.
#
# The memory is per floor visit and per monster (the game's list index with its race, as
# retreat_veto_life): the decided tier, the side, the margins of the deciding reading and the
# monster's speed then.  A later reading of the engagement moves the tier only across a boundary
# it passes by the band, the reading's own reserve (D7 「余裕は最大HPの1割と、95%被害のうち大きい
# 方」, the margin the design already keeps between a plan and the HP): T3/T2 at ``free_margin``,
# T2/T1 at ``supply_margin``.  No new number.  Taken as read instead (the hard overrides): the
# 1-turn 即死 (3.1) and the stop conditions of the committed fight (D4); a monster new to the
# engagement, or faster than when decided, lets a worse reading through without the band (a
# stronger engagement, not an estimate's drift); a new floor visit forgets everything.  A better
# reading is taken only while every remembered monster of the deciding engagement is in this one:
# a pack mate out of sight keeps its side, so the visible part of a pack decided "leave" is not
# fought alone.  A monster that died, changed shape or was not shown for
# retreat_veto_life.UNSEEN_GAME_TURNS is forgotten (``observe``), as its retreat's veto is.
#
# The leave side reaches routing through the existing retreat veto: the flee rung claims the cell
# it leaves for the monsters it fled (policy ``_claim_engagement_avoid_cells``), so seek-loot and
# exploration do not walk back while the pack is remembered; a side that turns to fight lifts
# that veto (``retreat_veto_life.release``).

TIER_MEMORY = "_threat_tier_memory"
TIER_ORDER = (T1, T2, T3)            # worst first
TIER_RANK = {tier: rank for rank, tier in enumerate(TIER_ORDER)}


@dataclass
class Decided:
    tier: str
    leave: bool                       # the side: T1, or T2 with no selected target
    free_margin: float | None         # the deciding reading's margins and band (telemetry)
    supply_margin: float | None
    reserve: int
    speed: int                        # adjusted_speed when decided
    group: frozenset                  # the deciding engagement's (index, race) keys
    threat: retreat_veto_life.Threat  # name and the last board that showed it (``observe``)
    worsens: bool = False             # left as a time-worsening monster (``_worsens_leave``)


@dataclass
class TierMemory:
    floor: tuple
    decided: dict = field(default_factory=dict)  # (index, race) -> Decided
    last_turn: int | None = None                 # the previous observed board
    # [(turn, HP, position)] of the last boards; not compared (a policy pickled before it has none)
    hp_history: list = field(default_factory=list, compare=False)


# The projection's check against what the boards show (owner 2026-11-12 「物資の使用は生存判定に
# 任せる。HPが減ったなら使うべきは回復テレポート破壊だったのではないのか？」): the HP lost over the
# last MISSED_TURNS player turns against the projection over as many turns (the threat
# prediction's own 3-turn window, THREAT_TURNS).
MISSED_TURNS = 3
HP_HISTORY = MISSED_TURNS + 1


# Pickle compatibility: policy checkpoints hold a TierMemory of Decided entries
# (``policy._threat_tier_memory``) under ``hengbot.threat_tiers``, where these classes were
# defined before the split.  They keep that path, which ``threat_tiers`` re-exports, so old and
# new checkpoints load either way (tests.test_threat_tier_memory_pickle_1109).
TierMemory.__module__ = Decided.__module__ = "hengbot.threat_tiers"


def _tier_memory(policy, snapshot) -> TierMemory:
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        memory = TierMemory(snapshot.floor_key)
        setattr(policy, TIER_MEMORY, memory)
    return memory


def observe(policy, snapshot) -> None:
    """Forget the decided sides of the monsters that are gone (once per board, before the
    routes, as ``retreat_veto_life.observe``)."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.last_turn == snapshot.turn:
        return
    if memory.floor != snapshot.floor_key:
        setattr(policy, TIER_MEMORY, None)
        return
    shown = monster_memory.shown_by_index(snapshot)
    for key, entry in list(memory.decided.items()):
        if monster_memory.gone(snapshot, key, entry.threat, shown, memory.last_turn):
            del memory.decided[key]
    memory.last_turn = snapshot.turn
    history = getattr(memory, "hp_history", None)
    if history is None:  # a policy pickled before the history
        history = memory.hp_history = []
    here = snapshot.player.position
    if history and history[-1][2].distance_to(here) > 1:
        history.clear()  # relocated (a teleport, a trap door's landing): another engagement
    history.append((snapshot.turn, snapshot.player.hp, here))
    del history[:-HP_HISTORY]


def observed_loss(policy, snapshot) -> int | None:
    """The HP lost over the last MISSED_TURNS boards of this floor visit (a heal counts as no
    loss; a relocation starts the count over), or None while fewer boards are known."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return None
    history = getattr(memory, "hp_history", None) or []
    if len(history) < HP_HISTORY or history[-1][0] != snapshot.turn:
        return None
    return sum(max(0, before[1] - after[1]) for before, after in zip(history, history[1:]))


def forget_floor_visit(policy) -> None:
    setattr(policy, TIER_MEMORY, None)


def engagement_reading(policy, snapshot, hostiles) -> bool:
    """A reading of the engagement itself: it holds every strategic hostile in view, and no
    monster out of view that is asleep.  A part of it (one monster on a beam's line,
    ``me_powers``) is a question about that part, not the decision; it neither reads nor writes
    the decided side.  Nor does a set wider than the engagement: the engagement holds the
    detected monsters out of view only while awake (design 3, threat_projection ``engagement``),
    and a set with a sleeper out of view is a question about the whole floor (deep_t1_verdict
    ``walk_on`` reads every hostile sighted or detected, policy ``_perceived_hostiles``).

    n1-c life-232 (zombie Magic-Eater Lv49, HP 909-953, Angband 85-95F, 2026-12-08): on the board
    after each all-detect every awake monster detected on the floor was decided T1 and "leave" as
    one group while the engagement itself read T3 (the decision rows' ``threat_tiers``):
    虚弱なイーク (race 1395, L1, 1d6 HP) and 22 more of a yeek nest at 90F, 黒豹 at 90F, three
    ハーフオーク at 85F, five 見習レンジャー at 95F; n1-d life-004 オークの弩弓隊 and ブラック・オーク
    at 90F.  Shown alone on a later board, each was still held T1 (its group's mates out of view,
    ``held_tier``), so ``leave_due`` left it.  The sleepers of those boards are not recorded; the
    recreation (tests/test_tier_hold_sleeper_1208.py) puts a sleeping Amberite out of view in the
    set, which reads T1 whatever its distance (amberite_curse ``t1_amberites``)."""
    indices = {monster.index for monster in hostiles}
    if not indices:
        return False
    in_view = {monster.index for monster in policy._strategic_hostiles(snapshot)}
    return in_view <= indices and not any(
        monster.asleep and monster.index not in in_view for monster in hostiles)


def _past(margin: float | None) -> float:
    return float("-inf") if margin is None else margin


def held_tier(held: str, raw: Assessment, *, worse_as_read: bool, mates_in_view: bool) -> str:
    """The tier after the reading ``raw`` of an engagement decided ``held``: each boundary
    between them is crossed only when the reading is past it by the band (``raw.reserve``).

    The T3 band lies on the side the projection survives (owner 2026-11-12 「死なない側に置き
    直す」: 「T3 に入るのは見積りの余裕が予備（最大HPの1割か次の1手の最大）以上ある時だけ。出るのは
    余裕が0を切った時。固定の幅は保ったまま、見積りで死ぬ側では T3 を続けない。」): T3 is entered
    at a free margin of the reserve (``t3_entered``) and left once the margin is below 0."""
    band = raw.reserve
    if TIER_RANK[raw.tier] < TIER_RANK[held]:
        if worse_as_read:
            return raw.tier
        tier = held
        if tier == T3 and _past(raw.free_margin) < 0:
            tier = T2
        if tier == T2 and raw.tier == T1 and -_past(raw.supply_margin) >= band:
            tier = T1
        return tier
    if raw.tier == held or not mates_in_view:
        return held
    tier = held
    if tier == T1 and _past(raw.supply_margin) >= band:
        tier = T2
    if tier == T2 and raw.tier == T3 and _past(raw.free_margin) >= band:
        tier = T3
    return tier


def t3_entered(raw: Assessment) -> bool:
    """A T3 reading enters T3: its free margin is at least the reserve (``held_tier``)."""
    return raw.tier == T3 and _past(raw.free_margin) >= raw.reserve


def _as_held(raw: Assessment, tier: str) -> Assessment:
    """``raw`` with the held ``tier``.  A T2 held over a T3 reading spends nothing: its plan is
    the free win (no supply is drunk or read for a fight the free attacks win)."""
    plan = raw.supply_plan
    if tier == T2 and raw.tier == T3:
        plan = SupplyPlan(categories=(), turns=raw.free_turns or 0,
                          incoming=raw.free_incoming or 0, capacity=0, reserve=raw.reserve)
    return replace(raw, tier=tier, raw_tier=raw.tier, supply_plan=plan)


def worsens_left(policy, snapshot, hostiles) -> bool:
    """One of ``hostiles`` is remembered as left for worsening with time (``_worsens_leave``)."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return False
    return any(getattr(memory.decided.get((monster.index, monster.race_id)), "worsens", False)
               for monster in hostiles)


def leave_side(policy, snapshot, monster) -> bool | None:
    """The decided side of ``monster`` (``Decided.leave``: T1, or T2 with no selected target, or
    left as worsening with time), else None (no reading of it on this floor visit).  Reads,
    never writes.  Owner 2026-11-17 (the n1-c life-216 question on 「T3 なのに強い敵」): the
    11-07 rule 「眠っていても強い敵（勝てない・脅威が高い）からは離れる」 reads "strong" from this
    side 「脅威度の段で読む」 (policy ``_kept_away_melee``)."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return None
    entry = memory.decided.get((monster.index, monster.race_id))
    return None if entry is None else entry.leave


def decided_sides(policy, snapshot, hostiles) -> list:
    """The remembered sides of ``hostiles`` (telemetry: reads, never writes)."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is None or memory.floor != snapshot.floor_key:
        return []
    return [{"index": monster.index, "tier": entry.tier, "leave": entry.leave}
            for monster in hostiles
            if (entry := memory.decided.get((monster.index, monster.race_id))) is not None]


def forget_destroyed(policy, keys) -> None:
    """The monsters a *Destruction* deleted (``keys``: (index, race)) leave this memory
    (owner 2026-11-15, maintainability review Q6 「全部から消す」; monster_memory
    ``DESTRUCTION_FORGETS``)."""
    memory = getattr(policy, TIER_MEMORY, None)
    if memory is not None and memory.decided:
        memory.decided = {key: decided for key, decided in memory.decided.items() if key not in keys}
