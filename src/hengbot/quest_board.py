"""One board for every quest question of a decision whose boards differ in spare gear only.

The full-Home relief and the *Destruction* staff's fund ask the sale gates of every Home piece on
a probe board (policy_home ``_home_full_sale_candidate``: the board with that piece in the pack).
Each probe is a new snapshot object, and every quest answer (the fixed-quest head, the supply
gate, the quest verdicts) is remembered per snapshot object (item_reservation ``decision_memo``),
so each probe chose the next quest from the start.  n1-d life-022 2026-12-25 00:54 (BOT-SLOW):
6.3-11.4 s a decision, 13 decisions of one visit.

``shared`` answers with the decision's first board of the same quest reading: the same objects in
every field but the pack, and the same pack stacks but for ``UNREAD_TVALS``.
"""
from __future__ import annotations

from dataclasses import fields
from typing import Any

from hengbot.item_reservation import decision_view
from hengbot.model import (
    TVAL_AMULET, TVAL_BOOTS, TVAL_CLOAK, TVAL_CROWN, TVAL_DRAG_ARMOR, TVAL_GLOVES,
    TVAL_HAFTED, TVAL_HARD_ARMOR, TVAL_HELM, TVAL_POLEARM, TVAL_RING, TVAL_SHIELD,
    TVAL_SOFT_ARMOR, TVAL_SWORD, Snapshot,
)

# The carried gear no quest question reads from the pack.  They read there: attack wands and rods
# (attack_expectation), ammunition (quest_ranged_force), the *Destruction* means, supplies, and for
# the throwing torches a crossbow and a light (torch_release).  Worn and target pieces are read
# from the equipment and the catalogue; the lent hands' piece is the exception ``shared`` names.
UNREAD_TVALS = frozenset({
    TVAL_HAFTED, TVAL_POLEARM, TVAL_SWORD, TVAL_BOOTS, TVAL_GLOVES, TVAL_HELM, TVAL_CROWN,
    TVAL_SHIELD, TVAL_CLOAK, TVAL_SOFT_ARMOR, TVAL_HARD_ARMOR, TVAL_DRAG_ARMOR, TVAL_AMULET,
    TVAL_RING,
})
_OTHER_FIELDS = tuple(each.name for each in fields(Snapshot) if each.name != "inventory")


def shared(policy: Any, snapshot: Any) -> Any:
    """The decision's first board that answers every quest question as ``snapshot`` does.

    ``snapshot`` itself outside a decision, and while the hands are lent (mining_loadout): the
    depth gates then read the pack's weapon (ability_sources ``lent_hands_abilities``)."""
    boards = decision_view(policy, "quest-boards")
    if boards is None or not isinstance(snapshot, Snapshot):
        return snapshot
    from hengbot import mining_loadout  # import cycle (it reads the policy)
    if mining_loadout.hands_lent(policy, snapshot):
        return snapshot
    # The first board stays in ``boards``, so the ids of what it holds are not used again; so does
    # every board already asked about, whose key is made once (the retention asks one board tens of
    # thousands of times a town decision: n1-b life-476 2026-12-29).
    keys = decision_view(policy, "quest-board-keys")
    kept = keys.get(id(snapshot))
    if kept is None:
        kept = keys[id(snapshot)] = (snapshot, (
            tuple(id(getattr(snapshot, name)) for name in _OTHER_FIELDS),
            tuple(id(stack) for stack in snapshot.inventory if stack.tval not in UNREAD_TVALS)))
    return boards.setdefault(kept[1], snapshot)
