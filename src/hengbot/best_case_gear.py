"""A piece not fully known is judged by its best case: worth its *Identify*, or sold.

Owner 2026-12-25 「特に自宅に*鑑定*が済んでいないアイテムが大量にある点、売却するべき弱いアイテムを
大量に保管している点は要確認」.  n1-a life-550 2026-12-25 05:06: 95 of the Home's 240 stacks were
known pieces owing their *Identify* (80 egos, 15 artifacts), held from every sale by that debt
(item_fate ``awaits_identification``) while no *Identify* was owned, so they waited for days.

Coordinator 2026-12-25 (D1, D2): the piece is judged by the best it can be -- what the board
shows, plus every ability its ego can still hide -- with the loadout search's own comparison,
never a second scoring:

* the search (warrior_optimization ``prepare_warrior_optimization``) runs over the owned pieces
  with the best cases in place of the pieces, for the ordinary set (its destination's and gate's
  bands), and for a melee finale's set (``finale=`` equipment_optimizer ``finale_order``);
* for the DEVICE and the SPELL finale a piece counts as chosen while no other choice of its slot
  dominates it on the figures ``finale_rank`` is built from (speed, INT, CON, the gates' and the
  score's flags): the first, exact step of the finale's exhaustive search (warrior_loadout_search
  ``_undominated``; ``finale_frontier``).  The search itself has no bound to state here: over
  this Home's 301 pieces and cases it did not end in 28 minutes, the step takes a second;
* a piece whose best case a chosen set wears is worth its *Identify* (``IDENTIFY``) and leaves the
  field; the search runs again until no best case is chosen;
* what is left cannot enter a set the search would choose, whatever it hides: ``SELL``.  The last
  sets hold no best case, so the verdict stands on owned, fully read pieces only (``basis``) and
  holds as long as those are owned.  An unlucky *Identify* of another piece never changes it.
* a piece one of whose best cases closes an unmet depth row, at any depth, is not sold unread
  either (depth_gap_gear ``keep_reason``, the rule that keeps a read piece so): the searches above
  ask only their own bands' abilities.  Read on every board, so it follows the worn kit;
* an artifact is never judged by its best case (its powers are its own): always ``IDENTIFY``; so
  are a worn piece and a piece whose hidden abilities the ego table does not tell
  (``best_cases`` None).

The background worker (loadout_worker, owner 2026-12-17) computes it while the character explores
(``judge_best_cases``) and writes ``FILE`` beside the loadout memory; the town only reads (``sold_unread``).
Without an answer a piece waits as before.
"""
from __future__ import annotations

import functools
import itertools
import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Iterable

from hengbot.equipment_optimizer import OwnedEquipment, equipment_move_identity
from hengbot.model import RANDOM_RESIST_DRAGON_PROTECTORS, item_requires_full_identification

FILE = "best-case-gear.json"
MODE = "best-case"          # the worker's job mode
SELL, IDENTIFY = "sell", "identify"

# What each generation trait adds at random (src/object-enchant/object-ego.cpp
# ``ego_invest_extra_abilities``, object-boost.cpp), by the ego table's flag names.
_ELEMENTS = ("RES_ACID", "RES_ELEC", "RES_COLD", "RES_FIRE")
_HIGH = ("RES_POIS", "RES_LITE", "RES_DARK", "RES_SHARDS", "RES_BLIND", "RES_CONF", "RES_SOUND",
         "RES_NETHER", "RES_NEXUS", "RES_CHAOS", "RES_DISEN", "RES_FEAR", "RES_TIME", "RES_WATER",
         "RES_CURSE")
_WEAK_ESP = ("ESP_ANIMAL", "ESP_UNDEAD", "ESP_DEMON", "ESP_ORC", "ESP_TROLL", "ESP_GIANT",
             "ESP_DRAGON", "ESP_HUMAN", "ESP_GOOD", "ESP_UNIQUE")
