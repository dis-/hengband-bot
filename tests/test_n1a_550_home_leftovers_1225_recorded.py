"""Used-up things are not Home stock (coordinator 2026-12-25 D3, n1-a life-550).

Recorded board: home_hoard_1225_board (Lv50, the worn ★運命のオーブ burns no fuel, quest 34
finished).  On main the plain torches read fate ``home`` (no slot ranks a light), the {Q34} pieces
were kept as ``quest-tagged`` ten days after the quest, and the defective artifact (0d0) was
protected as an artifact.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import item_fate, item_need
from hengbot.equipment_optimizer import q34_item_tagged
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from home_hoard_1225_board import recorded_home
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore


class N1a550HomeLeftovers1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder = TemporaryDirectory()
        cls.policy, cls.board = recorded_home(Path(cls.holder.name))
        cls.home = cls.policy._home_knowledge_items

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def fate(self, item):
        return item_fate.fate(self.policy, self.board, item, "home")

    def test_plain_torches_beside_a_permanent_light(self):
        torches = [item for item in self.home if item.is_torch and not item.is_ego]
        self.assertGreaterEqual(sum(item.count for item in torches), 14)
        # A torch inscribed ``@v0=g`` (a command binding) cannot be tagged for a sale and stays
        # (n1-a life-550 2026-12-26, test_home_hoard_sale_loop_1226_recorded).
        bound = [item for item in torches if "@" in item.inscription]
        self.assertTrue(bound)
        self.assertEqual({self.fate(item) for item in bound}, {item_fate.HOME})
        self.assertEqual({self.fate(item) for item in torches if item not in bound}, {item_fate.SELL})

    def test_pieces_tagged_for_the_finished_quest(self):
        tagged = [item for item in self.home if q34_item_tagged(item)]
        self.assertEqual(len(tagged), 2)
        self.assertEqual(self.board.quests[34].status, 4)
        for item in tagged:
            self.assertNotEqual(item_need.keep_reason(self.policy, self.board, item), "quest-tagged")
            self.assertNotEqual(self.fate(item), item_fate.HOME, item.name)

    def test_defective_artifact(self):
        broken = [item for item in self.home if item.is_artifact and item.is_broken]
        # ☆(不良品)カマイタチ (0d0) and the valueless ★Ｔシャツ: no store buys either.
        self.assertEqual(len(broken), 2)
        self.assertEqual({self.fate(item) for item in broken}, {item_fate.DROP})


class N1a550TorchTakesTheErrand1222Test(unittest.TestCase):
    """The 06:15 visit of 2026-12-22 (fixture n1a-550-packfull-1222, rows 0..11 as recorded): the Home
    full, the pack at its reserve floor, a catalogue take filed that cannot be done.  The relief
    chooses a torch; the undoable take gives the one Home errand up (home_identification
    ``_relief_ware_waits``), so the entrance takes the torch instead of answering
    home:atomic-withdraw-target-unobserved."""

    def test_entrance_takes_the_torch(self):
        fixture = Path(__file__).with_name("fixtures") / "n1a-550-packfull-1222"
        with (TemporaryDirectory() as holder,
              mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: holder})):
            visit = Path(holder) / "town-arrival"
            visit.mkdir()
            for name in (POLICY_FILE, JOURNAL_FILE):
                stored = "policy.pkl.xz" if name == POLICY_FILE else "journal.jsonl.xz"
                data = lzma.decompress((fixture / stored).read_bytes())
                (visit / name).write_bytes(data if name == POLICY_FILE else gzip.compress(data))
            runtime = Path(holder) / "runtime"
            runtime.mkdir()
            policy = restore(visit, runtime)
            adopt_calibration(policy, fixture / "_character_calibration_path", runtime)
            policy._in_store_ops_enabled = True
            driver = cli_driver(runtime)
            keys = []
            for recorded, supply in decisions(policy, visit, runtime):
                board = supply()
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                keys.append((recorded["key"], key))
                if len(keys) == 12:
                    break
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
            self.assertEqual([got for _, got in keys[:11]], [was for was, _ in keys[:11]])
            self.assertEqual(policy.last_reason, "home-errand:atomic-withdraw:full-home-sale")
            taken = next(item for item in policy._home_knowledge_items
                         if policy._item_signature(item) == policy._home_errand.request.signature)
            self.assertTrue(taken.is_torch and not taken.is_ego)


if __name__ == "__main__":
    unittest.main()
