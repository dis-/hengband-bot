"""A T1 engagement with no step away and no scroll left is left by the carried Rod of Recall.

Recorded (Angband 35F, n1-b life-472, a Warrior-Mage Lv34 whose nine Recall scrolls and every spell
book had burnt; tests/extract_n1b_472_cornered_no_exit_1225_fixture.py): from 18:06:15 炎の精 and
シャウラス, read T1, held it beside them or in the blind end (55,51)-(55,52) of a cave.  It struck
at 31% and 5% to hit, or waited and stepped between the two cells, for 159 decisions until the loop
detector stopped the bot, with a charged Rod of Recall and a charged Rod of Teleport Other (98% each)
in the pack.

DECLARED CONSTRUCTED: a fresh production policy primed with the run's first board; each decision is
completed with the live key, so past the first changed key the boards are the live bot's, not what
the changed key would have led to.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot.model import (
    SV_ROD_RECALL, SV_ROD_TELEPORT_AWAY, TVAL_ARCANE_BOOK, TVAL_ARROW, TVAL_CHAOS_BOOK, TVAL_ROD,
    TVAL_SCROLL, parse_snapshot,
)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1b-472-cornered-no-exit-1225"
RECALL = ("emergency:recall", "zg")
LOOP_REASONS = ("flee:cornered-attack", "flee:wait", "no-wait:flee", "no-wait:least-visited")
BURNT = (TVAL_SCROLL, TVAL_ARCANE_BOOK, TVAL_CHAOS_BOOK)
FIRST, SECOND = 7124088, 7124093  # both flee:cornered-attack live, hostiles beside


def _load(name):
    def xz(part):
        return lzma.decompress((DIRECTORY / f"{name}-{part}.xz").read_bytes()).decode("utf-8")
    return [json.loads(line) for line in xz("boards.jsonl").splitlines()], json.loads(xz("live.json"))


class N1b472CorneredNoExitRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def replay(self, name, mutate=lambda _turn, raw: raw, last=None):
        """[(live row, (reason, key), HP)] of the recorded boards up to turn ``last``."""
        boards, live = _load(name)
        answers = []
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), self.monrace)
            start = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            previous = None
            for count, (raw, row) in enumerate(zip(boards, live)):
                if last is not None and row[1] > last:
                    break
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the client's completed-operation fields (the live reason of the board before); ``mutate`` only in the countdown test
                raw = mutate(row[1], copy.deepcopy(raw))
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                answers.append((row, (policy.last_reason, key), board.player.hp))
                policy.confirm_key_posted(row[3])
                previous = row[2]
        return answers

    def test_the_first_flee_board_zaps_the_rod_of_recall(self):
        answers = self.replay("run", last=FIRST)
        self.assertEqual(answers[-1][0][2:], ["flee:cornered-attack", "8"])
        self.assertEqual(answers[-1][1], RECALL)

    def test_the_loop_reasons_do_not_come_back_over_the_recorded_run(self):
        answers = self.replay("run")
        self.assertEqual(sum(row[2] in LOOP_REASONS for row, _answer, _hp in answers), 150)
        self.assertEqual([(row[0], answer) for row, answer, _hp in answers
                          if answer[0] in LOOP_REASONS], [])

    def test_while_recall_counts_down_the_worst_beside_is_sent_away_then_fought(self):
        """DECLARED: the board after the zap has Recall active and the rod recharging; then the
        Rod of Teleport Other recharging too."""
        def counting(*charging):
            def mutate(turn, raw):
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: Recall active and the named rods recharging, as after their zaps
                if turn == SECOND:
                    raw["player"]["recalling"] = True
                    for item in raw["inventory"]:
                        if item["tval"] == TVAL_ROD and item["sval"] in charging:
                            item["charging"], item["charging_count"] = True, 1
                return raw
            return mutate
        reason, key = self.replay("run", counting(SV_ROD_RECALL), last=SECOND)[-1][1]
        self.assertEqual((reason, key[:2]), ("flee:teleport-away", "zh"))
        row, answer, _hp = self.replay(
            "run", counting(SV_ROD_RECALL, SV_ROD_TELEPORT_AWAY), last=SECOND)[-1]
        self.assertEqual(answer, (row[2], row[3]))

    def test_a_fight_the_blow_wins_goes_on(self):
        """The control: at the same depth, both rods charged, the character fights the dragon its
        blow hurts (read T3), DECLARED with every scroll and spell book already burnt: with its
        arrows it shoots (32.3 an action against the blow's 8.1, me_ranged_first.adjacent_shot),
        DECLARED without them it strikes as recorded."""
        def without(*tvals):
            def mutate(_turn, raw):
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: every scroll and spell book burnt, as on the incident's boards; the second replay without the arrows too
                raw["inventory"] = [item for item in raw["inventory"] if item["tval"] not in tvals]
                return raw
            return mutate
        answers = self.replay("control", without(*BURNT))
        self.assertEqual([row[2:] for row, _answer, _hp in answers], [["melee", "9"]] * 15)
        self.assertEqual([(reason, key[-1]) for _row, (reason, key), _hp in answers],
                         [("ranged:fire", "9")] * 15)
        answers = self.replay("control", without(*BURNT, TVAL_ARROW))
        self.assertEqual([answer for _row, answer, _hp in answers], [("melee", "9")] * 15)


if __name__ == "__main__":
    unittest.main()
