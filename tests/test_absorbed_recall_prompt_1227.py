"""The absorbed Rod of Recall's prompts, against the scroll's (supervisor 2026-12-27, n1-d life-025).

In a dungeon both call spell-kind/spells-world.cpp ``recall_player`` (scroll-read-executor.cpp:153-154,
cmd-zaprod.cpp:86-92 through cmd-magiceat.cpp ``rod_effect``), whose one question there is the
recall-depth one.  Each use goes through the production ``OperationExecutor``: the menu's own two
questions are answered by its compiled walk and the recall-depth question by the executor's one rule,
the same for the scroll.

DECLARED CONSTRUCTED: the screens (the game's strings in both languages) and the board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest
from unittest import mock

from hengbot import angband_cap
from hengbot.input_executor import Operation
from hengbot.me_absorbed_substitutes import CAST_SUFFIX, POWERS, RECALL
from hengbot.me_device_attacks_input import compile_device
from tests.support import recorded
from tests.test_magic_eater_o3 import prompt
from tests.test_me_device_attacks import power_screen

RUNG = "deep-teleport:recall"
TYPE_PROMPT = "[A] 杖, [B] 魔法棒, [C] ロッド:"
DEPTH_PROMPTS = ("ここは最深到達階より浅い階です。この階に戻って来ますか？ [y/n]", "Reset recall depth? [y/n]")


class AbsorbedRecallPromptTest(recorded.ProductionHarness):
    def post(self, owner, key, screens):
        game, _client, executor = self.make()
        game.screens = [*screens, recorded.command_screen(9)]
        executor.observe_boundary(deadline=9999999999)
        first, steps = compile_device(key, owner) or (key, [])
        result = executor.submit(Operation(4600, owner, first, executor.ready_board, continuations=steps),
                                 deadline=9999999999)
        self.assertEqual(result.outcome, "completed", result.reason)
        return game.accepted

    def scroll(self, depth_prompt):
        return self.post(RUNG, "rj", [recorded.prompt_screen(depth_prompt)])

    def rod(self, *after):
        return self.post(RUNG + CAST_SUFFIX, POWERS[RECALL].key, [
            prompt(TYPE_PROMPT), power_screen("rod", [("d", "帰還", 0, 7, 4)]), *after])

    def test_the_recall_depth_question_gets_the_scrolls_answer(self):
        for saved_depth_reset, answer in ((False, "n"), (True, "y")):
            for depth_prompt in DEPTH_PROMPTS:
                with self.subTest(prompt=depth_prompt, answer=answer), mock.patch.object(
                        angband_cap, "reset_recall_depth", return_value=saved_depth_reset):
                    self.assertEqual(self.scroll(depth_prompt), ["rj", answer])
                    self.assertEqual(self.rod(recorded.prompt_screen(depth_prompt)), ["m", "C", "d", answer])

    def test_with_no_question_the_cast_ends_at_command_input(self):
        self.assertEqual(self.rod(), ["m", "C", "d"])


if __name__ == "__main__":
    unittest.main()
