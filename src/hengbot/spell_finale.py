"""The Mana Storm finale's town side: readiness, the finale_unmet rows and the kept stock (stage a).

Owner 2026-12-16 (verbatim): 「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすい
ことが多い。最終戦用の準備をしておいて」.  Supervisor 2026-12-16 (chaos-finale-mana-storm-1216, stage
a): the Chaos Warrior's finale (finale_style ``SPELL``) is the DEVICE plan with Mana Storm as the
attack.  Its battle is written (angband_finale_battle ``_storm_key``, ``spell_out``); its
preparation phase is the DEVICE's (finale_prep; coordinator 2026-12-25) with this module's rows,
so the style is played (finale_style ``ACTIVE_STYLES``).  While a supply or a ``spell`` row is
unmet (angband_finale ``unowned``) no step starts and no circuit holds the town for the spell:
the character explores under the 95F cap and fights in melee below it.  From the 95F recall depth
the ordinary holds of the preparation apply (angband_finale ``preparing``: no guardian or unique
hunted, the Black Market's gold to the finale's supplies first).

* ``candidate``: the SPELL style with the Serpent of Chaos alive, at any level -- the preparation
  starts now (the book is bought and learned from Lv42 / Lv45: realm_spell_book, realm_spells).
* ``readiness`` (angband_finale ``observe`` keeps it on a town board as the finale's report; the
  heartbeat's ``finale_unmet`` lists its unmet rows, life_records):
  - ``owned`` / ``carried``: the DEVICE carry (angband_finale ``CARRY``: Healing 30, *Healing* 15,
    Resistance 20, Teleportation 40), the Restore Mana of the Mana Storm plan's carry (mana_storm
    ``board``), and the fourth book ``book_chaos_4`` (one copy); a missing Healing is stood for by
    a surplus *Healing* (angband_finale ``healing_cover``);
  - ``spell``: ``mana_storm`` learned, ``mana_storm_casts`` per full MP (at least
    mana_storm ``MIN_CASTS_PER_MP``) and ``mana_storm_failure`` (at most ``MAX_FAILURE``) on this
    board -- the board's ``max_mp`` holds the gloves that cumber spells and the armour above the
    weight limit, so they count here and nowhere else; ``realm`` when the realm is not Chaos;
    ``int_undrained`` and ``con_undrained`` (``DRAIN_ROWS``, supervisor 2026-12-27): the stat's table
    index is not lowered by a drain (casting_stat_drain ``index_row``) -- the town's ordinary restore
    answers it before the phase starts, this town's shelves empty the other towns' circuit
    (finale_teleport_tour); a drain inside the index, or of WIS, holds nothing;
  - ``equipment_worn`` / ``equipment_owned``: the DEVICE gates on the worn board (angband_finale
    ``board_missing``: the 99F depth abilities with telepathy and the required resistances, speed
    +25, the *Destruction* means, resist curse; resist blindness itself, ``BLIND_GATE``: the cast
    command is refused while blind), CON 18/200
    (equipment_optimizer ``FINALE_CON_MINIMUM``) and the INT line (mana_storm ``INT_LINE``) in
    place of the Rockets' 18/120;
  - ``battle_loop``: not ready while the preparation phase is not written (``PREPARATION_REASON``).
* ``kept_supply`` (item_fate ``supply_kept``): a stack of the carry's kinds is never sold or
  destroyed while the rest of the owned stock (pack and Home) is short of its count, from now on.
* ``gear_keep_reason`` (item_need ``keep_reason``): the pieces of the set the finale wears are never
  sold, destroyed or spent on a fund.
* ``reserve_due`` (healing_reserve ``finale_reserve``): the ordinary heals stop drinking the
  Healing family below the carry only once the finale is near -- Mana Storm learned, the fourth
  book owned and the 95F recall depth reached (coordinator 2026-12-16: before that the character
  fights in melee at 60-70F with no absorbed heal, and refusing the potions costs more than it saves).
"""
from __future__ import annotations

from hengbot import ability_sources, casting_stat_drain, caster_mana, finale_style, mana_storm, realm_spells

