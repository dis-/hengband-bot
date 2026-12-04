"""The sensed-T1 leave reads Word of Recall when its relocation landed inside the radius again (n1-b life-428, 1205).

Recorded (迷宮 10F, 66x22; the Klackon Magic-Eater Lv13, max HP 174;
tests/extract_n1b_428_cornered_melee_1205_fixture.py): チーターマン『アリエス』 (vision 20, T1 from
contact) stood in the middle of the floor.  The sensed leave (threat_tiers.sensed_t1_leave_key) read
a Teleportation scroll at 1129515 and, on its landing inside the radius again, another at 1129522;
over the visit it read 14 Teleportation and 2 Phase Door scrolls, each landing inside the radius,
and Word of Recall, ordered behind the scrolls, was read only by the emergency ladder at 1130051 with
the unique beside the player.  It died at 1130183 (13 player turns later; the countdown is 15-34),
cornered in a corridor between the unique and a サンダー・コボルド with no escape left.

Supervisor 2026-12-05: the relocation's landing that asks the leave again did not leave (owner
2026-11-08 「その敵の感知範囲内なら早急に離脱する」), so Recall is read before another relocation
(threat_tiers.relocation_stayed); the first relocation keeps its place in the order.

- 1129522 (the landing of 1129515's teleport): 'sensed-t1:recall', not the scroll.  Reverted: 'rj'.
- 1129515 and 1129859 (no relocation before): the Teleportation scroll, as recorded.
- 1129864 (the second episode's landing): Recall.

Machine check of the class (``RelocationRegistryTest``): the landing check reads the reason
registry's RELOCATING rows of the sensed leave (reasons.py) less the two that leave the floor, so a
relocation added to the leave and registered is read on its landing too; the four the leave reads
today are those rows; and on the recorded landing board every relocation owner, and no other owner
(every other counted escape, none, the recorded 'explore'), turns the answer to Recall.

DECLARED CONSTRUCTED: each window is a fresh production policy primed with its first board, with
the absorbed-power lists of the capture's town-arrival policy (1127814); each decision is completed
with the live key, and the next board carries the live reason as the completed operation's owner.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
from dataclasses import replace
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import reasons, threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1b-428-cornered-melee-1205"
FIRST_WINDOW = (1128991, 1129522)
SECOND_WINDOW = (1129849, 1129874)
FIRST_TELEPORT, FIRST_LANDING = 1129515, 1129522
SECOND_TELEPORT, SECOND_LANDING = 1129859, 1129864
TELEPORT = ("sensed-t1:teleport", "rj")
RECALL_REASON = "sensed-t1:recall"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class _Floor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, window, last):
        """(policy, board, [(turn, recorded reason, recorded key, reason, key)]) up to ``last``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        boards = [raw for raw in self.boards if window[0] <= raw["turn"] <= window[1]]
        start = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        out, previous, board = [], None, None
        for count, raw in enumerate(boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            live_reason, live_key = self.live[board.turn]
            out.append((board.turn, live_reason, live_key, policy.last_reason, key))
            if board.turn >= last:
                break
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return policy, board, out

    def recall_key(self, board):
        recall = next(item for item in board.inventory if item.is_recall_scroll)
        return "r" + recall.slot


class LandingReadsRecallTest(_Floor):
    def test_the_first_landing_reads_recall(self):
        _policy_, board, rows = self.replay(FIRST_WINDOW, FIRST_LANDING)
        turn, live_reason, live_key, reason, key = rows[-1]
        self.assertEqual((turn, (live_reason, live_key)), (FIRST_LANDING, TELEPORT))
        self.assertEqual(board.completed_operation_owner, TELEPORT[0])
        self.assertFalse(board.player.recalling)
        self.assertEqual((reason, key), (RECALL_REASON, self.recall_key(board)))

    def test_revert_reads_the_scroll_again(self):
        with mock.patch.object(threat_tiers, "relocation_stayed", lambda snapshot: False):
            rows = self.replay(FIRST_WINDOW, FIRST_LANDING)[2]
        self.assertEqual(rows[-1][3:], TELEPORT)

    def test_the_first_relocation_keeps_its_place(self):
        rows = self.replay(FIRST_WINDOW, FIRST_TELEPORT)[2]
        self.assertEqual(rows[-1][0], FIRST_TELEPORT)
        self.assertEqual(rows[-1][1:3], TELEPORT)
        self.assertEqual(rows[-1][3:], TELEPORT)

    def test_the_second_episode(self):
        _policy_, board, rows = self.replay(SECOND_WINDOW, SECOND_LANDING)
        by_turn = {row[0]: row for row in rows}
        self.assertEqual(by_turn[SECOND_TELEPORT][3:], TELEPORT)
        self.assertEqual(by_turn[SECOND_LANDING][1:3], TELEPORT)
        self.assertEqual(by_turn[SECOND_LANDING][3:], (RECALL_REASON, self.recall_key(board)))


class RelocationRegistryTest(_Floor):
    """The class: an on-floor relocation of the sensed leave read again on its own landing."""

    def test_every_relocation_the_leave_reads_is_a_registered_relocation(self):
        # The four relocations sensed_t1_leave_key reads (the scroll's two, the blind teleport's
        # absorbed and staff casts, threat_escape.blind_teleport_key) are the registry's
        # RELOCATING rows the landing check reads; the floor's two leaves are not among them.
        read = {threat_tiers.SENSED_LEAVE_PREFIX + "teleport", threat_tiers.SENSED_LEAVE_PREFIX + "phase",
                threat_tiers.SENSED_LEAVE_PREFIX + "teleport" + ":absorbed-power",
                threat_tiers.SENSED_LEAVE_PREFIX + "teleport" + "-staff"}
        self.assertEqual(threat_tiers.SENSED_RELOCATIONS, read)
        self.assertFalse(threat_tiers.SENSED_RELOCATIONS & threat_tiers.SENSED_LEAVES_FLOOR)
        self.assertTrue(all(reasons.lookup(reason).kind == reasons.RELOCATING
                            for reason in threat_tiers.SENSED_LEAVES_FLOOR))

    def test_only_a_relocation_landing_turns_the_answer(self):
        policy, board, _rows = self.replay(FIRST_WINDOW, FIRST_LANDING)
        recall = self.recall_key(board)
        # Every other counted escape (another rule's relocation, the floor's leaves), no
        # operation, and the recorded ordinary owner before the first teleport.
        others = sorted((reasons.reasons_of(reasons.RELOCATING) | reasons.reasons_of(reasons.EMERGENCY))
                        - threat_tiers.SENSED_RELOCATIONS) + [None, "explore"]
        for owner in sorted(threat_tiers.SENSED_RELOCATIONS) + others:
            landed = replace(board, completed_operation_owner=owner)
            with contextlib.redirect_stdout(io.StringIO()):
                key = threat_tiers.sensed_t1_leave_key(policy, landed)
            if owner in threat_tiers.SENSED_RELOCATIONS:
                self.assertEqual((policy.last_reason, key), (RECALL_REASON, recall), owner)
            else:
                self.assertEqual((policy.last_reason, key), TELEPORT, owner)


if __name__ == "__main__":
    unittest.main()
