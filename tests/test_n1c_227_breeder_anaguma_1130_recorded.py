"""n1-c life-227: an Anaguma pocket held against an endless breeder stream (2026-11-30).

n1-c life-227 (Zombie Magic-Eater Lv 33, HP 607/607, build 9c0ecae04), dungeon 12 29F, was stopped
by the server at 12:55:08 with ``stall:floor-dwell:melee:anaguma``.  From 12:20:02 (turn 2971564)
it stood on (4,77), the pocket of an Anaguma plan dug from (6,78) for small aqua illusions
(race 1151, FRIENDS), and answered ``melee:anaguma`` / ``anaguma:hold`` about 15,000 times while
グレムリン (race 153: MULTIPLY, TAKE_ITEM, level 8, exp 6) stepped onto the mouth (5,78) one at a
time and died there (「グレムリンを倒した。」 1673 times in the last ~6000 decisions).

The breeder window (breeder_stalemate) had latched the floor at turn 2973294, two seconds into the
stream: 100 attacks from one breeder perceived to one perceived.  But the Anaguma rung stands in
the floor-avoidance layer above the pre-combat breakthrough rung, never read the latch, and its
hold renews the contact on any monster on the mouth, so the plan for a pack long gone held for
good and the breakthrough's Recall was never asked.

The fixes:

- ``breeder_stalemate.unfinishable`` is the one answer to "this floor's breeder fight cannot be
  finished" (the latch); the Anaguma rung reads it, releases its plan and makes none on such a
  floor, so the breakthrough's exits answer (here Recall: the pack carries a Recall scroll).
- a completed window that ends with none in view but killed more breeders than it perceived at
  its start (kill lines, not the visible count) opens the next window at zero instead of ending
  the engagement: at the choke every other board shows no breeder (62 of the 126 recorded), so the
  latch would otherwise depend on whether the window's last action fell on such a board.

Recorded (tests/fixtures/n1c-227-breeder-anaguma-1130.json.gz, see
tests/extract_n1c_227_breeder_anaguma_1130_fixture.py): the 126 player-turn boards before the
stop (turns 3136423-3138388), their decision rows, the plan and the breeder state at the stop.

DECLARED RECONSTRUCTED: the capture keeps no skill reply (as test_anaguma_walk_loop_1111_recorded);
the plan's contact turn is set to the first board's (the live one, 3138052, lies inside the
window).  DECLARED CONSTRUCTED: (window test) the latch and the engagement cleared and the 126
boards repeated with their turns moved on, so the window runs from its first attack; (finite group
test) the gremlins of every board relabelled as the plan's own non-breeding race 1151.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import anaguma, anaguma_geometry as geo
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-227-breeder-anaguma-1130.json.gz"
FLOOR = (12, 29, 0)
POCKET = Position(4, 77)
MOUTH = Position(5, 78)
GREMLIN = 153
AQUA_ILLUSION = 1151
HELD = (anaguma.REASON_MELEE, anaguma.REASON_HOLD)
LEAVE_PREFIX = "breeder-breakthrough:"
CYCLES = 4          # 504 boards: room for two 100-attack windows at about one attack per two boards


class Breeder227RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def policy(self, *, latched: bool):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = parse_snapshot(self.data["boards"][0], self.monrace)
        policy.prime(first)
        # DECLARED RECONSTRUCTED (module docstring): the skill reply and the plan's contact turn.
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        stop = self.data["stop_plan"]
        tunnel = stop["tunnel"]
        policy._anaguma_plan = anaguma.Plan(
            floor=tuple(stop["floor"]),
            tunnel=geo.Zigzag(Position(*tunnel["start"]), tuple(tunnel["axis"]), tunnel["side"],
                              tuple(Position(*cell) for cell in tunnel["cells"])),
            length=stop["length"], minimum=stop["minimum"], animal=stop["animal"],
            races=frozenset(stop["races"]), phase=stop["phase"], contact_turn=first.turn)
        if latched:
            for name, value in self.data["breeder"].items():
                setattr(policy, name, tuple(value) if isinstance(value, list) else value)
        return policy

    def boards(self, *, cycles=1, relabel=False):
        raws = self.data["boards"]
        span = raws[-1]["turn"] - raws[0]["turn"] + 10
        for cycle in range(cycles):
            for raw in raws:
                raw = copy.deepcopy(raw)
                raw["turn"] += cycle * span
                if relabel:  # DECLARED CONSTRUCTED: the plan's own non-breeding pack on the mouth
                    for monster in raw["visible_monsters"]:
                        if monster["race_id"] == GREMLIN:
                            monster["race_id"] = AQUA_ILLUSION
                yield parse_snapshot(raw, self.monrace)

    def decide(self, policy, board):
        key = policy.choose_key(policy.with_known_skill_exp(board))
        return key, policy.last_reason

    # ------------------------------------------------------------ the record

    def test_the_record_is_the_stream_at_the_pocket(self):
        self.assertIn("MULTIPLY", self.monrace[GREMLIN].flags)
        self.assertNotIn("MULTIPLY", self.monrace[AQUA_ILLUSION].flags)
        self.assertEqual(self.data["stop_plan"]["races"], [AQUA_ILLUSION])
        self.assertEqual(self.data["stop_plan"]["phase"], "hold")
        self.assertEqual(self.data["breeder"]["_breeder_breakthrough_floor"], list(FLOOR))
        reasons = {row["reason"] for row in self.data["decisions"]}
        self.assertEqual(reasons, set(HELD))
        for row in self.data["decisions"]:
            self.assertEqual((row["position"]["y"], row["position"]["x"]), (POCKET.y, POCKET.x))
        shown = [board for board in self.boards()
                 if any(monster.race_id == GREMLIN for monster in board.visible_monsters)]
        self.assertTrue(all(monster.position == MOUTH for board in shown
                            for monster in board.visible_monsters))
        self.assertEqual(len(self.data["boards"]) - len(shown), 62)

    # ------------------------------------------------------------ the pins

    def test_the_latched_floor_leaves_instead_of_holding_the_pocket(self):
        policy = self.policy(latched=True)
        rows = [self.decide(policy, board) for board in self.boards()]
        held = [row for row in rows if row[1] in HELD]
        self.assertEqual(held, [])
        self.assertIsNone(anaguma.plan(policy))
        self.assertEqual(policy._anaguma_last_release, anaguma.BREEDER_UNFINISHABLE)
        self.assertEqual(rows[0][1], LEAVE_PREFIX + "recall")
        self.assertTrue(all(reason.startswith(LEAVE_PREFIX) for _key, reason in rows), rows)

    def test_the_stream_latches_although_windows_end_with_none_in_view(self):
        """From no latch and no window: the stream's windows latch the floor and the bot leaves."""
        policy = self.policy(latched=False)
        rows, windows = [], []
        for board in self.boards(cycles=CYCLES):
            rows.append(self.decide(policy, board))
            windows.append(policy._breeder_engagement_start_count)
            if rows[-1][1].startswith(LEAVE_PREFIX):
                break
        opened = next(index for index, count in enumerate(windows) if count is not None)
        # The stream never ends the engagement: a window ending with none in view opens the next.
        self.assertNotIn(None, windows[opened:])
        self.assertIn(0, windows)
        self.assertEqual(policy._breeder_breakthrough_floor, FLOOR)
        self.assertEqual(rows[-1][1], LEAVE_PREFIX + "recall")
        self.assertLess(len(rows), len(self.data["boards"]) * CYCLES)

    def test_a_non_breeding_group_at_the_pocket_is_fought_as_before(self):
        policy = self.policy(latched=False)
        rows = [self.decide(policy, board) for board in self.boards(cycles=CYCLES, relabel=True)]
        self.assertIsNone(policy._breeder_breakthrough_floor)
        self.assertEqual({reason for _key, reason in rows}, set(HELD))
        self.assertIsNotNone(anaguma.plan(policy))


if __name__ == "__main__":
    unittest.main()
