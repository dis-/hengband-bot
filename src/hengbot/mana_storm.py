"""The Mana Storm finale's figures: the one owner of its numbers (finale_style ``SPELL``).

Owner 2026-12-16 (verbatim): 「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすい
ことが多い。最終戦用の準備をしておいて」.  Supervisor 2026-12-16 (chaos-finale-mana-storm-1216):
every number of that plan comes from the game's formulas, here, and the town side (spell_finale)
and the later battle read them from here.

* The attack: realm-chaos.cpp:468-470 ``fire_ball(MANA, dir, 300 + plev * 4, rad 4)``: 480 at
  Lv45, 500 at Lv50.  The ball centred on the target deals it whole (effect-monster-switcher.cpp:
  MANA is ``effect_monster_nothing``: no race resists it); REFLECTING turns bolts only, so both
  targets take it.  The spell: SpellDefinitions.jsonc CHAOS 29 (learn level 45, mana 58,
  difficulty 85), the fourth book [ハルマゲドン大全] (realm_spells ``CHAOS_SPELLS``).
* Failure: realm_spells ``spell_chance`` (spell-info.cpp:144-247).  Mana: realm_spells
  ``need_mana`` (mod_need_mana).  The proficiency (player-skill.cpp:71-110, the first realm's
  gains 60 / 8 / 2 / 1): +60 a cast below 900 anywhere; +8 to 1200 only on a floor deeper than 4F
  and within 10 levels of the character's; +2 to EXPERT (1400) only where floor + 5 passes both the
  character's level and 45; +1 to MASTER (1600) only deeper than 45F.
* Maximum MP (player-status.cpp:674-880 update_max_mana for the Chaos Warrior):
  ``adj_mag_mana[INT] * (lev - 2 + 1 + 3) / 4 + 1``, plus the race's INT adjustment / 20 of it, a
  quarter off with gloves that cumber spells (none of FREE_ACT, DEC_MANA, EASY_SPELL, a positive
  MAGIC_MASTERY or DEX), and ``msp * (weight - 450) / 1200`` off above the armour weight limit (the
  body, head, cloak, gloves and boots, a non-sword hand's weight, a sword's / 5).  The board's
  ``max_mp`` is this already; ``max_mana`` projects it (n1-a life-550 Lv40 INT 18/169 Amberite:
  278, the recorded board).
* Restore Mana (spells-status.cpp:487-494): the whole MP for a caster.
* The targets regenerate (hp-mp-regenerator.cpp:165-189, the melee design memo's section 1):
  1/100 of the maximum HP each 100 game turns, twice with REGENERATE (both have it).
* The Restore Mana collected: the DEVICE plan's margin (restore_mana_target ``TARGET_HP_SHARE``
  1.5 of the remaining targets' HP, owner 2026-11-20) over the net damage of one full MP: its
  casts at the success rate, less the target's regeneration over those casts and the quaff.  The
  carry is the plan itself (``STORM_CARRY_FACTOR`` 1, coordinator 2026-12-30), not the DEVICE
  plan's double: n1-a life-550's four 100F fights (finale-fights.jsonl, 2026-12-28..30) ended on
  the teleport reserve after 5, 5, 7 and 9 Restore Mana (the 99F kill took 13), while the double
  (46 against 39 owned)
  held the character in town and on funds dives for 9 hours and ten Black Market laps that
  bought none.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from hengbot import caster_mana, realm_spells
from hengbot.policy_constants import speed_energy
from hengbot.restore_mana_target import TARGET_HP_SHARE, killed

# The Mana Storm's carry over its plan (the module text: the plan itself).
STORM_CARRY_FACTOR = 1

SPELL_ID = realm_spells.CHAOS_MANA_STORM
SPELL = realm_spells.realm_spell(realm_spells.REALM_CHAOS, SPELL_ID)
BOOK = SPELL.book                     # 3: [ハルマゲドン大全]
LEARN_LEVEL = realm_spells.derived(SPELL)[0]   # 45 (aptitude 0)
BASE_MANA = realm_spells.derived(SPELL)[1]     # 58
DAMAGE_BASE, DAMAGE_PER_LEVEL, RADIUS = 300, 4, 4   # realm-chaos.cpp:469-470

# update_max_mana for the Chaos Warrior (ClassMagicDefinitions.jsonc CHAOS_WARRIOR:
# first_spell_level 2, armour_weight_limit 450; player-status.cpp the 1200 divisor).
ADJ_MAG_MANA = (0, 0, 0, 0, 0, 1, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10, 11, 11, 12, 12, 13, 14, 15, 16,
                17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30)  # player-status-table.cpp:88
FIRST_SPELL_LEVEL = 2
ARMOUR_WEIGHT_LIMIT = 450
ARMOUR_WEIGHT_DIVISOR = 1200
RACE_ADJ_DIVISOR = 20
AMBERITE_INT_ADJ = 2                  # race-info-table.cpp:151 (n1-a's race)

# The targets (lib/edit/quests 008_Oberon, 009_SerpentOfChaos; FORCE_MAXHP 99d111 and 200d150),
# both REGENERATE (MonraceDefinitions 860, 862).
TARGET_HP = {860: 10989, 862: 30000}
REGEN_PER_100_GAME_TURNS = 2 / 100    # REGENERATE: twice 1/100 of the maximum HP
GAME_TURNS_PER_ENERGY = 100           # one player action is 100 energy
FINALE_SPEED = 135                    # the finale's +25 speed gate (policy_constants)

# The stat index (adj tables' row) of a displayed INT: 3..17 are rows 0..14, 18/00-18/09 row 15,
# each 10 points one row, 18/220+ the last.
def int_index(value: int) -> int:
    """The adj tables' row of the displayed INT ``value`` (18/120 is 138)."""
    if value < 18:
        return max(0, value - 3)
    return min(len(ADJ_MAG_MANA) - 1, 15 + (value - 18) // 10)


def storm_damage(level: int) -> int:
    return DAMAGE_BASE + DAMAGE_PER_LEVEL * level


def cost(exp: int = 0, *, dec_mana: bool = False) -> int:
    return realm_spells.need_mana(BASE_MANA, exp, dec_mana=dec_mana)


def failure(level: int, index: int, exp: int = 0, *, dec_mana: bool = False,
            easy_spell: bool = False) -> int:
    return realm_spells.spell_chance(SPELL, level, index, exp=exp, dec_mana=dec_mana,
                                     easy_spell=easy_spell)


def max_mana(level: int, index: int, *, race_int_adj: int = AMBERITE_INT_ADJ,
             glove_cumbers: bool = False, armour_weight: int = 0) -> int:
    """update_max_mana for a Chaos Warrior (no munchkin); ``armour_weight`` in tenth-pounds as
    the game counts it."""
    if level < FIRST_SPELL_LEVEL:
        return 0
    msp = ADJ_MAG_MANA[index] * (level - FIRST_SPELL_LEVEL + 1 + 3) // 4
    if msp:
        msp += 1
        msp += msp * race_int_adj // RACE_ADJ_DIVISOR
    if glove_cumbers:
        msp = 3 * msp // 4
    if armour_weight > ARMOUR_WEIGHT_LIMIT:
        msp -= msp * (armour_weight - ARMOUR_WEIGHT_LIMIT) // ARMOUR_WEIGHT_DIVISOR
    return max(msp, 0)


ARMOUR_SLOTS = ("body", "head", "outer", "arms", "feet")
HAND_SLOTS = ("main_hand", "sub_hand")
TVAL_SWORD = 23                       # ItemKindType::SWORD: a hand above it counts whole
SWORD_WEIGHT_DIVISOR = 5              # the Chaos Warrior's sword / 5 (player-status.cpp)


def armour_weight(equipment) -> int:
    """The weight update_max_mana counts for a Chaos Warrior on the worn ``equipment``."""
    total = 0
    for item in equipment:
        slot, weight = getattr(item, "slot", None), int(getattr(item, "weight", 0) or 0)
        if slot in ARMOUR_SLOTS:
            total += weight
        elif slot in HAND_SLOTS:
            total += weight if getattr(item, "tval", 0) > TVAL_SWORD else weight // SWORD_WEIGHT_DIVISOR
    return total


def regen_per_action(race_id: int, speed: int = FINALE_SPEED) -> float:
    """The target's HP regenerated while the character takes one action at ``speed``."""
    game_turns = GAME_TURNS_PER_ENERGY / speed_energy(speed)
    return TARGET_HP[race_id] * REGEN_PER_100_GAME_TURNS * game_turns / 100


@dataclass(frozen=True)
class Figures:
    level: int
    max_mp: int
    cost: int
    fail: int
    casts: int            # per full MP
    damage: int
    potions: dict          # {race_id: Restore Mana plan for that target}
    target: int | None     # the plan (both remaining targets): ceil(sum)
    carry: int | None      # STORM_CARRY_FACTOR x the plan

    def as_dict(self) -> dict:
        return {"level": self.level, "max_mp": self.max_mp, "cost": self.cost, "fail": self.fail,
                "casts_per_mp": self.casts, "damage": self.damage,
                "potions": {str(race): round(value, 1) for race, value in self.potions.items()},
                "restore_mana_target": self.target, "restore_mana_carry": self.carry}


def cast_figures(level: int, max_mp: int, spell_cost: int, fail: int,
                 targets=tuple(TARGET_HP)) -> Figures:
    """The plan for one character: casts per full MP, each target's Restore Mana for its HP times
    the margin, the plan and its carry (None when a full MP casts nothing or nets nothing)."""
    casts = max_mp // spell_cost if spell_cost > 0 else 0
    hit = storm_damage(level)
    potions = {}
    for race_id in targets:
        net = casts * hit * (100 - fail) / 100 - (casts + 1) * regen_per_action(race_id)
        potions[race_id] = (TARGET_HP_SHARE * TARGET_HP[race_id] / net) if net > 0 else math.inf
    total = sum(potions.values())
    target = None if not targets or math.isinf(total) else math.ceil(total)
    if not targets:
        target = 0
    return Figures(level, max_mp, spell_cost, fail, casts, hit, potions, target,
                   None if target is None else STORM_CARRY_FACTOR * target)


def projected(level: int, index: int, exp: int = 0, *, dec_mana: bool = False,
              easy_spell: bool = False,
              race_int_adj: int = AMBERITE_INT_ADJ, glove_cumbers: bool = False,
              armour_weight: int = 0) -> Figures:
    """``cast_figures`` from the formulas alone (the table, and the INT line's derivation)."""
    return cast_figures(level, max_mana(level, index, race_int_adj=race_int_adj,
                                        glove_cumbers=glove_cumbers, armour_weight=armour_weight),
                        cost(exp, dec_mana=dec_mana),
                        failure(level, index, exp, dec_mana=dec_mana, easy_spell=easy_spell))


def proficiency_at(spell_cost: int | None, *, dec_mana: bool = False) -> int:
    """The least proficiency whose cost is ``spell_cost`` or less, read from the cost the spell list
    showed (no list shows the proficiency); 0 without a cost."""
    if spell_cost is None:
        return 0
    return next((exp for exp in range(realm_spells.SPELL_EXP_MASTER + 1)
                 if cost(exp, dec_mana=dec_mana) <= spell_cost), 0)


@dataclass(frozen=True)
class StormInputs:
    """What a loadout does to Mana Storm: the character's own figures, for the finale's loadout
    evaluator (warrior_loadout_evaluator, the ``SPELL`` style's place of the Magic-Eater's inputs)."""

    level: int
    natural_int: int
    intrinsic_int: int
    exp: int = 0

    def intelligence(self, int_bonus: int) -> int:
        from hengbot.warrior_equipment_evaluator import modify_stat_value  # import cycle
        return modify_stat_value(self.natural_int, self.intrinsic_int + int_bonus)

    def gear_figures(self, int_bonus: int, flags: frozenset, *, glove_cumbers: bool = False,
                     armour_weight: int = 0) -> Figures:
        """The figures with the gear's INT ``int_bonus`` and ``flags`` worn.  The loadout's order
        reads the gloves (but ``cumbering_glove_ids``) and the armour weight nowhere (it sums INT and flags
        only); ``set_figures`` counts them for the chosen set."""
        return projected(self.level, int_index(self.intelligence(int_bonus)), self.exp,
                         dec_mana=caster_mana.TR_DEC_MANA in flags,
                         easy_spell=caster_mana.TR_EASY_SPELL in flags,
                         glove_cumbers=glove_cumbers, armour_weight=armour_weight)


# The INT line (supervisor 2026-12-16, derived here and pinned by tests/test_chaos_finale_mana_
# storm_1216.py): at Lv50 with the proficiency at EXPERT (1400: cost 58; about 153 casts from 0 --
# 15 anywhere, 38 deeper than 40F, 100 deeper than 45F -- which no rule casts yet) a full MP must
# cast INT_LINE_CASTS storms, and the failure must be at most MAX_FAILURE.  18/170 (index 32) is
# the lowest INT doing both for an Amberite with no glove or weight penalty: 358 MP, 6 casts, 27%
# failure; 18/160-169 has 344 MP, 5 casts, 30% (the Restore Mana plan 37 -> 30, the carry 74 -> 60).
# Without the proficiency (cost 92, 3 casts) the line's plan is 61 and its carry 122: the
# proficiency is half the plan.  The INT line is reported and gated on the worn board; the
# readiness reads the board's own casts and failure too (the gloves and the armour weight count
# there through ``max_mp``).
INT_LINE_CASTS = 6
MAX_FAILURE = 30
INT_LINE = 188            # 18/170 displayed
INT_LINE_LABEL = "spell_int_18/170"
# The casts per full MP the readiness asks (coordinator 2026-12-25; before, the line's 6).  No rule
# practises the spell (coordinator 2026-12-17), so the character fights at proficiency 0: cost 92,
# and the most MP an Amberite reaches (430, INT 18/220) casts 4; 6 needs 552.  The whole battle's
# damage is the Restore Mana plan's (``cast_figures`` counts the real casts per potion: n1-a
# life-550's owned set, 4 casts at 10%, plans 36 and carries 72), so this row bounds the tempo only.
MIN_CASTS_PER_MP = 4
# The readiness rows of the two (spell_finale ``spell_rows``) and the loadout's gates of the same
# names (equipment_optimizer ``finale_gate_failures``).
CASTS_GATE, FAILURE_GATE = "mana_storm_casts", "mana_storm_failure"


def cumbering_glove_ids(items, storm: StormInputs) -> frozenset[str]:
    """The owned gloves (equipment_optimizer ``OwnedEquipment`` ids) no set of the finale can wear:
    they take a quarter of the MP (caster_mana ``glove_penalty``), and with them not even the highest
    INT casts ``MIN_CASTS_PER_MP``.  The finale's search leaves them out (warrior_optimization): its
    order sums INT and flags and never sees the MP a pair takes, so it chose ドラゴン・グローブ for
    n1-a life-550 (322 MP, 3 casts) as a set meeting every gate, and the casts row of the set it
    chose (spell_finale ``set_figures``) then kept the preparation from starting."""
    gloves = frozenset(owned.id for owned in items if caster_mana.glove_penalty(owned.item))
    if not gloves:
        return gloves
    dec_mana = any(caster_mana.TR_DEC_MANA in owned.item.known_flags for owned in items)
    best = projected(storm.level, len(ADJ_MAG_MANA) - 1, storm.exp, dec_mana=dec_mana,
                     glove_cumbers=True)
    return frozenset() if best.casts >= MIN_CASTS_PER_MP else gloves


def derived_int_line(race_int_adj: int = AMBERITE_INT_ADJ) -> int:
    """The lowest displayed INT whose Lv50 EXPERT figures meet ``INT_LINE_CASTS`` and
    ``MAX_FAILURE`` (``INT_LINE`` is this for the Amberite)."""
    for value in range(18, 18 + 221):
        row = projected(realm_spells.PY_MAX_LEVEL, int_index(value), realm_spells.SPELL_EXP_EXPERT,
                        race_int_adj=race_int_adj)
        if row.casts >= INT_LINE_CASTS and row.fail <= MAX_FAILURE:
            return value
    return 18 + 220


def table(levels=(45, 50), ints=(138, 148, 158, 168, 178, 188, 198, 208, 218),
          exps=(0, 900, 1200, 1400, 1600)) -> list[dict]:
    """The figures for the report: each level, displayed INT and proficiency, without DEC_MANA
    and with it."""
    rows = []
    for level in levels:
        for value in ints:
            for exp in exps:
                for dec in (False, True):
                    row = projected(level, int_index(value), exp, dec_mana=dec).as_dict()
                    rows.append({"int": value, "exp": exp, "dec_mana": dec, **row})
    return rows


def remaining_targets(snapshot) -> tuple[int, ...]:
    return tuple(race for race in TARGET_HP if not killed(snapshot, race))


def board(policy, snapshot) -> Figures:
    """The figures on this board: the game's own cost and failure from the last spell list
    (realm_spells ``cost`` / ``unstunned_failure``), else the formulas at no proficiency; the
    board's ``max_mp`` (its gloves and armour weight counted) and level; the remaining targets."""
    player = snapshot.player
    spell_cost = realm_spells.cost(policy, SPELL_ID) or cost()
    fail = realm_spells.unstunned_failure(policy, player, SPELL_ID)
    if fail is None:
        fail = failure(player.level, realm_spells._int_index(player) or 0)
    return cast_figures(player.level, int(getattr(player, "max_mp", 0) or 0), spell_cost, fail,
                        remaining_targets(snapshot))

