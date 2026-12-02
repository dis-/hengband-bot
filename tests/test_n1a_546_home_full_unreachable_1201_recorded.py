"""n1-a life-546: the full-Home relief with no route this visit closes and carries its deposit.

n1-a life-546 (Rogue Lv50, HP 1104/1104, 99516 gold, 19 of 23 pack slots, *Destruction* staffs
carried) stopped at town:blocked:home-full-surplus-store-unreachable on 2026-12-01 11:22:56
(build bot-925e8bdcf, turn 10416302, town 2).  After the cross-town Black Market tour (rows 55-82)
it bought 5 Potions of Speed in the Black Market (row 86) and walked to the Home (store 7) to
deposit them.  The Home held 240 of 240 entries, so the full-Home relief began on the Home page
(row 89): it chose the Home's 影のクローク [6,+11] to sell at the Armoury (store 1), filed its
take and left the page for the entrance's atomic entry-take-exit (``home:full-queue-surplus-
withdraw``).  A town monster drew the bot off the entrance (rows 90-94); the travel back (row 95)
entered the Home at the same gold, pack and listing, so the Home was settled for the visit
(policy_shop ``_note_home_entry``), the relief left again (row 96), and on the entrance (row 97)
its walk to the Home had no route: the relief named town:blocked:home-full-surplus-store-
unreachable (policy_home ``_home_full_relief_route_key``), stepped off, and halted (row 100).

Fixture ``n1a-546-home-full-unreachable-1201`` (tests/extract_n1a_546_home_full_unreachable_
1201_fixture.py): the town-arrival checkpoint of 11:22:00 and all 101 decisions of the visit,
replayed through the public ``choose_key`` with the live CLI's rewrites
(replay_town_arrival.cli_driver), each row posting the recorded key.  The fix: on row 97 the
relief closes through its one close (``_home_full_relief_close_key`` ->
``_defer_home_full_deposit``): the potions stay carried for a later visit, the cloak's take is
dropped, and the visit goes on (the Black Market tour's next town) instead of stopping.  The
replay stops at row 97: the recorded boards after it follow the old key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import STORE_ARMOURY, STORE_HOME
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.home_headroom_1201 import before_head_room
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-home-full-unreachable-1201"
RELIEF_ROW, SECOND_ENTRY_ROW, ENTRANCE_ROW, STOP_ROW = 89, 96, 97, 100
HOME_ENTRANCE = (41, 131)
CLOAK = "影のクローク [6,+11]"
SPEED = "スピードの薬 {75%引き}"
STOP = "town:blocked:home-full-surplus-store-unreachable"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(driver, policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        return driver(policy, board, policy.choose_key(board))


class HomeFullUnreachable546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        # DECLARED CONSTRUCTED: replayed under the Home rules it was recorded with (the 2026-12-01
        # head-room fix changes this full-Home visit, tests/support/home_headroom_1201.py).
        with TemporaryDirectory() as scratch, before_head_room():
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            cls.recorded = [recorded for recorded, _supply in steps]
            for index, (recorded, supply) in enumerate(steps[:ENTRANCE_ROW + 1]):
                board = supply()
                key = decide(driver, policy, board)
                relief = policy._home_full_relief
                cls.rows.append((index, recorded, board, key, policy.last_reason,
                                 None if relief is None else relief.sale))
                if index < ENTRANCE_ROW:
                    post(policy, recorded["key"])
            cls.policy = policy

    def test_the_visit_replays_as_recorded_to_the_second_home_leave(self):
        for index, recorded, _board, key, reason, _sale in self.rows[:SECOND_ENTRY_ROW + 1]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))

    def test_the_recorded_visit_stopped_on_the_relief_route(self):
        self.assertEqual(self.recorded[ENTRANCE_ROW]["reason"],
                         "town:entrance-step-off:" + STOP)
        self.assertEqual((self.recorded[STOP_ROW]["key"], self.recorded[STOP_ROW]["reason"]),
                         (None, STOP))

    def test_the_relief_chose_the_cloak_for_the_armoury_not_a_staff(self):
        _index, _recorded, board, _key, reason, sale = self.rows[RELIEF_ROW]
        self.assertEqual(board.store.store_type, STORE_HOME)
        self.assertEqual(reason, "home:full-queue-surplus-withdraw")
        signature, store_type, _before = sale
        self.assertEqual((signature[0], store_type), (CLOAK, STORE_ARMOURY))
        # The *Destruction* staffs stay in the pack (destruction_staff_guard / never_dispose).
        self.assertTrue(any("*破壊*の杖" in item.name for item in board.inventory))

    def test_the_entrance_board_closes_the_relief_and_goes_on(self):
        _index, _recorded, board, key, reason, sale = self.rows[ENTRANCE_ROW]
        self.assertIsNone(board.store)
        self.assertEqual((board.player.position.y, board.player.position.x), HOME_ENTRANCE)
        self.assertTrue(key, (key, reason))
        self.assertFalse(reason.startswith("town:blocked"), reason)
        self.assertNotIn("town:blocked", reason)
        self.assertIsNone(sale)
        self.assertIsNone(self.policy._town_blocked_reason)
        self.assertIsNone(self.policy._home_full_relief)

    def test_the_deposit_is_carried_and_the_take_dropped(self):
        retry = self.policy._home_full_retry_deposits
        self.assertEqual([entry[0][0] for entry in retry], [SPEED])
        self.assertIsNone(self.policy._home_pending_item)
        self.assertFalse(self.policy._home_errand.active)

# DECLARED HELD (2026-12-02): this visit was recorded under the optional Black Market buy-out
# (owner 2026-11-05); since optional_stock (supervisor 2026-12-02) an optional potion past the
# carry target and one more at Home is not bought, and the recorded buys leave the replay.  The
# module replays the visit under the recorded rule; test_n1a_546_bm_tour_1202_recorded holds the
# new one.
_OPTIONAL_RULE_HELD = []


def setUpModule():
    from unittest import mock as _mock
    from hengbot import optional_stock as _optional_stock
    for name in ("purchase_allowance", "carry_shortage"):
        patcher = _mock.patch.object(_optional_stock, name, lambda *_args: None)
        patcher.start()
        _OPTIONAL_RULE_HELD.append(patcher)


def tearDownModule():
    while _OPTIONAL_RULE_HELD:
        _OPTIONAL_RULE_HELD.pop().stop()


if __name__ == "__main__":
    unittest.main()
