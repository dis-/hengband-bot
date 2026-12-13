"""The town end's forced departure strikes the hunt's adjacent monster instead of walking away from it
(n1-a life-546, 2026-12-13).

Recorded (tests/extract_n1a_546_town_mob_tour_loop_1213_fixture.py,
``n1a-546-town-mob-tour-loop-1213``): the town-arrival checkpoint of 2026-12-13 12:12:51 (turn
20245923, Amberite Rogue Lv50, HP 1129/1129, 17,148,631 gold, build bot-b4975b095).  The visit ends
in the forced departure (``_town_blocked_key``, ``town:blocked:repetition``): the Tower recharge,
then the Black Market tour's inn leg to town 0.  From row 165 (12:14:21) the two answers of that
rung undo each other: at (51,72) the town hunt (``_town_kill_mob_key``) walks '3' toward a sleeping
あてどなくふらつく商人 (race 16) at (53,74); at (52,73), beside it, the hunt hands the monster to the
ladder's melee rung (``adjacent-hostile-melee-delegated``) -- a rung below ``_town_blocked_key``,
never reached -- and the tour's inn leg (``town:cross-town-bm-tour:travel-0``) walks '7' back.  The
live process alternated 300+ boards until the stall detector halted the life.

Pins: (a) on the recorded loop boards the decision beside the merchant is the blow at it (not the
'7' back), so the approach and the walk no longer undo each other; (b) two cells away the hunt's
approach is the recorded one; (c) with the merchant gone (DECLARED CONSTRUCTED: the loop board with
the monster removed) the tour's inn leg is the recorded '7'.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1a_546_food_slots_1212_recorded import post as post_recorded

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-town-mob-tour-loop-1213"
APPROACH_ROW = 165  # (51,72): town:kill-mob-approach '3'
LOOP_ROWS = range(APPROACH_ROW, 172)  # the recorded alternation, 7 boards
APPROACH = ("3", "town:kill-mob-approach")
TOUR = ("7", "town:cross-town-bm-tour:travel-0")
FAR, NEAR = Position(51, 72), Position(52, 73)
MERCHANT = Position(53, 74)
MERCHANT_RACE = 16


def _without_monsters(raw):
    """``raw`` with no monster in view (pin c)."""
    raw = json.loads(json.dumps(raw))
    raw["visible_monsters"] = []

    def strip(node):
        if isinstance(node, dict):
            node.pop("m", None)
            for value in node.values():
                strip(value)
        elif isinstance(node, list):
            for value in node:
                strip(value)
    strip(raw.get("cells"))
    return raw


class TownMobTourLoop546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        cls.mismatches = []
        with contextlib.redirect_stdout(io.StringIO()):
            policy, cls.journal, steps = load(FIXTURE, root, driver=cli_driver(root))
            for row, (recorded, supply) in enumerate(steps[:APPROACH_ROW]):
                key = policy.choose_key(supply())
                if (key, policy.last_reason) != (recorded["key"], recorded["reason"]):
                    cls.mismatches.append(row)
                post_recorded(policy, recorded["key"])
            cls.boards = {}
            for row in LOOP_ROWS:
                cls.boards[row] = steps[row][1]()
        cls.checkpoint = checkpoint_bytes(policy)

    def restored(self):
        return restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)

    def decide(self, policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        post_recorded(policy, key)
        return key, policy.last_reason

    def test_the_visit_replays_to_the_loop(self):
        self.assertEqual(self.mismatches, [])
        for row in LOOP_ROWS:
            recorded = (self.journal[row]["key"], self.journal[row]["reason"])
            board = self.boards[row]
            far = (row - APPROACH_ROW) % 2 == 0
            self.assertEqual(board.player.position, FAR if far else NEAR, row)
            self.assertEqual(recorded, APPROACH if far else TOUR, row)
            merchant = [(monster.position, monster.race_id, monster.asleep)
                        for monster in board.visible_monsters]
            self.assertEqual(merchant, [(MERCHANT, MERCHANT_RACE, True)], row)

    # (a) ------------------------------------------------------------------------------------
    def test_beside_the_merchant_the_departure_strikes_it(self):
        policy = self.restored()
        for row in LOOP_ROWS:
            board = self.boards[row]
            key, reason = self.decide(policy, board)
            self.assertEqual(policy._town_blocked_reason, "repetition", row)
            if board.player.position == NEAR:
                # The blow at (53,74), never the step back to (51,72).
                self.assertEqual((key, reason), ("3", "melee"), row)
            else:
                self.assertEqual((key, reason), APPROACH, row)

    # (b) ------------------------------------------------------------------------------------
    def test_two_cells_away_the_hunt_approaches_as_recorded(self):
        policy = self.restored()
        self.assertEqual(self.decide(policy, self.boards[APPROACH_ROW]), APPROACH)
        self.assertEqual(policy._town_hunt_commit, (5, MERCHANT_RACE))

    # (c) ------------------------------------------------------------------------------------
    def test_with_the_merchant_gone_the_tour_walks_on(self):
        policy = self.restored()
        self.decide(policy, self.boards[APPROACH_ROW])
        entry = self.journal[APPROACH_ROW + 1]
        line = entry["line"] if entry["line"] is not None else entry["inputs"][-1]
        raw = _without_monsters(json.loads(line))
        board = parse_snapshot(raw, policy._monrace_knowledge)
        self.assertEqual(board.visible_monsters, [])
        self.assertEqual(board.player.position, NEAR)
        self.assertEqual(self.decide(policy, board), TOUR)


if __name__ == "__main__":
    unittest.main()
