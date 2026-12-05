"""The melee finale's town side: readiness, keeps and the *Healing* purchase (stage S2).

Supervisor 2026-12-05, stage S2 of jsonlog/n1a-melee-finale-design-1205.md, after the owner's
2026-12-05 「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、必要なステータスや物資を逆算する時期」 (the
tactics and the counts: melee_finale_table).  The battle loop is stage S4 and not written, so
nothing here lifts the 95F cap, starts finale_prep's phase or reads a 99F/100F recall: the
style is not played (finale_style ``ACTIVE_STYLES``) and the readiness is never ready
(``melee_finale_table.BATTLE_LOOP_IMPLEMENTED``; scripts/finale_style_lint.py checks both).

* ``candidate``: a melee-finale candidate -- the melee style (finale_style), level 50, the
  Serpent of Chaos alive.
* ``readiness``: the table's equipment gates on the worn board and on the set the read-only
  search over the owned gear chose in the melee finale's rank (angband_finale ``owned_best``,
  equipment_optimizer ``melee_finale_rank``), the supplies of the next target (Oberon first,
  the Serpent's column once Oberon is dead) and of the Serpent, and the battle loop's row.
  angband_finale ``observe`` keeps it on a town board as the finale's report, which the life
  summary's ``current`` block lists (life_records ``finale_unmet``).
* ``kept_supply`` (item_fate ``supply_kept``): the *Healing*, Life, Heroism, Speed, *Destruction*
  scrolls and Runes of Protection are never sold while the rest of the owned stock (pack and
  Home) falls short of the table's count without this stack.
* ``gear_keep_reason`` (item_need ``keep_reason``): the pieces of the candidate set that give
  resist curse, resist shards or telepathy, else the first owned source of each.
* ``shortage`` / ``owned_share`` / ``black_market_units`` (stage S3, ``[melee-finale:prep]``):
  every table row is owed up to its ``goal`` (the Serpent's column, ``PURCHASE_TARGET``) less the
  owned stock (the *Destruction* row in uses: the scrolls and the carried staves' charges).  The
  existing town paths buy it: the Alchemist's Teleportation rung and errand (angband_finale), the
  Temple's Heroism errand and rung (policy_shop ``_heroism_shortage``), the visited Black
  Market's optional purchase for ``BLACK_MARKET_SUPPLIES`` (its departure reserve unchanged) on
  the existing 100,000-gold circuit (bm_tour).  All optional town work: no shortage holds the
  departure.

The Home: every keep is an owned stack staying where it is, bounded by the table (six kinds, at
most their counts; three abilities' pieces).  home_cap's rule holds: what the fate keeps stays,
and a Home of only kept stock stays over the cap without a stop (the tidy sells the rest); a
bought *Healing* stacks onto the Home's one *Healing* stack (one slot).
"""
from __future__ import annotations

from hengbot import finale_style
from hengbot import melee_finale_table as table
from hengbot.model import STORE_BLACK

# Lv50 (the supervisor's 「Lv50 non-ME with the finale target alive」): the readiness, the keeps
# and the purchase start there.
CANDIDATE_LEVEL = 50
OBERON_QUEST, SERPENT_QUEST = 8, 9   # lib/edit/quests 008_Oberon, 009_SerpentOfChaos
STAR_HEALING = (75, 38)


def _done(snapshot, quest_id: int) -> bool:
    from hengbot import angband_finale  # import cycle
    quest = (getattr(snapshot, "quests", None) or {}).get(quest_id)
    return quest is not None and quest.status in angband_finale.DONE_STATUSES


def candidate(snapshot) -> bool:
    """A melee-finale candidate: the melee style, level 50, the Serpent of Chaos alive."""
    player = getattr(snapshot, "player", None)
    return bool(finale_style.finale_style(snapshot) == finale_style.MELEE
                and getattr(player, "level", 0) >= CANDIDATE_LEVEL
                and not _done(snapshot, SERPENT_QUEST))


def next_target(snapshot) -> str:
    """Oberon first; the Serpent once Oberon's quest is done."""
    return table.SERPENT if _done(snapshot, OBERON_QUEST) else table.OBERON


# -- the supplies ---------------------------------------------------------------------------

def _staff_charges(snapshot) -> int:
    """The charges of the carried Staffs of *Destruction* whose charges are known."""
    from hengbot import destruction_means
    return sum(destruction_means.stack_charges(item)
               for item in destruction_means.known_staves(snapshot.inventory))


