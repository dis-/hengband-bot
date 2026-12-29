"""Berserk rage refuses the cast command, so no realm spell is asked under it (n1-b life-476).

Recorded (life-476, 2026-12-30 05:18:51-05:18:53, dungeon 12 42F, bot-3da03a035): the Warrior-Mage
posted the Fire Ball (``mce@36,85``) twelve times; each was refused with no turn spent
(「狂戦士化していて頭が回らない！」, io/input-key-processor.cpp:457) and the run stopped at
loop-detected.

DECLARED CONSTRUCTED: the board is the recorded arrow board of life-472
(fixtures/n1b-472-realm-attack-spells-1228, the one test_n1b_472_realm_attack_spells_1228_recorded
casts the Fire Ball on) with the status bar's ``berserk`` entry added; the life-476 board itself is
not in the fixture.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest

from hengbot import realm_spells
from test_n1b_472_realm_attack_spells_1228_recorded import FIRE_BALL, ON_RAY, RecordedShotsTest


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: the life-472 board with the status bar's berserk entry
# added is the constructed board the module docstring declares.
def _berserk(raw) -> None:
    raw["player"]["status_bar"] = list(raw["player"].get("status_bar") or []) + [{"key": "berserk"}]


class BerserkCastBlockTest(RecordedShotsTest):
    def test_the_same_board_casts_without_the_rage(self):
        policy, _board, _key = self.decide(ON_RAY)
        self.assertEqual(policy.last_reason, FIRE_BALL)

    def test_under_the_rage_no_spell_is_asked(self):
        policy, board, key = self.decide(ON_RAY, _berserk)
        self.assertIn("berserk", board.player.status_bar)
        self.assertTrue(realm_spells.cast_blocked(policy, board))
        self.assertNotIn("realm-spell", policy.last_reason)
        self.assertFalse(key.startswith("m"))


del RecordedShotsTest   # its own tests run in its own module


if __name__ == "__main__":
    unittest.main()
