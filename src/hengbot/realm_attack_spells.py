"""The attack spells of the bot's realms: what is cast at a target, when, and which books and rounds
that leaves in the pack.

Owner 2026-12-28 (verbatim): 「n1-bは攻撃呪文を潤沢に持つキャラクタだが本当に矢は要るのか？」  n1-b
life-472 (Warrior-Mage Lv40, 231 mana) shot 190 plain arrows on 64F (2026-12-27 12:39-12:51) with a
median 217 mana left and cast no attack spell: no class did.

The spells are one more row of the ranged weighing (me_ranged_first): ``options`` scores them with
me_device_attacks ``use_value``, the absorbed powers' figure (success x damage after the known
resistance, capped by the target's hit points; owner 2026-11-12, 2026-11-23), against the launcher's
attack_expectation ``launcher_shot``, which holds the shot's hit chance (owner 2026-12-28 「矢の命中率
まで考慮しているか？矢は必中ではない」).  No rung is new.

Cast (``ATTACKS``; src/realm/realm-chaos.cpp and realm-arcane.cpp).  No spell rolls to hit; only a
bolt is reflected (fire_bolt PROJECT_REFLECTABLE, spells-launcher.cpp:202-209; 9 in 10 by a REFLECTING
race, effect-processor.cpp:278), not its beam (:224-228) nor a ball (:26-39).

Not cast: the CHAOS spells (Chaos Bolt, Invoke Logrus, Breathe Logrus) polymorph a common monster and
then deal it nothing (effect-monster.cpp:506-523); Fist of Force and Disintegrate destroy the terrain
and the items (owner 2026-11-16, me_device_attacks.FORBIDDEN_ELEMENTS); Wonder, Call Chaos, Call the
Void, Meteor Swarm, Polymorph Other and Summon Demon are random or summon; Sonic Boom, Chain Lightning
and Flame Strike are not aimed; Beam of Gravity deals less than Doom Bolt for more mana and moves the
target; Mana Storm is the finale's (mana_storm).  Of the Arcane, Ray of Light and Stone to Mud hurt
only the races weak to them, and Elemental Ball equals Fire Ball for more mana and would hold a pack
slot for the fourth book.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Callable

from hengbot import attack_expectation, line_of_fire, me_device_attacks, realm_spells
from hengbot.equipment_encounters import normal_encounters
from hengbot.launcher_damage import PLAIN_AMMO, launcher_average_damage
from hengbot.model import Position
from hengbot.policy_constants import MONSTER_SPELL_MAX_RANGE

KIND = "realm-attack"
REASON = "ranged:realm-spell"


@dataclass(frozen=True)
class SpellPower(me_device_attacks.Power):
    """A realm attack spell as the absorbed powers' chooser reads one (``sval`` the spell id)."""
    radius: int | None = None

    @property
    def area_radius(self) -> int | None:
        return self.radius


@dataclass(frozen=True)
class Attack:
    element: str
    shape: str
    damage: Callable[[int], float]
    radius: Callable[[int], int] | None = None
    beam_malus: int = 0


def _dice(number: int, sides: int) -> float:
    return number * (sides + 1) / 2


