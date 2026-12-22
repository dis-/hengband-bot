"""While the Home is full, the pack ends no dive and loot without room stays (2026-12-22).

Recorded: n1-a life-550 (Amberite Chaos-Warrior Lv50), the 07:55:01 town arrival of the live3 capture
(fixture tests/fixtures/n1a-550-packfull-live3-1222, build ff5473c1a): the dive came back from
Angband 59-60F under "pack-full" with 0 free slots, the Home at 240 of 240.  The 08:54:17 dive of
the live4 capture ended the same way one pickup later (one unidentified ring filled the last slot,
``identify:pack-pressure`` read on it, then ``return:recall``): its pack-full return is the same
answer, dive_haul ``filled_pack``.

Dungeon boards cannot be replayed: the decision logs keep the inventory, the floor and the reason of
each dungeon row, not the grids, and the town-arrival checkpoint starts at the arrival.  So the
owners are asked directly with the restored arrival policy (its Home knowledge as the dive held it)
and the arrival board's recorded pack.

DECLARED hand-given values:
- the dungeon board is the arrival board (journal row 0) with ``town_flag`` False and ``floor_key`` Angband 59F
  (the arrival board is the only full board of that pack the checkpoint keeps);
- the dive's start stacks (dive_haul ``START_STACKS``) are the board's stacks less one unidentified
  stack, the last unidentified one (the 08:54 shape: the dive's one pickup, there a ring, made the
  new stack; this pack holds no unidentified ring);
- "the Home not full": the capacity fact (239, 240) and the census forgotten;
- the floor pile: one found item of the ring tval at a cell off the board's grids.
Not verified here: the live dive after resume (the next floor's pickups, the other return lines).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import gzip
import lzma
import os
import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import dive_haul, home_full_dive, pack_full_room
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import Position, SV_STAFF_IDENTIFY, TVAL_RING, TVAL_STAFF
from hengbot.policy_constants import PACK_CAPACITY
from hengbot.runtime_paths import RUNTIME_DIR_ENV
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, decisions, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-packfull-live3-1222"
DEPTH = 59


class N1a550NoLootReturn1222Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the dungeon board, start stacks, Home room and floor pile (module docstring)
        holder = TemporaryDirectory()
        cls.holder = holder
        paths = mock.patch.dict(os.environ, {RUNTIME_DIR_ENV: holder.name,
                                             HOME_HISTORY_DIR_ENV: holder.name})
        paths.start()
        cls.addClassCleanup(paths.stop)
        visit = Path(holder.name) / "town-arrival"
        visit.mkdir()
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        runtime = Path(holder.name) / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        adopt_calibration(policy, FIXTURE / "_character_calibration_path", runtime)
        _record, supply = next(iter(decisions(policy, visit, runtime)))
        arrival = supply()
        cls.arrival = arrival
        cls.board = replace(arrival, town_flag=False, floor_key=(1, DEPTH, arrival.floor_key[2]))
        cls.policy = policy

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def _start_less_one_ring(self):
        stacks = Counter((item.tval, item.sval) for item in self.board.inventory)
        ring = next((item for item in reversed(self.board.inventory) if not item.known),
                    self.board.inventory[-1])
        stacks[(ring.tval, ring.sval)] -= 1
        setattr(self.policy, dive_haul.START_STACKS, stacks)

    def _home_not_full(self):
        return mock.patch.multiple(self.policy, _home_capacity_observation=(239, 240),
                                   _home_knowledge_current=False)

    def test_recorded_shape(self):
        self.assertEqual(len(self.board.inventory), PACK_CAPACITY)
        self.assertTrue(self.policy._equipment_home_full(self.board))

    def test_full_home_pack_full_ends_no_dive(self):
        # main: True (the pack-full return, and the stairs refused).
        self._start_less_one_ring()
        self.assertFalse(dive_haul.filled_pack(self.policy, self.board))

    def test_room_in_home_keeps_the_pack_full_return(self):
        self._start_less_one_ring()
        with self._home_not_full():
            self.assertFalse(self.policy._equipment_home_full(self.board))
            self.assertTrue(dive_haul.filled_pack(self.policy, self.board))

    def test_ring_pile_needing_a_slot_is_left_while_home_full(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the found ring pile off the board (module docstring)
        cell = Position(200, 300)  # off the 66x198 map: no grid of the board
        self.assertNotIn(cell, self.board.grids)
        board = replace(self.board, found_items=((cell.y, cell.x, 1, TVAL_RING),),
                        found_item_ids={})
        self.assertTrue(home_full_dive.kept_out(self.policy, board, cell))
        with self._home_not_full():
            self.assertFalse(home_full_dive.kept_out(self.policy, board, cell))
        # In town the rule does not apply (town_pack_budget owns the town piles).
        self.assertFalse(home_full_dive.kept_out(self.policy, self.arrival, cell))

    def test_identify_staff_is_never_a_room_sale(self):
        # Decision B (coordinator 2026-12-22): sold at 420, bought back at 710 the same visit.
        staffs = [item for item in self.arrival.inventory
                  if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY]
        self.assertTrue(staffs)
        wares = pack_full_room.candidates(self.policy, self.arrival)
        self.assertFalse(any(pack_full_room.is_identify_staff(item) for item in wares))


if __name__ == "__main__":
    unittest.main()
