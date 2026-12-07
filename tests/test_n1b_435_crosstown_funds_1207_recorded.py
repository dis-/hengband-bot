"""n1-b life-435 2026-12-07 14:41:22 town:blocked:repetition: the cross-town trip's gold was short and
its owner held still (``5``, town:cross-town-shopping-needs-funds) on 95 decisions (recorded).

Recorded: tests/fixtures/n1b-435-crosstown-funds-1207 (the 14:40:42 town arrival, turn 160231,
Mindflayer Magic-Eater Lv8, ration food, build bot-cc63d7620, 1190 gold;
tests/extract_n1b_435_crosstown_funds_1207_fixture.py).  Q14's approved profile carries an Identify
staff (``carry_identify_staff``), none was carried, and the Magic shop's staves cost 814 and 950.
The visit sold its loot (1271 gold), bought a Word of Recall and three Cure Critical Wounds
(613 gold); row 30 found the staff unobtainable here (every staff above the gold,
``_cross_town_unobtainable_categories``) and the trip's gold short (722 + the 1000 reserve).  The
visit's poverty had already opened the fundraising set; the trip's owner opened it again, cleared
the stores' attempts and answered ``5`` (town:cross-town-shopping-needs-funds).  The set refused
itself for want of its Treasure Detection (fundraising-no-detection: Home's 5 not taken, the
visit's planned equipment swap kept the Home's catalogue binder off, home_cap
``equipment_work_open``); the owner cleared the attempts and held again on each decision, from row
37 on every one, to the stop at row 133.

1. The recording: the first hold at row 37, the Home's 5 Treasure Detection, the staves' prices.
2. Row 30: the short gold hands the decision on (no ``5``); an open set is left as it is, and a set
   the trip opens opens once a visit.
3. The visit from row 30 on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only, a read consumes its scroll and identifies nothing): no hold
   and no stop; the kit is taken from Home and bought, and the visit walks to the mining set's
   dungeon entrance (``town:travel-entrance``, fundraising mode ``mine``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-435-crosstown-funds-1207"
FUNDS_ROW = 30
HOLD_ROW = 37
HOLD = "town:cross-town-shopping-needs-funds"
HOME = 7
MAGIC = 5
DETECTION = (70, 26)
IDENTIFY_STAFF = (55, 5)
DEPART = "town:travel-entrance"
LIMIT = 80
STOPPING = ("halt", "stage-deadline", "town:blocked", "town:stop", "deadline", "repetition")


def replay(rows):
    """(policy, journal, steps, driver, scratch holder) with ``rows`` journal rows replayed."""
    holder = TemporaryDirectory()
    scratch = Path(holder.name)
    driver = cli_driver(scratch)
    policy, journal, steps = load(FIXTURE, scratch, driver=driver)
    for row, supply in steps[:rows]:
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        assert (key, policy.last_reason) == (row["key"], row["reason"]), (row, key,
                                                                         policy.last_reason)
        post(policy, row["key"])
    return policy, journal, steps, driver, holder


def pages():
    return json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))


def home_page(journal):
    return [json.loads(line)["store"] for row in journal for line in row["inputs"]
            if (json.loads(line).get("store") or {}).get("store_type") == HOME][-1]


class CrossTownFundsRecordedTest(unittest.TestCase):
    def test_the_recording_holds_for_the_gold(self):
        _policy, journal, _steps, _driver, holder = replay(0)
        self.addCleanup(holder.cleanup)
        reasons = [row["reason"] for row in journal]
        self.assertEqual(reasons[HOLD_ROW], HOLD)
        self.assertEqual(journal[HOLD_ROW]["key"], "5")
        self.assertEqual(reasons[FUNDS_ROW], "town:entrance-step-off:" + HOLD)
        detection = sum(item["count"] for item in home_page(journal)["items"]
                        if (item["tval"], item["sval"]) == DETECTION)
        self.assertEqual(detection, 5)
        staves = sorted(item["price"] for item in pages()[str(MAGIC)]["items"]
                        if (item["tval"], item["sval"]) == IDENTIFY_STAFF)
        self.assertEqual(staves, [814, 950])
        board = json.loads(journal[HOLD_ROW]["line"])
        self.assertEqual(board["player"]["gold"], 613)

    def test_the_short_gold_hands_the_decision_on(self):
        policy, _journal, steps, driver, holder = replay(FUNDS_ROW)
        self.addCleanup(holder.cleanup)
        board = steps[FUNDS_ROW][1]()
        # The visit's poverty had opened the set before row 30 (fundraising.gold_trigger).
        self.assertEqual(policy._fundraising_mode, "prepare")
        policy._set_town_store_attempted(HOME, board.turn, "test")
        with contextlib.redirect_stdout(io.StringIO()):
            trip = policy._cross_town_shopping_key(board)
        self.assertIsNone(trip)
        self.assertIsNone(policy._cross_town_shopping)
        funds = policy._cross_town_shopping_funds
        self.assertFalse(funds["funds_sufficient"])
        self.assertEqual(funds["blocking_categories"], ["identify-staff"])
        # An open set is not opened again: the stores' attempts stand (the recording cleared
        # them on every decision).
        self.assertIn(HOME, policy._town_store_attempted)
        # With no set open the trip's gold opens one, once a visit: closed again (as the town
        # end closes an unfinishable set), it is not reopened and nothing is re-armed.
        policy._end_mining_set()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(policy._cross_town_shopping_key(board))
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertNotIn(HOME, policy._town_store_attempted)
        policy._end_mining_set()
        policy._set_town_store_attempted(HOME, board.turn, "test")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(policy._cross_town_shopping_key(board))
        self.assertIsNone(policy._fundraising_mode)
        self.assertIn(HOME, policy._town_store_attempted)

    def test_the_visit_takes_the_kit_and_goes_mining(self):
        policy, journal, steps, driver, holder = replay(FUNDS_ROW)
        self.addCleanup(holder.cleanup)
        steps[FUNDS_ROW][1]()
        raw = json.loads(journal[FUNDS_ROW]["line"])
        visit = TownVisit(policy, raw, pages=pages(), shelf=home_page(journal)["items"],
                          home_answer=None, driver=driver, scratch=Path(holder.name))
        # DECLARED CONSTRUCTED: the walk to the dungeon entrance is outside the town simulation;
        # the visit ends on it.
        with self.assertRaises(UnknownKey) as raised:
            visit.run(LIMIT)
        key, reason, _tail = raised.exception.args[0]
        self.assertEqual(reason, DEPART, visit.rows)
        self.assertTrue(key.endswith("`n>."), key)
        self.assertEqual(policy._fundraising_mode, "mine")
        reasons = [reason for _key, reason in visit.rows]
        self.assertNotIn(HOLD, reasons)
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)], reasons)
        self.assertNotIn("5", [key for key, _reason in visit.rows])
        detection = sum(item["count"] for item in visit.raw["inventory"]
                        if (item.get("tval"), item.get("sval")) == DETECTION)
        self.assertGreaterEqual(detection, 5, visit.events)
        self.assertEqual(visit.refusals, [])


if __name__ == "__main__":
    unittest.main()