# The battle is written (angband_finale_battle ``_storm_key`` and ``spell_out``), and the
# preparation phase (finale_prep, coordinator 2026-12-25).
BATTLE_PROVIDER_IMPLEMENTED = True
PREPARATION_IMPLEMENTED = True
PREPARATION_REASON = "spell preparation phase not implemented"
STORM_REASON = "angband-finale:mana-storm"   # angband_finale_battle ``_storm_key``
BLIND_GATE = "resist_blind"   # ``board_missing``: in place of the DEVICE's blindness-or-light
BOOK_ROW = "book_chaos_4"
BOOK_COPIES = 1
BOOK_KIND = (realm_spells.CHAOS.book_tval, mana_storm.BOOK)
SERPENT_QUEST = 9          # lib/edit/quests 009_SerpentOfChaos
CON_INDEX, INT_INDEX = 4, 1   # PlayerState.stat_use order (STR, INT, WIS, DEX, CON, CHR)
# The stats the finale does not lift with while a drain lowers their table index (``spell_rows``).
DRAIN_ROWS = {"int": "int_undrained", "con": "con_undrained"}


def candidate(snapshot) -> bool:
    """The SPELL style with the Serpent of Chaos alive."""
    if not finale_style.spell(snapshot):
        return False
    from hengbot import angband_finale  # import cycle
    quest = (getattr(snapshot, "quests", None) or {}).get(SERPENT_QUEST)
    return quest is None or quest.status not in angband_finale.DONE_STATUSES


def _worn_dec_mana(snapshot) -> bool:
    return any(caster_mana.TR_DEC_MANA in item.known_flags for item in snapshot.equipment)


def set_figures(policy, snapshot, entry) -> mana_storm.Figures:
    """The plan with the set ``entry`` (equipment_optimizer ``EvaluatedLoadout``) worn: its INT, its
    DEC_MANA and EASY_SPELL, and the maximum MP after its gloves and armour weight (caster_mana),
    at the proficiency the last spell list's cost shows; the remaining targets."""
    player = snapshot.player
    profile = caster_mana.caster_mana(player.class_id)
    slots = tuple((slot, owned.item) for slot, owned in entry.loadout.slots)
    flags = entry.loadout.flags | entry.metrics.finale_reading.intrinsic_flags
    dec_mana = caster_mana.TR_DEC_MANA in flags
    exp = mana_storm.proficiency_at(realm_spells.cost(policy, mana_storm.SPELL_ID),
                                    dec_mana=_worn_dec_mana(snapshot))
    row = mana_storm.projected(
        player.level, mana_storm.int_index(entry.metrics.finale_reading.intelligence), exp,
        dec_mana=dec_mana, easy_spell=caster_mana.TR_EASY_SPELL in flags,
        glove_cumbers=any(slot == "arms" and caster_mana.glove_penalty(item)
                          for slot, item in slots),
        armour_weight=caster_mana.armour_weight(slots, profile))
    return mana_storm.cast_figures(row.level, row.max_mp, row.cost, row.fail,
                                   mana_storm.remaining_targets(snapshot))


def storm_plan(policy, snapshot) -> mana_storm.Figures:
    """The plan the preparation reads: the set the read-only search chose from the owned gear
    (angband_finale ``owned_set``), which the finale wears, else the worn board's."""
    from hengbot import angband_finale  # import cycle
    best = angband_finale.owned_set(policy) if snapshot.in_town else None
    if best is None or getattr(best.metrics, "finale_reading", None) is None:
        return mana_storm.board(policy, snapshot)
    return set_figures(policy, snapshot, best)


def _carry(policy, snapshot) -> dict:
    """{kind: count}: the DEVICE carry and the plan's Restore Mana (None: not computable)."""
    from hengbot import angband_finale  # import cycle
    carry = dict(angband_finale.CARRY)
    carry[angband_finale.RESTORE_MANA] = storm_plan(policy, snapshot).carry
    return carry


def purchase_kinds() -> tuple:
    """The Black Market wares the SPELL style buys ahead (coordinator 2026-12-16, stage b part 3):
    Restore Mana and *Healing* (no town store sells them, store/articles-on-sale.cpp)."""
    from hengbot import angband_finale  # import cycle
    return (angband_finale.RESTORE_MANA, angband_finale.STAR_HEALING)