def measured(policy, snapshot, name: str, kind, *, owned: bool = True) -> int:
    """A row's count in the pack and the Home (``owned``) or in the pack alone; the *Destruction*
    row in uses: the scrolls plus the carried staves' charges (supervisor 2026-12-05)."""
    from hengbot import angband_finale  # import cycle
    count = (angband_finale.owned(policy, snapshot, kind) if owned
             else angband_finale.carried(snapshot, kind))
    if name == "destruction_uses":
        count += _staff_charges(snapshot)
    elif name == "stat_restore":
        # A Restore Strength + Restore Dexterity pair stands for one mushroom (supervisor 2026-12-05).
        pairs = [angband_finale.owned(policy, snapshot, potion) if owned
                 else angband_finale.carried(snapshot, potion)
                 for potion in (table.RESTORE_STR, table.RESTORE_DEX)]
        count += min(pairs)
    return count


def set_sustains(policy) -> tuple:
    """The Serpent's sustains (STR, DEX) the chosen owned set holds (``owned_best``), else ()."""
    best = _owned_best(policy)
    if best is None:
        return ()
    from hengbot.equipment_optimizer import melee_finale_sustains
    return melee_finale_sustains(best)


def required(policy, name: str, counts: dict, target: str) -> int:
    """A row's count for ``target``: the table's, the Serpent's stat restores 5 instead of 20 when
    the chosen set sustains both STR and DEX (melee_finale_table ``SERPENT_STAT_RESTORE_SUSTAINED``)."""
    if (name == "stat_restore" and target == table.SERPENT
            and len(set_sustains(policy)) == len(table.SERPENT_SUSTAINS)):
        return table.SERPENT_STAT_RESTORE_SUSTAINED
    return counts[target]


def supply_rows(policy, snapshot, target: str, *, owned: bool = True) -> dict:
    """The table's supplies for ``target``: ``{name: {measured, required, ready}}``, counted in
    the pack and the Home (``owned``) or in the pack alone."""
    rows = {}
    for name, kind, counts in table.SUPPLIES:
        count = measured(policy, snapshot, name, kind, owned=owned)
        need = required(policy, name, counts, target)
        rows[name] = {"measured": count, "required": need, "ready": count >= need}
        if name == "star_healing":
            rows[name]["provisional"] = table.STAR_HEALING_PROVISIONAL
        elif name == "destruction_uses":
            rows[name]["provisional"] = table.DESTRUCTION_PROVISIONAL
        elif name == "stat_restore":
            rows[name]["provisional"] = table.STAT_RESTORE_PROVISIONAL
    return rows


def carry_counts(policy, snapshot) -> dict:
    """What goes down to 99F/100F in the pack (``CARRIED_DOWN``): the next target's column,
    {kind: count}.  The *Destruction* row is its uses less the carried staves' charges in scrolls
    (the staves stay carried); the stat restores are the mushrooms owned up to the count, then one
    Restore Strength and one Restore Dexterity potion for each mushroom short (``measured``'s
    pairs).  ``policy`` None: the table's counts without the sustains' lower count, and every
    restore as mushrooms."""
    target = next_target(snapshot)
    counts = {}
    for name, kind, column in table.SUPPLIES:
        if name not in table.CARRIED_DOWN:
            continue
        need = column[target] if policy is None else required(policy, name, column, target)
        if name == "destruction_uses":
            need = max(0, need - _staff_charges(snapshot))
        elif name == "stat_restore" and policy is not None:
            from hengbot import angband_finale  # import cycle
            mushrooms = min(need, angband_finale.owned(policy, snapshot, kind))
            if need > mushrooms:
                counts[table.RESTORE_STR] = counts[table.RESTORE_DEX] = need - mushrooms
            need = mushrooms
        if need:
            counts[kind] = need
    return counts


def _row_of(kind):
    """(name, counts) of the SUPPLIES row of ``kind``, else None."""
    return next(((name, counts) for name, row_kind, counts in table.SUPPLIES if row_kind == kind),
                None)


def _count_of(kind) -> int | None:
    return next((count for _name, row_kind, count in table.KEPT_SUPPLIES if row_kind == kind), None)


def kept_supply(policy, snapshot, item) -> bool:
    """A stack of a kept kind (``KEPT_SUPPLIES``) the candidate's count needs: without it the
    rest of the owned stock (pack and Home) is short of the count."""
    if snapshot is None or not getattr(item, "aware", True) or not candidate(snapshot):
        return False
    kind = (item.tval, item.sval)
    count = _count_of(kind)
    if count is None:
        return False
    from hengbot import angband_finale  # import cycle
    return angband_finale.owned(policy, snapshot, kind) - item.count < count


def owed(policy, snapshot, kind) -> int:
    """What a table row still lacks for the candidate: its ``goal`` less the owned count (pack
    and Home; the *Destruction* row in uses).  0 for any other kind or character."""
    row = _row_of(kind)
    if row is None or not candidate(snapshot):
        return 0
    name, counts = row
    return max(0, required(policy, name, counts, table.PURCHASE_TARGET)
               - measured(policy, snapshot, name, kind))


