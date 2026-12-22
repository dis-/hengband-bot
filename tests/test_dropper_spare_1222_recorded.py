"""A non-urgent *Destruction* does not erase a good dropper the bot would fight (fit-dropper-spared-1222).

Owner 2026-12-14 「…報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」;
2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」.

Recorded (tests/fixtures/dropper-spare-1222/, each ``*.snapshots.jsonl.gz`` with its provenance file):
the player-turn boards before the bot's own *Destruction* flash of n1-d life-017 and n1-e life-023
(Angband 90F, 2026-12-22, permanent speed below +25), each replayed through the public
``choose_key`` from its first board; the asked board is the last one before the flash.

* n1-d 4195101 (``held``): グレート・クリスタル・ドレイク (race 1201, DROP_GOOD) asleep, detected 11
  off, no monster in view; live the powered *Destruction* of the sensed T1 rule
  (threat_tiers ``sensed_t1_destruction_key``) erased it.  Now drop_seek's walk to it.
* n1-e 5500161 (``moved``): サンタクロース (race 733) awake, detected 16 off, no monster in view;
  live the powered use erased it.  Now a step to a cell whose circle spares it.
* n1-e 5988751 (``held``): ガルム (race 717) asleep 7 off, no monster in view; live the absorbed use.
* n1-d 4515196 (urgent, unchanged): ソウル・ケルンの総督『ダーネヴィア』 (race 1208) 8 off, an acting
  T1 threatens now (hunted_fetch ``refusal`` t1-threatens): the powered use as recorded.

Revert-proof (run): with dropper_spare ``key`` returning None (the fix taken out of
destruction_use ``loot_then_use``), the three spared boards answer the recorded use
(``test_*_revert``).

Each life's own calibration and absorbed-power lists: tests/fixtures/dropper-spare-1222/
lists-and-calibration.provenance.txt.

DECLARED CONSTRUCTED: the absorbed-power lists (``_me_device_lists``) are the same lives' later
checkpoints' (``*-me-device-lists.json.xz``, their turns set to the first board's), as
tests/test_drop_hunt_1128_recorded.py does; the bound test sets dropper_spare's decisions to
``HOLD_DECISIONS_MAX``; the standing-still test repeats the asked board with its turn advanced.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import lzma
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import drop_seek, dropper_spare
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "dropper-spare-1222"
DESTRUCTION_REASON = "emergency:destruction"
STEP_KEYS = frozenset("12346789")


def _boards(name):
    with gzip.open(FIXTURE / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


class DropperSpare1222RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def replay(self, life, flash):
        """(policy, the asked raw board): every board before it decided in order."""
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor's completion fields of each board, as the live executor writes them
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        # The life's own calibration (its checkpoint's, character-calibration.json).
        shutil.copyfile(FIXTURE / f"{life}.character-calibration.json", policy._character_calibration_path)
        raws = [raw for raw in _boards(f"{life}-{flash}.snapshots.jsonl.gz") if raw["turn"] < flash]
        start = parse_snapshot(copy.deepcopy(raws[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        lists = json.loads(lzma.decompress(
            (FIXTURE / f"{life}-me-device-lists.json.xz").read_bytes()).decode("utf-8"))
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in lists.items()}
        previous = None
        for index, raw in enumerate(raws[:-1]):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = index
                raw["_completed_operation_owner"] = previous
            _board, key, reason = self.decide(policy, raw)
            previous = reason if key else None
            if key:
                policy.confirm_key_posted(key)
        asked = copy.deepcopy(raws[-1])
        if previous is not None:
            asked["_completed_operation_sequence"] = len(raws)
            asked["_completed_operation_owner"] = previous
        return policy, asked

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return board, key, policy.last_reason

    def spared_board(self, life, flash, race):
        policy, raw = self.replay(life, flash)
        board, key, reason = self.decide(policy, raw)
        self.assertFalse(any(monster.hostile for monster in board.visible_monsters))
        known = [monster for monster in drop_seek.known(policy, board).values() if monster.race_id == race]
        self.assertEqual(len(known), 1)
        self.assertTrue(drop_seek.fit(policy, board, known[0]))
        return policy, board, key, reason

    def recorded_use(self, life, flash):
        policy, raw = self.replay(life, flash)
        with mock.patch.object(dropper_spare, "key", return_value=None):
            _board, key, reason = self.decide(policy, raw)
        return key, reason

    # -- the walk to the dropper holds the use (c) ---------------------------------------------
    def test_crystal_drake_detected_asleep_is_walked_to_not_erased(self):
        policy, board, key, reason = self.spared_board("n1-d-017", 4195104, 1201)
        self.assertEqual(reason, drop_seek.REASON)
        self.assertIn(key, STEP_KEYS)
        self.assertEqual(drop_seek.walking(policy, board)[1], 1201)
        self.assertEqual(dropper_spare.report(policy, board), {"s": 1, "h": 1})

    def test_crystal_drake_revert(self):
        key, reason = self.recorded_use("n1-d-017", 4195104)
        self.assertTrue(reason.startswith(DESTRUCTION_REASON), reason)

    def test_garm_asleep_is_walked_to_not_erased(self):
        policy, board, key, reason = self.spared_board("n1-e-023", 5988755, 717)
        self.assertEqual(reason, drop_seek.REASON)
        self.assertIn(key, STEP_KEYS)

    def test_garm_revert(self):
        key, reason = self.recorded_use("n1-e-023", 5988755)
        self.assertTrue(reason.startswith(DESTRUCTION_REASON), reason)

    # -- a step to a cell whose circle spares the dropper (a) ----------------------------------
    def test_santa_claus_is_stepped_away_from_not_erased(self):
        policy, board, key, reason = self.spared_board("n1-e-023", 5500164, 733)
        self.assertEqual(reason, "dropper-spare:move")
        self.assertIn(key, STEP_KEYS)
        self.assertEqual(dropper_spare.report(policy, board), {"s": 1, "m": 1})

    def test_santa_claus_revert(self):
        key, reason = self.recorded_use("n1-e-023", 5500164)
        self.assertTrue(reason.startswith(DESTRUCTION_REASON), reason)

    # -- the bound and the urgent board ---------------------------------------------------------
    def test_the_spent_bound_casts_as_recorded(self):
        policy, raw = self.replay("n1-d-017", 4195104)
        board = parse_snapshot(copy.deepcopy(raw), self.monrace)
        # DECLARED CONSTRUCTED (module docstring): the floor visit's bound spent.
        memory = dropper_spare._visit(policy, board)
        memory["decisions"] = dropper_spare.HOLD_DECISIONS_MAX
        memory["scene"] = {}
        _board, key, reason = self.decide(policy, raw)
        self.assertTrue(reason.startswith(DESTRUCTION_REASON), reason)
        self.assertEqual(dropper_spare.report(policy, board)["e"], {"bound": 1})

    def test_a_hold_standing_still_ends_within_the_bound(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the asked board repeated with its turn advanced
        # DECLARED CONSTRUCTED (module docstring): the asked board repeated with its turn advanced,
        # the bot standing where it is (the game refused every step): the hold must end, never
        # stand still for good (MAINTAINABILITY 11).
        for life, flash, end in (("n1-d-017", 4195104, "no-walk"), ("n1-e-023", 5500164, "bound")):
            with self.subTest(life=life):
                policy, raw = self.replay(life, flash)
                reasons = []
                for index in range(2 * dropper_spare.HOLD_DECISIONS_MAX):
                    board_raw = copy.deepcopy(raw)
                    board_raw["turn"] = raw["turn"] + 10 * index
                    board, key, reason = self.decide(policy, board_raw)
                    reasons.append(reason)
                    if reason.startswith(DESTRUCTION_REASON):
                        break
                    if key:
                        policy.confirm_key_posted(key)
                self.assertTrue(reasons[-1].startswith(DESTRUCTION_REASON), reasons[-5:])
                self.assertLessEqual(len(reasons), dropper_spare.HOLD_DECISIONS_MAX + 1)
                ends = dropper_spare.report(policy, board)["e"]
                # n1-d: drop_seek gives the unmoving walk up (8 decisions), n1-e: the bound (40 steps).
                self.assertEqual(ends, {end: 1})

    def test_the_threatening_t1_board_is_not_held(self):
        policy, raw = self.replay("n1-d-017", 4515200)
        board, key, reason = self.decide(policy, raw)
        known = [monster for monster in drop_seek.known(policy, board).values() if monster.race_id == 1208]
        self.assertEqual(len(known), 1)
        self.assertTrue(drop_seek.fit(policy, board, known[0]))
        from hengbot import hunted_fetch
        self.assertEqual(hunted_fetch.refusal(policy, board), "t1-threatens")
        self.assertTrue(reason.startswith(DESTRUCTION_REASON), reason)
        self.assertIsNone(dropper_spare.report(policy, board))


if __name__ == "__main__":
    unittest.main()
