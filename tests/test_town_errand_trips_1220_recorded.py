"""A town errand's trip owns the town it travelled to until its errand is done (2026-12-20).

n1-a life-550 (Amberite Chaos Warrior Lv49, 20:13-20:14): the wands' Tower trip
(wand_tower_recharge) took the inn to Morivant (rows 26-27).  There the Zul trip's look at the
Black Market (rows 28-29) and then the fixed quest's prepare-return (rows 30-31, its plain way
back to the Outpost) answered before the trip's own key, so the wands were never recharged;
8a237eff54 stopped the repeat, not the waste.

Supervisor 2026-12-20 (town-errand-trips-1220):
- the town errands' trips (wand_tower_recharge, armor_smith) away from their origin join the one
  answer "a cross-town trip holds this town" (policy_town ``_cross_town_trip_holds_town``), so the
  fixed quest's return and the other owners whose way back answers "not in the base town" wait;
- the Black Market staff fund's hold (bm_destruction_fund ``holds_town_for_staff``) comes first
  only when it can pay now (``pays_now``); while it cannot, a trip away from home goes on;
- a trip that came back without the recharge is not started again until its items or the gold
  changed (wand_tower_recharge ``ABANDONED``).

Recorded (tests/extract_n1a_550_wand_trip_away_1220_fixture.py, ``n1a-550-wand-trip-away-1220``):
the visit's town-arrival checkpoint and its first 42 journal rows, replayed as the soak CLI ran
through the public ``choose_key`` (each row posts the recorded key; the boards after a changed
decision are the live ones, so only the changed decision itself is read).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import bm_destruction_fund, wand_tower_recharge
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-wand-trip-away-1220"
RETURN_ROW = 30          # recorded: fixedquest:prepare-return at Morivant
FIRST_TRIP = 26          # recorded: the trip's first inn key at the Outpost
MORIVANT = 2


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay_to(row, *, patches=()):
    """(policy, board, recorded row) at ``row``, every earlier row decided and its recorded key
    posted; ``row`` itself is left to the caller."""
    scratch = TemporaryDirectory()
    driver = cli_driver(Path(scratch.name))
    policy, _journal, steps = load(FIXTURE, Path(scratch.name), driver=driver)
    for index, (recorded, supply) in enumerate(steps):
        board = supply()
        if index == row:
            return scratch, policy, board, recorded, driver
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
            driver(policy, board, key)
        post(policy, recorded["key"])
    raise AssertionError(row)


def decide(policy, board, driver):
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
        driver(policy, board, key)
    return key, policy.last_reason


class TownErrandTrips1220RecordedTest(unittest.TestCase):
    def at_return_row(self):
        scratch, policy, board, recorded, driver = replay_to(RETURN_ROW)
        self.addCleanup(scratch.cleanup)
        return policy, board, recorded, driver

    def test_record(self):
        policy, board, recorded, _driver = self.at_return_row()
        self.assertEqual(recorded["reason"], "fixedquest:prepare-return")
        self.assertEqual(policy._effective_town_id(board), MORIVANT)
        self.assertTrue(wand_tower_recharge.holds_town(policy, board))
        self.assertEqual([item.name for item in wand_tower_recharge.short(board, policy)],
                         ["岩石溶解の魔法棒 (46回分) {@4}"])

    def test_the_fixed_quest_return_waits_for_the_trip(self):
        policy, board, _recorded, driver = self.at_return_row()
        self.assertTrue(policy._cross_town_trip_holds_town(board))
        key, reason = decide(policy, board, driver)
        # Before: fixedquest:prepare-return.  The staff fund can pay its shelved ware here
        # (pays_now), so its hold answers first.
        self.assertTrue(bm_destruction_fund.pays_now(policy, board))
        self.assertNotEqual(reason, "fixedquest:prepare-return", (key, reason))

    def test_a_fund_that_cannot_pay_lets_the_trip_reach_the_tower(self):
        policy, board, _recorded, driver = self.at_return_row()
        # DECLARED CONSTRUCTED: the fund short of the price (pays_now False).
        with mock.patch.object(bm_destruction_fund, "pays_now", return_value=False):
            key, reason = decide(policy, board, driver)
        self.assertEqual(reason, wand_tower_recharge.APPROACH_REASON, (key, reason))

    def test_an_abandoned_trip_waits_for_a_change(self):
        scratch, policy, board, recorded, _driver = replay_to(FIRST_TRIP)
        self.addCleanup(scratch.cleanup)
        self.assertEqual(recorded["reason"], wand_tower_recharge.TRAVEL_REASON)
        stay = copy.deepcopy(getattr(policy, "_wand_recharge_stay", None))
        setattr(policy, wand_tower_recharge.ABANDONED,
                wand_tower_recharge._abandon_key(policy, board))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(wand_tower_recharge.town_key(policy, board))
        # More gold than the abandoned trip had: the trip starts again.
        policy._wand_recharge_stay = stay
        items, gold = wand_tower_recharge._abandon_key(policy, board)
        setattr(policy, wand_tower_recharge.ABANDONED, (items, gold - 1))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNotNone(wand_tower_recharge.town_key(policy, board))


if __name__ == "__main__":
    unittest.main()
