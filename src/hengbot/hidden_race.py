"""A monster shown as 『あやしい影』 (Shadower) is read as the worst race it can be at the depth.

The game (C:/hengband/src):

- ``place_specific_monster`` (monster-floor/monster-generator.cpp:216) gives any placement without
  PM_NO_KAGE a 1 in 333 chance of PM_KAGE; ``place_monster_one`` (one-monster-placer.cpp:239-264)
  drops it for a UNIQUE, a NAZGUL or a race below level 10, and otherwise keeps the real race in
  ``r_idx`` and shows ``ap_r_idx = MonraceId::KAGE`` (id 964, lib/edit/MonraceDefinitions.jsonc:
  flags ["KAGE"], 1d1 HP, speed +0, no blows, no spells).  Summons other than the dead-unique
  ones may be shadowers too (monster-summon.cpp:62).
- Everything the player sees is the apparent race: the name, the symbol, the lore, and the bot
  output (src/bot/bot-json-output.cpp ``make_visible_monster_json``: ``race_id`` is the apparent
  race and ``level`` is null for a kage).  The real race acts: its blows, its spells and its HP
  (a rocket is min(current HP / 4, 800), mspell-damage-calculator.cpp:82).  Probing reveals it
  (spell-kind/spells-sight.cpp:374).
- The real race is drawn by ``get_mon_num`` at the floor's monster level plus, for the
  "occasional nasty monster", up to NASTY_LEVEL_BONUS levels (monster/monster-list.cpp:
  ``max_depth_nasty_monster`` 25, reached 75 game days after a depth-dependent base date).

The bot read race 964 literally: a 1 HP, speed +0 monster without attacks, tier T3 with
``free_damage`` 1.  n1-b life-424 (2026-12-01, Angband 88F) meleed one for six monster turns while
it hit back for 22-45 a turn, and died to its rocket (the real race: サイバーデーモン, 7070 HP,
rocket 800, 400 through shard resistance, against 313 HP).

The answer (one place: ``model.parse_snapshot`` reads every visible and detected monster's race
through ``reading_race``): a race that hides the real one (its definition carries
HIDDEN_RACE_FLAG) is read as the worst candidate at the floor's depth -- the non-unique,
non-Nazgul races of level MIN_LEVEL to depth + NASTY_LEVEL_BONUS, ranked by the most damage one
action can do (``max_melee_damage`` or ``max_ranged_damage``, the threat model's per-race bound)
times the actions it takes at its speed, then by HP.  The name stays the apparent one; only the
static race data of the reading changes.  Fair play: the bot uses no hidden data, only the
generation rules and the race table every player can read.
"""

from __future__ import annotations

from typing import Mapping

from hengbot.monrace_knowledge import MonraceKnowledge

# MonraceDefinitions.jsonc flags of the apparent race a shadower shows (MonsterMiscType::KAGE).
HIDDEN_RACE_FLAG = "KAGE"
# one-monster-placer.cpp:239: PM_KAGE is reset for these kinds and below this level.
EXCLUDED_KIND_FLAGS = frozenset({"UNIQUE", "NAZGUL"})
MIN_LEVEL = 10
# monster-list.cpp get_mon_num: max_depth_nasty_monster (the nasty monster's level bonus cap).
NASTY_LEVEL_BONUS = 25
# monster-list.cpp get_mon_num: max_level is capped at MAX_DEPTH - 1.
MAX_LEVEL = 127

_CACHE: dict[tuple[int, int], tuple[Mapping[int, MonraceKnowledge], int | None]] = {}
_CACHE_LIMIT = 256


def hides_race(knowledge: MonraceKnowledge | None) -> bool:
    """Whether ``knowledge`` is an apparent race that hides the real one."""
    return knowledge is not None and HIDDEN_RACE_FLAG in knowledge.flags


def shadower_candidates(knowledge_by_id: Mapping[int, MonraceKnowledge], depth: int) -> list[int]:
    """The race ids a shadower at ``depth`` can really be (see the module docstring)."""
    top = min(MAX_LEVEL, max(0, depth) + NASTY_LEVEL_BONUS)
    return [race_id for race_id, knowledge in knowledge_by_id.items()
            if not hides_race(knowledge) and not (EXCLUDED_KIND_FLAGS & knowledge.flags)
            and MIN_LEVEL <= knowledge.level <= top]


def shadower_rank(knowledge: MonraceKnowledge) -> tuple[int, int, int]:
    """The ranking of a candidate: one action's most damage times its actions, then HP, speed."""
    # model imports this module and policy_constants imports model: read the table at call time.
    from hengbot.policy_constants import speed_energy

    worst_action = max(knowledge.max_melee_damage, knowledge.max_ranged_damage)
    return (worst_action * speed_energy(knowledge.speed), knowledge.max_hp, knowledge.speed)


def worst_race(knowledge_by_id: Mapping[int, MonraceKnowledge], depth: int) -> int | None:
    """The race id a shadower at ``depth`` is read as; None without a candidate."""
    key = (id(knowledge_by_id), depth)
    cached = _CACHE.get(key)
    if cached is not None and cached[0] is knowledge_by_id:
        return cached[1]
    pool = shadower_candidates(knowledge_by_id, depth)
    # The lowest id breaks a tie, so the reading does not depend on the table's order.
    answer = max(pool, key=lambda race_id: (shadower_rank(knowledge_by_id[race_id]), -race_id),
                 default=None)
    if len(_CACHE) >= _CACHE_LIMIT:
        _CACHE.clear()
    _CACHE[key] = (knowledge_by_id, answer)
    return answer


def reading_race(knowledge_by_id: Mapping[int, MonraceKnowledge], race_id: int, depth: int) -> int:
    """The race id the bot reads a monster shown as ``race_id`` by, at ``depth``."""
    if not hides_race(knowledge_by_id.get(race_id)):
        return race_id
    worst = worst_race(knowledge_by_id, depth)
    return race_id if worst is None else worst
