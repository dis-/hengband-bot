"""n1-a life-546: the closed equipment transaction kept asking for the Home, then the town waited.

n1-a life-546 (Amberite Rogue CL44, gold 20989, build bot-9c0ecae04) stopped at loop-detected in
town on 2026-11-30 11:31:55.  Row 9 the Home deposit (``_find_home_deposit``: the surplus Dwarven
Shovel, no mining set) staged ``ds`` while the equipment transaction's next action was the deposit
of the same shovel; row 10 posted it, and on row 12 the transaction found the shovel gone from the
pack (equipment-transaction:deposit-missing), closed itself for the visit
(``_equipment_transaction_visit_closure``) and failed the shovel.  The crowded-pack catalogue
acquisition (20 stacks; ``equipment:acquire-home-catalog``) did not read the closure: rows 13-17
walked into the Home twice more under equipment-transaction:travel-home / catalogue-request-knowledge
(the Home's unsuccessful passes 1 -> 2, the same entry state settled the Home), and the Home's third
unsuccessful pass (row 28, home:identify-staff-reserve-no-pack-space) blocked it for the visit
(TOWN_STOP_PASS_LIMIT 3).  The town end's ``_terminal_equipment_blocker`` named the closed work's
Home as town:blocked:equipment-home-unavailable (the preparation's blocker
equipment-transaction-failed has no result), and ``_town_blocked_key`` stepped off the shop door
('7', row 31) and waited ('5', rows 32-54) until the loop detector.

Fixture ``n1a-546-equip-home-1130`` (tests/extract_n1a_546_equip_home_1130_fixture.py): the
town-arrival checkpoint, the visit's 55 decisions and the dump the game wrote for row 20, replayed
through the public ``choose_key`` with the live CLI's rewrites (replay_town_arrival.cli_driver).
Each row posts what the live CLI sent: the driver's key when the replay decides the recorded key
(row 14: the forgiven owner retirement's ESC, cli._handle_owner_retirement), else the recorded key.
Before the fix the replay decides every row as recorded.

- The fix: the equipment work's routes to the Home read one answer
  (``_equipment_home_work_deferred``: the visit closed the transaction, or the Home's bound refuses
  equipment work), and the terminal blocker names no Home unavailability (the optional equipment
  leaf departs on the worn loadout at the town end).  No decision after row 12 asks the Home for
  the equipment catalogue, and none is town:blocked:equipment-home-unavailable.
- Generic, over the window: no town:blocked:* reason that is no final stop goes out on a step, a
  wait or a rest (town_blocked_carry).
- DECLARED CONSTRUCTED (the terminal blocker names equipment-home-unavailable again, the state
  before the fix): the carry seam lets the block step off the shop door under
  town:entrance-step-off:town:blocked:equipment-home-unavailable on row 31 and halts it on row 32
  (no key), where the live bot waited 23 times.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_constants import (
    DIRECTION_KEYS, POLICY_FINAL_STOP_PREFIXES, POLICY_FINAL_STOP_REASONS, WAIT_KEY,
)
from replay_town_arrival import cli_driver
from support.home_headroom_1201 import before_head_room
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-equip-home-1130"
DUMP_FILE = "character-dump-row20.txt.xz"
# Row 20 posts the periodic ``C`` dump; the next board reads the file the game wrote for it.
DUMP_ROW = 20
DEPOSIT_MISSING_ROW = 12
FIRST_BLOCKED_ROW = 31
ROWS = 55
DEPOSIT_MISSING = "equipment-transaction:deposit-missing"
HOME_UNAVAILABLE = "town:blocked:equipment-home-unavailable"
# The closed transaction's catalogue acquisition (policy ``_home_catalogue_work_key`` and its routes).
CATALOGUE_REASONS = frozenset({
    "equipment-transaction:travel-home", "equipment-transaction:travel-home:await-entry",
    "equipment-transaction:acquire-home-catalog",
    "equipment-transaction:catalogue-request-knowledge",
    "equipment-transaction:catalogue-await-knowledge",
    "equipment-transaction:home-catalog-acquired",
})
STEP_OFF = "town:entrance-step-off:"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def replay():
    """[(row, recorded, board, key, reason)], each row posting what the live CLI sent."""
    rows = []
    # DECLARED CONSTRUCTED: replayed under the Home rules it was recorded with (the 2026-12-01
    # head-room fix changes this full-Home visit, tests/support/home_headroom_1201.py).
    with TemporaryDirectory() as scratch, before_head_room():
        driver = cli_driver(Path(scratch))
        policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
        for index, (recorded, supply) in enumerate(steps):
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                decided = policy.choose_key(board)
                reason = policy.last_reason
                key = driver(policy, board, decided)
            rows.append((index, recorded, board, decided, reason))
            same = (decided, reason) == (recorded["key"], recorded["reason"])
            post(policy, key if same else recorded["key"])
            if index == DUMP_ROW:
                Path(policy._character_dump_path).write_bytes(
                    lzma.decompress((FIXTURE / DUMP_FILE).read_bytes()))
    return rows


def blocked_off_halt(key, reason):
    """A town:blocked:* reason that is no final stop, on a step, a wait or a rest."""
    final = reason in POLICY_FINAL_STOP_REASONS or reason.startswith(POLICY_FINAL_STOP_PREFIXES)
    holds = bool(key) and (key == WAIT_KEY or key.startswith("R"))
    return (reason.startswith("town:blocked:") and not final
            and (key in DIRECTION_KEYS.values() or holds))


class GenericBlockedCarryRule:
    rows: list

    def test_no_blocked_reason_carries_a_step_or_a_wait(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertFalse(blocked_off_halt(key, reason), reason)


class Fixed546Test(GenericBlockedCarryRule, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = replay()

    def test_the_recorded_window_is_the_loop(self):
        self.assertEqual(len(self.rows), ROWS)
        self.assertEqual(self.rows[DEPOSIT_MISSING_ROW][1]["reason"], DEPOSIT_MISSING)
        self.assertEqual(self.rows[DEPOSIT_MISSING_ROW][4], DEPOSIT_MISSING)
        for index in range(FIRST_BLOCKED_ROW, ROWS):
            with self.subTest(row=index):
                self.assertEqual(self.rows[index][1]["reason"], HOME_UNAVAILABLE)
        self.assertEqual({self.rows[index][1]["key"] for index in range(FIRST_BLOCKED_ROW + 1, ROWS)},
                         {WAIT_KEY})

    def test_the_closed_transaction_asks_the_home_no_more(self):
        for index, _recorded, _board, key, reason in self.rows[DEPOSIT_MISSING_ROW + 1:]:
            with self.subTest(row=index, key=key):
                self.assertNotIn(reason, CATALOGUE_REASONS)

    def test_the_home_unavailability_is_no_town_block(self):
        for index, _recorded, _board, key, reason in self.rows:
            with self.subTest(row=index, key=key):
                self.assertNotIn(HOME_UNAVAILABLE, reason)


class TerminalBlockerCarry546Test(unittest.TestCase):
    """DECLARED CONSTRUCTED: the terminal blocker names equipment-home-unavailable (before the fix)."""

    @classmethod
    def setUpClass(cls):
        original = HengbotPolicy._terminal_equipment_blocker

        def named(self, snapshot):
            original(self, snapshot)
            return ("equipment-home-unavailable" if self._equipment_home_work_deferred()
                    else None)

        with mock.patch.object(HengbotPolicy, "_terminal_equipment_blocker", named):
            cls.rows = replay()

    def test_the_block_steps_off_the_door_then_halts(self):
        _index, _recorded, _board, key, reason = self.rows[FIRST_BLOCKED_ROW]
        self.assertEqual((key, reason), ("7", STEP_OFF + HOME_UNAVAILABLE))
        _index, _recorded, _board, key, reason = self.rows[FIRST_BLOCKED_ROW + 1]
        self.assertEqual((key, reason), (None, HOME_UNAVAILABLE))

    def test_no_blocked_reason_carries_a_step_or_a_wait(self):
        GenericBlockedCarryRule.test_no_blocked_reason_carries_a_step_or_a_wait(self)

# DECLARED HELD (2026-12-02): this arrival came from dungeon 12 42F with the Identify-staff stockout
# set still open (fundraising mode prepare); the recorded build kept it, and the visit's swap and
# Home loop were recorded under it.  Since town_end_mining ``carry`` (2026-12-02) a set that
# outlived an ordinary dive ends on the arrival, which changes the visit before the loop this
# module replays, so the replay keeps the recorded set (test_n1a_546_recall_ready_1202_recorded
# holds the new rule).
_MINING_SET_HELD = []


def setUpModule():
    from unittest import mock as _mock
    from hengbot import town_end_mining as _town_end_mining
    patcher = _mock.patch.object(_town_end_mining, "_dive_floor", lambda *_args: False)
    patcher.start()
    _MINING_SET_HELD.append(patcher)


def tearDownModule():
    while _MINING_SET_HELD:
        _MINING_SET_HELD.pop().stop()


if __name__ == "__main__":
    unittest.main()
