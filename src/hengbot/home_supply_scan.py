"""Which departure supplies the remembered Home holds: one scan per Home record (speed only).

Supervisor 2026-12-17 (decision-speed-1217): a town decision computes the supply ledger
(policy_supply ``_compute_supply_ledger``) about 300 times, and each computation scanned the
whole remembered Home once per supply kind (``_store_item_is_supply``): about 250 000 item
tests a town decision, the largest own time of the town's choice in the profile of the
12-17 boards.

The answer depends on nothing but the Home record and the kind: ``_home_knowledge_items`` is a
tuple of frozen ``StoreItem`` rows (rebound, never changed in place, policy_home), and
``_store_item_is_supply`` reads only the item's own fields.  So the answer is kept for the
record object it was computed on and is read again only while ``_home_knowledge_items`` is that
same object; a new record (any Home observation or reset rebinds the attribute) is a miss.
The record is held so its identity cannot be reused.  Nothing else is cached: whether the record
is current (``_home_knowledge_current``) and the Magic-Eater's mana-food test (which reads the
policy and the board) stay with the caller.
"""
from __future__ import annotations

# (the Home record the answers belong to, {kind: whether a row of the record supplies it}).
_scan: tuple[tuple | None, dict[str, bool]] = (None, {})


def holds_supply(items: tuple, kind: str, is_supply) -> bool:
    """Whether a row of ``items`` (the remembered Home) is a ``kind`` supply.

    ``is_supply`` is ``_store_item_is_supply`` (a pure test of the item and the kind).
    """
    global _scan
    if not isinstance(items, tuple):
        # A list can change in place under the same identity: no answer is kept for it.
        return any(is_supply(item, kind) for item in items)
    record, answers = _scan
    if record is not items:
        answers = {}
        _scan = (items, answers)
    answer = answers.get(kind)
    if answer is None:
        answer = any(is_supply(item, kind) for item in items)
        answers[kind] = answer
    return answer
