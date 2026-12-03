"""A fixed quest's reward artifact as a piece the gear search can weigh (quest_value's reward path).

Supervisor 2026-12-03, after the owner's 「Q33の現在の取り扱いについて。現在3キャラとも長時間プレイしているが
足装備が貧弱。少なくとも現在のbotにとってはQ33の報酬は非常に有用であることがわかる。」: a fixed quest whose
reward is a known fixed artifact is also needed when the equipment decision would wear that artifact over
what the character owns now.  The question "would it be worn" has one owner, the gear search that judges
a shop's row (policy_equipment ``_shelf_candidate_worn``: the whole loadout's evaluation with the piece
added, owner 2026-11-22 「組全体の評価で比べる」); this module only builds the piece.

The piece is the artifact as src/artifact/fixed-art-generator.cpp makes it: the base kind of its
``base_item`` (lib/edit/BaseitemDefinitions.jsonc, for the name), ``parameter_value`` as the pval
(fixed-art-generator.cpp:222), ``base_ac`` / ``hit_bonus`` / ``damage_bonus`` / ``ac_bonus`` as the
armour and the bonuses, and the definition's ``flags`` (lib/edit/ArtifactDefinitions.jsonc) as the known
flags by their numbers in src/object-enchant/tr-types.h (the one copy of that table,
store_sale_knowledge.json ``flag_numbers``, which scripts/generate_store_sale_knowledge.py reads from the
header).  Names that are not object flags (the generation's XTRA_*, the curse
words) add nothing: a random extra power is not counted, so the piece is never better than the reward.
"""

from __future__ import annotations

import contextvars
import functools
import json
from pathlib import Path

from hengbot.model import StoreItem
from hengbot.store_sale import _value_knowledge

ROW_LETTER = "quest-reward"   # the piece's letter in the gear search (``shelf:quest-reward``)


def _find(name: str) -> Path | None:
    relative = Path("lib") / "edit" / name
    here = Path(__file__).resolve()
    return next((root / relative for root in (Path.cwd(), *here.parents) if (root / relative).is_file()), None)


def _read(name: str) -> dict:
    from hengbot.monrace_knowledge import _strip_jsonc
    path = _find(name)
    if path is None:
        return {}
    return json.loads(_strip_jsonc(path.read_text(encoding="utf-8")))


@functools.lru_cache(maxsize=1)
def _artifacts() -> dict:
    return {int(entry["id"]): entry for entry in _read("ArtifactDefinitions.jsonc").get("artifacts", ())}


@functools.lru_cache(maxsize=1)
def _base_names() -> dict:
    names = {}
    for entry in _read("BaseitemDefinitions.jsonc").get("baseitems", ()):
        kind = entry.get("itemkind", {})
        name = entry.get("name", {})
        names[(int(kind.get("type_value", -1)), int(kind.get("subtype_value", -1)))] = (
            name.get("ja", "") if isinstance(name, dict) else str(name))
    return names


@functools.lru_cache(maxsize=None)
def reward_row(artifact_id: int) -> StoreItem | None:
    """The fixed artifact ``artifact_id`` as fixed-art-generator.cpp makes it, or None when the
    definitions are not found or do not hold it."""
    entry = _artifacts().get(int(artifact_id))
    if entry is None:
        return None
    base = entry.get("base_item", {})
    tval, sval = int(base.get("type_value", 0)), int(base.get("subtype_value", 0))
    name = entry.get("name", {})
    prefix = name.get("ja", "") if isinstance(name, dict) else str(name)
    numbers = _value_knowledge()["flag_numbers"]
    flags = frozenset(int(numbers[flag]) for flag in entry.get("flags", ()) if flag in numbers)
    return StoreItem(
        letter=ROW_LETTER, name=f"★{prefix}{_base_names().get((tval, sval), '')}", count=1,
        tval=tval, sval=sval, price=0, is_equipment=True, is_artifact=True,
        to_h=int(entry.get("hit_bonus", 0)), to_d=int(entry.get("damage_bonus", 0)),
        to_a=int(entry.get("ac_bonus", 0)), ac=int(entry.get("base_ac", 0)),
        known_flags=flags, pval=int(entry.get("parameter_value", 0)), weight=int(entry.get("weight", 0)),
        exported_fields=frozenset({"aware", "known", "fully_known", "is_artifact", "to_h", "to_d", "to_a",
                                   "ac", "known_flags", "pval", "weight"}))


def worn(policy, snapshot, artifact_id: int) -> bool:
    """Whether the gear search would wear the reward over the owned gear (module docstring).  In town
    only: the search runs on the town visit's decided target (``_shelf_candidate_worn`` answers False
    before it, and on a dungeon floor the visit's inputs are not read).

    The search's own inputs ask the fixed-quest head (the quest supplies kept out of the catalogue,
    policy_supply ``_carry_procurement_strategy``), which asks this again: inside that reading the
    answer is this visit's last one for the row (False when none), never a second search."""
    if not snapshot.in_town:
        return False
    row = reward_row(artifact_id)
    if row is None:
        return False
    if _ASKING.get():
        return _last_answer(policy, row)
    token = _ASKING.set(True)
    try:
        return bool(policy._shelf_candidate_worn(snapshot, row))
    finally:
        _ASKING.reset(token)


_ASKING: contextvars.ContextVar[bool] = contextvars.ContextVar("quest_reward_item_asking", default=False)


def _last_answer(policy, row: StoreItem) -> bool:
    """This visit's last verdict of the gear search on ``row`` (policy_equipment keeps them per
    visit, owned set and row), False when it has none."""
    epoch = getattr(policy, "_town_visit_epoch", None)
    verdicts = vars(policy).get("_ability_gear_shelf_verdicts", {})
    answers = [worn for (visit, _signature, identity), worn in verdicts.items()
               if visit == epoch and identity[0] == row.name and identity[1:3] == (row.tval, row.sval)]
    return bool(answers[-1]) if answers else False
