"""n1-a life-550: the kit unidentified by 「記憶が薄れてしまった。」 is identified with the carried staffs.

Recorded (tests/extract_n1a_550_forgotten_kit_1216_fixture.py, ``n1a-550-forgotten-kit-1216``):
n1-a life-550 (Amberite Chaos Warrior Lv37, build bot-045c261c7).  Decision 52164 (53F): a
Gorgoroth bat's 「何かがあなたの記憶を消去しようとしている。」「記憶が薄れてしまった。」 -- lose_all_info
(src/status/base-status.cpp:303) takes KNOWN from every carried or worn item not fully known: the
bow, both rings, the amulet, the *Destruction* staff, a Speed ring and 27 bolts.

``first`` (stop 11:24:38): two Identify staffs (21 and 20 charges, a modelled 96.7% use) were
carried.  Decision 52208 used one on the carried Speed ring (it worked); the worn bow, rings and
amulet and the *Destruction* staff were refused as no-identification-source on every board
(52209-52230, "yields": 8): the worn and device identification asked a scroll-only source
(``reliable_only=True``), the carried one the staff-rate rule.  The Alchemist had no Identify
scroll (shelf evidence, turn 5328146).  A Home swap planned on the unknown kit (take off the
unknown telepathy amulet) had its route refused, was abandoned and planned again on every board
(``in-flight-session-return``), and the forced departure's minimum read
``equipment_transfer_clear`` false: <keep-running> hard_stop, then
town:blocked:unmet:home_candidate_resolved (52230).

``second`` (stop 12:22:38, the next visit after the restart): the worn bow ({上質}), both rings
and the amulet still unknown, Identify staffs of 2x14 and 13 charges carried, identify-equipped
refused no-identification-source (yields 5), the same Home tail (19465-19473), then
town:blocked:departure-unsatisfiable (19474).

Fix: one answer to "is there a carried identification source" (policy
``_carried_identification_source``, MAINTAINABILITY.md 3) for every reader; the worn and device
targets take a staff above STAFF_IDENTIFY_MIN_SUCCESS (the executor answers the staff and the
target each at its own observed prompt); devices go before the pack's other gear.  With the worn
kit identified the departure leaves that failed on both stops (home_candidate_resolved,
identification_need_clear, departure_identification_need_clear) have nothing to wait for.

Pins, on both visits: (a) on the board after the Home list the worn admission admits and the
producer composes the carried Identify staff on the bow, sent as the staff command alone with the
target answered at the observed chooser; every unknown worn piece is composed in turn (the earlier
ones marked identified); on ``first`` the *Destruction* staff is composed with the staff too;
(b) a staff below STAFF_IDENTIFY_MIN_SUCCESS is still no source (the identification need, the
Alchemist's purchase owner); (c) the unidentified *Destruction* staff counts no charges; (d) on the
board each visit stopped on, the bow is composed with the staff; (e) only the one answer reads the
source enumeration.

DECLARED RECONSTRUCTED: fresh production policies primed on the named board with the visit's Home
list consumed; the captures hold no restorable checkpoint of the visits.  The game's answer to the
staff (the identified piece on the next board) is not in the recordings: it is not verified here.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import destruction_means, town_terminal
from hengbot.cli import _consume_response_sequence
from hengbot.input_executor import ScreenKind
from hengbot.model import SV_STAFF_IDENTIFY, TVAL_STAFF, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.observed_input import compile_observed_input
from hengbot.policy_constants import EQUIPMENT_SLOT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-forgotten-kit-1216"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DESTRUCTION_SVAL = 29
UNKNOWN_WORN = ["bow", "main_ring", "sub_ring", "neck"]


def _rows(case):
    return json.loads(lzma.decompress((FIXTURE / f"{case}.json.xz").read_bytes()).decode("utf-8"))


# case -> (rows, Home list line, board after the list, stop board, Identify staves (slot, charges))
CASES = {
    # source lines 62, 64 (turn 5332728, decision 52208's board), 92 (turn 5333178, 52230)
    "first": (_rows("first"), 10, 12, 40, [("p", 21), ("q", 20)]),
    # source lines 58, 60 (turn 5476936), 87 (turn 5477271, decision 19474)
    "second": (_rows("second"), 15, 17, 44, [("q", 14), ("r", 13)]),
}


class ForgottenKit550Test(unittest.TestCase):
    def fresh(self, case, line):
        rows, home_list = CASES[case][0], CASES[case][1]
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        policy.prime(parse_snapshot(copy.deepcopy(rows[line]), MONRACE))
        # The captures keep no ~f skill list; its values do not enter these decisions.
        policy._skill_exp_cache = (0, 0, 99, None)
        policy._skill_exp_at_max = (True, True)
        with contextlib.redirect_stdout(io.StringIO()):
            _consume_response_sequence(
                [json.dumps(rows[home_list], ensure_ascii=False) + "\n"], policy,
                lambda _key: True, MONRACE, parse_snapshots=False,
                knowledge_ledger_path=scratch / "k.jsonl")
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(rows[line]), MONRACE))
        return policy, board

    @staticmethod
    def quiet(call):
        with contextlib.redirect_stdout(io.StringIO()):
            return call()

    # (a) ------------------------------------------------------------------------------------
    def test_record(self):
        for case, (rows, home, after, stop, staves) in CASES.items():
            with self.subTest(case=case):
                self.assertEqual(rows[home]["type"], "knowledge")
                policy, board = self.fresh(case, after)
                self.assertTrue(board.in_town)
                held = [(item.slot, item.charges) for item in board.inventory
                        if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY]
                self.assertEqual(held, staves)
                self.assertEqual([item.slot for item in board.equipment if not item.known],
                                 UNKNOWN_WORN)
                self.assertGreaterEqual(policy._identify_staff_success_rate(board), 0.9)
                self.assertEqual(rows[stop]["type"], "player_turn")

    def test_worn_bow_is_identified_with_the_carried_staff(self):
        for case, (rows, _home, after, _stop, staves) in CASES.items():
            with self.subTest(case=case):
                policy, board = self.fresh(case, after)
                self.assertTrue(town_terminal.gather_identify_equipped(policy, board).source_held)
                key = self.quiet(lambda: policy._town_equipped_identification_key(board, macro=True))
                staff = staves[0][0]
                self.assertEqual(key, "u" + staff + "/" + EQUIPMENT_SLOT_KEY["bow"])
                self.assertEqual(policy.last_reason, "identify:normal-equipped")
                self.assertIsNone(policy._identification_need)
                # The staff command goes alone; the target waits for its observed chooser.
                prefix, steps = compile_observed_input(
                    key, ScreenKind.COMMAND, rows[after], "identify:normal-equipped", [])
                self.assertEqual(prefix, "u")
                self.assertEqual([(step.kinds, step.keys) for step in steps],
                                 [(frozenset({ScreenKind.ITEM_SOURCE}), staff),
                                  (frozenset({ScreenKind.ITEM_TARGET}), EQUIPMENT_SLOT_KEY["bow"])])

    def test_every_unknown_worn_piece_is_identified_in_turn(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the worn pieces before the asked one marked known, as the staff's earlier uses leave them
        for case, (_rows_, _home, after, _stop, staves) in CASES.items():
            for index, slot in enumerate(UNKNOWN_WORN):
                with self.subTest(case=case, slot=slot):
                    policy, board = self.fresh(case, after)
                    done = set(UNKNOWN_WORN[:index])
                    board = replace(board, equipment=type(board.equipment)(
                        replace(item, known=True) if item.slot in done else item
                        for item in board.equipment))
                    key = self.quiet(
                        lambda: policy._town_equipped_identification_key(board, macro=True))
                    self.assertEqual(key, "u" + staves[0][0] + "/" + EQUIPMENT_SLOT_KEY[slot])

    def test_destruction_staff_is_identified_with_the_carried_staff(self):
        policy, board = self.fresh("first", CASES["first"][2])
        destruction = next(item for item in board.inventory
                           if item.tval == TVAL_STAFF and item.sval == DESTRUCTION_SVAL)
        self.assertFalse(destruction.known)
        self.assertTrue(town_terminal.gather_identify_device(policy, board).source_held)
        key = self.quiet(lambda: policy._town_device_processing_key(board))
        self.assertEqual(key, "up" + destruction.slot)
        self.assertEqual(policy.last_reason, "identify:device")

    # (b) ------------------------------------------------------------------------------------
    def test_staff_below_the_success_line_is_still_no_source(self):
        for case in CASES:
            with self.subTest(case=case):
                policy, board = self.fresh(case, CASES[case][2])
                with mock.patch.object(type(policy), "_identify_staff_success_rate",
                                       return_value=0.5):
                    self.assertFalse(
                        town_terminal.gather_identify_equipped(policy, board).source_held)
                    key = self.quiet(
                        lambda: policy._town_equipped_identification_key(board, macro=True))
                self.assertIsNone(key)
                self.assertEqual(policy._identification_need, "normal")

    # (c) ------------------------------------------------------------------------------------
    def test_unknown_destruction_staff_counts_no_charges(self):
        _policy_unused, board = self.fresh("first", CASES["first"][2])
        self.assertTrue(any(item.tval == TVAL_STAFF and item.sval == DESTRUCTION_SVAL
                            for item in board.inventory))
        self.assertEqual(destruction_means.charged_staves(board.inventory), ())

    # (d) ------------------------------------------------------------------------------------
    def test_the_stop_board_identifies_the_bow_with_the_carried_staff(self):
        """On the board each visit stopped on, the worn bow is still composed with the staff: the
        identification the departure gate waited for (home_candidate_resolved,
        identification_need_clear) is work the visit does, not a stop."""
        for case, (_rows_, _home, _after, stop, _staves) in CASES.items():
            with self.subTest(case=case):
                policy, board = self.fresh(case, stop)
                self.assertEqual([item.slot for item in board.equipment if not item.known],
                                 UNKNOWN_WORN)
                self.assertTrue(town_terminal.gather_identify_equipped(policy, board).source_held)
                key = self.quiet(
                    lambda: policy._town_equipped_identification_key(board, macro=True))
                staff = next(item.slot for item in board.inventory
                             if item.tval == TVAL_STAFF and item.sval == SV_STAFF_IDENTIFY)
                self.assertEqual(key, "u" + staff + "/" + EQUIPMENT_SLOT_KEY["bow"])

    def test_a_staff_that_changes_nothing_sets_the_worn_target_aside(self):
        """The same board after IDENTIFY_FAIL_LIMIT + 1 staff uses on the bow (the staff failed, the
        bow is still unknown): the bow is set aside for the visit and the next worn piece is
        asked, so a failing staff does not hold the visit."""
        from hengbot.policy_constants import IDENTIFY_FAIL_LIMIT
        policy, board = self.fresh("second", CASES["second"][2])
        staff = CASES["second"][4][0][0]
        keys = [self.quiet(lambda: policy._town_equipped_identification_key(board, macro=True))
                for _ in range(IDENTIFY_FAIL_LIMIT + 1)]
        self.assertEqual(keys[:-1], ["u" + staff + "/" + EQUIPMENT_SLOT_KEY["bow"]]
                         * IDENTIFY_FAIL_LIMIT)
        self.assertIsNone(keys[-1])
        key = self.quiet(lambda: policy._town_equipped_identification_key(board, macro=True))
        self.assertEqual(key, "u" + staff + "/" + EQUIPMENT_SLOT_KEY["main_ring"])

    # (e) ------------------------------------------------------------------------------------
    def test_one_answer_reads_the_source_enumeration(self):
        """MAINTAINABILITY.md 3: only the one answer (``_carried_identification_source``) reads
        the source enumeration; every other reader asks the answer."""
        src = Path(__file__).resolve().parents[1] / "src" / "hengbot"
        callers = [(path.name, text.count("._find_identification_source("))
                   for path in sorted(src.glob("*.py"))
                   if (text := path.read_text(encoding="utf-8")).count("._find_identification_source(")]
        self.assertEqual(callers, [("policy_identification.py", 1)])


if __name__ == "__main__":
    unittest.main()
