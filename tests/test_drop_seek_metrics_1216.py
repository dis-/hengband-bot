"""The measure of the walk to a detected good dropper (supervisor 2026-12-16, drop_seek): the
arrival line's ``ds`` (written on every 50F+ line, zeros too), the reader's ``good droppers killed
per hour`` and the ``drop seek`` rows, and one count per arrival where a restart wrote the open
line twice (about 1% of the lines, same arrival turn and floor).

DECLARED CONSTRUCTED: the arrival lines are written here in the 2026-12-15 format (as
tests/test_deep_metrics_1215.py's ``_new_lines``); the duplicate pair copies the shape a restart
leaves (the first line written at the restart, the second, closed later, with the floor's whole
counts).  The record test builds its board (no monster, Angband 85F).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import importlib.util
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import arrival_record, drop_seek
from hengbot.model import PlayerState, Position, Snapshot

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("deep_metrics", ROOT / "scripts" / "deep_metrics.py")
deep_metrics = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(deep_metrics)
W0 = 1797300000


def _line(t, w, depth, **fields):
    return {"t": t, "w": w, "dg": 1, "d": depth, "lv": 50, "hp": 900, "mhp": 900, "sp": 10,
            "cs": 20, "b": "bot-new", "lt": t + 10, "dec": 10, "k": 0, "pk": 0, "esc": {},
            "ws": 60, "end": "stairs_down", "lr": "descend", "lo": {"s": 0, "e": 0, "p": 0, "c": 0},
            **fields}


def _lines():
    """Four arrivals over 4 hours (3600 s apart), the second written twice by a restart."""
    restart_copy = _line(2, W0 + 3600, 82, gd={"n": 1}, ds={"st": 1, "re": 0, "ki": 0, "ab": 0,
                                                             "why": {}})
    return [
        _line(1, W0, 81, gd={"n": 2, "k": 1}, ds={"st": 1, "re": 1, "ki": 1, "ab": 0, "why": {}}),
        restart_copy,
        _line(2, W0 + 3600, 82, gd={"n": 1, "k": 1},
              ds={"st": 2, "re": 1, "ki": 1, "ab": 1, "why": {"no-progress": 1}}),
        _line(3, W0 + 7200, 83, gd={"n": 1, "k": 2},
              ds={"st": 0, "re": 0, "ki": 0, "ab": 0, "why": {}}),
        _line(4, W0 + 10800, 84, gd={"n": 0},
              ds={"st": 1, "re": 0, "ki": 0, "ab": 1, "why": {"t1-in-fire": 1}}),
        _line(5, W0 + 14400, 85),
    ]


class DropSeekMetrics1216Test(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.path = Path(scratch.name) / "n1-x-life-001-arrivals.jsonl"
        self.path.write_text("".join(json.dumps(line) + "\n" for line in _lines()),
                             encoding="utf-8")

    def result(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            deep_metrics.main([str(self.path), "--json"])
        return json.loads(output.getvalue())["groups"]["all"]

    def test_a_restart_s_second_line_is_one_arrival(self):
        lines = list(deep_metrics.lines_of(self.path))
        self.assertEqual([line["t"] for line in lines], [1, 2, 3, 4, 5])
        self.assertEqual(lines[1]["ds"]["st"], 2)   # the later, closed line of the arrival
        self.assertEqual(self.result()["sample"]["floors"], 5)

    def test_good_droppers_killed_per_hour(self):
        metrics = self.result()["metrics"]
        # 1 + 1 + 2 kills over the four 3600 s spans of the lines that carry ``gd``.
        self.assertEqual(round(metrics["good droppers killed per hour"]["value"], 3), 1.0)

    def test_the_drop_seek_rows_and_reasons(self):
        group = self.result()
        metrics = group["metrics"]
        self.assertEqual(round(metrics["drop seek started per floor"]["value"], 3), 1.0)   # 4 / 4 lines with ds
        self.assertEqual(round(metrics["drop seek reached %"]["value"], 1), 50.0)
        self.assertEqual(round(metrics["drop seek killed %"]["value"], 1), 50.0)
        self.assertEqual(round(metrics["drop seek abandoned %"]["value"], 1), 50.0)
        self.assertEqual(group["tables"]["drop seek abandon reason"],
                         {"no-progress": 1, "t1-in-fire": 1})

    def test_the_restarts_and_the_shots_before_the_retreat(self):
        # dropper-walk-loss-0101: only the lines that carry ``rs``/``rx`` are the rates' floors.
        lines = _lines() + [
            _line(6, W0 + 18000, 86, ds={"st": 1, "re": 0, "ki": 0, "ab": 0, "why": {}, "rs": 2, "rx": 0}),
            _line(7, W0 + 21600, 86, ds={"st": 1, "re": 0, "ki": 0, "ab": 1, "why": {"unfit": 1},
                                         "rs": 0, "rx": 3})]
        self.path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
        metrics = self.result()["metrics"]
        self.assertEqual(metrics["drop seek restarts per floor"]["value"], 1.0)
        self.assertEqual(metrics["shots before summoner retreat per floor"]["value"], 1.5)
        self.assertEqual(round(metrics["drop seek unfit %"]["value"], 1), 16.7)   # 1 of 6 started

    def test_the_rule_lint_knows_the_new_rows(self):
        spec = importlib.util.spec_from_file_location(
            "deep_metrics_rule_lint", ROOT / "scripts" / "deep_metrics_rule_lint.py")
        lint = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lint)
        names = lint.metric_names()
        for name in ("good droppers killed per hour", "drop seek started per floor",
                     "drop seek reached %", "drop seek killed %", "drop seek abandoned %",
                     "drop seek unfit %", "drop seek restarts per floor",
                     "shots before summoner retreat per floor"):
            self.assertIn(name, names)


class DropperSpareMetrics1222Test(unittest.TestCase):
    """fit-dropper-spared-1222: ``gd.u`` (erased then shown, out of ``e``) and the line's ``fs``."""

    def test_the_rows(self):
        lines = [_line(1, W0, 81, gd={"n": 4, "k": 1, "e": 1, "u": 1},
                       fs={"s": 2, "m": 3, "h": 5, "e": {"kill": 1, "bound": 1}}),
                 _line(2, W0 + 3600, 82, gd={"n": 2, "k": 1}),
                 _line(3, W0 + 7200, 83)]
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "n1-x-life-001-arrivals.jsonl"
            path.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                deep_metrics.main([str(path), "--json"])
        group = json.loads(output.getvalue())["groups"]["all"]
        metrics = group["metrics"]
        self.assertEqual(round(metrics["good droppers erased %"]["value"], 2), round(100 / 6, 2))
        self.assertEqual(round(metrics["good droppers erased (old reading) %"]["value"], 2),
                         round(200 / 6, 2))
        self.assertEqual(round(metrics["good droppers counted erased then shown %"]["value"], 1), 50.0)
        self.assertEqual(round(metrics["dropper spare scenes per floor"]["value"], 3), round(2 / 3, 3))
        self.assertEqual(metrics["dropper spare moved decisions per floor"]["value"], 1.0)
        self.assertEqual(round(metrics["dropper spare held decisions per floor"]["value"], 3),
                         round(5 / 3, 3))
        self.assertEqual(group["tables"]["dropper spare end"], {"kill": 1, "bound": 1})


class DropSeekRecord1216Test(unittest.TestCase):
    def test_the_line_has_the_counts_even_when_zero(self):
        player = PlayerState(position=Position(5, 5), hp=500, max_hp=500, mp=0, max_mp=0,
                             level=45, speed=120, abilities=frozenset())
        board = Snapshot(player=player, grids={}, visible_monsters=[], detected_monsters=[],
                         turn=1000, floor_key=(1, 85, 0), town_flag=False, inventory=[],
                         equipment=[], equipment_observed=True)
        policy = SimpleNamespace()
        counts = drop_seek.seek_report(policy, board)
        self.assertEqual(counts, {"st": 0, "re": 0, "ki": 0, "ab": 0, "why": {}, "rs": 0, "rx": 0})
        arrivals = arrival_record.Arrivals()
        arrivals.open = {"t": 1000}
        arrivals.note_drop_seek(counts)
        self.assertEqual(arrivals.open["ds"], counts)


if __name__ == "__main__":
    unittest.main()