CHAOS, ARCANE = realm_spells.REALM_CHAOS, realm_spells.REALM_ARCANE
# (realm id, spell id of the realm) -> the spell.  ``realm_spells`` ``Realm.attack`` holds the same ids
# in the study's order.
ATTACKS = {
    # realm-chaos.cpp:46-61: fire_bolt_or_beam(beam_chance - 10, MISSILE, (3 + (plev - 1) / 5)d4)
    (CHAOS, 0): Attack("MISSILE", "bolt-or-beam", lambda lv: _dice(3 + (lv - 1) // 5, 4), beam_malus=10),
    # :98-127: fire_ball(MISSILE, 3d5 + plev + plev / 4 (no Mage), rad 3 from level 30, else 2)
    (CHAOS, 4): Attack("MISSILE", "ball", lambda lv: _dice(3, 5) + lv + lv // 4,
                       lambda lv: 2 if lv < 30 else 3),
    # :129-144: fire_bolt_or_beam(beam_chance, FIRE, (8 + (plev - 5) / 4)d8)
    (CHAOS, 5): Attack("FIRE", "bolt-or-beam", lambda lv: _dice(8 + (lv - 5) // 4, 8)),
    # :222-237: fire_beam(MANA, (11 + (plev - 5) / 4)d8)
    (CHAOS, 11): Attack("MANA", "beam", lambda lv: _dice(11 + (lv - 5) // 4, 8)),
    # :239-255: fire_ball(FIRE, plev + 55, rad 2)
    (CHAOS, 12): Attack("FIRE", "ball", lambda lv: lv + 55, lambda _lv: 2),
    # :376-393: fire_rocket(ROCKET, 120 + plev * 2, rad 2)
    (CHAOS, 21): Attack("ROCKET", "ball", lambda lv: 120 + lv * 2, lambda _lv: 2),
    # realm-arcane.cpp:45-60: fire_bolt_or_beam(beam_chance - 10, ELEC, (3 + (plev - 1) / 5)d3)
    (ARCANE, 0): Attack("ELEC", "bolt-or-beam", lambda lv: _dice(3 + (lv - 1) // 5, 3), beam_malus=10),
}
# A failed Chaos cast rolls wild magic when randint1(100) < the spell id (cmd-spell.cpp:1122): never for
# the first two spells; the others keep Word of Destruction's line (realm_spells.RELIABLE_MIN_SUCCESS).
WILD_MAGIC_FREE_IDS = 2
# fire_rocket keeps PROJECT_STOP at a target grid (spells-launcher.cpp:83-89): it flies as a bolt.
STOPPED_BALLS = frozenset({"ROCKET"})


def _power(spell, level: int) -> SpellPower:
    attack = ATTACKS[(spell.realm_id, spell.spell_id % realm_spells.SPELLS_IN_REALM)]
    # beam_chance (spell/spells-diceroll.cpp:90-102): plev / 2 outside the pure casters.
    beam = max(0, level // 2 - attack.beam_malus) if attack.shape == "bolt-or-beam" else 0
    return SpellPower(KIND, spell.spell_id, spell.names, 0, attack.element, attack.shape, attack.damage,
                      beam, radius=None if attack.radius is None else attack.radius(level))


def _min_success(spell) -> int:
    free = (spell.realm_id != CHAOS
            or spell.spell_id % realm_spells.SPELLS_IN_REALM < WILD_MAGIC_FREE_IDS)
    return 1 if free else realm_spells.RELIABLE_MIN_SUCCESS


def _spells(policy, snapshot):
    """(realm, spell) of every attack spell of the character's realms."""
    return [(realm, realm.by_id[spell_id]) for realm in realm_spells.realms_of(policy, snapshot)
            for spell_id in realm.attack]


# -- the mana ------------------------------------------------------------------------------------

def mana_reserve(policy, snapshot, depth: int) -> int:
    """The mana no attack cast at ``depth`` spends: the escape spell's, and Word of Destruction's for
    each *Destruction* use the depth table asks that the carried staves do not hold, at least one
    (destruction_means ``spell_uses_to_hold``).

    Supervisor 2026-12-28: attack casts must not spend the uses of the character's *Destruction* down
    to the owner's 2026-11-14 return 「敵への対処以前に手段が尽きた時点で帰還させる。」
    (destruction_use ``means_spent``)."""
    from hengbot import destruction_means  # import cycle

    reserve = realm_spells.escape_reserve(policy, snapshot)
    realm = next((each for each in realm_spells.realms_of(policy, snapshot)
                  if each.destruction is not None), None)
    if realm is not None and realm_spells.known_reliable(
            policy, snapshot, realm.destruction, realm_spells.RELIABLE_MIN_SUCCESS, stunned=False,
            realm_id=realm.realm_id):
        reserve += (realm_spells.cost(policy, realm.destruction)
                    * destruction_means.spell_uses_to_hold(policy, snapshot, depth))
    return reserve


def _finale_mana(policy, snapshot) -> bool:
    """The 99F/100F battle casts its own spells, and the expedition brings its mana there."""
    from hengbot import angband_finale  # import cycle

    return angband_finale.on_finale_floor(snapshot) or angband_finale.lifted(policy)


def held(policy, snapshot) -> list:
    """(spell, its power, success ratio) of every attack spell the character casts whatever its mana
    now: learned, its book carried, reliable enough (``_min_success``)."""
    level = snapshot.player.level
    return [(spell, _power(spell, level), realm_spells.success(policy, snapshot, spell.spell_id) / 100)
            for realm, spell in _spells(policy, snapshot)
            if realm_spells.known_reliable(policy, snapshot, spell.spell_id, _min_success(spell),
                                           realm_id=realm.realm_id)]


def castable(policy, snapshot) -> list:
    """``held`` paid by the mana above the reserve now, nothing refusing the cast or the aim."""
    if (realm_spells.realm_of(policy, snapshot) is None or snapshot.player.hallucinated
            or realm_spells.cast_blocked(policy, snapshot) or _finale_mana(policy, snapshot)):
        return []
    spells = held(policy, snapshot)
    if not spells:
        return []
    reserve = 0 if snapshot.in_town else mana_reserve(policy, snapshot, snapshot.dungeon_level)
    mana = snapshot.player.mp - reserve
    return [each for each in spells if realm_spells.cost(policy, each[0].spell_id) <= mana]


def mana_short(policy, snapshot, target) -> bool:
    """An attack spell that hurts ``target`` waits for mana only: above the reserve the current mana
    does not pay it and the full bar does."""
    if realm_spells.realm_of(policy, snapshot) is None:
        return False
    player = snapshot.player
    reserve = mana_reserve(policy, snapshot, snapshot.dungeon_level)
    flags = me_device_attacks.race_flags(policy, target)
    return any(player.mp - reserve < realm_spells.cost(policy, spell.spell_id) <= player.max_mp - reserve
               and me_device_attacks.use_value(power, success, player.level, flags, target.hp) > 0
               for spell, power, success in held(policy, snapshot))


# -- the ranged weighing's rows ------------------------------------------------------------------

def _burns_loot(policy, snapshot, power, target) -> bool:
    """A MANA beam destroys every common item on its line (effect-item.cpp:160-165; the beam goes on
    past the target, PROJECT_THRU): a known pile there is not shot away (the owner's 2026-11-16 reason
    against the item-destroying Disintegrate)."""
    if power.element != "MANA":
        return False
    here, there = snapshot.player.position, target.position
    far = Position(here.y + (there.y - here.y) * MONSTER_SPELL_MAX_RANGE,
                   here.x + (there.x - here.x) * MONSTER_SPELL_MAX_RANGE)
    line = line_of_fire.player_path(policy, snapshot, here, far, MONSTER_SPELL_MAX_RANGE)
    return not policy._known_loot.isdisjoint(line)


def options(policy, snapshot, target, direction: str, aim: str | None = None, *,
            past_target: bool = False) -> list:
    """(expected damage per action, key sender) of the castable attack spells at ``target``, best
    first, the cheaper of equal ones first; those that deal nothing left out.  ``aim``: the cast's
    direction answer (``direction``, or ``@y,x``); ``past_target``: it names a cell beyond the target,
    which a ball flies to over the target (me_ranged_first ``_offset_options``)."""
    flags, rows = me_device_attacks.race_flags(policy, target), []
    for spell, power, success in castable(policy, snapshot):
        if past_target and power.shape == "ball" and power.element not in STOPPED_BALLS:
            continue
        score = me_device_attacks.use_value(power, success, snapshot.player.level, flags, target.hp)
        if (score <= 0 or _burns_loot(policy, snapshot, power, target)
                or me_device_attacks.catches_unbeatable_friendly(policy, snapshot, power, target,
                                                                 direction)):
            continue
        rows.append((score, realm_spells.cost(policy, spell.spell_id),
                     lambda spell=spell: _cast(policy, snapshot, spell, aim or direction)))
    rows.sort(key=lambda row: (-row[0], row[1]))
    return [(score, send) for score, _mana, send in rows]


def _cast(policy, snapshot, spell, aim: str) -> str:
    policy.last_reason = f"{REASON}:{spell.tag.lower().replace('_', '-')}"
    return realm_spells.cast_key(snapshot, spell.spell_id, aim, realm_id=spell.realm_id)


# -- the books -----------------------------------------------------------------------------------

def book_cast_from(policy, snapshot, item) -> bool:
    """``item`` holds an attack spell the character casts or can study now: of its level, reliable by
    the book's kept list (realm_spells ``success``), before a list by the formula."""
    player = snapshot.player
    for realm, spell in _spells(policy, snapshot):
        if (realm.book_tval, spell.book) != (item.tval, item.sval):
            continue
        row = (realm_spells.listing(policy, spell.list_key) or {}).get("rows", {}).get(spell.spell_id)
        level = realm_spells.derived(spell)[0] if row is None else row.get("level")
        rate = (100 - realm_spells.formula_fail(spell, player) if row is None
                else realm_spells.success(policy, snapshot, spell.spell_id, stunned=False))
        if level is not None and level <= player.level and rate is not None and (
                rate >= _min_success(spell)):
            return True
    return False


# -- the rounds ----------------------------------------------------------------------------------

# The distance the pool below is shot at: the median of the nearest hostile's over n1-b life-472's 190
# recorded shots (64F, 2026-12-27).
POOL_DISTANCE = 3
_POOLS: dict = {}
_POOL_LIMIT = 64


def _pool(knowledge, depth: int) -> tuple:
    """The equipment evaluation's encounters at ``depth`` (equipment_encounters
    ``normal_encounters``), kept per definitions table and depth."""
    key = (id(knowledge), depth)
    if key not in _POOLS:
        if len(_POOLS) >= _POOL_LIMIT:
            _POOLS.clear()
        _POOLS[key] = (knowledge, normal_encounters(knowledge, depth), {})
    return _POOLS[key]


def _pool_mean(pool, memo_key, score) -> float:
    """``score(race id, its definition)`` averaged over the pool's encounter weights."""
    _knowledge, encounters, memo = pool
    if memo_key not in memo:
        if len(memo) >= _POOL_LIMIT:
            memo.clear()
        memo[memo_key] = sum(each.weight * score(each.race_id, each.knowledge) for each in encounters)
    return memo[memo_key]


def pool_shot(policy, snapshot, launcher, ammo, depth: int) -> float:
    """One action's shots of ``ammo`` over the encounters at ``depth``: attack_expectation's own shot
    (the hit chance at each race's armour and POOL_DISTANCE, the slay), capped by its average HP."""
    rating = getattr(snapshot.player, "shooting_rating", None)
    key = ("shot", rating, snapshot.player.shooting_skill, launcher.name, launcher.sval,
           launcher.known_flags, launcher.to_h, launcher.weapon_proficiency, ammo.name, ammo.to_h,
           ammo.known_flags)
    return _pool_mean(_pool(policy._monrace_knowledge, depth), key, lambda _race, known: min(
        attack_expectation._launcher_stack(snapshot, launcher, ammo, known.flags, known.armor_class,
                                           POOL_DISTANCE), known.average_hp))


def pool_cast(policy, snapshot, depth: int, spells: list | None = None) -> float:
    """The best attack spell's ``use_value`` over the same encounters; 0 when the full mana bar does
    not pay a cast above the reserve at ``depth``.  ``spells``: the caller's own ``held``."""
    mana = snapshot.player.max_mp - mana_reserve(policy, snapshot, depth)
    level = snapshot.player.level
    paid = tuple((power, success)
                 for spell, power, success in (held(policy, snapshot) if spells is None else spells)
                 if realm_spells.cost(policy, spell.spell_id) <= mana)
    if not paid:
        return 0.0
    key = ("cast", level, tuple((power.sval, success) for power, success in paid))
    return _pool_mean(_pool(policy._monrace_knowledge, depth), key, lambda _race, known: max(
        me_device_attacks.use_value(power, success, level, known.flags, known.average_hp)
        for power, success in paid))


def _quest_wants_rounds(policy, snapshot) -> bool:
    """The fixed quest whose carry the town keeps asks launcher rounds: today's two stacks stay."""
    profile = policy._quest_strategy_for_errand_or_floor(snapshot)
    throwing = None if profile is None else profile.required_force.get("throwing_items")
    return isinstance(throwing, dict) and int(throwing.get("launcher_ammo", 0) or 0) > 0


def sole_stack(policy, snapshot, launcher):
    """The one stack of rounds the pack keeps: the best (``_ammo_plan`` ``power_slot``) when it is not a
    plain one, the plain round is worth no more than the attack spells (``replaces_rounds``) and no
    quest asks rounds; None keeps the two-stack plan.  The best stack always stays: it answers once
    the mana is at the reserve."""
    if launcher is None or realm_spells.realm_of(policy, snapshot) is None:
        return None
    slot = policy._ammo_plan(snapshot, 1, launcher).power_slot
    best = next((item for item in snapshot.inventory if item.slot == slot), None)
    if best is None or no_better_than_plain(launcher, best):
        return None
    plain = _plain_round(launcher, best)
    if not replaces_rounds(policy, snapshot, launcher, plain) or _quest_wants_rounds(policy, snapshot):
        return None
    return best


def _plain_average(launcher) -> float:
    return launcher_average_damage(launcher, _plain_item(launcher))


def no_better_than_plain(launcher, item) -> bool:
    """A shot of ``item`` averages no more than the launcher's plain store round.  A Seeker round with
    no enchantment is better, though ammo_carry ``is_plain_store_ammo`` counts it as plain."""
    return launcher_average_damage(launcher, item) <= _plain_average(launcher)


def _plain_item(launcher) -> SimpleNamespace:
    number, sides, _weight = PLAIN_AMMO[launcher.ammo_tval]
    return SimpleNamespace(tval=launcher.ammo_tval, count=1, to_h=0, to_d=0, known_flags=frozenset(),
                           damage_dice_num=number, damage_dice_sides=sides, name="")


def _plain_round(launcher, best):
    """The plain store round of ``launcher``'s kind (launcher_damage ``PLAIN_AMMO``), carried or not, so
    selling the stack does not change the answer: its display figures are ``best``'s scaled by the two
    rounds' plain averages (the same launcher, strength, shots and critical bonus)."""
    plain = _plain_item(launcher)
    share = _plain_average(launcher) / launcher_average_damage(launcher, best)
    per_turn = attack_expectation._shot_per_turn(launcher, best)
    landing = attack_expectation.shot_landing(launcher, best, per_turn)
    plain.name = f"({round(landing * share)}/shot {round(per_turn * share)}/turn)"
    return plain


def replaces_rounds(policy, snapshot, launcher, ammo) -> bool:
    """The attack spells are worth at least a shot of ``ammo`` over the encounters of the depth the
    character goes to (in the dungeon, stands on), so the pack holds no second stack of it."""
    if launcher is None or realm_spells.realm_of(policy, snapshot) is None:
        return False
    spells = held(policy, snapshot)
    if not spells:
        return False
    depth = policy._intended_dive_depth(snapshot) if snapshot.in_town else snapshot.dungeon_level
    if depth <= 0:
        return False
    return (pool_cast(policy, snapshot, depth, spells)
            >= pool_shot(policy, snapshot, launcher, ammo, depth))
