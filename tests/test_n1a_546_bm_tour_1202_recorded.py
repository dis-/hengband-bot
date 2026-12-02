"""n1-a life-546: an optional Black Market potion is bought only up to the carry target plus one
more at Home, and the Home-first take stops at the carry target.

n1-a life-546 (Rogue Lv50) stopped on 2026-12-02 10:01:17 (build bot-06975e862, turn 11028648) on
loop-detected during the cross-town Black Market tour.  With 11 Potions of Resistance carried
(the pack keeps 10) and 270 at Home, each market's single Resistance potion was picked as the
optional buy (policy_shop ``_black_market_optional_purchase``, owner 2026-11-05); its Home-first
gate took one more from Home first (``_procurement_missing_amount`` answered 1 for a kind it did
not name, and the pack-keep cap let it through), and the overweight pack put the purchases back:
pP1 at 11027447, the buy at 11027532, pO1 at 11027615, the same in three towns.

The fix (optional_stock, supervisor 2026-12-02): the optional potion is bought only up to
``(carry target - carried) + (carry target - Home count)``; the Home-first take of a Resistance
potion asks the same carry target (no take with 10 or more carried).

Fixture ``n1a-546-bm-tour-1202`` (tests/extract_n1a_546_bm_tour_1202_fixture.py): the visit's
town-arrival checkpoint and the 456 journal rows the capture kept (replayed through the public
``choose_key`` as the soak CLI ran, posting the recorded keys), then the knowledge rows of the
capture's snapshot ring up to the churn and its two recorded Black Market pages (turns 11027363
and 11027532), each asked through ``choose_key``.  The decisions between the journal's end
(decision 1933) and those pages were not kept by the capture: the policy meets the pages with the
visit's state at decision 1933 and the later Home lists (DECLARED: not the recorded state of the
tour's later towns).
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

from hengbot import optional_stock
from hengbot.cli import _consume_response_sequence
from hengbot.model import SV_POTION_RESISTANCE, TVAL_POTION, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import EMERGENCY_POTION_CARRY_TARGET
from hengbot.policy_types import ProcurementHomeGate
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-bm-tour-1202"
BOARD_ROWS = (1497, 1509)


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


def resistance(items):
    return [item for item in items if item.tval == TVAL_POTION and item.sval == SV_POTION_RESISTANCE]


class BmTour546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = {}
        ring = [json.loads(line) for line in
                lzma.decompress((FIXTURE / "ring.jsonl.xz").read_bytes()).decode("utf-8").splitlines()]
        with TemporaryDirectory() as raw:
            scratch = Path(raw)
            driver = cli_driver(scratch)
            policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
            for recorded, supply in steps:
                board = supply()
                quiet(lambda: driver(policy, board, policy.choose_key(board)))
                post(policy, recorded["key"])
            pending = []
            for row in ring:
                pending.append(row["line"] + "\n")
                if row["ring_row"] not in BOARD_ROWS:
                    continue
                quiet(lambda: _consume_response_sequence(
                    pending, policy, lambda _key: True, policy._monrace_knowledge,
                    parse_snapshots=False, knowledge_ledger_path=scratch / "knowledge.jsonl"))
                pending = []
                board = parse_snapshot(json.loads(row["line"]), policy._monrace_knowledge)
                before = copy.deepcopy(policy)
                key = quiet(lambda: driver(policy, board, policy.choose_key(board)))
                cls.pages[row["ring_row"]] = (before, board, key, policy.last_reason,
                                              dict(policy._shop_selector_diagnostics))

    def test_the_pages_are_the_churn(self):
        for row in BOARD_ROWS:
            with self.subTest(row=row):
                before, board, _key, _reason, _diagnostics = self.pages[row]
                self.assertEqual(board.store.store_type, 6)
                self.assertTrue(resistance(board.store.items))
                carried = sum(item.count for item in resistance(board.inventory))
                self.assertGreaterEqual(carried, EMERGENCY_POTION_CARRY_TARGET + 1)
                self.assertGreater(sum(item.count for item in resistance(
                    before._home_knowledge_items)), 200)

    def test_no_resistance_potion_is_bought_past_the_allowance(self):
        for row in BOARD_ROWS:
            with self.subTest(row=row):
                before, board, key, reason, diagnostics = self.pages[row]
                ware = resistance(board.store.items)[0]
                self.assertEqual(optional_stock.purchase_allowance(before, board, ware), 0)
                self.assertIsNone(quiet(lambda: copy.deepcopy(before)._black_market_optional_purchase(board)))
                wanted = diagnostics.get("wanted_purchase") or {}
                self.assertNotEqual(wanted.get("letter"), ware.letter, (key, reason))
                self.assertFalse(key.startswith("p"), (key, reason))

    def test_the_home_first_take_stops_at_the_carry_target(self):
        before, board, _key, _reason, _diagnostics = self.pages[BOARD_ROWS[0]]
        ware = resistance(board.store.items)[0]
        policy = copy.deepcopy(before)
        candidate = policy._home_procurement_candidate(policy._procurement_class(ware))
        self.assertIsNotNone(candidate)
        self.assertEqual(policy._home_take_missing(board, candidate), 0)
        gate = quiet(lambda: policy._purchase_home_gate(board, ware))
        self.assertIsNot(gate, ProcurementHomeGate.HOME_FIRST)


if __name__ == "__main__":
    unittest.main()