def purchase_due(policy, snapshot) -> bool:
    """The purchases start once Mana Storm is learned and the fourth book owned (Home included)."""
    return (candidate(snapshot) and realm_spells.learned(policy, mana_storm.SPELL_ID)
            and _book_count(policy, snapshot, owned=True) >= BOOK_COPIES)


def shortage(policy, snapshot, kind) -> int:
    """What the visited Black Market's optional purchase still owes the carry of a
    ``purchase_kinds`` ware (pack and Home counted), else 0.  The optional purchase keeps the full
    departure resupply's gold (policy_shop ``_black_market_optional_reserve_cap``)."""
    if kind not in purchase_kinds() or not purchase_due(policy, snapshot):
        return 0
    from hengbot import angband_finale  # import cycle
    target = _carry(policy, snapshot).get(kind) or 0
    return max(0, target - angband_finale.owned(policy, snapshot, kind))


def storm_cost(policy) -> int:
    """Mana Storm's mana: the last spell list's (it falls with the proficiency), else the formula
    at no proficiency."""
    return realm_spells.cost(policy, mana_storm.SPELL_ID) or mana_storm.cost()


def mana_short(policy, snapshot) -> bool:
    """The MP below one Mana Storm (the battle never casts with less: a Restore Mana first)."""
    return int(getattr(snapshot.player, "mp", 0) or 0) < storm_cost(policy)


def storm_key(policy, snapshot, cell) -> str | None:
    """``m`` + the fourth book + Mana Storm's letter + ``@y,x`` at ``cell``; None when the spell is
    not learned, the book is not carried, a worn anti-magic or the cast command refuses, or the MP
    is short of the cost, or the floor refuses the magic commands (magic_absorption)."""
    if mana_short(policy, snapshot) or not _storm_castable(policy, snapshot):
        return None
    return realm_spells.cast_key(snapshot, mana_storm.SPELL_ID, f"@{cell.y},{cell.x}",
                                 realm_id=realm_spells.REALM_CHAOS)


def _storm_castable(policy, snapshot) -> bool:
    """``storm_key``'s refusals but the MP: learned, the book carried, no anti-magic, the cast
    command and the floor's magic commands not refused."""
    from hengbot import magic_absorption  # import cycle
    if (magic_absorption.refused_here(snapshot)
            or not realm_spells.learned(policy, mana_storm.SPELL_ID)
            or realm_spells.cast_blocked(policy, snapshot)
            or realm_spells.anti_magic_worn(snapshot)):
        return False
    spell = realm_spells.realm_spell(realm_spells.REALM_CHAOS, mana_storm.SPELL_ID)
    return realm_spells.spell_book_letter(snapshot, spell) is not None


def storm_after_refill(policy, snapshot) -> bool:
    """Mana Storm is one carried Restore Mana away: only the MP refuses the cast
    (``_storm_castable``) and a Potion of Restore Mana is in the pack (the whole MP for a caster,
    spells-status.cpp:487-494).  The battle's stay in the target's line reads this with ``storm_key``
    (angband_finale_battle ``_storm_takes_board``)."""
    from hengbot import angband_finale  # import cycle
    return (mana_short(policy, snapshot) and _storm_castable(policy, snapshot)
            and angband_finale.carried(snapshot, angband_finale.RESTORE_MANA) > 0)


def _row(measured: int, required: int | None) -> dict:
    return {"measured": measured, "required": required,
            "ready": required is not None and measured >= required}


def _book_count(policy, snapshot, *, owned: bool) -> int:
    from hengbot import realm_spell_book  # import cycle
    tval = realm_spells.CHAOS.book_tval
    carried = sum(item.count for item in snapshot.inventory
                  if realm_spell_book.is_cast_book(item) and item.tval == tval
                  and item.sval == mana_storm.BOOK)
    return realm_spell_book._owned(policy, snapshot, mana_storm.BOOK, tval) if owned else carried


