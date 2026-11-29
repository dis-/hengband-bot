"""A completed fixed quest is reported overweight, and the reward's hold never stops the town
(n1-b life-424, 1129).

n1-b life-424 (Klackon Magic-Eater CL15) took Q34 (17:38:15, ``always``), completed it and left
(17:38:50) with the pack at 1450 against the limit 1350.  The fixed-quest owner
(``_fixed_quest_key``) asks nothing while the pack is overweight, so the report at the building
was never asked; at the visit's end the overweight waiver (overweight_departure) lifted the
limit, the reward's hold (town_quest_reward.holds_town) then held the town, its leaving
terminals were refused and the end stopped on ``town:blocked:quest-reward-first`` (17:39:23,
17:39:41, 17:39:56).

Recorded (tests/extract_n1b_424_q34_reward_1129_fixture.py, ``n1b-424-q34-reward-1129``): the
town-arrival checkpoint of the process restarted after the first stop and its 22 journal rows,
the last the recorded stop.  Replayed through ``choose_key`` from the restored arrival policy,
each recorded key acknowledged as posted (the journal's own boards follow the recorded keys).

DECLARED CONSTRUCTED: the unanswered hold patches the fixed-quest owner to answer None on the
stop's board (a report no route reaches).
"""
import tests  # noqa: F401 -- isolate runtime files

import contextlib
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import town_quest_reward
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import QUEST_STATUS_COMPLETED
from hengbot.town_terminal import QUEST_REWARD_FIRST, fixed_quest_intended_terminal
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-q34-reward-1129"
STOP_ROW = 21


def _decide(policy, board):
    with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return policy.choose_key(board)


def replay(until=STOP_ROW, *, patch_owner=False):
    """[(row, key, reason)] of the rows up to ``until``, the policy and the last board."""
    scratch = TemporaryDirectory()
    with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            policy, _journal, steps = load(FIXTURE, Path(scratch.name))
    decided, board = [], None
    for recorded, supply in steps[:until + 1]:
        board = supply()
        if patch_owner and recorded["row"] == until:
            with mock.patch.object(HengbotPolicy, "_fixed_quest_key", lambda *a, **k: None):
                key = _decide(policy, board)
        else:
            key = _decide(policy, board)
        decided.append((recorded["row"], key, policy.last_reason))
        if recorded["key"]:
            policy.confirm_key_posted(recorded["key"])
    return decided, policy, board, scratch


class Q34Reward1129RecordedTest(unittest.TestCase):

    def test_the_overweight_report_is_asked_and_no_row_stops(self):
        decided, policy, board, scratch = replay()
        with scratch:
            self.assertEqual(board.quests[34].status, QUEST_STATUS_COMPLETED)
            self.assertTrue(policy._inventory_weight(board) > policy._inventory_weight_limit(board))
            for row, key, reason in decided:
                self.assertFalse(reason.startswith("town:blocked:"), (row, key, reason))
            reasons = [reason for _row, _key, reason in decided]
            self.assertIn("fixedquest:claim:approach", reasons)
            # The recorded stop's board: the report's walk, not the stop.
            self.assertEqual(decided[-1][2], "fixedquest:claim:approach", decided[-1])

    def test_an_unanswered_hold_closes_for_the_visit_and_the_town_goes_on(self):
        decided, policy, board, scratch = replay(patch_owner=True)
        with scratch:
            row, key, reason = decided[-1]
            self.assertTrue(key, (row, reason))
            self.assertFalse(reason.startswith("town:blocked:"), (row, key, reason))
            terminal = fixed_quest_intended_terminal(policy, board)
            self.assertEqual(terminal.terminal_id, "quest-claim")
            self.assertIn(terminal, policy._town_visit_ledger.closed_terminals)
            self.assertFalse(town_quest_reward.holds_town(policy, board))


if __name__ == "__main__":
    unittest.main()
