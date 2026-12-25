"""The finale's Black Market circuit and the staff sequence's way home read one answer, so they
cannot pay the inn against each other (n1-e life-026, 2026-12-25 04:11:03-04:22:33, 253,000 gold).

Recorded (tests/extract_n1e_026_bm_tour_pingpong_1225_fixture.py): the town-arrival checkpoint of
n1-e life-026 (Magic-Eater Lv50, Angband recall depth 95F, no Wand of Rockets absorbed), replayed
through the public ``choose_key`` as the soak CLI ran.  The Potions of Healing reached 30 of 30 in
Telmora (row 144) and every other finale supply was owned; the Restore Mana's carry is unknown
without a Rocket (restore_mana_target ``plan``), so its row stays unready with 133 owned.  Row 144
is the staff sequence's first way home (``me-staff:return-outpost``); row 150 is the circuit's leg
back out to Morivant ('3mc', 500 gold), where the sequence paid the way home again.

Without the fix row 150 answers the recorded leg.  With it row 150 is the character dump the departure
takes just before it commits to the dive, and the same board after it pays no leg either.  Not
replayed: the boards after that (the recording went to Morivant).

DECLARED CONSTRUCTED: ``test_the_refused_recall_keeps_the_circuit_and_its_hold`` reads Angband's
recall as refused for its depth (``finale_hold.applies``) on the recorded row 150 board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_finale, bm_tour, finale_bm_tour, finale_hold
from hengbot.model import DUNGEON_ANGBAND
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-026-bm-tour-pingpong-1225"
RETURN_ROW = 144
LEG_ROW = 150


class N1e026BlackMarketTourPingpongTest(unittest.TestCase):
    def replay(self):
        """(policy, the board of the leg row) after the rows before it, each posting its recorded
        key."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        self.assertEqual(journal[RETURN_ROW]["reason"], "me-staff:return-outpost")
        self.assertEqual((journal[LEG_ROW]["key"], journal[LEG_ROW]["reason"]),
                         ("3mc", "town:cross-town-bm-tour:travel-2"))
        for row, supply in steps[:LEG_ROW]:
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(supply())
            if row["key"]:
                policy.confirm_key_posted(row["key"])
        return policy, steps[LEG_ROW][1]()

    def test_the_finale_leg_out_is_not_paid_and_the_departure_goes_on(self):
        policy, board = self.replay()
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        self.assertEqual(finale_hold.short_rows(policy), ["restore_mana"])
        self.assertIsNone(angband_finale.restore_mana_carry(policy, board))
        self.assertEqual(finale_bm_tour.shortage(policy, board), 0)
        self.assertEqual(board.dungeon_recall_depths[DUNGEON_ANGBAND], 95)
        # The departure and the way home agree: no market owes anything.
        self.assertFalse(finale_hold.black_market_due(policy, board))
        self.assertFalse(finale_bm_tour.holds_town(policy, board))
        # The dump the departure takes just before it commits to the dive (policy_town).
        self.assertEqual(policy.last_reason, "town:character-dump", key)
        policy.confirm_key_posted(key)
        # The dump takes no game time: the same board again.
        with contextlib.redirect_stdout(io.StringIO()):
            policy.choose_key(board)
        self.assertFalse(policy.last_reason.startswith(bm_tour.TRAVEL_REASON),
                         policy.last_reason)

    def test_the_refused_recall_keeps_the_circuit_and_its_hold(self):
        # DECLARED CONSTRUCTED (module docstring): no 95F departure exists there.
        policy, board = self.replay()
        with contextlib.redirect_stdout(io.StringIO()):
            policy.choose_key(board)
        with mock.patch.object(finale_hold, "applies", return_value=True):
            self.assertTrue(finale_hold.black_market_due(policy, board))
            self.assertTrue(finale_bm_tour.holds_town(policy, board))


if __name__ == "__main__":
    unittest.main()
