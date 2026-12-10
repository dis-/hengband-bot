"""The late-game records (2026-12-10) change no key: two recorded deep landings replayed with the
life's records off and on give the same (reason, key) on every board.  Record only.

Recorded: tests/fixtures/n1d-006-90f-teleport-death-1209 (n1-d life-006, Angband 90F, the
Magic-Eater Lv41, 102 boards; tests/test_n1d_006_90f_teleport_death_1209_recorded.py) and
tests/fixtures/n1c-230-landing-death-1204 (n1-c life-230, Angband 89F, Lv39, the landing to the
death; tests/test_n1c_230_landing_death_1204_recorded.py).  Each is replayed as its own test
does (a fresh production policy primed with the landing board, the capture's absorbed-power
lists, each decision completed with the live key).  The recording run adds what cli adds after
each decision: the decision facts in their observer scope (``_capture_decision_facts``) and the
life's records (``_record_life``), and the death after the last board (``_record_life_end``).

The arrival line of the floor (arrival_record): opened on the landing board (``how`` unknown: the
replay starts on the floor), its first three decisions the live ones, closed by the death.

DECLARED CONSTRUCTED: the replay posts the live keys, as the two tests it copies.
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

from hengbot import arrival_record, cli, life_records
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
CASES = {"n1d-006-90f-teleport-death-1209": 90, "n1c-230-landing-death-1204": 89}


def _xz(directory, name):
    return lzma.decompress((directory / name).read_bytes()).decode("utf-8")


def replay(directory: Path, monrace, *, record: bool, scratch: Path):
    """[(turn, reason, key)] of the boards; with ``record`` the life's records go to ``scratch``."""
    boards = [json.loads(line) for line in _xz(directory, "boards.jsonl.xz").splitlines()
              if line.strip()]
    live = {turn: (reason, key)
            for turn, reason, key in json.loads(_xz(directory, "live-decisions.json.xz"))}
    lists = json.loads(_xz(directory, "me-device-lists.json.xz"))
    with TemporaryDirectory() as home:
        policy = _policy(Path(home), monrace)
        start = parse_snapshot(copy.deepcopy(boards[0]), monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(found))
                                   for kind, (_turn, found) in lists.items()}
        if record:
            policy._life_summary_path = scratch / life_records.SUMMARY_FILE
            life_records.restore(policy)
        rows, previous, board = [], None, None
        for count, raw in enumerate(boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            reason = policy.last_reason
            if record:
                facts = cli._capture_decision_facts(board, policy)
                cli._record_life(policy, board, key, reason, facts)
            rows.append((board.turn, reason, key))
            live_reason, live_key = live[board.turn]
            policy.confirm_key_posted(live_key)
            previous = live_reason
        if record:
            cli._record_life_end(policy, board, "death")
    return rows, live


class LateGameRecordsReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.scratch = {}
        cls.runs = {}
        for name in CASES:
            scratch = TemporaryDirectory()
            cls.scratch[name] = scratch
            directory = FIXTURES / name
            plain, live = replay(directory, cls.monrace, record=False, scratch=Path(scratch.name))
            recorded, _live = replay(directory, cls.monrace, record=True,
                                     scratch=Path(scratch.name))
            cls.runs[name] = (plain, recorded, live)

    @classmethod
    def tearDownClass(cls):
        for scratch in cls.scratch.values():
            scratch.cleanup()

    def test_the_keys_are_the_same_with_the_records(self):
        for name, (plain, recorded, _live) in self.runs.items():
            with self.subTest(name):
                self.assertGreater(len(plain), 20)
                self.assertEqual(plain, recorded)

    def test_the_arrival_line_of_the_floor(self):
        for name, depth in CASES.items():
            with self.subTest(name):
                plain, _recorded, live = self.runs[name]
                path = Path(self.scratch[name].name) / arrival_record.FILE
                lines = [json.loads(line) for line in
                         path.read_text(encoding="utf-8").splitlines()]
                self.assertEqual(len(lines), 1)
                line = lines[0]
                self.assertEqual((line["dg"], line["d"], line["how"], line["end"]),
                                 (1, depth, "unknown", arrival_record.DEATH))
                self.assertEqual(line["t"], plain[0][0])
                self.assertEqual(line["lt"], plain[-1][0])
                self.assertEqual(line["gt"], plain[-1][0] - plain[0][0])
                self.assertEqual(line["dec"], len(plain))
                self.assertEqual([row[:2] for row in line["fd"]],
                                 [[reason[:arrival_record.REASON_CHARS], key]
                                  for _turn, reason, key in plain[:3]])
                self.assertEqual(line["lr"], plain[-1][1][:arrival_record.REASON_CHARS])
                self.assertTrue(0 < line["mh"] <= 1.0)
                summary = json.loads((Path(self.scratch[name].name)
                                      / life_records.SUMMARY_FILE).read_text(encoding="utf-8"))
                self.assertEqual(summary["arrivals"]["count"], 1)
                self.assertIsNone(summary["arrivals"]["open"])
                self.assertEqual(summary["record_errors"], {})
                self.assertLess(len(json.dumps(line, ensure_ascii=False)), 1200)


if __name__ == "__main__":
    unittest.main()
