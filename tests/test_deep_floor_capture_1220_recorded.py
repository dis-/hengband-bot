"""The Angband 80F+ floor left by a stuck exit keeps a replayable checkpoint, bounded, and the
arrival line names the way-out facts (coordinator 2026-12-20, deep-recall-capture-1220).

Recorded (tests/extract_n1a_550_deep_floor_1220_fixture.py): n1-a life-550's town-arrival
checkpoint of 2026-12-20 15:18:59 and its 15 journalled rows (the Recall read to Angband 90F), then
the life's recorded boards of that 90F floor (15:19:15-15:19:33) to the stuck:deep-recall read of
decision 33866 (turn 13034610: the player walled in by its own *Destruction*, one known staircase
and 16 frontiers without a route, no Stone to Mud charge), the countdown and the first town board.
The floor's boards are decided open loop through the public ``choose_key`` (as
tests/test_n1a_550_town_end_1220_recorded.py's town rows are, with the CLI's rewrites), with the
deep-floor recorder (deep_floor_checkpoint ``DeepFloorRecorder``) fed as the flight recorder feeds
it.

Pins: (a) no behaviour change: the decided keys and reasons are the same with the recorder as
without it on every board, and the read of decision 33866 is the live log's (the open loop's other
differences from the live log, the floor's first board and four explore steps of today's main, are
the same without the recorder and without this change); (b) the floor is kept with its exit (``exit.json``,
stuck:deep-recall), a checkpoint and one journal row a decision, and the kept floor replays through
tests/replay_town_arrival.py with every journalled key and reason; (c) the kept floors are bounded
(``KEEP_FLOORS``, the newest) and a floor left without a stuck exit is deleted; (d) the read's facts
(deep_teleport ``exit_facts``, arrival_record ``_way_out``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import arrival_record, deep_floor_checkpoint, deep_teleport
from hengbot.model import parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import (ARRIVAL_FILE, BOARD_FILE, JOURNAL_FILE, POLICY_FILE,
                                             visits)
from replay_town_arrival import cli_driver, decisions, restore
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-deep-floor-1220"
READ_TURN = 13034610
FLOOR = (1, 90, 0)


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


def _post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class DeepFloorCaptureRecordedTest(unittest.TestCase):
    @classmethod
    def replay(cls, root, recorder):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: keeps each recorded board by its turn (no board edited)
        """(policy, [(turn, key, reason)], boards, the read's exit facts) of the fixture's visit
        and floor, the floor decided with ``recorder`` fed as the flight recorder feeds it."""
        driver = cli_driver(root)
        policy, _journal, steps = load(FIXTURE, root / "visit", driver=driver)
        decided, boards, facts = [], {}, None
        with contextlib.redirect_stdout(io.StringIO()):
            for _recorded, supply in steps:
                board = supply()
                _post(policy, driver(policy, board, policy.choose_key(board)))
            for line in _xz("boards.jsonl.xz").splitlines():
                board = parse_snapshot(json.loads(line), policy._monrace_knowledge)
                boards[board.turn] = board
                if recorder is not None:
                    recorder.note_inputs([line])
                    recorder.before_decision(policy, board, line, None)
                key = policy.choose_key(board)
                if recorder is not None:
                    recorder.decided(policy, key)
                decided.append((board.turn, key, policy.last_reason))
                _post(policy, key)
                if board.turn == READ_TURN:
                    facts = deep_teleport.exit_facts(policy)
        return policy, decided, boards, facts

    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        root = Path(cls.scratch.name)
        cls.recorder = deep_floor_checkpoint.DeepFloorRecorder(root / deep_floor_checkpoint.DIRECTORY)
        cls.policy, cls.decided, cls.boards, cls.read_policy_facts = cls.replay(
            root / "with", cls.recorder)
        _policy, cls.decided_without, _boards, _facts = cls.replay(root / "without", None)
        cls.recorded = {turn: (key, reason) for turn, key, reason, _sequence
                        in json.loads(_xz("decisions.json.xz"))}

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def test_record(self):
        read = self.recorded[READ_TURN]
        self.assertEqual(read, ("ri", deep_teleport.STUCK_RECALL_REASON))
        board = self.boards[READ_TURN]
        self.assertEqual(tuple(board.floor_key), FLOOR)
        self.assertEqual(board.player.digging_skill is None or board.player.digging_skill > 0, True)

    def test_no_behaviour_change(self):
        self.assertEqual(self.decided, self.decided_without)
        self.assertIn((READ_TURN, "ri", deep_teleport.STUCK_RECALL_REASON), self.decided)

    def test_the_floor_is_kept_with_its_exit_and_replays(self):
        kept = visits(self.recorder.root)
        self.assertEqual(len(kept), 1)
        visit = kept[0]
        for name in (POLICY_FILE, BOARD_FILE, ARRIVAL_FILE, JOURNAL_FILE,
                     deep_floor_checkpoint.EXIT_FILE):
            self.assertTrue((visit / name).is_file(), name)
        exit_record = json.loads((visit / deep_floor_checkpoint.EXIT_FILE).read_text(encoding="utf-8"))
        self.assertEqual(exit_record["exit"], deep_teleport.STUCK_RECALL_REASON)
        arrival = json.loads((visit / ARRIVAL_FILE).read_text(encoding="utf-8"))
        self.assertEqual(tuple(arrival["floor"]), FLOOR)
        with gzip.open(visit / JOURNAL_FILE, "rt", encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
        on_floor = [turn for turn, _key, _reason in self.decided if self.boards[turn].floor_key[0] != 0]
        self.assertEqual(len(rows), len(on_floor))
        with TemporaryDirectory() as raw, contextlib.redirect_stdout(io.StringIO()):
            policy = restore(visit, Path(raw))
            result = replay_window(visit.name, policy, decisions(policy, visit, Path(raw)))
        self.assertIsNone(result.first_divergence)
        self.assertEqual(result.matched_rows, len(rows))

    def test_kept_floors_are_bounded(self):
        with TemporaryDirectory() as raw:
            root = Path(raw)
            recorder = deep_floor_checkpoint.DeepFloorRecorder(root)
            limit = deep_floor_checkpoint.KEEP_FLOORS
            for index in range(limit + 3):
                visit = root / f"20261220-0000{index:02d}.000000000-turn{index}"
                visit.mkdir()
                if index != 1:
                    (visit / deep_floor_checkpoint.EXIT_FILE).write_text("{}", encoding="utf-8")
            recorder._prune()
            left = visits(root)
            self.assertEqual(len(left), limit)
            self.assertTrue(all((visit / deep_floor_checkpoint.EXIT_FILE).is_file() for visit in left))
            self.assertEqual(left[-1].name.endswith(f"turn{limit + 2}"), True)

    def test_the_reads_facts(self):
        facts = self.read_policy_facts
        self.assertEqual((facts["t"], facts["st"], facts["fr"]), (READ_TURN, 1, 16))
        self.assertEqual(facts["why"], {"tour": "no-step", "zone": "no-exit",
                                        "cross": "no-neighbouring-step", "melt": "no-means"})
        record = arrival_record.Arrivals()
        record.open = {"t": min(turn for turn in self.boards if self.boards[turn].floor_key[0] != 0)}
        record.last_flash = READ_TURN
        way_out = arrival_record._way_out(record, self.policy, self.boards[READ_TURN])
        self.assertEqual(way_out["lf"], 0)
        self.assertEqual(way_out["mc"], 0)
        self.assertEqual(way_out["dg"], self.boards[READ_TURN].player.digging_skill)
        self.assertEqual(way_out["sk"]["why"]["cross"], "no-neighbouring-step")


if __name__ == "__main__":
    unittest.main()
