"""What may leave the character's hands: the one disposal answer (owner 2026-11-04).

Owner, on the ranking: per slot, by sale value, rank 21+ may be sold any time,
ranks 11-20 when room is needed, the top 10 are kept, artifacts are not sold
(owner 2026-11-21 「部位ごとに残す数を5位までに減らす」: the top five, ranks 6-20 for room;
``KEPT_RANKS``).  When only the kept ranks are left: 「消耗品や不用品などを整理。装備は売らない。」
When selling cannot get under the weight limit: 「基本的には上限を超えない設定なので、
停止して調査」, so the named weight stop stays.

Every sale, Home take and destroy path asks here: ``gear_tier`` for the ranking,
``held`` and ``stock_reserved`` for the gates all of them share, and the order
functions for what goes first.  The consumable and Magic-Eater device tables
keep their own modules.
"""
from __future__ import annotations

from hengbot.home_full_relief import relief_of
from dataclasses import replace
from typing import Any

from hengbot import ability_sources, best_case_gear, item_need, item_use_route, pack_weight_answer, spare_gear, town_pack_budget
from hengbot.baseitem_knowledge import item_base_cost
from hengbot.class_roles import refused_by_anti_magic
from hengbot.equipment_rules import ANTI_MAGIC_SEARCH_BANNED_FLAGS, TR_NO_AC
from hengbot.item_reservation import decision_memo, item_available
from hengbot.model import SV_STAFF_IDENTIFY, TVAL_CHEST, TVAL_ROD, TVAL_STAFF, TVAL_WAND
from hengbot.policy_constants import TORCH_THROW_MAX_DEPTH
from hengbot.store_sale import known_sale_value

KEEP, ROOM, ANY = "keep", "room", "any"
# Owner 2026-11-21 「部位ごとに残す数を5位までに減らす」 (was 10): the ordinary gear each slot
# keeps; ranks KEPT_RANKS+1..ROOM_RANKS go for room, cheapest first.  Artifacts stay protected.
KEPT_RANKS = 5
ROOM_RANKS = 20
# Home wares one town stay takes out and sells with no pressure on the Home.
SWEEP_LIMIT_PER_STAY = 3
# Home wares one town visit's sweep takes out while the Black Market's priority-ware fund
# (bm_destruction_fund) or the poverty cash sale (home_cash_sale) runs it past
# SWEEP_LIMIT_PER_STAY; the rest waits for a later visit and the departure goes on (policy_home
# ``_count_home_sweep_ware``).  n1-b life-443 2026-12-09 20:20-20:43 (bot-8cd837ccb): the fund
# for a 77,921-gold *Destruction* staff sold 22 Home wares one round trip each, about 60 wall
# seconds a ware, and the visit was retired on the server's 20-minute surface rule with the
# staff still unbought.  Taken in batches (at most what the pack holds above the sweep's
# reserve, ``_home_junk_sweep_capacity``: 9 of that pack's 14 free slots), 18 is two full
# batches; that Magic-Eater's weight held its batches to 1-5 weapons, and the simulated visit
# (tests/test_n1b_443_junk_sweep_1209_recorded.py) sold the fund's 16 wares (18 with the 2 junk
# wares before) in 7 batches and about 100 decisions, then read its recall.
SWEEP_URGENT_LIMIT_PER_VISIT = 18

SLOT_BY_TVAL = {
    19: "launcher", 20: "digger", 21: "melee", 22: "melee", 23: "melee",
    30: "feet", 31: "arms", 32: "head", 33: "head", 34: "shield", 35: "cloak",
    36: "body", 37: "body", 38: "body", 40: "neck", 45: "ring",
}


def sale_value(policy: Any, item: Any) -> int:
    """The known per-item value every ranking and order compares."""
    return max(0, known_sale_value(item, item_base_cost(item, policy._baseitem_costs)) or 0)


def _ranks(policy: Any, snapshot: Any) -> dict:
    """Signature -> best rank in its slot, over worn, pack and Home rows."""
    rows: dict[str, list] = {}
    for item in (*snapshot.equipment, *snapshot.inventory, *policy._home_knowledge_items):
        slot = SLOT_BY_TVAL.get(item.tval)
        if slot is not None and item.known and not item.is_artifact and getattr(item, "slot", None) != "home-surplus":
            rows.setdefault(slot, []).append(
                (-sale_value(policy, item), policy._item_signature(item)))
    ranks: dict = {}
    for row in rows.values():
        for position, (_, signature) in enumerate(sorted(row), 1):
            ranks.setdefault(signature, position)
    return ranks


def gear_rank(policy: Any, snapshot: Any, item: Any) -> int | None:
    """The piece's rank in its slot by sale value; None when unranked."""
    ranks = decision_memo(policy, "gear-ranks", snapshot, None, lambda: _ranks(policy, snapshot))
    return ranks.get(policy._item_signature(item))


def gear_tier(policy: Any, snapshot: Any, item: Any, ranks: dict | None = None) -> str:
    """KEEP (top ``KEPT_RANKS``), ROOM (to ``ROOM_RANKS``) or ANY (21+); anything unranked is kept.

    Without a current Home census the rank is unknown, so nothing is released,
    except the ware the relief already chose from a census and has taken out.
    ``ranks`` is ``_ranks`` of this board when the caller asks many pieces.

    A piece something needs (item_need ``keep_reason``: worn, the target loadout's, the only
    source of a depth ability -- owner Q3 「深さの条件を満たす唯一の品は全ての深さで優先して残し
    （売らない・闇市の資金にしない）」 --, the transaction's, ...) is kept before the named
    artifacts, the fund and the rank (equipment review E6).
    """
    if item_need.needed(policy, snapshot, item):
        return KEEP
    if item.is_artifact:
        # Owner 2026-11-20: the named artifacts go once 50F is reached (sellable_artifacts).
        from hengbot import sellable_artifacts
        return ANY if sellable_artifacts.listed(policy, snapshot, item) else KEEP
    if sensed_plain(item):
        # Plain by its sensing (``sensed_plain``): no identification changes its worth.
        return ANY
    if best_case_gear.sold_unread(policy, item):
        # Whatever it hides, no set the search chooses wears it (coordinator 2026-12-25, D1): its
        # rank among the read pieces does not keep it.
        return ANY
    if not item.known or SLOT_BY_TVAL.get(item.tval) is None:
        return KEEP
    from hengbot import bm_destruction_fund
    if bm_destruction_fund.releases(policy, snapshot, item):
        # Owner 2026-11-07: Home's spare weapons and body armour, ranks 2-10
        # too, pay for the Black Market's Staff of *Destruction*.
        return ANY
    if not policy._home_knowledge_current:
        # The relief's chosen ware, and the cap tidy's batch taken out on this trip.
        relief = relief_of(policy)
        released = ({relief.rank_released, *(entry[0] for entry in relief.carried)}
                    if relief is not None else ())
        return ROOM if policy._item_signature(item) in released else KEEP
    rank = (ranks.get(policy._item_signature(item)) if ranks is not None
            else gear_rank(policy, snapshot, item))
    if rank is None:
        return KEEP
    return KEEP if rank <= KEPT_RANKS else ROOM if rank <= ROOM_RANKS else ANY


