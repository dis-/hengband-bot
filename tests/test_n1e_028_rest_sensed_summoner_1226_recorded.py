"""n1-e life-028 (Angband 79F, 2026-12-26 07:45): eleven rests while a sensed Great Wyrm of
Space-Time (monrace 1064, awake, can_summon) came through the rock from 15 cells to 3.

The ESP-threat rest rule (policy_combat ``_esp_threat_assess``) set every summoner aside, the
``summoner:*`` rungs need one in view and the sensed T1 rules a T1 (it is T2 from contact), so no
rule owned it.  Now (coordinator 2026-12-26) it is tiered like any other sensed hostile, and one that
is T1 or T2 from contact is destroyed while the use reaches it (threat_tiers
``closing_summoner_destruction_key``); without a use the tier answers.

Recorded: tests/fixtures/n1e-028-rest-sensed-summoner-1226
(tests/extract_n1e_028_rest_sensed_summoner_1226_fixture.py).

DECLARED CONSTRUCTED: the boards are the recorded ones, each decided alone by a fresh production
policy with the death capture's absorbed-device lists (dated one game turn before the board, so the
charges are the ones shown at the end) and the powers it had used on the floor before the board
(me_powers ``FloorMemory``; the Detect Evil of 3300571 is newer than the capture's state and is added
on its cell).  With the summoner set aside again the eleven rests come back.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import destruction_use, me_powers, threat_tiers
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import REST_MACRO
from tests.support.recorded import EDIT, _policy

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "n1e-028-rest-sensed-summoner-1226" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
BOARDS = {raw["turn"]: raw for raw in CASE["boards"]}
RECORDED = {row["turn"]: (row["reason"], row["key"]) for row in reversed(CASE["decisions"])}
HUNT, QUIET, *WYRM_RESTS = sorted(BOARDS)
FIRST = WYRM_RESTS[0]
WYRM = 1064
# The Detect Evil before the rest of QUIET, on its cell (the capture's state is older than it).
DETECTED = 3300571
POWERED = ("emergency:destruction:powered", "UA3")


def _use(row):
    def cell(value):
        return None if value is None else Position(*value)
    return me_powers.Use(tuple(row["served"]), tuple(row["used"]), row["trigger"],
                         cell(row["position"]), row["turn"], row["reason"], row["key"],
                         cell(row.get("target")), bool(row.get("map_forgotten")))


class Board:
    """DECLARED CONSTRUCTED: the restored policy of the module docstring."""

    def __init__(self, test, raw):
        directory = tempfile.TemporaryDirectory()
        test.addCleanup(directory.cleanup)
        self.policy = policy = _policy(Path(directory.name), MONRACE)
        snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
        policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        self.snapshot = snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
        policy._me_device_lists = {kind: (snapshot.turn - 1, tuple(rows))
                                   for kind, (_turn, rows) in CASE["me_device_lists"].items()}
        uses = [_use(row) for row in CASE["me_power_floor"]["uses"] if row["turn"] < snapshot.turn]
        if snapshot.turn > DETECTED:
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded Detect Evil use, moved to this cell and turn; the board is untouched
            row = CASE["me_power_floor"]["uses"][-1]
            assert (row["reason"], row["key"]) == RECORDED[DETECTED]
            uses.append(replace(_use(row), position=snapshot.player.position, turn=DETECTED))
        setattr(policy, me_powers.MEMORY,
                me_powers.FloorMemory(snapshot.floor_key, snapshot.turn - 1, uses))

    def decide(self):
        key = str(self.policy.choose_key(self.snapshot))
        return self.policy.last_reason, key

    def wyrm(self):
        return next(monster for monster in self.snapshot.detected_monsters if monster.race_id == WYRM)


def _wyrm_raw(raw):
    return next(row for row in raw["detected_monsters"] if row["race_id"] == WYRM)


class TheRestTest(unittest.TestCase):

    def test_the_first_rest_beside_the_wyrm_is_the_powered_destruction(self):
        board = Board(self, BOARDS[FIRST])
        self.assertEqual(RECORDED[FIRST], ("rest", REST_MACRO))
        wyrm = board.wyrm()
        self.assertTrue(wyrm.can_summon and not wyrm.asleep)
        self.assertEqual(threat_tiers.tiered(board.policy, board.snapshot, [wyrm], contact=True).tier,
                         threat_tiers.T2)
        self.assertFalse(destruction_use.in_sure_radius(board.snapshot, wyrm))
        self.assertEqual(board.decide(), POWERED)
        self.assertEqual(board.policy._esp_threat_assessment["action"], "destruction")

    def test_none_of_the_eleven_rests_is_taken(self):
        self.assertEqual(len(WYRM_RESTS), 11)
        for turn in WYRM_RESTS:
            with self.subTest(turn=turn):
                reason, _key = Board(self, BOARDS[turn]).decide()
                self.assertEqual(RECORDED[turn], ("rest", REST_MACRO))
                self.assertTrue(reason.startswith("emergency:destruction"), reason)

    def test_with_the_summoner_set_aside_the_record_comes_back(self):
        # ``_esp_threat_assess`` answered (None, []) on these boards until 2026-12-26.
        for turn in WYRM_RESTS:
            with self.subTest(turn=turn):
                board = Board(self, BOARDS[turn])
                with mock.patch.object(board.policy, "_esp_threat_assess", return_value=(None, [])):
                    self.assertEqual(board.decide(), RECORDED[turn])

    def test_without_a_use_the_tier_explores(self):
        with mock.patch.object(destruction_use, "usable", return_value=False):
            board = Board(self, BOARDS[FIRST])
            reason, key = board.decide()
        assessment = board.policy._esp_threat_assessment
        self.assertEqual((assessment["tier"], assessment["action"]), ("medium", "explore"))
        self.assertNotEqual(key, REST_MACRO, reason)


class TheControlsTest(unittest.TestCase):

    def test_a_board_with_no_awake_hostile_still_rests(self):
        self.assertEqual(Board(self, BOARDS[QUIET]).decide(), ("rest", REST_MACRO))
        self.assertEqual(RECORDED[QUIET], ("rest", REST_MACRO))

    # DECLARED CONSTRUCTED: the recorded wyrm is put to sleep, no kept rest has a sensed sleeping summoner alone
    def test_a_sleeping_summoner_is_rested_beside(self):
        raw = copy.deepcopy(BOARDS[FIRST])
        _wyrm_raw(raw)["asleep"] = True
        board = Board(self, raw)
        self.assertTrue(board.wyrm().asleep)
        self.assertEqual(board.decide(), ("rest", REST_MACRO))


if __name__ == "__main__":
    unittest.main()