_STRONG_ESP = ("ESP_EVIL", "TELEPATHY", "ESP_NONLIVING")
_SUSTAINS = ("SUST_STR", "SUST_INT", "SUST_WIS", "SUST_DEX", "SUST_CON", "SUST_CHR")
_POWERS = ("LEVITATION", "LITE_1", "SEE_INVIS", "WARNING", "SLOW_DIGEST", "REGEN", "FREE_ACT",
           "HOLD_EXP", *_WEAK_ESP)
# One resistance of the list: each outcome is a case of its own, so a piece is never credited
# with two resistances the game cannot give it together.
ONE_RESISTANCE = {
    "XTRA_H_RES": _HIGH,
    "XTRA_E_RES": _ELEMENTS,
    "XTRA_D_RES": (*_ELEMENTS, "RES_POIS"),
    # one_lordly_high_resistance leaves out poison and disenchantment.
    "XTRA_L_RES": tuple(name for name in _HIGH if name not in ("RES_POIS", "RES_DISEN")),
    "XTRA_RES": (*_ELEMENTS, *_HIGH),
}
# The rest are credited whole (the best case is never too low): a sustain, a power, telepathies.
CREDITED_WHOLE = {
    "ONE_SUSTAIN": _SUSTAINS,
    "XTRA_POWER": _POWERS,
    "XTRA_RES_OR_POWER": (*_ELEMENTS, *_HIGH, *_POWERS),
    "HIGH_TELEPATHY": (*_STRONG_ESP, *_WEAK_ESP),
    "LOW_TELEPATHY": (*_STRONG_ESP, *_WEAK_ESP),
    "XTRA_L_ESP": _WEAK_ESP,
}
# apply-magic-hafted.cpp ``adjust_for_ego``: a hafted weapon of Earthquakes may hide extra blows.
EGO_EARTHQUAKES = 79
# The jewelry's makers add abilities the ego table does not list (apply-magic-ring.cpp,
# apply-magic-amulet.cpp): never judged by a best case.
_JEWELRY = (40, 45)


@functools.lru_cache(maxsize=1)
def _egos() -> dict:
    from hengbot.quest_reward_item import _read
    return {int(entry["id"]): entry for entry in _read("EgoDefinitions.jsonc").get("egos", ())}


def _numbers(names: Iterable[str]) -> frozenset[int]:
    from hengbot.store_sale import _value_knowledge
    table = _value_knowledge()["flag_numbers"]
    return frozenset(int(table[name]) for name in names if name in table)


@functools.lru_cache(maxsize=None)
def hidden_outcomes(ego_id: int, dragon: bool) -> tuple[frozenset[int], ...] | None:
    """The ability sets an unread piece of the ego may hide, each a best case, or None when the
    ego table does not tell (no such ego)."""
    whole: set[str] = set()
    choices: list[tuple[str, ...]] = []
    if dragon:
        # object-boost.cpp ``dragon_resist`` repeats without a bound: any of them together.
        whole.update((*_ELEMENTS, *_HIGH))
    if ego_id:
        entry = _egos().get(ego_id)
        if entry is None:
            return None
        names = [*entry.get("flags", ()),
                 *(name for extra in entry.get("extra_flags", ()) for name in extra["flags"])]
        for name in names:
            if name in ONE_RESISTANCE:
                choices.append(ONE_RESISTANCE[name])
            else:
                whole.update(CREDITED_WHOLE.get(name, (name,)))
        if ego_id == EGO_EARTHQUAKES:
            whole.add("BLOWS")
    elif not dragon:
        return None
    # A drawback the ego may hide adds nothing to a best case.
    from hengbot.item_fate import _DRAWBACK_FLAGS  # import cycle
    sure = _numbers(whole) - _DRAWBACK_FLAGS
    return tuple(sorted({sure | _numbers(pick) for pick in itertools.product(*choices)}, key=sorted))