def held(policy, snapshot, kind) -> bool:
    """A row owed whose purchase waits (supervisor 2026-12-05, before landing S3): while the style
    is not played (no preparation phase: angband_finale ``preparing``) nothing is bought ahead of
    the descent.  The simulated town visit of n1-a life-546 (tests/test_melee_finale_town_visit_1205.py)
    showed why: the Teleportation scrolls bought past the ordinary carry stayed in the pack even
    beside a Home stack of their kind (the ordinary deposit keeps the kept supplies carried), and
    the Home holds 240 of 240 stacks.  The row is reported (``held_purchases``), never a stop; the
    ordinary carries (the Heroism's 15, the Teleportation's departure count) buy as before."""
    from hengbot import angband_finale  # import cycle
    return owed(policy, snapshot, kind) > 0 and not angband_finale.preparing(snapshot)


def shortage(policy, snapshot, kind) -> int:
    """What the candidate's purchases still owe a table row (``owed``), 0 while it is ``held``."""
    if held(policy, snapshot, kind):
        return 0
    return owed(policy, snapshot, kind)


def owned_share(policy, snapshot, kind) -> float | None:
    """The share of a table row's ``goal`` owned (below 1.0 while short), else None."""
    row = _row_of(kind)
    if row is None or not candidate(snapshot):
        return None
    name, counts = row
    return min(1.0, measured(policy, snapshot, name, kind)
               / max(1, required(policy, name, counts, table.PURCHASE_TARGET)))


def black_market_kind(kind) -> bool:
    """A row the Black Market sells and no town store does (``BLACK_MARKET_SUPPLIES``)."""
    row = _row_of(kind)
    return row is not None and row[0] in table.BLACK_MARKET_SUPPLIES


def black_market_units(policy, snapshot, item) -> int:
    """The units of a Black Market ware of ``BLACK_MARKET_SUPPLIES`` the candidate still owes
    (``shortage``), else 0: the optional purchase's quantity (bounded by its reserve cap)."""
    store = getattr(snapshot, "store", None)
    kind = (item.tval, item.sval)
    if (store is None or store.store_type != STORE_BLACK or not getattr(item, "aware", True)
            or not black_market_kind(kind)):
        return 0
    return shortage(policy, snapshot, kind)


# -- the equipment --------------------------------------------------------------------------

def _gate_flags(abilities) -> frozenset:
    return frozenset(flag for name, flag, _why in table.EQUIPMENT_ABILITIES if name in abilities)


def board_missing(policy, snapshot) -> list:
    """The equipment gates the worn board misses (equipment_optimizer
    ``melee_finale_gate_failures`` over the board's abilities, permanent speed and HP)."""
    from hengbot import angband_finale  # import cycle
    from hengbot.equipment_optimizer import melee_finale_gate_failures
    from hengbot.speed_valuation import permanent_player_speed
    abilities = angband_finale._board_abilities(snapshot)
    return list(melee_finale_gate_failures(_gate_flags(abilities), permanent_player_speed(snapshot),
                                           snapshot.player.max_hp))


def _owned_best(policy):
    from hengbot import angband_finale  # import cycle
    return getattr(getattr(policy, angband_finale.MEMORY, None), "owned_best", None)


def _set_figures(entry) -> dict | None:
    if entry is None:
        return None
    from hengbot.speed_valuation import BASE_SPEED, loadout_speed, time_melee
    reading = getattr(entry.metrics, "finale_reading", None)
    return {"melee_per_10gt": round(time_melee(entry.metrics), 1),
            "melee_per_turn": round(entry.metrics.expected_dps, 1),
            "speed": loadout_speed(entry.metrics) - BASE_SPEED,
            "max_hp": None if reading is None else reading.max_hp,
            "pieces": {slot: owned.item.name for slot, owned in entry.loadout.slots}}


def owned_set(policy) -> dict | None:
    """The candidate set's figures and its cost against the everyday (worn) set, from the
    read-only search kept by angband_finale ``keep_owned_best``."""
    from hengbot import angband_finale  # import cycle
    from hengbot.equipment_optimizer import melee_finale_missing
    best = _owned_best(policy)
    if best is None:
        return None
    current = getattr(getattr(policy, angband_finale.MEMORY, None), "owned_current", None)
    chosen, everyday = _set_figures(best), _set_figures(current)
    from hengbot.equipment_optimizer import melee_finale_sustains
    report = {"missing": list(melee_finale_missing(best)), "set": chosen, "everyday": everyday,
              "sustains": list(melee_finale_sustains(best))}
    if everyday is not None:
        report["cost"] = {
            "melee_per_10gt": round(chosen["melee_per_10gt"] - everyday["melee_per_10gt"], 1),
            "speed": chosen["speed"] - everyday["speed"],
            "max_hp": (None if chosen["max_hp"] is None or everyday["max_hp"] is None
                       else chosen["max_hp"] - everyday["max_hp"])}
    return report


