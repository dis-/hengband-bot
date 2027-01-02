"""State-compressed loadout generation for Warrior optimization."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from time import monotonic
from typing import Callable, Iterable, Iterator, Mapping, NamedTuple

from hengbot import caster_mana
from hengbot.equipment_encounters import BRANDS, SLAYS
from hengbot.equipment_optimizer import (
    FILL_REQUIRED_ARMOR_SLOTS,
    FINALE_CON_MINIMUM,
    FINALE_IMMUNITY_ELEMENT,
    FINALE_INT_MINIMUM_SUSTAINED,
    FINALE_RESISTANCES,
    FIXED_SLOTS,
    SLOT_BODY,
    TR_CON as FINALE_TR_CON,
    TR_INT,
    TR_RES_BLIND,
    TR_RES_CURSE,
    TR_RES_LITE,
    TR_SUST_INT,
    TR_TELEPATHY,
    finale_key,
    lights_nothing,
    SLOT_BOW,
    SLOT_LIGHT,
    SLOT_MAIN_HAND,
    SLOT_MAIN_RING,
    SLOT_SUB_HAND,
    SLOT_SUB_RING,
    Loadout,
    OwnedEquipment,
    current_loadout,
    hand_configurations,
    light_source_quality,
    loadout_light_radius,
    slot_for,
    worn_light_radius,
)
from hengbot.equipment_rules import TR_LOW_AC, TR_NO_AC
from hengbot.me_power_success import TR_DEC_MANA, TR_EASY_SPELL, TR_HARD_SPELL, TR_NO_MAGIC
from hengbot.policy_constants import SPEED_GATE_MINIMUM
from hengbot.equipment_utility import UTILITY_FLAGS
from hengbot.warrior_defense_evaluator import PROTECTOR_TVALS, TR_SPEED
from hengbot.warrior_equipment_evaluator import warrior_melee_signature


GEAR_STAGES = (
    SLOT_MAIN_RING,
    SLOT_SUB_RING,
    *FIXED_SLOTS,
)

# Exact Pareto fronts can grow without bound as Home accumulates equipment.
# Keep a diverse, deterministic representative beam at each slot stage. Small
# catalogs remain exact; large catalogs retain the current partial loadout,
# every numeric-axis extreme, and representatives for every beneficial flag.
MAX_GEAR_STATES_PER_PROFILE = 1024

# Only flags whose addition is monotonic in the current Warrior model may
# participate in superset dominance. Unknown, neutral, and adverse flags remain
# in the exact group key, so this compression cannot silently reinterpret them.
BENEFICIAL_GEAR_FLAGS = frozenset(
    {
        0, 3, 4, 6, 12, 13,  # STR, DEX, CON, device, speed, blows
        32, 33, 34, 35, 36, 37,  # sustains
        39, 40, 41, 42, 43, 45, 46, 47,
        48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63,
        70, 76, 79, 84,  # mana reduction, levitation, telepathy
        143, 144, 145, 157, 163,
        # TR_RES_CURSE, one of the game's high resistances (object-boost.cpp
        # high_resistances, the Dragon armour roll).  Without it a Dragon
        # Gloves {r呪} looked dominated by a worn {r時} pair and was
        # destroyed as plain gear (owner 2026-11-02).
        148,
    }
) | frozenset(flag for flag, *_ in (*SLAYS, *BRANDS)) | (
    # Stealth and the ESP kinds (owner 2026-11-02, equipment_utility): an
    # item adding them is not dominated by one without them.
    UTILITY_FLAGS
)

# Flags outside this set are not read by the composite Warrior evaluator or by
# its depth requirements.  Keeping the raw known_flags set in cache and
# dominance keys made harmless lore/utility flags split otherwise identical
# live Home candidates into separate search states.
WARRIOR_EVALUATOR_FLAGS = BENEFICIAL_GEAR_FLAGS | frozenset(
    {
        # NO_MAGIC (反魔法) is not monotonic: it refuses the Magic-Eater's every
        # absorbed power (me_power_success.REFUSED_FAILURE).  n1-b life-407
        # swapped 殺戮のセスタス for ☆『天豹』 {[魔} and lost *Destruction* on 64F.
        69,
        TR_LOW_AC, TR_NO_AC,
        147, 151,  # supportive / impact
        152, 153, 154, 155,  # elemental vulnerabilities
    }
)

TR_CON = 4


def _evaluator_flags(item: OwnedEquipment) -> frozenset[int]:
    return item.flags.intersection(WARRIOR_EVALUATOR_FLAGS)

def _loadout_value_signature(item: OwnedEquipment) -> tuple[object, ...]:
    """Return every item field observed by the Warrior loadout evaluator.

    Physical copies with this exact signature are interchangeable in a loadout.
    Names, origin, stack count, and light fuel deliberately do not participate:
    none changes combat, defense, requirements, or transaction feasibility.
    """
    obj = item.item
    return (
        slot_for(obj),
        obj.tval,
        obj.sval,
        obj.to_h,
        obj.to_d,
        obj.to_a,
        obj.ac,
        obj.damage_dice_num,
        obj.damage_dice_sides,
        obj.pval,
        obj.weight,
        obj.weapon_proficiency,
        _evaluator_flags(item),
        item.exploration_legal,
        # 「合計で比べる」 (2026-10-23): an item that changes the light radius
        # (TR_LITE_M1 闇の陣笠) is not a copy of one that does not.
        worn_light_radius((item,)),
    )


def _mana_parts(item: OwnedEquipment, mana_class_id) -> tuple[int, ...]:
    """A realm caster's mana components of a piece (caster_mana), higher is better: its
    gloves' penalty and its counted armour weight, negated; () for every other class."""
    if caster_mana.caster_mana(mana_class_id) is None:
        return ()
    obj = item.item
    counted = slot_for(obj) in caster_mana.ARMOUR_SLOTS or obj.tval == 34
    return (-int(caster_mana.glove_penalty(obj)), -obj.weight if counted else 0)


def _loadout_mana_parts(loadout: Loadout, mana_class_id) -> tuple[int, ...]:
    """``_mana_parts`` summed over ``loadout``'s pieces; () for a class without them."""
    if caster_mana.caster_mana(mana_class_id) is None:
        return ()
    glove = weight = 0
    for _, item in loadout.slots:
        parts = _mana_parts(item, mana_class_id)
        glove += parts[0]
        weight += parts[1]
    return (glove, weight)


def _item_dominance_parts(
    item: OwnedEquipment,
    mana_class_id=None,
) -> tuple[tuple[object, ...], tuple[int, ...], frozenset[int]]:
    """Split the evaluator signature into exact and monotonic components (a caster's mana
    components too, ``_mana_parts``)."""
    signature = _loadout_value_signature(item)
    flags = _evaluator_flags(item)
    melee_weapon = item.item.tval in {21, 22, 23}
    launcher = item.item.tval == 19
    light = signature[0] == SLOT_LIGHT
    return (
        (
            signature[0],  # slot
            # Melee kind and launcher subtype affect offense. In particular, a
            # Short Bow with larger enchantments must not prune a Light Crossbow
            # before the launcher's explicit policy preference is evaluated.
            signature[1] if melee_weapon or launcher else None,
            # The light subtype is the selection's light-quality rank: a +1
            # infravision torch must not prune a Feanorian lamp (#86).
            signature[2] if launcher or light else None,
            signature[10] if melee_weapon else None,
            flags - BENEFICIAL_GEAR_FLAGS,
            signature[13],  # exploration legality
        ),
        (
            int(signature[3]),
            int(signature[4]),
            int(signature[5]),
            int(signature[6]),
            int(signature[7]) if melee_weapon else 0,
            int(signature[8]) if melee_weapon else 0,
            int(signature[9]),
            int(signature[11]) if melee_weapon else 0,
            worn_light_radius((item,)),
            *_mana_parts(item, mana_class_id),
        ),
        flags.intersection(BENEFICIAL_GEAR_FLAGS),
    )


def _catalog_dominates(left: OwnedEquipment, right: OwnedEquipment, mana_class_id=None) -> bool:
    left_exact, *left_parts = _item_dominance_parts(left, mana_class_id)
    right_exact, *right_parts = _item_dominance_parts(right, mana_class_id)
    return left_exact == right_exact and _parts_dominate(left_parts, right_parts)


def _parts_dominate(left, right) -> bool:
    """The monotonic (vector, flags) ``left`` beats ``right``'s, both of one exact kind."""
    left_vector, left_flags = left
    right_vector, right_flags = right
    return (
        left_flags.issuperset(right_flags)
        and all(a >= b for a, b in zip(left_vector, right_vector))
        and (left_flags > right_flags or left_vector != right_vector)
    )


