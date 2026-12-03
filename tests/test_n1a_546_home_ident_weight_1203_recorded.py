"""n1-a life-546: an identification take the Home weight deposit put back at once, seven times.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-03 08:21:57 (build bot-ad3f12ba4, turn 12076536)
under town:blocked:stage-deadline:home.  The pack weighed 171.1 of the 175.0 lb the Home weight
deposit sheds above.  The Home catalogue binder (policy_home
``_bind_catalogued_home_identification_withdrawal``, its loop over shelved devices) filed the
identification take of a 5.0 lb device with no weight question; the take's own admission
(``home_take_fits``) asks only whether the load still departs (overweight_departure, the relief may
sell later).  The device came out (``home-errand:atomic-withdraw:identification-catalog``), the pack
weighed 176.1, and ``home:weight-overload-deposit`` put it back on the same Home pass; nothing
remembered the return (home_round_trip leaves the identification errands out), so the binder filed
it again: seven cycles, 18 of the home stage's 22 decisions spent without a new work state.  The
later equipment transaction's Home scans spent the rest.

The fix (home_identification ``admitted`` / ``file_take`` / ``note_deposits``): every
identification take asks whether one more of the item keeps the pack under the weight deposit's
line, and a take the Home got back unidentified is not filed again in the visit until the pack is
lighter than after that deposit.

Fixture ``n1a-546-home-ident-weight-1203`` (tests/extract_n1a_546_home_ident_weight_1203_fixture.py):
the visit's town-arrival checkpoint and all 249 journal rows, replayed through the public
``choose_key`` with the live CLI's rewrites, each step posting the recorded key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_identification
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-ident-weight-1203"
# The first take and its put-back (journal rows), and the last of the seven takes.
FIRST_TAKE = 57
LAST_TAKE = 98
TAKE = "home-errand:atomic-withdraw:identification-catalog"
PUT_BACK = "home:weight-overload-deposit"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class HomeIdentWeight546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:LAST_TAKE + 1]):
                board = supply()
                if index == FIRST_TAKE:
                    cls.board = board
                    cls.limit = policy._weight_deposit_limit(board)
                    cls.weight = policy._inventory_weight(board)
                    cls.device = next(
                        item for item in policy._home_knowledge_items
                        if policy._item_signature(item) == policy._home_errand.request.signature
                    ) if policy._home_errand.request is not None else None
                    cls.admitted = (None if cls.device is None
                                    else home_identification.admitted(policy, board, cls.device))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                cls.rows.append((index, key, policy.last_reason))
                post(policy, recorded["key"])

    def test_the_recording_is_the_loop(self):
        reasons = [row["reason"] for row in self.recorded[:LAST_TAKE + 1]]
        self.assertEqual(reasons.count(TAKE), 7)
        self.assertEqual(reasons[FIRST_TAKE], TAKE)
        self.assertEqual(reasons[FIRST_TAKE + 2], PUT_BACK)
        self.assertEqual(self.recorded[-1]["reason"], "town:blocked:stage-deadline:home")

    def test_the_take_would_cross_the_deposit_line(self):
        # 171.1 lb carried, the deposit sheds above 175.0: one more 5.0 lb device crosses it.
        self.assertEqual((self.weight, self.limit), (1711, 1750))
        self.assertIsNone(self.device)  # the fixed binder filed no take for it

    def test_no_identification_take_is_composed(self):
        self.assertFalse([row for row in self.rows if row[2] == TAKE], self.rows[50:60])

    def test_a_put_back_take_is_remembered_until_the_pack_is_lighter(self):
        # Constructed on the recorded board: a take filed and put back unidentified.
        with TemporaryDirectory() as scratch:
            policy, _journal, steps = load(FIXTURE, Path(scratch))
            board = steps[0][1]()
            shelf = policy._home_knowledge_items[0]
            signature = policy._item_signature(shelf)
            home_identification._visit_record(policy, home_identification.TAKES)[signature] = True
            home_identification._visit_record(policy, home_identification.PUT_BACK)[signature] = (
                policy._inventory_weight(board))
            self.assertTrue(home_identification.put_back(policy, board, shelf))
            self.assertFalse(home_identification.admitted(policy, board, shelf))
            home_identification._visit_record(policy, home_identification.PUT_BACK)[signature] = (
                policy._inventory_weight(board) + 1)
            self.assertFalse(home_identification.put_back(policy, board, shelf))


if __name__ == "__main__":
    unittest.main()