def supply_rows(policy, snapshot, *, owned: bool = True) -> dict:
    """The carry's rows and the book's, counted in the pack and the Home (``owned``) or the pack."""
    from hengbot import angband_finale  # import cycle
    rows = {}
    for kind, count in _carry(policy, snapshot).items():
        rows[angband_finale.SUPPLY_NAMES[kind]] = angband_finale.supply_row(
            policy, snapshot, kind, count,
            lambda kind: (angband_finale.owned(policy, snapshot, kind) if owned
                          else angband_finale.carried(snapshot, kind)))
    rows[BOOK_ROW] = _row(_book_count(policy, snapshot, owned=owned), BOOK_COPIES)
    return rows


def drain_held(player) -> dict:
    """{stat: its unmet row} of the ``DRAIN_ROWS`` stats whose drain lowers their table index."""
    rows = {stat: casting_stat_drain.index_row(player, stat) for stat in DRAIN_ROWS}
    return {stat: row for stat, row in rows.items() if not row["ready"]}


def spell_rows(policy, snapshot) -> dict:
    """The spell's conditions, with the owned set the finale wears (``storm_plan``)."""
    plan = storm_plan(policy, snapshot)
    rows = {"mana_storm": {"ready": realm_spells.learned(policy, mana_storm.SPELL_ID)},
            mana_storm.CASTS_GATE: _row(plan.casts, mana_storm.MIN_CASTS_PER_MP)}
    rows[mana_storm.FAILURE_GATE] = {"measured": plan.fail, "required": mana_storm.MAX_FAILURE,
                                     "ready": plan.fail <= mana_storm.MAX_FAILURE}
    for stat, name in DRAIN_ROWS.items():
        rows[name] = casting_stat_drain.index_row(snapshot.player, stat)
    realm = realm_spells.realm_of(policy, snapshot)
    if realm is None or realm.realm_id != realm_spells.REALM_CHAOS:
        rows["realm"] = {"ready": False}
    return rows


def _stat(snapshot, index: int) -> int | None:
    values = getattr(snapshot.player, "stat_use", ()) or ()
    return int(values[index]) if len(values) > index else None


def board_missing(policy, snapshot) -> list:
    """The DEVICE gates the worn board misses (angband_finale ``gear_missing``) with resist
    blindness in place of its blindness-or-light, CON 18/200 and the INT line."""
    from hengbot import angband_finale  # import cycle
    from hengbot.equipment_optimizer import FINALE_CON_GATE, FINALE_CON_MINIMUM
    either = "|".join(angband_finale.BLIND_OR_LITE)
    missing = [name for name in angband_finale.gear_missing(policy, snapshot) if name != either]
    # The cast command is refused while blind (cmd-spell.cpp:948), and Oberon casts BLIND and
    # BRAIN_SMASH (MonraceDefinitions.jsonc:52087, :52094; resisted only by resist blindness,
    # mspell-status.cpp:311, effect-player-spirit.cpp:119): the DEVICE's resist light in its
    # place keeps *Destruction*'s flash off but not these, so the SPELL style asks resist blindness.
    if not ability_sources.has_ability(snapshot.player, BLIND_GATE):
        missing.append(BLIND_GATE)
    constitution, intelligence = _stat(snapshot, CON_INDEX), _stat(snapshot, INT_INDEX)
    if constitution is not None and constitution < FINALE_CON_MINIMUM:
        missing.append(FINALE_CON_GATE)
    if intelligence is not None and intelligence < mana_storm.INT_LINE:
        missing.append(mana_storm.INT_LINE_LABEL)
    return sorted(missing)


def set_gates(policy, snapshot, entry) -> set:
    """The gates of the finale's rank the set ``entry`` misses (equipment_optimizer
    ``finale_missing``), its casts and failure read with its gloves and armour weight
    (``set_figures``), which the rank does not sum."""
    from hengbot.equipment_optimizer import finale_missing
    plan = set_figures(policy, snapshot, entry)
    missing = set(finale_missing(entry)) - {mana_storm.CASTS_GATE, mana_storm.FAILURE_GATE}
    if plan.casts < mana_storm.MIN_CASTS_PER_MP:
        missing.add(mana_storm.CASTS_GATE)
    if plan.fail > mana_storm.MAX_FAILURE:
        missing.add(mana_storm.FAILURE_GATE)
    return missing


