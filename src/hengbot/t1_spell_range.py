"""No step into the spell range of a T1 whose casts on the next monster turns reach the HP.

n1-c life-226 (Zombie Magic-Eater CL38, HP 843, speed -1 permanent +10 hasted = 119, Angband 84F,
2026-11-30 07:17:27): the deep all-detect (me_powers ``deep-monsters-undetected``, 4952380) showed
13 monsters that are T1 from contact, among them グレート・ヘル・ワイアーム (race 1193: L66, speed
+15, 115d50 FORCE_MAXHP = 5750, 1_IN_3 BLIND / CONF / SCARE / BR_FIRE, MonraceDefinitions.jsonc)
asleep 38 cells off.  No known way led within *Destruction*'s sure radius of any of them, so the
sensed approach owned the boards without a step and the explore walked (owner 2026-11-10
「積極的に*破壊*で消しにいく」, supervisor 2026-11-22 approach-pending, n1-b life-413: kept).  The
next board showed none of them (a detection lasts one board), and the explore went west into the
unknown corridor toward the wyrm; on 4952501 it was awake 19 cells off and the step '7' put the
player 18 off, inside the game's spell range (angband-system.cpp:45-48 ``get_max_range`` 18;
mspell-attack.cpp:320 no spell beyond it).  Two fire breaths came before the next board:
min(5750 / 3, 1600) = 1600 (mspell-damage-calculator.cpp:97-100), through the fire resistance
(100 + 2) / 3 = 34% (player-status-resist.cpp:147-149) 544 each, 544 x 2 = 1088 >= 843.  The
board's own 即死 sum was 794: at 19 cells the projection reads the first action as a move.

The answer (coordinator 2026-11-30, under the owner's 2026-11-26 leave to change in-game choices;
the 11-22 approach-pending is kept and narrowed only by this destination check):

- the threats: on 50F+ (deep_admission ``DEEP_FLOOR_DEPTH``, the rows of the deep detection),
  a hostile T1 on its own from contact (threat_tiers ``alone_t1``) that is shown awake, or that
  was shown on this floor visit and is not shown now (``DEEP_T1``, monster_memory's store and
  window; its state is unknown, so it is read as able to cast).  A monster shown asleep is read
  as today (no change).
- the sum: its action count against the player (policy ``_monster_actions``, one player turn),
  each action a cast (``cast_p95``: the p95 of one spell attempt's damage after the player's
  resistances, the spell chosen as make_attack_spell does).
- the cells: every known cell within ``SPELL_RANGE`` of it (the game's distance) while the sum is
  at least the current HP, but the cells from which *Destruction* reaches it
  (destruction_use ``in_sure_radius`` 13 with the means in hand: the 11-10 removal stays
  allowed), join the shared avoid set every walk prices as lethal (policy
  ``_engagement_avoid_cells``): the explore takes another frontier, the approach walks only to a
  use cell, and with none left the rungs below answer as for any unreachable goal.
"""
from __future__ import annotations

from dataclasses import replace

from hengbot import ability_sources, monster_memory
from hengbot.deep_admission import DEEP_FLOOR_DEPTH
from hengbot.model import Position, game_distance
from hengbot.monster_ranged_evaluator import (
    SpellSelectionContext,
    _distribution_percentile,
    ability_selection_probabilities,
    ranged_action_distribution,
)
from hengbot.policy_constants import MONSTER_SPELL_MAX_RANGE, ExplorationPathOutcome
from hengbot.threat_projection import adjusted_speed

# The game's spell range (angband-system.cpp:45-48 get_max_range, 18 off the arena;
# mspell-attack.cpp:320: a monster beyond it casts nothing at the player).
SPELL_RANGE = MONSTER_SPELL_MAX_RANGE
# The percentile of one cast read (the projections' p95, threat_tiers design 3.1).
CAST_PERCENTILE = 95
# A cast is attempted on every action counted (monster-processor.cpp:554 attempts a spell on
# randint1(100) <= freq_spell; here every counted action is read as one).
EVERY_ACTION = 100
CELLS = "_t1_spell_range_cells"
DEEP_T1 = monster_memory.DEEP_T1


def _range_rule_applies(policy, snapshot) -> bool:
    from hengbot import threat_tiers  # import cycle
    return snapshot.dungeon_level >= DEEP_FLOOR_DEPTH and threat_tiers.acts_here(policy, snapshot)


