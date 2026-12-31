"""A *Destruction* that waits for no blow does not erase a known Ring of Speed (hunted-item-own-cast-0101).

Owner 2026-12-14 「…アイテムの回収率を高めなければならない。」; 2026-12-15 「80F以降の判断の更新は効果を
測定できるようにして」; 2026-11-09 「*破壊*>テレポートアウェイ>戦闘」 (the urgent uses stay).

Recorded, each board answered through the public ``choose_key``:

* HELD, tests/fixtures/hunted-own-cast-0101/n1-d-033-4602784.snapshots.jsonl.gz (its provenance
  file): n1-d life-033, Angband 90F, turn 4602781: an amulet at (41,120), 18 off on a cell not on
  the map, no T1 acting, no monster in view.  Live the powered *Destruction* of the sensed T1 rule
  (threat_tiers ``sensed_t1_destruction_key``) erased it (the flash board 4602784).  With the amulet
  read as a Ring of Speed (declared below): now the fetch.
* CROWD, tests/fixtures/hunted-erased-e023-20261222.snapshots.jsonl.gz (its provenance file): n1-e
  life-023, Angband 88F, turn 5521465: a Ring of Speed at (25,26), 14 off, every T1 known asleep,
  and awake beholders by the way to it: the use as recorded (hunted_fetch ``_crowd_refuses``).
* URGENT, tests/fixtures/hunted-own-cast-0101/n1-d-033-4528932.snapshots.jsonl.gz (its provenance
  file): n1-d life-033, Angband 89F, turn 4528929: a Ring of Speed at (21,55), 12 off, and an awake
  T1 18 off that threatens now: the use as recorded (urgent, unchanged).

``test_the_recorded_use_without_the_hold`` keeps main's answer on HELD shown, with hunted_fetch
``before_cast`` answering None.

DECLARED CONSTRUCTED: HELD's amulet is written as a Ring of Speed (kind, name, sval) in the board's
``found_items`` lists (of the two real rings below the gate whose boards remain, one is CROWD and
one URGENT); the absorbed-power lists are the same lives' checkpoints', their turns set to the
board's (as tests/test_dropper_spare_1222_recorded.py); the walk test moves the player over the
recorded board by the keys answered, each unmapped cell stepped on added to the map as the floor the
player started on, the ring's cell with its one object, the monsters left where they were; the
standing test repeats the board with its turn advanced; the no-route test patches hunted_fetch
``safe_route`` to find none; the metrics test writes its arrival lines.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import importlib.util
import io
import json
import lzma
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import destruction_loot, hunt_items, hunted_fetch
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, FIXTURES, _policy

HELD = (FIXTURES / "hunted-own-cast-0101" / "n1-d-033-4602784.snapshots.jsonl.gz",
        FIXTURES / "hunted-own-cast-0101" / "n1-d-033")
RING = Position(41, 120)
CROWD = (FIXTURES / "hunted-erased-e023-20261222.snapshots.jsonl.gz",
         FIXTURES / "dropper-spare-1222" / "n1-e-023")
URGENT = (FIXTURES / "hunted-own-cast-0101" / "n1-d-033-4528932.snapshots.jsonl.gz",
          FIXTURES / "hunted-own-cast-0101" / "n1-d-033")
USE = "emergency:destruction"
STEPS = {key: step for step, key in DIRECTION_KEYS.items()}
ROOT = Path(__file__).resolve().parents[1]


class HuntedOwnCast0101RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def asked(self, source):
        """(policy primed on it, the raw board before the flash)."""
        boards, life = source
        with gzip.open(boards, "rt", encoding="utf-8") as stream:
            raw = json.loads(next(stream))
        if source is HELD:
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the erased amulet read as a Ring of Speed (module docstring)
            for name, value in (("found_items", [1, 45]), ("found_item_names", ["スピードの指輪 {未鑑定}"]),
                                ("found_item_ids", [{"sval": 31}])):
                rows = raw["grid_map"][name]
                raw["grid_map"][name] = [[RING.y, RING.x, *value] if (row[0], row[1]) == (RING.y, RING.x) else row
                                         for row in rows]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        shutil.copyfile(life.with_name(life.name + ".character-calibration.json"),
                        policy._character_calibration_path)
        start = parse_snapshot(copy.deepcopy(raw), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        lists = json.loads(lzma.decompress(
            life.with_name(life.name + "-me-device-lists.json.xz").read_bytes()).decode("utf-8"))
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in lists.items()}
        return policy, raw

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return board, key, policy.last_reason

    def test_the_ring_is_fetched_before_the_use(self):
        policy, raw = self.asked(HELD)
        board, key, reason = self.decide(policy, raw)
        self.assertEqual(hunt_items.hunted_piles(policy, board), {RING})
        self.assertEqual(reason, hunted_fetch.CAST_REASON)
        self.assertIn(key, STEPS)
        report = hunted_fetch.report(policy, board)
        self.assertEqual({name: report[name] for name in ("cs", "cf", "ce", "ch", "cm")},
                         {"cs": 1, "cf": 0, "ce": 0, "ch": 1, "cm": 0})

    def test_the_recorded_use_without_the_hold(self):
        policy, raw = self.asked(HELD)
        with mock.patch.object(hunted_fetch, "before_cast", return_value=None):
            _board, _key, reason = self.decide(policy, raw)
        self.assertEqual(reason, USE + ":absorbed-power")

    def test_an_awake_crowd_by_the_way_is_destroyed_as_recorded(self):
        policy, raw = self.asked(CROWD)
        board, _key, reason = self.decide(policy, raw)
        self.assertEqual(hunt_items.hunted_piles(policy, board), {Position(25, 26)})
        self.assertIsNone(hunted_fetch.refusal(policy, board))
        self.assertEqual(reason, USE + ":powered")
        self.assertEqual(hunted_fetch.report(policy, board)["why"], "crowd")
        self.assertNotIn("cs", hunted_fetch.report(policy, board))

    def test_a_t1_that_threatens_now_is_destroyed_as_recorded(self):
        policy, raw = self.asked(URGENT)
        board, _key, reason = self.decide(policy, raw)
        self.assertEqual(hunt_items.hunted_piles(policy, board), {Position(21, 55)})
        self.assertEqual(hunted_fetch.refusal(policy, board), "t1-threatens")
        self.assertEqual(reason, USE + ":powered")
        self.assertNotIn("cs", hunted_fetch.report(policy, board))

    def test_the_walk_reaches_the_ring_without_a_use_that_covers_it(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the player walked over the recorded board (module docstring)
        policy, raw = self.asked(HELD)
        runs = raw["grid_map"]["runs"]
        cell = (raw["player"]["y"], raw["player"]["x"])

        def covers(run, at):
            return run[0] == at[0] and run[1] <= at[1] < run[1] + run[2]

        floor = next(run[3:] for run in runs if covers(run, cell))
        walked, reasons = [cell], []
        for _ in range(destruction_loot.HUNT_DECISIONS_MAX):
            board, key, reason = self.decide(policy, raw)
            reasons.append(reason)
            if key not in STEPS or board.player.position == RING:
                break
            policy.confirm_key_posted(key)
            step = STEPS[key]
            cell = (cell[0] + step[0], cell[1] + step[1])
            walked.append(cell)
            raw = copy.deepcopy(raw)
            if not any(covers(run, cell) for run in raw["grid_map"]["runs"]):
                raw["grid_map"]["runs"].append([*cell, 1, *floor])
            if cell == (RING.y, RING.x):
                raw["grid_map"]["cells"].append({"y": RING.y, "x": RING.x, "o": 1, "t": [45]})
            raw["player"]["y"], raw["player"]["x"] = cell
            raw["turn"] += 3
        self.assertEqual(cell, (RING.y, RING.x), (walked, reasons))
        self.assertEqual(len(set(walked)), len(walked), walked)
        self.assertTrue(all(reason == hunted_fetch.CAST_REASON for reason in reasons[:-1]), reasons)
        self.assertEqual((key, reasons[-1]), ("g", "pickup"))

    def test_a_hold_standing_still_ends_within_the_bound(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the asked board repeated with its turn advanced
        policy, raw = self.asked(HELD)
        reasons = []
        for index in range(2 * destruction_loot.HUNT_DECISIONS_MAX):
            board_raw = copy.deepcopy(raw)
            board_raw["turn"] = raw["turn"] + 3 * index
            board, key, reason = self.decide(policy, board_raw)
            reasons.append(reason)
            if reason.startswith(USE):
                break
            if key:
                policy.confirm_key_posted(key)
        self.assertTrue(reasons[-1].startswith(USE), reasons[-5:])
        self.assertLessEqual(len(reasons), destruction_loot.HUNT_DECISIONS_MAX + 1)
        self.assertIn("cw", hunted_fetch.report(policy, board))

    def test_no_route_steps_off_or_casts(self):
        policy, raw = self.asked(HELD)
        with (mock.patch.object(hunted_fetch, "safe_route", return_value=([], frozenset())),
              mock.patch.object(hunted_fetch, "_map_key", return_value=None)):
            _board, _key, reason = self.decide(policy, raw)
        self.assertIn(reason, (hunted_fetch.CAST_MOVE_REASON, USE + ":absorbed-power"))


class HuntedOwnCastMetrics0101Test(unittest.TestCase):
    def test_the_rows(self):
        def line(turn, **hunted):
            return {"t": turn, "w": 1798800000 + 60 * turn, "dg": 1, "d": 85, "lv": 48, "hp": 900,
                    "mhp": 900, "sp": 10, "cs": 20, "b": "bot-new", "lt": turn + 10, "dec": 10, "k": 0,
                    "pk": 0, "esc": {}, "ws": 60, "end": "stairs_down", "lr": "descend",
                    "lo": {"s": 0, "e": 0, "p": 0, "c": 0},
                    "hf": {"kn": 1, "fe": 0, "ab": 1, "why": "", "er": 0, "ep": 0, "eb": 0, "vn": 0,
                           **hunted}}
        lines = [line(1, fe=1, ab=0, cs=1, cf=1, ce=0, ch=9, cm=0),
                 line(2, er=1, ep=1, cs=1, cf=0, ce=1, ch=2, cm=1, cw="t1-nearer"),
                 line(3, er=1)]
        spec = importlib.util.spec_from_file_location("deep_metrics", ROOT / "scripts" / "deep_metrics.py")
        deep_metrics = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deep_metrics)
        with TemporaryDirectory() as scratch:
            path = Path(scratch) / "n1-x-life-001-arrivals.jsonl"
            path.write_text("".join(json.dumps(row) + "\n" for row in lines), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                deep_metrics.main([str(path), "--json"])
        group = json.loads(output.getvalue())["groups"]["all"]
        metrics = group["metrics"]
        self.assertEqual(metrics["hunted cast held"]["value"], 2)
        self.assertEqual(metrics["hunted cast held then fetched %"]["value"], 50.0)
        self.assertEqual(metrics["hunted cast held then erased %"]["value"], 50.0)
        self.assertEqual(metrics["hunted cast held decisions each"]["value"], 6.0)
        self.assertEqual(group["tables"]["hunted cast held end"], {"t1-nearer": 1})


if __name__ == "__main__":
    unittest.main()
