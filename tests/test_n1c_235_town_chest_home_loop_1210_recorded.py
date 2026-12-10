"""An equipment transaction's walk to Home earns the town fuse's walk credit (n1-c life-235, 2026-12-10).

Recorded (tests/extract_n1c_235_town_chest_home_loop_1210_fixture.py,
``n1c-235-town-chest-home-loop-1210``): the town-arrival checkpoint of 12:05:06 (turn 2452699, the
Outpost) and its 48 journal rows.  After the *Identify* uses the bot dropped its carried chest
(大きな木の箱(解除済)), stepped off it onto the General Store's entrance (observe-and-leave),
searched it, and the arbiter retired the chest's unregistered owner (row 18,
town:blocked:owner-retired, forgiven by --owner-retired-log-only; its key was the town errand's
step-off).  Two disarm presses answered 「そこには解除するものが見当たらない。」 and the chest was left.
The equipment transaction then walked to Home (45,123) to deposit a ring: 24 steps of
equipment-transaction:approach-home, the route from 41 cells to 18 (keys 6 and 9 are the route's
legs, not an oscillation), and the driver stopped it as loop-detected:
「town blocked (equipment-transaction:approach-home) for 30 decisions」.

Cause: the town fuse (cli ``_advance_town_blocked_streak``) counts every decision after a
``town:blocked:*`` label except a step that closes its claim's Reach distance
(``decision_reach``).  ``claim_goal`` keeps the transaction's ``Observe`` goal across its walk
(one claim per session), and the town hold recorded Reach progress for Reach claims only, so the
transaction's walk had none: 1 retirement + 5 chest presses + 24 steps = 30.

Fix: the town hold records the walk of an open observation claim toward the cell its own
producer named for the step (town_hold ``claim_walk_goal``): the fuse counts the first step of
each claim only, and the walk reaches Home.

Simulated past the recording (DECLARED CONSTRUCTED, tests/support/town_visit_sim): the boards
after row 47 are TownVisit's, which moves the player one cell per direction key and opens the Home
page on its entrance; the Home page itself is not read (the pin ends on entering it).

Revert proof: with ``claim_walk_goal`` answering Reach claims only the recorded rows end on a
30-decision streak, the driver's stop.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import town_hold
from hengbot.cli import TOWN_BLOCKED_STOP_LIMIT, _advance_town_blocked_iteration
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import STORE_HOME
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-235-town-chest-home-loop-1210"
WALK = "equipment-transaction:approach-home"
HOME_ENTRANCE = (45, 123)
# DECLARED: the replay writes no dump file; the live dump of row 1 wrote calibration.json.xz.
NO_DUMP = mock.patch.object(HengbotPolicy, "_publish_character_dump",
                            lambda self, *args, **kwargs: None)


def reach_claims_only(policy, claim):
    """The town hold before the fix: Reach progress of a Reach claim only."""
    return claim.goal if claim.goal.kind == town_hold.GOAL_REACH else None


def replay(root: Path):
    """Decide the 48 recorded boards; (policy, driver, rows, streak, last raw board).

    ``rows``: (row, recorded reason, recorded key, reason, key, streak) per decision; ``streak``
    is the driver's town fuse (cli ``_advance_town_blocked_iteration``) as the live loop ran it.
    """
    driver = cli_driver(root)
    policy, journal, steps = load(FIXTURE, root, driver=driver)
    calibration = root / "calibration-after-dump.json"
    calibration.write_bytes(lzma.decompress((FIXTURE / "calibration.json.xz").read_bytes()))
    rows, streak, durable = [], 0, None
    for recorded, supply in steps:
        if recorded["row"] == 2:
            adopt_calibration(policy, calibration, root / "runtime")
        board = supply()
        if durable is None:
            durable = policy._town_progress_fingerprint(board)
        with contextlib.redirect_stdout(io.StringIO()):
            chosen = policy.choose_key(board)
            key = driver(policy, board, chosen)
        streak, durable = _advance_town_blocked_iteration(policy, board, streak, durable, key=key)
        rows.append((recorded["row"], recorded["reason"], recorded["key"],
                     policy.last_reason, chosen, streak))
        if (policy.last_reason, chosen) != (recorded["reason"], recorded["key"]):
            break
        post(policy, key)
    return policy, driver, rows, streak, durable, json.loads(journal[-1]["line"])


class TownChestHomeLoop235Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        root = Path(cls._tmp.name)
        with NO_DUMP:
            (cls.policy, driver, cls.rows, cls.streak, cls.durable,
             cls.last) = replay(root)
        cls.drivers = (driver,)  # a plain class attribute would bind as a method
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_recorded_rows_replay_with_the_walk_credited(self):
        self.assertEqual(len(self.rows), 48)
        for row, recorded_reason, recorded_key, reason, key, _streak in self.rows:
            self.assertEqual((reason, key), (recorded_reason, recorded_key), row)
        self.assertEqual(self.rows[18][3], "town:blocked:owner-retired")
        walk = [row for row in self.rows if row[3] == WALK]
        self.assertEqual(len(walk), 24)
        # Each claim's first step counts; its later steps close the distance (the
        # transaction's Observe claim is declared again when its window expires).
        self.assertLess(self.streak, TOWN_BLOCKED_STOP_LIMIT)
        self.assertLessEqual(walk[-1][5] - walk[0][5], 3)

    def test_walk_reaches_home_without_the_fuse(self):
        """Past the recording: the same walk goes on to the Home entrance."""
        policy, streak, durable = self.policy, self.streak, self.durable
        town = TownVisit(policy, self.last, pages={}, shelf=[], home_answer=None,
                         driver=self.drivers[0], scratch=self.root)
        town.raw = town.reply(self.rows[-1][4])  # row 47's posted step
        reasons, entered = [], False
        with NO_DUMP:
            for _ in range(40):
                board, key = town.decide()
                streak, durable = _advance_town_blocked_iteration(
                    policy, board, streak, durable, key=key)
                reasons.append(policy.last_reason)
                self.assertLess(streak, TOWN_BLOCKED_STOP_LIMIT, reasons)
                following = town.reply(key)
                post(policy, key)
                town.raw = following
                store = following.get("store")
                if store is not None and store["store_type"] == STORE_HOME:
                    entered = True
                    break
        self.assertTrue(entered, reasons)
        self.assertEqual((town.raw["player"]["y"], town.raw["player"]["x"]), HOME_ENTRANCE)
        self.assertEqual(set(reasons), {WALK})

    def test_revert_stops_on_the_fuse(self):
        with TemporaryDirectory() as tmp, NO_DUMP, mock.patch.object(
                town_hold, "claim_walk_goal", reach_claims_only):
            _policy, _driver, rows, streak, _durable, _last = replay(Path(tmp))
        self.assertEqual(len(rows), 48)
        self.assertEqual(rows[-1][3], WALK)
        self.assertGreaterEqual(streak, TOWN_BLOCKED_STOP_LIMIT)


if __name__ == "__main__":
    unittest.main()