def cast_p95(policy, snapshot, monster) -> int:
    """The p95 damage of one spell attempt of ``monster`` at the player (0 without knowledge)."""
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is None or not knowledge.abilities:
        return 0
    casting = replace(knowledge, spell_frequency=EVERY_ACTION)
    distance = max(1, min(SPELL_RANGE, game_distance(monster.position, snapshot.player.position)))
    selection = ability_selection_probabilities(casting, SpellSelectionContext(distance=distance))
    per_action, _floor = ranged_action_distribution(
        casting, selection_probabilities=selection,
        flags=ability_sources.held_ability_flags(snapshot.player), player_hp=snapshot.player.hp,
        blind=snapshot.player.blind, saving_skill=snapshot.player.saving_skill or 0,
        monster_hp=monster.hp)
    return _distribution_percentile(per_action, CAST_PERCENTILE) if per_action else 0


def cast_sum(policy, snapshot, monster) -> int:
    """Every action ``monster`` takes before the player's next one, each a cast at its p95."""
    actions = policy._monster_actions(adjusted_speed(monster), snapshot.player.speed, 1)
    return actions * cast_p95(policy, snapshot, monster)


def _remember_t1(policy, snapshot):
    from hengbot import threat_tiers  # import cycle
    if not _range_rule_applies(policy, snapshot):
        return []
    return [monster for monster in monster_memory.shown_by_index(snapshot).values()
            if monster.hostile and threat_tiers.alone_t1(policy, snapshot, monster, contact=True)]


def _t1_gone(policy, snapshot, monster) -> bool:
    shown = monster_memory.shown_by_index(snapshot).get(monster.index)
    if shown is not None:
        return shown.race_id != monster.race_id
    return (monster_memory.shows_kill(snapshot, monster.name)
            or policy._player_can_see_empty_cell(snapshot, monster.position, race_id=monster.race_id))


def threats(policy, snapshot) -> list:
    """(monster, cast sum) of every threat whose sum reaches the current HP (the module's
    docstring: shown awake T1s, and the remembered ones not shown)."""
    from hengbot import threat_tiers  # import cycle
    if not _range_rule_applies(policy, snapshot):
        return []
    shown = monster_memory.shown_by_index(snapshot)
    candidates = [monster for monster in shown.values()
                  if monster.hostile and not monster.asleep
                  and threat_tiers.alone_t1(policy, snapshot, monster, contact=True)]
    candidates += [monster for (index, _race), (monster, _turn)
                   in monster_memory.entries(policy, snapshot, DEEP_T1).items() if index not in shown]
    found = []
    for monster in candidates:
        total = cast_sum(policy, snapshot, monster)
        if total >= snapshot.player.hp:
            found.append((monster, total))
    return found


def zone(policy, snapshot) -> set:
    """The known cells a walk keeps off (the module's docstring)."""
    from hengbot import destruction_use  # import cycle
    removable = destruction_use.means_in_hand(policy, snapshot)
    here = snapshot.player.position
    cells = set()
    for monster, _total in threats(policy, snapshot):
        origin = monster.position
        for y in range(origin.y - SPELL_RANGE, origin.y + SPELL_RANGE + 1):
            for x in range(origin.x - SPELL_RANGE, origin.x + SPELL_RANGE + 1):
                cell = Position(y, x)
                if (cell == here or cell not in snapshot.grids
                        or game_distance(origin, cell) > SPELL_RANGE):
                    continue
                if removable and destruction_use.in_sure_radius(snapshot, monster, centre=cell):
                    continue
                cells.add(cell)
    return cells


def refresh_zone(policy, snapshot) -> None:
    """Every decision: remember the shown T1s, and put the zone in the shared avoid set in place
    of the last board's (another owner's cells stay)."""
    monster_memory.observe(policy, snapshot, DEEP_T1, _remember_t1, _t1_gone)
    previous = getattr(policy, CELLS, None) or set()
    if previous:
        policy._engagement_avoid_cells -= (
            previous - policy._engagement_owned_avoid_cells - policy._warning_refused_cells
            - (getattr(policy, "_paralyzer_avoid_cells", None) or set()))
    cells = zone(policy, snapshot)
    setattr(policy, CELLS, cells)
    if not cells:
        return
    policy._engagement_avoid_cells |= cells
    if any(step in cells for step in policy._explore_path):
        policy._clear_explore_path(ExplorationPathOutcome.INVALIDATE)


def in_zone(policy, snapshot, cell) -> bool:
    """``cell`` is in this board's zone (``refresh_zone``)."""
    return cell in (getattr(policy, CELLS, None) or set())
