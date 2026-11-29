"""The Home settles like a shop after two entries at one state (MAINTAINABILITY.md rule 2).

The shops' settlement (a1ffb39991, ``_note_observed_without_operation``) exempted the Home, and six
town:blocked:stage-deadline:home stops went through the exemption: the route named the Home, the
open Home page composed nothing, the bot left and walked back in at the same gold, pack and Home
listing until the stage deadline.  ``_note_home_entry`` counts the Home's entries at one
(gold, pack, Home listing); after the second the Home is settled for the visit
(``_store_settled_for_visit``) and every route reads it through ``_shopping_approach_step``
(``_store_observed_unavailable``), until the gold or the pack changes.

Recorded, replayed through the public ``choose_key`` with the live CLI's rewrites
(replay_town_arrival.cli_driver), each row posting the recorded key:

- ``n1a-537-home-entrance-loop-1125`` (n1-a life-537 2026-11-25 23:09, 40 rows): rows 34 and 37
  enter the Home at one state (home:identify-staff-reserve-no-pack-space,
  home:route-claim-unfulfilled), then '9' off the entrance and '1' back on.  DECLARED CONSTRUCTED:
  the ammo binder's own fix (1ba924f2e1, ``home_take_fits`` in ``_queue_home_ammo_top_up``) is
  answered True so the refused take is bound as when recorded; the replay then decides row 36's
  '1' as recorded.  Revert of the settlement: row 39 decides '1' onto the entrance again.
- ``n1a-545-identify-withdraw-loop-1127`` (n1-a life-545 2026-11-27 03:11, 40 rows): rows 30 and
  34 enter the Home at one state (home:leave-for-pending-withdraw).  On row 37, beside the
  entrance, the Home approach of every requester (and the town plan's stop) answers no step.
  Revert: each answers the entrance (45,123).

Both windows also hold the generic rule: no decision heads into the Home (a step onto its
entrance or a travel to it) at a state the Home was already entered at twice.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import policy_home
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import STORE_HOME, Position
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import TOWN_TRAVEL_STORE_SYMBOLS
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
HOME_ENTRANCE = Position(45, 123)
OFFSETS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1),
           "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
HOME_TRAVEL = "`n" + TOWN_TRAVEL_STORE_SYMBOLS[STORE_HOME]
# The entries at one state after which no route walks into the Home (the shops' limit).
SETTLING_ENTRIES = 2
ROUTES = ({"requester": "home-visit"}, {"requester": "shop-sell"}, {"requester": None},
          {"router_plan_stop": True})


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def is_home(board):
    return board.store is not None and board.store.store_type == STORE_HOME


def entry_state(board):
    store = board.store
    return (board.player.gold, tuple(repr(item) for item in board.inventory),
            (store.stock_num, store.page_top, tuple(repr(item) for item in store.items)))


def heads_home(board, key):
    """Whether an outside decision steps onto a Home entrance or travels to the Home."""
    if board.store is not None or not key:
        return False
    if HOME_TRAVEL in key:
        return True
    offset = OFFSETS.get(key)
    if offset is None:
        return False
    here = board.player.position
    grid = board.grid_at(Position(here.y + offset[0], here.x + offset[1]))
    return grid is not None and grid.store_number == STORE_HOME


def ammo_binder_admits_as_recorded():
    """DECLARED CONSTRUCTED: the 537 binder check (1ba924f2e1) answers True, as when recorded."""
    real = policy_home.home_take_fits

    def fits(*args, **kwargs):
        if sys._getframe(1).f_code.co_name == "_queue_home_ammo_top_up":
            return True
        return real(*args, **kwargs)
    return mock.patch.object(policy_home, "home_take_fits", fits)


def replay(fixture, *, probe_rows=()):
    """[(row, recorded, board, key, reason)] and {row: {route: step}} for ``probe_rows``."""
    rows, probes = [], {}
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURES / fixture, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            if index in probe_rows:
                probes[index] = {}
                for route in ROUTES:
                    probe = restore_checkpoint_bytes(HengbotPolicy, checkpoint_bytes(policy))
                    with contextlib.redirect_stdout(io.StringIO()):
                        probes[index][repr(route)] = probe._shopping_approach_step(
                            board, STORE_HOME, **route)
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason))
            post(policy, recorded["key"])
    return rows, probes


class GenericHomeEntries:
    rows: list

    def test_no_decision_heads_into_the_home_at_a_state_entered_twice(self):
        entries, inside, listing = {}, False, None
        for index, _recorded, board, key, reason in self.rows:
            if is_home(board):
                if not inside:
                    state = entry_state(board)
                    entries[state] = entries.get(state, 0) + 1
                    listing = state[2]
                inside = True
                continue
            if board.store is None:
                inside = False
            if listing is None or not heads_home(board, key):
                continue
            state = (board.player.gold, tuple(repr(item) for item in board.inventory), listing)
            with self.subTest(row=index, key=key, reason=reason):
                self.assertLess(entries.get(state, 0), SETTLING_ENTRIES)

    def test_no_decision_halts_the_town(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(reason.startswith("town:blocked"), reason)


class HomeEntranceLoop537Test(GenericHomeEntries, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ammo_binder_admits_as_recorded():
            cls.rows, _probes = replay("n1a-537-home-entrance-loop-1125")

    def test_the_recorded_loop_is_reproduced(self):
        index, recorded, board, key, reason = self.rows[36]
        self.assertEqual((recorded["key"], key, reason), ("1", "1", "shop:approach"))
        self.assertTrue(heads_home(board, key))
        self.assertEqual(entry_state(self.rows[34][2]), entry_state(self.rows[37][2]))

    def test_the_third_walk_back_onto_the_entrance_is_not_taken(self):
        _index, recorded, board, key, reason = self.rows[39]
        self.assertEqual(recorded["key"], "1")
        self.assertFalse(heads_home(board, key), (key, reason))


class IdentifyWithdrawLoop545Test(GenericHomeEntries, unittest.TestCase):
    PROBE_ROW = 37  # beside the entrance after the entries of rows 30 and 34

    @classmethod
    def setUpClass(cls):
        cls.rows, cls.probes = replay("n1a-545-identify-withdraw-loop-1127",
                                      probe_rows=(cls.PROBE_ROW,))

    def test_the_two_entries_are_at_one_state(self):
        self.assertTrue(is_home(self.rows[30][2]) and is_home(self.rows[34][2]))
        self.assertEqual(entry_state(self.rows[30][2]), entry_state(self.rows[34][2]))

    def test_every_route_to_the_home_is_settled(self):
        board = self.rows[self.PROBE_ROW][2]
        self.assertEqual(board.grid_at(HOME_ENTRANCE).store_number, STORE_HOME)
        for route, step in self.probes[self.PROBE_ROW].items():
            with self.subTest(route=route):
                self.assertIsNone(step)


if __name__ == "__main__":
    unittest.main()
