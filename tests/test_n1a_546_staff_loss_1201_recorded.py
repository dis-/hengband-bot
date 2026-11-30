"""n1-a life-546: the Staves of *Destruction* it sold and the ones fire and acid destroyed.

Owner 2026-12-01, verbatim: 「n1-a 破壊の杖を何本失ったか数えて、破壊の杖を守るような動きを入れる
必要がある」.  The count (the life's 124 snapshot archives): 30 bought for 2,313,988 gold, 6 picked
up, 15 sold empty by the bot, 19 destroyed in the pack (never_dispose, destruction_staff_guard).

Fixture ``n1a-546-staff-loss-1201/boards.jsonl.gz``: three recorded boards (the snapshot archives
of the soak server, one line each, unchanged):

- 9745769, テルモラ's Magic shop (store 5), 2026-12-01 ~03:3x: the pack's 2 empty staves
  (``p``, 「*破壊*の杖 (2x 0回分) {@0}」), sold on the next board for 13,500
  (「2本の *破壊*の杖 (2x 0回分) {@0}を $13500で売却しました。」); 89,283 and 86,603 gold went on the
  next two staves (9826528, 9942873).
- 9995433, Angband 77F: a charged staff (5 charges), 12 Potions of Resistance, the equipment's acid
  resistance, no opposition; the awake バイル・ワイアーム (BR_ACID) in view.  On 9995434 its acid
  breath destroyed the staff (「*破壊*の杖 (5回分)(r)が壊れてしまった！」); 97,582 gold bought the next.
- 9713262, Angband 72F: two staves (3 charges each), 10 Potions of Resistance; the awake
  アーチ=ヴァイル (BA_FIRE) in view.  On 9713265 its fire ball destroyed one staff.

The recorded boards go through the public parse and the rungs the decision asks (the sale finders
of the Magic shop page; the floor-avoidance layer's ``oppose_key``).  The policy is a fresh one
(no checkpoint of these visits survives: the decision log keeps 2.5 hours).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import destruction_staff_guard, never_dispose
from hengbot.item_reservation import reservation_verdict
from hengbot.model import SV_POTION_RESISTANCE, SV_STAFF_DESTRUCTION, TVAL_POTION, TVAL_STAFF, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-staff-loss-1201" / "boards.jsonl.gz"
SALE, ACID, FIRE = 9745769, 9995433, 9713262


def staves(board):
    return [item for item in board.inventory
            if (item.tval, item.sval) == (TVAL_STAFF, SV_STAFF_DESTRUCTION)]


class N1a546StaffLoss1201RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.policy = _policy(Path(cls.scratch.name), monrace)
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.boards = {board.turn: board for board in
                          (parse_snapshot(json.loads(line), monrace) for line in stream)}

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_the_magic_shop_no_longer_takes_the_empty_staves(self):
        policy, board = self.policy, self.boards[SALE]
        empty = staves(board)
        self.assertEqual([(item.count, item.charges) for item in empty], [(2, 0)])
        self.assertEqual(board.store.store_type, 5)
        self.assertIsNone(policy._find_device_sale(board))
        self.assertNotIn(empty[0].slot,
                         [sale.slot for sale in policy._current_store_sale_candidates(board)])
        for sink in sorted(never_dispose.DISPOSAL_SINKS):
            self.assertIsNotNone(reservation_verdict(policy, board, empty[0], "shop-sell", sink).owner)

    def _drink(self, turn):
        board = self.boards[turn]
        key = destruction_staff_guard.oppose_key(self.policy, board)
        potion = next(item for item in board.inventory
                      if (item.tval, item.sval) == (TVAL_POTION, SV_POTION_RESISTANCE))
        return board, key, potion

    def test_the_acid_breath_board_drinks_the_resistance(self):
        board, key, potion = self._drink(ACID)
        self.assertEqual([item.charges for item in staves(board)], [5])
        self.assertIn("acid", destruction_staff_guard.threatened(self.policy, board))
        self.assertEqual(self.policy.last_reason, destruction_staff_guard.QUAFF_REASON)
        self.assertTrue(key and key.endswith(potion.slot), key)

    def test_the_fire_ball_board_drinks_the_resistance(self):
        board, key, potion = self._drink(FIRE)
        self.assertIn("fire", destruction_staff_guard.threatened(self.policy, board))
        self.assertTrue(key and key.endswith(potion.slot), key)


if __name__ == "__main__":
    unittest.main()
