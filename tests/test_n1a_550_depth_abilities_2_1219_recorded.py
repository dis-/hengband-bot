"""No town-end stop while a legal destination exists and the rest of its leaves are ones a
departure leaves without (n1-a life-550, 2026-12-19 22:10:42, town:blocked:survival:depth_abilities).

Recorded (tests/extract_n1a_550_depth_abilities_2_1219_fixture.py, ``n1a-550-depth-abilities-2-1219``):
the last town boards of n1-a life-550's visit (Amberite Chaos Warrior Lv46, 1,800 gold, 2115 of a
1550 lb limit with strength drained, pack 23 of 23, build bot-c7136d9ee), back from the Dark cave
71F with the target Angband 90F again (shard resistance missing, owner 2026-11-28).  In order, as
live: the Identify staff stock-out exit opened a 1F set (gold short, decision 32903), the town end
adopted it (decision 32913, ``<town-end-mining-adopt> mode=prepare
unmet=depth_abilities,inventory_weight_ready``), closed it on the next board on the same pack, gear
and purse, and the spent verdict named depth_abilities and inventory_weight_ready: the stop
(decision 32914).  The first fix (town_end_dive ``spent_key``) asked only when the stop's leaves
were the abilities alone; the weight beside them, whose relief ladder runs only for a stop named on
the weight, kept it from answering.

Pins (owner 2026-11-02 / 2026-11-30 「出発する、止まらない」, 2026-11-27 the forced give-way with nothing
to shed; coordinator 2026-12-19 n1a-depth-abilities-2-1219): (a) the stop board answers the deepest
legal dungeon (nothing missing at its landing; see GIVEN_WAY_PICK) once the weight's ladder settles the
weight (its key first, else the give-way), and
the visit's next town end names no stop; (b) with no legal destination the stop stays and the
weight is not given way.

DECLARED RECONSTRUCTED (the capture has no town-arrival checkpoint, so the visit is replayed from
the stock-out board on): a fresh production policy primed on the stock-out board, its target set
to Angband (the live target: ``target_dungeon_id`` 1 in decisions 32903-32914, asserted from the
fixture); the visit's settled shopping (the procurement progress) and its rescues give no key, as
live (the visit's stdout has no ``<departure-rescue>`` line, its last shop pages were
observe-and-leave and none-store-exit).  The fallback-exhausted step-off (decision 32909) and the
store pages between the boards are not replayed.
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure, town_end_dive, town_terminal
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import WAIT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-depth-abilities-2-1219"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _row(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


STOCKOUT, ADOPT, STOP = _row("stockout.json.xz"), _row("adopt.json.xz"), _row("stop.json.xz")
DECISIONS = {row["sequence"]: row for row in _row("decisions.json.xz")}
ANGBAND = 1
# The fresh policy has not browsed the realm books, so it counts no *Destruction* cast and refuses
# the Dark cave 71F for "destruction" (depth-gate:destination-71:missing-destruction); the live
# policy, which cast it (emergency:destruction:realm-spell), went to the Dark cave 71F on the four
# visits before.  The pick for this policy is dungeon 3 at 23F, nothing missing there (DECLARED).
GIVEN_WAY_PICK = 3
GIVEN_WAY_LANDING = 23


class N1a550DepthAbilities2Test(unittest.TestCase):
    def visit(self):
        """The policy after the stock-out exit and the adoption, as live: (policy, stdout)."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        for patcher in (mock.patch.object(type(policy), "_town_procurement_progress_key",
                                          return_value=None),
                        mock.patch.object(town_terminal, "rescue_key", return_value=None)):
            patcher.start()
            self.addCleanup(patcher.stop)
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(STOCKOUT), MONRACE))
        policy._target_dungeon_id = ANGBAND
        board = parse_snapshot(copy.deepcopy(STOCKOUT), MONRACE)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(policy._identify_staff_stockout_key(board), WAIT_KEY)
        self.assertEqual(policy.last_reason, "town:identify-staff-stockout-mining")
        self.assertEqual(policy._fundraising_mode, "prepare")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            key = town_terminal.town_end_key(policy, parse_snapshot(copy.deepcopy(ADOPT), MONRACE))
        live = DECISIONS[32913]
        self.assertEqual((key, policy.last_reason), (live["key"], live["reason"]))
        self.assertIn("<town-end-mining-adopt> mode=prepare unmet=depth_abilities,inventory_weight_ready",
                      stdout.getvalue())
        return policy, stdout

    def test_record(self):
        self.assertEqual({row["target_dungeon_id"] for row in DECISIONS.values()}, {ANGBAND})
        self.assertEqual({row["gold"] for row in DECISIONS.values()}, {1800})
        self.assertEqual(DECISIONS[32914]["reason"], "town:blocked:survival:depth_abilities")
        policy, _stdout = self.visit()
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        self.assertTrue(town_end_dive.gold_short(policy, board))
        self.assertEqual((policy._inventory_weight(board), policy._inventory_weight_limit(board)),
                         (2115, 1550))
        self.assertFalse(overweight_departure.tolerated(policy, board))
        self.assertIn("resist_shard", policy._missing_required_abilities(board, 90, owned=True))

    def test_the_stop_board_asks_the_weight_relief_first(self):
        policy, stdout = self.visit()
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        with redirect_stdout(stdout):
            key = town_terminal.town_end_key(policy, board)
        # Before: '5' under town:blocked:survival:depth_abilities (decision 32914).  The weight's
        # ladder answers first; its route here is Home's list (the capture has none, so the
        # fresh policy asks for it), live it was the sale or the give-way over the 240-item Home.
        self.assertTrue(key)
        self.assertIsNone(policy._town_blocked_reason)
        self.assertFalse(str(policy.last_reason).startswith("town:blocked"), policy.last_reason)
        self.assertIn("<town-end-mining-close> mode=prepare", stdout.getvalue())

    def test_the_stop_board_departs_to_the_deepest_legal_dungeon(self):
        policy, stdout = self.visit()
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        # DECLARED CONSTRUCTED: the weight's sale has nothing left to shed (relief_spent_key gives
        # no key, ``sheddable`` False), so the ladder gives way by force (owner 2026-11-27); the
        # Home list the sale reads is not in the capture.  With something left to shed and no
        # sale composing, the weight keeps its own halt (blocked_relief's rule, unchanged).
        with mock.patch.object(overweight_departure, "relief_spent_key", return_value=None), \
                mock.patch.object(overweight_departure, "sheddable", return_value=False), \
                redirect_stdout(stdout):
            key = town_terminal.town_end_key(policy, board)
        # Before: '5' under town:blocked:survival:depth_abilities (decision 32914).
        self.assertEqual((key, policy.last_reason), (WAIT_KEY, town_end_dive.TOWN_REASON))
        self.assertIsNone(policy._town_blocked_reason)
        self.assertIn("<town-end-mining-close> mode=prepare", stdout.getvalue())
        self.assertIn("<overweight-departure-waived> cause=town-end-weight-leaf", stdout.getvalue())
        # The deepest enterable dungeon _pick_alternate_dungeon answers (GIVEN_WAY_PICK).
        self.assertIn(f"<town-end-dive> refused=1@90 dungeon={GIVEN_WAY_PICK}", stdout.getvalue())
        self.assertEqual(policy._town_recall_destination(board), ("alt-dungeon", GIVEN_WAY_PICK))
        landing = policy._dungeon_entry_depth(board, GIVEN_WAY_PICK, via_recall=True)
        self.assertEqual(landing, GIVEN_WAY_LANDING)
        self.assertFalse(policy._missing_required_abilities(board, landing, owned=True))
        # The visit's next town end: the abilities and the weight are met (the held dive, the
        # waiver), what is left departs when spent.  (The same recorded board decided again is
        # town:blocked:repetition, the loop guard of an unchanged board, so it is not decided.)
        with redirect_stdout(io.StringIO()):
            material = town_terminal.gather_town_end(policy, board)
        leaves = (*material.survival_unmet, *material.unmet)
        self.assertNotIn("depth_abilities", leaves)
        self.assertNotIn(overweight_departure.WEIGHT_LEAF, leaves)
        self.assertTrue(set(leaves) <= set(material.departs_when_spent), leaves)

    def test_no_legal_destination_keeps_the_stop_and_the_load(self):
        policy, _stdout = self.visit()
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        stdout = io.StringIO()
        with mock.patch.object(type(policy), "_pick_alternate_dungeon", return_value=None), \
                redirect_stdout(stdout):
            town_terminal.town_end_key(policy, board)
        self.assertEqual(policy._town_blocked_reason, "survival:depth_abilities")
        self.assertNotIn("<overweight-departure-waived>", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
