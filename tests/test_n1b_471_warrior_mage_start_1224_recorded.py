"""n1-b lives 468 and 471 (2026-12-23 17:57, 12-24 01:08): the newborn Warrior-Mage was refused Q34 and mined.

Every new life takes Q34 first (owner 2026-11-28 「Q34は開始直後に固定で受けるようにしていたものである。
基本的には受ける方が圧倒的に得である。」).  The Lv1 Amberite Warrior-Mage (class 6, 48 HP, one blow a turn,
3.36 expected damage an action at AC 40) bought the 20 torches of the plan and was then refused as
strategy-force on the DPS floor 8, which QUEST_34 lowers for the Rogue and the Magic-Eater only.  The
opening released it (quest_opening_readiness, "strategy-force:dps"); the ordinary fundraising spent the
rest on Treasure Detection, sent it to Yeek cave 1F at Lv1, and it died there (life-468, Lv1) and on 2F
after a trap door (life-471, Lv2).

Now QUEST_34 has the class's own numbers, derived in its notes from C:/hengband/src.  Each opening
visit is decided by the public choose_key of its restored checkpoint, as the soak CLI drives it.

Sources (server ~/hengbot-soak, sha256):
    n1-b/life-468/jsonlog/town-arrival/20261223-175747.041981915-turn1/policy.pkl
      809d2110679d99c872fe7bf065d20cfd6bef1e6a67c40876a76b3759c40893da
    n1-b/life-468/jsonlog/town-arrival/20261223-175747.041981915-turn1/journal.jsonl.gz
      6c41cdd5eab85a28c4900ed6f4c079126980e8c5f71c8d4c8f1ccfc06c83f3ae
    n1-b/life-468/jsonlog/town-arrival/20261223-175747.041981915-turn1/sidecars.json
      36d184638bab0d94d8e893386958d9b7a8bc364b00bf2cbcd6e52c190ec73b1c
    n1-b/life-471/jsonlog/town-arrival/20261224-010808.763294544-turn1/policy.pkl
      e9ca8254bf2e6a997cc7a8fef082a65fa3d9f02b78cdfe875358fa49b2f82f5f
    n1-b/life-471/jsonlog/town-arrival/20261224-010808.763294544-turn1/journal.jsonl.gz
      f6e0649a7d75ae4d5a573a78e6512dcc26c3ac7cd8e9df88b5388bed650633ad
    n1-b/life-471/jsonlog/town-arrival/20261224-010808.763294544-turn1/sidecars.json
      7096000db59a33d80dbce87e2905a68d7fab79b41c53ab7b82dd19ae5865f08b
"""
import tests  # noqa: F401 -- isolate runtime files before policy imports

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import quest_opening_readiness
from hengbot.policy import staged_prompt_chain_matches
from hengbot.quest_strategies import load_quest_strategies
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("fixtures")
FILE_STRATEGIES = load_quest_strategies(ROOT / "strategy" / "quests")
WARRIOR_MAGE = 6
REQUEST = "fixedquest:request:approach"


class WarriorMageStartTest(unittest.TestCase):
    def replay(self, life):
        """The opening visit with the strategies of the tree: (policy, board, key, row) of the first
        decision that differs from the recording."""
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        driver = cli_driver(Path(scratch.name))
        policy, _journal, steps = load(
            FIXTURES / f"n1b-{life}-warrior-mage-start-1224", Path(scratch.name) / "visit", driver=driver)
        # A new process reads strategy/quests again (cli); the checkpoint holds the old.
        policy._quest_strategies = FILE_STRATEGIES
        for recorded, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            if (key or None, policy.last_reason) != (recorded["key"] or None, recorded["reason"]):
                return policy, board, key, recorded["row"]
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        self.fail("no decision differs from the recording")

    def assert_opening_holds(self, policy, board):
        self.assertEqual(board.player.class_id, WARRIOR_MAGE)
        self.assertEqual((board.player.level, board.player.max_hp), (1, 48))
        self.assertEqual(policy._fixed_quest_readiness["quest_id"], 34)
        self.assertIs(policy._fixed_quest_readiness["verdict"], True)
        self.assertTrue(policy._opening_q34_active(board))
        self.assertIsNone(getattr(policy, quest_opening_readiness.RELEASED, None))

    def test_life_468_walks_to_the_request_with_its_torches(self):
        policy, board, _key, row = self.replay("468")
        # The recorded row 28 went on to the Alchemist for eight Treasure Detection.
        self.assertEqual(row, 28)
        self.assertEqual(policy.last_reason, REQUEST)
        self.assertEqual(board.player.gold, 164)
        self.assert_opening_holds(policy, board)

    def test_life_471_does_not_shop_for_a_mining_run(self):
        policy, board, _key, row = self.replay("471")
        # The recorded row 11 travelled to the Alchemist and spent the last 176 gold there.
        self.assertEqual(row, 11)
        self.assertEqual(board.player.gold, 176)
        self.assertNotEqual(policy.last_reason, "shop:travel")
        self.assert_opening_holds(policy, board)


if __name__ == "__main__":
    unittest.main()
