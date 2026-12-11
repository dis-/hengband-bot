"""n1-c life-235, Angband 95F, 2026-12-11 20:37:34-20:48:48: the explore walked the same ground again and again.

Owner 2026-12-11: 「未探索領域を埋めに行く動きは正常である。問題は同じ領域を無駄に何往復もすること」.
The floor: 2317 steps over 1234 cells, 1084 steps on cells already walked (986 of them the explore's).
From 20:39:05 to 20:40:18 the walk went between (3,113)/(4,114) in the north and (28,90)/(32,97) in
the south-west through (18,110), while the known cells grew only 5414 -> 5525.

What the boards show (the recorded boards, this fixture): (18,110) and the other cells walked
through were no frontier (all eight neighbours were sent and inside the light, radius 4; the
``visits-exhausted`` write-offs of 20:40:10-20:40:20 are any cell stood on FRONTIER_EXHAUST_VISITS
times, frontier or not, policy ``_is_frontier``).  The frontiers were further on: cells whose
unknown neighbour the game did not send.  The explore retired such a goal on arrival without
writing it off (its goal is done only when the cell stops being a frontier), the planner skips the
player's own cell, so the next nearest frontier was walked to and the walk came back, until the
cell had been stood on 8 times.  Now (unrevealed_frontier) a capable arrival that leaves a
neighbour unknown writes the goal off at once.

DECLARED CONSTRUCTED: the policy is the process's next town-arrival checkpoint (20:56:06, the same
character; the checkpoint before the floor was rotated away), given its town board and then each
recorded board of the floor up to START_TURN (the board's observation, policy ``prime``, and the
explore producer ``_explore_step``, open loop).  From there the explore walks alone (closed loop):
the board for a cell is the latest recorded board (up to the fixture's last turn) that stood the
player on it, else the last recorded board with the player moved there; its turn advances 3 game
turns a step and its messages and monsters are cleared.  A cell the real walk never stood on shows
only what the last board shows, so its unknown neighbours stay unknown: those frontiers are
unrevealable here by construction.  The walk ends where the explore steps into a closed door or
rubble (the game would open or dig it; not simulated).

Measured on this construction (STEPS 600, the walk ends at the door (21,115) both ways):
before the change 379 steps, 190 on cells already walked, 107 beyond a cell's second walk, the
most a cell was stood on 8; after 238 steps, 48 on cells already walked, 6 beyond the second,
the most 3.  The cells explored (in the bot's own memory) were 5723 before and 5717 after: the six
cells (2,104), (2,105), (3,106), (4,106), (4,107), (5,107) were seen only by the walks that went on
circling the written-off frontiers around (2..6,103..107).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import collections
import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot import unrevealed_frontier
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "explore-rewalk-unrevealable-1211"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
START_TURN = 5488960
STEPS = 600
GAME_TURNS_A_STEP = 3
MOST_WALKS = 3


def _restored() -> HengbotPolicy:
    policy = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    policy._skill_exp_request_inflight = True
    policy.prime(parse_snapshot(CASE["town"], policy._monrace_knowledge))
    return policy


def _decide(policy, raw):
    snapshot = policy._with_grid_memory(parse_snapshot(raw, policy._monrace_knowledge))
    policy._begin_map_predicate_cache(snapshot)
    policy.prime(snapshot)
    return snapshot, policy._explore_step(snapshot)


def closed_walk():
    """(policy, [cell stood on per step], the cells whose goal was done by being revealed)."""
    policy = _restored()
    revealed = set()
    complete = policy._explore_goal_is_complete

    def noting(snapshot, identity):
        done = complete(snapshot, identity)
        if done:
            revealed.add((identity.position.y, identity.position.x))
        return done

    policy._explore_goal_is_complete = noting
    boards = CASE["boards"]
    last = None
    for raw in boards:
        if raw["turn"] >= START_TURN:
            break
        _decide(policy, raw)
        last = raw
    revealed.clear()
    standing = {}
    for raw in boards:
        standing[(raw["player"]["y"], raw["player"]["x"])] = raw
    cell, turn, stood = (last["player"]["y"], last["player"]["x"]), last["turn"], []
    for _ in range(STEPS):
        raw = copy.deepcopy(standing.get(cell, last))
        raw["player"]["y"], raw["player"]["x"] = cell
        turn += GAME_TURNS_A_STEP
        raw["turn"], raw["messages"] = turn, []
        raw["visible_monsters"], raw["detected_monsters"] = [], []
        snapshot, step = _decide(policy, raw)
        stood.append(cell)
        if step is None:
            break
        grid = snapshot.grid_at(step)
        if grid is None or not grid.passable:
            break
        cell = (step.y, step.x)
    return policy, stood, revealed


class ExploreRewalkUnrevealable1211Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy, cls.stood, cls.revealed = closed_walk()
        cls.walks = collections.Counter(cls.stood)
        cls.causes = cls.policy._exploration_ledger.writeoffs

    def test_no_cell_is_stood_on_more_than_three_times(self):
        self.assertLessEqual(max(self.walks.values()), MOST_WALKS, self.walks.most_common(8))
        beyond = sum(max(0, walks - 2) for walks in self.walks.values())
        self.assertLessEqual(beyond, 10, self.walks.most_common(8))

    def test_the_walk_reaches_the_door_it_reached_before(self):
        self.assertEqual(self.stood[-1], (22, 114))
        self.assertLess(len(self.stood), 300)

    def test_unrevealed_frontiers_are_written_off_on_arrival(self):
        written = {cell for cell, (cause, _turn) in self.causes.items() if cause == unrevealed_frontier.CAUSE}
        self.assertGreaterEqual(len(written), 10, self.causes)
        # Stood on once as the goal; a later walk elsewhere may pass over it once.
        for cell in written:
            self.assertLessEqual(self.walks[cell], 2, (cell, self.walks[cell]))
        self.assertNotIn("visits-exhausted", {cause for cause, _turn in self.causes.values()})

    def test_frontiers_that_arriving_reveals_are_still_explored(self):
        written = {cell for cell, (cause, _turn) in self.causes.items() if cause == unrevealed_frontier.CAUSE}
        self.assertGreaterEqual(len(self.revealed), 3, self.revealed)
        self.assertFalse(self.revealed & written, self.revealed & written)


if __name__ == "__main__":
    unittest.main()
