"""life_records: the life's rolling summary, its last decisions and the terminal record.

Record only (2026-12-01): the bands, the restart reload, the atomic write, the bounded ring, the
recall and *Destruction* counts, the terminal record on a death board (cli ``incident_stop``) and
on the victory's message board, and the decision writer's hook (cli ``_write_decision``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import cli, destruction_use, life_records
from hengbot.model import PlayerState, Position, Snapshot


def board(*, depth=0, dungeon=1, turn=1000, hp=100, max_hp=100, exp=0, recalling=False,
          messages=(), level=30, position=(5, 5), town=None):
    in_town = (depth == 0) if town is None else town
    player = PlayerState(position=Position(*position), hp=hp, max_hp=max_hp, mp=0, max_mp=0,
                         level=level, exp=exp, gold=1234, recalling=recalling)
    return Snapshot(player=player, grids={}, visible_monsters=[], turn=turn,
                    floor_key=(0 if depth == 0 else dungeon, depth, 0), town_flag=in_town,
                    messages=tuple(messages))


def recorded_policy(directory):
    policy = SimpleNamespace(last_reason=None)
    policy._life_summary_path = Path(directory) / life_records.SUMMARY_FILE
    return policy


def observe(policy, snapshot, reason="explore", key=";2", now=0.0, interval=10_000):
    return life_records.observe(policy, snapshot, key, reason, None, now, interval)


class BandTest(unittest.TestCase):
    def test_the_bands_of_the_measurement(self):
        cases = {0: "town", 1: "1-29", 29: "1-29", 30: "30-49", 49: "30-49", 50: "50-79",
                 79: "50-79", 80: "80-98", 98: "80-98", 99: "99-100", 100: "99-100"}
        for depth, band in cases.items():
            with self.subTest(depth=depth):
                self.assertEqual(life_records.band_of(board(depth=depth)), band)

    def test_the_surface_is_town(self):
        self.assertEqual(life_records.band_of(board(depth=0, town=False)), "town")


class AccumulatorTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.policy = recorded_policy(self.scratch.name)

    def tearDown(self):
        self.scratch.cleanup()

    def test_no_path_records_nothing(self):
        policy = SimpleNamespace()
        self.assertFalse(observe(policy, board()))
        self.assertIsNone(life_records.state(policy))

    def test_turns_time_and_exp_go_to_the_band_they_were_spent_in(self):
        observe(self.policy, board(depth=50, turn=1000, exp=10), now=100.0)
        observe(self.policy, board(depth=50, turn=1050, exp=40), now=103.5)
        # The stairs: the 50F board's time and exp are 50F's, the arrival is 51F's.
        observe(self.policy, board(depth=80, turn=1100, exp=45), now=105.0)
        # A gap over WALL_GAP_CAP_SECONDS is no bot time.
        observe(self.policy, board(depth=80, turn=1120, exp=45),
                now=105.0 + life_records.WALL_GAP_CAP_SECONDS + 1)
        life = life_records.state(self.policy)
        self.assertEqual(life.bands["50-79"]["decisions"], 2)
        self.assertEqual(life.bands["50-79"]["game_turns"], 100)
        self.assertEqual(life.bands["50-79"]["wall_seconds"], 5.0)
        self.assertEqual(life.bands["50-79"]["exp"], 35)
        self.assertEqual(life.bands["80-98"]["arrivals"], 1)
        self.assertEqual(life.bands["80-98"]["game_turns"], 20)
        self.assertEqual(life.bands["80-98"]["wall_seconds"], 0.0)
        self.assertEqual(life.first_entry["80-98"]["level"], 30)
        self.assertEqual(life.first_entry["80-98"]["max_hp"], 100)
        self.assertEqual(life.first_entry["80-98"]["speed_permanent"], 110)

    def test_kill_lines_count_once_per_board(self):
        killed = board(depth=30, turn=2000, messages=("オークを葬り去った。", "コボルドは死んだ。 <x3>"))
        observe(self.policy, killed)
        observe(self.policy, killed)   # the same board decided again
        self.assertEqual(life_records.state(self.policy).bands["30-49"]["kills"], 4)

    def test_recall_reads_by_the_reason_that_read_them_and_town_visits(self):
        observe(self.policy, board(depth=40, turn=10), reason="return:recall", key="r_")
        observe(self.policy, board(depth=40, turn=20, recalling=True), reason="recall-wait:rest")
        observe(self.policy, board(depth=0, turn=30), reason="town:arrive")
        observe(self.policy, board(depth=0, turn=40), reason="town:read-recall", key="r_")
        observe(self.policy, board(depth=0, turn=50, recalling=True), reason="town:wait")
        life = life_records.state(self.policy)
        self.assertEqual(life.recall_reads, {"up": {"return:recall": 1},
                                             "down": {"town:read-recall": 1}})
        self.assertEqual(life.town_visits, 1)

    def test_the_reason_tables_are_bounded(self):
        table = {}
        for index in range(life_records.REASON_CAP + 10):
            life_records._count(table, f"reason-{index}")
        self.assertEqual(len(table), life_records.REASON_CAP + 1)
        self.assertEqual(table[life_records.OTHER], 10)

    def test_destruction_uses_landed_and_failed(self):
        memory = destruction_use.Memory()
        setattr(self.policy, destruction_use.MEMORY, memory)
        used = board(depth=60, turn=100)
        memory.pending = (used.floor_key, used.turn, used.player.position)
        observe(self.policy, used, reason="emergency:destruction")
        memory.pending = None   # destruction_use.observe settles it on the next board
        observe(self.policy, board(depth=60, turn=110, messages=destruction_use.FLASH[:1]))
        used = board(depth=60, turn=200)
        memory.pending = (used.floor_key, used.turn, used.player.position)
        observe(self.policy, used, reason="emergency:destruction")
        memory.pending = None
        observe(self.policy, board(depth=60, turn=210, messages=("杖をうまく使えなかった。",)))
        self.assertEqual(life_records.state(self.policy).destruction,
                         {"uses": 2, "landed": 1, "failed": 1, "unsettled": 0,
                          "cast_failed": 1})

    def test_the_ring_is_bounded(self):
        for index in range(life_records.RING_ROWS + 200):
            observe(self.policy, board(depth=10, turn=index))
        life = life_records.state(self.policy)
        self.assertEqual(len(life.ring), life_records.RING_ROWS)
        self.assertEqual(life.ring[0]["t"], 200)
        life_records.flush(self.policy)
        lines = (Path(self.scratch.name) / life_records.RING_FILE).read_text(
            encoding="utf-8").splitlines()
        self.assertEqual(len(lines), life_records.RING_ROWS)
        self.assertEqual(json.loads(lines[-1])["t"], life_records.RING_ROWS + 199)

    def test_due_every_interval(self):
        self.assertTrue(observe(self.policy, board(), now=100.0, interval=180))
        self.assertFalse(observe(self.policy, board(turn=1001), now=279.0, interval=180))
        self.assertTrue(observe(self.policy, board(turn=1002), now=280.0, interval=180))


class PersistenceTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.directory = Path(self.scratch.name)

    def tearDown(self):
        self.scratch.cleanup()

    def test_a_restart_reloads_the_summary_and_the_ring(self):
        first = recorded_policy(self.directory)
        life_records.restore(first)
        observe(first, board(depth=50, turn=100, exp=0), reason="explore", now=10.0)
        observe(first, board(depth=50, turn=160, exp=7), reason="melee", now=12.0)
        life_records.at_exit(first, "loop-detected", 13.0)
        second = recorded_policy(self.directory)
        life_records.restore(second)
        life = life_records.state(second)
        self.assertEqual(life.process_starts, 2)
        self.assertEqual(life.bands["50-79"]["decisions"], 2)
        self.assertEqual(life.bands["50-79"]["game_turns"], 60)
        self.assertEqual(life.bands["50-79"]["exp"], 7)
        self.assertEqual(life.exits, {"loop-detected": 1})
        self.assertEqual([row["r"] for row in life.ring], ["explore", "melee"])
        # The new process counts no time across the restart (no previous board of its own).
        observe(second, board(depth=50, turn=500, exp=7), now=20.0)
        self.assertEqual(life.bands["50-79"]["game_turns"], 60)
        self.assertEqual(life.bands["50-79"]["decisions"], 3)

    def test_an_unreadable_summary_starts_a_new_one(self):
        (self.directory / life_records.SUMMARY_FILE).write_text("{torn", encoding="utf-8")
        policy = recorded_policy(self.directory)
        life_records.restore(policy)
        self.assertEqual(life_records.state(policy).process_starts, 1)

    def test_the_write_is_atomic(self):
        policy = recorded_policy(self.directory)
        life_records.restore(policy)
        observe(policy, board(depth=5))
        life_records.flush(policy)
        path = self.directory / life_records.SUMMARY_FILE
        before = path.read_text(encoding="utf-8")
        observe(policy, board(depth=6, turn=2000))
        with mock.patch.object(life_records.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                life_records.flush(policy)
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        life_records.flush(policy)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["bands"]["1-29"]["decisions"], 2)

    def test_files_stay_small(self):
        policy = recorded_policy(self.directory)
        life_records.restore(policy)
        long_reason = "x" * 1000
        for index in range(2000):
            observe(policy, board(depth=1 + index % 100, turn=index),
                    reason=f"{long_reason}{index}", key="k" * 500)
        life_records.flush(policy)
        for name in (life_records.SUMMARY_FILE, life_records.RING_FILE):
            self.assertLess((self.directory / name).stat().st_size, 200_000, name)


class TerminalRecordTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.directory = Path(self.scratch.name)
        self.policy = recorded_policy(self.directory)
        life_records.restore(self.policy)

    def tearDown(self):
        self.scratch.cleanup()

    def end(self):
        return json.loads((self.directory / life_records.END_FILE).read_text(encoding="utf-8"))

    def test_a_death_board_writes_life_end(self):
        for index in range(80):
            observe(self.policy, board(depth=90, turn=index, hp=800 - index), reason="melee")
        last = board(depth=90, turn=80, hp=12, messages=("グレート・ヘル・ワイアームが火炎のブレスを吐いた。",))
        observe(self.policy, last, reason="melee")
        cli._record_life_end(self.policy, last, "death")
        end = self.end()
        self.assertEqual(end["outcome"], "death")
        self.assertEqual((end["depth"], end["dungeon"], end["level"]), (90, 1, 30))
        self.assertEqual(len(end["timeline"]), life_records.END_TIMELINE_ROWS)
        self.assertEqual(end["timeline"][-1]["hp"], 12)
        self.assertIn("火炎のブレス", end["last_messages"][-1])
        self.assertEqual(end["summary"]["bands"]["80-98"]["decisions"], 81)
        self.assertEqual(end["summary"]["ended"]["outcome"], "death")
        # The summary and the ring are written at the same moment.
        self.assertEqual(json.loads((self.directory / life_records.SUMMARY_FILE).read_text(
            encoding="utf-8"))["ended"]["outcome"], "death")
        self.assertTrue((self.directory / life_records.RING_FILE).is_file())

    def test_the_victory_message_writes_life_end_once(self):
        observe(self.policy, board(depth=100, turn=1))
        observe(self.policy, board(depth=100, turn=2, messages=(
            "『混沌のサーペント』を倒した。", life_records.WIN_MESSAGES[0])))
        self.assertEqual(self.end()["outcome"], "winner")
        observe(self.policy, board(depth=0, turn=3, messages=(life_records.WIN_MESSAGES[0],)))
        cli._record_life_end(self.policy, board(depth=0, turn=4), "death")
        self.assertEqual(self.end()["turn"], 2)


class DecisionWriterHookTest(unittest.TestCase):
    """cli ``_write_decision`` counts every written decision and writes the records with the
    heartbeat's ``current`` read as an observer."""

    def test_written_decisions_reach_the_summary(self):
        from tests.support.recorded import EDIT, _policy
        from hengbot.monrace_knowledge import load_monrace_knowledge
        with TemporaryDirectory() as scratch:
            directory = Path(scratch)
            policy = _policy(directory, load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
            policy._life_summary_path = directory / life_records.SUMMARY_FILE
            life_records.restore(policy)
            snapshot = board(depth=49, turn=10)
            policy.prime(snapshot)
            cli._write_decision(directory / "bot-decisions.jsonl", snapshot, ";2", "explore", policy)
            summary = json.loads((directory / life_records.SUMMARY_FILE).read_text(encoding="utf-8"))
        self.assertEqual(summary["bands"]["30-49"]["decisions"], 1)
        current = summary["current"]
        self.assertEqual(current["next_gate"]["depth"], 50)
        self.assertIn("telepathy", current["next_gate"]["unmet"])
        self.assertEqual((current["hp"], current["gold"], current["speed_permanent"]), (100, 1234, 110))


FIXTURES = Path(__file__).with_name("fixtures")


def recorded_decisions(monrace):
    """{fixture: [(board, key, reason)]}: the recorded boards of 2026-11-30 with the live key and
    reason of each (n1-a life-546 Angband 58F, n1-c life-227 Castle 29F, two town visits)."""
    import gzip
    import lzma
    from hengbot.model import parse_snapshot

    def xz(path):
        return lzma.decompress(path.read_bytes()).decode("utf-8")

    found = {}
    ranged = FIXTURES / "n1a-546-ranged-kill-loop-1130"
    live = {}
    for turn, reason, key, _sequence in json.loads(xz(ranged / "live-decisions.json.xz")):
        live.setdefault(turn, (reason, key))
    found["n1a-546-ranged-kill-loop-1130"] = [
        (parse_snapshot(raw, monrace), live[raw["turn"]][1], live[raw["turn"]][0])
        for raw in map(json.loads, xz(ranged / "boards.jsonl.xz").splitlines()) if raw["turn"] in live]
    anaguma = json.loads(gzip.decompress((FIXTURES / "n1c-227-breeder-anaguma-1130.json.gz").read_bytes()))
    decided = {row["turn"]: (row["reason"], row["key"]) for row in anaguma["decisions"]}
    found["n1c-227-breeder-anaguma-1130"] = [
        (parse_snapshot(raw, monrace), decided[raw["turn"]][1], decided[raw["turn"]][0])
        for raw in anaguma["boards"] if raw["turn"] in decided]
    for name in ("n1c-227-repetition-loop-1130", "n1a-546-home-churn-1130"):
        rows = []
        for entry in map(json.loads, xz(FIXTURES / name / "journal.jsonl.xz").splitlines()):
            line = entry["line"] if entry["line"] is not None else entry["inputs"][-1]
            rows.append((parse_snapshot(json.loads(line), monrace), entry["key"] or "", entry["reason"]))
        found[name] = rows
    return found


class RecordedReplayTest(unittest.TestCase):
    """Over 500 recorded decisions of 2026-11-30, the summary's numbers are the record's."""

    @classmethod
    def setUpClass(cls):
        from tests.support.recorded import EDIT
        from hengbot.monrace_knowledge import load_monrace_knowledge
        cls.fixtures = recorded_decisions(load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
        cls.summaries = {}
        for name, rows in cls.fixtures.items():
            with TemporaryDirectory() as scratch:
                policy = recorded_policy(scratch)
                life_records.restore(policy)
                for index, (snapshot, key, reason) in enumerate(rows):
                    observe(policy, snapshot, reason=reason, key=key, now=float(index))
                life_records.at_exit(policy, "loop-detected", float(len(rows)))
                cls.summaries[name] = json.loads(
                    (Path(scratch) / life_records.SUMMARY_FILE).read_text(encoding="utf-8"))

    def test_over_500_decisions(self):
        self.assertGreaterEqual(sum(len(rows) for rows in self.fixtures.values()), 500)

    def test_every_decision_is_counted_in_its_band(self):
        for name, rows in self.fixtures.items():
            with self.subTest(fixture=name):
                bands = self.summaries[name]["bands"]
                self.assertEqual(sum(band["decisions"] for band in bands.values()), len(rows))
                expected = {}
                for snapshot, _key, _reason in rows:
                    band = life_records.band_of(snapshot)
                    expected[band] = expected.get(band, 0) + 1
                self.assertEqual({band: row["decisions"] for band, row in bands.items()
                                  if row["decisions"]}, expected)

    def test_game_turns_and_exp_are_the_record_s(self):
        for name, rows in self.fixtures.items():
            with self.subTest(fixture=name):
                bands = self.summaries[name]["bands"]
                turns = sum(max(0, b[0].turn - a[0].turn) for a, b in zip(rows, rows[1:]))
                exp = sum(max(0, b[0].player.exp - a[0].player.exp) for a, b in zip(rows, rows[1:]))
                self.assertEqual(sum(band["game_turns"] for band in bands.values()), turns)
                self.assertEqual(sum(band["exp"] for band in bands.values()), exp)
                self.assertEqual(sum(band["wall_seconds"] for band in bands.values()), len(rows) - 1)

    def test_the_kills_of_the_floors(self):
        # n1-c life-227's pocket killed the gremlins it struck (each a kill line on its board,
        # 63 of them); n1-a life-546's 58F floor shows 4 kill lines, Yibb-Tstll not among them
        # (it lived; the stop was the loop).
        self.assertEqual(self.summaries["n1c-227-breeder-anaguma-1130"]["bands"]["1-29"]["kills"], 63)
        self.assertEqual(self.summaries["n1a-546-ranged-kill-loop-1130"]["bands"]["50-79"]["kills"], 4)
        castle = self.summaries["n1c-227-breeder-anaguma-1130"]
        self.assertEqual(castle["first_entry"]["1-29"]["level"],
                         self.fixtures["n1c-227-breeder-anaguma-1130"][0][0].player.level)
        self.assertEqual(self.summaries["n1a-546-ranged-kill-loop-1130"]["exits"], {"loop-detected": 1})

    def test_one_process_and_its_exit(self):
        for name in self.fixtures:
            with self.subTest(fixture=name):
                self.assertEqual(self.summaries[name]["process_starts"], 1)
                self.assertEqual(self.summaries[name]["last_exit"]["reason"], "loop-detected")


if __name__ == "__main__":
    unittest.main()
