"""n1-a life-546 2026-12-07 12:35:00 town:blocked:stage-deadline:buy: a Home deposit into the full
Home held every purchase, and the Word of Recall restock wait ran the buy stage out (recorded).

Recorded: tests/fixtures/n1a-546-temple-restock-1207 (the 12:34:17 town arrival, turn 14937071,
Amberite Rogue Lv50, build bot-3daf181b7, 6481788 gold; tests/extract_n1a_546_temple_restock_1207
_fixture.py).  The pack held 23 of 23 stacks and 3 Word of Recall units (2 scrolls and the rod) of
an 11 target, below the dive's line 4 (policy ``_recall_adequate``).  Row 0 walked into the Home,
which showed 240/240, and row 1 left it.  From row 2 the pack-room pass was open
(town_pack_headroom ``organizing``) and ``_town_space_deposit_actionable`` read the 耐地獄の指輪
deposit as actionable although its relief (town_pack_headroom ``key``) walks no deposit to a full
Home; so ``acquisition_waits`` held every unstarted purchase (``_next_purchase``) for the whole
visit.  The recall owner, seeing no shelf this visit, waited for a restock (R300, rows 3-22, 13
times); the Temple (3+2 scrolls) and the Alchemist (5+4) were stocked all along, and their pages
(rows 25-28) composed nothing.  Row 30 was the buy stage's 18th decision.

1. The recording: 13 restock waits, the stop at row 30, both suppliers stocked.
2. Row 3: with the Home full the deposit is not actionable and no purchase is held.
3. The visit from row 3 on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only; the Home its recorded first page, as full as recorded) to the
   recall's read: no restock wait, no stop, the recall bought.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_pack_headroom
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-temple-restock-1207"
WAIT_ROW = 3
STOP_ROW = 30
WAIT = "town:wait-restock:temple"
STOP = "town:blocked:stage-deadline:buy"
HOME_ROW = 1  # the Home page the visit saw (240/240)
TEMPLE, ALCHEMIST = 3, 4
RECALL = (70, 11)
LIMIT = 60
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


def pages():
    return json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))


def recall_units(page):
    return sum(item["count"] for item in page["items"]
               if (item["tval"], item["sval"]) == RECALL)


class TempleRestockRecordedTest(unittest.TestCase):
    def test_the_recording_waits_on_stocked_shelves_to_the_deadline(self):
        policy, journal, _steps, _driver, holder = replay(0)
        self.addCleanup(holder.cleanup)
        reasons = [row["reason"] for row in journal]
        self.assertEqual(reasons[WAIT_ROW], WAIT)
        self.assertEqual(reasons[STOP_ROW], STOP)
        self.assertEqual(reasons.count(WAIT), 13)
        shelves = pages()
        self.assertEqual((recall_units(shelves[str(TEMPLE)]),
                          recall_units(shelves[str(ALCHEMIST)])), (5, 9))
        home = next(json.loads(line)["store"] for line in journal[HOME_ROW]["inputs"]
                    if json.loads(line).get("store"))
        self.assertEqual((home["stock_num"], home["capacity"]), (240, 240))

    def test_a_deposit_into_the_full_home_holds_no_purchase(self):
        policy, _journal, steps, driver, holder = replay(WAIT_ROW)
        self.addCleanup(holder.cleanup)
        board = steps[WAIT_ROW][1]()
        self.assertEqual(len(board.inventory), 23)
        self.assertTrue(policy._home_is_full(board))
        self.assertTrue(town_pack_headroom.organizing(policy, board))
        self.assertIsNotNone(policy._find_home_deposit(board))
        self.assertFalse(policy._town_space_deposit_actionable(board))
        self.assertFalse(town_pack_headroom.acquisition_waits(policy, board))
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        self.assertNotEqual((key, policy.last_reason), ("R300\r", WAIT))

    def test_the_visit_buys_the_recall_and_departs(self):
        policy, journal, steps, driver, holder = replay(WAIT_ROW)
        self.addCleanup(holder.cleanup)
        steps[WAIT_ROW][1]()
        raw = json.loads(journal[WAIT_ROW]["line"])
        home = next(json.loads(line)["store"] for line in journal[HOME_ROW]["inputs"]
                    if json.loads(line).get("store"))
        visit = TownVisit(policy, raw, pages=pages(), shelf=home["items"], home_answer=None,
                          driver=driver, scratch=Path(holder.name))
        # DECLARED CONSTRUCTED: the Home holds its recorded first page and is as full as recorded.
        visit.capacity = len(visit.shelf)
        self.assertTrue(visit.run(LIMIT), visit.rows)
        reasons = [reason for _key, reason in visit.rows]
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)], reasons)
        self.assertNotIn(WAIT, reasons)
        bought = sum(count for event in visit.events if event[0] == "buy"
                     for count in [event[3]] if "帰還" in event[2])
        self.assertGreaterEqual(bought, 1, visit.events)
        self.assertEqual(visit.refusals, [])


if __name__ == "__main__":
    unittest.main()
