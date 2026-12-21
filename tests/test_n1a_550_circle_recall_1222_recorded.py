"""The conquest target is given up after two dives that left its last floor by the crater's Recall (2026-12-22).

Recorded (jsonlog/town-arrival 20261222-034518.162859070-turn15399863, the 03:45:18 visit of n1-a
life-550, Amberite Chaos-Warrior Lv50, in the Outpost): the conquest target (policy_quest
``_conquest_target``, ``_target_dungeon_reason`` "conquest") was the Mountain (14), whose last floor
is 50F.  The decision log of 03:41-03:46 shows every landing on the Mountain 50F sense a T1, cast
*Destruction*, stand sealed in its own circle and read Recall (``stuck:destroyed-circle-recall``
at 03:41:49, 03:43:53, 03:45:09 and 03:45:37), and every town visit read the forced departure's
recall to the Mountain again (``town:repetition-depart:recall``, key ``zlh``).  The budget counted
them only as trips (2 of ``TRIP_LIMIT`` 6 at this checkpoint).

Pin: replaying the visit's journal rows 0..16 of ONE restored policy (as
test_n1a_550_home_identify_take_1222_recorded), row 16's forced departure no longer reads the
recall to the Mountain (main: ``zlh``): the first town board counts the second crater dive, the
Mountain is given up, and the recall goes to Angband (``zla``).

DECLARED hand-given values (the checkpoint's budget has no crater count; main never wrote one):
before row 0 the budget's ``sealed`` holds ``{"14": 1}`` (the 03:41:49 crater dive; the 03:43:53 one
is not given, which would have given the target up before this visit) and the pending dive's
``sealed`` is True (the 03:45:09 decision on the Mountain 50F was stuck:destroyed-circle-recall).
Fixture: the checkpoint's policy.pkl, its 18 journal rows, the calibration and Home history sidecars, unchanged
(tests/fixtures/n1a-550-circle-recall-1222, xz).  Not verified here: the Angband landing after
the switch (not recorded), and the rows after the departure.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import conquest_budget
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE, SIDECAR_DIRECTORY, SIDECAR_MANIFEST
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-circle-recall-1222"
DEPARTURE_ROW = 16
MOUNTAIN = 14


class N1a550CircleRecall1222Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.holder = holder
        visit = Path(holder.name) / "town-arrival"
        visit.mkdir()
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        # The arrival's Home history (4913 records): restore writes it where the restored policy
        # reads it, so another test's history in this process's runtime is not the one read.
        (visit / SIDECAR_MANIFEST).write_bytes((FIXTURE / SIDECAR_MANIFEST).read_bytes())
        (visit / SIDECAR_DIRECTORY).mkdir()
        (visit / SIDECAR_DIRECTORY / "_home_disposal.history_path").write_bytes(
            lzma.decompress((FIXTURE / "home-history.json.xz").read_bytes()))
        runtime = Path(holder.name) / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        adopt_calibration(policy, FIXTURE / "_character_calibration_path", runtime)
        policy._in_store_ops_enabled = True
        cls.restored_target = policy._target_dungeon_id
        cls.restored_trips = dict(conquest_budget.state(policy)["trips"])
        budget = conquest_budget.state(policy)
        budget["sealed"] = {str(MOUNTAIN): 1}  # DECLARED (module docstring)
        budget["dive"]["sealed"] = True  # DECLARED (module docstring)
        driver = cli_driver(runtime)
        cls.mismatches = []
        for index, (record, supply) in enumerate(decisions(policy, visit, runtime)):
            board = supply()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chosen = policy.choose_key(board)
                key = driver(policy, board, chosen)
            if index == DEPARTURE_ROW:
                cls.record, cls.board, cls.key, cls.reason = record, board, chosen, policy.last_reason
                break
            if chosen != record["key"]:
                cls.mismatches.append(index)
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        cls.policy = policy

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_recorded_shape(self):
        self.assertEqual(self.restored_target, MOUNTAIN)
        self.assertEqual(self.restored_trips, {str(MOUNTAIN): 2})
        self.assertEqual(self.record["reason"], "town:repetition-depart:recall")
        self.assertEqual(self.record["key"], "zlh")
        self.assertEqual(self.mismatches, [])

    def test_departure_leaves_the_crater_target(self):
        # main: town:repetition-depart:recall "zlh" (the Mountain again).
        self.assertTrue(conquest_budget.given_up(self.policy, MOUNTAIN))
        self.assertNotEqual(self.policy._target_dungeon_id, MOUNTAIN)
        self.assertEqual(self.reason, "town:repetition-depart:recall")
        self.assertEqual(self.key, "zla")

    def test_crater_count_survives_a_restart(self):
        path = Path(self.holder.name) / "conquest-budget.json"
        self.policy._conquest_ledger_record_path = path
        conquest_budget.record(self.policy, self.board, force=True)
        fresh = type("P", (), {"_conquest_ledger_record_path": path, "_conquest_committed": None})()
        conquest_budget.restore(fresh, self.board)
        self.assertEqual(conquest_budget.state(fresh)["sealed"], {str(MOUNTAIN): 2})
        self.assertTrue(conquest_budget.given_up(fresh, MOUNTAIN))


if __name__ == "__main__":
    unittest.main()