def _slot_capacity(item: OwnedEquipment) -> int:
    return 2 if item.item.tval in {21, 22, 23, 45} else 1


class _Dominators:
    """How many pieces of ``items`` dominate a piece (``_catalog_dominates``), each piece's parts
    read once and compared with those of its own exact kind only: no other can dominate it
    (n1-d life-035 2027-01-02: read again for every pair of a full Home, in every pass of every
    search)."""

    def __init__(self, items: Iterable[OwnedEquipment], mana_class_id=None) -> None:
        self.mana_class_id = mana_class_id
        self.kinds: dict[tuple[object, ...], list[tuple[str, tuple]]] = defaultdict(list)
        for item in items:
            exact, *parts = _item_dominance_parts(item, mana_class_id)
            self.kinds[exact].append((item.id, tuple(parts)))

    def fill_the_slots(self, item: OwnedEquipment) -> bool:
        """As many dominate ``item`` as its kind has slots (``_slot_capacity``)."""
        exact, *parts = _item_dominance_parts(item, self.mana_class_id)
        return sum(other_id != item.id and _parts_dominate(other, parts)
                   for other_id, other in self.kinds.get(exact, ())) >= _slot_capacity(item)


def _prune_dominated_catalog(
    items: tuple[OwnedEquipment, ...],
    protected_ids: frozenset[str] = frozenset(),
    mana_class_id=None,
) -> tuple[OwnedEquipment, ...]:
    """Remove same-slot candidates that cannot improve any Warrior metric."""
    dominators = _Dominators(items, mana_class_id)
    return tuple(
        item
        for item in items
        if item.id in protected_ids or not dominators.fill_the_slots(item)
    )


def disposable_dominated_item_ids(
    items: Iterable[OwnedEquipment],
    protected_ids: frozenset[str] = frozenset(),
    mana_class_id=None,
) -> frozenset[str]:
    """Return items whose R1 dominators survive capacity-aware pruning.

    Disposal is intentionally stricter than merely disappearing from the search
    catalog: every required physical dominator must itself remain owned after
    the prune.  Two-slot classes therefore need two distinct retained copies.
    """
    catalog = tuple(items)
    retained = _Dominators(
        _prune_dominated_catalog(catalog, protected_ids, mana_class_id), mana_class_id)

    return frozenset(
        item.id
        for item in catalog
        if item.id not in protected_ids and retained.fill_the_slots(item)
    )


def _weapon_contribution_signature(item: OwnedEquipment) -> tuple[object, ...]:
    """Return all per-weapon inputs consumed by melee and defense evaluation."""
    obj = item.item
    return (
        obj.tval,
        obj.to_h,
        obj.to_d,
        obj.to_a,
        obj.ac,
        obj.damage_dice_num,
        obj.damage_dice_sides,
        obj.pval,
        obj.weight,
        obj.weapon_proficiency,
        _evaluator_flags(item),
        item.exploration_legal,
    )


def _deduplicate_melee_weapons(
    items: tuple[OwnedEquipment, ...],
    protected_ids: frozenset[str] = frozenset(),
) -> tuple[OwnedEquipment, ...]:
    """Keep at most the two melee-equivalent copies a loadout can consume."""
    groups: dict[tuple[object, ...], list[OwnedEquipment]] = defaultdict(list)
    non_weapons: list[OwnedEquipment] = []
    for item in items:
        if item.item.tval not in {21, 22, 23}:
            non_weapons.append(item)
            continue
        groups[_weapon_contribution_signature(item)].append(item)
    kept = list(non_weapons)
    for copies in groups.values():
        copies.sort(key=lambda item: (item.id not in protected_ids, item.id))
        kept.extend(copies[:2])
    return tuple(kept)


def _deduplicate_slot_copies(
    items: tuple[OwnedEquipment, ...],
    current_item_ids: frozenset[str],
    pinned: Mapping[str, OwnedEquipment],
) -> tuple[OwnedEquipment, ...]:
    """Keep only the physical copies that a single loadout can consume.

    Fixed slots consume one copy. Rings and melee weapons can consume two, so
    two exact-stat representatives remain. This is lossless state compression,
    not a quality cap: every removed item has an interchangeable kept copy.
    """
    groups: dict[tuple[object, ...], list[OwnedEquipment]] = defaultdict(list)
    for item in items:
        groups[_loadout_value_signature(item)].append(item)

    kept: list[OwnedEquipment] = []
    pinned_ids = frozenset(item.id for item in pinned.values())
    for copies in groups.values():
        order = {item.id: index for index, item in enumerate(copies)}
        copies.sort(
            key=lambda item: (
                item.id not in pinned_ids,
                item.id not in current_item_ids,
                item.origin == "home",
                order[item.id],
            )
        )
        # The slots of the kind a loadout fills (``_slot_capacity``: two rings, two weapons).
        # ``slot_for`` names neither a ring nor a weapon, so the old ``slot in {main_hand,
        # main_ring}`` kept one copy of each: n1-b life-419 (2026-11-27 04:3x to 11-28) could
        # never wear its Home's second スピードの指輪 (+9) beside the worn identical one
        # (supervisor 2026-11-28).
        kept.extend(copies[:_slot_capacity(copies[0])])
    return tuple(kept)


def _pval_total(loadout: Loadout, flag: int) -> int:
    return loadout.pval_total(flag)


def _acid_armor_count(loadout: Loadout) -> int:
    count = 0
    for slot in ("body", "outer", "arms", "head", "feet"):
        item = loadout.item_at(slot)
        if item is None or item.item.tval not in PROTECTOR_TVALS:
            continue
        if item.item.ac + item.item.to_a > 0 or 84 in item.flags:
            count += 1
    return count


def _gear_state(loadout: Loadout, mana_class_id=None) -> tuple[tuple[object, ...], tuple[int, ...]]:
    melee = warrior_melee_signature(loadout)
    launcher = loadout.item_at(SLOT_BOW)
    launcher_item = launcher.item if launcher is not None else None
    vector = (
        int(melee[3]),
        int(melee[4]),
        int(melee[5]),
        int(melee[6]),
        int(melee[7]),
        int(melee[8]),
        int(melee[9]),
        int(melee[10]),
        _pval_total(loadout, TR_SPEED),
        _pval_total(loadout, TR_CON),
        sum(item.item.ac + item.item.to_a for _, item in loadout.slots),
        _acid_armor_count(loadout),
        launcher_item.to_h if launcher_item is not None else 0,
        launcher_item.to_d if launcher_item is not None else 0,
        light_source_quality(loadout),
        loadout_light_radius(loadout),
        # 「空いた鎧の欄は必ず埋める」: a worn outer/head/arms/feet piece whose
        # AC nets to zero (e.g. [1,-1]) must not be compressed away as
        # equivalent to the empty slot before the optimizer's fill rule sees it.
        sum(
            loadout.item_at(slot) is not None
            for slot in FILL_REQUIRED_ARMOR_SLOTS
        ),
        # A realm caster's mana (caster_mana): the gloves' penalty and the counted weight, so
        # a set with the gloves off or lighter armour is not compressed away by its AC.
        *_loadout_mana_parts(loadout, mana_class_id),
    )
    key = (
        loadout.hand_mode,
        loadout.flags.intersection(WARRIOR_EVALUATOR_FLAGS),
        loadout.item_at(SLOT_LIGHT) is not None,
        (
            launcher_item.sval,
            launcher_item.weight,
            launcher_item.weapon_proficiency,
        )
        if launcher_item is not None
        else None,
        vector,
    )
    return key, vector


def _prefer_representative(
    candidate: Loadout,
    incumbent: Loadout,
    current_item_ids: frozenset[str],
) -> bool:
    candidate_overlap = len(candidate.item_ids.intersection(current_item_ids))
    incumbent_overlap = len(incumbent.item_ids.intersection(current_item_ids))
    if candidate_overlap != incumbent_overlap:
        return candidate_overlap > incumbent_overlap
    return tuple(sorted(candidate.item_ids)) < tuple(sorted(incumbent.item_ids))


def _is_current_partial(
    loadout: Loadout,
    processed_slots: tuple[str, ...],
    current_by_slot: dict[str, str],
) -> bool:
    for slot in processed_slots:
        actual = loadout.item_at(slot)
        if (actual.id if actual is not None else None) != current_by_slot.get(slot):
            return False
    return True


def _flag_mask(flags: Iterable[int]) -> int:
    """``flags`` as one integer, bit n for flag n: a union is ``|``, a superset test one ``&``."""
    mask = 0
    for flag in flags:
        mask |= 1 << flag
    return mask


