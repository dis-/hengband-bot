"""Blind with no reliable *Destruction* and no teleport usable blind, under an unseen attacker's big
hits, the absorbed *Destruction* is cast at whatever success it has (n1-d life-021, 1225).

Recorded (鉄獄 29F, a Zombie Magic-Eater Lv26, max HP 402, no blindness or darkness resistance;
tests/extract_n1d_021_blind_last_resort_1225_fixture.py): from 1781617 an unseen darkness breath
blinded it again after every cure that took effect.  15 Teleportation scrolls could not be read
blind; the absorbed *Destruction* had 5 charges at 45%, below the 80% line.  It cured the blindness
on all six blind boards (HP 396, 303, 211, 340, 275, 165) and died.  HP 211 is the Healing board
(the heavy loss, its one Healing carried).

DECLARED CONSTRUCTED: a fresh production policy primed with the visit's first board and the
capture's absorbed-power lists; each decision is completed with the live key, and the next board
carries the live reason as the completed operation's owner.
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

from hengbot import destruction_use, me_absorbed_substitutes, recall_wait_teleport
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-021-blind-last-resort-1225"
FIRST_BLIND, HEALING = 1781617, 1781644
LAST_RESORT = (1781630, 1781657, 1781667, 1781678)
REASON = "emergency:destruction:recall-wait-unseen:last-resort:absorbed-power"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1d021BlindLastResortRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-powers.json.xz"))["_me_device_lists"]
        cls.cast = me_absorbed_substitutes.POWERS[destruction_use.POWER].key

    def replay(self):
        """{turn: (reason, key)} and {turn: whether *Destruction* counts as a means anywhere}."""
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            lists = {kind: [dict(row) for row in found] for kind, (_turn, found) in self.lists.items()}
            shown = next(row for row in lists["staff"] if row["name"] == "*破壊*")
            self.assertEqual((shown["success"], shown["current"]), (45, 5))
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, rows in lists.items()}
            decided, means, previous = {}, {}, None
            for count, (raw, (_sequence, turn, reason, live_key)) in enumerate(zip(self.boards, self.live)):
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[turn] = (policy.last_reason, key)
                means[turn] = (destruction_use.holds_means(policy, board),
                               destruction_use.means_in_hand(policy, board),
                               destruction_use.usable(policy, board),
                               destruction_use.success(policy, board) is not None)
                if turn > FIRST_BLIND:
                    self.assertTrue(recall_wait_teleport.big_unseen_hit(policy, board))
                policy.confirm_key_posted(live_key)
                previous = reason
            return decided, means

    def test_the_last_resort_answers_every_board_but_the_healing_one(self):
        decided, means = self.replay()
        live = {turn: (reason, key) for _sequence, turn, reason, key in self.live}
        self.assertEqual(len(live), 10)
        for turn, answer in decided.items():
            with self.subTest(turn=turn):
                # The sighted boards, the first blind one (6 HP lost) and the Healing's: as live.
                self.assertEqual(answer, (REASON, self.cast) if turn in LAST_RESORT else live[turn])
                # Below 80% it is no means for any other reader.
                self.assertEqual(means[turn], (False,) * 4)
        self.assertEqual(live[HEALING], ("emergency:cure-status-healing", "qc"))


if __name__ == "__main__":
    unittest.main()