def readiness(policy, snapshot) -> dict:
    """The rows on this board; ``equipment_owned`` as the DEVICE's (angband_finale
    ``owned_missing``: the set the read-only search chose from the owned gear, else the worn)."""
    from hengbot import angband_finale  # import cycle
    worn = board_missing(policy, snapshot)
    chosen = angband_finale.owned_missing(policy, snapshot)
    owned_gear = worn if chosen is None else chosen
    report = {
        "style": finale_style.SPELL,
        "owned": supply_rows(policy, snapshot),
        "carried": supply_rows(policy, snapshot, owned=False),
        "spell": spell_rows(policy, snapshot),
        "equipment_owned": {"missing": list(owned_gear), "ready": not owned_gear,
                            "judged": "worn" if chosen is None else "owned-search",
                            # Which answer gave the set (finale_owned_answer ``SOURCES``).
                            "source": angband_finale.memory(policy).owned_source,
                            "best": (angband_finale.owned_figures(policy)
                                     if chosen is not None else None)},
        "equipment_worn": {"missing": list(worn), "ready": not worn},
        "battle_loop": {"ready": PREPARATION_IMPLEMENTED,
                        "reason": None if PREPARATION_IMPLEMENTED else PREPARATION_REASON},
        "figures": storm_plan(policy, snapshot).as_dict(),
        "int_line": mana_storm.INT_LINE,
    }
    report["ready"] = ready(report)
    return report


def ready(report: dict) -> bool:
    rows = [*report.get("owned", {}).values(), *report.get("spell", {}).values(),
            report.get("equipment_owned", {}), report.get("battle_loop", {})]
    return bool(rows) and all(row.get("ready") for row in rows)


def kept_supply(policy, snapshot, item) -> bool:
    """A stack of the carry's kinds the count needs: without it the rest of the owned stock (pack
    and Home) is short of the count (a Restore Mana plan not computable keeps every one).  The
    *Healing* standing for missing Healing are counted (angband_finale ``healing_cover``)."""
    if snapshot is None or not getattr(item, "aware", True) or not candidate(snapshot):
        return False
    from hengbot import angband_finale  # import cycle
    kind = (item.tval, item.sval)
    carry = _carry(policy, snapshot)
    if kind not in carry:
        return False
    count = carry[kind]
    if kind == angband_finale.STAR_HEALING:
        count += angband_finale.healing_cover(
            policy, snapshot, lambda kind: angband_finale.owned(policy, snapshot, kind))
    return count is None or angband_finale.owned(policy, snapshot, kind) - item.count < count


def gear_keep_reason(policy, snapshot, item) -> str | None:
    """``spell-finale-gear``: a piece of the set the finale wears (angband_finale ``owned_set``: the
    finale search's choice from the owned gear), wherever it lies, for item_need ``keep_reason`` --
    the one answer every sale, destruction and fund asks -- as melee_finale ``gear_keep_reason`` is
    for that style.  From the set's first search on (it is kept across the trips); None before it,
    and while the finale is not near (angband_finale ``preparing``)."""
    if snapshot is None or not getattr(item, "is_equipment", False) or not candidate(snapshot):
        return None
    from hengbot import angband_finale  # import cycle
    best = angband_finale.owned_set(policy) if angband_finale.preparing(snapshot) else None
    if best is None:
        return None
    from hengbot.equipment_optimizer import equipment_move_identity
    identity = equipment_move_identity(item)
    kept = any(equipment_move_identity(owned.item) == identity
               for _slot, owned in best.loadout.slots)
    return "spell-finale-gear" if kept else None


def reserve_due(policy, snapshot) -> bool:
    """The Healing-family reserve holds (healing_reserve ``finale_reserve``): a candidate with Mana
    Storm learned, the fourth book owned and the 95F recall depth reached (angband_finale
    ``PREPARE_DEPTH``, the depth the other styles' ``preparing`` reads)."""
    if not candidate(snapshot) or not realm_spells.learned(policy, mana_storm.SPELL_ID):
        return False
    from hengbot import angband_finale  # import cycle
    return (_book_count(policy, snapshot, owned=True) >= BOOK_COPIES
            and angband_finale.angband_depth(snapshot) >= angband_finale.PREPARE_DEPTH)
