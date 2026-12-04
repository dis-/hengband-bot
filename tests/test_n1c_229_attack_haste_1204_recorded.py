"""An attack on a floor of the 70-90F row met by sustained haste is hasted first (n1-c life-229, 1204).

Recorded (Angband 88F, the zombie Magic-Eater Lv40, max HP 776, permanent speed +3;
tests/extract_n1c_229_attack_haste_1204_fixture.py): the town's Recall landed it on 88F at turn
3812871; after a *Destruction*, its cure and a Teleportation it shot the absorbed Powerful
Activation 'UB08' (``ranged:magic-eater-powerful``) at a sleeping ストーム・ジャイアント at 3812893.
Every known hostile was asleep, so the upkeep (haste_sustain ``after_ladder``, asked with an awake
hostile only) did not haste it, though the row ``speed+10`` was met by 42 absorbed Speed charges
(96%).  The next board was the fight with 『フェミン』, whose slowing breath left it at speed -7, and
it died there (the Autodump).

Coordinator 2026-12-04: an attack wakes the floor, so the upkeep is asked on an attack decision too
(haste_sustain ``_fight_starts``: the registry's ``strikes``).

- 3812893: the absorbed Speed 'mAw', not 'UB08'.  Reverted (awake hostiles only): 'UB08'.
- The landing's *Destruction*, cure and Teleportations keep their recorded keys.

Machine check of the class (``AttackOnSleepersTest``): on the recorded sleeping board, every attack
reason recorded in tests/fixtures is hasted first, and no reason the upkeep does not take the place
of is.

DECLARED CONSTRUCTED: the replay is a fresh production policy primed with the landing board, with
the absorbed-power lists of the capture's town-arrival policy (3812136); each decision is completed
with the live key.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import glob
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import haste_sustain, reasons, speed_dose
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DIRECTORY = FIXTURES / "n1c-229-attack-haste-1204"
DOSE_REASON = haste_sustain.REASON + ":absorbed-power"
SPEED_CAST = "mAw"
SLEEPER_SHOT = 3812893
POWERFUL_SHOT = ("ranged:magic-eater-powerful", "UB08")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class _Floor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, last=None):
        """(policy, board, [(turn, recorded reason, recorded key, reason, key)])."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        out, previous, board = [], None, None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            live_reason, live_key = self.live[board.turn]
            out.append((board.turn, live_reason, live_key, policy.last_reason, key))
            if last is not None and board.turn >= last:
                break
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return policy, board, out


class SleeperShotIsHastedTest(_Floor):
    def test_the_shot_at_the_sleeping_giant_is_the_dose(self):
        _policy_, board, rows = self.replay(SLEEPER_SHOT)
        turn, live_reason, live_key, reason, key = rows[-1]
        self.assertEqual((turn, (live_reason, live_key)), (SLEEPER_SHOT, POWERFUL_SHOT))
        self.assertFalse(haste_sustain._awake_hostile(board))
        self.assertEqual((reason, key), (DOSE_REASON, SPEED_CAST))

    def test_revert_shoots_unhasted(self):
        with mock.patch.object(haste_sustain, "_fight_starts", lambda reason: False):
            rows = self.replay(SLEEPER_SHOT)[2]
        self.assertEqual(rows[-1][3:], POWERFUL_SHOT)

    def test_the_landing_escapes_keep_their_boards(self):
        rows = self.replay()[2]
        self.assertEqual(len(rows), 5)
        for turn, live_reason, live_key, reason, key in rows:
            if turn != SLEEPER_SHOT:
                self.assertEqual((reason, key), (live_reason, live_key), turn)


class AttackOnSleepersTest(_Floor):
    """On the recorded board (every known hostile asleep), an attack is hasted first."""

    def recorded_reasons(self):
        recorded = set()
        for path in glob.glob(str(FIXTURES / "*" / "live-decisions.json.xz")):
            for row in json.loads(lzma.decompress(Path(path).read_bytes())):
                if isinstance(row, list) and len(row) >= 2 and isinstance(row[1], str):
                    recorded.add(row[1])
        return sorted(recorded)

    def dosed(self, policy, board, reason):
        policy.last_reason = reason
        setattr(policy, haste_sustain.MEMORY, None)
        setattr(policy, speed_dose.MEMORY, None)
        return haste_sustain.after_ladder(policy, board, "x") != "x"

    def test_every_recorded_attack_is_hasted_and_nothing_else_is(self):
        policy, board, _rows = self.replay(SLEEPER_SHOT)
        self.assertFalse(haste_sustain._awake_hostile(board))
        attacks = [reason for reason in self.recorded_reasons()
                   if reasons.strikes(reason) and haste_sustain.takes_place_of(reason)]
        self.assertIn(POWERFUL_SHOT[0], attacks)
        self.assertEqual([reason for reason in attacks if not self.dosed(policy, board, reason)], [])
        others = [reason for reason in self.recorded_reasons()
                  if not reasons.strikes(reason) and self.dosed(policy, board, reason)]
        self.assertEqual(others, [])


if __name__ == "__main__":
    unittest.main()
