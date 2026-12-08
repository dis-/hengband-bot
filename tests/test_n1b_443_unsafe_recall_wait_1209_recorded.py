"""The guardian switch's rumor work holds, and the switch's waits are bounded (n1-b life-443, recorded).

n1-b life-443 (Mind Flayer Magic-Eater Lv28, 288 HP, 3302 gold, build bot-7f18df9a8) stood in the
Outpost with the Labyrinth's recall depth on its last floor (lib/edit/DungeonDefinitions.jsonc id 4,
depth 10-18, guardian 迷宮のミノタウロス on 18F).  Angband was unlocked but shut before Q2
(random_quest_hold), so the target was the deepest open landing, the Labyrinth 18F, and every
departure leaf was ready except ``recall_landing_not_guardian_blocked``.  At the recall read point
(policy_town ``_town_special_key``) the guardian switch (``_guardian_blocked_recall_switch``) armed
the inn rumor work (guardian_rumor ``arm``: dungeon 12 can still be opened by a rumor) and waited
('5', ``town:unsafe-recall-fallback``, work ``town:guardian-recall-fallback``) for the next board
to see it.  The next observation released it again (guardian_rumor ``settle``): settle asked only
whether the kit could not pass the guardian (``_guardian_floor_blocked``), while the switch refuses
the landing by ``_recall_landing_guardian_blocked`` -- that, or the T1 guardian's last floor (owner
2026-11-10).  The kit could pass the Minotaur and the floor was refused as a T1 landing, so the work
was armed and released on every board: 102 and 107 waits, two ``town:cycle-break``, then
``town:blocked:stage-deadline:departure`` at 01:08 and again at 01:09 after the restart.

Fix: settle asks the switch's question (``_recall_landing_guardian_blocked``), so the armed rumor
work holds and the inn rumor owner takes the next board; and the switch's waits are bounded per
visit and bounced dungeon (guardian_bounce_fallback ``SWITCH_WAITS``): once spent, the switch takes
its last answer, the mining set, which no observation undoes.

Recorded: tests/fixtures/n1b-443-unsafe-recall-wait-1209.json.xz
(tests/extract_n1b_443_unsafe_recall_wait_1209_fixture.py).  The capture has no town-arrival
checkpoint: a fresh policy is primed on the recorded wait board 30 (the restarted process's waits at
(32,90)) and driven through ``choose_key`` over the recorded boards 30-35.
DECLARED RECONSTRUCTED from the last wait row and policy-state.json: the target and the held
alternate (the Labyrinth, ``over_extension``; reason ``deepest_destination``), the over-extended
depth 17, the staff sequence's absorption record, this visit's stores as attempted
(``_town_store_attempted``).  DECLARED CONSTRUCTED: the skill list, an empty Home, the worn loadout
as the optimizer's answer, the device lists, and the guardian fight verdict
(``_guardian_fight_viable`` True).  The capture holds no character calibration, and a fresh policy
judges the Minotaur unbeatable; the recorded rows show it beatable: the target and the alternate
stayed the Labyrinth and no mining set opened after the switch's waits (so the switch armed the
rumor work), and the arm was gone on the next board (the switch armed it again), which settle does
only when the kit can pass the guardian.

Revert (checked): with the change reverted the drive answers ``town:unsafe-recall-fallback`` ('5')
on every board, the settle test keeps nothing, and the bound test never opens the mining set.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import hengbot.policy  # noqa: F401 -- import order (circular import when run alone)
from hengbot import guardian_bounce_fallback, guardian_landing, guardian_rumor, me_staff_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-443-unsafe-recall-wait-1209.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
LABYRINTH, GUARDIAN_FLOOR = 4, 18
WAIT = "town:unsafe-recall-fallback"
STOP = "town:blocked:stage-deadline:departure"
FIRST, WAITS, LAST = 30, (31, 32, 33, 34, 35), 121


def _board(index):
    return parse_snapshot(copy.deepcopy(DATA["boards"][str(index)]), MONRACE)


def _policy_on(test, index=FIRST):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    policy = _policy(Path(holder.name), MONRACE)
    first = _board(index)
    policy.prime(first)
    # DECLARED CONSTRUCTED: the skill list, an empty Home, the worn loadout as the optimizer's
    # answer, the device lists, the guardian fight verdict (see the module docstring).
    policy.consume_home_knowledge(())
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._me_device_lists = {kind: (first.turn, ()) for kind in ("staff", "wand", "rod")}
    policy._in_store_ops_enabled = True
    policy._guardian_fight_viable = lambda snapshot, info: True
    # DECLARED RECONSTRUCTED from the last wait row and policy-state.json.
    over = DATA["telemetry"]["over_extension"]
    policy._target_dungeon_id = over["target_dungeon_id"]
    policy._alternate_dungeon = over["alternate_dungeon_id"]
    policy._alternate_dungeon_reason = "deepest_destination"
    policy._last_overextended_depth = over["last_overextended_depth"]
    record = me_staff_sequence.state(policy)
    record.absorbed = dict(DATA["checkpoint"]["absorbed"])
    record.powers_read = True
    for store, turn in DATA["checkpoint"]["store_attempted"].items():
        policy._town_store_attempted[int(store)] = turn
    return policy


def _drive(policy, indexes):
    rows = []
    for index in indexes:
        board = policy.with_known_skill_exp(_board(index))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        rows.append((index, key, policy.last_reason))
        if key:
            policy.confirm_key_posted(key)
    return rows


class RecordingTest(unittest.TestCase):
    def test_the_recorded_waits(self):
        for decisions, waits in ((DATA["first_decisions"], 102), (DATA["decisions"], 107)):
            reasons = [row[3] for row in decisions]
            self.assertEqual(reasons[-1], STOP)
            self.assertEqual(reasons.count("town:cycle-break"), 2)
            self.assertEqual(reasons.count(WAIT), waits)
            self.assertTrue(all(row[2] == "5" for row in decisions))
        telemetry = DATA["telemetry"]
        self.assertEqual((telemetry["offer_work_id"], telemetry["offer_line"]),
                         ("town:guardian-recall-fallback", 7972))
        self.assertEqual(telemetry["departure_failed"], ["recall_landing_not_guardian_blocked"])
        self.assertEqual(telemetry["procurement_requirements"], [])
        self.assertIsNone(telemetry["fundraising"]["mode"])
        self.assertEqual((telemetry["arbiter"]["owner"], telemetry["arbiter"]["progress"]),
                         ("departure", True))
        over = telemetry["over_extension"]
        self.assertEqual((over["target_dungeon_id"], over["alternate_dungeon_id"]),
                         (LABYRINTH, LABYRINTH))
        # The switch's arm is visible after a wait (the progress vector of a decision).
        self.assertGreaterEqual(telemetry["rows_with_armed_rumor"], 1)
        stop = _board(LAST)
        self.assertEqual(stop.dungeon_recall_depths[LABYRINTH], GUARDIAN_FLOOR)
        self.assertTrue(stop.angband_recall_unlocked)
        self.assertNotIn(2, stop.quests)  # Q2 untaken: Angband shut (random_quest_hold)


class SettleTest(unittest.TestCase):
    def test_the_armed_rumor_work_holds(self):
        policy = _policy_on(self)
        board = _board(LAST)
        info = policy._dungeon_knowledge[LABYRINTH]
        # The kit passes the guardian; the landing is refused as the T1 guardian's last floor.
        self.assertFalse(policy._guardian_floor_blocked(board, LABYRINTH, GUARDIAN_FLOOR))
        self.assertTrue(guardian_landing.t1_landing(policy, board, LABYRINTH, GUARDIAN_FLOOR))
        self.assertTrue(policy._recall_landing_guardian_blocked(board, LABYRINTH, GUARDIAN_FLOOR))
        self.assertIsNone(policy._pick_alternate_dungeon(
            board, guardian_bounced_dungeon=LABYRINTH))
        self.assertTrue(guardian_rumor.arm(policy, board, LABYRINTH))
        guardian_rumor.settle(policy, board)
        # Unfixed: settle asked only the kit half and released the work at once.
        self.assertTrue(guardian_rumor.pending(policy))


class FixedDriveTest(unittest.TestCase):
    def test_the_rumor_owner_takes_the_next_board(self):
        policy = _policy_on(self)
        rows = _drive(policy, (FIRST,) + WAITS[:2])
        reasons = [reason for _index, _key, reason in rows]
        # Unfixed: town:unsafe-recall-fallback ('5') on 31 and again on 32.
        self.assertEqual(reasons[1], WAIT, rows)
        self.assertEqual(rows[1][1], "5")
        self.assertEqual(reasons[2], "town:rumor", rows)
        self.assertTrue(guardian_rumor.pending(policy))
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")])

    def test_the_switch_waits_are_bounded(self):
        # A selection the next observation undoes (DECLARED CONSTRUCTED: settle releases the
        # rumor work on every board, as the unfixed settle did on these boards).
        policy = _policy_on(self)
        with mock.patch.object(guardian_rumor, "settle",
                               lambda pol, snapshot: guardian_rumor.release(pol)):
            rows = _drive(policy, (FIRST,) + WAITS)
        reasons = [reason for _index, _key, reason in rows]
        # SWITCH_WAITS (3) switches, then the spent answer's own wait: 4 waits on boards 31-34.
        waits = 4
        # Unfixed: the waits go on on every board and no mining set opens.
        self.assertEqual(reasons[1:1 + waits], [WAIT] * waits, rows)
        self.assertNotEqual(reasons[1 + waits], WAIT, rows)
        self.assertEqual(policy._fundraising_mode, "prepare", rows)
        self.assertFalse(guardian_rumor.pending(policy))
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")])
        self.assertEqual(guardian_bounce_fallback.SWITCH_WAITS + 1, waits)


if __name__ == "__main__":
    unittest.main()
