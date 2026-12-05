"""An absorbed utility power is sent again on an unchanged board only while the game would carry it out.

n1-d life-001 stopped on 2026-12-05 09:17 (Angband 30F, loop-detected): its INT drained to 6 put every
absorbed power at the cap of 95% failure (cmd-item/cmd-magiceat.cpp:482-496), and the new-floor
detections, the Magic Mapping and the dark-room Light were cast 5 times at each cell, a turn each, the
place memory renewed by every step (tests/test_n1d_001_detect_recast_1205_recorded.py).  The class: a
need of an absorbed power that the same cast seldom settles, the same cast re-sent on an unchanged board.

The property (the check before deploy): every recorded Magic-Eater dungeon board below goes through the
real ``choose_key``, and the game answers each absorbed cast the policy sends with its worst answer --
「呪文をうまく唱えられなかった！」 on the same board, one player turn later (``failed``) -- until the policy
sends something else.  Whichever owner sends it (the detector reads the key, not the reason):

 * every send of a utility row's power (me_powers ``POWERS`` not ``against_hostile``: detection,
   mapping, light, disarming) is one the game carries out at ``me_capability.RELIABLE_MIN_SUCCESS`` or
   better by its rate on that board (me_powers ``stunned_success``, the one owner of the game's rate);
 * the same cast is sent at most ``me_powers.FAILURES_PER_PLACE`` times in a row on the unchanged board;
 * answered with a use instead (``used``), the same cast is not sent again for the same reason on the
   unchanged board (the use settles the need it was sent for).

Covered: n1-d life-001's 30F floor as recorded (the drained INT, every board), the same floor with the
lists shown at 5% failure (constructed, test_n1d_001_detect_recast_1205_recorded ``RestoredIntTest``;
its landing boards),
and n1-c life-220's 49F arrival (test_me_trap_detect_beside_harmless_1122_recorded: Lv32, the rates
the game showed).

DECLARED CONSTRUCTED: the answer boards (the recorded board with the turn advanced, the executor's
receipt ``_completed_operation_owner`` / ``_completed_operation_receipt``, me_menu.USE_FAILED for a
failure), as test_n1d_001_detect_recast_1205_recorded ``answered``.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import pickle
import unittest
from unittest import mock

from hengbot import me_capability, me_powers
from hengbot.model import parse_snapshot
from tests import test_me_trap_detect_beside_harmless_1122_recorded as n1c_220
from tests import test_n1d_001_detect_recast_1205_recorded as n1d_001

GAME_TURNS_A_CAST = n1d_001.GAME_TURNS_A_CAST
# The restored floor's boards replayed: the landing cell's (the recorded player stood on (26,15) for its
# first 29 boards), where every new-floor row and the dark-room Light come due.
RESTORED_BOARDS = 29
# The absorbed casts by their key's head ("m" + kind letter + power letter).
UTILITY = {power.key: power for power in me_powers.POWERS if not power.against_hostile}


def _quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call(*args)


def _decide(policy, raw):
    snapshot = parse_snapshot(raw, policy._monrace_knowledge)
    key = str(_quiet(policy.choose_key, snapshot))
    if hasattr(policy, "confirm_key_posted"):
        policy.confirm_key_posted(key)
    return snapshot, key, policy.last_reason


class _Findings:
    """What the property found: [(case, turn, key, reason, why)], and the casts it saw."""

    def __init__(self):
        self.found = []
        self.casts = 0

    def check_send(self, case, policy, snapshot, key, reason):
        power = UTILITY.get(key[:3])
        if power is None:
            return
        self.casts += 1
        rate = me_powers.stunned_success(policy, snapshot, power.ident)
        if rate is not None and rate < me_capability.RELIABLE_MIN_SUCCESS:
            self.found.append((case, snapshot.turn, key, reason, f"sent at {rate}%"))

    def answer(self, case, policy, raw, snapshot, key, reason):
        """Answer the cast ``key`` with failures on the unchanged board until something else is sent;
        then, on a copy of the policy before the first answer, with a use.  Returns the last decision."""
        before = pickle.dumps(policy)
        turn, sent = raw["turn"], 1
        while key[:3] in UTILITY:
            turn += GAME_TURNS_A_CAST
            snapshot, next_key, next_reason = _decide(
                policy, n1d_001.answered(raw, reason, failed=True, turn=turn))
            if next_key[:3] != key[:3]:
                key, reason = next_key, next_reason
                break
            sent += 1
            self.check_send(case, policy, snapshot, next_key, next_reason)
            if sent > me_powers.FAILURES_PER_PLACE:
                self.found.append((case, turn, key, reason, f"sent {sent} times on one board"))
                break
            key, reason = next_key, next_reason
        return snapshot, key, reason, before

    def answer_use(self, case, before, raw, key, reason):
        policy = pickle.loads(before)
        _snapshot, next_key, next_reason = _decide(
            policy, n1d_001.answered(raw, reason, failed=False, turn=raw["turn"] + GAME_TURNS_A_CAST))
        if next_key[:3] == key[:3] and next_reason == reason:
            self.found.append((case, raw["turn"], key, reason, "sent again after a use"))


def replay(case, policy, boards, findings):
    """Every board through ``choose_key``; each utility cast answered as the module says."""
    for raw in boards:
        raw = copy.deepcopy(raw)
        snapshot, key, reason = _decide(policy, raw)
        findings.check_send(case, policy, snapshot, key, reason)
        if key[:3] not in UTILITY:
            continue
        first_key, first_reason = key, reason
        _snapshot, key, reason, before = findings.answer(case, policy, raw, snapshot, key, reason)
        findings.answer_use(case, before, raw, first_key, first_reason)


def floor_boards():
    return [raw for raw in n1d_001.CASE["boards"] if not raw["floor"].get("in_town")]


def run_replays():
    findings = _Findings()
    replay("n1-d 001 30F", n1d_001._policy(), floor_boards(), findings)
    # Each answered cast pickles the policy (the use's branch): the landing's boards are enough here.
    replay("n1-d 001 30F restored INT", n1d_001.RestoredIntTest.restored(), floor_boards()[:RESTORED_BOARDS],
           findings)
    n1c_220.DetectTrapsBesideHarmlessTest.setUpClass()
    try:
        case = n1c_220.DetectTrapsBesideHarmlessTest
        replay("n1-c 220 49F", pickle.loads(case.before), [case.raw], findings)
    finally:
        n1c_220.DetectTrapsBesideHarmlessTest.tearDownClass()
    return findings


class MeCastSettlesPropertyTest(unittest.TestCase):

    def test_no_absorbed_cast_is_resent_that_the_game_seldom_carries_out(self):
        findings = run_replays()
        # The restored floor and the 49F arrival send casts: the property sees them.
        self.assertGreaterEqual(findings.casts, 10)
        self.assertEqual(findings.found, [])

    def test_the_reverted_line_is_found(self):
        """n1-d life-001 without ``settles``: the 5% casts are found on the recorded floor."""
        findings = _Findings()
        with mock.patch.object(me_powers, "settles", lambda *args: True):
            replay("n1-d 001 30F", n1d_001._policy(), floor_boards()[:3], findings)
        whys = {why for *_head, why in findings.found}
        self.assertIn("sent at 5%", whys)


if __name__ == "__main__":
    unittest.main()
