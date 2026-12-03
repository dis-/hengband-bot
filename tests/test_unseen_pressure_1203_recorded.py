"""An unseen attacker's hit of a fifth of the maximum HP is answered by *Destruction* or the
self-teleport, on its board and the following ones, never by a wait or a small heal (supervisor
2026-12-03, threat_projection ``unseen_pressure``, recall_wait_teleport ``big_hit_key``).

n1-c life-228 (zombie Magic-Eater Lv50, max HP 990, speed +25, build bot-7f5381c42) died on
Angband 94F (2026-12-03 15:45:58) while the Recall read at 42600953 (``breeder-comeback:recall``)
counted down.  遍在する意識『岩倉玲音』 (INVISIBLE, SELF_DARK_2, never on the board) cast a darkness
storm (990 -> 770, blind), a starburst 3 player turns later (782 -> 573, blind), a Hand of Doom
(resisted), healed and hasted, then stopped time and killed the character from HP 589.  It carried
45 absorbed *Destruction*s, 87 absorbed Teleportations and 40 Teleportation scrolls; it cast Cure
Light Wounds on both hit boards (the blindness) and waited in place ('5') on the 8 boards
between, because the unseen loss counted only on the board it was taken on and 220 / 209 stayed
under the 2026-11-21 big hit's third of the maximum HP (330).

Recorded: tests/fixtures/n1c-228-death-94f-1203 (tests/extract_n1c_228_death_94f_1203_fixture.py).

DECLARED CONSTRUCTED: the floor visit is replayed from a fresh production policy primed with its
first board, each decision completed with the live key (the boards are live's).  The property
test builds its hit boards from recorded ones: the HP lowered by the loss and the darkness storm's
lines added (blind or not), and the next recorded board with the HP of the hit board.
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

from hengbot import recall_wait_teleport, threat_projection
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-death-94f-1203"
FIRST_HIT = 42601005      # darkness storm, 990 -> 770, blind
DEATH = 42601031          # the last decision (HP 589)
RECALL_WAIT = (42600976, 42600978)   # two quiet boards of the Recall's countdown, HP 990
WALK = (42600932, 42600935)          # two quiet boards of the leave's walk before the Recall
ESCAPES = ("emergency:destruction", "emergency:teleport")
WAITS = ("5", "s", "R\r", "R&\r")
STORM = ("何かが暗黒の嵐の呪文を念じた。",)
BLINDED = ("目が見えなくなってしまった！",)
BLIND_STATUS = {"id": 2, "key": "blindness", "label": "盲目"}


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def is_escape(reason, key) -> bool:
    return reason.startswith(ESCAPES) and key not in WAITS


class UnseenPressure1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)

    def start(self):
        policy = _policy(self.directory, self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        return policy

    def decide(self, policy, raw, count, previous):
        raw = copy.deepcopy(raw)
        if previous is not None:
            raw["_completed_operation_sequence"] = count
            raw["_completed_operation_owner"] = previous
        board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return policy.last_reason, key

    def replay(self, last, *, on_board=None):
        """Decide the visit's boards up to ``last`` (inclusive) with the live keys posted;
        ``on_board(turn, reason, key)`` sees each of our decisions.  The policy after ``last``."""
        policy, previous = self.start(), None
        for count, raw in enumerate(self.boards):
            if raw["turn"] > last:
                break
            reason, key = self.decide(policy, raw, count, previous)
            if on_board is not None:
                on_board(raw["turn"], reason, key)
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        return policy, previous

    def test_the_record(self):
        """Live: a small heal on the hit boards, the wait in place between them."""
        hits = [turn for turn in self.live if FIRST_HIT <= turn <= DEATH]
        self.assertEqual(len(hits), 10)
        self.assertEqual({self.live[turn][0] for turn in hits},
                         {"item:cure-light:absorbed-power", "return:wait-recall"})

    def test_every_board_after_the_hit_escapes(self):
        """From the darkness storm's board to the death, each board (the live keys posted before
        it) is answered by *Destruction* or the self-teleport: the hit boards (blind: the absorbed
        Teleportation or *Destruction*, no Cure Light Wounds) and the quiet ones between."""
        chosen = {}
        self.replay(DEATH, on_board=lambda turn, reason, key: chosen.__setitem__(turn, (reason, key)))
        after = {turn: chosen[turn] for turn in chosen if turn >= FIRST_HIT}
        self.assertEqual(len(after), 10)
        for turn, (reason, key) in after.items():
            with self.subTest(turn=turn):
                self.assertTrue(is_escape(reason, key), (turn, reason, key))
        # The first answer is the owner's 2026-11-21 order: *Destruction* before the teleport.
        self.assertTrue(after[FIRST_HIT][0].startswith(
            "emergency:destruction" + recall_wait_teleport.BIG_HIT_SUFFIX))

    def test_unseen_hits_of_a_fifth_escape_in_any_wait(self):
        """Property (CONSTRUCTED from recorded boards): on a quiet board of the Recall's countdown
        and of the walk before it, an unseen spell hit of 20-45 percent of the maximum HP, blind
        or not, is answered by an escape on its board and on the next quiet board (the HP still
        down, no message), with *Destruction* and the teleport carried."""
        for quiet, after in (RECALL_WAIT, WALK):
            prefix_turn = max(board["turn"] for board in self.boards if board["turn"] < quiet)
            base, previous = self.replay(prefix_turn)
            index = next(i for i, board in enumerate(self.boards) if board["turn"] == quiet)
            hit_raw, next_raw = self.boards[index], self.boards[index + 1]
            self.assertEqual(next_raw["turn"], after)
            for share in (0.20, 0.25, 0.30, 0.45):
                for blind in (False, True):
                    with self.subTest(board=quiet, share=share, blind=blind):
                        policy = copy.deepcopy(base)
                        hp = hit_raw["player"]["max_hp"] - int(hit_raw["player"]["max_hp"] * share)
                        hit = self.hit_board(hit_raw, hp, blind, messages=STORM + (BLINDED if blind else ()))
                        reason, key = self.decide(policy, hit, index, previous)
                        self.assertTrue(is_escape(reason, key), (share, blind, reason, key))
                        self.assertGreater(threat_projection.unseen_pressure(
                            policy, parse_snapshot(copy.deepcopy(hit), self.monrace)), 0)
                        if key:
                            policy.confirm_key_posted(key)
                        quiet_next = self.hit_board(next_raw, hp, blind, messages=())
                        reason, key = self.decide(policy, quiet_next, index + 1, reason if key else None)
                        self.assertTrue(is_escape(reason, key), ("next", share, blind, reason, key))

    @staticmethod
    def hit_board(raw, hp, blind, *, messages):
        raw = copy.deepcopy(raw)
        raw["player"]["hp"] = hp
        raw["messages"] = list(messages)
        if blind:
            raw["player"]["status"]["blind"] = True
            raw["player"]["status_bar"] = [BLIND_STATUS, *raw["player"].get("status_bar", [])]
        return raw


if __name__ == "__main__":
    unittest.main()
