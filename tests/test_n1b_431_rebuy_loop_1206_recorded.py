"""n1-b life-431 2026-12-06 00:52:59 town:blocked:overweight-surplus-rebuy-loop: the Home bolt take
filled the weight room the visit's own mandatory purchases still needed (recorded).

Recorded: tests/fixtures/n1b-431-rebuy-loop-1206 (the 00:52:38 town arrival, turn 2486396, Klackon
Magic-Eater Lv27, fundraising by mining; tests/extract_n1b_431_rebuy_loop_1206_fixture.py).  The
pack weighed 1236 of its 1250 limit on row 9 with one 食料 (10) and one 致命傷の治癒の薬 (4)
still to buy (town_pack_budget ``pending_purchases``: 2 slots, 14).  The bolt take target
(policy_home ``_ammo_carry_target``) filled the room as if nothing were still to come: 91 bolts
(rows 9-10 took 2 + 4); the weight deposit then shelved one 帰還の詔の巻物 each time (rows 11-12,
21-22, 30-31).  Each purchase put the pack over again (1258 after the ration, row 36), the
overweight retention (the same function, ``for_retention``) sold the 3 bolts past its 91 at the
Weaponsmith (row 36), the take brought 2 back (row 46), the Cure Critical Wounds put the pack over
again and the second sale of the same bolts stopped the visit as a rebuy loop (row 52).

1. Row 9: the take leaves the pending purchases' weight (86 bolts: 1236 + 14 less the relief's
   5 of Word of Recall surplus leaves 5, one bolt).
2. The visit from row 4 on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only) to its departure: the mining run's walk to the entrance
   (``town:travel-entrance``, a key the simulator does not answer), no stop, no overweight sale,
   and the pack within the limit.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_pack_budget
from hengbot.model import parse_snapshot
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-431-rebuy-loop-1206"
TAKE_ROW = 9
START = 4  # the board that holds the Home list answer of row 3's ``~9``
LIMIT = 120
BOLT_TVAL = 18
# The recorded row-9 decision: two of the Home's bolts (then four more on row 10).
RECORDED_TAKE = ("5pS2\r\x1b", "home:atomic-withdraw")
DEPARTURE = "town:travel-entrance"
STOPPING = ("halt", "stage-deadline", "town:blocked", "town:stop", "deadline")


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


class RebuyLoopRecordedTest(unittest.TestCase):
    def test_the_take_leaves_the_pending_purchases_room(self):
        policy, _journal, steps, driver, holder = replay(TAKE_ROW)
        self.addCleanup(holder.cleanup)
        board = steps[TAKE_ROW][1]()
        self.assertEqual(town_pack_budget.pending_purchases(policy, board), (2, 14))
        self.assertEqual((policy._inventory_weight(board), policy._inventory_weight_limit(board)),
                         (1236, 1250))
        bolts = [item for item in board.inventory if item.tval == BOLT_TVAL]
        self.assertEqual(sum(item.count for item in bolts), 85)
        self.assertEqual(policy._ammo_procurement_target(board, bolts[0]), 86)
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        self.assertNotEqual((key, policy.last_reason), RECORDED_TAKE)
        self.assertEqual((key, policy.last_reason), ("5pS1\r\x1b", "home:atomic-withdraw"))

    def test_the_visit_departs_within_the_limit(self):
        policy, journal, steps, driver, holder = replay(START)
        self.addCleanup(holder.cleanup)
        steps[START][1]()
        raw = json.loads(journal[START]["line"])
        answer = next(json.loads(line) for line in journal[START]["inputs"]
                      if json.loads(line).get("type") == "knowledge")
        pages = json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))
        visit = TownVisit(policy, raw, pages=pages, shelf=answer["knowledge"]["items"],
                          home_answer=answer, driver=driver, scratch=Path(holder.name))
        with self.assertRaises(UnknownKey):
            visit.run(LIMIT)  # the entrance walk is the one key the simulator does not answer
        reasons = [reason for _key, reason in visit.rows]
        self.assertEqual(reasons[-1], DEPARTURE, reasons)
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)])
        self.assertFalse([reason for reason in reasons
                          if reason.startswith(("town:overweight-surplus", "shop:leave-overweight"))])
        self.assertEqual(visit.refusals, [])
        board = policy.with_known_skill_exp(parse_snapshot(visit.raw, policy._monrace_knowledge))
        self.assertLessEqual(policy._inventory_weight(board), policy._inventory_weight_limit(board))
        self.assertEqual(town_pack_budget.pending_purchases(policy, board), (0, 0))


if __name__ == "__main__":
    unittest.main()
