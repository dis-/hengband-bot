"""town-search-delta-1221: the finale memo is bounded; each Light Crossbow is tested once.

n1-c 2026-12-21 (n1c-worker-stderr.log): the background worker died four times with MemoryError
in ``finale_exhaustive_search`` (warrior_loadout_search ``FinaleFigures.rank_key``, the memo
dictionary growing without bound) at the worker's 1 GiB address-space ceiling (peak RSS 758 MB).
The memo is a cache of a pure function (``_rank_key``): emptying it can only recompute the same
keys, so the search's answer is the same with any bound.

The search runs over the recorded dual-wield catalogue (scripts/inspect_dualwield_recorded.py).
Hand-given values: the figures of ``_figures`` (base speed 10, INT 18 and CON 18 plus the gear's
bonus, max HP 300 + 10 per CON bonus, power success 50 + INT bonus) and the bounds 1 and 4.
"""

import tests  # noqa: F401 -- isolate runtime paths

import unittest
from unittest.mock import patch

from hengbot import warrior_loadout_search
from hengbot.warrior_loadout_search import FinaleFigures, finale_exhaustive_search
from test_background_loadout_search_1220 import RecordedBoard, _same_answer


def _figures():
    return FinaleFigures(
        base_speed=10, intrinsic_flags=frozenset(),
        intelligence=lambda bonus: 18 + bonus, constitution=lambda bonus: 18 + bonus,
        max_hp=lambda bonus: 300 + 10 * bonus,
        power_success=lambda bonus, flags: 50 + bonus)


def _search(figures):
    return finale_exhaustive_search(
        RecordedBoard.items, figures,
        current_item_ids=frozenset(item.id for item in RecordedBoard.items
                                   if item.origin == "equipped"))


class FinaleMemoBoundTest(unittest.TestCase):
    def test_a_tiny_bound_gives_the_same_sets(self):
        unbounded = _search(_figures())
        for bound in (1, 4):
            figures = _figures()
            with patch.object(warrior_loadout_search, "FINALE_RANK_MEMO_LIMIT", bound):
                bounded = _search(figures)
            self.assertLessEqual(len(figures.__dict__["_memo"]), bound)
            self.assertEqual(bounded.loadouts, unbounded.loadouts)
            self.assertEqual(bounded.complete, unbounded.complete)
            self.assertEqual(bounded.nodes, unbounded.nodes)
        self.assertTrue(unbounded.loadouts)


class LightCrossbowOncePerPieceTest(unittest.TestCase):
    """The selection tests each owned Light Crossbow once (``distinct_pieces``), not once per
    loadout wearing it: the recorded catalogue holds one (ライト・クロスボウ in the Home)."""

    def test_the_whole_answer_is_the_same_as_testing_every_repeat(self):
        once = RecordedBoard.prepare(None)
        with patch("hengbot.equipment_optimizer.distinct_pieces", side_effect=list):
            repeated = RecordedBoard.prepare(None)
        _same_answer(self, once, repeated)
        self.assertEqual(once.result.combinations_considered,
                         repeated.result.combinations_considered)


if __name__ == "__main__":
    unittest.main()
