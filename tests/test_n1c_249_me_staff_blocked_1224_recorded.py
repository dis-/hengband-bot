"""The Magic-Eater staff sequence keeps its last single steps to the inn it declared
(n1-c life-249, 2026-12-24 10:30:51-10:32:50, quest:blocked:me-staff).

Recorded (tests/extract_n1c_249_me_staff_blocked_1224_fixture.py): the town-arrival checkpoint of
n1-c life-249 (Zombie Magic-Eater Lv39, 26,310 gold, build bot-ea5302717) and its first 69 journal
rows, replayed through the public ``choose_key`` as the soak CLI ran.  Source
20261224-103023.670920359-turn6547884, sha256 of policy.pkl b7bc9d4911ea..., journal.jsonl.gz
2cc6cf650717....

The sequence rode native travel from the Black Market to (36,117), two steps from the inn at
(37,119).  Its next step, '6' with the inn declared as the walk's Reach, reached the progress seam
(``_town_result_makes_progress``), which honoured a quest-request Reach for ``bounty:`` reasons
only: it called the step no progress and handed the board to the Black Market's walk
(town-progress-invariant:defect:me-staff:travel-morivant=>...).  The staff sequence took the board
back one step short of the shop, and after eight rounds stopped the bot.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.model import Position
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-249-me-staff-blocked-1224"
TRAVEL = "me-staff:travel-morivant"
HANDOVER = f"town-progress-invariant:defect:{TRAVEL}=>town-progress-invariant:approach"
INN = Position(37, 119)


class N1c249MeStaffBlockedTest(unittest.TestCase):
    def replay(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        driver = cli_driver(root)
        policy, journal, steps = load(FIXTURE, root, driver=driver)
        # The first decision dumped the character: the second one read the new calibration.
        after = root / "calibration-after.json"
        after.write_bytes(lzma.decompress((FIXTURE / "calibration-after.json.xz").read_bytes()))
        boards = []

        def kept(index, supply):
            def board():
                boards.append(supply())
                if index == 1:
                    adopt_calibration(policy, after, root)
                return boards[-1]
            return board

        with contextlib.redirect_stdout(io.StringIO()):
            result = replay_window(FIXTURE.name, policy, [
                (row, kept(index, supply)) for index, (row, supply) in enumerate(steps)], driver)
        return policy, journal, boards[-1], result

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the board after the step, the player one cell east ten game turns on
    def test_the_step_beside_the_inn_goes_on_into_the_inn(self):
        policy, journal, board, result = self.replay()
        self.assertEqual((journal[-1]["key"], journal[-1]["reason"]), ("\x1b`n'.", HANDOVER))
        # Every row before the hand-over is the recorded one; the hand-over alone is answered
        # otherwise: the staff sequence keeps its board.
        self.assertEqual(result.matched_rows, len(journal) - 1)
        self.assertEqual(result.first_divergence["row"], len(journal) - 1)
        self.assertEqual(result.first_divergence["new"], ["6", TRAVEL])
        self.assertEqual(board.player.position, Position(36, 117))
        self.assertEqual(Position(*policy._decision_goal[1].cell), INN)
        policy.confirm_key_posted("6")
        # DECLARED CONSTRUCTED: the step landed, nothing else changed.
        following = replace(board, turn=board.turn + 10,
                            player=replace(board.player, position=Position(36, 118)))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(following)
        # The step into the inn and the inn's teleport to Morivant, one post.
        self.assertEqual((key, policy.last_reason), ("3mc", TRAVEL))


if __name__ == "__main__":
    unittest.main()
