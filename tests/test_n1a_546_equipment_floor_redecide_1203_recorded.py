"""n1-a life-546: a destination band the held target already covered decided the visit again.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-03 08:21:57 (build bot-ad3f12ba4) under
town:blocked:stage-deadline:home.  After the wand recharge (journal row 216) the *Destruction*
means were gained and the visit decided its equipment target again (``destruction-means-gained``,
row 220): band 91, decided with the held alternate dungeon's landing (Castle 49F, band 49) as the
search's destination floor.  That target made Angband's landing qualify, the town's hold dropped
the alternate on the next town board (angband_hold.settle, row 222) and the destination band
became 90.  The floor change decided the visit again (``destination-band-floor``) from the seed
the first transaction had half applied (the amulet worn), and the new target swapped a ring as
well: a second transaction whose Home scans spent the home stage's last two decisions.

A band 90 floor cannot change a search that chose band 91 within the half-melee limit
(equipment_target ``floor_covered``): the depth-band descent would choose the same set.  The
visit keeps its target.

Fixture ``n1a-546-home-ident-weight-1203`` (tests/extract_n1a_546_home_ident_weight_1203_fixture.py),
rows 0-240 replayed through the public ``choose_key``; the character dump of row 129 is not in
the capture, so its calibration (``calibration-after-dump.json``) is adopted there.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import destination_band_floor, equipment_target, policy_equipment
from hengbot.equipment_optimizer import equipment_move_identity
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-ident-weight-1203"
N1C_228 = Path(__file__).with_name("fixtures") / "n1c-228-speed-ring-1203"
DUMP_ROW = 129
# The redecision on the gained *Destruction* means, the hold's drop, the last row replayed.
MEANS_ROW = 220
DROP_ROW = 222
LAST_ROW = 240


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def worn(result):
    return sorted((slot, str(equipment_move_identity(owned.item)))
                  for slot, owned in result.best.loadout.slots)


class Spy:
    """Records the town search's calls (``prepare_warrior_optimization``)."""

    def __init__(self, test):
        self.real = policy_equipment.prepare_warrior_optimization
        self.calls = []
        policy_equipment.prepare_warrior_optimization = self
        test.addCleanup(setattr, policy_equipment, "prepare_warrior_optimization", self.real)

    def __call__(self, snapshot, items, knowledge, **inputs):
        result = self.real(snapshot, items, knowledge, **inputs)
        self.calls.append((snapshot, items, knowledge, inputs, result))
        return result


class FloorRedecide546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.targets = {}
        cls.floors = {}
        cls.search = None
        real = policy_equipment.prepare_warrior_optimization
        calls = []

        def spy(snapshot, items, knowledge, **inputs):
            result = real(snapshot, items, knowledge, **inputs)
            calls.append((snapshot, items, knowledge, inputs, result))
            return result

        policy_equipment.prepare_warrior_optimization = spy
        try:
            with TemporaryDirectory() as scratch:
                driver = cli_driver(Path(scratch))
                policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
                cls.recorded = [recorded for recorded, _supply in steps]
                for index, (recorded, supply) in enumerate(steps[:LAST_ROW + 1]):
                    board = supply()
                    if index == DUMP_ROW:
                        adopt_calibration(policy, FIXTURE / "calibration-after-dump.json",
                                          Path(scratch))
                        policy._calibration_rejection = None
                        policy._calibration_unavailable_reason = None
                    calls.clear()
                    with contextlib.redirect_stdout(io.StringIO()):
                        driver(policy, board, policy.choose_key(board))
                    if index == MEANS_ROW and calls:
                        cls.search = calls[0]
                    if index >= MEANS_ROW:
                        cls.targets[index] = equipment_target.visit_target(
                            policy, policy._town_visit_epoch)
                        cls.floors[index] = destination_band_floor.floor(policy, board)
                    post(policy, recorded["key"])
        finally:
            policy_equipment.prepare_warrior_optimization = real

    def test_the_gained_means_decide_band_91_on_the_alternate_landing(self):
        self.assertIsNotNone(self.search)
        held = self.targets[MEANS_ROW]
        self.assertEqual(held.result.chosen_depth, 91)
        self.assertFalse(held.result.chosen_decision.destination_floor)
        self.assertEqual(held.context[1], 49)
        self.assertEqual(self.floors[DROP_ROW - 1], 49)
        self.assertEqual(self.floors[DROP_ROW], 90)

    def test_the_landing_band_90_keeps_the_visit_target(self):
        held = self.targets[MEANS_ROW]
        for index in range(MEANS_ROW, LAST_ROW + 1):
            self.assertTrue(self.targets[index] is held, index)

    def test_the_search_with_the_new_floor_chooses_the_same_set(self):
        # The property ``floor_covered`` rests on, on the recorded search of row 220.
        snapshot, items, knowledge, inputs, first = self.search
        again = policy_equipment.prepare_warrior_optimization(
            snapshot, items, knowledge, **{**inputs, "loadout_report_path": None,
                                           "destination_floor": 90})
        self.assertTrue(equipment_target.floor_covered(first.result, 90, inputs.get("gate_floor")))
        self.assertEqual(again.result.chosen_depth, first.result.chosen_depth)
        self.assertEqual(worn(again.result), worn(first.result))


class FloorCovered228Test(unittest.TestCase):
    """The same property on n1-c life-228's recorded arrival search (band 90, 170 items)."""

    def test_every_covered_floor_chooses_the_same_set(self):
        spy = Spy(self)
        with TemporaryDirectory() as scratch:
            policy, _recorded, steps = load(N1C_228, Path(scratch))
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(steps[0][1]())
        snapshot, items, knowledge, inputs, first = spy.calls[0]
        chosen = first.result.chosen_depth
        self.assertEqual(chosen, 90)
        for floor in (None, 30, chosen):
            self.assertTrue(equipment_target.floor_covered(first.result, floor, None), floor)
            again = spy.real(snapshot, items, knowledge,
                             **{**inputs, "loadout_report_path": None,
                                "destination_floor": floor, "gate_floor": None})
            self.assertEqual(again.result.chosen_depth, chosen, floor)
            self.assertEqual(worn(again.result), worn(first.result), floor)
        self.assertFalse(equipment_target.floor_covered(first.result, 91, None))


if __name__ == "__main__":
    unittest.main()
