"""n1-c life-247 2026-12-23 12:12:49: the 99F/100F finale's preparation stopped the town ten
Teleportation scrolls short of the 40 with the gold to buy them (recorded).

Recorded: tests/fixtures/n1c-247-finale-supplies-short-1223 (the 12:12:02 town arrival, turn
4761272, decision_sequence_before 93660; tests/extract_n1c_247_finale_supplies_short_1223_fixture.py).
The character carried 30 of the 40 Teleportation scrolls and 17 of the 20 resistance potions,
18,587 gold over a 3,100 reserve.  The Alchemist's shelf held 55 Teleportation at 53 gold, but its
selector's first pick was a stat restore (the restore rung comes before the finale's): the Restore
Wisdom pick was one the Home holds, so the shop was left for the Home (row 44,
shop:in-store-done) and the potion quaffed; on the next entry the Restore Charisma pick went Home
first too (row 54, shop:observe-and-leave).  The pack and the gold were the same on both entries
(a potion out of the Home and quaffed), so the second round counted as a fruitless repeat
(policy_shop ``_note_observed_without_operation``) and settled the Alchemist for the visit: the
finale's errand store moved to the General Store (``_angband_finale_errand_store``), the other
towns' circuit was not due (finale_teleport_tour ``due``: the General Store untried) and
finale_hold ``town_key`` named the stop ``town:blocked:finale-supplies-short:resistance,teleport:not-due:10:0``
(rows 61-63).  The restart at 12:14:46 cleared the in-memory settlement and the next visit bought
the ten scrolls at the Alchemist (pf10) and left at the lines.

Fixed: the drained abilities are part of the state a repeat round compares, so the Charisma round
(Wisdom restored since the first round) is not a repeat and the Alchemist stays open.

Rows 0-2 replay as recorded; from row 3 the replay's answers are its own (a CLI timer latch, see
tests/test_n1c_231_finale_teleport_short_1206_recorded.py) and the recorded boards and keys are
posted.  Rows 38-60 decide as recorded with and without the fix; row 61 is the first board the fix
changes (decision_sequence 93722).  From row 61 the visit is simulated (tests/support/town_visit_sim.py,
DECLARED CONSTRUCTED: the store pages are the ones this arrival recorded, the Home the last list it
read with the one Restore Charisma the row-59 take moved out of it).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale
from hengbot.model import STORE_ALCHEMIST, STORE_HOME
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-247-finale-supplies-short-1223"
MATCHED = 3       # rows 0-2 replay as recorded
SAME_FROM, SAME_TO = 38, 61   # the Alchemist rounds and the Home trips decide as recorded
SIM_START = 61    # the first board the fix changes (the recorded stop's first step)
LIMIT = 80
STOP = "town:blocked:finale-supplies-short"
RESTORE_CHARISMA = "魅力復活の薬"
# The live CLI's in-store purchase of the ten Teleportation scrolls (post-restart decision 18).
TELEPORT_BUY = re.compile(r"^p[a-zA-Z]10\r")


def _pages(journal, before):
    """The last first page each store but the Home showed in the visit's inputs before row
    ``before``."""
    pages = {}
    for row in journal[:before]:
        for line in [*row["inputs"], row["line"]]:
            store = (json.loads(line) if line else {}).get("store")
            if store and store["store_type"] != STORE_HOME and not store.get("page_top"):
                pages[str(store["store_type"])] = store
    return pages


def _home_answer(journal, before):
    """The last Home list (``~9``'s knowledge answer) read before row ``before``."""
    return [json.loads(line) for row in journal[:before] for line in row["inputs"]
            if json.loads(line).get("type") == "knowledge"][-1]


def _home_shelf(answer):
    """The list less the one Restore Charisma the row-59 take (5pm1) moved to the pack."""
    shelf = [dict(item) for item in answer["knowledge"]["items"]]
    for item in shelf:
        if item["name"].startswith(RESTORE_CHARISMA):
            item["count"] -= 1
            break
    return [item for item in shelf if item["count"] > 0]


def _teleports(raw):
    return sum(item["count"] for item in raw["inventory"]
               if (item["tval"], item["sval"]) == angband_finale.TELEPORT)


class FinaleSuppliesShortRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        scratch = Path(cls._tmp.name)
        driver = cli_driver(scratch)
        policy, journal, steps = load(FIXTURE, scratch, driver=driver)
        cls.replayed, cls.drained = [], {}
        for row, supply in steps[:SIM_START]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            if row["row"] < MATCHED:
                assert (key, policy.last_reason) == (row["key"], row["reason"]), (row, key)
            cls.replayed.append((row["row"], key, policy.last_reason, row["key"], row["reason"]))
            cls.drained[row["row"]] = tuple(board.player.drained_stats)
            post(policy, row["key"])
        cls.settled_after_replay = dict(policy._town_visit_ledger.observed_settled)
        answer = _home_answer(journal, SIM_START)
        visit = TownVisit(policy, json.loads(journal[SIM_START]["line"]),
                          pages=_pages(journal, SIM_START), shelf=_home_shelf(answer),
                          home_answer=answer, driver=driver, scratch=scratch)
        cls.teleports_at_start = _teleports(visit.raw)
        cls.board = None
        for _ in range(LIMIT):
            cls.board, key = visit.decide()
            reason = policy.last_reason or ""
            if (reason.startswith(("depart:", "town:cross-town", "town:finale-funds-dive"))
                    or STOP in reason or visit.raw["player"]["recalling"]):
                break
            if key:
                following = visit.reply(key)
                post(policy, key)
                visit.raw = following
                if key.startswith("~9"):
                    visit.consume_home_answer()
        cls.policy, cls.visit = policy, visit

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_the_rounds_decide_as_recorded(self):
        """Rows 38-60 (the Alchemist's two rounds, the Home trips and the quaffs) give the
        recorded keys: the fix moves no earlier board."""
        moved = [entry for entry in self.replayed
                 if SAME_FROM <= entry[0] < SAME_TO and entry[1] != entry[3]]
        self.assertEqual(moved, [])

    def test_the_second_round_is_not_a_repeat(self):
        """Wisdom was drained on the first round and restored before the second (row 54), so
        the Alchemist is not settled for the visit."""
        self.assertIn("wis", self.drained[47])
        self.assertNotIn("wis", self.drained[54])
        self.assertNotIn(STORE_ALCHEMIST, self.settled_after_replay)

    def test_the_short_teleports_are_no_stop(self):
        """From row 38 (the boards decided as recorded) and on the simulated visit.  Rows 3-37
        are the replay's own answers to boards of an equipment session it does not hold; its
        row-12 answer names the same stop on a board the recording spent walking to the Home
        (the Alchemist then still untried, no shop settled: not this fix's question)."""
        stops = [entry for entry in self.replayed
                 if entry[0] >= SAME_FROM and STOP in (entry[2] or "")]
        stops += [entry for entry in self.visit.rows if STOP in (entry[1] or "")]
        self.assertEqual(stops, [])

    def test_the_alchemist_sells_the_ten(self):
        """From row 61 the visit walks back into the Alchemist and buys the ten Teleportation
        scrolls (the post-restart visit's pf10), the 40 then carried."""
        self.assertEqual(self.visit.refusals, [])
        self.assertEqual(self.teleports_at_start, 30)
        self.assertTrue(any(reason == "shop:in-store-buy" and TELEPORT_BUY.match(key or "")
                            for key, reason in self.visit.rows), self.visit.rows)
        self.assertEqual(_teleports(self.visit.raw), 40)


if __name__ == "__main__":
    unittest.main()