def owes_identify(item: Any) -> bool:
    """A known piece that still owes its *Identify*."""
    return bool(item.known and not item.fully_known and not item.is_cursed
                and item_requires_full_identification(item))


def judgeable(item: Any) -> bool:
    """It owes its *Identify* and the board told its ego (a row a checkpoint kept from before
    ``ego_id`` was read did not: it waits for the next Home page)."""
    return owes_identify(item) and not (
        item.is_ego and not item.is_artifact and not getattr(item, "ego_id", 0))


@functools.lru_cache(maxsize=1024)
def _best_items(item: Any, ego_id: int) -> tuple[Any, ...] | None:
    """The unread piece as each best case, those another one covers left out, or None when the ego
    table does not tell.  Remembered: every board asks (``ego_id`` is no part of an item's equality)."""
    outcomes = hidden_outcomes(
        ego_id if item.is_ego else 0, (item.tval, item.sval) in RANDOM_RESIST_DRAGON_PROTECTORS)
    if outcomes is None:
        return None
    flags = {item.known_flags | outcome for outcome in outcomes}
    return tuple(replace(item, fully_known=True, known_flags=case)
                 for case in sorted((case for case in flags if not any(case < other for other in flags)),
                                    key=sorted))


def best_cases(owned: OwnedEquipment) -> tuple[OwnedEquipment, ...] | None:
    """The best an unread piece can be, one per hidden outcome (the ones another one covers left
    out), or None when it is not judged so."""
    item = owned.item
    if item.is_artifact or owned.origin == "equipped" or item.tval in _JEWELRY:
        return None
    cases = _best_items(item, int(getattr(item, "ego_id", 0) or 0))
    if cases is None:
        return None
    return tuple(replace(owned, id=f"{owned.id}~{index}", item=case) for index, case in enumerate(cases))


def judge_best_cases(search: Callable[[tuple[OwnedEquipment, ...]], Iterable[Iterable[str]] | None],
          items: tuple[OwnedEquipment, ...], *, deadline: float | None = None) -> dict:
    """The verdict of every piece owing its *Identify*: ``{"verdicts": {identity: verdict},
    "basis": [identities], "rounds": n, "complete": bool}``.

    ``search(items)`` answers the chosen sets over ``items`` (their item ids), or None when it could
    not.  Past ``deadline`` (time.monotonic) or without an answer nothing more is judged and the
    answer is not ``complete``: it replaces none (loadout_worker ``_finish``)."""
    verdicts: dict[str, str] = {}
    cases: dict[str, tuple[OwnedEquipment, ...]] = {}
    settled = []
    for owned in items:
        found = best_cases(owned) if judgeable(owned.item) else ()
        if found:
            cases[owned.id] = found
        else:
            settled.append(owned)
            if found is None:
                verdicts[equipment_move_identity(owned.item)] = IDENTIFY
    identity = {owned.id: equipment_move_identity(owned.item) for owned in items}
    basis: list[str] = []
    rounds, complete = 0, not cases
    while cases:
        if deadline is not None and time.monotonic() >= deadline:
            break
        chosen = search((*settled, *(case for found in cases.values() for case in found)))
        if chosen is None:
            break
        rounds += 1
        worn = {item_id for ids in chosen for item_id in ids}
        entered = {item_id.rpartition("~")[0] for item_id in worn if "~" in item_id}
        if not entered:
            basis = sorted({identity[item_id] for item_id in worn})
            for item_id in cases:
                verdicts.setdefault(identity[item_id], SELL)
            complete = True
            break
        for item_id in entered:
            # A copy alike in everything shown is as good a hope: one verdict for both.
            verdicts[identity[item_id]] = IDENTIFY
            for other in [other for other in cases if identity[other] == identity[item_id]]:
                del cases[other]
        complete = not cases
    return {"verdicts": verdicts, "basis": basis, "rounds": rounds, "complete": complete}


# --- the background worker's job (loadout_worker) ---------------------------------------------

