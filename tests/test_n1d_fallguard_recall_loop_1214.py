"""The town does not recall onto the 49F the deep fall guard leaves at once (n1-d life-010, 1214).

Recorded (tests/extract_n1d_fallguard_recall_loop_1214_fixture.py, ``n1d-fallguard-recall-loop-1214``):
n1-d life-010 (Zombie Magic-Eater Lv34, INT 8: stat index 5, build bot-04840b922) was stopped in
town at 2026-12-14 07:26:12 by ``town:blocked:survival:recall_departure_ready`` (Word of Recall
2 of 11).  From 07:25:11 the town read Word of Recall to Angband, whose recall depth was 49
(``town:recall-to-angband`` four times, ``town:repetition-depart:recall`` four times), and on each
49F arrival the deep fall guard read it back at once (``deep-fall-guard:recall``, eight times):
two scrolls a round trip until the departure's floor was unmet.

Why: the town's landing gate (deep_fall_guard ``landing_refused``, policy
``_recall_destination_safe``) counted the absorbed Detect Traps as a trap detection held (36
charges), while the guard's ``key`` on 49F casts it only at me_capability.RELIABLE_MIN_SUCCESS or
better (me_powers ``settles``); at INT index 5 the game's fail is 50%
(me_power_success.fail_percent_at_index, the staff's BaseitemDefinitions level 10), so ``key``
never cast it and left.  Now the gate reads the same answer as ``key`` (deep_fall_guard
``_absorbed_detection``: a charge and a reliable cast).

Pins:
(a) on the recorded town board the landing gate refuses Angband's 49F, the destination both
    recorded reads asked (policy_town ``_town_recall_destination``) is no longer Angband, and the
    refused landing goes to the unsafe-recall fallback (the Castle climb, as n1-a life-535's);
    on the recorded 49F board the public ``choose_key`` still leaves (deep-fall-guard:recall), so
    the read the town no longer makes is exactly the one the guard would cancel;
(b) the guard still acts where it was written for (tests/test_n1a_535_deep_arrival_1123_recorded.py:
    an at-risk 49F without a usable detection reads Recall), and with a reliable Detect Traps the
    town admits the landing and ``choose_key`` on the 49F arrival casts it ('mAm').

Not pinned: the town's own ``choose_key`` on these boards -- a fresh policy is not at the visit's
departure there (it shops and scans Home first); the departure's read asks the destination pinned
in (a).

DECLARED CONSTRUCTED: a fresh production policy primed with the town board, with the checkpoint's
absorption record; the displayed staff list (the capture keeps none, only the inputs it was shown
under, which are the boards' own: INT index 5, level 34, the same equipment) shows every absorbed
staff with the record's count and the game's fail at those inputs (fail_percent_at_index, the
BaseitemDefinitions levels); the reliable control shows Detect Traps at 5% instead.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import deep_fall_guard, dive_floor, me_capability, me_power_success
from hengbot.me_device_attacks import observe_lists
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-fallguard-recall-loop-1214"
ANGBAND, CASTLE = 1, 12
TOWN_FIRST, TOWN_DEPART, ARRIVAL = 5051540, 5054354, 5054511
TOWN_READS = ("town:recall-to-angband", "town:repetition-depart:recall")
# BaseitemDefinitions.jsonc levels of the absorbed staffs (tval 55, by sval).
STAFF_LEVELS = {5: 10, 8: 5, 9: 20, 10: 5, 12: 10, 13: 10, 15: 20, 22: 40}
DETECT_TRAPS = 12
GAME_FAIL = 50      # fail_percent_at_index of Detect Traps at INT index 5, CL34 (test_the_record)
RELIABLE_FAIL = 5   # the control: a Detect Traps the game casts at 95%


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


class FallGuardRecallLoopTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {raw["turn"]: raw for raw in _xz("boards.json.xz")}
        cls.live = _xz("live-decisions.json.xz")
        cls.absorbed = _xz("absorbed.json.xz")

    def board(self, policy, turn):
        snapshot = parse_snapshot(copy.deepcopy(self.boards[turn]), self.monrace)
        return policy.with_known_skill_exp(snapshot)

    def game_fail(self, board, sval):
        """The game's fail% of the absorbed staff ``sval`` on ``board`` (no stun)."""
        player = board.player
        return me_power_success.fail_percent_at_index(
            "staff", STAFF_LEVELS[sval], player.level, me_power_success.int_index(player),
            personality_id=player.personality_id, flags=me_power_success.worn_flags(board),
            stun_rank=0)

    def policy(self, fail=None):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy = _policy(Path(scratch.name), dict(self.monrace))
        start = parse_snapshot(copy.deepcopy(self.boards[TOWN_DEPART]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_staff_sequence = MeStaffSequence(absorbed=dict(self.absorbed["absorbed"]))
        # DECLARED CONSTRUCTED (module docstring): the staff list shown before the boards.
        shown = copy.deepcopy(self.boards[TOWN_FIRST])
        shown["turn"] -= 1
        rows = []
        for name, count in self.absorbed["absorbed"].items():
            kind, sval = name.split(":")
            if kind != "staff":
                continue
            shown_fail = self.game_fail(start, int(sval))
            if int(sval) == DETECT_TRAPS and fail is not None:
                shown_fail = fail
            rows.append({"name": me_capability.names("staff", int(sval))[0], "current": count,
                         "max": count, "fail": shown_fail, "success": 100 - shown_fail})
        shown["_magic_eater_power_list"] = {"kind": "staff", "rows": rows}
        observe_lists(policy, parse_snapshot(shown, self.monrace))
        return policy

    def choose(self, policy, snapshot):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return policy.choose_key(snapshot)

    def test_the_record(self):
        reasons = [row[2] for row in self.live]
        reads = [index for index, reason in enumerate(reasons) if reason in TOWN_READS]
        # The first leave (07:25:11) answers the visit before the window's first town read.
        leaves = [index for index, reason in enumerate(reasons)
                  if reason == deep_fall_guard.RECALL_REASON and index > reads[0]]
        self.assertEqual((len(reads), len(leaves)), (8, 8))
        # Each town read is answered by the guard's leave before the next town read.
        for read, following in zip(reads, reads[1:] + [len(reasons)]):
            self.assertTrue(any(read < leave < following for leave in leaves), read)
        self.assertEqual(reasons[-1], "town:blocked:survival:recall_departure_ready")
        by_turn = {row[1]: row for row in self.live if row[2] in TOWN_READS}
        self.assertEqual(by_turn[TOWN_DEPART][2:], ["town:repetition-depart:recall", "rha"])
        self.assertEqual(by_turn[TOWN_FIRST][2:], ["town:recall-to-angband", "rha"])
        policy = self.policy()
        town, arrival = self.board(policy, TOWN_DEPART), self.board(policy, ARRIVAL)
        self.assertEqual(town.dungeon_recall_depths[ANGBAND], 49)
        self.assertEqual(arrival.floor_key, (ANGBAND, 49, 0))
        self.assertEqual(self.absorbed["absorbed"]["staff:12"], 36)
        # The list was last shown under the boards' own inputs (the checkpoint's record).
        self.assertEqual(self.absorbed["staff_list_board"][1][:2],
                         list(me_power_success._inputs(town)[:2]))
        self.assertEqual(me_power_success._inputs(town)[:2], (5, 34))
        self.assertEqual(self.game_fail(arrival, DETECT_TRAPS), GAME_FAIL)

    # (a) ------------------------------------------------------------------------------------
    def test_the_town_refuses_the_landing_the_guard_leaves(self):
        policy = self.policy()
        town = self.board(policy, TOWN_DEPART)
        depth = policy._dungeon_entry_depth(town, ANGBAND, via_recall=True)
        self.assertEqual(depth, 49)
        self.assertFalse(deep_fall_guard.holds_detection(policy, town))
        self.assertTrue(deep_fall_guard.landing_refused(policy, town, ANGBAND, depth))
        self.assertFalse(policy._recall_destination_safe(town, ANGBAND))
        # The destination both recorded reads chose (policy_town ``_town_recall_destination``,
        # asked by the ordinary read point and by ``town:repetition-depart:recall``).
        self.assertEqual(policy._town_recall_destination(town), (None, ANGBAND))
        # The refused landing goes to the unsafe-recall fallback (as n1-a life-535's did).
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            alternate = policy._activate_safe_recall_fallback(town, depth)
        self.assertEqual(alternate, CASTLE)
        self.assertEqual(dive_floor.climb_dungeon(policy), CASTLE)
        self.assertTrue(policy._recall_destination_safe(town, CASTLE))
        self.assertEqual(policy._town_recall_destination(town), ("alt-dungeon", CASTLE))

    def test_the_49f_arrival_is_still_left_without_a_reliable_detection(self):
        policy = self.policy()
        arrival = self.board(policy, ARRIVAL)
        self.assertTrue(deep_fall_guard.at_risk(policy, arrival))
        self.assertIsNone(deep_fall_guard._detection_key(policy, arrival))
        key = self.choose(policy, arrival)
        # Recorded: deep-fall-guard:recall 'rh' -- the read the town no longer sends it into.
        self.assertEqual(policy.last_reason, deep_fall_guard.RECALL_REASON)
        self.assertTrue(str(key).startswith("r"), key)

    # (b) ------------------------------------------------------------------------------------
    def test_a_reliable_detect_traps_admits_the_landing_and_is_cast_there(self):
        policy = self.policy(fail=RELIABLE_FAIL)
        town = self.board(policy, TOWN_DEPART)
        self.assertTrue(deep_fall_guard.holds_detection(policy, town))
        self.assertFalse(deep_fall_guard.landing_refused(policy, town, ANGBAND, 49))
        arrival = self.board(policy, ARRIVAL)
        self.assertTrue(deep_fall_guard.at_risk(policy, arrival))
        key = self.choose(policy, arrival)
        self.assertEqual(key, "mAm", policy.last_reason)

    def test_no_detection_at_all_is_still_refused_and_left(self):
        policy = self.policy(fail=RELIABLE_FAIL)
        policy._me_staff_sequence = MeStaffSequence(absorbed={
            name: count for name, count in self.absorbed["absorbed"].items() if name != "staff:12"})
        lists = dict(policy._me_device_lists)
        turn, rows = lists["staff"]
        lists["staff"] = (turn, tuple(row for row in rows if row["name"] != "トラップ感知"))
        policy._me_device_lists = lists
        town = self.board(policy, TOWN_DEPART)
        self.assertTrue(deep_fall_guard.landing_refused(policy, town, ANGBAND, 49))
        arrival = self.board(policy, ARRIVAL)
        key = self.choose(policy, arrival)
        self.assertEqual(policy.last_reason, deep_fall_guard.RECALL_REASON)
        self.assertTrue(str(key).startswith("r"), key)


if __name__ == "__main__":
    unittest.main()
