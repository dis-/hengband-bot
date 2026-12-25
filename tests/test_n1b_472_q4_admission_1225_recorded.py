"""A character that fights with the blow is not given the destination band's kit below half of its
best melee (n1-b life-472, 2026-12-25 14:33, build bot-cef79dff4; stopped at 14:37).

Recorded (tests/extract_n1b_472_q4_admission_1225_fixture.py): the town-arrival checkpoint of the
visit, replayed through the public ``choose_key`` as the soak CLI ran.  The planned landing asks
resist_chaos (31F); the only set giving it wields the rapier and the (トランプ)カタナ at 11% of the
best melee.

Without the fix the visit's search (row 0) takes band 35 as the destination's band and row 4 starts
putting the two
swords on.  Not replayed: the boards after it (the recording wore the other kit).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import equipment_target
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-q4-admission-1225"
EQUIPMENT_ROW = 4
LANDING = 35


class N1b472Q4AdmissionTest(unittest.TestCase):
    def test_the_descent_goes_on_to_the_band_whose_set_hits(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        policy, _journal, steps = load(FIXTURE, root, driver=cli_driver(root))
        with contextlib.redirect_stdout(io.StringIO()):
            for index, (row, supply) in enumerate(steps):
                board = supply()
                key = policy.choose_key(board)
                if key:
                    policy.confirm_key_posted(key)
                if index < EQUIPMENT_ROW:
                    self.assertEqual((key, policy.last_reason), (row["key"], row["reason"]), index)
        result = equipment_target.loadout_target(policy).result
        refused = {decision.band: decision.refusal_reason for decision in result.band_decisions
                   if decision.satisfying_set_existed}
        self.assertEqual(refused, {35: "melee-ratio", 30: None})
        self.assertFalse(result.chosen_decision.destination_floor)
        hands = {slot: owned.item.name for slot, owned in result.best.loadout.slots
                 if slot in ("main_hand", "sub_hand")}
        self.assertIn("マエズロス", hands["sub_hand"])
        # The destination follows the set: 31F and deeper stay closed.
        self.assertEqual(policy._missing_required_abilities(board, LANDING, owned=True),
                         {"resist_chaos"})


if __name__ == "__main__":
    unittest.main()
