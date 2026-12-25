"""The town's answer to "the owned gear's best set in the finale's rank", read, never searched.

Owner 2026-12-17 (the second time; 2026-11-24): the loadout arithmetic is done in the background
during the exploration and remembered; the town only reads it.  Coordinator 2026-12-25: that holds
for this set of a character whose finale is played (angband_finale ``preparing``, the Magic-Eater).

The background search (loadout_worker, mode ``finale``) takes about 100 s, so the pieces picked up
in the trip's last minutes were in the town's key and not in the worker's: the town missed, searched
again to its limit (cut, so never remembered), and paid that every visit -- n1-e life-026
2026-12-25, 115.6 s over 6 visits beyond the ordinary searches.

``keep_visit_answer`` answers, in this order (``Memory.owned_source`` names which, ``SOURCES``):

* ``exact``: the remembered answer of the town's own key;
* ``newest``: the newest remembered finale answer of this build whose chosen pieces are all owned;
* ``kept``: the set kept from the last visit (``Memory.owned_best``), its pieces all owned;
* ``none``: no set; the readiness judges the worn gear (angband_finale ``readiness``).

``newest`` and ``kept`` can lack the last pickups until a later background answer has them.  They
are never a set the character does not own: ``bind_owned_pieces`` counts the pieces, so one of two
equal rings sold is a piece gone.
"""
from __future__ import annotations

import io
import pickle
from dataclasses import replace

from hengbot.loadout_memory import read_entries

MODE = "finale"
SOURCES = ("exact", "newest", "kept", "none")
# The key's inputs an older answer must share: the build, the rules, and the finale's own mode.
_SAME_PARTS = ("code", "memory_version", "rules", "finale")


class _IdsUnpickler(pickle.Unpickler):
    """An ``OptimizationResult`` with every owned piece as its catalogue id."""

    def persistent_load(self, pid):
        return pid[1]


def _piece_content(item_id: str) -> str:
    """The catalogue id (``origin:content:n``) without its place and number."""
    return item_id.split(":")[1] if ":" in item_id else item_id


def bind_owned_pieces(piece_ids, items) -> tuple | None:
    """One owned piece of ``items`` for each id, each piece used once: the same id, else an equal
    piece wherever it lies now.  None when one is no longer owned."""
    left = {owned.id: owned for owned in items}
    found = [left.pop(piece, None) for piece in piece_ids]
    for index, piece in enumerate(piece_ids):
        if found[index] is None:
            equal = next((owned_id for owned_id in left if _piece_content(owned_id) == _piece_content(piece)), None)
            if equal is None:
                return None
            found[index] = left.pop(equal)
    return tuple(found)


def set_still_owned(entry, items) -> bool:
    """Every piece of the chosen set ``entry`` (EvaluatedLoadout) is in ``items``."""
    return bind_owned_pieces([owned.id for _slot, owned in entry.loadout.slots], items) is not None


def newest_finale_set(search_memory, items):
    """The chosen set of the newest remembered finale answer whose pieces are all in ``items``,
    bound to them, else None.  ``search_memory`` was asked its own key before (its ``parts``)."""
    for entry in reversed(read_entries(search_memory.path)):
        if (entry.mode != MODE or not entry.complete or not entry.result
                or any(entry.parts.get(name) != search_memory.parts.get(name)
                       for name in _SAME_PARTS)):
            continue
        try:
            best = _IdsUnpickler(io.BytesIO(entry.result)).load().best
        except Exception:  # a damaged entry answers nothing, as in loadout_memory ``exact``
            continue
        pieces = None if best is None else bind_owned_pieces([piece for _slot, piece in best.loadout.slots], items)
        if pieces is not None:
            slots = tuple((slot, owned) for (slot, _), owned in zip(best.loadout.slots, pieces))
            return replace(best, loadout=replace(best.loadout, slots=slots))
    return None


def keep_visit_answer(policy, snapshot, preparation, search_memory, items) -> None:
    """Keep the visit's set from ``preparation`` (warrior_optimization, asked ``memory_only``) or
    the fallbacks above.  A question blocked before its key (``search_memory.key`` None: the Home
    not scanned, say) changes nothing and is asked again, as a blocked search was."""
    from hengbot import angband_finale  # import cycle
    held = angband_finale.memory(policy)
    if getattr(preparation.result, "best", None) is not None:
        angband_finale.keep_owned_best(policy, snapshot, preparation)
        held.owned_source = "exact"
        return
    if search_memory.key is None:
        return
    best, source = newest_finale_set(search_memory, items), "newest"
    if best is None and held.owned_best is not None and set_still_owned(held.owned_best, items):
        best, source = held.owned_best, "kept"
    held.owned_best, held.owned_searched = best, True
    held.owned_source = "none" if best is None else source