_BENEFICIAL_MASK = _flag_mask(BENEFICIAL_GEAR_FLAGS)
_EVALUATOR_MASK = _flag_mask(WARRIOR_EVALUATOR_FLAGS)


class _GearEntry(NamedTuple):
    """One partial loadout with its ``_gear_state`` reading, carried from stage to stage."""

    loadout: Loadout
    vector: tuple[int, ...]
    flags: int  # every flag of the pieces (``_flag_mask``)
    kind: tuple[object, ...]  # the reading's exact parts: hand mode, a light worn, the launcher

    @classmethod
    def read(cls, loadout: Loadout, mana_class_id=None) -> "_GearEntry":
        key, vector = _gear_state(loadout, mana_class_id)
        return cls(loadout, vector, _flag_mask(loadout.flags), (key[0], key[2], key[3]))


def _nondominated(entries: list[_GearEntry], is_current) -> list[_GearEntry]:
    """The entries of one group no earlier-sorted entry dominates, and the current partial.

    A dominates B when A has every beneficial flag of B and no axis of A's vector is lower; two
    entries of a group never hold the same flags and vector (``_compress_entries`` keeps one per
    reading), so a dominator is always strictly better.  The vectors are packed, each axis in a
    field of its own with a spare top bit: ``(a | guards) - b`` keeps every spare bit exactly
    when no axis of a is lower, one subtraction in place of a comparison per axis (n1-b life-476
    2026-12-29: the pairwise tests were most of the gear stages' seconds).
    """
    # If A dominates B, A has either more beneficial flags or the same flag
    # set and a lexicographically no-worse numeric vector. This order therefore
    # guarantees every possible dominator is visited first; no later entry can
    # invalidate an existing frontier member.
    entries.sort(
        key=lambda entry: (
            -(entry.flags & _BENEFICIAL_MASK).bit_count(),
            tuple(-value for value in entry.vector),
        )
    )
    lows = tuple(map(min, zip(*(entry.vector for entry in entries))))
    highs = tuple(map(max, zip(*(entry.vector for entry in entries))))
    width = max(high - low for low, high in zip(lows, highs)).bit_length() + 1
    guards = 0
    for _ in lows:
        guards = guards << width | 1 << (width - 1)
    frontier: list[_GearEntry] = []
    packed_by_flags: dict[int, list[int]] = {}
    for entry in entries:
        flags = entry.flags & _BENEFICIAL_MASK
        packed = 0
        for value, low in zip(entry.vector, lows):
            packed = packed << width | value - low
        dominated = False
        for other_flags, others in packed_by_flags.items():
            if other_flags & flags != flags:
                continue
            for other in others:
                if (other - packed) & guards == guards:
                    dominated = True
                    break
            if dominated:
                break
        if dominated and not is_current(entry.loadout):
            continue
        frontier.append(entry)
        packed_by_flags.setdefault(flags, []).append(packed | guards)
    return frontier


def _compress_states(
    states: Iterable[Loadout],
    *,
    processed_slots: tuple[str, ...],
    current_by_slot: dict[str, str],
    current_item_ids: frozenset[str],
    mana_class_id=None,
) -> tuple[tuple[Loadout, ...], bool]:
    kept, truncated = _compress_entries(
        (_GearEntry.read(state, mana_class_id) for state in states),
        processed_slots=processed_slots,
        current_by_slot=current_by_slot,
        current_item_ids=current_item_ids,
    )
    return tuple(entry.loadout for entry in kept), truncated


def _compress_entries(
    entries: Iterable[_GearEntry],
    *,
    processed_slots: tuple[str, ...],
    current_by_slot: dict[str, str],
    current_item_ids: frozenset[str],
) -> tuple[list[_GearEntry], bool]:
    equivalent: dict[tuple[object, ...], _GearEntry] = {}
    for entry in entries:
        key = (entry.kind, entry.flags & _EVALUATOR_MASK, entry.vector)
        incumbent = equivalent.get(key)
        if incumbent is None or _prefer_representative(
            entry.loadout, incumbent.loadout, current_item_ids
        ):
            equivalent[key] = entry

    groups: dict[tuple[object, ...], list[_GearEntry]] = defaultdict(list)
    for key, entry in equivalent.items():
        groups[(entry.kind, key[1] & ~_BENEFICIAL_MASK)].append(entry)

    def is_current(state: Loadout) -> bool:
        return _is_current_partial(state, processed_slots, current_by_slot)

    result: list[_GearEntry] = []
    for group in groups.values():
        result.extend(_nondominated(group, is_current))
    if len(result) <= MAX_GEAR_STATES_PER_PROFILE:
        return result, False

    # Each state's key once: a state and its two rings swapped share one, and the last of them
    # is the one the rankings read.
    keys = [tuple(sorted(entry.loadout.item_ids)) for entry in result]
    last_by_key = {key: entry for key, entry in zip(keys, result)}
    ranked = [last_by_key[key] for key in keys]
    flags = [entry.flags & _BENEFICIAL_MASK for entry in ranked]

    selected: dict[tuple[str, ...], _GearEntry] = {}
    for key, entry in zip(keys, result):
        if is_current(entry.loadout):
            selected[key] = entry

    # Every ranking breaks its ties by the flag count, then the key: sorted by those once, the
    # stable sorts below only order by the axis (or, for a flag, by the whole vector).
    by_tie_break = sorted(
        range(len(result)), key=lambda index: (-flags[index].bit_count(), keys[index]))
    rankings: list[list[int]] = [
        sorted(by_tie_break, key=lambda index: -ranked[index].vector[axis])
        for axis in range(len(ranked[0].vector))
    ]
    by_vector = sorted(
        by_tie_break, key=lambda index: tuple(-value for value in ranked[index].vector))
    owned_flags = 0
    for mask in flags:
        owned_flags |= mask
    for flag in range(owned_flags.bit_length()):
        if owned_flags >> flag & 1:
            rankings.append([index for index in by_vector if flags[index] >> flag & 1])

    rank = 0
    while len(selected) < MAX_GEAR_STATES_PER_PROFILE:
        added = False
        for ranking in rankings:
            if rank >= len(ranking):
                continue
            index = ranking[rank]
            key = keys[index]
            if key not in selected:
                selected[key] = result[index]
                added = True
                if len(selected) >= MAX_GEAR_STATES_PER_PROFILE:
                    break
        if not added and all(rank + 1 >= len(ranking) for ranking in rankings):
            break
        rank += 1
    return list(selected.values()), True


def _slot_choices(
    slot: str,
    legal: tuple[OwnedEquipment, ...],
    pinned: Mapping[str, OwnedEquipment],
    *,
    required: bool = False,
) -> tuple[OwnedEquipment | None, ...]:
    if slot in pinned:
        return (pinned[slot],)
    if slot in {SLOT_MAIN_RING, SLOT_SUB_RING}:
        candidates = tuple(item for item in legal if item.item.tval == 45)
    else:
        candidates = tuple(item for item in legal if slot_for(item.item) == slot)
    return candidates if required else (None, *candidates)


def _with_piece(entry: _GearEntry, piece: _GearEntry, empty: _GearEntry) -> _GearEntry:
    """``entry`` with one more piece, whose own reading (worn alone) is ``piece``.

    Every axis of ``_gear_state`` is a sum over the pieces (the light's quality and the
    launcher's enchantments have one slot each), so the reading is the two added, less the
    ``empty`` one; read from the whole loadout again it cost every stage the pieces so far.
    """
    loadout = Loadout((*entry.loadout.slots, *piece.loadout.slots), entry.loadout.hand_mode)
    return _GearEntry(
        loadout,
        tuple([worn + added - bare for worn, added, bare
               in zip(entry.vector, piece.vector, empty.vector)]),
        entry.flags | piece.flags,
        (entry.kind[0], entry.kind[1] or piece.kind[1], entry.kind[2] or piece.kind[2]),
    )