def gear_surplus(policy: Any, snapshot: Any, item: Any) -> bool:
    """May this piece go when room or weight relief is needed?  All classes."""
    if not item.is_equipment or item.is_ammo:
        # Ammunition has its own quantity/launcher reservation, applied by callers.
        return True
    if policy._sale_retains_digging_tool(snapshot, item):
        return False
    if (item.is_torch and item.known and item.fuel <= 0) or policy._is_spare_lantern(snapshot, item):
        return True
    if gear_tier(policy, snapshot, item) == KEEP:
        return False
    return item.is_digging_tool or spare_gear.released(policy, snapshot, item)


def supply_kept(policy: Any, snapshot: Any, item: Any) -> bool:
    """A supply the owner keeps at Home: never surplus to any sale or destroy.

    The consumable table's 「拾って自宅に片付ける」 kinds without 「拾って持ち歩く」 (Restore Mana,
    the stat restores, *Healing*, Life, Runes of Protection, *Destruction* scrolls ...,
    consumable_policy ``shelved_at_home``) unless no consumer uses the kind (item_use_route),
    and the never-disposed items (never_dispose ``disposal_refused``: the Restore Mana, the Staff of
    *Destruction* of a class that uses it, owner 2026-12-01), and a melee-finale candidate's
    *Healing*, Life, Heroism, Speed, *Destruction* scrolls and Runes of Protection up to the melee
    finale table's counts (melee_finale ``kept_supply``, supervisor 2026-12-05).  Owner 2026-11-19 「上限を置かない」 and
    2026-11-20 「絶対に売ってはならない」: n1-b life-411's full-Home relief sold its Restore Mana
    (11-20 02:57, 03:59, 05:36) and a Potion of Restore Life Levels (03:33).
    """
    from hengbot import consumable_policy, melee_finale, spell_finale
    from hengbot.never_dispose import disposal_refused
    return bool(disposal_refused(snapshot, item)
                or (consumable_policy.shelved_at_home(item)
                    and not item_use_route.surplus(policy, snapshot, item))
                # The melee finale's kept supplies up to the table's counts (supervisor
                # 2026-12-05, melee_finale ``kept_supply``).
                or melee_finale.kept_supply(policy, snapshot, item)
                # The Mana Storm finale's carry up to its counts (chaos-finale-mana-storm-1216,
                # spell_finale ``kept_supply``).
                or spell_finale.kept_supply(policy, snapshot, item))


def held(policy: Any, snapshot: Any, item: Any, owner: str, sink: str, *, known: bool = True) -> bool:
    """The gate every disposal path shares; ``known`` also asks for identification.

    A piece something needs is held (item_need ``keep_reason``; the only owned source of a
    depth-table ability among them, owner Q3 of the equipment review 2026-11-22)."""
    return bool(
        supply_kept(policy, snapshot, item)
        or item_need.needed(policy, snapshot, item)
        or not item_available(policy, snapshot, item, owner, sink)
        or item.is_bounty
        or policy._home_disposal.decision(policy._item_signature(item)) == "keep"
        or (known and awaits_identification(policy, snapshot, item)))


def empty_identify_staff(item: Any) -> bool:
    return (item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY
            and max(item.charges, item.pval) == 0)


def stock_reserved(policy: Any, snapshot: Any, probe: Any, item: Any, *, restock: bool = False) -> bool:
    """Retention, ownership and the purchase ladder claim this stock.

    A Home stack of a kind the untaken quest waiting for its other conditions carries stays
    in the Home (quest_supply_gate.home_keeps, owner 2026-11-19 「条件がそろってから買い自宅に置く」).
    ``restock``: the retention reserves only the pack's shortfall from the stock, a supply row
    past its kind's Home keep (home_supply_cap ``restock_take``): the kept rows hold that restock,
    so the retention is no claim on this row (taken out, it is released, ``released``)."""
    from hengbot import quest_supply_gate
    return bool(
        (not restock and policy._retention_reservation(probe, item) > 0)
        or quest_supply_gate.home_keeps(policy, snapshot, item)
        or policy._home_full_equipment_reserved(snapshot, item)
        or (policy._item_matches_purchase_rung(probe, item) and not empty_identify_staff(item)))


HOME_STOCK_SLOT = "home-surplus"
# Home keeps one refill of the pack's carry target (AMMO_CARRY_TARGET) for the worn launcher.
HOME_AMMO_KEEP = 99


def _home_stock(item: Any) -> bool:
    """A Home stack as the full-Home relief asks about it (``_home_full_sale_candidate``)."""
    return getattr(item, "slot", None) == HOME_STOCK_SLOT


TVAL_AMULET = 40
TVAL_RING = 45
JEWELRY_SLOTS = {TVAL_AMULET: 1, TVAL_RING: 2}   # worn slots of the kind (INVEN_NECK, two rings)

# The device kinds some rule of the bot uses (src/hengbot, sv-*-types.h).  A device kind
# outside this table no rule zaps, aims or uses for a class other than the Magic-Eater
# (whose absorption is item_use_route's): owner 2026-11-19 「使わない魔法道具は売る」.
DEVICE_USES = {
    (TVAL_STAFF, 4): "teleport_follower / threat_escape (Teleportation)",
    (TVAL_STAFF, 5): "identification (Identify)",
    (TVAL_STAFF, 9): "area_mapping (Mapping)",
    (TVAL_STAFF, 10): "policy_fundraising (Detect Gold)",
    (TVAL_STAFF, 12): "quest25_battle (Detect Traps)",
    (TVAL_STAFF, 13): "quest_target_search (Detect Doors)",
    (TVAL_STAFF, 15): "kill_all_patrol / quest_target_search (Detect Evil)",
    (TVAL_STAFF, 18): "arena_odds (Healing)",
    (TVAL_STAFF, 22): "speed_dose (Speed)",
    (TVAL_STAFF, 29): "destruction_means (*Destruction*)",
    (TVAL_WAND, 3): "teleport_away_carry (Teleport Other)",
    (TVAL_WAND, 4): "sealed_loot / quest25_battle (Disarming)",
    (TVAL_WAND, 5): "sealed_loot / quest25_battle (Trap/Door Destruction)",
    (TVAL_WAND, 6): "stone_to_mud_carry (Stone to Mud)",
    (TVAL_ROD, 1): "quest_target_search (Door/Stair Location)",
    (TVAL_ROD, 2): "identification (Identify)",
    (TVAL_ROD, 3): "supply-ledger:recall-rod (Recall)",
    (TVAL_ROD, 5): "area_mapping (Detection: mapping)",
    (TVAL_ROD, 6): "kill_all_patrol / quest_target_search (Detection)",
    (TVAL_ROD, 9): "arena_odds (Healing)",
    (TVAL_ROD, 13): "teleport_away_carry / teleport_follower (Teleport Other)",
    (TVAL_ROD, 14): "sealed_loot / quest25_battle (Disarming)",
}

