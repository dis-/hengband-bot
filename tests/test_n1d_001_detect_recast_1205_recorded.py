"""Angband 30F on n1-d life-001 (2026-12-05 09:17): the absorbed detections cast again and again.

The chain (Zombie Magic-Eater Lv31, HP 503/503, build bot-5cb8dbfd4):

 * 2131635-2131661 (Angband 30F, the floor before): a マインド・フレイヤー's gaze drained the INT from 12 to 6
   (「ひどく無知になった気がする。」 three times), stat index 9 to 3.  At index 3 adj_mag_fail is 99
   (player-status-table.cpp), so every absorbed power is at the cap of 95% failure
   (cmd-item/cmd-magiceat.cpp:482-496); the power lists the bot read afterwards showed 95 for every row.
   The town visit that followed (2139543-2141060) found no 知能復活の薬 on the shelves it saw, so the
   INT stayed drained.
 * 2141371 (30F, landed at (26,15)): the new-floor rows (me_powers: Detect Evil, Detect Traps, Magic
   Mapping) and the dark-room Light were cast 5 times each at every cell (FAILURES_PER_PLACE, the place
   memory), each failure a turn and no charge (「呪文をうまく唱えられなかった！」), then one step on and the
   same again: 63 casts, 59 of the 62 answered failed, between the 4 cells the loop guard named.  Nothing forgot a
   use: the memory recorded each failure and each of the 3 uses (Magic Mapping at (26,15), Light at
   (25,13), Detect Evil at (26,11)); the place it counts by is what each step renewed.

Now (me_powers ``settles``, the caster rows' line): a utility row is cast only at
``me_capability.RELIABLE_MIN_SUCCESS`` or better by the game's rate on this board.  At 5% the rows are
not cast and the floor is explored.

Recorded: tests/fixtures/n1d-001-detect-recast-1205 (tests/extract_n1d_001_detect_recast_1205_fixture.py):
the same process's town-arrival checkpoint (09:16:51, turn 2139543), the last two town boards (the
Recall read and awaited), every board of the 30F floor to the stop, and the decisions from the Recall on.

DECLARED CONSTRUCTED: the policy is the arrival checkpoint fed the two recorded town boards (the town
visit's other boards are not replayed; they end the return the checkpoint was taken in, as the town's
observation does).  A board decided at a cell is the latest recorded board there.  ``RestoredIntTest``
rewrites every displayed row to 5% failure (near what an undrained INT 18, stat index 15, gives: the
adj_mag_fail floor there is 6) and answers each cast with the game's receipt of a failure or a use on
the unchanged board.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import me_capability, me_powers
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.me_menu import USE_FAILED
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-001-detect-recast-1205"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
LANDED_TURN = 2141371
STOP_TURN = 2142158
FAILED = "呪文をうまく唱えられなかった！"
# The cells of the loop guard's stop and the landing cell.
LOOP_CELLS = ((25, 12), (25, 13), (25, 14), (26, 11))
LANDING = (26, 15)
UTILITY_ROWS = tuple(power for power in me_powers.POWERS if not power.against_hostile)
# A player turn at normal speed (the recorded casts were 5 to 15 game turns apart).
GAME_TURNS_A_CAST = 10


def _policy() -> HengbotPolicy:
    """The arrival checkpoint fed the last two recorded town boards (the Recall read and awaited).

    Each restore gets a Home history directory of its own: the session's shared one may hold a
    longer history written by an earlier module of the same test process, and the restored
    policy's first save would then refuse to shrink it (home_disposal._save_history; this module
    failed only when batched, 2026-12-10).
    """
    history = Path(tempfile.mkdtemp(prefix="n1d-001-history-"))
    with mock.patch.dict(os.environ, {HOME_HISTORY_DIR_ENV: str(history)}):
        deciding = restore_checkpoint_bytes(HengbotPolicy, lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
    for raw in CASE["boards"]:
        if raw["floor"].get("in_town"):
            decide(deciding, raw)
    return deciding


def board_at(cell, turn=None):
    """DECLARED CONSTRUCTED: the latest recorded floor board standing the player on ``cell``."""
    found = [raw for raw in CASE["boards"]
             if not raw["floor"].get("in_town") and (raw["player"]["y"], raw["player"]["x"]) == tuple(cell)]
    raw = copy.deepcopy(found[-1])
    if turn is not None:
        raw["turn"] = turn
    raw["messages"] = []
    return raw


def decide(deciding, raw):
    snapshot = parse_snapshot(raw, deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def answered(raw, reason, *, failed, turn):
    """DECLARED CONSTRUCTED: the same board after the game carried out (or failed) the cast ``reason``
    owned: the turn passed and the executor's receipt (input_executor: ``_completed_operation_owner``,
    me_menu.USE_FAILED for 「呪文をうまく唱えられなかった！」)."""
    raw = copy.deepcopy(raw)
    raw["turn"] = turn
    raw["_completed_operation_owner"] = reason
    raw["_completed_operation_receipt"] = {"refusal": USE_FAILED if failed else None}
    raw["messages"] = [{"text": FAILED}] if failed else []
    return raw


def is_cast(key) -> bool:
    return key[:2] in ("mA", "mB", "mC")


class TheRecordingTest(unittest.TestCase):

    def test_the_floor_was_casts_at_ninety_five_percent_failure(self):
        floor = [row for row in CASE["recorded"] if row["turn"] >= LANDED_TURN and row["reason"] != "loop-detected"]
        casts = [row for row in floor if row["reason"].startswith(me_powers.REASON + ":")]
        self.assertEqual(len(floor), 78)
        self.assertEqual(len(casts), 63)
        # Each cast's outcome is the next decision's first message (the failure's count tag after it);
        # the last cast's is not recorded.
        outcomes = [next_row["messages"][:1] for row, next_row in zip(floor, floor[1:])
                    if row["reason"].startswith(me_powers.REASON + ":")]
        failures = sum(1 for first in outcomes if first and first[0].startswith(FAILED))
        self.assertEqual((len(outcomes), failures), (62, 59))
        self.assertLessEqual({tuple(row["position"]) for row in floor[-30:]}, set(LOOP_CELLS))
        self.assertEqual(CASE["recorded"][-1]["reason"], "loop-detected")

    def test_the_int_was_drained_and_every_row_read_ninety_five(self):
        raw = board_at(LOOP_CELLS[-1])
        intelligence = raw["player"]["stats"]["int"]
        self.assertEqual((intelligence["index"], intelligence["use"], intelligence["max"], intelligence["drained"]),
                         (3, 6, 18, True))
        self.assertEqual((raw["player"]["level"], raw["player"]["status"]["stun_rank"]), (31, 0))
        deciding = _policy()
        snapshot = parse_snapshot(raw, deciding._monrace_knowledge)
        for power in UTILITY_ROWS:
            if me_capability.observed_row(deciding, *power.ident) is not None:
                self.assertEqual(me_powers.stunned_success(deciding, snapshot, power.ident), 5, power.effect)


class NoCastAtFivePercentTest(unittest.TestCase):
    """A restart deciding the recorded boards: the landing, and each cell of the stop."""

    @classmethod
    def setUpClass(cls):
        cls.decided = {}
        for cell in (LANDING, *LOOP_CELLS):
            deciding = _policy()
            _snapshot, key, reason = decide(deciding, board_at(cell, STOP_TURN))
            cls.decided[cell] = (key, reason)

    def test_no_utility_power_is_cast(self):
        for cell, (key, reason) in self.decided.items():
            self.assertFalse(is_cast(key), (cell, key, reason))
            self.assertFalse((reason or "").startswith(me_powers.REASON + ":"), (cell, key, reason))

    def test_the_landing_is_explored(self):
        deciding = _policy()
        _snapshot, key, reason = decide(deciding, board_at(LANDING, LANDED_TURN))
        self.assertEqual((key, reason), ("7", "explore"))

    def test_the_whole_recorded_floor_sends_no_utility_cast(self):
        deciding = _policy()
        for raw in CASE["boards"]:
            if raw["floor"].get("in_town"):
                continue
            _snapshot, key, reason = decide(deciding, copy.deepcopy(raw))
            self.assertFalse(is_cast(key), (raw["turn"], key, reason))


class RestoredIntTest(unittest.TestCase):
    """The same landing with the lists shown at 5% failure: the casts are still sent, a use settles its
    row's need and a failure is retried at the place up to FAILURES_PER_PLACE."""

    @staticmethod
    def restored():
        """DECLARED CONSTRUCTED: every displayed row at 5% failure (``fail``/``success``)."""
        deciding = _policy()
        lists = {}
        for kind, (turn, rows) in deciding._me_device_lists.items():
            lists[kind] = (turn, [dict(row, fail=5, success=95) for row in rows])
        deciding._me_device_lists = lists
        return deciding

    def test_a_use_settles_the_new_floor_row(self):
        deciding = self.restored()
        raw = board_at(LANDING, LANDED_TURN)
        _snapshot, key, reason = decide(deciding, raw)
        self.assertEqual((key, reason), ("mAp", "me-power:new-floor:detect-evil"))
        _snapshot, key, next_reason = decide(deciding, answered(raw, reason, failed=False,
                                                                turn=LANDED_TURN + GAME_TURNS_A_CAST))
        self.assertNotEqual(next_reason, reason)
        self.assertEqual(next_reason, "me-power:new-floor:detect-traps")

    def test_failures_are_retried_up_to_the_place_bound(self):
        deciding = self.restored()
        raw = board_at(LANDING, LANDED_TURN)
        _snapshot, key, reason = decide(deciding, raw)
        sent = [reason]
        turn = LANDED_TURN
        for _ in range(me_powers.FAILURES_PER_PLACE + 1):
            turn += GAME_TURNS_A_CAST
            _snapshot, key, reason = decide(deciding, answered(raw, deciding.last_reason, failed=True, turn=turn))
            sent.append(reason)
        self.assertEqual(sent.count("me-power:new-floor:detect-evil"), me_powers.FAILURES_PER_PLACE)
        self.assertEqual(sent[me_powers.FAILURES_PER_PLACE], "me-power:new-floor:detect-traps")


if __name__ == "__main__":
    unittest.main()
