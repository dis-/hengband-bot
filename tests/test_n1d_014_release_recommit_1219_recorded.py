"""A committed departure released by a failed minimum commits again once the owners satisfy it
(n1-d life-014, 2026-12-19 19:15:50-58, the second stop under
town:blocked:departure-unsatisfiable after n1a-town-exit-2-1219).

Recorded (tests/extract_n1d_014_release_recommit_1219_fixture.py,
``n1d-014-release-recommit-1219``): the resumed process (bot-c20118f8a) committed the departure
at turn 2616465 (``<keep-running> forced_departure cause=top-up-adequate``, Word of Recall 9 of 11,
line 4); the optimizer then opened a Home deposit session (decision rows 14-18) and the committed
minimum (equipment_transfer_clear) released it (``_release_lost_visit_departure``); the owners identified, rested and
deposited at Home, and at turn 2616841 the supply stock-out rung's waived departure
(``waived_departure_key``) got None from ``force_visit_departure`` because the cause
``top-up-adequate`` was still in ``_visit_departure_recorded``; the rung then named the stop.

Why the first fix's test (test_n1d_014_recall_stockout_dive_1219_recorded) did not see it: it
asked the rung once on the stop board of a fresh policy; the live visit had committed, released
and come back, which only a sequence of the visit's boards shows.

The policy here is a fresh production policy primed on the process's first board (line 0), as
the live process (cli ``policy.prime(initial_snapshot)``).  DECLARED GIVEN BY HAND, each equal to
the live value: the target dungeon 12 (decision rows ``over_extension.target_dungeon_id`` 12);
the absorbed powers (the run's last checkpoint ``_me_staff_sequence.absorbed``; the live process
re-read them, ``periodic:magic-eater-powers`` bA/bB/bC, which no state line carries); the Home
list (the recorded Home page, line 32; the live process read ``~9``, whose list is no state
line); the Alchemist's and the Temple's pages (lines 8 and 12) tried this visit as the live
visit tried them (``shop:observe-and-leave``, ``town:cross-town-recall-stockout``).
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_staff_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-014-release-recommit-1219"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
CAUSE = "top-up-adequate"


def _row(name):
    return json.loads(lzma.decompress((FIXTURE / f"{name}.json.xz").read_bytes()).decode("utf-8"))


ROWS = {name: _row(name) for name in
        ("first", "alchemist", "temple", "commit", "hurt", "home", "stop", "absorbed")}


def _board(name):
    return parse_snapshot(copy.deepcopy(ROWS[name]), MONRACE)


class N1d014ReleaseRecommit1219Test(unittest.TestCase):
    def fresh(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.prime(_board("first"))
        policy._target_dungeon_id = 12
        me_staff_sequence.state(policy).absorbed = dict(ROWS["absorbed"])
        home = _board("home").store
        policy._equipment_catalog.complete_home_scan(home.items)
        policy._home_knowledge_items = list(home.items)
        policy._home_knowledge_current = True
        for name in ("alchemist", "temple"):
            page = _board(name).store
            policy._town_supplier_stock[page.store_type] = page
            policy._set_town_store_attempted(page.store_type, ROWS[name]["turn"], "recorded-page")
        return policy

    def rung(self, policy, board):
        out = io.StringIO()
        with redirect_stdout(out):
            key = policy._supply_stockout_mining_dispatch_key(board)
        return key, out.getvalue()

    def test_record(self):
        self.assertEqual([ROWS[name]["turn"] for name in ("commit", "hurt", "stop")],
                         [2616465, 2616485, 2616841])
        self.assertEqual((ROWS["hurt"]["player"]["hp"], ROWS["hurt"]["player"]["max_hp"]), (690, 701))
        self.assertEqual(ROWS["stop"]["player"]["hp"], 701)

    def test_the_visit_commits_again_after_the_release(self):
        policy = self.fresh()
        commit = _board("commit")
        key, out = self.rung(policy, commit)
        # The live 19:15:55 commit: the same two lines, then the step-off.
        self.assertIn(f"<keep-running> forced_departure cause={CAUSE}", out)
        self.assertEqual(policy._visit_departure_committed, CAUSE)
        self.assertTrue(key)
        # Decision rows 14-18 (right after the commit): the optimizer's Home deposit session
        # (``transaction_next`` deposit pack:f9e86d3677d9344e:0, then pack:da5767f8d4a378ac:0;
        # none from row 19).  The committed minimum fails on it (equipment_transfer_clear) and
        # the commitment is released: row 15 me-powerful:identify ran, which a commitment pre-empts.
        # TEST_FAKERY_LINT_ALLOW: constructed: a stand-in for the live deposit session (the capture carries no town-arrival checkpoint to rebuild the optimizer's catalogue); the minimum reads only its presence
        policy._equipment_transaction_session = object()
        self.assertIn("equipment_transfer_clear",
                      policy._departure_refusals(_board("hurt"), policy._visit_departure_minimum(_board("hurt"))[2]))
        self.assertTrue(policy._release_lost_visit_departure(_board("hurt")))
        self.assertIsNone(policy._visit_departure_committed)
        # The deposit settled (row 19 home:leave-after-one-operation): no session.
        policy._equipment_transaction_session = None
        # Rested and at full HP again (the stop board): the same departure commits again.
        stop = _board("stop")
        key, out = self.rung(policy, stop)
        # Before: None from force_visit_departure (cause recorded), then the named stop.
        self.assertNotEqual(policy._town_blocked_reason, "departure-unsatisfiable")
        self.assertNotEqual(policy.last_reason, "town:blocked:departure-unsatisfiable")
        self.assertEqual(policy._visit_departure_committed, CAUSE)
        self.assertIn(f"<keep-running> forced_departure cause={CAUSE}", out)
        self.assertTrue(key)


if __name__ == "__main__":
    unittest.main()
