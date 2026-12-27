"""Surplus *Healing* stands for the missing Healing of the finale's carry (n1-a life-550).

Coordinator 2026-12-27: the character owned 27 of the 30 Potions of Healing and 54 of the 15
*Healing*, every other row of its Mana Storm finale met, and between 02:25 and 03:35 it dived 33
times to Angband 95F with the preparation idle.  Each *Healing* above its own count stands for one
missing Healing (angband_finale ``healing_cover``): the owned row, the load, the kept stock, the
purchases' shortfall and the ordinary heals' reserve; never the reverse.

Recorded: tests/fixtures/n1a-550-finale-healing-surplus-1227
(tests/extract_n1a_550_finale_healing_surplus_1227_fixture.py), the arrival of 03:34:02 that ended
in the recall to 95F.  Its rows replay up to the first decision that differs; the visit then goes on
simulated (tests/support/town_visit_sim.py) with the Home the visit's own census (row 10) lists.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (
    angband_finale, angband_finale_battle, finale_bm_tour, finale_prep, finale_style,
    healing_reserve, life_records, spell_finale,
)
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-finale-healing-surplus-1227"
START = 3       # the first decision that differs: the preparation has begun
LIMIT = 25
HEALING, STAR = angband_finale.HEALING, angband_finale.STAR_HEALING


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


class HealingSurplus1227Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        cls.policy, cls.journal, steps = load(FIXTURE, scratch, driver=driver)
        policy = cls.policy
        cls.differ = []
        for row, supply in steps[:START]:
            board = supply()
            key = driver(policy, board, quiet(policy.choose_key, board))
            if (key, policy.last_reason) != (row["key"], row["reason"]):
                cls.differ.append((row["key"], row["reason"], key, policy.last_reason))
            post(policy, row["key"])
        cls.arrival = steps[0][1]()
        cls.report = angband_finale.memory(policy).report
        cls.unmet = life_records.finale_unmet(policy)
        census = [entry for row in cls.journal for entry in map(json.loads, row["inputs"])
                  if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        visit = cls.visit = TownVisit(
            policy, json.loads(cls.journal[START]["line"]),
            pages=json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes())),
            shelf=census["knowledge"]["items"], home_answer=census, driver=driver, scratch=scratch)
        for _ in range(LIMIT):
            policy._realm_spell_refresh_pending = policy._me_power_refresh_pending = None
            quiet(visit.run, 1)
            if angband_finale.ready(spell_finale.supply_rows(policy, visit.board, owned=False)):
                break

    def owning(self, healing, star):
        """The policy's owned counts of the two potions replaced (DECLARED CONSTRUCTED)."""
        real = angband_finale.owned
        counts = {HEALING: healing, STAR: star}
        return mock.patch.object(
            angband_finale, "owned",
            lambda policy, snapshot, kind: counts.get(kind, real(policy, snapshot, kind)))

    def test_the_recorded_visit_dived_and_now_prepares(self):
        self.assertEqual(self.journal[19]["reason"], "town:repetition-depart:recall")
        self.assertEqual(self.differ, [])
        row = self.report["owned"]["healing"]
        self.assertEqual(row, {"measured": 27, "required": 30, "cover": 3, "ready": True})
        self.assertEqual(self.report["owned"]["star_healing"],
                         {"measured": 54, "required": 15, "ready": True})
        self.assertEqual([name for name in self.unmet if name.startswith("owned:")], [])
        # The pack's own row is not covered by *Healing* it does not hold.
        self.assertIn("carried:healing 10/30", self.unmet)
        self.assertEqual([step for _sequence, step, _note in finale_prep.phase(self.policy).log[:4]],
                         [finale_prep.HOME, finale_prep.CHECK, finale_prep.TIDY, finale_prep.SUPPLIES])

    def test_the_pack_is_loaded_with_the_shortfall_as_star_healing(self):
        taken = {event[1].split(" ")[0]: event[2] for event in self.visit.events
                 if event[0] == "withdraw"}
        self.assertEqual((taken["体力回復の薬"], taken["*体力回復*の薬"]), (17, 18))
        board = self.visit.board
        self.assertEqual([angband_finale.carried(board, kind) for kind in (HEALING, STAR)], [27, 18])
        rows = spell_finale.supply_rows(self.policy, board, owned=False)
        self.assertTrue(angband_finale.ready(rows), rows)
        self.assertEqual(rows["healing"], {"measured": 27, "required": 30, "cover": 3, "ready": True})
        self.assertEqual(self.visit.refusals, [])
        # The pack keeps all 18: none is a surplus the Home takes back.
        stack = next(item for item in board.inventory if (item.tval, item.sval) == STAR)
        self.assertEqual(angband_finale.retention(self.policy, board, stack), 18)

    def test_nothing_is_owed_for_a_covered_healing(self):
        policy, board = self.policy, self.arrival
        for healing, star, owed, share in ((27, 54, 0, 1.0), (27, 17, 1, 27 / 28), (27, 15, 3, 0.9),
                                           (0, 45, 0, 1.0)):
            with self.subTest(healing=healing, star=star), self.owning(healing, star):
                self.assertEqual(angband_finale.shortage(policy, board, HEALING), owed)
                self.assertEqual(angband_finale.shortage(policy, board, STAR), 0)
                self.assertAlmostEqual(angband_finale.owned_share(policy, board, HEALING), share)
                self.assertEqual(HEALING in finale_bm_tour.short_kinds(policy, board), owed > 0)
                rows = spell_finale.supply_rows(policy, board)
                self.assertEqual(rows["healing"]["measured"], healing)
                self.assertEqual(rows["healing"]["ready"], owed == 0)

    def test_healing_stands_for_no_star_healing(self):
        with self.owning(90, 14):
            rows = spell_finale.supply_rows(self.policy, self.arrival)
            self.assertEqual(rows["star_healing"], {"measured": 14, "required": 15, "ready": False})
            self.assertEqual(angband_finale.shortage(self.policy, self.arrival, STAR), 1)
            self.assertEqual(angband_finale.phase_targets(self.policy, self.arrival)[HEALING], 30)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a stack of one of the recorded *Healing*
    def test_the_covering_star_healing_are_kept(self):
        """Neither sold nor drunk by the ordinary heals: the 18th is the finale's, the 19th is not."""
        policy, board = self.policy, self.visit.board
        one = replace(next(item for item in board.inventory if (item.tval, item.sval) == STAR), count=1)
        for star, kept in ((19, False), (18, True)):
            with self.subTest(star=star), self.owning(27, star):
                self.assertEqual(spell_finale.kept_supply(policy, board, one), kept)
                self.assertEqual(healing_reserve.gate(policy, board, STAR), 18)
                self.assertEqual(healing_reserve.withheld(policy, board, one), kept)

    def test_the_device_finale_reads_the_same_answer(self):
        with mock.patch.object(finale_style, "finale_style", return_value=finale_style.DEVICE), \
                mock.patch.object(angband_finale, "restore_mana_carry", return_value=72):
            for healing, star, ready in ((27, 54, True), (27, 17, False)):
                with self.owning(healing, star):
                    rows = angband_finale.supply_rows(
                        self.policy, self.arrival,
                        lambda kind: angband_finale.owned(self.policy, self.arrival, kind))
                    self.assertEqual(rows["healing"]["ready"], ready)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the loaded pack with its Healing, then its *Healing*, drunk
    def test_the_fight_drinks_star_healing_once_the_healing_is_gone(self):
        policy, board = self.policy, self.visit.board
        def left(*gone):
            return replace(board, store=None, inventory=[
                item for item in board.inventory if (item.tval, item.sval) not in gone])
        for gone, reason in (((), angband_finale_battle.HEAL_REASON),
                             ((HEALING,), angband_finale_battle.STAR_HEAL_REASON),
                             ((HEALING, STAR), None)):
            with self.subTest(gone=gone):
                key = angband_finale_battle._heal(policy, left(*gone))
                self.assertEqual(key is not None, reason is not None)
                if reason is not None:
                    self.assertEqual(policy.last_reason, reason)


if __name__ == "__main__":
    unittest.main()