def gear_keep_reason(policy, snapshot, item) -> str | None:
    """``melee-finale-gear``: a piece giving resist curse, resist shards or telepathy that the
    candidate set wears, else (no set chosen yet) the first owned piece of each ability in the
    pack-then-Home order."""
    if (snapshot is None or not getattr(item, "is_equipment", False)
            or not candidate(snapshot)):
        return None
    flags = dict((name, flag) for name, flag, _why in table.EQUIPMENT_ABILITIES)
    wanted = {flags[name] for name in table.KEPT_GEAR_ABILITIES}
    own = frozenset(getattr(item, "known_flags", ()) or ())
    if not own & wanted:
        return None
    from hengbot.equipment_optimizer import equipment_identity
    identity = equipment_identity(item)
    best = _owned_best(policy)
    if best is not None:
        worn = any(equipment_identity(owned.item) == identity for _slot, owned in best.loadout.slots)
        return "melee-finale-gear" if worn else None
    owned = (*snapshot.equipment, *snapshot.inventory,
             *(getattr(policy, "_home_knowledge_items", ()) or ()))
    for flag in own & wanted:
        sources = [piece for piece in owned if getattr(piece, "is_equipment", False)
                   and flag in (getattr(piece, "known_flags", ()) or ())]
        if any(equipment_identity(piece) == identity
               for piece in sources[:table.KEPT_GEAR_PER_ABILITY]):
            return "melee-finale-gear"
    return None


# -- the readiness --------------------------------------------------------------------------

def _gear_missing(policy, snapshot) -> list:
    """The equipment gates the owned gear misses: the chosen owned set's (``owned_set``), else
    the worn board's (no set chosen yet)."""
    chosen = owned_set(policy)
    return board_missing(policy, snapshot) if chosen is None else list(chosen["missing"])


def ready_for(policy, snapshot, target: str) -> tuple[bool, list]:
    """The one answer the descent asks (stage S3): is the character ready to fight ``target``
    (``OBERON`` or ``SERPENT``), and the reasons it is not.

    * ``order:oberon-first``: the Serpent while Oberon is alive (its column is fought only after);
    * ``supply:<row>:<measured>/<required>``: a table row short in the pack and the Home;
    * ``gear:<gate>``: a gate the owned gear's chosen set (else the worn board) misses -- the set
      is worn for the descent by the preparation phase's swap, not before;
    * ``BATTLE_LOOP_REASON`` while the battle loop (stage S4) is not written, so never ready
      before it: with the supplies and the gear met it is the only reason left."""
    reasons = []
    if target == table.SERPENT and not _done(snapshot, OBERON_QUEST):
        reasons.append("order:oberon-first")
    for name, row in supply_rows(policy, snapshot, target).items():
        if not row["ready"]:
            reasons.append(f"supply:{name}:{row['measured']}/{row['required']}")
    reasons.extend(f"gear:{gate}" for gate in _gear_missing(policy, snapshot))
    if not table.BATTLE_LOOP_IMPLEMENTED:
        reasons.append(table.BATTLE_LOOP_REASON)
    return not reasons, reasons


def readiness(policy, snapshot) -> dict:
    """The table's rows on this board (record and report only: never ready while the battle
    loop is not written), with each target's column (``targets``: ``ready_for``)."""
    target = next_target(snapshot)
    owned_rows = supply_rows(policy, snapshot, target)
    worn = board_missing(policy, snapshot)
    chosen = owned_set(policy)
    owned_gear = worn if chosen is None else chosen["missing"]
    battle = {"ready": table.BATTLE_LOOP_IMPLEMENTED,
              "reason": None if table.BATTLE_LOOP_IMPLEMENTED else table.BATTLE_LOOP_REASON}
    report = {
        "style": finale_style.MELEE, "target": target,
        "owned": owned_rows,
        "carried": supply_rows(policy, snapshot, target, owned=False),
        "serpent": supply_rows(policy, snapshot, table.SERPENT),
        "equipment_owned": {"missing": list(owned_gear), "ready": not owned_gear,
                            "judged": "worn" if chosen is None else "owned-search",
                            "set": chosen},
        "equipment_worn": {"missing": list(worn), "ready": not worn},
        "battle_loop": battle,
        "targets": {name: dict(zip(("ready", "reasons"), ready_for(policy, snapshot, name)))
                    for name in table.TARGETS},
        "held_purchases": [name for name, kind, _counts in table.SUPPLIES
                           if held(policy, snapshot, kind)],
    }
    report["ready"] = ready(report)
    return report


def ready(report: dict) -> bool:
    """The next target's column is ready (``ready_for``), the battle loop's row among it (so
    never, before stage S4)."""
    column = report.get("targets", {}).get(report.get("target"), {})
    return bool(report.get("battle_loop", {}).get("ready") and column.get("ready"))