def _gear_states(
    legal: tuple[OwnedEquipment, ...],
    *,
    hand_mode: str,
    current_by_slot: dict[str, str],
    current_item_ids: frozenset[str],
    pinned: Mapping[str, OwnedEquipment],
    require_light: bool,
    required_flags: frozenset[int],
    mana_class_id=None,
) -> tuple[tuple[Loadout, ...], bool]:
    empty = _GearEntry.read(Loadout((), hand_mode), mana_class_id)
    states = [empty]
    processed: tuple[str, ...] = ()
    truncated = False
    required_mask = _flag_mask(required_flags)
    for slot in GEAR_STAGES:
        processed = (*processed, slot)
        remaining_slots = GEAR_STAGES[len(processed):]
        future_flags: set[int] = set()
        for item in legal:
            item_slot = slot_for(item.item)
            if (
                item.item.tval in {21, 22, 23, 34}
                or item_slot in remaining_slots
                or (
                    item.item.tval == 45
                    and any(
                        remaining in {SLOT_MAIN_RING, SLOT_SUB_RING}
                        for remaining in remaining_slots
                    )
                )
            ):
                future_flags.update(item.flags)
        missing = required_mask & ~_flag_mask(future_flags)
        pieces = [
            None if candidate is None else _GearEntry.read(
                Loadout(((slot, candidate),), hand_mode), mana_class_id)
            for candidate in _slot_choices(
                slot,
                legal,
                pinned,
                required=require_light and slot == SLOT_LIGHT,
            )
        ]
        expanded: list[_GearEntry] = []
        for state in states:
            main_ring = state.loadout.item_at(SLOT_MAIN_RING) if slot == SLOT_SUB_RING else None
            for piece in pieces:
                if (
                    piece is not None
                    and main_ring is not None
                    and piece.loadout.slots[0][1].id == main_ring.id
                ):
                    continue
                grown = state if piece is None else _with_piece(state, piece, empty)
                if grown.flags & missing == missing:
                    expanded.append(grown)
        states, stage_truncated = _compress_entries(
            expanded,
            processed_slots=processed,
            current_by_slot=current_by_slot,
            current_item_ids=current_item_ids,
        )
        truncated = truncated or stage_truncated
    return tuple(entry.loadout for entry in states), truncated


@dataclass
class WarriorLoadoutSearch:
    items: tuple[OwnedEquipment, ...]
    current_item_ids: frozenset[str] = frozenset()
    pinned: Mapping[str, OwnedEquipment] = field(default_factory=dict)
    excluded_item_ids: frozenset[str] = frozenset()
    require_light: bool = False
    required_flags: frozenset[int] = frozenset()
    # A realm caster's class (caster_mana): its mana components join the dominance tests.
    mana_class_id: int | None = None
    truncated: bool = field(default=False, init=False)

    def __iter__(self) -> Iterator[Loadout]:
        legal_items = [
            item for item in self.items
            if item.exploration_legal and item.id not in self.excluded_item_ids
        ]
        protected_ids = self.current_item_ids.union(
            item.id for item in self.pinned.values()
        )
        legal = _deduplicate_slot_copies(
            tuple(
                [
                    *legal_items,
                    *(
                        item
                        for item in self.pinned.values()
                        if item not in legal_items
                    ),
                ]
            ),
            self.current_item_ids,
            self.pinned,
        )
        legal = _prune_dominated_catalog(legal, protected_ids, self.mana_class_id)
        legal = _deduplicate_melee_weapons(legal, protected_ids)
        current_by_slot = {
            item.equipped_slot: item.id
            for item in legal
            if item.id in self.current_item_ids and item.equipped_slot is not None
        }
        configurations_by_mode = defaultdict(list)
        for hands in hand_configurations(legal, self.pinned):
            configurations_by_mode[hands.mode].append(hands)

        gear_by_profile: dict[str, tuple[tuple[Loadout, ...], bool]] = {}
        for mode, configurations in configurations_by_mode.items():
            profile = (
                mode
                if mode in {"two_handed", "dual_wield"}
                else "one_handed"
            )
            cached = gear_by_profile.get(profile)
            if cached is None:
                cached = _gear_states(
                    legal,
                    hand_mode=profile,
                    current_by_slot=current_by_slot,
                    current_item_ids=self.current_item_ids,
                    pinned=self.pinned,
                    require_light=self.require_light,
                    required_flags=self.required_flags,
                    mana_class_id=self.mana_class_id,
                )
                gear_by_profile[profile] = cached
            gear_states, gear_truncated = cached
            self.truncated = self.truncated or gear_truncated
            for hands in configurations:
                for gear in gear_states:
                    slots = list(gear.slots)
                    if hands.main is not None:
                        slots.append((SLOT_MAIN_HAND, hands.main))
                    if hands.sub is not None:
                        slots.append((SLOT_SUB_HAND, hands.sub))
                    loadout = Loadout(tuple(slots), hands.mode)
                    if not self.required_flags.issubset(loadout.flags):
                        continue
                    yield loadout


def enumerate_warrior_loadouts(
    items: Iterable[OwnedEquipment],
    *,
    current_item_ids: frozenset[str] = frozenset(),
    pinned: Mapping[str, OwnedEquipment] | None = None,
    excluded_item_ids: frozenset[str] = frozenset(),
    require_light: bool = False,
    required_flags: frozenset[int] = frozenset(),
    mana_class_id: int | None = None,
) -> WarriorLoadoutSearch:
    """Yield the exact nondominated Warrior loadout representatives."""
    return WarriorLoadoutSearch(
        tuple(items), current_item_ids, pinned or {}, excluded_item_ids,
        require_light, required_flags, mana_class_id,
    )


