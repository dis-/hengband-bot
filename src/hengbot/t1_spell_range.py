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
  a hostile T1 on its own from contact (threat_tiers ``alone_t1``) that can act (``can_act``):
  shown awake, or shown on this floor visit and not shown now (``DEEP_T1``, monster_memory's
  store and window) when it was last shown awake or its sleep can no longer be assumed
  (``sleep_holds``, below).  A monster shown asleep casts nothing (monster-processor.cpp:198
  ``awake_monster`` returns before any action while ``is_asleep``).
- the sum: its action count against the player (policy ``_monster_actions``, one player turn),
  each action a cast (``cast_p95``: the p95 of one spell attempt's damage after the player's
  resistances, the spell chosen as make_attack_spell does).
- the cells: a known cell is dangerous (``danger_at``) while the threats within
  ``SPELL_RANGE`` of it (the game's distance) together (``combined``) reach the current HP,
  leaving out a threat that
  *Destruction* reaches from that cell (destruction_use ``in_sure_radius`` 13 with the means in
  hand: the 11-10 removal stays allowed).  The dangerous cells join the shared avoid set every
  walk prices as lethal (policy ``_engagement_avoid_cells``): the explore takes another
  frontier, the approach walks only to a use cell, and with none left the rungs below answer as
  for any unreachable goal.  No line of sight is asked: an awake monster moves, and its last
  shown cell says nothing of its next line.
- together (coordinator 2026-12-01, ``combined``): the worst one alone, every action a cast at
  its p95 (``cast_sum``, the 2026-11-30 reading).  The recorded deaths of this class were one
  monster casting on its actions (n1-c life-226: one wyrm, 544 x 2 = 1088 against HP 843; n1-b
  life-423: one caster's rockets, 250 x 3 = 750 against HP 507).  Adding a second monster in any
  form refuses the owner's 2026-11-14 approach (「破壊または近寄って破壊を試みる」) on n1-c life-207
  60F 7824683, a dragon pit known by detection, 40 T1s none reaching HP 640 alone (worst 430):
  the top two sum to 860, and the p95 of all forty with each action casting on the game's draw
  (monster-processor.cpp:554 ``randint1(100) <= freq_spell``) is 2710.  Groups stay the threat
  tiers' (the 2026-11-13 group T1, threat_tiers ``_sensed_strong``).

When a sleep can no longer be assumed (coordinator 2026-12-01, on the game's sleep and wake rules,
C:/hengband/src): a sleeping monster's counter falls only in process_monsters_mtimed
(monster-status.cpp:114-170, once every 10 game turns), and only while the player is within
MAX_MONSTER_SENSING (100) of it and either within its sensing radius (``aaf``, the race's
``vision``, monster-status.cpp:122-126) or within MAX_PLAYER_SIGHT (20) with its grid in the
player's view (CAVE_VIEW, monster-status.cpp:129-131; floor-info.cpp:200 ``has_los_at``).
Elsewhere it is woken only by damage (monster-damage.cpp:123), the player's aggravation
(monster-processor.cpp:371-375, never worn: ability_sources, the search wears no curse), a shriek
or another aggravate_monsters (spells-sight.cpp:227-247, the stirring lines), or a spell that
wakes it by name (monster-status.cpp:178 and the like).  How far its counter has fallen when it is
first shown is not shown, so the first noticed noise may wake it: a T1 last shown asleep is read
as asleep only while, on every board since, the player stood outside that region and no such
line came (a line naming it, a shriek, a stirring).  A sleeper does not move, so its last shown
cell holds.

The memory below 50F (supervisor 2026-12-20, n1-b life-463: Golem Magic-Eater Lv36, max HP 541,
no telepathy, Angband 49F, died 2026-12-20 05:29:51 on bot-2efc0b0a6).  Detect Evil (3148334)
showed the unique 『ウートガルザ・ロキ』 (race 683: 40d100 FORCE_MAXHP = 4000, speed +10, 1_IN_3
HEAL / TELE_TO / S_KIN / BR_COLD; MonraceDefinitions.jsonc) asleep 8 cells off (the game's
distance) with its giants.
Its cold breath is min(4000 / 3, 1600) = 1333 (mspell-damage-calculator.cpp:95-100), 445 through
the cold resistance.  The detection lasts one board, and below 50F nothing remembered it: the bot
rested on that cell at HP 390 (3148341), read Recall, and the countdown's teleport was withheld on
every board (recall_wait_teleport ``withheld`` reads the board only) until the unseen Loke's
breath and its giants' blows killed it from HP 385.  The answer, refining the owner's 2026-11-15
「即死か射線の通る T1 だけ」 by counting the remembered monsters into 「即死」 and keeping the
owner's 2026-12-07 「眠っている敵も即死の計算に入れ続ける」:

- the memory (``DEEP_T1``) is written wherever the tiers act (``_remember_t1``), at every depth;
  the 50F+ rule set (``known_t1s`` and everything that reads it: the zone, the walks, the verdict,
  the approach) keeps reading it only on 50F+ (``deep_entries``), so far-off sleepers do not
  become 「今の脅威」 below 50F (owner 2026-12-18 「帰還があまりにも早くないか？」);
- the one reader of 「a T1 known on this floor visit, not on the board, and its danger at a
  cell」 is ``remembered_danger``: every remembered one, asleep or awake, read as ``danger_at``
  reads a cell (within SPELL_RANGE, each action a cast at its p95; the worst one; one
  *Destruction* removes is not counted; no line of sight asked, as above);
- it has two readers: the recall wait's teleport is not withheld when the danger at the player's
  cell reaches the HP (recall_wait_teleport ``withheld``, at every depth), and below 50F a rest
  or a wait in place is not sent on such a cell: the player steps out of those cells
  (``remembered_zone``) first (remembered_t1_wait ``after_ladder``).  On the rest's board
  (3148341) no known line led from Loke's cell to the player's, but Loke (vision 30) was 8 cells
  off: a rest there lets it wake and come.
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


def combined(policy, snapshot, found) -> int:
    """The danger of the threats ``found`` ((monster, cast_sum)) together before the player's next
    action (coordinator 2026-12-01, the module's docstring): the worst one alone, every action a
    cast at its p95 (``cast_sum``)."""
    return max((total for _monster, total in found), default=0)


def _remember_t1(policy, snapshot):
    """The shown hostiles T1 alone from contact, remembered wherever the tiers act (supervisor
    2026-12-20: at every depth, the module's docstring)."""
    from hengbot import threat_tiers  # import cycle
    if not threat_tiers.acts_here(policy, snapshot):
        return []
    return [monster for monster in monster_memory.shown_by_index(snapshot).values()
            if monster.hostile and threat_tiers.alone_t1(policy, snapshot, monster, contact=True)]


def gone_from_cell(policy, snapshot, monster) -> bool:
    shown = monster_memory.shown_by_index(snapshot).get(monster.index)
    if shown is not None:
        return shown.race_id != monster.race_id
    return (monster_memory.shows_kill(snapshot, monster.name)
            or policy._player_can_see_empty_cell(snapshot, monster.position, race_id=monster.race_id))


# The game's bounds of the sleep counter's fall (system/gamevalue.h:19-20).
MAX_PLAYER_SIGHT = 20
MAX_MONSTER_SENSING = 100


def _noise_heard(snapshot, monster) -> bool:
    """A line of this board that may have woken ``monster`` wherever it stands: one naming it
    (a hit, a waking), or a shriek or stirring (aggravate_monsters wakes all within 40,
    spells-sight.cpp:227)."""
    from hengbot.quest_find_exit import SHRIEK_MARKS  # import cycle
    return any(monster.name in message or any(mark in message for mark in SHRIEK_MARKS)
               for message in snapshot.messages)


def sleep_holds(policy, snapshot, monster) -> bool:
    """``monster``, remembered asleep at its last shown cell, cannot have woken on this board: the
    game lowers its sleep only inside the region of the module's docstring, and no line of this
    board may have woken it (``_noise_heard``)."""
    from hengbot import line_of_fire, threat_tiers  # import cycle
    if _noise_heard(snapshot, monster):
        return False
    distance = threat_tiers.sensing_distance(snapshot, monster)
    if distance >= MAX_MONSTER_SENSING:
        return True
    knowledge = policy._monrace_knowledge.get(monster.race_id)
    if knowledge is None or distance <= knowledge.vision:
        return False
    if distance > MAX_PLAYER_SIGHT:
        return True
    grid = snapshot.grid_at(monster.position)
    in_view = (grid.in_view if grid is not None and grid.known
               else line_of_fire.projectable(policy, snapshot, snapshot.player.position, monster.position))
    return not in_view


def _note_wakes(policy, snapshot) -> None:
    """The remembered sleepers not shown whose sleep no longer holds are remembered awake (their
    entry's ``asleep`` cleared; the turn they were last shown is kept)."""
    entries = monster_memory.entries(policy, snapshot, DEEP_T1)
    shown = monster_memory.shown_by_index(snapshot)
    woken = {key: (replace(monster, asleep=False), turn)
             for key, (monster, turn) in entries.items()
             if monster.asleep and key[0] not in shown and not sleep_holds(policy, snapshot, monster)}
    if woken:
        monster_memory.put(policy, snapshot, DEEP_T1, {**entries, **woken})


def can_act(policy, snapshot, monster) -> bool:
    """``monster`` (shown, or a ``DEEP_T1`` entry after ``_note_wakes``) may act against the
    player before the player's next action: not shown or remembered asleep (the module's
    docstring)."""
    return not monster.asleep


def known_t1s(policy, snapshot) -> list:
    """Every 50F+ T1 known on this floor visit (the module's docstring): the shown ones, and the
    remembered ones not shown at their last shown cell (``remembered``), each with its state
    (``can_act``)."""
    from hengbot import threat_tiers  # import cycle
    if not _range_rule_applies(policy, snapshot):
        return []
    shown = monster_memory.shown_by_index(snapshot)
    known = [monster for monster in shown.values()
             if monster.hostile and threat_tiers.alone_t1(policy, snapshot, monster, contact=True)]
    return known + remembered(policy, snapshot)


def deep_rules_apply(policy, snapshot) -> bool:
    """The 50F+ rule set reads the memory on this board (``_range_rule_applies``): the readers that
    act only where it does not (remembered_t1_wait) ask this."""
    return _range_rule_applies(policy, snapshot)


def deep_entries(policy, snapshot) -> dict:
    """The memory (``DEEP_T1``) as the 50F+ rule set reads it: the floor's entries on 50F+, none
    below (the module's docstring: below 50F only ``remembered_danger`` reads it)."""
    return monster_memory.entries(policy, snapshot, DEEP_T1) if _range_rule_applies(policy, snapshot) else {}


def remembered(policy, snapshot) -> list:
    """The T1s remembered on this floor visit and not on the board, at their last shown cell, asleep
    or awake: the one answer to 「a T1 known here but not shown now」 (``known_t1s`` on 50F+ and
    ``remembered_danger`` at every depth read it)."""
    shown = monster_memory.shown_by_index(snapshot)
    return [monster for (index, _race), (monster, _turn)
            in monster_memory.entries(policy, snapshot, DEEP_T1).items() if index not in shown]


def _remembered_threats(policy, snapshot) -> list:
    """(monster, cast sum) of every remembered T1 (``remembered``) whose casts hurt at all."""
    found = []
    for monster in remembered(policy, snapshot):
        total = cast_sum(policy, snapshot, monster)
        if total > 0:
            found.append((monster, total))
    return found


def remembered_danger(policy, snapshot, cell=None, *, found=None, removable=None) -> int:
    """The danger at ``cell`` (the player's by default) of the remembered T1s (``remembered``),
    asleep ones included (owner 2026-12-07: a sleeper stays in the 即死 sum), read as ``danger_at``
    reads a cell: no line of sight is asked (an awake monster moves, and a sleeper within its
    sensing wakes and comes; the module's docstring).  0 with none.  ``found``, ``removable``: the
    threats and the *Destruction* means already read on this board (``_remembered_threats``,
    ``danger_at``)."""
    if cell is None:
        cell = snapshot.player.position
    if found is None:
        found = _remembered_threats(policy, snapshot)
    return danger_at(policy, snapshot, cell, found, removable) if found else 0


def remembered_zone(policy, snapshot) -> frozenset:
    """The known cells where ``remembered_danger`` reaches the HP: the cells a rest or a wait in
    place is not sent on below 50F (remembered_t1_wait)."""
    from hengbot import destruction_use  # import cycle
    found = _remembered_threats(policy, snapshot)
    removable = destruction_use.means_in_hand(policy, snapshot)
    hp = snapshot.player.hp
    near = set()
    for monster, total in found:
        if total < hp:
            continue
        origin = monster.position
        for y in range(origin.y - SPELL_RANGE, origin.y + SPELL_RANGE + 1):
            for x in range(origin.x - SPELL_RANGE, origin.x + SPELL_RANGE + 1):
                cell = Position(y, x)
                if cell in snapshot.grids and game_distance(origin, cell) <= SPELL_RANGE:
                    near.add(cell)
    return frozenset(cell for cell in near
                     if remembered_danger(policy, snapshot, cell, found=found, removable=removable) >= hp)


def acting_t1s(policy, snapshot) -> list:
    """The known T1s that can act (``known_t1s`` and ``can_act``): the one set the zone, the walk
    to a use and the verdict of deep_t1_verdict read."""
    return [monster for monster in known_t1s(policy, snapshot) if can_act(policy, snapshot, monster)]


def threats(policy, snapshot) -> list:
    """(monster, cast sum) of every T1 that can act (``acting_t1s``) whose casts hurt at all."""
    found = []
    for monster in acting_t1s(policy, snapshot):
        total = cast_sum(policy, snapshot, monster)
        if total > 0:
            found.append((monster, total))
    return found


def danger_at(policy, snapshot, cell, found=None, removable=None) -> int:
    """The combined casts (``combined``) of the threats (``threats``) within ``SPELL_RANGE`` of
    ``cell``, but those *Destruction* removes from it (the module's docstring).  The one danger
    reading of a cell: the zone, and through it every walk, and deep_t1_verdict ask it."""
    from hengbot import destruction_use  # import cycle
    if found is None:
        found = threats(policy, snapshot)
    if removable is None:
        removable = destruction_use.means_in_hand(policy, snapshot)
    return combined(policy, snapshot, [
        (monster, total) for monster, total in found
        if game_distance(monster.position, cell) <= SPELL_RANGE
        and not (removable and destruction_use.in_sure_radius(snapshot, monster, centre=cell))])


def zone(policy, snapshot) -> set:
    """The known cells a walk keeps off: those whose ``danger_at`` reaches the HP (the player's
    own cell left out: it is stood on, not walked to)."""
    from hengbot import destruction_use  # import cycle
    found = threats(policy, snapshot)
    if not found:
        return set()
    removable = destruction_use.means_in_hand(policy, snapshot)
    here = snapshot.player.position
    hp = snapshot.player.hp
    near = set()
    for monster, _total in found:
        origin = monster.position
        for y in range(origin.y - SPELL_RANGE, origin.y + SPELL_RANGE + 1):
            for x in range(origin.x - SPELL_RANGE, origin.x + SPELL_RANGE + 1):
                cell = Position(y, x)
                if (cell != here and cell in snapshot.grids
                        and game_distance(origin, cell) <= SPELL_RANGE):
                    near.add(cell)
    return {cell for cell in near if danger_at(policy, snapshot, cell, found, removable) >= hp}


def refresh_zone(policy, snapshot) -> None:
    """Every decision: remember the shown T1s, and put the zone in the shared avoid set in place
    of the last board's (another owner's cells stay)."""
    monster_memory.observe(policy, snapshot, DEEP_T1, _remember_t1, gone_from_cell)
    _note_wakes(policy, snapshot)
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