# object-enchant/tr-types.h: what a piece gives that no rule reads (the IGNORE_* elements,
# display flags, ACTIVATE: the bot activates no equipment -- no rule sends the 'A' command).
_COSMETIC_FLAGS = frozenset({73, 74, 84, 85, 86, 87, 88, 116, 117})
# The pval abilities (TR_STR .. TR_BLOWS, TR_FORCE_WEAPON aside): each is worth the piece's pval.
_PVAL_FLAGS = frozenset(range(0, 14)) - {7}
# A drawback a dominating piece must not add: EARTHQUAKE, NO_TELE, NO_MAGIC, TY_CURSE, the
# drains and calls, the curses (ADD_*_CURSE .. SLOW_REGEN, DOWN_SAVING, NO_AC, BERS_RAGE), the
# darkness source, the elemental vulnerabilities, the self damage and PERSISTENT/VUL_CURSE.
_DRAWBACK_FLAGS = frozenset({26, 68, 69, 71, 89, 90, 91, *range(118, 138), 140, TR_NO_AC, 146,
                             149, *range(152, 157), *range(158, 163)})
# TR flag -> player.ability_sources key (bot-json-output.cpp
# make_bot_player_ability_sources_json).
_ABILITY_KEY = {
    45: "reflect", 46: "free_action", 47: "hold_exp",
    48: "resist_acid", 49: "resist_elec", 50: "resist_fire", 51: "resist_cold",
    52: "resist_pois", 53: "resist_fear", 54: "resist_lite", 55: "resist_dark",
    56: "resist_blind", 57: "resist_conf", 58: "resist_sound", 59: "resist_shard",
    60: "resist_neth", 61: "resist_nexus", 62: "resist_chaos", 63: "resist_disen",
    72: "warning", 76: "levitation", 78: "see_invisible", 79: "telepathy",
    80: "slow_digest", 81: "regenerate",
    32: "sustain_str", 33: "sustain_int", 34: "sustain_wis",
    35: "sustain_dex", 36: "sustain_con", 37: "sustain_chr",
}


def _flags_complete(item: Any) -> bool:
    """Every ability of the piece is shown: *identified*, or a plain known kind."""
    return bool(item.known and (item.fully_known or not (item.is_ego or item.is_artifact)))


def _abilities(item: Any) -> frozenset:
    return frozenset(item.known_flags) - _COSMETIC_FLAGS


def _unused_book(policy: Any, snapshot: Any, item: Any) -> bool:
    """A third or fourth realm book of no realm the character sheet shows (owner 2026-11-19
    「高位魔法書→自宅に溜め込まずに売る」).  Unread realms sell nothing.  A class whose realm
    the bot never casts (class_roles.realm_books_unusable) owns no book.  A class that casts its
    realm's spells (class_roles.casts_realm_spells, the Rogue) owns its realm's third and fourth
    books since the supervisor 2026-11-27 (realm_spells casts their spells)."""
    from hengbot.class_roles import realm_books_unusable

    own = getattr(policy, "_own_book_tvals", None)
    if own is not None and realm_books_unusable(snapshot.player.class_id):
        own = frozenset()
    return bool(own is not None and policy._is_high_value_book(item) and item.tval not in own)


def _unused_device(policy: Any, snapshot: Any, item: Any) -> bool:
    """A Home device of a kind no rule uses (``DEVICE_USES``), owner 2026-11-19.

    The Magic-Eater keeps what its absorption still raises (item_use_route's
    ``magic-eater-absorbs``, below the 99 cap).  A mana-eating character keeps the Home's
    devices while its carried food is short (policy_supply ``_mana_food_device_target``).
    """
    from hengbot.magic_eater_devices import PLAYER_CLASS_MAGIC_EATER
    from hengbot.policy_constants import FOOD_TYPE_MANA
    if (item.tval not in (TVAL_STAFF, TVAL_WAND, TVAL_ROD) or not item.known
            or not getattr(item, "aware", True) or item.is_artifact
            or (item.tval, item.sval) in DEVICE_USES):
        return False
    if (snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
            and item_use_route.has_use(policy, snapshot, item)):
        return False
    if (snapshot.player.food_type == FOOD_TYPE_MANA and item.tval != TVAL_ROD
            and policy._count_mana_food_devices(snapshot) < policy._mana_food_device_target(snapshot)):
        return False
    return True


def _innate_covered(snapshot: Any, item: Any) -> bool:
    """Jewelry whose every ability the character holds permanently (owner 2026-11-19
    「ゾンビなら絶対装備しないので売って良い」: the zombie warrior's rings of Resist Poison and
    Resist Nether).  No bonus, no unread ability; not while a mimic form shows its race."""
    if (item.tval not in JEWELRY_SLOTS or item.is_artifact or item.is_cursed
            or not _flags_complete(item) or snapshot.player.mimic_form
            or item.pval or item.to_a or item.to_h or item.to_d):
        return False
    abilities = _abilities(item)
    sources = ability_sources.ability_source_map(snapshot.player)
    return bool(abilities) and all(
        flag in _ABILITY_KEY and "permanent" in sources.get(_ABILITY_KEY[flag], ())
        for flag in abilities)


def _anti_magic_unwearable(snapshot: Any, item: Any) -> bool:
    """Gear with a known NO_MAGIC (反魔法) of a class whose ``m`` the bot uses: the loadout search
    never wears it (equipment_rules.search_banned_flags: ANTI_MAGIC_SEARCH_BANNED_FLAGS), so it is worth only its sale.  The
    supervisor 2026-11-27 (n1-a life-545's Sorcery Rogue wore ☆死天使アズリエルの革製ラージ・シールド
    {[魔}); a class that casts nothing keeps it as any other gear."""
    return bool(item.is_equipment and not item.is_ammo
                and refused_by_anti_magic(snapshot.player.class_id)
                and not ANTI_MAGIC_SEARCH_BANNED_FLAGS.isdisjoint(item.known_flags))


# Worn slots per kind of ``SLOT_BY_TVAL`` (equipment_optimizer.hand_configurations: two
# weapons when dual wielding; two rings).  The digging tool keeps its own rule
# (``_surplus_digger``).
DOMINANCE_SLOTS = {"launcher": 1, "melee": 2, "feet": 1, "arms": 1, "head": 1, "shield": 1,
                   "cloak": 1, "body": 1, "neck": 1, "ring": 2}
MELEE_TVALS = frozenset({21, 22, 23})
TVAL_BOW = 19


def _pval_on(piece: Any, flag: int) -> int:
    """What the piece's pval gives the pval ability ``flag`` (0 without the flag)."""
    return piece.pval if flag in piece.known_flags else 0


