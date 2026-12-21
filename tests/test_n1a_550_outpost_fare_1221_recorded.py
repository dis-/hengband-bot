"""A broke traveller's Outpost fare: no survival stock is sold for it, and with no legal sale the
fundraising dive earns it from where it is (n1-a life-550, 2026-12-21 18:12:09).

n1-a life-550 (Amberite Chaos Warrior Lv50, finale preparation) walked back from Zul's Chaos
Tower (zul_trip, the mutation cure: one cure took 1000 gold at 18:11:49) into Angwil with 114
gold.  The Outpost fare (TOWN_TELEPORT_COST 500, the inn; Zul has none) recovery
(policy_town ``_outpost_fare_recovery_key``) found no ordinary surplus and released reserved
supply down to the ledger's return floor: all 14 rations (departure target 17, return floor 0)
and 3 of 15 Teleport scrolls (target 15) for 112 gold.  At 226 gold, food 0, no sale was left
and it stopped on town:blocked:outpost-fare-no-sale.

Fixed: (B) the fare sale never sells below what the next departure buys back
(``required_departure``); (C) with no legal sale, the existing fundraising dive
(fundraising_route ``dives`` POVERTY: recall depth 50F or deeper) owns the way home
(``_outpost_fare_dive``): the fare reserve is 0 while it does, so the town flow buys food with
the purse and departs.  Word of Recall keeps the wilderness position on the way up
(world-movement-processor.cpp), so the dive brings the character back to Angwil; the fare then
sends it to the Outpost.  (A) Zul keeps the fare too, and the cures spend only above it.

Recorded (tests/extract_n1a_550_outpost_fare_1221_fixture.py): the 43 boards from the General
Store at 114 gold to the stop, replayed in order on ONE production policy.

DECLARED BY HAND:
* a fresh policy (no policy-state is restored; the capture's starts at the store), with the
  skill knowledge ``support.recorded.decide`` gives;
* after the fix the policy no longer sells what the recorded boards show sold, so the boards
  after the first sale are the recorded world, not the fixed policy's consequences (the
  town:blocked:owner-retired verdicts of the replay, before and after the fix, are walks the
  recorded boards never follow);
* the resumed process: the stop's board decided five times on a second fresh policy;
* the Home catalogue (the stop's capture holds no Home page): empty for the replays of the dive,
  and for the Home replay the latest recorded Home page (``home_board``, the first 52 of 240 rows
  at 12:46, six hours before the stop; later sales are not in it) adopted before the first board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, decide

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-outpost-fare-1221.json.xz"
STOP = "town:blocked:outpost-fare-no-sale"


def replay(scratch: Path, boards, home=()):
    """(key, reason, dive handed over, fare kept, approach store) for each board, decided in order
    on one policy whose Home catalogue is ``home`` (hand-carried, see the module docstring)."""
    scratch.mkdir(parents=True, exist_ok=True)
    policy = _policy(scratch, load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
    policy._adopt_home_catalogue(tuple(policy._inventory_item_from_store_item(row) for row in home))
    verdicts = []
    with contextlib.redirect_stdout(io.StringIO()) as out:
        for raw in boards:
            key = decide(policy, raw)
            board = parse_snapshot(raw, policy._monrace_knowledge)
            verdicts.append((key, policy.last_reason, getattr(policy, "_outpost_fare_dive", False),
                             policy._outpost_return_fare(board),
                             getattr(policy, "_shopping_approach_store_type", None)))
    OutpostFare1221RecordedTest.last_policy = policy
    return verdicts, out.getvalue()


class OutpostFare1221RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        with lzma.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.record = json.load(stream)
        boards = cls.record["boards"]
        cls.verdicts, cls.stdout = replay(Path(scratch.name) / "visit", boards)
        # The resumed process: the stop's board decided again on a fresh policy.
        cls.resumed, _ = replay(Path(scratch.name) / "resume", [boards[-1]] * 5)
        home = parse_snapshot(cls.record["home_board"], None).store.items
        cls.home_rows = home
        cls.with_home, cls.home_stdout = replay(Path(scratch.name) / "home", boards, home)
        cls.home_policy = (cls.last_policy, parse_snapshot(boards[-1], cls.last_policy._monrace_knowledge))

    def test_record(self):
        rows = self.record["decisions"]
        self.assertEqual(rows[-1]["reason"], STOP)
        self.assertIn("town:zul:cure", [row["reason"] for row in rows])
        sales = [row["key"] for row in rows if row["reason"] == "shop:one-shot-sale-compose"
                 and row["key"] != "\x1b"]
        # One ration, then the other 13, then one Teleport in each of three shops.
        self.assertEqual(sales, ["d11\ry", "d113\ry", "d31\ry", "d31\ry", "d31\ry"])
        first, last = self.record["boards"][0], self.record["boards"][-1]
        self.assertEqual((first["player"]["gold"], last["player"]["gold"]), (114, 226))
        self.assertEqual(last["floor"]["town_id"], 3)  # Angwil: an inn, the fare 500

    def test_no_survival_stock_is_sold_for_the_fare(self):
        # Live: all 14 rations and 3 of 15 Teleports.  Only the rations above the ledger's
        # departure target (11 on these boards) are ordinary surplus: 1, then 2.
        boards = self.record["boards"]
        sold = [(key, (raw.get("store") or {}).get("store_type"))
                for (key, reason, *_), raw in zip(self.verdicts, boards)
                if reason == "shop:one-shot-sale-compose"]
        self.assertEqual(sold, [("d11\ry", 0), ("d12\ry", 0)])

    def test_no_sale_hands_the_way_home_to_the_fundraising_dive(self):
        reasons = [reason for _, reason, *_ in self.verdicts]
        self.assertNotIn(STOP, reasons)
        _, _, dive, fare, _ = self.verdicts[-1]
        self.assertTrue(dive)
        self.assertEqual(fare, 0)  # the dive's food is bought with the 226 gold
        self.assertIn("<outpost-fare-dive>", self.stdout)

    def test_the_resumed_process_does_not_stop_on_the_fare(self):
        reasons = [reason for _, reason, *_ in self.resumed]
        self.assertNotIn(STOP, reasons)
        self.assertTrue(self.resumed[-1][2])

    def test_the_recorded_home_page_offers_the_sweep_nothing(self):
        # Owner 2026-12-21 「自宅に換金アイテムが大量にあるのだから換金すればよいだろう」: the Home
        # (one stock in every town) is asked before survival stock and the dive
        # (home_cash_sale ``fare_remedy``).  On these boards it answers None: every row of the
        # recorded page is a keep (during the recovery the sweep needs one free slot; once the dive
        # holds the way home it reads the batch reserve of 5 again).  So the dive follows.
        from hengbot import home_cash_sale
        verdicts = self.with_home
        self.assertNotIn(STOP, [reason for _, reason, *_ in verdicts])
        self.assertTrue(verdicts[-1][2])
        policy, board = self.home_policy
        self.assertIsNone(home_cash_sale.fare_remedy(policy, board))
        self.assertFalse(policy._home_junk_sweep_capacity(board))

if __name__ == "__main__":
    unittest.main()
