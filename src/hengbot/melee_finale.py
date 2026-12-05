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
* ``shortage`` / ``owned_share`` (angband_finale's Black Market answers): the *Healing* the
  visited Black Market's existing purchase path buys (policy_shop
  ``_black_market_optional_purchase``, its departure reserve and gold rules unchanged), up to
  the Serpent's count.

The Home: every keep is an owned stack staying where it is, bounded by the table (six kinds, at
most their counts; three abilities' pieces).  home_cap's rule holds: what the fate keeps stays,
and a Home of only kept stock stays over the cap without a stop (the tidy sells the rest); a
bought *Healing* stacks onto the Home's one *Healing* stack (one slot).
"""
from __future__ import annotations

from hengbot import finale_style
from hengbot import melee_finale_table as table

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

def supply_rows(policy, snapshot, target: str, *, owned: bool = True) -> dict:
    """The table's supplies for ``target``: ``{name: {measured, required, ready}}``, counted in
    the pack and the Home (``owned``) or in the pack alone."""
    from hengbot import angband_finale  # import cycle
    rows = {}
    for name, kind, counts in table.SUPPLIES:
        measured = (angband_finale.owned(policy, snapshot, kind) if owned
                    else angband_finale.carried(snapshot, kind))
        required = counts[target]
        rows[name] = {"measured": measured, "required": required, "ready": measured >= required}
        if name == "star_healing":
            rows[name]["provisional"] = table.STAR_HEALING_PROVISIONAL
    return rows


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


def shortage(policy, snapshot, kind) -> int:
    """The *Healing* the candidate's purchases still owe: the Serpent's count less the owned."""
    if kind != STAR_HEALING or not candidate(snapshot):
        return 0
    from hengbot import angband_finale  # import cycle
    target = dict((name, counts) for name, _kind, counts in table.SUPPLIES)["star_healing"]
    return max(0, target[table.SERPENT] - angband_finale.owned(policy, snapshot, kind))


def owned_share(policy, snapshot, kind) -> float | None:
    """The share of the *Healing* count owned (below 1.0 while short), else None."""
    if kind != STAR_HEALING or not candidate(snapshot):
        return None
    from hengbot import angband_finale  # import cycle
    target = dict((name, counts) for name, _kind, counts in table.SUPPLIES)["star_healing"]
    return min(1.0, angband_finale.owned(policy, snapshot, kind) / target[table.SERPENT])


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
    report = {"missing": list(melee_finale_missing(best)), "set": chosen, "everyday": everyday}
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

def readiness(policy, snapshot) -> dict:
    """The table's rows on this board (record and report only: never ready while the battle
    loop is not written)."""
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
    }
    report["ready"] = ready(report)
    return report


def ready(report: dict) -> bool:
    """Every row met, the battle loop's among them (so never, before stage S4)."""
    return bool(report.get("battle_loop", {}).get("ready")
                and all(row["ready"] for row in report["owned"].values())
                and report["equipment_owned"]["ready"] and report["equipment_worn"]["ready"])
