"""The town end's stop on the target's abilities alone goes to the deepest dungeon the character
may enter (n1-a life-550, 2026-12-19 18:55:00, town:blocked:survival:depth_abilities).

Recorded (tests/extract_n1a_550_depth_abilities_1219_fixture.py, ``n1a-550-depth-abilities-1219``):
the stop board of n1-a life-550 (Amberite Chaos Warrior Lv46, HP 1001, 19,344 gold, build
bot-4d5ffe6e4), back in town from the Dark cave 71F.  The town end's dive (town_end_dive) was
settled on the first town board back, so the target was Angband again, its 90F recall refused for
shard resistance (owner 2026-11-28, no 80F+ without it).  ``town_end_key`` was asked before the
rescues, beside the Identify staff (0 of 20 charges) and the weight (1829 of 1650), survival leaves
not waivable then, and declined.  The weight's relief gave way
(``<overweight-departure-waived> cause=town-end-relief-spent``), the Identify staff departs when
spent, and the spent verdict named depth_abilities alone: the stop.  Every earlier visit since
16:52 had gone to the Dark cave (59 ``<town-end-dive>`` lines in the capture's stdout).

Pins (owner 2026-11-02 / 2026-11-30 「出発する、止まらない」, coordinator 2026-12-18 town_end_dive):
(a) the stop is not the answer while a dungeon whose gate is met exists: the Dark cave 71F, no
ability missing there, recalled to that dungeon (not Angband 90F); (b) the next board departs
without the Identify staff (verdict ``waive``); (c) with no legal destination the stop stays.

DECLARED RECONSTRUCTED: a fresh production policy primed on the recorded board, its target set to
Angband (the live target, ``over_extension.target_dungeon_id`` 1 in decision 51315), and the
weight's give-way of the visit (forced, the live cause) applied before the town end, and the
visit's settled shopping (the procurement progress) and its spent rescues answering nothing, because the capture's
earlier boards of the visit are not a replayable checkpoint.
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

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-depth-abilities-1219"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = json.loads(lzma.decompress((FIXTURE / "stop.json.xz").read_bytes()).decode("utf-8"))
ANGBAND = 1
DARK_CAVE = 19
DARK_CAVE_LANDING = 71


class N1a550DepthAbilities1219Test(unittest.TestCase):
    def fresh(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        # The visit's shops were settled and its rescues spent before the stop board (18:54:51-54:
        # policy:none-store-exit and two shop:in-store-done, then the weight's give-way); a fresh
        # policy would walk to the shops again first.
        for patcher in (mock.patch.object(type(policy), "_town_procurement_progress_key",
                                          return_value=None),
                        mock.patch.object(town_terminal, "rescue_key", return_value=None)):
            patcher.start()
            self.addCleanup(patcher.stop)
        board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        with redirect_stdout(io.StringIO()):
            policy.prime(parse_snapshot(copy.deepcopy(STOP), MONRACE))
            policy._target_dungeon_id = ANGBAND
            self.assertTrue(overweight_departure.give_way(
                policy, board, "town-end-relief-spent", force=True))
        return policy, board

    def test_record(self):
        policy, board = self.fresh()
        self.assertTrue(board.in_town)
        self.assertEqual(board.player.gold, 19_344)
        self.assertIn("resist_shard", policy._missing_required_abilities(board, 90, owned=True))
        self.assertFalse(town_end_dive.held(policy))

    def test_the_town_end_departs_to_the_deepest_legal_dungeon(self):
        policy, board = self.fresh()
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            key = town_terminal.town_end_key(policy, board)
        # Before: '5' under town:blocked:survival:depth_abilities.
        self.assertEqual((key, policy.last_reason), (WAIT_KEY, town_end_dive.TOWN_REASON))
        self.assertIsNone(policy._town_blocked_reason)
        self.assertIn("<town-end-dive> refused=1@90 dungeon=19", stdout.getvalue())
        self.assertEqual(policy._target_dungeon_id, DARK_CAVE)
        self.assertEqual(policy._town_recall_destination(board), ("alt-dungeon", DARK_CAVE))
        landing = policy._dungeon_entry_depth(board, DARK_CAVE, via_recall=True)
        self.assertEqual(landing, DARK_CAVE_LANDING)
        self.assertFalse(policy._missing_required_abilities(board, landing, owned=True))
        # The next board's town end no longer names the target's abilities: what is left
        # (the Identify staff, the pack slots, the Home catalogue) departs when spent.
        with redirect_stdout(io.StringIO()):
            material = town_terminal.gather_town_end(policy, board)
        self.assertNotIn("depth_abilities", (*material.survival_unmet, *material.unmet))
        self.assertTrue(set(material.survival_unmet + material.unmet)
                        <= set(material.departs_when_spent))

    def test_no_legal_destination_keeps_the_stop(self):
        policy, board = self.fresh()
        with mock.patch.object(type(policy), "_pick_alternate_dungeon", return_value=None), \
                redirect_stdout(io.StringIO()):
            key = town_terminal.town_end_key(policy, board)
        self.assertEqual(policy._town_blocked_reason, "survival:depth_abilities")
        self.assertNotEqual(policy.last_reason, town_end_dive.TOWN_REASON)
        self.assertIsNotNone(key)


if __name__ == "__main__":
    unittest.main()