@dataclass
class WarriorSingleSlotSearch:
    """Single-slot-swap variants of the confirmed current loadout.

    A large owned catalog makes the full combinatorial WarriorLoadoutSearch
    exceed the optimizer's time budget: a live 51-item catalog produced ~51,000
    candidates that both timed out the 25 s search and tripped the bot's 90 s
    decision watchdog inside the evaluator.  This bounded generator yields the
    current loadout plus every candidate that differs from it in exactly one
    slot, reusing the same legality and catalog-compression rules.  It finds
    one-swap (local) optima; repeated town optimizations hill-climb toward the
    global best.  Cost is O(slots x catalog) instead of the combinatorial
    product.
    """

    items: tuple[OwnedEquipment, ...]
    current_item_ids: frozenset[str] = frozenset()
    pinned: Mapping[str, OwnedEquipment] = field(default_factory=dict)
    excluded_item_ids: frozenset[str] = frozenset()
    require_light: bool = False
    required_flags: frozenset[int] = frozenset()
    # The loadout whose neighbours are yielded; None is the worn loadout.
    seed: Loadout | None = None
    # The depth-ability flags (ABILITY_FLAG) the items must supply, those the
    # character lacks intrinsically: the flags of the requirement repairs.
    repair_flags: frozenset[int] = frozenset()
    # device_skill.StaffGate of an owned *Destruction* staff: the device-skill
    # completions below build the sets that make it reliable.
    staff_gate: object | None = None
    # The depth gates' permanent speeds (SpeedGate): the speed completions below
    # build the sets that reach them.
    speed_gates: tuple = ()
    # A realm caster's class (caster_mana): its mana components join the catalog's dominance.
    mana_class_id: int | None = None
    truncated: bool = field(default=False, init=False)

    def __iter__(self) -> Iterator[Loadout]:
        legal_items = [
            item
            for item in self.items
            if item.exploration_legal and item.id not in self.excluded_item_ids
        ]
        current = (
            current_loadout(self.items) if self.seed is None else self.seed
        )
        # An excluded piece (a banned one, equipment_rules.loadout_banned_item_ids) is in no
        # yielded set, the seed's own included: the seed is taken with it off (its slot empty),
        # unless a curse pins it there.
        pinned_ids = frozenset(item.id for item in self.pinned.values())
        if any(item.id in self.excluded_item_ids and item.id not in pinned_ids
               for _, item in current.slots):
            current = Loadout(tuple(
                (name, item) for name, item in current.slots
                if item.id not in self.excluded_item_ids or item.id in pinned_ids),
                current.hand_mode)
        seed_ids = self.current_item_ids.union(current.item_ids)
        protected_ids = seed_ids.union(
            item.id for item in self.pinned.values()
        )
        legal = _deduplicate_slot_copies(
            tuple(
                [
                    *legal_items,
                    *(
                        item
                        for item in self.pinned.values()
                        if item not in legal_items
                    ),
                ]
            ),
            seed_ids,
            self.pinned,
        )
        legal = _prune_dominated_catalog(legal, protected_ids, self.mana_class_id)
        legal = _deduplicate_melee_weapons(legal, protected_ids)

        base = {name: item for name, item in current.slots}
        main0 = base.get(SLOT_MAIN_HAND)
        sub0 = base.get(SLOT_SUB_HAND)
        main0_id = main0.id if main0 is not None else None
        sub0_id = sub0.id if sub0 is not None else None
        non_hand = {
            name: item
            for name, item in current.slots
            if name not in (SLOT_MAIN_HAND, SLOT_SUB_HAND)
        }

        seen: set[tuple[frozenset[str], str]] = set()

        def accept(loadout: Loadout) -> Loadout | None:
            if not self.required_flags.issubset(loadout.flags):
                return None
            key = (loadout.item_ids, loadout.hand_mode)
            if key in seen:
                return None
            seen.add(key)
            return loadout

        # Every single swap, accepted or not, as (slot changes, hand mode);
        # the requirement repairs below pair them.
        moves: list[tuple[dict[str, OwnedEquipment | None], str | None]] = []

        def build(chosen) -> Loadout | None:
            new_slots = dict(base)
            mode = current.hand_mode
            for changes, hand_mode in chosen:
                for name, item in changes.items():
                    if item is None:
                        new_slots.pop(name, None)
                    else:
                        new_slots[name] = item
                if hand_mode is not None:
                    mode = hand_mode
            ids = [item.id for item in new_slots.values()]
            if len(ids) != len(set(ids)):
                return None
            return Loadout(tuple(new_slots.items()), mode)

        # Always keep the current loadout as a candidate so the optimizer can
        # retain it when no single swap improves on it.
        kept = accept(current)
        if kept is not None:
            yield kept

        # Non-hand single-slot swaps (rings, then the fixed armour/bow/light
        # slots).  Reuse _slot_choices for per-slot legality and the light
        # requirement.
        for slot in GEAR_STAGES:
            required = self.require_light and slot == SLOT_LIGHT
            choices = _slot_choices(slot, legal, self.pinned, required=required)
            occupant = base.get(slot)
            occupant_id = occupant.id if occupant is not None else None
            for choice in choices:
                choice_id = choice.id if choice is not None else None
                if choice_id == occupant_id:
                    continue
                new_slots = dict(base)
                if choice is None:
                    new_slots.pop(slot, None)
                else:
                    if slot in (SLOT_MAIN_RING, SLOT_SUB_RING):
                        other = (
                            SLOT_SUB_RING
                            if slot == SLOT_MAIN_RING
                            else SLOT_MAIN_RING
                        )
                        other_item = new_slots.get(other)
                        if other_item is not None and other_item.id == choice_id:
                            continue
                    new_slots[slot] = choice
                moves.append(({slot: choice}, None))
                variant = accept(Loadout(tuple(new_slots.items()), current.hand_mode))
                if variant is not None:
                    yield variant

        # Hand single-slot swaps: change the main weapon or the sub shield/
        # off-weapon while holding the other hand, reusing hand_configurations
        # for two-handed/shield/dual-wield legality and the resulting hand_mode.
        for hands in hand_configurations(legal, self.pinned):
            hand_main_id = hands.main.id if hands.main is not None else None
            hand_sub_id = hands.sub.id if hands.sub is not None else None
            if hand_main_id == main0_id and hand_sub_id == sub0_id:
                continue
            main_changed = hand_main_id != main0_id
            sub_changed = hand_sub_id != sub0_id
            if main_changed and not sub_changed:
                single = True
            elif sub_changed and not main_changed:
                single = True
            elif main_changed and sub_changed and hands.sub is None:
                # A two-handed weapon forces the sub hand empty; treat the swap
                # as a single main-hand move rather than two changes.
                single = True
            else:
                single = False
            if not single:
                continue
            new_slots = dict(non_hand)
            if hands.main is not None:
                new_slots[SLOT_MAIN_HAND] = hands.main
            if hands.sub is not None:
                new_slots[SLOT_SUB_HAND] = hands.sub
            moves.append(({SLOT_MAIN_HAND: hands.main, SLOT_SUB_HAND: hands.sub},
                          hands.mode))
            variant = accept(Loadout(tuple(new_slots.items()), hands.mode))
            if variant is not None:
                yield variant

        # Requirement repairs: a swap that adds a depth ability (the
        # DEPTH_ABILITY_REQUIREMENTS flags in ``repair_flags``) but takes off one
        # the seed wears, paired with a swap in another slot that puts every lost
        # one back.  One swap at a time could never reach such a set: n1-b
        # life-397 (2026-11-14) kept the 賢者のアミュレット for its Free Action
        # while the テレパシーのアミュレット (the 50F addition) waited in the
        # Home with four Free Action gauntlets, so the amulet alone lost Free
        # Action (refused, required from 20F) and the gauntlets alone unlocked
        # nothing; the destination stayed at 49F.  A pair keeps every depth
        # ability the seed wears, so it never drops a requirement the seed
        # meets; the optimizer's band descent still decides whether it wins.
        depth_flags = self.repair_flags
        held = current.flags & depth_flags
        for gain in moves:
            gained_set = build((gain,))
            if gained_set is None:
                continue
            added = (gained_set.flags & depth_flags) - held
            if not added or held.issubset(gained_set.flags):
                continue
            for repair in moves:
                if repair is gain or set(repair[0]) & set(gain[0]):
                    continue
                pair = build((gain, repair))
                if pair is None or not (held | added).issubset(pair.flags):
                    continue
                variant = accept(pair)
                if variant is not None:
                    yield variant

        yield from self._gate_completions(self.staff_gate, current, moves, build, accept)
        for gate in self.speed_gates:
            yield from self._gate_completions(
                gate, current, moves, build, accept,
                per_group=SPEED_COMPLETION_MOVES_PER_SLOT, limit=SPEED_COMPLETION_LIMIT,
                reach_best=True)

    def _gate_completions(self, gate, current, moves, build, accept, *,
                          per_group: int | None = None,
                          limit: int | None = None,
                          reach_best: bool = False) -> Iterator[Loadout]:
        """The sets that make an owned *Destruction* staff reliable (``staff_gate``).

        Owner 2026-11-15 「装備で魔法道具使用能力を向上させて杖の成功率を上げることで
        先に進むことができる」: n1-a life-525 (a Lv37 warrior, device skill 31) owned
        eleven staves of *Destruction* at 1.4% while the Home held the 魔力支配の革
        グローブ (+3) and the 魔法道具支配のアミュレット (+1): +32 makes 63, 84.6%.
        No one swap reaches the skill and none scores better alone, so the 50F
        band never had a set.  Each combination of the swaps that raise the skill
        (one swap per slot, none added once the skill is reached) is built
        with every swap in another slot that adds a missing depth ability (the
        telepathy from 50F), and, when the set takes off one the seed wears, with
        a swap in a further slot that puts every lost one back.  A set never
        drops a depth ability the seed wears; the band descent decides whether it
        wins.

        The same completions reach a depth's permanent speed (``SpeedGate``: the 70F speed +10
        and the 81F speed +25, policy_constants.required_speed).  n1-c life-222 (2026-11-25,
        Magic-Eater Lv47-48 on Angband 80F, a Home past the single-slot threshold) held
        ★ハーゲンのスピア (+3) from 04:09 and ☆破隼 (+3) from 15:57 in the Home, both fully
        known, with +19 worn: only the two swaps together make +25, neither alone scored
        better at 80F, and the 81F band had no set until the level 49 made the spear the 80F
        choice at 19:46.  A speed gate keeps the ``per_group`` swaps of each slot group that
        add the most speed, and completes at most ``limit`` combinations.

        ``reach_best`` (the speed gates): when no combination reaches the gate, the combinations
        that reach the ``REACH_BEST_LEVELS`` highest speeds the owned swaps make are completed
        instead (the fastest alone may lose: a dual-wielded +2 costs blows), so the current
        band can still take the fastest set it can wear.  A lost depth ability is put back by
        one swap or, when no one swap holds them all, by two in two further slots
        (``REPAIR_PAIR_LIMIT`` pairs per combination).  n1-c life-228 (2026-12-03 02:49, Zombie
        Magic-Eater Lv50 on 90F, a Home of 159 pieces): +12 worn with the 秩序の指輪 (confusion
        and chaos) beside the Ring of Speed (+10) while six more Rings of Speed (+9, +9, +9, +8,
        +5, +3) waited in the Home.  The 91F +25 was out of reach (+21 at most), so no completion
        was built, and a ring in place of the 秩序の指輪 loses both resistances, which the Home
        holds only in two slots (the 耐性のアミュレット, the ★北極の聖獣ムックの毛皮のクローク):
        the +21 set the 90F band prefers was never a candidate.
        """
        if gate is None or gate.opens(current):
            return
        seed_skill = gate.skill(current)
        raising = [(move, gate.skill(one)) for move in moves
                   if (one := build((move,))) is not None and gate.skill(one) > seed_skill]

        def slots(chosen) -> set[str]:
            return {name for changes, _mode in chosen for name in changes}

        # One swap per slot group (a ring slot, the two hands, each armour slot),
        # the groups taken in order; a combination that reaches the skill is not
        # extended, so no swap is added past the skill.
        groups: dict[frozenset[str], list] = {}
        for move, skill in raising:
            groups.setdefault(frozenset(move[0]), []).append((move, skill))
        order = [
            [move for move, _skill in (
                sorted(group, key=lambda entry: -entry[1])[:per_group]
                if per_group is not None else group)]
            for group in groups.values()
        ]
        skills_seen: set[int] = set()

        def extend(start: int, chosen: tuple, reached, least: list) -> None:
            for index in range(start, len(order)):
                for move in order[index]:
                    if limit is not None and len(least) >= limit:
                        return
                    combined = chosen + (move,)
                    loadout = build(combined)
                    if loadout is None:
                        continue
                    skills_seen.add(gate.skill(loadout))
                    if reached(loadout):
                        least.append(combined)
                    else:
                        extend(index + 1, combined, reached, least)

        least: list[tuple] = []
        extend(0, (), gate.opens, least)
        rounds = [(gate.opens, least)]
        if not least and reach_best:
            # The gate is out of reach: complete the sets of the REACH_BEST_LEVELS highest
            # skills the swaps make instead, so the band can take the fastest set it wears.
            rounds = []
            for target in sorted((skill for skill in skills_seen if skill > seed_skill),
                                 reverse=True)[:REACH_BEST_LEVELS]:
                def reached(loadout, target=target) -> bool:
                    return gate.skill(loadout) >= target
                least = []
                extend(0, (), reached, least)
                rounds.append((reached, least))
        for reached, least in rounds:
            yield from self._complete(least, reached, current, moves, build, accept, slots)

    def _complete(self, least, reached, current, moves, build, accept,
                  slots) -> Iterator[Loadout]:
        """The sets of the combinations ``least`` that keep every depth ability the seed wears
        (``_gate_completions``): with a gain in a further slot, then one repair swap or two."""
        depth_flags = self.repair_flags
        held = current.flags & depth_flags
        for chosen in least:
            taken = slots(chosen)
            gains = [()] + [(gain,) for gain in moves
                            if not set(gain[0]) & taken
                            and (one := build((gain,))) is not None
                            and (one.flags & depth_flags) - held]
            for gain in gains:
                combined = build(chosen + gain)
                if combined is None or not reached(combined):
                    continue
                wanted = held | (combined.flags & depth_flags)
                if held.issubset(combined.flags):
                    variant = accept(combined)
                    if variant is not None:
                        yield variant
                    continue
                busy = taken | slots(gain)
                repaired_once = False
                for repair in moves:
                    if set(repair[0]) & busy:
                        continue
                    repaired = build(chosen + gain + (repair,))
                    if (repaired is None or not reached(repaired)
                            or not wanted.issubset(repaired.flags)):
                        continue
                    repaired_once = True
                    variant = accept(repaired)
                    if variant is not None:
                        yield variant
                if not repaired_once:
                    yield from self._pair_repairs(
                        chosen + gain, combined, wanted, busy, moves, build, accept, reached)

    @staticmethod
    def _pair_repairs(chosen, combined, wanted, busy, moves, build, accept,
                      reached) -> Iterator[Loadout]:
        """Two swaps in two further slots that together put back the depth abilities
        ``chosen`` took off (``wanted`` minus ``combined``'s), when no one swap holds them all;
        at most ``REPAIR_PAIR_LIMIT`` pairs."""
        lost = wanted - combined.flags
        helpers = []
        for move in moves:
            if set(move[0]) & busy:
                continue
            gives = frozenset().union(
                *(item.flags for item in move[0].values() if item is not None)) & lost
            if gives:
                helpers.append((move, gives))
        found = 0
        for index, (first, first_gives) in enumerate(helpers):
            for second, second_gives in helpers[index + 1:]:
                if set(first[0]) & set(second[0]) or not lost <= first_gives | second_gives:
                    continue
                repaired = build(chosen + (first, second))
                if (repaired is None or not reached(repaired)
                        or not wanted.issubset(repaired.flags)):
                    continue
                variant = accept(repaired)
                if variant is not None:
                    yield variant
                    found += 1
                    if found >= REPAIR_PAIR_LIMIT:
                        return


