"""n1-a life-547 (Chaos Warrior, patron Hionhurn) 2026-12-14 20:52:24, 14F of dungeon 3.

A melee kill raised the character to Lv22; the level-up's patron reward
REW_GENOCIDE (player/patron.cpp) opened symbol_genocide's prompt
「どの種類(文字)のモンスターを抹殺しますか:」 (command_char) in the middle of the
melee operation.  The classifier left it UNKNOWN, so the continuation stopped
with ``<stuck-prompt> owner=melee phase=continuation ... reason=unowned
unknown: unrecognized`` and the server restarted the bot
(observed-without-operation).

RECORDED: the stop screen (tests/fixtures/n1a-547-patron-genocide-1214, from
the capture's control-at-stop.json.gz by
tests/extract_n1a_547_patron_genocide_1214_fixture.py), with its published
input context.
DECLARED CONSTRUCTED: the melee operation's key ("6") and the command screens
around the recorded prompt (tests.support.recorded.command_screen); the
recorded melee key and boards are not needed to reach the prompt, which the
game raises whatever the kill's key was.  The English prompt is the source
literal (spell-kind/spells-genocide.cpp:126) placed on the recorded screen.
"""

import tests  # noqa: F401  -- live runtime-file isolation, also for bare module runs
import copy
import json
import unittest
from pathlib import Path

from hengbot.input_context import current_input_state
from hengbot.input_executor import (
    GENOCIDE_NO_TARGET_SYMBOL, Operation, ScreenKind, classify_screen,
)
from hengbot.monrace_knowledge import find_monrace_definitions, load_monrace_knowledge
from tests.support.recorded import ProductionHarness, command_screen

ROOT = Path(__file__).parents[1]
FIXTURE = (Path(__file__).with_name("fixtures") / "n1a-547-patron-genocide-1214"
           / "screen-at-stop.json")
GAME = Path("C:/hengband/lib/edit")


def recorded_screen():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["screen"]


class RecordTest(unittest.TestCase):
    def test_record_is_the_patron_genocide_prompt_with_command_char_context(self):
        screen = recorded_screen()
        self.assertEqual(screen["lines"][0].rstrip(), "どの種類(文字)のモンスターを抹殺しますか:")
        self.assertEqual(screen["input_context"]["kind"], "command_char")


class ClassificationTest(unittest.TestCase):
    def test_recorded_prompt_is_recognised_and_agrees_with_the_context(self):
        screen = recorded_screen()
        match = classify_screen(screen)
        self.assertIs(match.kind, ScreenKind.GENOCIDE_SYMBOL)
        self.assertEqual(current_input_state(screen).verdict, "agree")

    def test_english_prompt_is_recognised(self):
        screen = copy.deepcopy(recorded_screen())
        screen["lines"][0] = "Choose a monster race (by symbol) to genocide: "
        self.assertIs(classify_screen(screen).kind, ScreenKind.GENOCIDE_SYMBOL)

    def test_answer_symbol_names_no_monster_race(self):
        races = load_monrace_knowledge(
            find_monrace_definitions(ROOT, None) or GAME / "MonraceDefinitions.jsonc")
        self.assertGreater(len(races), 1000)
        symbols = {race.symbol for race in races.values()}
        self.assertEqual(len(GENOCIDE_NO_TARGET_SYMBOL), 1)
        self.assertNotIn(GENOCIDE_NO_TARGET_SYMBOL, symbols)


class ExecutorAnswerTest(ProductionHarness):
    def test_melee_continuation_closes_the_prompt_and_completes(self):
        game, _client, executor = self.make()
        self.assertEqual(executor.observe_boundary(deadline=9999999999).outcome, "ready")
        game.screens = [recorded_screen(), command_screen(3)]

        result = executor.submit(
            Operation(83033, "melee", "6", executor.ready_board), deadline=9999999999)

        self.assertEqual(result.outcome, "completed", result.reason)
        self.assertEqual(game.accepted, ["6", GENOCIDE_NO_TARGET_SYMBOL])

    def test_bootstrap_with_the_prompt_open_answers_once_then_becomes_ready(self):
        game, _client, executor = self.make()
        game.screen = recorded_screen()
        game.screens = [command_screen(2)]

        result = executor.observe_boundary(deadline=9999999999)

        self.assertEqual(result.outcome, "ready", result.reason)
        self.assertEqual(game.accepted, [GENOCIDE_NO_TARGET_SYMBOL])

    def test_persistent_prompt_at_bootstrap_answers_once_then_stops(self):
        game, _client, executor = self.make()
        game.screen = recorded_screen()
        game.screens = [recorded_screen()]

        result = executor.observe_boundary(deadline=9999999999)

        self.assertEqual(result.outcome, "stuck-prompt")
        self.assertEqual(game.accepted, [GENOCIDE_NO_TARGET_SYMBOL])
        self.assertIn("phase=classification", result.reason)


if __name__ == "__main__":
    unittest.main()
