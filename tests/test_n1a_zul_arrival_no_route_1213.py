"""The store router flies over Zul's mountains to the store from the global map's landing cell
(n1-a life-546, 2026-12-13 20:56).

Recorded (tests/extract_n1a_zul_arrival_no_route_1213_fixture.py, ``n1a-zul-arrival-no-route-1213``):
the Amberite Rogue Lv50 (Ring of Levitation worn, build bot-b85d34f4f) walked the Zul trip from
Morivant over the global map, its last step '9' (decision 11578), and entered Zul with '>'
(11579).  movement-execution.cpp (exe_movement, the wild-mode step) set oldpy/oldpx from that
step: vec.y < 0 -> MAX_HGT - 2 = 64, vec.x > 0 -> 1; wild.cpp wilderness_gen placed the player
there, at (64,1), on Zul's MOUNTAIN ring (lib/edit/towns/05_Zul.jsonc: rows 60-64 and the outer
columns are '^').  The General Store (store 0, '1' at (32,42)) was wanted for food rations
(18/20).  ``shop:travel`` and its ``store:entry-interrupted-replan`` sent the game's travel twice
and both answered 「道筋が見つかりません！」: travel-execution.cpp decide_entry_cost blocks every
WALL before it tests levitation, and MOUNTAIN (TerrainDefinitions.jsonc id 97) is WALL + CAN_FLY.
The third decision (11582, ``shop:approach``) had no key: the router's step was the synthetic
store goal (no floor or town-map route crosses a mountain) and approach_walk refused the mountain
toward it; the bot stopped (no-key-exhausted).

Pins (all through the store router, ``_shopping_approach_step`` / ``_shopping_approach_key``,
the code that answered decision 11582; DECLARED: the state before the board is a fresh policy
whose native travel to this store is latched to the walking fallback, as decision 11581 left it):
(a) the recorded board is the one described above; (b) the router's step is one cell of a
levitated walk, not the distant synthetic goal; (c) with the travel latched, the router answers a
direction key, and its walk, played on the recorded board (DECLARED CONSTRUCTED: only the player
moves, one cell per key), reaches the store's entrance over cells a levitating player may enter.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import zul_trip
from hengbot.model import STORE_GENERAL, Position, parse_snapshot
from hengbot.policy_constants import ZUL_TOWN_ID
from hengbot.wilderness_exit import MOUNTAIN_TERRAIN_ID
from tests.support.recorded import _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-zul-arrival-no-route-1213"
LANDING = Position(64, 1)
STORE = Position(32, 42)  # store 0 ('1') in Zul
MOVES = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1),
         "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
NO_ROUTE = "道筋が見つかりません！"
WALK_LIMIT = 60  # the walk is 41 cells (Chebyshev distance from the landing to the store)


def _load(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


class ZulArrivalNoRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = _load("arrival.json.xz")
        cls.live = _load("live-decisions.json.xz")

    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.policy = _policy(Path(self.scratch.name), {})

    def board(self, raw=None):
        return parse_snapshot(copy.deepcopy(raw or self.raw), self.policy._monrace_knowledge)

    # (a) ------------------------------------------------------------------------------------
    def test_the_recorded_arrival(self):
        by_sequence = {row[0]: row for row in self.live}
        self.assertEqual(by_sequence[11578][1:3], ["town:zul:global-step", "9"])
        self.assertEqual(by_sequence[11579][1:3], ["town:zul:enter-town", ">"])
        self.assertEqual([by_sequence[s][1] for s in (11580, 11581, 11582)],
                         ["shop:travel", "store:entry-interrupted-replan", "shop:approach"])
        self.assertEqual(by_sequence[11582][2], None)
        self.assertTrue(any(NO_ROUTE in message for message in by_sequence[11581][4]))
        board = self.board()
        self.assertEqual((board.town_id, board.player.position), (ZUL_TOWN_ID, LANDING))
        self.assertEqual(board.grid_at(STORE).store_number, STORE_GENERAL)
        self.assertTrue(zul_trip.has_levitation(board))
        # Every cell around the landing inside the town's boundary is MOUNTAIN.
        around = [board.grid_at(Position(LANDING.y + dy, LANDING.x + dx))
                  for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                  if (dy, dx) != (0, 0) and 0 < LANDING.y + dy < 65 and 0 < LANDING.x + dx]
        self.assertEqual({grid.terrain_id for grid in around}, {MOUNTAIN_TERRAIN_ID})

    # (b) ------------------------------------------------------------------------------------
    def test_the_router_step_is_one_levitated_cell(self):
        board = self.board()
        step = self.policy._shopping_approach_step(board, STORE_GENERAL)
        self.assertIsNotNone(step)
        self.assertEqual(LANDING.distance_to(step), 1, step)
        self.assertEqual(board.grid_at(step).terrain_id, MOUNTAIN_TERRAIN_ID)

    # (c) ------------------------------------------------------------------------------------
    def test_the_latched_walk_reaches_the_store(self):
        raw = copy.deepcopy(self.raw)
        here = LANDING
        walked = []
        for _ in range(WALK_LIMIT):
            board = self.board(raw)
            step = self.policy._shopping_approach_step(board, STORE_GENERAL)
            self.assertIsNotNone(step, walked)
            # Decision 11581 latched the game's travel to the walking fallback.
            self.policy._town_travel_fallback = self.policy._shopping_approach_goal
            key = self.policy._shopping_approach_key(board, step, "shop:travel")
            self.assertIn(str(key), MOVES, (here, step, key, self.policy.last_reason))
            dy, dx = MOVES[str(key)]
            here = Position(here.y + dy, here.x + dx)
            grid = board.grid_at(here)
            # grid.cpp player_can_enter: a levitating player enters CAN_FLY MOUNTAIN.
            self.assertTrue(grid.passable or grid.terrain_id == MOUNTAIN_TERRAIN_ID
                            or here == STORE, here)
            walked.append(here)
            raw["player"]["y"], raw["player"]["x"] = here.y, here.x
            if here == STORE:
                break
        self.assertEqual(here, STORE, walked)
        self.assertEqual(len(walked), LANDING.distance_to(STORE))


if __name__ == "__main__":
    unittest.main()