def _at_most(item: Any, other: Any) -> bool:
    """``other`` is at least as good as ``item`` on every axis the equipment evaluation reads.

    Both of one slot kind (``SLOT_BY_TVAL``).  Every ability ``item`` shows ``other`` shows too,
    adding no drawback (``_DRAWBACK_FLAGS``); every pval ability as high (``_pval_on``: a
    negative pval is a penalty ``other`` may lack); to-hit, to-dam, base AC and to-AC as high.
    A melee weapon of the same kind and weight (blows, two hands: warrior_loadout_search
    ``_item_dominance_parts``) with dice and proficiency as high; a launcher of the same kind
    (its multiplier and ammunition, equipment_optimizer ``_prefer``) no heavier with proficiency
    as high; armour no heavier (the caster's mana weight).  Jewelry weighs alike.
    """
    if SLOT_BY_TVAL.get(item.tval) != SLOT_BY_TVAL.get(other.tval):
        return False
    mine, theirs = _abilities(item) - _PVAL_FLAGS, _abilities(other) - _PVAL_FLAGS
    if not mine <= theirs or (theirs - mine) & _DRAWBACK_FLAGS:
        return False
    if any(_pval_on(other, flag) < _pval_on(item, flag) for flag in _PVAL_FLAGS):
        return False
    if (item.to_a > other.to_a or item.to_h > other.to_h or item.to_d > other.to_d
            or item.ac > other.ac):
        return False
    if item.tval in JEWELRY_SLOTS:
        return True
    if item.tval in MELEE_TVALS:
        return (item.tval == other.tval and item.weight == other.weight
                and item.damage_dice_num <= other.damage_dice_num
                and item.damage_dice_sides <= other.damage_dice_sides
                and item.weapon_proficiency <= other.weapon_proficiency)
    if item.tval == TVAL_BOW:
        return (item.sval == other.sval and item.weight >= other.weight
                and item.weapon_proficiency <= other.weapon_proficiency)
    return other.weight <= item.weight


def _dominance_piece(snapshot: Any, piece: Any) -> bool:
    """A piece the dominance compares: of a ``DOMINANCE_SLOTS`` kind, known whole
    (``_flags_complete``), uncursed, and not jewelry the character's own race already gives
    (``_innate_covered`` sells that)."""
    return bool(SLOT_BY_TVAL.get(piece.tval) in DOMINANCE_SLOTS
                and piece.is_equipment and not piece.is_ammo and not piece.is_cursed
                and not getattr(piece, "is_broken", False) and _flags_complete(piece)
                and not _innate_covered(snapshot, piece))


def _dominated(policy: Any, snapshot: Any, item: Any) -> bool:
    """A clearly dominated piece, artifact or not (owner 2026-11-19 「耐性のアミュレットの下位互換」,
    then 「アーティファクトであっても明確な下位互換は売る」).

    Dominance, not a weighted score: a piece another kept piece of its slot kind is at least as
    good as on every axis (``_at_most``; between equals the lesser signature is the other) is
    dominated, and it goes when at least the kind's worn slots (``DOMINANCE_SLOTS``) of kept
    pieces dominate it.  Kept pieces are the worn ones and the carried or Home pieces the
    owner's ranking keeps (``gear_tier`` KEEP: the top ``KEPT_RANKS``, artifacts) and nothing dominates
    away.  A piece whose abilities are not all shown is never sold on this ground, nor counted
    as kept; neither is a piece something needs (item_need ``keep_reason``: worn, the target
    loadout's, the transaction's, the only source of a depth ability, a bounty, a quest's tagged
    piece (Q34), ...).
    """
    slot = SLOT_BY_TVAL.get(item.tval)
    if not _dominance_piece(snapshot, item) or item_need.needed(policy, snapshot, item):
        return False
    return policy._item_signature(item) in decision_memo(
        policy, "dominated-gear", snapshot, slot,
        lambda: _dominated_signatures(policy, snapshot, slot))


def _dominated_signatures(policy: Any, snapshot: Any, slot: str) -> frozenset:
    """The signatures of ``slot`` pieces ``_dominated`` sells, one census per decision."""
    slots = DOMINANCE_SLOTS[slot]
    worn = {policy._item_signature(piece) for piece in snapshot.equipment}
    pieces: dict = {}
    for piece in (*snapshot.equipment, *snapshot.inventory, *policy._home_knowledge_items):
        if SLOT_BY_TVAL.get(piece.tval) == slot and _dominance_piece(snapshot, piece):
            key = policy._item_signature(piece)
            pieces[key] = (piece, pieces.get(key, (piece, 0))[1] + max(1, piece.count))
    # What may dominate: worn, or kept by the ranking (a rank 11+ piece may itself be sold).
    ranks = decision_memo(policy, "gear-ranks", snapshot, None, lambda: _ranks(policy, snapshot))
    eligible = {key for key, (piece, _) in pieces.items()
                if key in worn or gear_tier(policy, snapshot, piece, ranks) == KEEP}

    def outdoes(other_key, key) -> bool:
        other, piece = pieces[other_key][0], pieces[key][0]
        if other_key == key or not _at_most(piece, other):
            return False
        return not _at_most(other, piece) or other_key < key

    dominators = {key: [other for other in eligible if outdoes(other, key)] for key in pieces}
    kept = {key for key in eligible
            if sum(pieces[other][1] for other in dominators[key]) < slots}
    return frozenset(
        key for key, others in dominators.items()
        if key not in worn
        and sum(pieces[other][1] for other in others if other in kept) >= slots)


def _surplus_digger(policy: Any, snapshot: Any, item: Any) -> bool:
    """A digging tool beside the one the character keeps (owner 2026-11-17: one digger).

    The kept tool is the best by ``_digging_tool_sale_quality`` (the digging bonus first: the
    Q2 breach and the mining kit read the bonus) over the worn, carried and Home tools, then
    the higher sale value and the signature, so a take from the shelf does not change which one
    is kept.  Every tool of another signature is surplus (a stack of the kept signature stays).
    """
    if not item.is_digging_tool or item.is_artifact or not item.known:
        return False
    # The item itself is always a contender: a carried stack probed with the pack without it
    # (policy_home ``_home_full_relief_choice``'s carried sale) is in none of the three lists,
    # and without it the next best tool read as the kept one (n1-a life-546 2026-12-05 21:20:
    # the carried 穴掘りのドワーフのつるはし, the best tool, chosen as a surplus digger to sell).
    tools = [tool for tool in (*snapshot.equipment, *snapshot.inventory,
                               *policy._home_knowledge_items, item)
             if tool.is_digging_tool and tool.known
             and not policy._equip_blocked_by_identification(tool)]
    if not tools:
        return False
    kept = max(tools, key=lambda tool: (policy._digging_tool_sale_quality(tool),
                                        sale_value(policy, tool), policy._item_signature(tool)))
    return policy._item_signature(kept) != policy._item_signature(item)


