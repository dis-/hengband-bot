"""n1-a life-546: a missing depth ability's piece at Home is fetched and worn first.

n1-a life-546 (Rogue Lv50) resumed on 2026-12-02 00:55:08 (build bot-d9bb3658b) on the board of
the 23:48 stop and stopped again at 00:55:41 under town:blocked:survival:depth_abilities: the
23:47 visit had left the 反射のドラゴン・シールド {r毒} and the 尊厳の宝冠 {r毒} at Home, so the worn
kit lacked resist_pois.  The visit's equipment target wears them back from the Home (its search
band 49), but the swap needs a pack slot between each withdrawal and its wear, the pack held 19 of
23 (the departure reserve is 4) and the 240/240 Home refused the deposit-first order, so the plan
stayed pack-space-required:1 (then :2, after the fundraise's catalogue take of the pickaxe) and
never ran; the visit shopped, the fundraise's walk-in plan ran out and the town end stopped.

Fixture ``n1a-546-equip-recover-1201`` (tests/extract_n1a_546_equip_recover_1201_fixture.py): the
town-arrival checkpoint of the resume and its 26 journal steps, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver).  The fix: while the
worn kit lacks a depth ability of the departure's landing, the visit's swap plans with the pack's
reserve open down to its last slot (equipment_capacity ``survival_room``), so the first work after
the Home's list is read is the walk to the Home to fetch and wear the pieces.  The replay stops
being the recording at step 6: the recorded boards after it follow the old key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import equipment_target
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-recover-1201"
RECOVER_STEP, STOP_STEP = 6, 25
STOP = "town:blocked:survival:depth_abilities"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class EquipRecover546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:RECOVER_STEP + 1]):
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                preparation = equipment_target.loadout_target(policy)
                cls.rows.append((index, recorded, board, key, policy.last_reason, preparation,
                                 policy._equipment_transaction_session))
                post(policy, recorded["key"])
            cls.policy = policy

    def test_the_resume_replays_as_recorded_to_the_home_list(self):
        for index, recorded, _board, key, reason, _prep, _session in self.rows[:RECOVER_STEP]:
            with self.subTest(step=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.recorded[RECOVER_STEP]["reason"], "shop:approach")
        self.assertEqual(self.recorded[STOP_STEP]["reason"], STOP)

    def test_the_worn_kit_lacks_resist_poison(self):
        board = self.rows[RECOVER_STEP][2]
        self.assertNotIn("sub_hand", {item.slot for item in board.equipment})
        self.assertTrue(self.policy._equipment_survival_room(board))

    def test_the_first_work_is_the_walk_home_to_wear_the_pieces(self):
        _index, _recorded, _board, key, reason, preparation, session = self.rows[RECOVER_STEP]
        self.assertEqual(reason, "equipment-transaction:travel-home")
        self.assertIsNotNone(session)
        self.assertEqual(tuple(preparation.blockers), ())
        kinds = [action.kind for action in preparation.transaction.actions]
        self.assertIn("withdraw", kinds)
        self.assertIn("equip", kinds)


if __name__ == "__main__":
    unittest.main()
