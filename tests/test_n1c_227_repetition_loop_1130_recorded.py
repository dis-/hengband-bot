"""n1-c life-227: the repetition remedy walked to an entrance whose entry it refused, and back.

n1-c life-227 (Zombie Magic-Eater CL9, build bot-95b58fae3) stopped at loop-detected in town on
2026-11-30 07:33:49.  The visit shelved the shovel at its start (row 3, no mining set then; owner
2026-11-04 「採掘に行かない時はシャベルも仕舞う」).  The purchases then opened a mining set
(``_fundraising_mode`` prepare, no digger carried), and on each Home pass the digger filer
(``_queue_standing_home_digger``) queued that shovel and set ``_home_digger_withdraw_pending``
(rows 95, 99, 106, 110).  The take refused it as a round trip (home_take_admission ROUND_TRIP,
home_round_trip, aa7eb9feb4: a stack deposited this visit is not taken out) and stepped off
(town:entrance-step-off:home:atomic-withdraw-round-trip), leaving the digger flag set.  The town
end forced the departure waiving digger_withdrawal_resolved (OPTIONAL), and town:repetition-depart
walked to the Yeek cave entrance (31, 150); there the town-to-dungeon boundary
(``_dungeon_entry_allowed``) refused the entry on the still-pending digger take, the refusal's
wait was rewritten into a step-off (still town:blocked:repetition), and the route walked back,
one step each, from row 143 until the loop detector fired (row 172).

Fixture ``n1c-227-repetition-loop-1130`` (tests/extract_n1c_227_repetition_loop_1130_fixture.py):
the town-arrival checkpoint and the visit's 173 decisions, replayed through the public
``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver), each row posting the
recorded key.

- The fix: the digger filer asks the take's own admission (home_take_admission ``admit``) as the
  module says every filer does, and a refused digger take clears its pending flag as the pack
  budget's refusal does.  No decision queues the shelved shovel, none steps off Home for a round
  trip, and none walks under a repetition reason.
- DECLARED CONSTRUCTED (the filer queues the shovel and the refused take leaves the flag set, the
  state before the fix): the repetition remedy's route toward the entrance is taken only while its
  entry would be made (``_repetition_walk_in_open``), so no decision off the entrance walks under
  town:repetition-depart.

The fixed run holds the generic rule over the window: no position is entered three times or more
by movement keys chosen under a town:*repetition* reason.  The constructed run does not: each
recorded board of rows 143-171 puts the character back on the entrance, whose refused entry steps
off (the envelope seam's step-off keeps the blocked reason); live, nothing walks it back.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import departure_leaf_classes, policy_equipment
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import DIRECTION_DELTAS
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-227-repetition-loop-1130"
DIGGER_QUEUE_ROWS = (95, 99, 106, 110)
ENTRANCE = (31, 150)
FIRST_ALTERNATION_ROW = 143
# The loop detector's evidence: a cell entered this often by the remedy's own keys is a loop.
REVISIT_LIMIT = 3
DIGGER_QUEUE_REASON = "home:queue-digging-tool-withdraw"
ROUND_TRIP_STEP_OFF = "town:entrance-step-off:home:atomic-withdraw-round-trip"
DEPART_WALK_REASON = "town:repetition-depart"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay():
    """[(row, recorded, board, key, reason)], each row posting the recorded key."""
    rows = []
    with TemporaryDirectory() as scratch:
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((index, recorded, board, key, policy.last_reason))
            post(policy, recorded["key"])
    return rows


def sticky_digger_flag():
    """A ``_home_digger_withdraw_pending`` that a refusal cannot clear once set (before the fix)."""
    name = "_home_digger_withdraw_pending"

    def get(self):
        return self.__dict__.get(name, False)

    def put(self, value):
        if value or not self.__dict__.get("_sticky_digger_set", False):
            self.__dict__[name] = value
        if value:
            self.__dict__["_sticky_digger_set"] = True

    return property(get, put)


def repetition_movement(key, reason):
    return bool(key) and key in DIRECTION_DELTAS and reason.startswith("town:") and "repetition" in reason


class GenericRepetitionRule:
    rows: list

    def test_no_cell_is_entered_three_times_by_repetition_keys(self):
        entered = Counter()
        for _index, _recorded, board, key, reason in self.rows:
            if repetition_movement(key, reason):
                dy, dx = DIRECTION_DELTAS[key]
                here = board.player.position
                entered[(here.y + dy, here.x + dx)] += 1
        crowded = {cell: count for cell, count in entered.items() if count >= REVISIT_LIMIT}
        self.assertEqual(crowded, {})


class Fixed227Test(GenericRepetitionRule, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()

    def test_the_recorded_window_is_the_loop(self):
        _index, recorded, board, _key, _reason = self.rows[FIRST_ALTERNATION_ROW]
        self.assertEqual(recorded["reason"], "town:blocked:repetition")
        self.assertEqual((board.player.position.y, board.player.position.x), ENTRANCE)
        for row in DIGGER_QUEUE_ROWS:
            with self.subTest(row=row):
                self.assertEqual(self.rows[row][1]["reason"], DIGGER_QUEUE_REASON)

    def test_the_shelved_shovel_is_not_queued_again(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertNotEqual(reason, DIGGER_QUEUE_REASON)
                self.assertNotEqual(reason, ROUND_TRIP_STEP_OFF)

    def test_no_blocked_reason_walks(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(reason.startswith("town:blocked:") and key in DIRECTION_DELTAS,
                                 reason)


class RefusedEntryWalk227Test(unittest.TestCase):
    """DECLARED CONSTRUCTED: the filer queues the shelved shovel and its refusal leaves the flag,
    and the boundary refuses the entry on it even for a committed departure (the state before
    n1-c life-233's fix, departure_leaf_classes ``boundary_holds``: the refused entry this class
    pins)."""

    @classmethod
    def setUpClass(cls):
        admits_all = SimpleNamespace(admit=lambda *_args, **_kwargs: True)
        with mock.patch.object(policy_equipment, "home_take_admission", admits_all), \
                mock.patch.object(departure_leaf_classes, "boundary_holds",
                                  lambda *_args: True), \
                mock.patch.object(HengbotPolicy, "_home_digger_withdraw_pending",
                                  sticky_digger_flag(), create=True):
            cls.rows = replay()

    def test_the_take_is_queued_and_refused_as_recorded(self):
        for row in DIGGER_QUEUE_ROWS:
            index, recorded, _board, key, reason = self.rows[row]
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], DIGGER_QUEUE_REASON))

    def test_no_walk_toward_an_entry_that_is_refused(self):
        for index, _recorded, board, key, reason in self.rows:
            here = (board.player.position.y, board.player.position.x)
            with self.subTest(row=index, key=key):
                self.assertFalse(reason == DEPART_WALK_REASON and here != ENTRANCE, (here, reason))


if __name__ == "__main__":
    unittest.main()
