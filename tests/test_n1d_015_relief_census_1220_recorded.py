"""After two Home relief round trips the census read is progress, and no reason goes without a key (2026-12-20).

n1-d life-015 (Magic Eater Lv50) stopped at 2026-12-20 19:58:37 on no-key-exhausted in town.  The
visit read the Home (``finale-prep:read-home``, row 5), sold one Home ware in a junk sweep round
trip (rows 6-10), read the Home again (row 11), sold two more in the cap tidy (rows 12-21) and
went to read it a third time (row 22).  The pack was the same at the three reads and gold does not
count, so the town arbiter's progress vector (policy_town ``_town_arbiter_progress_vector``) was
the same: the relief's own term ends with the relief, at its last observed sale, before the read.
The third read recurred past the budget and was retired; the arbiter's fallback approach to the
Home then stood aside for the town hold, whose holder was that read's own family (home-scan), and
the decision went out as ``shop:approach`` with no key.

Fix (n1d-015-nokey-1220): the vector carries the Home's stack count at its last sighting
(home_cap ``last_seen_count``; ``observe`` records only the open Home page or the current census,
not the older page fact) -- the smaller Home is the sale's progress -- and the arbiter's fallback
names its stop ``town:blocked:owner-retired`` with a wait key when its approach answers empty, as
its no-step branch does.

Recorded (tests/extract_n1d_015_relief_census_1220_fixture.py, ``n1d-015-relief-census-1220``):
the visit's town-arrival checkpoint and its 23 journal rows, replayed through the public
``choose_key`` with the soak CLI's rewrites (each row posts the recorded key).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import home_cap
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-015-relief-census-1220"
READS = (5, 11)       # the census reads before and after the sweep's sale
SALES = (9, 18, 20)   # the observed sales of the three Home wares
STOP_ROW = 22         # recorded: shop:approach, key None
CENSUS = "~9\x1b"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay():
    """[(row, recorded key, recorded reason, key, reason)] of the whole visit."""
    rows = []
    with TemporaryDirectory() as raw:
        driver = cli_driver(Path(raw))
        policy, _journal, steps = load(FIXTURE, Path(raw), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded["key"], recorded["reason"], key, policy.last_reason))
            post(policy, recorded["key"])
    return rows


class RecordedReliefCensus1220Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()

    def test_record(self):
        recorded = {index: (key, reason) for index, key, reason, _key, _reason in self.rows}
        self.assertEqual(len(self.rows), STOP_ROW + 1)
        for index in READS:
            self.assertEqual(recorded[index], (CENSUS, "finale-prep:read-home"))
        for index in SALES:
            self.assertEqual(recorded[index], ("d0y", "shop:in-store-sell"))
        self.assertEqual(recorded[STOP_ROW], (None, "shop:approach"))

    def test_every_decision_carries_a_key(self):
        # Before: row 22 was shop:approach with None (the halt).
        for index, _recorded_key, _recorded_reason, key, reason in self.rows:
            with self.subTest(row=index, reason=reason):
                self.assertTrue(key, (key, reason))

    def test_the_census_after_the_second_round_trip_is_read(self):
        # Before: the read was retired as a recurrence of row 11's vector.
        _index, _rk, _rr, key, reason = self.rows[STOP_ROW]
        self.assertEqual((key, reason), (CENSUS, "finale-prep:read-home"))

    def test_the_visit_up_to_the_stop_is_unchanged(self):
        # Row 11's read is the Home cap's census now (the Home stood at 202 over the cap of 200;
        # the older page fact read 199 before): the same key.
        for index, recorded_key, recorded_reason, key, reason in self.rows[:STOP_ROW]:
            with self.subTest(row=index):
                self.assertEqual(key, recorded_key, (recorded_reason, reason))


def observe_last_page(policy, snapshot):
    """home_cap.observe as it was before the fix: the last page seen counts as a sighting."""
    if snapshot.in_town:
        count = home_cap.stock_count(policy, snapshot)
        if count is not None:
            home_cap._state(policy)["count"] = count


class FallbackApproachNamesItsStopTest(unittest.TestCase):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: home_cap.observe and last_seen_count patched to the
    # old answers (the Home count out of the vector), to reach the arbiter's fallback approach.
    def test_an_empty_fallback_approach_waits_under_the_named_stop(self):
        with (mock.patch.object(home_cap, "last_seen_count", lambda _policy: None),
              mock.patch.object(home_cap, "observe", observe_last_page)):
            rows = replay()
        _index, _rk, _rr, key, reason = rows[STOP_ROW]
        # Before: shop:approach with None.  The wait is posted as a step off the store's
        # entrance the player stands on (a wait there would enter the store again).
        self.assertEqual(reason, "town:blocked:owner-retired")
        self.assertTrue(key)


if __name__ == "__main__":
    unittest.main()
