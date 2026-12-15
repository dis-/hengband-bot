"""The weight question has one answer: the kit the relief keeps is the kit an acquisition may add
(n1-a life-547, review 2026-12-15).

n1-a life-547 2026-12-15 13:11 walked Yeek 1F with Treasure Detection and no digger: the weight
relief (policy_home ``_weight_deposit_holds``) held the Home's shovel as the open set's kit, while
the take of it (policy_supply ``_home_take_composable``) read the raw limit privately and refused
it at 174.8 lb of a 175.0 lb limit.  20e43d3f88 patched the mining kit alone; the same split held
for every kit the relief keeps as ``required-supply:`` (the Identify staff, Word of Recall, Cure
Critical Wounds, food...).  Now pack_weight_answer answers both: ``weight_kit_categories`` names the
kit, and ``weight_addition_admitted`` weighs the kit by the relief's ladder
(overweight_departure ``addition_departs``) in town, anything else by the raw limit.

The board: the recorded town board of the same life on the same morning (fixture
``town-stops-1215-rebuy``, response line 61, 05:25: outside after the Weaponsmith sale, a
``prepare`` set open, 174.8 lb of a 175.0 lb limit), unmodified, read by a fresh production policy
primed with every recorded knowledge line (as tests/test_n1a_547_sold_ammo_pickup_1215_recorded.py
builds it).  The items asked about are the board's own carried stacks, asked as Home stacks of the
same kind.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import overweight_departure, spare_gear
from hengbot.cli import _consume_response_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import weight_halt_lint  # noqa: E402

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1215-rebuy"
BOARDS = ("player_turn", "store")
OUTSIDE = 61  # recorded: outside after the Weaponsmith sale, the prepare set open
SHOP_PAGE = 60
RESPONSES = json.loads(lzma.decompress((FIXTURE / "responses.json.xz").read_bytes()).decode())
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

def _board(line):
    return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

class WeightAnswer547Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        policy.prime(_board(SHOP_PAGE))
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        board = policy.with_known_skill_exp(_board(OUTSIDE))
        policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
        self.policy, self.board = policy, board

    def test_the_kit_the_relief_keeps_is_a_take_the_visit_composes(self):
        """Unfixed: the kit's take is False (it read the raw limit while the relief held the kind).
        A stack no kit names is still weighed by the raw limit."""
        policy, board = self.policy, self.board
        self.assertTrue(board.in_town)
        self.assertEqual((policy._inventory_weight(board), policy._inventory_weight_limit(board)),
                         (1748, 1750))
        _deposits, holds = policy._weight_deposit_holds(board, assume_overweight=True)
        kit = next(item for item in board.inventory
                   if (holds.get(item.slot) or "").startswith("required-supply:")
                   and not spare_gear.mining_kit_piece(policy, board, item))
        # The raw limit refuses it; the relief's ladder departs with it, no speed lost.
        self.assertGreater(1748 + kit.weight, 1750)
        self.assertLessEqual(1748 + kit.weight, overweight_departure.tolerated_weight(1750))
        self.assertTrue(policy._home_take_composable(board, kit), kit.name)
        plain = [item for item in board.inventory
                 if not (holds.get(item.slot) or "").startswith("required-supply:")
                 and not policy._cross_town_item_categories(item)
                 and not spare_gear.mining_kit_piece(policy, board, item)
                 and 1748 + item.weight > 1750]
        self.assertTrue(plain)
        for item in plain:
            self.assertFalse(policy._home_take_composable(board, item), item.name)


class WeightLimitReadLintTest(unittest.TestCase):
    def test_the_bot_reads_the_limit_only_where_registered(self):
        self.assertEqual(weight_halt_lint.limit_read_findings(), [])

    def test_a_private_weight_answer_is_rejected(self):
        mutant = '''
class HomeMixin:
    def _take_fits(self, snapshot, item):
        return self._inventory_weight(snapshot) + item.weight <= self._inventory_weight_limit(snapshot)
    def _kit(self, snapshot, item):
        return spare_gear.mining_kit_piece(self, snapshot, item)
def outer(policy, snapshot):
    def inner():
        return policy._weight_deposit_limit(snapshot)
    return inner
'''
        self.assertEqual(weight_halt_lint.limit_read_sites(mutant, "policy_mutant.py"),
                         ["policy_mutant.py:HomeMixin._take_fits",
                          "policy_mutant.py:HomeMixin._kit",
                          "policy_mutant.py:outer.inner"])
        self.assertEqual(weight_halt_lint.limit_read_sites(mutant, "pack_weight_answer.py"), [])

    def test_a_registered_site_that_is_gone_is_reported(self):
        sites = dict(weight_halt_lint.LIMIT_READ_SITES, **{"policy_home.py:HomeMixin._gone": "x"})
        self.assertEqual(weight_halt_lint.limit_read_findings(sites=sites),
                         ["policy_home.py:HomeMixin._gone: registered in LIMIT_READ_SITES but "
                          "reads no limit; remove the entry"])

if __name__ == "__main__":
    unittest.main()