def _surplus_ammo(policy: Any, snapshot: Any, item: Any) -> bool:
    """A Home stack of the worn launcher's ammunition past ``HOME_AMMO_KEEP`` rounds, best kept.

    The rounds are ranked by the carry plan's per-shot damage (launcher_average_damage); stacks
    of one signature are interchangeable, so a stack is surplus when that many of its signature
    lie past the kept rounds.
    """
    from hengbot.launcher_damage import launcher_average_damage
    launcher = policy._equipped_launcher(snapshot)
    if (not _home_stock(item) or not item.is_ammo or item.is_artifact or not item.known
            or launcher is None or item.tval != launcher.ammo_tval):
        return False
    totals: dict = {}
    for stock in policy._home_knowledge_items:
        if stock.tval == launcher.ammo_tval and stock.count > 0:
            signature = policy._item_signature(stock)
            damage, count = totals.get(signature, (launcher_average_damage(launcher, stock), 0))
            totals[signature] = (damage, count + stock.count)
    left, outside = HOME_AMMO_KEEP, {}
    for signature, (_, count) in sorted(totals.items(), key=lambda row: (-row[1][0], row[0])):
        kept = min(count, left)
        left -= kept
        outside[signature] = count - kept
    return outside.get(policy._item_signature(item), 0) >= item.count


def _unused_torch(policy: Any, snapshot: Any, item: Any) -> bool:
    """A plain torch of a character that carries a permanent light, descends below the floors torches
    are thrown on (TORCH_THROW_MAX_DEPTH, the bound of the torch purchase and of the throw) and has
    no quest that carries torches.  n1-a life-550 2026-12-25: 15 torches in 5 Home rows beside the
    worn ★運命のオーブ at 95F."""
    if not item.is_torch or not item.known or item.is_ego or item.is_artifact:
        return False
    return bool(policy._owns_usable_permanent_light(snapshot)
                and policy._planned_depth() > TORCH_THROW_MAX_DEPTH
                and not item_use_route.quest_carry(policy, snapshot, item))


def clearly_useless(policy: Any, snapshot: Any, item: Any, *, carried: bool = False,
                    always: bool = False) -> str | None:
    """The class of a stack that only takes a slot, or None (owner 2026-11-17).

    Owner, verbatim: 「自宅は明確に無駄な採掘道具や矢を売却すれば空きを作れる」 -- n1-a life-530's
    Home stood at 239/240 holding a dozen digging tools and some forty stacks of 99 crossbow bolts
    while the full-Home relief sold spikes and a Lance.  The full-Home relief sells these first
    (``relief_order``), past the rank keep, the digger standing retention and the ammunition
    reservations (policy_home ``_home_full_sale_candidate``):

    * ``unused-ammo``: ammunition no worn launcher fires (policy_helpers ``_ammo_unfired``, the
      junk class's answer), ego and unidentified rounds too (2026-12-05: no identification
      makes them fireable);
    * ``surplus-digger``: ``_surplus_digger``;
    * ``surplus-ammo``: ``_surplus_ammo``.

    Owner 2026-11-19 「不要物の判定をもう少し頑張って。」: four more classes of Home stock, sold
    whether or not the Home is full (the Home junk sweep, ``ordinary_sweep_ware``, takes them too):

    * ``unused-book``: ``_unused_book`` (「高位魔法書→自宅に溜め込まずに売る」);
    * ``unused-device``: ``_unused_device`` (「使わない魔法道具は売る」);
    * ``unused-torch``: ``_unused_torch`` (coordinator 2026-12-25 D3);
    * ``innate-covered``: ``_innate_covered`` (「ゾンビなら絶対装備しないので売って良い」);
    * ``dominated``: ``_dominated`` (「耐性のアミュレットの下位互換」; every slot, artifacts too:
      「アーティファクトであっても明確な下位互換は売る」).
    * ``anti-magic``: ``_anti_magic_unwearable`` (the supervisor 2026-11-27: gear the class's
      loadout search never wears; artifacts too, as ``dominated``).

    They judge what the Home hoards: ``carried`` (a pack stack the relief probes with the Home
    slot, ``_home_full_sale_candidate``) keeps its own rules.

    ``always`` asks the 11-17 classes with no relief running (the Home ledger, ``fate``).

    Nothing a piece something needs (item_need ``keep_reason``) is called useless.
    """
    if item_need.needed(policy, snapshot, item):
        return None
    if _home_stock(item) and not carried:
        if not item.is_artifact:
            if _unused_book(policy, snapshot, item):
                return "unused-book"
            if _unused_device(policy, snapshot, item):
                return "unused-device"
            if _unused_torch(policy, snapshot, item):
                return "unused-torch"
            if _innate_covered(snapshot, item):
                return "innate-covered"
        # Owner 2026-11-19 「アーティファクトであっても明確な下位互換は売る」.
        if _dominated(policy, snapshot, item):
            return "dominated"
        if _anti_magic_unwearable(snapshot, item):
            return item_need.GROUND_ANTI_MAGIC
    relief = relief_of(policy)
    if not always and (relief is None or relief.sweep):
        # Only a full Home's relief (a deposit refused or met by a full Home) makes room.
        return None
    # Ego rounds too (``_junk_class`` keeps an ego as sale loot, not junk): sold, never kept.
    if policy._ammo_unfired(snapshot, item):
        return "unused-ammo"
    if _surplus_digger(policy, snapshot, item):
        return "surplus-digger"
    if _surplus_ammo(policy, snapshot, item):
        return "surplus-ammo"
    return None


def relief_ware(policy: Any, snapshot: Any) -> Any:
    """The carried stack the full-Home relief's sale names, or None.

    The stack of the recorded name first: a take of the surplus {@1} bolts sits beside the
    carried {@0} bolts of the same ``_sale_item_identity``, and only the taken stack is the
    ware (n1-a life-530 2026-11-18 03:06).  Without it the first stack of that identity: the
    sale's in-store ``@1`` tag renames the ware (n1-a life-530 2026-11-18 01:28
    town:blocked:stage-deadline:sell).
    """
    relief = relief_of(policy)
    sale = relief.sale if relief is not None else None
    if sale is None:
        return None
    exact = policy._first_item(snapshot, lambda item: policy._item_signature(item) == sale[0])
    if exact is not None:
        return exact
    identity = policy._sale_signature_identity(sale[0])
    return policy._first_item(snapshot, lambda item: policy._sale_item_identity(item) == identity)


def relief_useless(policy: Any, snapshot: Any, item: Any) -> bool:
    """The relief's current sale ware, chosen as clearly useless, now off the Home shelf.

    Taken out, the ware is a pack stack: the carry plan would rank the bolts it judged past the
    Home keep as the power stack, and the standing digger retention would count the tool again.
    The relief's choice holds until its sale is observed (policy_home ``relief.useless``).
    The ware is the stack ``relief_ware`` names.
    """
    relief = relief_of(policy)
    if relief is None:
        return False
    sale = relief.sale
    if _home_stock(item) or sale is None or relief.useless != sale[0]:
        return False
    ware = relief_ware(policy, snapshot)
    return (ware is not None and ware.slot == item.slot
            and policy._item_signature(ware) == policy._item_signature(item))