def enumerate_single_slot_variants(
    items: Iterable[OwnedEquipment],
    *,
    current_item_ids: frozenset[str] = frozenset(),
    pinned: Mapping[str, OwnedEquipment] | None = None,
    excluded_item_ids: frozenset[str] = frozenset(),
    require_light: bool = False,
    required_flags: frozenset[int] = frozenset(),
    seed: Loadout | None = None,
    repair_flags: frozenset[int] = frozenset(),
    staff_gate=None,
    speed_gates: tuple = (),
    mana_class_id: int | None = None,
) -> WarriorSingleSlotSearch:
    """Yield ``seed`` (the current loadout by default) plus its single-slot-swap
    neighbours, the requirement repairs of ``repair_flags``, the device-skill
    completions of ``staff_gate`` and the speed completions of ``speed_gates``."""
    return WarriorSingleSlotSearch(
        tuple(items), current_item_ids, pinned or {}, excluded_item_ids,
        require_light, required_flags, seed, repair_flags, staff_gate, speed_gates,
        mana_class_id,
    )


# The speed completions' bounds (WarriorSingleSlotSearch._gate_completions): a large Home
# holds many pieces of +1 or +2 speed.
SPEED_COMPLETION_MOVES_PER_SLOT = 2
SPEED_COMPLETION_LIMIT = 32
# The two-swap repairs of one completion (WarriorSingleSlotSearch._pair_repairs).
REPAIR_PAIR_LIMIT = 4
# The skills an out-of-reach speed gate completes instead, highest first (_gate_completions).
REACH_BEST_LEVELS = 2


@dataclass(frozen=True)
class SpeedGate:
    """A depth's permanent speed as a gate of the single-slot search's completions.

    ``base_speed`` is the character's permanent speed without gear (the evaluator's
    ``WarriorDefenseInputs.base_speed``); the gear adds the pval of every worn piece with the
    speed flag, as the evaluator's ``player_speed``."""

    base_speed: int
    minimum: int

    def skill(self, loadout: Loadout) -> int:
        return _pval_total(loadout, TR_SPEED)

    def opens(self, loadout: Loadout) -> bool:
        return self.base_speed + self.skill(loadout) >= self.minimum


def speed_gates(base_speed: int, minima: Iterable[int]) -> tuple[SpeedGate, ...]:
    """A SpeedGate for each depth speed of ``minima`` (policy_constants.SPEED_GATE_MINIMA)."""
    return tuple(SpeedGate(base_speed, minimum) for minimum in sorted(set(minima)))



# The rank keys ``FinaleFigures.rank_key`` remembers at once.  n1-c 2026-12-21: the background
# worker died four times with MemoryError in this memo at its 1 GiB address-space ceiling
# (loadout_worker, peak RSS 758 MB; the worker's other jobs peaked at 78-325 MB).  An entry is
# two short tuples and a frozenset of flags; at an estimated few hundred bytes each (not
# measured) this many stay well under 100 MB.
FINALE_RANK_MEMO_LIMIT = 200_000


@dataclass(frozen=True)
class FinaleFigures:
    """The character's figures the finale's order reads from a set's sums (warrior_optimization
    builds them from the evaluator's inputs, so a set's key here is its ``finale_rank``)."""

    base_speed: int
    intrinsic_flags: frozenset[int]
    intelligence: Callable[[int], int | None]
    constitution: Callable[[int], int]
    max_hp: Callable[[int], int]
    power_success: Callable[[int, frozenset[int]], int | None]
    # Mana Storm's casts per full MP (the SPELL style; None for the others): with
    # ``power_success`` warrior_loadout_evaluator ``finale_attack_figures``.
    spell_casts: Callable[[int, frozenset[int]], int | None] = lambda int_bonus, flags: None
    # The lowest INT line any set of this style is judged by (the bound of ``stats_reachable``).
    intelligence_minimum: int = FINALE_INT_MINIMUM_SUSTAINED

    def rank_key(self, speed: int, int_bonus: int, con_bonus: int, flags: frozenset[int]) -> tuple:
        memo = self.__dict__.get("_memo")
        if memo is None:
            memo = {}
            object.__setattr__(self, "_memo", memo)
        args = (speed, int_bonus, con_bonus, flags)
        key = memo.get(args)
        if key is None:
            if len(memo) >= FINALE_RANK_MEMO_LIMIT:
                # A cache of the pure ``_rank_key``: emptying it only recomputes the same keys.
                memo.clear()
            key = memo[args] = self._rank_key(speed, int_bonus, con_bonus, flags)
        return key

    def _rank_key(self, speed: int, int_bonus: int, con_bonus: int, flags: frozenset[int]) -> tuple:
        flags = flags | self.intrinsic_flags
        return finale_key(
            flags, self.base_speed + speed, self.power_success(int_bonus, flags),
            max_hp=self.max_hp(con_bonus), intelligence=self.intelligence(int_bonus),
            constitution=self.constitution(con_bonus), int_bonus=int_bonus, con_bonus=con_bonus,
            spell_casts=self.spell_casts(int_bonus, flags))


