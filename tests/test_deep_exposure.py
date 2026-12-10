"""deep_exposure: the Angband 50F+ exposure and its dangerous boards, by speed and level (record only).

Supervisor 2026-12-04 (jsonlog/speed-causation-1204.md 7.3): the bands and the buckets, the 30%
rule, the escapes by the registry's rows, the arrivals, the death, the atomic write and the
restart's resume (life_records ``life-summary.json``), the report's exact interval, and that no
decision module imports the record.  The recorded replay is tests/test_deep_exposure_recorded.py.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import json
import math
import os
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import deep_exposure, life_records
from hengbot.model import PlayerState, Position, Snapshot

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import deep_exposure_report  # noqa: E402


def board(*, depth=85, dungeon=1, turn=1000, hp=500, max_hp=500, level=45, speed=20, hasted=False,
          floor_extra=0, town=False):
    display = None
    if hasted:
        display = (f"+{speed}", speed, "yellow", False)
        speed += 10
    player = PlayerState(position=Position(5, 5), hp=hp, max_hp=max_hp, mp=0, max_mp=0,
                         level=level, exp=0, gold=0, speed=110 + speed, speed_display=display)
    return Snapshot(player=player, grids={}, visible_monsters=[], turn=turn,
                    floor_key=(dungeon, depth, floor_extra), town_flag=town, messages=())


def facts(instant_death=False, awake_t1_in_fire=False):
    return {deep_exposure.FACTS: {"instant_death": instant_death,
                                  "awake_t1_in_fire": awake_t1_in_fire}}


class BandAndBucketTest(unittest.TestCase):
    def test_the_bands(self):
        cases = {49: None, 50: "50-69", 69: "50-69", 70: "70-80", 80: "70-80", 81: "81-90",
                 90: "81-90", 91: "91-98", 98: "91-98", 99: "99-100", 100: "99-100"}
        for depth, band in cases.items():
            with self.subTest(depth=depth):
                self.assertEqual(deep_exposure.band_of(board(depth=depth)), band)

    def test_only_angband(self):
        self.assertIsNone(deep_exposure.band_of(board(dungeon=2, depth=85)))
        self.assertIsNone(deep_exposure.band_of(board(depth=0, dungeon=0, town=True)))

    def test_the_buckets(self):
        bucket = deep_exposure.bucket
        self.assertEqual(bucket(9, False, 41), "s<10|h0|L<=41")
        self.assertEqual(bucket(10, True, 42), "s10-24|h1|L42-46")
        self.assertEqual(bucket(24, False, 46), "s10-24|h0|L42-46")
        self.assertEqual(bucket(25, False, 47), "s25+|h0|L47+")
        self.assertEqual(bucket(-5, False, 50), "s<10|h0|L47+")

    def test_the_board_s_permanent_speed_and_haste(self):
        # The field shows +30 in yellow: a timed haste over a permanent +20.
        snapshot = board(speed=20, hasted=True)
        self.assertEqual(snapshot.player.speed, 140)
        self.assertEqual(deep_exposure._speeds(snapshot), (20, True))


class AccumulatorTest(unittest.TestCase):
    def setUp(self):
        self.exposure = deep_exposure.DeepExposure()

    def row(self, band="81-90", name="s10-24|h0|L42-46"):
        return self.exposure.rows[band][name]

    def test_turns_go_to_the_earlier_decision_s_band_and_bucket(self):
        note = self.exposure.note
        note(board(depth=80, turn=1000), "explore", None)
        note(board(depth=81, turn=1100, floor_extra=0), "explore", None)  # stairs: 100 turns at 80F
        note(board(depth=81, turn=1130, hasted=True), "explore", None)
        note(board(depth=81, turn=1150, hasted=True), "explore", None)
        note(board(depth=40, turn=1300), "explore", None)  # out of the bands: not counted
        note(board(depth=40, turn=1400), "explore", None)
        self.assertEqual(self.exposure.rows["70-80"]["s10-24|h0|L42-46"]["game_turns"], 100)
        self.assertEqual(self.row()["game_turns"], 30)
        self.assertEqual(self.row(name="s10-24|h1|L42-46")["game_turns"], 20 + 150)
        self.assertEqual(self.row()["decisions"], 1)
        self.assertEqual(self.row(name="s10-24|h1|L42-46")["decisions"], 2)
        self.assertEqual(sum(row["decisions"] for rows in self.exposure.rows.values()
                             for row in rows.values()), 4)

    def test_the_thirty_percent_rule(self):
        note = self.exposure.note
        note(board(hp=500, turn=1), "explore", None)
        note(board(hp=351, turn=2), "explore", None)   # 149 of 500: 29.8%
        note(board(hp=500, turn=3), "explore", None)
        note(board(hp=350, turn=4), "explore", None)   # 150: 30%
        note(board(hp=100, turn=5), "explore", None)   # 250: 50%
        self.assertEqual(self.row()["big_hits"], 2)

    def test_instant_death_boards_are_the_facts(self):
        note = self.exposure.note
        note(board(turn=1), "explore", facts(instant_death=True))
        note(board(turn=2), "explore", facts())
        note(board(turn=3), "explore", None)
        self.assertEqual(self.row()["instant_death"], 1)

    def test_escapes_by_the_registry_s_rows(self):
        cases = {"emergency:teleport": "teleport", "emergency:teleport:absorbed-power": "teleport",
                 "sensed-t1:phase": "teleport", "emergency:destruction": "destruction",
                 "emergency:destruction:absorbed-power": "destruction",
                 "status-threat:teleport-away": "teleport_other",
                 "me-power:emergency:teleport-away": "teleport_other",
                 "emergency:recall": "recall", "sensed-t1:recall": "recall",
                 "emergency:stairs": "other", "explore": None, "stuck:deep-recall": None,
                 "deep-stairs:ascend": None, None: None}
        for reason, kind in cases.items():
            with self.subTest(reason=reason):
                self.assertEqual(deep_exposure.escape_kind(reason), kind)

    def test_an_escape_decided_again_on_its_board_counts_once(self):
        note = self.exposure.note
        note(board(turn=1), "emergency:teleport", None)
        note(board(turn=1), "emergency:teleport", None)
        note(board(turn=2), "emergency:teleport", None)
        note(board(turn=3), "emergency:destruction", None)
        self.assertEqual(self.row()["escapes"], {"teleport": 2, "destruction": 1})

    def test_arrivals_and_the_exposed_landing(self):
        note = self.exposure.note
        note(board(depth=82, turn=1), "explore", None)
        # A new floor: the third board shows an awake T1 with a line of fire, unhasted.
        note(board(depth=83, turn=10), "explore", None)
        note(board(depth=83, turn=11), "explore", None)
        note(board(depth=83, turn=12), "explore", facts(awake_t1_in_fire=True))
        note(board(depth=83, turn=13), "explore", facts(awake_t1_in_fire=True))  # once an arrival
        # The fourth board is past the window.
        note(board(depth=84, turn=20), "explore", None)
        for turn in (21, 22):
            note(board(depth=84, turn=turn), "explore", None)
        note(board(depth=84, turn=23), "explore", facts(awake_t1_in_fire=True))
        # Hasted on the landing: not exposed.
        note(board(depth=85, turn=30, hasted=True), "explore", facts(awake_t1_in_fire=True))
        self.assertEqual(self.row()["arrivals"], 2)
        self.assertEqual(self.row()["arrivals_exposed"], 1)
        self.assertEqual(self.row(name="s10-24|h1|L42-46")["arrivals"], 1)
        self.assertEqual(self.row(name="s10-24|h1|L42-46")["arrivals_exposed"], 0)

    def test_the_first_entry_and_the_death(self):
        self.exposure.note(board(depth=91, level=46, max_hp=800, speed=26, turn=5), "explore", None)
        self.exposure.note(board(depth=92, level=47, max_hp=900, speed=27, turn=6), "explore", None)
        self.exposure.note_death(board(depth=92, level=47, max_hp=900, speed=27, hasted=True, hp=-3))
        self.assertEqual(self.exposure.first_entry["91-98"],
                         {"turn": 5, "level": 46, "max_hp": 800, "speed_plus": 26})
        self.assertEqual(self.exposure.deaths, [{
            "band": "91-98", "bucket": "s25+|h1|L47+", "depth": 92, "turn": 1000, "level": 47,
            "max_hp": 900, "speed_plus": 27, "hasted": True}])

    def test_a_death_out_of_the_bands_is_not_kept(self):
        self.exposure.note_death(board(depth=30))
        self.assertEqual(self.exposure.deaths, [])


class LifeSummaryTest(unittest.TestCase):
    """The block rides in life-summary.json: written atomically, resumed by a new process."""

    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.path = Path(self.scratch.name) / life_records.SUMMARY_FILE

    def tearDown(self):
        self.scratch.cleanup()

    def policy(self):
        policy = SimpleNamespace(last_reason=None)
        policy._life_summary_path = self.path
        life_records.restore(policy)
        return policy

    def observe(self, policy, snapshot, reason="explore", board_facts=None):
        life_records.observe(policy, snapshot, ";2", reason, board_facts, 0.0, 10_000)

    def stored(self):
        return json.loads(self.path.read_text(encoding="utf-8"))["deep_exposure"]

    def test_a_restart_resumes_from_the_file(self):
        first = self.policy()
        self.observe(first, board(turn=100), board_facts=facts(instant_death=True))
        self.observe(first, board(turn=200), "emergency:teleport")
        life_records.flush(first)
        self.assertEqual(self.stored()["rows"]["81-90"]["s10-24|h0|L42-46"]["decisions"], 2)
        second = self.policy()
        self.observe(second, board(turn=300), board_facts=facts(instant_death=True))
        self.observe(second, board(turn=350), "emergency:teleport")
        life_records.flush(second)
        row = self.stored()["rows"]["81-90"]["s10-24|h0|L42-46"]
        # The first process's 100 turns, then the second's 50 (the gap between them is unknown).
        self.assertEqual((row["decisions"], row["game_turns"], row["instant_death"]), (4, 150, 2))
        self.assertEqual(row["escapes"], {"teleport": 2})
        self.assertEqual(self.stored()["first_entry"]["81-90"]["turn"], 100)

    def test_the_write_is_atomic(self):
        policy = self.policy()
        self.observe(policy, board(turn=100))
        life_records.flush(policy)
        before = self.path.read_text(encoding="utf-8")
        self.observe(policy, board(turn=200))
        with mock.patch.object(os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                life_records.flush(policy)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before)
        self.assertEqual(self.stored()["rows"]["81-90"]["s10-24|h0|L42-46"]["decisions"], 1)

    def test_the_death_is_written_with_the_summary(self):
        policy = self.policy()
        self.observe(policy, board(depth=95, turn=100, speed=24))
        life_records.write_end(policy, board(depth=95, turn=120, speed=24, hp=-1), "death", 0.0)
        self.assertEqual([death["bucket"] for death in self.stored()["deaths"]], ["s10-24|h0|L42-46"])

    def test_a_life_s_block_stays_small(self):
        # Every band and bucket visited, every escape kind: still a few KB.
        exposure = deep_exposure.DeepExposure()
        turn = 0
        for depth in (55, 75, 85, 95, 100):
            for speed in (5, 15, 30):
                for hasted in (False, True):
                    for level in (40, 45, 50):
                        for reason in ("emergency:teleport", "emergency:destruction",
                                       "status-threat:teleport-away", "emergency:recall",
                                       "emergency:stairs"):
                            turn += 10
                            exposure.note(board(depth=depth, speed=speed, hasted=hasted, level=level,
                                                turn=turn, hp=10 ** 6, max_hp=10 ** 6),
                                          reason, facts(instant_death=True))
        size = len(json.dumps(exposure.as_record()))
        self.assertLess(size, 40_000)
        self.assertEqual(sum(len(rows) for rows in exposure.rows.values()), 5 * 18)


class RecordOnlyTest(unittest.TestCase):
    """Nothing on the decision path reads the record back: only the recorders import it."""

    # arrival_record (2026-12-10) reads the facts this module adds to the decision facts.
    RECORDERS = {"life_records.py", "cli.py", "deep_exposure.py", "arrival_record.py"}
    # cli's uses: the facts' schema and the facts' capture, both written for the record.
    CLI_FUNCTIONS = {"_empty_decision_facts", "_capture_decision_facts_unchecked"}

    def test_only_the_recorders_import_it(self):
        importers = set()
        for path in (ROOT / "src" / "hengbot").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = ()
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [f"{node.module}.{alias.name}" for alias in node.names] + [node.module or ""]
                if any(name and name.split(".")[-1] == "deep_exposure"
                       or name == "hengbot.deep_exposure" for name in names):
                    importers.add(path.name)
        self.assertLessEqual(importers, self.RECORDERS)
        self.assertIn("life_records.py", importers)

    def test_cli_uses_it_only_in_the_facts(self):
        tree = ast.parse((ROOT / "src" / "hengbot" / "cli.py").read_text(encoding="utf-8"))
        users = set()
        for function in ast.walk(tree):
            if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for node in ast.walk(function):
                    if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                            and node.value.id == "deep_exposure"):
                        users.add(function.name)
        self.assertEqual(users, self.CLI_FUNCTIONS)

    def test_life_records_is_read_by_no_decision_module(self):
        importers = set()
        for path in (ROOT / "src" / "hengbot").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            if "life_records" in text and path.name not in ("life_records.py",):
                for node in ast.walk(ast.parse(text)):
                    if isinstance(node, (ast.Import, ast.ImportFrom)):
                        names = [alias.name for alias in node.names] + [getattr(node, "module", "") or ""]
                        if any(name.split(".")[-1] == "life_records" for name in names):
                            importers.add(path.name)
        # The 2026-12-10 records life_records feeds (record only themselves).
        self.assertEqual(importers, {"cli.py", "arrival_record.py", "town_visit_record.py"})


class ReportTest(unittest.TestCase):
    def test_clopper_pearson(self):
        lower, upper = deep_exposure_report.clopper_pearson(5, 10)
        self.assertAlmostEqual(lower, 0.1871, places=4)
        self.assertAlmostEqual(upper, 0.8129, places=4)
        self.assertEqual(deep_exposure_report.clopper_pearson(0, 10)[0], 0.0)
        self.assertAlmostEqual(deep_exposure_report.clopper_pearson(0, 10)[1], 0.3085, places=4)

    def test_the_rate_ratio(self):
        # speed-causation-1204 0: 5 deaths in 3.19 M turns against 1 in 0.64 M, the same rate.
        ratio, lower, upper = deep_exposure_report.rate_ratio(5, 3.19, 1, 0.64)
        self.assertAlmostEqual(ratio, 1.003, places=3)
        self.assertLess(lower, 1.0)
        self.assertGreater(upper, 1.0)
        self.assertIsNone(deep_exposure_report.rate_ratio(0, 1.0, 0, 1.0))
        self.assertEqual(deep_exposure_report.rate_ratio(3, 1.0, 0, 1.0)[2], math.inf)

    def test_the_report_reads_the_summaries(self):
        with TemporaryDirectory() as scratch:
            for life, speed in (("life-001", 5), ("life-002", 30)):
                directory = Path(scratch) / "n1-x" / life / "jsonlog"
                directory.mkdir(parents=True)
                policy = SimpleNamespace(last_reason=None)
                policy._life_summary_path = directory / life_records.SUMMARY_FILE
                for turn in range(0, 50_000, 1000):
                    life_records.observe(policy, board(turn=turn, speed=speed), ";", "explore",
                                         facts(instant_death=turn % 5000 == 0), 0.0, 10_000)
                life_records.write_end(policy, board(turn=50_000, speed=speed), "death", 0.0)
            found = deep_exposure_report.load(Path(scratch))
            self.assertEqual(len(found), 2)  # life-end.json's nested copy is not read
            merged = deep_exposure_report.merge(block for _path, block in found)
            self.assertEqual(merged["81-90"]["s<10|h0|L42-46"]["instant_death"], 10)
            self.assertEqual(merged["81-90"]["s25+|h0|L42-46"]["deaths"], 1)
            text = deep_exposure_report.report(merged, len(found))
            self.assertIn("rate ratio by speed", text)
            self.assertIn("s<10|h0|L42-46", text)


if __name__ == "__main__":
    unittest.main()