def finale_orders(snapshot: Any) -> tuple:
    """The finale searches the character's own way to fight it needs (finale_style), as
    ``finale=`` of the search; its order is equipment_optimizer ``finale_order``."""
    from hengbot import finale_style
    from hengbot.equipment_optimizer import FINALE_MELEE, FINALE_MELEE_SERPENT
    style = finale_style.finale_style(snapshot)
    if style is None:
        return ()
    return (FINALE_MELEE, FINALE_MELEE_SERPENT) if style == finale_style.MELEE else (True,)


def judgement_due(policy: Any, items: Iterable[OwnedEquipment]) -> bool:
    """A piece of the search's field owes its *Identify* and no standing verdict names it."""
    owed = {equipment_move_identity(owned.item) for owned in items if judgeable(owned.item)}
    if not owed:
        return False
    answer = _read_answer(getattr(policy, "_best_case_gear_path", None))
    return not (owed <= set(answer.get("verdicts", ())) and _stands(policy, answer))


def finale_frontier(job: dict, items: tuple[OwnedEquipment, ...]) -> frozenset[str]:
    """The pieces the DEVICE or SPELL finale's set may be made of: each in a choice of its slot
    (the two hands as one) no other choice dominates on the finale's figures.  A piece left out can
    be replaced in any set by one at least as good in ``finale_rank``; the rings are left to the
    ordinary search (none is judged by a best case)."""
    from hengbot import warrior_loadout_search as finale_search
    from hengbot.equipment_optimizer import (
        ABILITY_FLAG, DEPTH_BANDS, FINALE_IMMUNITY_ELEMENT, FINALE_RESISTANCES, TR_RES_BLIND,
        TR_RES_CURSE, TR_RES_LITE, TR_SUST_INT, TR_TELEPATHY, required_abilities)
    relevant = (FINALE_RESISTANCES | frozenset(FINALE_IMMUNITY_ELEMENT)
                | {TR_RES_CURSE, TR_RES_BLIND, TR_RES_LITE, TR_TELEPATHY, TR_SUST_INT,
                   finale_search.TR_DEC_MANA, finale_search.TR_EASY_SPELL}
                | {ABILITY_FLAG[ability] for ability in required_abilities(DEPTH_BANDS[0])})
    from hengbot.warrior_optimization import finale_left_out_ids
    excluded = (job["inputs"].get("search_excluded_item_ids", frozenset())
                | finale_left_out_ids(job["snapshot"], items, job["inputs"].get("calibration"),
                                      job["inputs"].get("storm_cost")))
    # A best case no better than a read piece is dominated by it.
    legal = sorted((owned for owned in items
                    if owned.exploration_legal and owned.id not in excluded),
                   key=lambda owned: ("~" in owned.id, owned.id))
    order = itertools.count()
    choices = finale_search._finale_hand_choices(legal, {}, relevant, order)
    for slot in finale_search.FIXED_SLOTS:
        choices.extend(finale_search._undominated([
            finale_search._finale_choice(((slot, owned),), None, relevant, next(order))
            for owned in legal if finale_search.slot_for(owned.item) == slot]))
    return frozenset(owned.id for choice in choices for _slot, owned in choice.slots)


def judge_owing_job(job: dict, seconds: float) -> dict:
    """The worker's body: ``judge_best_cases`` with the town's own search (warrior_optimization)."""
    from hengbot.loadout_memory import SearchMemory
    from hengbot.warrior_optimization import prepare_warrior_optimization
    deadline = time.monotonic() + seconds
    modes = [{}, *({"finale": order, "cap_lifted": True}
                   for order in job["finale_orders"] if order is not True)]

    def best_sets(items: tuple[OwnedEquipment, ...]) -> list[Iterable[str]] | None:
        chosen = [finale_frontier(job, items)] if True in job["finale_orders"] else []
        for mode in modes:
            left = deadline - time.monotonic()
            if left <= 0:
                return None
            # Remembers nothing; it tells whether a time limit cut the search.
            memory = SearchMemory(None)
            prepared = prepare_warrior_optimization(
                job["snapshot"], items, job["knowledge"], **{**job["inputs"], **mode},
                search_memory=memory, timeout_seconds=left, closure_time_cap=left,
                finale_search_seconds=left)
            best = prepared.result.best if prepared.result is not None else None
            if best is None or not memory.complete:
                return None
            chosen.append(best.loadout.item_ids)
        return chosen

    return judge_best_cases(best_sets, tuple(job["items"]), deadline=deadline)


