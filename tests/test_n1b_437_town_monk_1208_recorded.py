"""n1-b life-437 walked its store errand into an unbeatable town monk four times and died (2026-12-08).

n1-b life-437 (Mindflayer Magic-Eater CL30, HP 349, bot-fd23481c9) died in the Outpost on turn
10595948 (17:53:15) to 白衣の高位修行僧 (race 1173: level 38, speed +10, 47d17 HP, four SUPERHURT
blows).  Rows 70-76, 81-84, 90-97 and 104-110: the travel to the Alchemist (``\\x1b`n%.``) or the
Temple (``\\x1b`n(.``) was disturbed on every step by the visible monk, and the store-entry wait
re-sent it (``store:entry-interrupted-replan``) from distance 18-20 down to 1, the 3-turn
threat_prediction 576 and 672 against HP 349; ``threat_tiers`` is empty in town
(``threat_tiers.acts_here``).  Only a monk beside the player was answered (Teleportation), the rest
went back the same way, and the fourth approach found no scroll left.  The re-sent travel burned no
decision: each re-send stood one cell further on, as a walk would; the direction was the fault.

The fix (town_hostile_avoid, before the store-entry wait in ``_choose_key``): a visible awake
hostile the town's duel reading calls unbeatable (``_town_monster_unbeatable``) is a hunter.
Within its reach (distance - 1 at most its p95 actions, ``action_count``) the wait and the travel
are released and the survival rungs answer; farther, an approaching hunter whose reach covers the
errand's walk ends the errand for the visit and the visit by the town end's forced departure
(``force_visit_departure``: here the mining cycle, Teleportation short of the departure minimum).

Recorded: tests/fixtures/n1b-437-town-monk-1208.json.xz (tests/extract_n1b_437_town_monk_1208_
fixture.py).  The capture has no town-arrival checkpoint, so the policy is a fresh one primed on
row 69's board, DECLARED CONSTRUCTED as tests/test_n1b_437_travel_interrupt_1208_recorded.py: the
skill list and the worn loadout as the optimizer's answer; each later board is the recorded one,
with the executor's completed operation (the previous decision's sequence and reason) as the live
CLI attaches it.  Unfixed, the drive chooses the recorded replan on rows 70-76 and 90-97 (it
reproduces the recording from row 69 to 97).

Revert (each checked): without the call in ``_choose_key``, three tests of ``FixedDriveTest`` fail
(the approach's end, the escape within reach, no walk within reach: the replan on rows 71, 75, 76,
97; the first sighting's errand is unchanged by design); with only the within-reach release
removed, the escape and the no-walk tests fail; with only the approach's end removed, the
approach's test and the escape test fail (row 97 is reached by another walk).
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

from hengbot import town_end_mining
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from replay_town_arrival import cli_driver
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-437-town-monk-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
MONK = 1173
REPLAN = "store:entry-interrupted-replan"
TRAVELS = {"\x1b`n%.", "\x1b`n(.", "\x1b`n!."}
FIRST_ROW = 69
LAST_ROW = 97


def _monk(raw):
    return next((monster for monster in raw.get("visible_monsters") or ()
                 if monster["race_id"] == MONK), None)


def _distance(raw):
    monk = _monk(raw)
    if monk is None:
        return None
    player = raw["player"]
    return max(abs(monk["y"] - player["y"]), abs(monk["x"] - player["x"]))


def drive(cleanup):
    """{row: (key, reason)} of a fresh policy over the recorded boards of rows 69-97."""
    holder = TemporaryDirectory()
    cleanup(holder.cleanup)
    scratch = Path(holder.name)
    policy = _policy(scratch, MONRACE)
    rows = [row for row in range(FIRST_ROW, LAST_ROW + 1) if str(row) in DATA["boards"]]
    first = parse_snapshot(copy.deepcopy(DATA["boards"][str(rows[0])]), MONRACE)
    policy.prime(first)
    # DECLARED CONSTRUCTED: the skill list and the worn loadout as the optimizer's answer.
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._in_store_ops_enabled = True
    driver = cli_driver(scratch)
    chosen, previous = {}, None
    seen = set()
    for row in rows:
        raw = copy.deepcopy(DATA["boards"][str(row)])
        if raw["turn"] in seen:
            continue  # rows decided on one board (a turn-free key) share it
        seen.add(raw["turn"])
        if previous:
            raw["_completed_operation_sequence"] = policy._decision_sequence
            raw["_completed_operation_owner"] = previous
        board = parse_snapshot(raw, MONRACE)
        driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        chosen[row] = (key, policy.last_reason)
        previous = policy.last_reason if key else None
        if key:
            policy.confirm_key_posted(key)
    return chosen


class RecordingTest(unittest.TestCase):
    def test_the_replan_walked_into_the_visible_monk(self):
        decisions = {row[0]: row for row in DATA["decisions"]}
        for rows in ((71, 72, 73, 75), (81, 82, 83), (90, 91, 92, 93, 94, 95, 96),
                     (104, 105, 106, 107, 108, 109)):
            distances = [_distance(DATA["boards"][str(row)]) for row in rows]
            self.assertTrue(all(distance is not None for distance in distances), rows)
            self.assertEqual(distances, sorted(distances, reverse=True), rows)
            for row in rows:
                self.assertEqual(decisions[row][3], REPLAN, row)
                self.assertIn(decisions[row][2], TRAVELS, row)
        # Within its reach and past the HP: the 3-turn projection, while the replan still walked.
        self.assertEqual(decisions[75][6], 576)
        self.assertEqual(decisions[75][4], 349)
        self.assertEqual((decisions[76][2], decisions[76][3]), ("7", REPLAN))
        # The town has no threat tiers on its rows.
        self.assertTrue(all(not row[8] for row in DATA["decisions"]))
        self.assertEqual(DATA["decisions"][-1][3], "ranged:magic-eater-device")

    def test_each_resent_travel_stood_one_cell_further(self):
        """The 「トラベルを継続しますか？」 re-sends burned no decision: one cell each, as a walk."""
        decisions = {row[0]: row for row in DATA["decisions"]}
        replans = [row for row in range(70, 111)
                   if decisions[row][3] == REPLAN and decisions[row][2] in TRAVELS
                   and str(row + 1) in DATA["boards"]]
        self.assertGreaterEqual(len(replans), 20)
        for row in replans:
            here, after = DATA["boards"][str(row)]["player"], DATA["boards"][str(row + 1)]["player"]
            step = max(abs(here["y"] - after["y"]), abs(here["x"] - after["x"]))
            self.assertEqual(step, 1, row)


class FixedDriveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chosen = drive(cls.addClassCleanup)

    def test_the_first_sighting_keeps_the_errand(self):
        # Row 70: the monk seen for the first time, 18 cells away; no approach yet.
        self.assertEqual(self.chosen[70], ("\x1b`n%.", REPLAN))

    def test_an_approaching_monk_ends_the_errand_and_the_visit(self):
        # Row 71: 15 cells (18 on row 70), its reach covers the walk to the Alchemist (37,91):
        # the town end's forced departure answers (the mining cycle: Teleportation is short).
        key, reason = self.chosen[71]
        self.assertNotIn(key, TRAVELS)
        self.assertEqual(reason, town_end_mining.START_REASON)

    def test_within_reach_the_escape_answers_first(self):
        for row in (75, 76, 97):
            self.assertLessEqual(_distance(DATA["boards"][str(row)]), 2, row)
            self.assertEqual(self.chosen[row], ("rk", "emergency:teleport"), row)

    def test_no_walk_while_the_monk_is_within_reach(self):
        for row, (key, reason) in self.chosen.items():
            distance = _distance(DATA["boards"][str(row)])
            if distance is not None and distance <= 4:
                self.assertNotEqual(reason, REPLAN, row)
                self.assertNotIn(key, TRAVELS, row)


if __name__ == "__main__":
    unittest.main()
