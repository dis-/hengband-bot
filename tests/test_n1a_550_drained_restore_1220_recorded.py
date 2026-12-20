"""A drained character takes the Home's Restore Life Levels with the reserve's slots (2026-12-20).

n1-a life-550 (Amberite Chaos Warrior, drained from Lv48 to Lv44 at 01:34, to Lv40 by 08:05) had a
Restore Life Levels at Home on every town visit of the night (01:34, 04:35, 07:35, 08:35) and left
town drained each time: the Home take (policy_shop ``_queue_home_experience_potion`` -> the
composer's town_pack_budget ``home_take_fits``) was refused by the departure's reserve (3 free
slots against MIN_TERMINAL_FREE_PACK_SLOTS 4), and the Temple purchase is not wanted while the
Home holds one (``_experience_restore_purchase_wanted``).  The drained level put Word of
Destruction under 90% and the 50F+ landings were refused (the Orc cave 23F).  The take and drink
came at 09:4x (turn 12611468, 「経験値復活の薬(h)を取った。」 then Lv48) once sales had freed slots.

Supervisor 2026-12-20 (n1a-550-unlock-1220): a Home take drunk on the next calm board
(town_pack_budget ``DRUNK_AT_ONCE_TAKES``) may use the whole reserve and is not refused for its
weight; ``_queue_home_experience_potion`` asks the composer's question instead of its own pack
count.

Recorded (tests/extract_n1a_550_drained_restore_1220_fixture.py): the two Home-page boards of the
01:34 stop capture.
"""
import tests  # noqa: F401 -- isolate runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import town_pack_budget
from hengbot.model import SV_POTION_RESTORE_EXP, TVAL_POTION, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import MIN_TERMINAL_FREE_PACK_SLOTS
from tests.support.recorded import EDIT, _policy

FIXTURE = (Path(__file__).with_name("fixtures") / "n1a-550-guardian-unlock-1220"
           / "drained-home.json.xz")
ROWS = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


class N1a550DrainedRestoreTest(unittest.TestCase):
    def setUp(self):
        self.policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        self.board = parse_snapshot(copy.deepcopy(ROWS[0]), MONRACE)
        with redirect_stdout(io.StringIO()):
            self.policy.prime(self.board)
        self.restore = next(item for item in self.board.store.items
                            if (item.tval, item.sval) == (TVAL_POTION, SV_POTION_RESTORE_EXP))

    def test_record(self):
        player = self.board.player
        self.assertTrue(player.exp_drained and player.level_drained)
        self.assertEqual(player.level, 44)
        self.assertEqual(town_pack_budget.free_slots(self.board), 3)
        self.assertLess(town_pack_budget.free_slots(self.board), MIN_TERMINAL_FREE_PACK_SLOTS)
        self.assertTrue(self.policy._experience_restore_wanted(self.board))

    def test_the_homes_restore_is_taken_with_the_reserve(self):
        # Before: False (3 free slots, the reserve 4).
        self.assertTrue(town_pack_budget.home_take_fits(self.board, self.restore, 1,
                                                        policy=self.policy))
        self.assertTrue(town_pack_budget.drunk_at_once(self.restore))

    def test_any_other_take_keeps_the_reserve(self):
        other = next(item for item in self.board.store.items
                     if not town_pack_budget.drunk_at_once(item)
                     and not town_pack_budget.used_at_once(item)
                     and town_pack_budget.incoming_slots(self.board, item, 1) == 1)
        self.assertFalse(town_pack_budget.permits(self.board, 1))
        self.assertFalse(town_pack_budget.home_take_fits(self.board, other, 1, policy=self.policy))


if __name__ == "__main__":
    unittest.main()