@dataclass(frozen=True)
class FinaleSearchResult:
    loadouts: tuple[Loadout, ...]
    complete: bool
    nodes: int
    elapsed_seconds: float


# The flags that lower the absorbed Rockets' success (me_power_success): never read as a gain.
_FINALE_ADVERSE_FLAGS = frozenset({TR_NO_MAGIC, TR_HARD_SPELL})


@dataclass(frozen=True)
class _Choice:
    slots: tuple[tuple[str, OwnedEquipment], ...]
    hand_mode: str | None
    speed: int
    int_bonus: int
    con_bonus: int
    gains: frozenset[int]
    adverse: frozenset[int]
    radius: int
    lights: bool
    torch: bool
    order: int

    def dominates(self, other: "_Choice") -> bool:
        return (self.speed >= other.speed and self.int_bonus >= other.int_bonus
                and self.con_bonus >= other.con_bonus and self.gains >= other.gains
                and self.adverse <= other.adverse and self.radius >= other.radius
                and (self.lights or not other.lights) and (other.torch or not self.torch))

    def projection(self) -> tuple:
        return (self.speed, self.int_bonus, self.con_bonus, self.gains, self.adverse,
                self.radius, self.lights, self.torch)


def _finale_choice(slots, hand_mode, relevant: frozenset[int], order: int) -> _Choice:
    items = [item for _, item in slots]
    flags = frozenset().union(*(item.flags for item in items)) if items else frozenset()
    light = next((item for slot, item in slots if slot == SLOT_LIGHT), None)
    return _Choice(
        tuple(slots), hand_mode,
        sum(item.item.pval for item in items if TR_SPEED in item.flags),
        sum(item.item.pval for item in items if TR_INT in item.flags),
        sum(item.item.pval for item in items if FINALE_TR_CON in item.flags),
        flags & relevant, flags & _FINALE_ADVERSE_FLAGS, worn_light_radius(items),
        light is not None and not lights_nothing(light.item),
        light is not None and light.item.is_torch, order)


def _undominated(choices: list[_Choice], capacity: int = 1) -> list[_Choice]:
    """The choices fewer than ``capacity`` others dominate (an equal one earlier in the order
    counts as dominating), kept in their order."""
    kept = []
    for choice in choices:
        projection = choice.projection()
        beaten = 0
        for other in choices:
            if other is choice or not other.dominates(choice):
                continue
            if other.projection() == projection and other.order > choice.order:
                continue
            beaten += 1
            if beaten >= capacity:
                break
        if beaten < capacity:
            kept.append(choice)
    return kept


def _forced_two_handed(item: OwnedEquipment) -> bool:
    """hand_configurations: a polearm or a weapon over 9.9 lb takes both hands."""
    return item.item.tval == 22 or item.item.weight > 99


def _finale_ring_choices(legal, pinned, relevant, order) -> list[_Choice]:
    """The two ring slots as one choice: none, each ring, each pair (a pinned ring kept).

    A pair is one choice whichever hand wears which ring, so it is written with a worn ring in the
    slot it is worn in.  Written in the ids' order, n1-a life-550's finale set (2026-12-30
    00:26:14) moved its worn Ring of Speed to the other hand to take the Home's second one: both
    rings off at once, two slots over the pack's reserve (pack-space-required:2), and the finale's
    swap step waited for it until town:blocked:repetition."""
    if SLOT_MAIN_RING in pinned and SLOT_SUB_RING in pinned:
        return [_finale_choice(((SLOT_MAIN_RING, pinned[SLOT_MAIN_RING]),
                                (SLOT_SUB_RING, pinned[SLOT_SUB_RING])), None, relevant,
                               next(order))]
    rings = [item for item in legal if item.item.tval == 45]
    kept = _undominated(
        [_finale_choice(((SLOT_MAIN_RING, ring),), None, relevant, next(order)) for ring in rings],
        capacity=2)
    pool = [choice.slots[0][1] for choice in kept]
    choices = []
    for main in (None, *pool):
        for sub in (None, *pool):
            if main is not None and sub is not None and main.id >= sub.id:
                continue
            if main is None and sub is not None:
                continue
            crossed = main is not None and sub is not None and (
                main.equipped_slot == SLOT_SUB_RING or sub.equipped_slot == SLOT_MAIN_RING)
            arrangements = [(sub, main) if crossed else (main, sub)]
            if pinned:
                arrangements.append(arrangements[0][::-1])
            for first, second in arrangements:
                if SLOT_MAIN_RING in pinned and first is not pinned[SLOT_MAIN_RING]:
                    continue
                if SLOT_SUB_RING in pinned and second is not pinned[SLOT_SUB_RING]:
                    continue
                slots = tuple((slot, item) for slot, item in
                              ((SLOT_MAIN_RING, first), (SLOT_SUB_RING, second))
                              if item is not None)
                choices.append(_finale_choice(slots, None, relevant, next(order)))
    return _undominated(choices)


def _least_bonus(figure: Callable[[int], int | None], minimum: int) -> int | None:
    """The least gear bonus whose figure meets ``minimum`` (0 when the figure is not read, as
    finale_gate_failures does not judge it); None when no bonus up to 100 does."""
    for bonus in range(-100, 101):
        value = figure(bonus)
        if value is None:
            return 0
        if value >= minimum:
            return bonus
    return None


def _stat_frontiers(groups: list[list[_Choice]], needs: tuple[int, int, int]) -> list[list[tuple]]:
    """For each slot index, the (speed, INT, CON) sums the slots from there on reach together,
    only those no other one reaches in all three kept, each capped where no prefix needs more.
    The gates' search reads it: the three sums of one set, not each slot's largest of each."""
    floors = [sum(min(getattr(choice, name) for choice in group) for group in groups)
              for name in ("speed", "int_bonus", "con_bonus")]
    caps = [max(0, need - min(0, floor)) for need, floor in zip(needs, floors)]
    frontiers: list[list[tuple]] = [[(0, 0, 0)]]
    for group in reversed(groups):
        points = {(min(caps[0], speed + choice.speed), min(caps[1], int_bonus + choice.int_bonus),
                   min(caps[2], con_bonus + choice.con_bonus))
                  for speed, int_bonus, con_bonus in frontiers[0] for choice in group}
        frontiers.insert(0, [point for point in points
                             if not any(other != point and all(o >= p for o, p in zip(other, point))
                                        for other in points)])
    return frontiers


# equipment_optimizer hand_configurations' pieces: a weapon (_is_weapon, TV_HAFTED 21, TV_POLEARM
# 22, TV_SWORD 23; never TV_DIGGING 20) or a shield (_is_shield, TV_SHIELD 34).
_SHIELD_TVAL = 34
_HAND_TVALS = frozenset({21, 22, 23, _SHIELD_TVAL})


def _finale_hand_choices(legal, pinned, relevant, order) -> list[_Choice]:
    """The two hands as one choice (hand_configurations), two of each weapon kind kept.

    The hands' pieces are hand_configurations' own (``_HAND_TVALS``): a weapon or a shield.
    ``slot_for`` names no hand (it reads the armour's tvals only), so the hands were never searched:
    n1-c life-222 (2026-11-26 02:12, after Oberon) had a set meeting every gate with ★ハーゲンのスピア
    (+3 speed, dark) and ★魔術師の杖『エリリル』 (+4 INT, blindness) in the hands and
    ★サルケットス (shards) worn, and the check step stopped as check:resist_shard."""
    pool = []
    for kind in ("one", "two", "shield"):
        members = [item for item in legal
                   if item.item.tval in _HAND_TVALS
                   and (kind == "shield") == (item.item.tval == _SHIELD_TVAL)
                   and (kind == "shield" or (kind == "two") == _forced_two_handed(item))]
        kept = _undominated([_finale_choice(((SLOT_MAIN_HAND, item),), None, relevant,
                                            next(order)) for item in members], capacity=2)
        pool.extend(choice.slots[0][1] for choice in kept)
    pool.extend(item for item in pinned.values() if item not in pool)
    choices = []
    for hands in hand_configurations(pool, pinned):
        slots = tuple((slot, item) for slot, item in
                      ((SLOT_MAIN_HAND, hands.main), (SLOT_SUB_HAND, hands.sub))
                      if item is not None)
        choices.append(_finale_choice(slots, hands.mode, relevant, next(order)))
    return _undominated(choices)


