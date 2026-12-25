"""The town reads the owned gear's best finale set from the background search's answers.

n1-e life-026 (Magic-Eater, 95F, 2026-12-25 13:04:47, BOT-SLOW: 24.3 s in decision 22475): the
background search's newest finale answer lacked the two pieces picked up after it began (a Claymore
and a Heavy Lance), so the town's key missed it and the town searched the finale's rank itself, to
its limit, on every visit (finale_owned_answer).

Fixture (tests/extract_n1e_026_finale_owned_1225_fixture.py): that visit's town-arrival checkpoint,
its first 8 rows and the remembered searches the town read, replayed through the public
``choose_key`` with the soak CLI's rewrites.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import angband_finale, finale_prep, loadout_memory, warrior_optimization
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-026-finale-owned-1225"
ROWS = 8
# The newest remembered finale answer's crown (the town's own cut search chose another one).
CROWN = "テレパシーの宝冠"
RING = "スピードの指輪 (+7)"


class FinaleOwned1225RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        driver = cli_driver(Path(cls.scratch.name))
        cls.policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name), driver=driver)
        cls.path = Path(cls.policy._loadout_memory_path)
        # The entries name the build that remembered them; the replay reads them as that build.
        code = loadout_memory.read_entries(cls.path)[-1].parts["code"]
        patcher = mock.patch.object(loadout_memory, "CODE_DIGEST", code)
        patcher.start()
        cls.addClassCleanup(patcher.stop)
        seeds, cls.finale_searches, cls.rows = warrior_optimization.finale_seed_loadouts, [], []

        def counted(*args, **kwargs):
            cls.finale_searches.append(cls.policy._decision_sequence)
            return seeds(*args, **kwargs)

        with mock.patch.object(warrior_optimization, "finale_seed_loadouts", counted):
            for recorded, supply in steps:
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    chosen = cls.policy.choose_key(board)
                    reason = cls.policy.last_reason
                    key = driver(cls.policy, board, chosen)
                cls.rows.append((recorded, chosen, reason))
                if key:
                    cls.policy.confirm_key_posted(key)
                    chain = cls.policy.peek_staged_prompt_chain()
                    if chain is not None and staged_prompt_chain_matches(chain, key):
                        cls.policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        cls.board = board
        cls.catalog = tuple(cls.policy._equipment_catalog.items)

    def test_the_rows_as_recorded(self):
        self.assertEqual(len(self.rows), ROWS)
        for recorded, chosen, reason in self.rows:
            with self.subTest(row=recorded["row"]):
                self.assertEqual((chosen, reason), (recorded["key"], recorded["reason"]))

    def test_the_town_searches_no_finale_set(self):
        # Before: decision 22475 searched it to the 8 s and 30 s limits.
        self.assertEqual(self.finale_searches, [])

    def test_the_newest_remembered_answer_is_the_visits_set(self):
        held = angband_finale.memory(self.policy)
        self.assertEqual((held.owned_source, held.owned_searched), ("newest", True))
        names = [owned.item.name for _slot, owned in held.owned_best.loadout.slots]
        self.assertTrue(any(name.startswith(CROWN) for name in names), names)
        owned = {piece.id: piece for piece in self.catalog}
        for _slot, piece in held.owned_best.loadout.slots:
            self.assertIn(piece.id, owned)
        report = held.report["equipment_owned"]
        self.assertEqual((report["missing"], report["ready"], report["source"]), ([], True, "newest"))

    def answer(self, catalog):
        """(source, set) of the visit's question on ``catalog``, its own key not remembered."""
        from hengbot import finale_owned_answer
        parts = next(entry.parts for entry in reversed(loadout_memory.read_entries(self.path))
                     if entry.mode == finale_owned_answer.MODE)
        search_memory = SimpleNamespace(path=self.path, key="another key", parts=parts)
        held = angband_finale.memory(self.policy)
        with mock.patch.object(held, "owned_best", held.owned_best), \
                mock.patch.object(held, "owned_source", None), \
                mock.patch.object(held, "owned_searched", False):
            due = angband_finale.owned_report_due(self.policy, self.board, catalog)
            finale_owned_answer.keep_visit_answer(self.policy, self.board, SimpleNamespace(result=None),
                                     search_memory, catalog)
            return due, held.owned_source, held.owned_best

    def test_a_set_with_a_piece_no_longer_owned_answers_nothing(self):
        """Constructed: the crown is gone; every remembered set and the kept one wear it."""
        without = tuple(piece for piece in self.catalog if not piece.item.name.startswith(CROWN))
        self.assertLess(len(without), len(self.catalog))
        self.assertEqual(self.answer(without), (True, "none", None))
        # The whole catalogue again: the set is back.
        _due, source, best = self.answer(self.catalog)
        self.assertEqual(source, "newest")
        self.assertIsNotNone(best)

    def test_equal_rings_are_counted(self):
        """Constructed: the set wears two equal rings and three are owned; two are enough for it
        wherever they lie, one is not."""
        rings = [piece for piece in self.catalog if piece.item.name.startswith(RING)]
        contents = {finale_prep._signature(piece.id).split(":")[0] for piece in rings}
        self.assertEqual((len(rings), len(contents)), (3, 1), [piece.id for piece in rings])
        two = tuple(piece for piece in self.catalog if piece is not rings[0])
        _due, source, best = self.answer(two)
        self.assertEqual(source, "newest")
        worn = [piece.id for _slot, piece in best.loadout.slots if piece.item.name.startswith(RING)]
        self.assertEqual(sorted(worn), sorted(piece.id for piece in rings[1:]))
        one = tuple(piece for piece in self.catalog if piece not in rings[:2])
        self.assertEqual(self.answer(one), (True, "none", None))

    def test_the_kept_set_answers_without_a_remembered_one(self):
        """Constructed: nothing remembered; the last visit's set, all owned, stays."""
        kept = angband_finale.memory(self.policy).owned_best
        with mock.patch("hengbot.finale_owned_answer.read_entries", return_value=[]):
            _due, source, best = self.answer(self.catalog)
        self.assertEqual(source, "kept")
        self.assertIs(best, kept)


if __name__ == "__main__":
    unittest.main()