def write_answer(path: Path, answer: dict) -> None:
    from hengbot.loadout_memory import write_atomic
    write_atomic(path, json.dumps(answer, sort_keys=True).encode("utf-8"))


# --- the policy's side --------------------------------------------------------------------------

# The file's content by (path, size, mtime): read once per change.
_READ_CACHE: dict[str, tuple[tuple[int, int], dict]] = {}


def _read_answer(path: Path | None) -> dict:
    if path is None:
        return {}
    try:
        stat = Path(path).stat()
        stamp = (stat.st_size, stat.st_mtime_ns)
        cached = _READ_CACHE.get(str(path))
        if cached is None or cached[0] != stamp:
            answer = json.loads(Path(path).read_text(encoding="utf-8"))
            cached = (stamp, answer if isinstance(answer, dict) else {})
            _READ_CACHE[str(path)] = cached
        return cached[1]
    except (OSError, ValueError):
        return {}


def _stands(policy: Any, answer: dict) -> bool:
    """Every piece the last sets wear is still owned: the best cases still lose to them."""
    owned = {equipment_move_identity(piece.item) for piece in policy._equipment_catalog.items}
    return owned.issuperset(answer.get("basis", ()))


def _closes_depth_row(policy: Any, snapshot: Any, owned: OwnedEquipment) -> bool:
    """A best case of the piece would be kept, read, for a depth row the character does not meet."""
    from hengbot import depth_gap_gear
    return any(depth_gap_gear.keep_reason(policy, snapshot, case.item, hoped=True) is not None
               for case in best_cases(owned) or ())


def refresh_sold_unread(policy: Any, snapshot: Any) -> None:
    """Tell the catalogue which pieces are sold unread (its ``sold_unread``), once a board.

    While a Home scan is under way the catalogue misses pages, so the last answer is kept."""
    catalog = policy._equipment_catalog
    if not catalog.home_scan_complete:
        return
    answer = _read_answer(getattr(policy, "_best_case_gear_path", None))
    sold = frozenset(identity for identity, verdict in answer.get("verdicts", {}).items()
                     if verdict == SELL)
    if sold and not _stands(policy, answer):
        sold = frozenset()
    if sold:
        kept = {}
        for owned in catalog.items:
            identity = equipment_move_identity(owned.item) if owes_identify(owned.item) else None
            if identity in sold and identity not in kept:
                kept[identity] = _closes_depth_row(policy, snapshot, owned)
        sold = frozenset(identity for identity in sold if not kept.get(identity))
    catalog.set_sold_unread(sold)


def sold_unread(policy: Any, item: Any) -> bool:
    """The one answer to "is this piece sold without its *Identify*"."""
    catalog = getattr(policy, "_equipment_catalog", None)
    return catalog is not None and catalog.sells_unread(item)


def worth_reading_first(policy: Any, items: Iterable[Any]) -> list:
    """``items`` with those the judgement names worth their *Identify* first (D2), those kept for a
    depth row (``_closes_depth_row``) among them."""
    answer = _read_answer(getattr(policy, "_best_case_gear_path", None))
    verdicts, stands = answer.get("verdicts", {}), _stands(policy, answer)

    def worth(item: Any) -> bool:
        verdict = verdicts.get(equipment_move_identity(item))
        return verdict == IDENTIFY or (verdict == SELL and stands and not sold_unread(policy, item))

    return sorted(items, key=lambda item: not worth(item))