def finale_exhaustive_search(
    items: Iterable[OwnedEquipment],
    figures: FinaleFigures,
    *,
    current_item_ids: frozenset[str] = frozenset(),
    pinned: Mapping[str, OwnedEquipment] | None = None,
    excluded_item_ids: frozenset[str] = frozenset(),
    require_light: bool = False,
    require_body: bool = False,
    fill_slots: frozenset[str] = frozenset(),
    required_flags: frozenset[int] = frozenset(),
    valid: Callable[[Loadout], bool] = lambda loadout: True,
    deadline: float | None = None,
    limit: int = 3,
) -> FinaleSearchResult:
    """The sets of the owned gear first in the finale's order (``FinaleFigures.rank_key``, the
    equipment_optimizer ``finale_rank`` of their sums), over every combination of the slots.

    Owner 2026-11-24 「装備が最適化されていない。もう少しなんとかならんか」: with 44 owned items or
    more the loadout search climbs one slot at a time (WarriorSingleSlotSearch), and n1-c life-221
    (175 items) could not reach a set changing six slots at once.  The finale's order reads only
    sums and unions of the items (speed, INT, CON, the gates' and the score's flags), so the
    search is exact here: in each slot (the two rings and the two hands taken as one choice each)
    a choice another one dominates on those figures is dropped, then a branch and bound over the
    slots keeps the ``limit`` best keys, a branch whose best possible key (the remaining slots'
    largest sums and every flag they hold) is no better than the ``limit``-th found being cut.
    Every slot an owned piece can fill stays filled (``fill_slots``, the body under
    ``require_body``, the light under ``require_light``) as the optimizer's armour-fill tier asks;
    ``valid`` is the optimizer's static requirements.  The optimizer scores the sets returned with
    the evaluator (the ordinary comparison breaks the order's ties).  ``deadline``
    (``time.monotonic``): a search stopped there returns the best found, ``complete`` False."""
    started = monotonic()
    pinned = dict(pinned or {})
    legal = [item for item in items
             if item.exploration_legal and item.id not in excluded_item_ids]
    legal.extend(item for item in pinned.values() if item not in legal)
    # The current pieces first: an equal choice keeps the worn one.
    legal.sort(key=lambda item: (item.id not in current_item_ids, item.id))
    relevant = (FINALE_RESISTANCES | frozenset(FINALE_IMMUNITY_ELEMENT)
                | {TR_RES_CURSE, TR_RES_BLIND, TR_RES_LITE, TR_TELEPATHY, TR_DEC_MANA,
                   TR_EASY_SPELL, TR_SUST_INT} | required_flags)
    order = iter(range(1 << 30))
    groups: list[list[_Choice]] = [
        _finale_ring_choices(legal, pinned, relevant, order),
        _finale_hand_choices(legal, pinned, relevant, order),
    ]
    for slot in FIXED_SLOTS:
        if slot in pinned:
            groups.append([_finale_choice(((slot, pinned[slot]),), None, relevant, next(order))])
            continue
        candidates = [_finale_choice(((slot, item),), None, relevant, next(order))
                      for item in legal if slot_for(item.item) == slot]
        required = ((slot == SLOT_LIGHT and require_light) or slot in fill_slots
                    or (slot == SLOT_BODY and require_body)) and candidates
        if not required:
            candidates.append(_finale_choice((), None, relevant, next(order)))
        groups.append(_undominated(candidates))
    groups = [group for group in groups if group]
    for group in groups:
        group.sort(key=lambda choice: (-choice.speed, -len(choice.gains), -choice.int_bonus,
                                       -choice.con_bonus, choice.order))
    # The fewest choices first: the bound tightens before the wide slots branch.
    groups.sort(key=len)
    count = len(groups)
    best_speed = [0] * (count + 1)
    best_int = [0] * (count + 1)
    best_con = [0] * (count + 1)
    gains_left: list[frozenset[int]] = [frozenset()] * (count + 1)
    for index in range(count - 1, -1, -1):
        group = groups[index]
        best_speed[index] = best_speed[index + 1] + max(choice.speed for choice in group)
        best_int[index] = best_int[index + 1] + max(choice.int_bonus for choice in group)
        best_con[index] = best_con[index + 1] + max(choice.con_bonus for choice in group)
        gains_left[index] = gains_left[index + 1].union(*(choice.gains for choice in group))

    nodes = 0
    least = (SPEED_GATE_MINIMUM - figures.base_speed,
             # The lower line (sustain INT, ``finale_int_minimum``): a bound never cuts a set
             # whose sustain meets the gate; each leaf is judged on its own flags.
             _least_bonus(figures.intelligence, figures.intelligence_minimum),
             _least_bonus(figures.constitution, FINALE_CON_MINIMUM))
    frontiers = (_stat_frontiers(groups, least) if None not in least else None)
    stat_memo: dict[tuple, bool] = {}

    def stats_reachable(index: int, speed: int, int_bonus: int, con_bonus: int) -> bool:
        """Whether the slots from ``index`` on can bring the three sums to the gates together."""
        key = (index, speed, int_bonus, con_bonus)
        reached = stat_memo.get(key)
        if reached is None:
            needs = (least[0] - speed, least[1] - int_bonus, least[2] - con_bonus)
            reached = stat_memo[key] = any(
                all(point >= need for point, need in zip(points, needs))
                for points in frontiers[index])
        return reached

    def run(gates_only: bool) -> tuple[tuple[Loadout, ...], bool]:
        """One branch and bound; ``gates_only`` cuts every branch whose best possible sums and
        flags miss a gate (the key's first element), and every leaf missing one."""
        nonlocal nodes
        top: list[tuple[tuple, Loadout]] = []
        chosen: list[_Choice] = []
        stopped = False

        def floor_key():
            return top[-1][0] if len(top) >= limit else None

        def leaf(speed, int_bonus, con_bonus, flags):
            key = figures.rank_key(speed, int_bonus, con_bonus, flags)
            if gates_only and not key[0]:
                return
            floor = floor_key()
            if floor is not None and key <= floor:
                return
            if any(found == key for found, _ in top):
                return
            slots = tuple(pair for choice in chosen for pair in choice.slots)
            if len({item.id for _, item in slots}) != len(slots):
                return
            mode = next((choice.hand_mode for choice in chosen if choice.hand_mode is not None),
                        "empty")
            loadout = Loadout(slots, mode)
            if not required_flags <= loadout.flags or not valid(loadout):
                return
            top.append((key, loadout))
            top.sort(key=lambda pair: pair[0], reverse=True)
            del top[limit:]

        def visit(index, speed, int_bonus, con_bonus, gains, adverse):
            nonlocal nodes, stopped
            nodes += 1
            if deadline is not None and nodes % 4096 == 0 and monotonic() > deadline:
                stopped = True
            if stopped:
                return
            if index == count:
                leaf(speed, int_bonus, con_bonus, gains | adverse)
                return
            reachable = gains | gains_left[index]
            if not required_flags <= reachable | figures.intrinsic_flags:
                return
            optimistic = figures.rank_key(
                speed + best_speed[index], int_bonus + best_int[index],
                con_bonus + best_con[index], reachable | adverse)
            if gates_only and (not optimistic[0] or frontiers is None
                               or not stats_reachable(index, speed, int_bonus, con_bonus)):
                return
            floor = floor_key()
            if floor is not None and optimistic <= floor:
                return
            for choice in groups[index]:
                chosen.append(choice)
                visit(index + 1, speed + choice.speed, int_bonus + choice.int_bonus,
                      con_bonus + choice.con_bonus, gains | choice.gains, adverse | choice.adverse)
                chosen.pop()
                if stopped:
                    return

        visit(0, 0, 0, 0, frozenset(), frozenset())
        return tuple(loadout for _, loadout in top), not stopped

    # A set meeting every gate competes alone when one is owned (equipment_optimizer
    # ``finale_conditions_met``): those sets are searched first, every branch that cannot meet the
    # gates cut, so the search over the hands' choices (n1-c life-222 2026-11-26: 200 of them,
    # about 1.3 billion combinations, not done in 8 seconds) reaches them.  None found by the
    # deadline or none owned: the whole order, the gates' count first, as before (a deadline
    # already past stops it at its first check with the best it reached).
    found, complete = run(True)
    if not found:
        found, complete = run(False)
    return FinaleSearchResult(found, complete, nodes, monotonic() - started)
