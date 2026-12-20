"""The town end's forced departure takes the Tower trip for a carried empty Staff of *Destruction*
before it reads the recall (n1-a life-546, 2026-12-13).

Owner 2026-11-28, verbatim: 「盗賊が破壊の杖をチャージして使い回せるようにして」 (destruction_means, the
recharge section; wand_tower_recharge).  Owner 2026-12-11: with no staff the town tours the Black
Markets and buys one first (bm_tour; tests/test_n1a_546_staff_acquire_1211_recorded.py).

Recorded (tests/extract_n1a_546_empty_staff_recharge_1213_fixture.py,
``n1a-546-empty-staff-recharge-1213``): the town-arrival checkpoint of 2026-12-13 06:04:22 (turn
20027051, town 3, Amberite Rogue Lv50, 16,236,599 gold, build bot-f633996d5), back from the
Mountain 45F by recall (pack-full, 23 of 23).  The Staff of *Destruction* bought on 12-11 was
spent at Angband 52F/56F (``emergency-destruction-means-spent``) and is carried with 0 charges.
On every board of the visit destruction_means answers the trip planned: the staff at 97.6% (device
skill 135), wanted 5 uses (Mountain 45F, DESTRUCTION_USES_PER_STEP), owned 0, ``carried_refill``
5, the trip possible (Morivant unlocked, protocol 4) and spare (reserve 3,363 + the Tower's 4,050).
Row 34 still read the recall (``rlj``, ``town:repetition-depart:recall``): the town end commits a
forced departure (policy_town ``force_visit_departure``), whose read in ``_town_blocked_key``
asked the Black Market tour (2026-12-10) but never ``wand_tower_recharge.town_key``, which only the
ordinary read point (``_town_special_key``) asks.  Every one of the 12 returns of 05:25-06:05 left
that way.

DECLARED CONSTRUCTED (pin b): from ``READ_ROW`` the visit is simulated (the 12-12 every-visit
test's ``RestVisit``): an inn trip lands on the other towns' first boards recorded on 2026-12-12
(tests/fixtures/n1a-546-every-visit-1212, Morivant is town 2) for 500 gold, the Tower's
recharge-all fills the carried staff (morivant_tower ``charges_after_recharge``) at 750 gold a
charge; shop pages are the recorded ones, the Home's ``~9`` list is the policy's Home catalogue.
(pin c) the read board's gold lowered so the trip is not spare (wand_tower_recharge ``spare``);
the departure then zaps the carried Rod of Recall (``DEPARTURE``, n1a-550-town-end-1220).

Pins: (a) on the recorded read board the forced departure takes the inn to Morivant
(``town:wand-recharge:travel``) instead of the recall; (b) the simulated visit recharges the staff
at the Tower, and afterwards the staff is the *Destruction* means, Angband's landing qualifies, the
Mountain is dropped and the recall goes to Angband; (c) with the trip not spare the read is the
recorded one.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import test_n1a_546_staff_acquire_1211_recorded as staff_visit
from hengbot import (alternate_lease, destruction_means, destruction_use, item_fate,
                     morivant_tower, wand_tower_recharge)
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import DUNGEON_ANGBAND, parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import MORIVANT_TOWN_ID, TOWN_TELEPORT_COST
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import UnknownKey, post
from test_n1a_546_food_slots_1212_recorded import post as post_recorded
from test_n1a_546_surplus_every_visit_1212_recorded import RestVisit

FIXTURES = Path(__file__).with_name("fixtures")
FIXTURE = FIXTURES / "n1a-546-empty-staff-recharge-1213"
OTHER_TOWNS = FIXTURES / "n1a-546-every-visit-1212"
READ_ROW = 34
READ = ("rlj", "town:repetition-depart:recall")
# The same departure since n1a-550-town-end-1220: the repetition rung reads Recall with the
# ordinary read point's device (policy ``_town_recall_device``), the carried Rod of Recall (m)
# before the scroll (l) the record read.
DEPARTURE = ("zmj", "town:repetition-depart:recall")
MOUNTAIN = 14
LIMIT = 300


def staves(board):
    return [(item.count, item.charges) for item in board.inventory
            if destruction_means.is_staff(item)]


def _replay(root):
    """(policy before the read row, journal, read board, mismatching rows): rows 0-33 decided
    through ``choose_key`` posting the recorded keys, as the live CLI ran."""
    driver = cli_driver(root)
    with contextlib.redirect_stdout(io.StringIO()):
        policy, journal, steps = load(FIXTURE, root, driver=driver)
        mismatches = []
        for row, (recorded, supply) in enumerate(steps[:READ_ROW]):
            key = policy.choose_key(supply())
            if (key, policy.last_reason) != (recorded["key"], recorded["reason"]):
                mismatches.append(row)
            post_recorded(policy, recorded["key"])
        board = steps[READ_ROW][1]()
    return policy, journal, board, mismatches, driver


def _simulate(policy, journal, board, driver, root):
    """Run the town on from the read board (module docstring, pin b)."""
    policy._home_disposal.history_path.unlink(missing_ok=True)
    boards = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()))
    others = json.loads(lzma.decompress((OTHER_TOWNS / "boards.json.xz").read_bytes()))
    raw = json.loads(journal[READ_ROW]["line"])
    town_id = policy._effective_town_id(board)
    shelf = [staff_visit.raw_item(item) for item in policy._home_knowledge_items]
    answer = copy.deepcopy(raw)
    answer.update({"type": "knowledge",
                   "knowledge": {"category": "home", "menu_key": "9", "items": shelf}})
    prices = {}
    for item in [*policy._home_knowledge_items, *board.inventory]:
        prices.setdefault((item.tval, item.sval), item_fate.sale_value(policy, item))
    town = RestVisit(
        policy, raw, pages=boards["pages"][str(town_id)], shelf=shelf, home_answer=answer,
        driver=driver, scratch=root, towns={**others["towns"], **boards["towns"]},
        town_pages={**others["pages"], **boards["pages"]},
        sale_price=lambda item: prices.get((item["tval"], item["sval"]), 100))
    town.capacity = len(town.shelf)
    reasons, after = [], []
    with contextlib.redirect_stdout(io.StringIO()):
        for _ in range(LIMIT):
            board, key = town.decide()
            reasons.append(policy.last_reason)
            if ("recharge",) in town.events:
                after.append(dict(
                    reason=policy.last_reason, town=policy._effective_town_id(board),
                    staves=staves(board), holds=destruction_use.holds_means(policy, board),
                    qualifies=alternate_lease.angband_qualifies(policy, board),
                    alternate=policy._alternate_dungeon))
            if (policy.last_reason.startswith(("town:blocked:", "town:wait-recall"))
                    or town.raw["player"]["recalling"]):
                break
            if not key:
                continue
            try:
                following = town.reply(key)
            except UnknownKey:
                break
            post(policy, key)
            town.raw = following
            if key.startswith("~9"):
                town.consume_home_answer()
    recall = policy._town_recall_destination(board)
    return dict(reasons=reasons, events=list(town.events), after=after, last=board,
                recall=recall, recalling=town.raw["player"]["recalling"])


class EmptyStaffRecharge546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        policy, cls.journal, cls.read_board, cls.mismatches, driver = _replay(root)
        cls.checkpoint = checkpoint_bytes(policy)
        cls.visit = _simulate(policy, cls.journal, cls.read_board, driver, root)

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def decide(self, policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return key, policy.last_reason

    def test_the_visit_replays_to_the_forced_read(self):
        self.assertEqual(self.mismatches, [])
        self.assertEqual((self.journal[READ_ROW]["key"], self.journal[READ_ROW]["reason"]), READ)
        policy, board = self.restored(), self.read_board
        self.assertEqual(staves(board), [(1, 0)])
        self.assertEqual(policy._alternate_dungeon, MOUNTAIN)
        means = destruction_means.Means(policy, board)
        self.assertEqual((means.wanted_uses, means.owned_staff_charges, means.recharge_short,
                          means.carried_refill), (5, 0, 5, 5))
        self.assertTrue(means.recharge_planned)
        self.assertFalse(destruction_use.holds_means(policy, board))

    # (a) ------------------------------------------------------------------------------------
    def test_the_forced_departure_takes_the_inn_to_the_tower(self):
        policy, board = self.restored(), self.read_board
        key, reason = self.decide(policy, board)
        self.assertEqual(policy._town_blocked_reason, "repetition")
        self.assertTrue(policy._visit_departure_committed)
        self.assertEqual(reason, wand_tower_recharge.TRAVEL_REASON)
        self.assertNotIn((key, reason), (READ, DEPARTURE))
        record = wand_tower_recharge.state(policy)
        self.assertEqual((record.origin, record.travelled), (policy._effective_town_id(board), True))

    # (b) ------------------------------------------------------------------------------------
    def test_the_tower_recharges_the_staff(self):
        events = self.visit["events"]
        self.assertIn(("inn", MORIVANT_TOWN_ID), events, self.visit["reasons"][-12:])
        self.assertIn(("recharge",), events, self.visit["reasons"][-12:])
        self.assertLess(events.index(("inn", MORIVANT_TOWN_ID)), events.index(("recharge",)))
        self.assertIn(wand_tower_recharge.RECHARGE_REASON, self.visit["reasons"])

    def test_after_the_recharge_the_recall_goes_to_angband(self):
        after = self.visit["after"]
        self.assertTrue(after, self.visit["reasons"][-12:])
        last = after[-1]
        self.assertEqual(last["staves"], [(1, morivant_tower.charges_after_recharge(
            next(item for item in self.read_board.inventory
                 if destruction_means.is_staff(item))))])
        self.assertEqual(last["staves"], [(1, 5)])
        self.assertTrue(last["holds"], last)
        self.assertTrue(last["qualifies"], last)
        self.assertIsNone(last["alternate"], last)
        self.assertTrue(self.visit["recalling"], self.visit["reasons"][-12:])
        self.assertEqual(self.visit["recall"][1], DUNGEON_ANGBAND, self.visit["recall"])
        self.assertFalse(any(reason.startswith("town:blocked:") for reason in self.visit["reasons"]))

    # (c) ------------------------------------------------------------------------------------
    def test_without_spare_gold_the_read_is_the_recorded_one(self):
        policy = self.restored()
        raw = json.loads(self.journal[READ_ROW]["line"])
        board = parse_snapshot(raw, policy._monrace_knowledge)
        reserve = policy._full_departure_resupply_reserve(board)
        # DECLARED CONSTRUCTED: one gold short of the trip's margin (wand_tower_recharge ``spare``).
        raw["player"]["gold"] = (reserve + morivant_tower.recharge_cost(board)
                                 + 2 * TOWN_TELEPORT_COST - 1)
        board = parse_snapshot(raw, policy._monrace_knowledge)
        self.assertFalse(wand_tower_recharge.staff_trip_spare(policy, board, 0))
        self.assertFalse(destruction_means.Means(policy, board).recharge_planned)
        self.assertEqual(self.decide(policy, board), DEPARTURE)
        self.assertFalse(wand_tower_recharge.state(policy).travelled)


if __name__ == "__main__":
    unittest.main()
