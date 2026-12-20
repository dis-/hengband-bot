"""n1-b life-424: an Orc cave 23F explore that stopped opening ground and never ended (2026-11-30).

n1-b life-424 (Klackon Magic-Eater Lv 35, HP 486/486, build fbef77776) landed by Recall on the Orc
cave 23F (the dungeon's last floor: no down stairs) at 20:26:56 and was stopped by the server at
21:02:53 (turn 5678404) with ``stall:floor-dwell:explore``.  Of the visit's 5,811 decisions 5,037
were ``explore``.  The known map grew 987 -> 10,905 cells by 20:39:47 and then by less than
explored_floor's GROWTH_RATIO a WINDOW of explore decisions from 20:40:53 on (11,000-11,124 cells),
while 1,099-1,250 frontiers stayed open: a dark cave floor and the *Destruction* circles, whose
write-offs destruction_use.forget_circle forgets, re-armed them faster than the visits wrote them
off (151 write-offs in 36 minutes).  From 20:40 nine steps in ten went onto cells already visited.
The explore's "nothing left" (the ladder's secret walls, stairs and stuck escape below it) never
came; explored_floor's stalled-window end was asked only on a dead-end floor of 50F and deeper.

The fix: a stalled window ends the walk on any ordinary floor (explored_floor.spent): the ladder
below the explore answers, as it answers the exhausted explore.

Recorded (tests/fixtures/n1b-424-explore-dwell-1130.json.gz, see
tests/extract_n1b_424_explore_dwell_1130_fixture.py): the 32 player-turn boards before the stop,
their decision rows, the known-cell count of every explore decision of the visit, and from the
21:02:20 policy summary and the floor's ledger the remembered terrain, the visit counts, the probed
frontiers, the write-offs and the mapped areas.

DECLARED RECONSTRUCTED: (1) explored_floor's window memory is not in the capture.  Its counts are
the running maximum of the recorded known-cell counts over the visit's last WINDOW + 1 explore
decisions (the union the window keeps never shrinks), its ``seen`` the summary's known cells.
(2) The capture keeps no absorbed-power record, so the two staffs on the floor, (31,80) and
(53,164), which the live bot left as capped piles (me_capped_pickup; the live rows' loot.known
lacks them and their loot.target is null), are entered as deferred loot.
DECLARED CONSTRUCTED (growth pin): the window's counts made to grow by twice GROWTH_RATIO.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import explored_floor
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-explore-dwell-1130.json.gz"
FLOOR = (3, 23, 0)
STOP_TURN = 5678404
UP_STAIRS = (57, 158)
CAPPED_STAFFS = {Position(31, 80), Position(53, 164)}
# The ladder below the explore, as it answers the exhausted explore on this floor: the secret
# walls (no down stairs known), the stairs, the stuck escape.
BELOW_EXPLORE = {"search", "seek-secret-wall", "stuck:seek-stairs", "stuck:ascend",
                 "stuck:recall-escape"}


def running_max(values):
    best, out = 0, []
    for value in values:
        best = max(best, value)
        out.append(best)
    return out


class N1b424ExploreDwellRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def window_counts(self, *, growth=None):
        counts = running_max([known for _turn, known in self.data["explore_known"]])
        counts = counts[-(explored_floor.WINDOW + 1):]
        if growth is not None:
            # DECLARED CONSTRUCTED: a window that grew by ``growth`` up to the cells ``seen``
            # holds (the count each replayed explore decision appends).
            seen = len(self.data["terrain"]["known_t"])
            step = growth * seen / explored_floor.WINDOW
            counts = [int(seen - step * (len(counts) - 1 - index)) for index in range(len(counts))]
        return tuple(counts)

    def policy(self, *, growth=None):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = self.board(self.data["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger_path = Path(directory.name) / "exploration-ledger.json"
        ledger_path.write_text(json.dumps(self.data["ledger"]), encoding="utf-8")
        ledger = ExplorationLedger(ledger_path)
        self.assertTrue(ledger.bind(first))
        policy._exploration_ledger = ledger
        policy.prime(first)
        terrain = self.data["terrain"]
        for name in ("floor", "wall", "door", "rubble", "known", "marked"):
            getattr(policy, f"_remembered_{name}_t").update(
                tuple(cell) for cell in terrain[f"{name}_t"])
        policy._remembered_downstairs.update(Position(*cell) for cell in terrain["downstairs"])
        policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
        for y, x, count in self.data["visit_counts"]:
            policy._visit_counts[Position(y, x)] = count
        policy._probed_frontiers |= {Position(*cell) for cell in self.data["probed_frontiers"]}
        # DECLARED RECONSTRUCTED (module docstring): the capped staffs, and the window.
        policy._deferred_loot.update(CAPPED_STAFFS)
        setattr(policy, explored_floor.MEMORY, {
            "floor": FLOOR, "seen": {tuple(cell) for cell in terrain["known_t"]},
            "counts": self.window_counts(growth=growth)})
        return policy

    def replay(self, policy):
        rows = []
        for raw in self.data["boards"]:
            board = policy.with_known_skill_exp(self.board(raw))
            key = policy.choose_key(board)
            here = board.player.position
            rows.append((raw["turn"], (here.y, here.x), policy.last_reason, key))
        return rows

    # ------------------------------------------------------------ the record

    def test_the_record_is_an_explore_walk_on_a_stalled_map(self):
        decisions = self.data["decisions"]
        self.assertEqual(decisions[-1]["turn"], STOP_TURN - 3)
        self.assertEqual(self.data["boards"][-1]["turn"], STOP_TURN)
        self.assertEqual(self.data["boards"][0]["floor"]["level"], 23)
        last = decisions[-32:]
        self.assertEqual({row["reason"] for row in last}, {"explore"})
        self.assertTrue(all(row["map_memory"]["down_stairs"] == [] for row in last))
        self.assertGreater(last[-1]["map_memory"]["open_frontiers"], 1000)
        self.assertEqual(self.data["terrain"]["upstairs"], [list(UP_STAIRS)])
        known = [known for _turn, known in self.data["explore_known"]]
        self.assertEqual(len(known), 5037)
        self.assertEqual(self.data["visit_rows"], 5811)
        # The map's growth stopped long before the stop: the window's own test on the record.
        counts = self.window_counts()
        self.assertLess(counts[-1] - counts[0], explored_floor.GROWTH_RATIO * counts[-1])

    # ------------------------------------------------------------ the pins

    def test_the_stalled_walk_hands_the_floor_to_the_ladder_below(self):
        policy = self.policy()
        rows = self.replay(policy)
        reasons = [reason for _turn, _cell, reason, _key in rows]
        self.assertNotIn("explore", reasons, rows)
        self.assertLessEqual(set(reasons), BELOW_EXPLORE, rows)
        # The Orc cave's 23F is the dungeon's last floor (no down stairs, explored_floor
        # ``no_way_down``): the ladder takes its known up stair (UP_STAIRS) rather
        # than searching the walls for a way down (n1-a life-550 2026-12-20, 1,544 searches; the
        # oscillation's breakout cleared the stuck streak this test pinned before).
        self.assertFalse(set(reasons) & {"search", "seek-secret-wall"}, rows)
        self.assertTrue(set(reasons) & {"stuck:seek-stairs", "stuck:ascend"}, rows)
        self.assertTrue(explored_floor.spent(policy, self.board(self.data["boards"][-1])))

    def test_a_growing_map_keeps_the_walk(self):
        policy = self.policy(growth=2 * explored_floor.GROWTH_RATIO)
        rows = self.replay(policy)
        self.assertEqual({reason for _turn, _cell, reason, _key in rows}, {"explore"}, rows)


if __name__ == "__main__":
    unittest.main()