def relief_round_trip(policy: Any, item: Any) -> bool:
    """The full-Home relief's shelf sale ware, not yet taken out.

    The clearly useless ware, or any sale ware the relief chose for a pack at the
    reserve floor (policy_home ``relief.round_trip``; n1-a life-531 2026-11-19).
    The relief takes it out of the Home only to sell it at the next store
    (``town_pack_budget.round_trip_fits``); once taken (``withdrawn``) it is a pack
    stack like any other.
    """
    relief = relief_of(policy)
    if relief is None:
        return False
    sale = relief.sale
    signature = policy._item_signature(item)
    return (not relief.withdrawn
            and signature in (relief.useless, relief.round_trip)
            and (sale is None or sale[0] == signature))


def relief_order(policy: Any, snapshot: Any, item: Any, *, carried: bool = False) -> tuple:
    """Clearly useless stock (the 11-17 classes before the 11-19 ones), rank 21+, then the room ranks (6-20),
    then surplus consumables; cheapest first."""
    useless = clearly_useless(policy, snapshot, item, carried=carried)
    if useless is not None:
        group = -2 if useless in ("unused-ammo", "surplus-digger", "surplus-ammo") else -1
    elif not item.is_equipment or item.is_ammo:
        group = 2
    else:
        group = 0 if gear_tier(policy, snapshot, item) == ANY else 1
    return (group, sale_value(policy, item), policy._item_signature(item))


def weight_relief_order(policy: Any, snapshot: Any, candidates: list) -> list:
    """The overweight rows: what a buyer takes first, the most weight first; then what is
    destroyed, cheapest first.

    ``candidates`` are the relief's cheapest-first (value, signature, item, count, stores) rows.
    A row is sold when it has a known sale value and a buyer the sale may still walk to this visit
    (store_settlement ``open_sale_stores``); the relief destroys only the rest (owner 2026-11-22
    「売値が付けば売る・壊すのは売れない品だけ」).  Selling the heaviest first brings the load
    under the departure's tolerated weight (overweight_departure ``give_way``) in the fewest sales.

    Until 2026-12-07 the rows kept the cheapest-first order unless the gear alone cleared the
    whole excess over the limit: n1-a life-546 2026-12-07 14:38 (227.5 lb of a 185.0 lb limit,
    221.9 lb tolerated) destroyed a ration and walked a spare realm book to two shops before the
    25.0 lb ウルクのスプリント・メイル (value 18,100), whose sale alone departs.
    """
    from hengbot import store_settlement

    sold, destroyed = [], []
    for entry in candidates:
        value, _signature, item, count, stores = entry
        if value > 0 and store_settlement.open_sale_stores(policy, snapshot, item, stores):
            sold.append(entry)
        else:
            destroyed.append(entry)
    sold.sort(key=lambda entry: -entry[2].weight * entry[3])
    return [*sold, *destroyed]


def home_take_blocked(snapshot: Any) -> bool:
    """No one-slot Home take is admitted: the pack must shrink first."""
    return not town_pack_budget.permits(snapshot, 1)


def can_identify_now(policy: Any, snapshot: Any, item: Any) -> bool:
    """10-31 「鑑定待ちの装備は預ける」: a take for identification needs a source now."""
    from hengbot.me_staff_sequence import identify_power_command
    full = bool(item.known)
    return (identify_power_command(policy, snapshot, replace(item, slot="a"), full=full) is not None
            or policy._carried_identification_source(snapshot, full=full) is not None)


def home_at_cap(policy: Any, snapshot: Any) -> bool:
    """The Home holds its cap of stacks, short of full (home_cap.at_cap)."""
    from hengbot import home_cap
    return home_cap.at_cap(policy, snapshot)


def ranked_gear_saleable(policy: Any, snapshot: Any, item: Any) -> bool:
    """The owner's ranking applied to a store sale of ranked gear.

    Rank 21+ goes any time, the room ranks (6-20) only when room is needed, the kept ranks and
    anything unranked (an artifact, an unidentified piece) stay.  n1-b life-322
    2026-11-06: an unidentified Light Crossbow from Q14 went to the Weapon Smith
    for $57 as "spare" because the optimizer cannot choose what it cannot judge.
    Digging tools keep their own retention (``_sale_retains_digging_tool``);
    what the ranking does not cover (lights, consumables) is not asked here.
    """
    if not item.is_equipment or item.is_ammo or item.is_digging_tool:
        return True
    if SLOT_BY_TVAL.get(item.tval) is None:
        return True
    from hengbot import surplus_artifact_sale
    if surplus_artifact_sale.released(policy, snapshot, item):
        # The full-Home release sells a kept-rank piece no band selects (coordinator 2026-12-13).
        return True
    tier = gear_tier(policy, snapshot, item)
    if tier == ROOM:
        # Owner 2026-11-19 「200件（空き40）」: a Home at its cap needs room too.
        return (policy._town_pack_space_shortage(snapshot) or policy._home_is_full(snapshot)
                or home_at_cap(policy, snapshot))
    return tier == ANY


def sold_not_shelved(policy: Any, snapshot: Any, item: Any) -> bool:
    """Rank 21+ in the pack goes to its buyer, not to Home and out again.

    So do the room ranks (6-20) while the Home stands at its cap (owner 2026-11-19 「200件（空き40）」
    「安い順に売ってよい」): the cap tidy would take them out again (Home root fix stage 2).
    """
    tier = gear_tier(policy, snapshot, item) if item.is_equipment and not item.is_ammo else KEEP
    return bool(item.is_equipment and not item.is_ammo
                and (tier == ANY or (tier == ROOM and home_at_cap(policy, snapshot)))
                and gear_surplus(policy, snapshot, item)
                and not held(policy, snapshot, item, "shop-sell", "sell")
                and policy._town_organization_sale_store(snapshot, item) is not None)


def urgent_sweep_ware(policy: Any, snapshot: Any, stock: Any) -> Any:
    """The sweep's ware sold for gold the character needs now, or None: under the fundraising
    line Home's next cash ware (home_cash_sale), else the Black Market fund's next piece
    (bm_destruction_fund).  These run the sweep past SWEEP_LIMIT_PER_STAY, up to
    SWEEP_URGENT_LIMIT_PER_VISIT a visit, and come before its junk (policy_home
    ``_home_full_sweep_choice``): only they pay for what the gold is short of."""
    wares = urgent_sweep_wares(policy, snapshot, stock, 1)
    return wares[0] if wares else None


