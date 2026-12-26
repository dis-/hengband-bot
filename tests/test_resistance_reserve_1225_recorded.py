"""The finale's Potions of Resistance are not drunk by exploration once the finale is near.

Coordinator 2026-12-25 (n1a-550-spell-finale-prep-1225, decision): once the finale is near
(spell_finale ``reserve_due``: Mana Storm learned, the fourth book owned, the 95F recall depth) the
kinds bought for it are not drunk by ordinary exploration below the carry, Resistance included, by
the reserve healing_reserve already applies to the Healing family; the death-preventing use stays.

n1-a life-550 (Amberite Chaos Warrior Lv50) drank 19 Potions of Resistance in 4.6 hours at 80F+ on
2026-12-25 (467 bought in 89 hours, 4 of the finale's 20 owned):

  21370041  95F  HP 1132/1132  supply-fight:quaff-resistance
  21378825  95F  HP  953/1132  supply-fight:quaff-resistance
  21383992  93F  HP 1132/1132  resist-potion:quaff
  21385042  95F  HP 1132/1132  staff-guard:oppose

Recorded: tests/fixtures/n1a-550-resistance-reserve-1225
(tests/extract_n1a_550_resistance_reserve_1225_fixture.py): the last boards on the floor up to each
quaff, unmodified, with the life's own spell lists and Home counts.

DECLARED CONSTRUCTED: each quaff is replayed from a fresh production policy primed with the first
board of its window, the spell lists and Home counts of the next town arrival; the revert is
healing_reserve without Resistance among its kinds (the rule before this change).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import angband_finale, healing_reserve, realm_spells, spell_finale
from hengbot.model import SV_POTION_RESISTANCE, TVAL_POTION, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-resistance-reserve-1225"
RESISTANCE = (TVAL_POTION, SV_POTION_RESISTANCE)
QUAFFS = ("supply-fight:quaff-resistance", "resist-potion:quaff", "staff-guard:oppose")


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


class ResistanceReserve1225RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.windows = _xz("windows.json.xz")
        cls.live = {turn: (reason, key) for turn, reason, key in _xz("live.json.xz")}
        cls.lists = {book: {**listing, "rows": {int(spell): row for spell, row in listing["rows"]}}
                     for book, listing in _xz("spell-lists.json.xz")}
        cls.counts = {(tval, sval): count for tval, sval, count in _xz("home-counts.json.xz")}

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the driver's receipt fields (owner, sequence) are written; the board is as recorded
    def replay(self, window, *, revert=False, instant=None):
        """(policy, board, key) of the window's quaff board."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with contextlib.ExitStack() as stack:
            if revert:
                stack.enter_context(mock.patch.object(
                    healing_reserve, "RESERVE_KINDS", healing_reserve.HEALING_KINDS))
            if instant is not None:
                stack.enter_context(mock.patch(
                    "hengbot.threat_tiers.instant_death", return_value=SimpleNamespace(holds=instant)))
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(window[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            setattr(policy, realm_spells.POLICY_LISTS, copy.deepcopy(self.lists))
            angband_finale.memory(policy).home_counts = dict(self.counts)
            previous = None
            for count, raw in enumerate(window):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                if raw is not None and count == len(window) - 1:
                    return policy, board, key
                live_reason, live_key = self.live.get(raw["turn"], (None, None))
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        raise AssertionError("empty window")

    def test_the_finale_is_near_and_the_potions_short_on_every_board(self):
        for window in self.windows:
            with self.subTest(turn=window[-1]["turn"]):
                policy, board, _key = self.replay(window)
                self.assertTrue(spell_finale.reserve_due(policy, board))
                self.assertLess(healing_reserve.owned(policy, board, RESISTANCE),
                                healing_reserve.gate(policy, board, RESISTANCE))

    def test_the_exploration_does_not_drink_the_finales_resistance(self):
        drunk = 0
        for window in self.windows:
            turn = window[-1]["turn"]
            self.assertIn(self.live[turn][0], QUAFFS)
            with self.subTest(turn=turn):
                policy, _board, _key = self.replay(window)
                self.assertNotIn(policy.last_reason, QUAFFS)
                reverted, _board, key = self.replay(window, revert=True)
                drunk += (reverted.last_reason, key) == self.live[turn]
        self.assertGreaterEqual(drunk, 3)

    def test_an_instant_death_board_still_drinks(self):
        """CONSTRUCTED: the instant death (healing_reserve's one exemption) forced on the boards."""
        for window in self.windows:
            policy, board, _key = self.replay(window)
            potion = next(item for item in board.inventory
                          if (item.tval, item.sval) == RESISTANCE)
            for holds in (False, True):
                with self.subTest(turn=board.turn, holds=holds), mock.patch(
                        "hengbot.threat_tiers.instant_death",
                        return_value=SimpleNamespace(holds=holds)), mock.patch(
                        "hengbot.ongoing_damage.lethal", return_value=False):
                    self.assertEqual(healing_reserve.withheld(policy, board, potion), not holds)


if __name__ == "__main__":
    unittest.main()
