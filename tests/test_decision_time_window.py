"""decision_time_window: the decisions' wall time over the heartbeat's period (record only).

Supervisor 2026-12-17 (decision-speed-1217): the heartbeat's ``current`` block carries the median
and mean of the decision row's ``total_ms`` (wall time) of the last 30 minutes, town and dungeon apart, from
the timing the decision log row already holds (no file read).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import cli, life_records
from hengbot.decision_time_window import WINDOW_SECONDS, DecisionTimeWindow, decision_ms
from tests.test_life_records import board


class DecisionMsTest(unittest.TestCase):
    def test_the_row_wall_time_is_read(self):
        self.assertEqual(decision_ms({"choose_key_ms": 350.5, "facts_ms": 120.0,
                                      "total_ms": 520.5}), 520.5)

    def test_a_row_without_the_wall_time_counts_nothing(self):
        self.assertIsNone(decision_ms(None))
        self.assertIsNone(decision_ms({}))
        self.assertIsNone(decision_ms({"choose_key_ms": 3.0}))
        self.assertIsNone(decision_ms({"total_ms": None}))


class WindowTest(unittest.TestCase):
    def test_town_and_dungeon_apart_with_median_and_mean(self):
        window = DecisionTimeWindow()
        for now, town, ms in ((0, True, 500), (1, True, 700), (2, True, 300), (3, False, 100),
                              (4, False, 200)):
            window.note(float(now), town, {"total_ms": ms})
        self.assertEqual(window.report(5.0), {
            "town": {"n": 3, "median": 500.0, "mean": 500.0},
            "dungeon": {"n": 2, "median": 150.0, "mean": 150.0}})

    def test_decisions_older_than_the_heartbeat_period_leave(self):
        window = DecisionTimeWindow()
        window.note(0.0, True, {"total_ms": 900.0})
        window.note(100.0, False, {"total_ms": 50.0})
        self.assertEqual(window.report(WINDOW_SECONDS + 50.0),
                         {"dungeon": {"n": 1, "median": 50.0, "mean": 50.0}})
        self.assertEqual(window.report(WINDOW_SECONDS + 200.0), {})


class HeartbeatBlockTest(unittest.TestCase):
    """cli ``_write_decision`` passes the row's timing; the summary's ``current`` (the heartbeat's
    ``now``) carries ``decision_ms``."""

    def test_written_decisions_reach_the_current_block(self):
        from tests.support.recorded import EDIT, _policy
        from hengbot.monrace_knowledge import load_monrace_knowledge
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            policy = _policy(directory, load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
            policy._life_summary_path = directory / life_records.SUMMARY_FILE
            life_records.restore(policy)
            town, dungeon = board(depth=0, turn=10), board(depth=49, turn=20)
            policy.prime(town)
            cli._write_decision(directory / "bot-decisions.jsonl", town, "6", "town:walk", policy,
                                timing={"choose_key_ms": 400.0, "total_ms": 500.0})
            life_records.state(policy).next_flush = 0.0
            cli._write_decision(directory / "bot-decisions.jsonl", dungeon, ";2", "explore", policy,
                                timing={"choose_key_ms": 90.0, "total_ms": 120.0})
            summary = json.loads((directory / life_records.SUMMARY_FILE).read_text(encoding="utf-8"))
        self.assertEqual(summary["current"]["decision_ms"], {
            "town": {"n": 1, "median": 500.0, "mean": 500.0},
            "dungeon": {"n": 1, "median": 120.0, "mean": 120.0}})


if __name__ == "__main__":
    unittest.main()
