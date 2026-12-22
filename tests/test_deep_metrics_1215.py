"""The 80F+ measurement (owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」):
the build on every arrival line and the slot's copy of the lines (deep_metrics_copy), the floor's
counters (deep_floor_tally), and the reader (scripts/deep_metrics.py) on real lines of the
2026-12-15 baseline (old format, tests/fixtures/deep-metrics-1215) and lines of the new format.
Record only: written through life_records ``observe`` as cli does.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import contextlib
import importlib.util
import io
import json
import shutil
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import (arrival_record, deep_floor_tally, deep_metrics_copy, destruction_use,
                     life_records, speed_item_record)
from hengbot.model import InventoryItem, MonsterState, PlayerState, Position, Snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "deep-metrics-1215" / "n1-b-life-458-arrivals.jsonl"
_SPEC = importlib.util.spec_from_file_location("deep_metrics", ROOT / "scripts" / "deep_metrics.py")
deep_metrics = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(deep_metrics)

RING, AMULET = 45, 40
GOOD_RACE, PLAIN_RACE = 900, 901


def monster(index, y, x, race):
    return MonsterState(index=index, position=Position(y, x), hp=100, max_hp=100, distance=5,
                        friendly=False, pet=False, asleep=False, level=70, race_id=race,
                        name="古代竜" if race == GOOD_RACE else "オーク")


def board(*, depth=85, turn=1000, at=(5, 5), messages=(), visible=(), found=(), inventory=()):
    player = PlayerState(position=Position(*at), hp=500, max_hp=500, mp=0, max_mp=0, level=45,
                         speed=120, abilities=frozenset())
    return Snapshot(player=player, grids={}, visible_monsters=list(visible), detected_monsters=[],
                    turn=turn, floor_key=(1, depth, 0), town_flag=False,
                    messages=tuple(messages), inventory=list(inventory), equipment=[],
                    equipment_observed=True, found_items=tuple(found))


def policy_at(summary_path, knowledge=None):
    policy = SimpleNamespace(last_reason=None)
    policy._life_summary_path = Path(summary_path)
    if knowledge is not None:
        policy._monrace_knowledge = knowledge
    return policy


def observe(policy, snapshot, reason="explore", now=0.0):
    return life_records.observe(policy, snapshot, ";2", reason, None, now, 10_000)


def read(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


class _Slot(unittest.TestCase):
    """``<slot>/life-007/jsonlog/life-summary.json``, as the soak runner lays a life out."""

    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.slot = Path(scratch.name) / "n1-x"
        self.jsonlog = self.slot / "life-007" / "jsonlog"
        self.jsonlog.mkdir(parents=True)
        self.policy = policy_at(self.jsonlog / life_records.SUMMARY_FILE)


class LineWriterTest(_Slot):
    def test_the_line_names_the_build_and_the_slot_keeps_a_copy(self):
        observe(self.policy, board(depth=85, turn=10))
        observe(self.policy, board(depth=86, turn=20))
        observe(self.policy, board(depth=87, turn=30))
        own = read(self.jsonlog / arrival_record.FILE)
        self.assertEqual([line["d"] for line in own], [85, 86])
        checkout = Path(deep_metrics_copy.__file__).resolve().parents[2].name
        self.assertEqual({line["b"] for line in own}, {checkout})
        copy = self.slot / deep_metrics_copy.DIRECTORY / "life-007-arrivals.jsonl"
        self.assertEqual(copy.read_text(encoding="utf-8"),
                         (self.jsonlog / arrival_record.FILE).read_text(encoding="utf-8"))

    def test_the_speed_items_are_copied_too(self):
        ring = InventoryItem(slot="a", name="Ring of Speed", count=1, tval=RING, sval=31,
                             aware=True, known=True, pval=0)
        observe(self.policy, board(turn=1))
        observe(self.policy, board(turn=2, inventory=[ring]))
        copy = self.slot / deep_metrics_copy.DIRECTORY / f"life-007-{speed_item_record.FILE}"
        self.assertEqual([line["src"] for line in read(copy)], ["picked"])

    def test_an_unwritable_slot_never_raises_and_keeps_the_life_file(self):
        (self.slot / deep_metrics_copy.DIRECTORY).write_text("not a directory", encoding="utf-8")
        before = deep_metrics_copy.failures
        observe(self.policy, board(depth=85, turn=10))
        observe(self.policy, board(depth=86, turn=20))
        self.assertEqual(len(read(self.jsonlog / arrival_record.FILE)), 1)
        self.assertEqual(deep_metrics_copy.failures, before + 1)
        self.assertEqual(life_records.state(self.policy).record_errors, {})

    def test_a_directory_that_is_not_a_life_gets_no_copy(self):
        self.assertIsNone(deep_metrics_copy.slot_copy_path(self.slot / "x" / "life-summary.json", "a"))
        self.assertIsNone(deep_metrics_copy.slot_copy_path(
            self.slot / "life-007" / "other" / "life-summary.json", "a"))
        self.assertEqual(deep_metrics_copy.slot_copy_path(self.jsonlog / "life-summary.json", "a"),
                         self.slot / "deep-metrics" / "life-007-a")


class FloorTallyTest(_Slot):
    def setUp(self):
        super().setUp()
        good = SimpleNamespace(flags=frozenset({"DROP_GOOD"}), level=70, names=("古代竜",),
                               can_multiply=False)
        plain = SimpleNamespace(flags=frozenset(), level=70, names=("オーク",), can_multiply=False)
        self.policy._monrace_knowledge = {GOOD_RACE: good, PLAIN_RACE: plain}
        self.memory = destruction_use.Memory()
        setattr(self.policy, destruction_use.MEMORY, self.memory)

    def play(self):
        observe(self.policy, board(turn=10, at=(5, 5), found=((6, 6, 1, RING), (20, 20, 1, AMULET)),
                                   visible=[monster(2, 8, 8, GOOD_RACE),
                                            monster(3, 9, 9, PLAIN_RACE)]), now=0.0)
        observe(self.policy, board(turn=20, at=(6, 6), found=((20, 20, 1, AMULET),),
                                   messages=("スピードの指輪(c)を拾った。",),
                                   visible=[monster(2, 8, 8, GOOD_RACE)]), now=10.0)
        cast = board(turn=30, at=(6, 7), found=((20, 20, 1, AMULET),),
                     messages=("古代竜を倒した。",), visible=[monster(4, 21, 21, GOOD_RACE)])
        self.memory.pending = (cast.floor_key, cast.turn, Position(20, 18))
        self.memory.powerful = True
        observe(self.policy, cast, reason="emergency:destruction:powered", now=20.0)
        observe(self.policy, board(turn=40, at=(6, 6), messages=(destruction_use.FLASH[0],)),
                now=1000.0)
        observe(self.policy, board(turn=50, at=(30, 30)), now=1010.0)

    def test_the_floor_counters(self):
        self.play()
        observe(self.policy, board(depth=86, turn=60), now=1020.0)
        (line,) = read(self.jsonlog / arrival_record.FILE)
        self.assertEqual(line["ws"], 30.0)          # the 980 s gap is not counted
        self.assertEqual((line["sv"], line["sn"]), (1, 2))  # the teleport is not a step
        self.assertEqual(line["jw"], {"s": 2, "p": 1, "e": 1})
        self.assertEqual(line["gd"], {"n": 2, "k": 1, "e": 1})   # the orc is no good dropper
        self.assertEqual((line["dp"], line["esc"]), (1, {"destruction": 1}))

    def test_an_erased_dropper_shown_later_is_taken_out_of_the_erased(self):
        """fit-dropper-spared-1222: the dropper read gone on the flash board and detected again
        on the visit is ``u``, not ``e`` (e + u is the old reading)."""
        self.play()
        observe(self.policy, board(turn=55, at=(30, 30), visible=[monster(4, 22, 21, GOOD_RACE)]),
                now=1015.0)
        observe(self.policy, board(depth=86, turn=60), now=1020.0)
        (line,) = read(self.jsonlog / arrival_record.FILE)
        self.assertEqual(line["gd"], {"n": 2, "k": 1, "u": 1})

    def test_failed_casts_and_uses_on_survivors(self):
        """n1e-022-destruction-burn-1221: ``df`` the failed cast, ``dr`` a use whose ``leaving``
        names a member of the floor's last landed use's set (the circle missed it)."""
        def cast(turn, leaving):
            board_ = board(turn=turn, at=(6, 6))
            self.memory.pending = (board_.floor_key, board_.turn, Position(6, 6))
            self.memory.powerful = False
            self.memory.note = (turn, {"leaving": leaving})
            observe(self.policy, board_, reason="emergency:destruction:absorbed-power", now=turn)

        cast(10, [[7, 779, "カオス・ハウンド", False, 17]])
        observe(self.policy, board(turn=11, at=(6, 6), messages=(destruction_use.FLASH[0],)), now=11)
        cast(20, [[7, 779, "カオス・ハウンド", False, 15]])
        observe(self.policy, board(turn=21, at=(6, 6), messages=("呪文をうまく唱えられなかった！",)),
                now=21)
        cast(30, [[8, 779, "カオス・ハウンド", False, 15]])
        observe(self.policy, board(depth=86, turn=40), now=40)
        (line,) = read(self.jsonlog / arrival_record.FILE)
        self.assertEqual((line["dr"], line["df"]), (1, 1))

    def test_zeros_are_left_out_and_a_new_floor_starts_anew(self):
        self.play()
        observe(self.policy, board(depth=86, turn=60, at=(1, 1)), now=1020.0)
        observe(self.policy, board(depth=86, turn=70, at=(1, 2)), now=1030.0)
        observe(self.policy, board(depth=87, turn=80), now=1040.0)
        second = read(self.jsonlog / arrival_record.FILE)[1]
        self.assertEqual((second["ws"], second["sn"]), (10.0, 1))
        for name in ("sv", "jw", "gd", "dp"):
            self.assertNotIn(name, second)

    def test_the_counters_go_on_after_a_restart(self):
        self.play()
        life_records.at_exit(self.policy, "deploy", 0.0)
        knowledge = self.policy._monrace_knowledge
        self.policy = policy_at(self.jsonlog / life_records.SUMMARY_FILE, knowledge)
        life_records.restore(self.policy)
        observe(self.policy, board(turn=70, at=(30, 31)), now=1020.0)
        observe(self.policy, board(depth=86, turn=80), now=1030.0)
        (line,) = read(self.jsonlog / arrival_record.FILE)
        self.assertEqual(line["jw"], {"s": 2, "p": 1, "e": 1})
        self.assertEqual(line["ws"], 40.0)
        self.assertEqual(line["sn"], 2)   # the cells walked are this process's only

    def test_a_failing_tally_is_counted_not_raised(self):
        with mock.patch.object(deep_floor_tally.FloorTally, "tally_board", side_effect=RuntimeError("x")):
            observe(self.policy, board(turn=10))
            observe(self.policy, board(depth=86, turn=20))
        life = life_records.state(self.policy)
        self.assertEqual(life.record_errors, {"floor_tally": 2})
        self.assertEqual(len(read(self.jsonlog / arrival_record.FILE)), 1)


class RecordOnlyTest(unittest.TestCase):
    def test_no_decision_module_imports_them(self):
        names = {"deep_floor_tally", "deep_metrics_copy"}
        # The record-only writers (no decision path reads them): wilderness_floor_event and
        # gate_hold_record copy their lines with deep_metrics_copy as speed_item_record does.
        allowed = {"life_records.py", "arrival_record.py", "speed_item_record.py",
                   "wilderness_floor_event.py", "gate_hold_record.py"}
        importers = set()
        for path in (ROOT / "src" / "hengbot").rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                found = ()
                if isinstance(node, ast.Import):
                    found = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    found = [node.module or ""] + [alias.name for alias in node.names]
                if any(name.split(".")[-1] in names for name in found):
                    importers.add(path.name)
        self.assertLessEqual(importers, allowed)


def _new_lines(w0):
    """Three lines of the 2026-12-15 format on one life: a hunt from 80F to +25."""
    common = {"dg": 1, "lv": 47, "hp": 900, "mhp": 900, "cs": 20, "b": "bot-new", "lt": 0}
    return [
        {**common, "t": 1, "w": w0, "d": 80, "sp": 10, "dec": 100, "k": 1, "pk": 2,
         "esc": {"destruction": 2}, "dp": 1, "ws": 20, "sv": 3, "sn": 7, "end": "recall",
         "lr": "deep-t1:recall-wait", "rt": {"tr": "stuck:deep-recall"},
         "rd": {"r": "stuck:deep-recall"}, "lo": {"s": 10, "e": 3, "p": 0, "c": 0},
         "jw": {"s": 2, "p": 1, "e": 1}, "gd": {"n": 2, "k": 1, "e": 1},
         "hf": {"kn": 1, "fe": 0, "ab": 1, "why": "t1-in-fire"}},
        {**common, "t": 2, "w": w0 + 100, "d": 85, "sp": 10, "dec": 50, "k": 0, "pk": 0,
         "esc": {}, "ws": 30, "end": "stairs_down", "lr": "descend",
         "lo": {"s": 0, "e": 0, "p": 0, "c": 0}},
        {**common, "t": 3, "w": w0 + 7200, "d": 86, "sp": 25, "dec": 60, "k": 3, "pk": 1,
         "esc": {}, "ws": 10, "end": "stairs_up", "lr": "sensed-t1:stairs",
         "lo": {"s": 5, "e": 0, "p": 0, "c": 0}, "jw": {"s": 1}},
    ]


class DeepMetricsTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        slot = self.root / "n1-b"
        (slot / "life-458" / "jsonlog").mkdir(parents=True)
        shutil.copy(FIXTURE, slot / "life-458" / "jsonlog" / "arrivals.jsonl")
        old = [json.loads(line) for line in FIXTURE.read_text(encoding="utf-8").splitlines()]
        self.w0 = old[-1]["w"] + 1000
        stamp = datetime.fromtimestamp(old[0]["w"] - 100).astimezone().strftime("%Y-%m-%dT%H:%M:%S%z")
        (slot / "events.jsonl").write_text(json.dumps({"time": stamp, "build": "bot-old",
                                                       "event": "heartbeat"}) + "\n",
                                           encoding="utf-8")
        (slot / "deep-metrics").mkdir()
        (slot / "deep-metrics" / "life-459-arrivals.jsonl").write_text(
            "".join(json.dumps(line) + "\n" for line in _new_lines(self.w0)), encoding="utf-8")

    def run_json(self, *arguments):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            deep_metrics.main([*arguments, "--json"])
        return json.loads(output.getvalue())

    def value(self, result, group, metric):
        row = result["groups"][group]["metrics"][metric]
        return None if row is None else round(row["value"], 3)

    def test_the_baseline_file_as_it_is(self):
        result = self.run_json(str(FIXTURE))
        group = result["groups"]["all"]
        self.assertEqual(group["sample"], {"floors": 8, "lives": 1, "hours": 0.0})
        self.assertEqual(self.value(result, "all", "decisions per floor"), 122.875)
        self.assertEqual(self.value(result, "all", "kills per floor"), 4.25)
        self.assertEqual(self.value(result, "all", "pickups per floor"), 1.125)
        self.assertEqual(self.value(result, "all", "casts per floor (all)"), 2.0)
        self.assertEqual(self.value(result, "all", "floors per hour"), 146.512)   # 7 / 172 s
        for metric in ("items picked %", "rings+amulets erased %", "good droppers killed %",
                       "casts per floor powered", "steps on walked cells %", "hunted known",
                       "town round trip seconds (median)", "hunt hours 80F->+25 (median)"):
            self.assertIsNone(group["metrics"][metric], metric)
        self.assertTrue(group["metrics"]["kills per floor"]["small"])

    def test_by_build_reads_the_old_builds_from_the_events(self):
        result = self.run_json(str(self.root), "--by", "build")
        self.assertEqual(sorted(result["groups"]), ["bot-new", "bot-old"])
        self.assertEqual(result["groups"]["bot-old"]["sample"]["floors"], 8)
        self.assertEqual(self.value(result, "bot-new", "items picked %"), 20.0)
        self.assertEqual(self.value(result, "bot-new", "items erased by own cast %"), 20.0)
        self.assertEqual(self.value(result, "bot-new", "items left %"), 60.0)
        self.assertEqual(self.value(result, "bot-new", "rings+amulets picked %"), 33.333)
        self.assertEqual(self.value(result, "bot-new", "good droppers killed %"), 50.0)
        self.assertEqual(self.value(result, "bot-new", "hunted abandoned %"), 100.0)
        self.assertEqual(self.value(result, "bot-new", "steps on walked cells %"), 30.0)
        self.assertEqual(self.value(result, "bot-new", "casts per floor powered"), 0.333)
        self.assertEqual(self.value(result, "bot-new", "town round trip seconds (median)"), 80.0)
        self.assertEqual(self.value(result, "bot-new", "hunt floors 80F->+25 (median)"), 2)
        self.assertEqual(self.value(result, "bot-new", "hunt hours 80F->+25 (median)"), 2.0)
        tables = result["groups"]["bot-new"]["tables"]
        self.assertEqual(tables["abandon reason"], {"t1-in-fire": 1})
        self.assertEqual(tables["return trigger"], {"stuck:deep-recall": 1})

    def test_before_and_after_a_build(self):
        result = self.run_json(str(self.root), "--split", "bot-new")
        self.assertEqual(result["info"]["split_time"], self.w0)
        self.assertEqual([result["groups"][name]["sample"]["floors"]
                          for name in ("1 before", "2 after")], [8, 3])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            deep_metrics.main([str(self.root), "--split", "bot-new"])
        kills = next(row for row in output.getvalue().splitlines()
                     if row.startswith("kills per floor"))
        self.assertTrue(kills.endswith("?"), kills)    # 8 and 3 floors: too small to read
        picked = next(row for row in output.getvalue().splitlines()
                      if row.startswith("items picked %"))
        self.assertIn("n/a", picked)

    def test_the_difference_marks(self):
        self.assertEqual(deep_metrics.difference((1.0, 0.1, 100, False), (2.0, 0.1, 100, False)),
                         (1.0, "*"))
        self.assertEqual(deep_metrics.difference((1.0, 0.5, 100, False), (1.5, 0.5, 100, False)),
                         (0.5, ""))
        self.assertEqual(deep_metrics.difference((1.0, 0.1, 10, True), (2.0, 0.1, 100, False)),
                         (1.0, "?"))
        self.assertEqual(deep_metrics.difference(None, (2.0, 0.1, 100, False)), (None, ""))

    def test_a_life_found_twice_is_read_once(self):
        copy = self.root / "n1-b" / "deep-metrics" / "life-458-arrivals.jsonl"
        copy.write_text(FIXTURE.read_text(encoding="utf-8").splitlines(True)[0], encoding="utf-8")
        files, events = deep_metrics.discover([str(self.root)])
        self.assertEqual([(slot, life) for slot, life, _path in files],
                         [("n1-b", "life-458"), ("n1-b", "life-459")])
        self.assertEqual(files[0][2].name, "arrivals.jsonl")   # the larger file
        self.assertEqual(sorted(events), ["n1-b"])


class RuleLintTest(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location(
            "deep_metrics_rule_lint", ROOT / "scripts" / "deep_metrics_rule_lint.py")
        self.lint = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.lint)

    def test_an_80f_row_names_its_metrics(self):
        names = self.lint.metric_names()
        self.assertIn("items picked %", names)
        text = "\n".join([
            "| 日付 | 決めたこと | 根拠 | 置き換えた決定 | コミット |",
            "| 2026-12-16 | 85F の指輪を拾う。deep_metrics: hunted fetched % ↑; 比較: 前後300階 | x | x | x |",
            "| 2026-12-16 | 80〜90F の帰還を減らす | x | x | x |",
            "| 2026-12-16 | 91F の門。deep_metrics: speed ↑ | x | x | x |",
            "| 2026-12-16 | 50F+ の着地と 8F の採掘 | x | x | x |",
            "| 2026-12-14 | 85F の古い行 | x | x | x |",
        ])
        found = self.lint.findings(text, names)
        self.assertEqual(len(found), 2)
        self.assertIn("without 'deep_metrics:'", found[0])
        self.assertIn("names no deep_metrics row", found[1])


if __name__ == "__main__":
    unittest.main()