def urgent_sweep_wares(policy: Any, snapshot: Any, stock: Any, count: int) -> list:
    """The first ``count`` urgent sweep wares (``urgent_sweep_ware``) in their sale order: the
    batch the sweep takes before its next census (policy_home ``_home_full_sweep_choice`` takes
    them last-on-shelf first, so every take leaves the others' shelf addresses valid)."""
    from hengbot import bm_destruction_fund, home_cash_sale
    if policy._home_sweep_fare():
        # The Outpost fare (owner 2026-12-21 「自宅に換金アイテムが大量にあるのだから換金すれば
        # よいだろう」): of the cash wares and the ordinary sweep's sale wares, the most valuable
        # first, so one take normally pays the fare.  The same judgements, no other ware.
        rows = {id(entry[1]): entry for entry in (
            *(home_cash_sale.wares(policy, snapshot, stock) if home_cash_sale.due(policy, snapshot) else ()),
            *_ordinary_sweep_rows(policy, snapshot, stock))}
        fare = sorted(rows.values(), key=lambda entry: (-sale_value(policy, entry[0][0]),
                                                        policy._item_signature(entry[0][0])))
        if fare:
            return fare[:count]
    if home_cash_sale.due(policy, snapshot):
        cash = home_cash_sale.wares(policy, snapshot, stock)
        if cash:
            return cash[:count]
    rows = []
    for signature in bm_destruction_fund.plan(policy, snapshot):
        if len(rows) >= count:
            break
        ware = next(((result, item) for item in stock
                     if policy._item_signature(item) == signature
                     and (result := policy._home_full_sale_candidate(snapshot, item)) is not None
                     and pack_weight_answer.weight_addition_admitted(policy, snapshot, item)), None)
        if ware is not None:
            rows.append(ware)
    return rows


def ordinary_sweep_ware(policy: Any, snapshot: Any, stock: Any) -> Any:
    """The ordinary sweep's sale ware (SWEEP_LIMIT_PER_STAY a stay): the cheapest rank 21+ Home
    row with a buyer, a kind no consumer uses or clearly useless stock, the pack able to carry it."""
    rows = _ordinary_sweep_rows(policy, snapshot, stock)
    # Clearly useless stock first, then the cheapest.
    return min(rows, key=lambda entry: (clearly_useless(policy, snapshot, entry[0][0]) is None,
                                        sale_value(policy, entry[0][0]))) if rows else None


def _ordinary_sweep_rows(policy: Any, snapshot: Any, stock: Any) -> list:
    """``(sale candidate, item)`` of every Home row the ordinary sweep may sell."""
    return [(result, item) for item in stock
            if ((SLOT_BY_TVAL.get(item.tval) is not None
                 and gear_tier(policy, snapshot, item) == ANY)
                # Owner 2026-11-13: Home kinds no consumer uses (item_use_route).
                or item_use_route.surplus(policy, snapshot, item)
                # Owner 2026-11-19: clearly useless stock is not hoarded (``clearly_useless``).
                or clearly_useless(policy, snapshot, replace(item, slot=HOME_STOCK_SLOT)))
            and (result := policy._home_full_sale_candidate(snapshot, item)) is not None
            and pack_weight_answer.weight_addition_admitted(policy, snapshot, item)]


def sweep_identify_ware(policy: Any, snapshot: Any, stock: Any) -> Any:
    """The first shelved unaware potion or scroll a carried means identifies now.

    Owner 2026-11-15 「自宅に未鑑定の薬と巻物を溜め込む問題」→「鑑定の手段で
    調べる」: the Home junk sweep takes the stack, the carried means (the
    Magic-Eater's absorbed Identify, the Identify staff or rod, an Identify
    scroll: ``_unaware_consumable_identifiable_now``) identifies it, and the now-known kind is
    kept, sold or destroyed by the existing rules.  With no means the stack
    stays on the shelf.  ``(candidate, item)`` as the relief's identify list
    holds it, or None.
    """
    for item in stock:
        if not policy._unaware_consumable_awaits_identification(item):
            continue
        candidate = policy._home_full_discard_candidate(snapshot, item, identify=True)
        if (candidate is not None
                and pack_weight_answer.weight_addition_admitted(policy, snapshot, item)
                and policy._unaware_consumable_identifiable_now(snapshot, candidate)):
            return candidate, item
    return None


# --- The one answer per item (Home root fix, PROPOSAL 3-1; owner 2026-11-19) -------------------
#
# Owner 2026-11-19 「自宅の満杯問題で問題を起こしすぎなので根本解決すること」: each item of the
# equipment, the pack and the Home has one fate, read by every path that sells, destroys,
# deposits or takes (stage 1 records it beside the deciders it will replace: home_ledger).
CARRY = "carry"            # worn, or a pack stack a retention keeps carried
HOME = "home"              # kept at Home: top KEPT_RANKS gear, artifacts, *Destruction*, supplies, quest
ROOM_SALE = "room-sale"    # ranks KEPT_RANKS+1..20: sold when the Home needs room (over its cap)
SELL = "sell"              # rank 21+, clearly useless, a kind no consumer uses
DESTROY = "destroy"        # junk (policy_helpers ``_junk_class``)
USE_NOW = "use-now"        # a Home potion drunk at once (consumable_policy.drunk_now)
IDENTIFY = "identify"      # unidentified: known only after a means identifies it
ABSORB = "absorb"          # a Home device the Magic-Eater's table absorbs (me_device_policy.home_fate)
DROP = "floor-drop"        # a named artifact no store buys: dropped on the town floor (sellable_artifacts)
FATES = (CARRY, HOME, ROOM_SALE, SELL, DESTROY, USE_NOW, IDENTIFY, ABSORB, DROP)
# Where the item is: worn, carried, or a Home stack.
WORN, PACK, SHELF = "worn", "pack", "home"


def _protected(policy: Any, snapshot: Any, item: Any, probe: Any) -> bool:
    """Never sold or destroyed: an artifact (but a Home one clearly dominated, owner 2026-11-19
    「アーティファクトであっても明確な下位互換は売る」, and one the owner named, 2026-11-20
    sellable_artifacts), a *Destruction* means, a named keep, and every piece something needs
    (item_need ``keep_reason``: a bounty, the only owned source of a depth-table ability -- owner
    Q3 of the equipment review 2026-11-22 --, the target loadout's, the transaction's, ...)."""
    from hengbot import sellable_artifacts
    from hengbot.model import SV_STAFF_DESTRUCTION
    return bool(item_need.needed(policy, snapshot, item)
                or (item.is_artifact
                 and not (_home_stock(probe) and (_dominated(policy, snapshot, item)
                                                  or _anti_magic_unwearable(snapshot, item)))
                 and not sellable_artifacts.listed(policy, snapshot, item))
                or (item.tval == TVAL_STAFF and item.sval == SV_STAFF_DESTRUCTION)
                or policy._home_disposal.decision(policy._item_signature(item)) == "keep")


def sensed_plain(item: Any) -> bool:
    """Unidentified equipment the sensing called ``average``: plain (``settled_at_home``)."""
    return bool(item.is_equipment and not item.known and not item.is_ammo
                and not item.is_artifact and item.tval not in (TVAL_AMULET, TVAL_RING)
                and getattr(item, "pseudo_feeling", "") == "average")


