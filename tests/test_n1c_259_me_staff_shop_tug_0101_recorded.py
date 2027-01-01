"""The ware the Home tidy carries reaches its store before the staff sequence goes home, hostile in view
or not (n1-c life-259, 2027-01-01 18:55:13-18:57:34, quest:blocked:me-staff).

Recorded (tests/extract_n1c_259_me_staff_shop_tug_0101_fixture.py), replayed through the public
``choose_key`` as the soak CLI ran: the Zombie Magic-Eater Lv50 in Morivant, the staff sequence done
(phase "return"), the cap tidy walking 耐久力の指輪 (+4) from Home to the Magic shop.  A sleeping
ガラガラヘビ the hunt has no way to is seen from some cells of the walk only.  The tidy's rung asked for a
board without hostiles, so it had the boards without the snake and the sequence's way to the inn the
boards with it; each undid the other's steps.

DECLARED CONSTRUCTED: the boards after the first changed answer are that board with the
player moved by the answered steps; the snake stays in view on all of them, and a cell the board does
not show is ground (the walk follows the town's own map, hengbot.town_maps).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_cap
from hengbot.home_full_relief import relief_of
from hengbot.model import STORE_MAGIC
from hengbot.policy_constants import DIRECTION_KEYS
from hengbot.policy_types import StoreVisitPhase
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-259-me-staff-shop-tug-0101"
AWAY, SHOP = "me-staff:return-outpost", "shop:approach"
TUG_ROW = 183  # the first step of the recorded alternation
STEPS = {key: step for step, key in DIRECTION_KEYS.items()}


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


class MeStaffShopTugTest(unittest.TestCase):
    def replay(self, until):
        """(policy, journal, the board of row ``until``), the rows before it decided and posted."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        policy, journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        # The first decision dumped the character: the second one read the new calibration.
        after = root / "calibration-after.json"
        after.write_bytes(lzma.decompress((FIXTURE / "calibration-after.json.xz").read_bytes()))
        for index, (row, supply) in enumerate(steps[:until]):
            board = supply()
            if index == 1:
                adopt_calibration(policy, after, root)
            key = quiet(policy.choose_key, board)
            if (key, policy.last_reason) != (row["key"], row["reason"]):
                # Only the sequence's own steps taken from the tidy's walk are answered otherwise.
                self.assertEqual(row["reason"], AWAY, (index, key, policy.last_reason))
            if row["key"]:
                policy.confirm_key_posted(row["key"])
        return policy, journal, steps[until][1]()

    def test_the_recorded_rows_alternate(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        _policy, journal, _steps = load(FIXTURE, Path(directory.name))
        reasons = [row["reason"] for row in journal[TUG_ROW:]]
        self.assertEqual(reasons[0], AWAY)
        turns = sum(pair in {(AWAY, SHOP), (SHOP, AWAY)} for pair in zip(reasons, reasons[1:]))
        self.assertGreaterEqual(turns, 8, reasons)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the player moved by the answered steps (the module docstring)
    def test_the_ware_reaches_the_shop_past_the_snake(self):
        policy, _journal, board = self.replay(TUG_ROW)
        hostiles = policy._physical_hostiles(board)
        self.assertTrue(hostiles and all(monster.asleep for monster in hostiles))
        relief = relief_of(policy)
        self.assertTrue(relief.cap and relief.withdrawn)
        self.assertEqual(relief.sale[1], STORE_MAGIC)
        self.assertTrue(home_cap.ware_goes_on(policy, board))
        ground = board.grids[board.player.position]
        seen = [board.player.position]
        while True:
            key = quiet(policy.choose_key, board)
            self.assertEqual(policy.last_reason, SHOP, seen)
            policy.confirm_key_posted(key)
            visit = policy._store_visit
            self.assertEqual(visit.store_type, STORE_MAGIC)
            if visit.phase == StoreVisitPhase.ENTERING:
                break  # the entry of the Magic shop is posted
            dy, dx = STEPS[key[0]]
            at = board.player.position
            cell = type(at)(at.y + dy, at.x + dx)
            self.assertNotIn(cell, seen)
            seen.append(cell)
            board = replace(
                board, turn=board.turn + 10, player=replace(board.player, position=cell),
                grids={**board.grids, cell: board.grids.get(cell) or replace(ground, position=cell)})


if __name__ == "__main__":
    unittest.main()
