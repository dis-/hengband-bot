"""n1-a life-550, Angband 57F, 2026-12-17 00:29:30-00:31:07 (turns 6953405-6955770): Recall read at
full HP and MP from a pocket of its own *Destruction* circles, after 60 stuck:wander steps.

The visit cast *Destruction* 9 times.  The circles the bot records (destroyed_ground ``cells``) use
the radius the flash board proves (``certain_radius``, 13-14 here); the game drew 13 + randint0(5)
and forgot its whole circle.  The ring between was no destroyed ground for the bot, so its unknown
grids were unexplored and no crossing: on the Recall's board the 60 frontiers (known floor west of
the pocket, x 141-146) and the up staircase (39,122) lay beyond a ring 2-3 grids wide that no walk
over known or crossing grids passed.  The explore found no goal, the wander walked the pocket
(60 in a row from turn 6955497), and the stuck escape read Recall (deep_teleport ``stuck_key``: no
walk, no crossing, no melt over known walls).  The three down staircases were refused by the
depth gate (the over-extension ceiling 55, ladder_descent ``direct_descent_admitted``); that stays.

Now a crossing grid beside unexplored ground (destroyed_ground ``edge``) is an explore goal: the walk
crosses the circle to its far edge and the light shows the ring.

The fixture (tests/extract_stuck_recall_open_floor_1217_fixture.py): every player-turn board of the
visit and the recorded reason by turn.

DECLARED REPLAY (open loop): a fresh policy (tests.support.recorded ``_policy``) is given every
recorded board of the visit in order through ``choose_key``; its keys are not sent, so the boards
after a changed answer still show the live walk.  The fresh policy is given the live slot's
over-extension ceiling (the Recall's decision row: ``angband_overextend_ceiling`` 55), without which
it would take the down staircases the live bot was refused.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "stuck-recall-open-floor-1217" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The last explore step before the 60 wanders, and the Recall's board.
LAST_RUN_START, RECALL_TURN = 6955497, 6955761
OVEREXTEND_CEILING = 55


def replay():
    """{turn: the replayed reason of the turn's last board}."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    first = policy.with_known_skill_exp(parse_snapshot(CASE["boards"][0], MONRACE))
    policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
    policy._overextend_ceiling = OVEREXTEND_CEILING
    reasons = {}
    for raw in CASE["boards"]:
        board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
        policy.choose_key(board)
        reasons[board.turn] = policy.last_reason
    return reasons


DIRECTORIES = []


class StuckRecallOpenFloor1217Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reasons = replay()

    def test_the_record_wandered_and_recalled(self):
        recorded = {int(turn): reason for turn, reason in CASE["reasons"].items()}
        self.assertEqual(recorded[RECALL_TURN], "stuck:deep-recall")
        run = Counter(reason for turn, reason in recorded.items()
                      if LAST_RUN_START <= turn < RECALL_TURN)
        self.assertGreaterEqual(run["stuck:wander"], 55, run)

    def test_the_far_edge_is_explored_and_no_recall_is_read(self):
        # On main the replay answers as the live bot did: the wander, then Recall on this board.
        self.assertNotEqual(self.reasons[RECALL_TURN], "stuck:deep-recall")
        recalls = [turn for turn, reason in self.reasons.items() if reason == "stuck:deep-recall"]
        self.assertEqual(recalls, [])
        run = Counter(reason for turn, reason in self.reasons.items()
                      if LAST_RUN_START <= turn <= RECALL_TURN)
        self.assertGreater(run["explore"], run["stuck:wander"], run)


if __name__ == "__main__":
    unittest.main()