def identification_settles(policy: Any, snapshot: Any, item: Any) -> bool:
    """No identification changes the item's fate, so none is waited for (``held``,
    ``settled_at_home``): equipment sensed plain (``sensed_plain``) and ammunition the worn
    launcher does not fire (policy_helpers ``_ammo_unfired``: whatever its ego or plusses, no
    worn launcher shoots it -- supervisor Q7, only the launcher worn now counts)."""
    return bool(sensed_plain(item) or policy._ammo_unfired(snapshot, item))


def awaits_identification(policy: Any, snapshot: Any, item: Any) -> bool:
    """The item waits for an identification before any disposal (the one answer: ``held``
    and the full-Home relief's discard, take and sale checks, policy_home): unknown, or known
    with a full identification pending (policy_identification
    ``_disposal_protected_by_identification``), unless no identification changes its fate
    (``identification_settles``)."""
    return bool(not identification_settles(policy, snapshot, item)
                and (not item.known or policy._disposal_protected_by_identification(item)))


def settled_at_home(policy: Any, snapshot: Any, item: Any, probe: Any) -> str | None:
    """A Home stack whose fate needs no identification: ``SELL`` with a price, else ``DESTROY``.

    * A chest (object/tval-types.h ItemKindType::CHEST): nothing at Home opens it (the chest
      pass works chests on the dungeon floor, owner 2026-11-26: opened only when its trap was
      found and disarmed) and a chest never stacks (item-entity.cpp is_similar_part 1024-1027),
      so each one held an entry for good.  n1-a life-546 2026-12-01 17:37: 4 of the Home's 239
      entries (小さな鋼鉄の箱(警報装置), 大きな鉄の箱(マルチ・トラップ), two 大きな鉄の箱(施錠)).
    * Equipment (not jewelry, not ammunition) sensed ``average`` and never identified: the
      sensing proves it plain -- no artifact, no ego, no curse, no plus to hit, damage or armour
      (perception/simple-perception.cpp:470-509 pseudo_value_check_heavy; the light sensing never
      says average, :517-545; only the BAD_LUCK mutation's 1-in-13 swap of a first sensing can turn
      a cursed or good piece into average, :88-120) -- so identification would not change its fate.  Rings and amulets always sense
      ``average`` (:494-496) and keep waiting.  n1-a life-546: 8 entries ({並}).
    * Ammunition the worn launcher does not fire (``identification_settles``; owner 2026-11-17
      「自宅は明確に無駄な採掘道具や矢を売却すれば空きを作れる」): an ego or unknown round waited
      for an identification that could not make it fireable.  n1-a life-546 2026-12-05 (the
      melee finale fixture): 11 of the Home's 240 entries were arrows and sling shots beside the
      worn heavy crossbow, fate ``identify`` (the egos wait on *Identify*), so the cap tidy shed
      4 entries and the melee finale's tidy step could not make its 9.
    Owner 2026-11-22 「売値が付けば売る・壊すのは売れない品だけ」.  A piece something needs
    (``_protected``: a Q34-tagged piece, an artifact, ...) stays.
    """
    if (not (item.tval == TVAL_CHEST or identification_settles(policy, snapshot, probe))
            or item.is_artifact or _protected(policy, snapshot, item, probe)):
        return None
    from hengbot.store_sale import has_positive_sale_value
    return SELL if has_positive_sale_value(item, item_base_cost(item, policy._baseitem_costs)) else DESTROY


def fate(policy: Any, snapshot: Any, item: Any, where: str) -> str:
    """The item's one fate (``FATES``); ``where`` is ``WORN``, ``PACK`` or ``SHELF``.

    The rows are the owner's standing rules, in this order: what is worn or carried by a
    retention stays carried; an unidentified piece waits for a means; a Home potion drunk at
    once is taken out; a Home device the Magic-Eater's table absorbs is taken out to absorb
    (``ABSORB``), its capped Staff of *Destruction* destroyed (me_device_policy.home_fate);
    the protected never go; junk is destroyed; clearly useless stock
    (``clearly_useless``, every class) and kinds no consumer uses (item_use_route) are sold;
    the owner's named artifacts (sellable_artifacts) are sold, or dropped on the town floor
    (``DROP``) when no store buys them;
    ranked gear by its tier (``gear_tier``: rank 21+ sold, the ranks after ``KEPT_RANKS`` to 20 sold for room, the top
    ``KEPT_RANKS`` kept);
    everything else (supplies' spares included, owner 2026-11-19 「上限を置かない」) is kept
    at Home.
    A sale is a fate only where the sale can be composed: a ware inscribed with a command binding
    (``@v0=g`` on a torch) is never tagged for a shop (policy_shop ``_sale_tag_bindable``), so it is
    kept at Home (n1-a life-550 2026-12-26).
    """
    answer = _fate(policy, snapshot, item, where)
    if answer in (SELL, ROOM_SALE) and not policy._sale_tag_bindable(item):
        return HOME
    return answer


def _fate(policy: Any, snapshot: Any, item: Any, where: str) -> str:
    """``fate`` before the sale's own tag is asked."""
    from hengbot import consumable_policy, me_device_policy
    if where == WORN:
        return CARRY
    probe = replace(item, slot=HOME_STOCK_SLOT) if where == SHELF else item
    if where == PACK and policy._retention_reservation(snapshot, item) > 0:
        return CARRY
    if where == SHELF:
        settled = settled_at_home(policy, snapshot, item, probe)
        if settled is not None:
            return settled
    if (not item.known or not getattr(item, "aware", True)
            or policy._disposal_protected_by_identification(item)):
        return IDENTIFY
    if where == SHELF and consumable_policy.drunk_now(snapshot, item):
        return USE_NOW
    if where == SHELF:
        # Owner 2026-11-19 「魔法道具を自宅にため込んでいる。魔道具術師の処理ルールに従って処分」.
        device = me_device_policy.home_fate(policy, snapshot, item)
        if device is not None:
            return ABSORB if device == me_device_policy.ABSORB else DESTROY
    if _protected(policy, snapshot, item, probe):
        return HOME
    from hengbot import sellable_artifacts, surplus_artifact_sale
    if where == PACK and surplus_artifact_sale.released(policy, snapshot, item):
        # The free-strategy slots' full-Home release of a carried Home ware (coordinator
        # 2026-12-13): the named stop's sale sells it (an artifact reads ``listed`` below).
        return SELL
    if item.is_artifact and sellable_artifacts.listed(policy, snapshot, item):
        # Owner 2026-11-20 「50F到達以降は売って良い」; no store buys it: 「捨てて帰還すること」
        # (「街の床に捨ててダンジョンに帰還すれば消える」).
        return DROP if sellable_artifacts.unsellable(policy, item) else SELL
    if policy._junk_class(snapshot, probe) is not None:
        return DESTROY
    if (clearly_useless(policy, snapshot, probe, always=True) is not None
            or item_use_route.surplus(policy, snapshot, item)):
        return SELL
    if SLOT_BY_TVAL.get(item.tval) is not None and item.is_equipment and not item.is_ammo:
        tier = gear_tier(policy, snapshot, item)
        return SELL if tier == ANY else ROOM_SALE if tier == ROOM else HOME
    return HOME
