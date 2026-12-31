"""Two ways a good dropper the bot would fight was lost (supervisor dropper-walk-loss-0101).

Owner 2026-12-14 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、…報酬の良い
モンスターを可能な限り倒し…」; 2026-11-13 (no loop walking toward and away); 2026-11-06 (a visible
awake summoner keeps the escape).

Recorded (tests/fixtures/dropper-walk-loss-0101, the provenance files there): n1-c life-259
(Magic-Eater, permanent speed +3), 2026-12-31 and 2027-01-01, each board through ``choose_key``:

* RETREAT, Angband 78F, turns 6277809-6277885: ブラックマーケットの上級エージェント (index 118, race
  1394) awake in view, alone but for a sleeping ogre, a hunt target (drop_hunt ``covers``).  Live
  ``summoner:retreat`` on 6277813, 6277871 and 6277876; on 6277885 (HP 597 after its rocket) it is
  no target any more, and the retreat stays.
* COMPANY, Angband 79F, turn 5714150: 老ソーサラー (index 64, race 1026) alone is a hunt target, with
  the drake beside it the fight does not hold: the retreat stays as recorded.
* WALK, Angband 79F, turns 6366313-6367117: 老ソーサラー (index 115, race 1026) awake and shown.
  Live and here the walk starts on 6367098, one board fails on 6367102 (company in line of its
  cell), and it passes again on 6367106 at 13 cells and 6367111 at 12.  Live it was not walked to
  again, and the bot's own *Destruction* on 6367111 erased it.

DECLARED CONSTRUCTED:
* the absorbed-power lists are the same life's later checkpoint's, their turns set to the board's
  (as tests/test_hunted_own_cast_0101_recorded.py), without the Rod of Detection: live its wait on
  WALK's floor was over before these boards, and the replay cannot know it;
* the boards between those listed are left out, so the replay has not seen them;
* the no-shot, not-nearer and flicker tests patch what each says.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import lzma
import shutil
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import drop_hunt, drop_seek, hunted_fetch
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, FIXTURES, _policy

HERE = FIXTURES / "dropper-walk-loss-0101"
RETREAT = HERE / "n1-c-259-78f-retreat.snapshots.jsonl.gz"
COMPANY = HERE / "n1-c-259-79f-company.snapshots.jsonl.gz"
WALK = HERE / "n1-c-259-79f-walk.snapshots.jsonl.gz"
AGENT = (118, 1394)
SORCERER = (115, 1026)
LEAVE = "summoner:retreat"
STEPS = {key: step for step, key in DIRECTION_KEYS.items()}


class DropperWalkLoss0101RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.lists = json.loads(lzma.decompress(
            (HERE / "n1-c-259-me-device-lists.json.xz").read_bytes()).decode("utf-8"))

    def replay(self, source):
        """Yields (turn, a function deciding that board) in order; each must be decided."""
        with gzip.open(source, "rt", encoding="utf-8") as stream:
            raws = [json.loads(line) for line in stream if line.strip()]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.policy = policy = _policy(Path(directory.name), self.monrace)
        shutil.copyfile(HERE / "n1-c-259.character-calibration.json",
                        policy._character_calibration_path)
        start = parse_snapshot(copy.deepcopy(raws[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {
            kind: (start.turn, tuple(row for row in rows if row["name"] != "全感知"))
            for kind, (_turn, rows) in self.lists.items()}
        previous = None
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor completion fields (sequence and owner) the live executor adds to each board
        for number, raw in enumerate(raws):
            if previous is not None:
                raw["_completed_operation_sequence"] = number
                raw["_completed_operation_owner"] = previous
            yield raw["turn"], raw
            previous = policy.last_reason

    def board(self, raw):
        return self.policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))

    def decide(self, raw):
        board = self.board(raw)
        with contextlib.redirect_stdout(io.StringIO()):
            key = self.policy.choose_key(board)
        if key:
            self.policy.confirm_key_posted(key)
        return board, key, self.policy.last_reason

    def answers(self, source):
        found = {}
        for turn, raw in self.replay(source):
            board, key, reason = self.decide(raw)
            found[turn] = (key, reason)
        return board, found

    def report(self, board):
        return drop_seek.seek_report(self.policy, board)

    # -- the summoner retreat -------------------------------------------------------------------

    def test_a_dropper_it_would_fight_is_shot_not_left(self):
        board, found = self.answers(RETREAT)
        for turn in (6277813, 6277871, 6277876):              # live: summoner:retreat
            with self.subTest(turn=turn):
                key, reason = found[turn]
                self.assertTrue(reason.startswith("ranged:"), reason)
                self.assertNotIn("@18,100", key)              # not at the sleeping ogre
        self.assertEqual(found[6277885][1], LEAVE)            # HP 597: no target any more
        self.assertEqual(self.report(board)["rx"], 3)

    def test_with_no_shot_the_retreat_still_answers(self):
        for turn, raw in self.replay(RETREAT):
            if turn == 6277871:
                with mock.patch.object(self.policy, "_ranged_attack_key", return_value=None):
                    board, key, reason = self.decide(raw)
                break
            self.decide(raw)
        self.assertEqual((key, reason), ("4", LEAVE))         # the recorded key
        self.assertTrue(drop_hunt.covers(self.policy, board, board.visible_monsters[:1]))

    def test_its_company_keeps_the_retreat(self):
        board, found = self.answers(COMPANY)
        summoner = next(monster for monster in board.visible_monsters if monster.can_summon)
        self.assertTrue(drop_hunt.covers(self.policy, board, [summoner]))
        self.assertFalse(drop_seek.fit(self.policy, board, summoner))
        self.assertEqual(found[5714150], ("8", LEAVE))        # as recorded
        self.assertEqual(self.report(board)["rx"], 0)

    # -- the walk ---------------------------------------------------------------------------------

    def walk_to(self, turn):
        for now, raw in self.replay(WALK):
            if now == turn:
                return raw
            self.decide(raw)
        raise AssertionError(turn)

    def memory(self):
        return getattr(self.policy, drop_seek.MEMORY)

    def test_the_walk_starts_again_when_the_dropper_passes_nearer(self):
        raw = self.walk_to(6367102)
        self.assertEqual(self.memory()["walking"], SORCERER)
        board, _key, reason = self.decide(raw)
        self.assertNotEqual(reason, drop_seek.REASON)          # this board fails, as live
        self.assertEqual(self.report(board)["why"], {"unfit": 1})
        raw = self.walk_to(6367106)
        board, _key, reason = self.decide(raw)
        self.assertEqual(reason, drop_seek.REASON)             # live: no walk again
        self.assertEqual(self.memory()["walking"], SORCERER)
        counts = self.report(board)
        self.assertEqual((counts["st"], counts["rs"], counts["ab"], counts["why"]), (1, 1, 0, {}))

    def test_the_own_destruction_waits_for_the_walk_again(self):
        raw = self.walk_to(6367111)
        _board, _key, reason = self.decide(raw)
        self.assertEqual(reason, drop_seek.REASON)             # live: emergency:destruction

    def test_not_nearer_it_does_not_start_again(self):
        raw = self.walk_to(6367106)
        # DECLARED CONSTRUCTED: the walk had already come within three steps.
        self.memory()["paused"][SORCERER] = 3
        board, _key, reason = self.decide(raw)
        self.assertNotEqual(reason, drop_seek.REASON)
        self.assertEqual(self.report(board)["why"], {"unfit": 1})
        self.assertEqual(self.report(board)["rs"], 0)

    def test_a_flicker_does_not_walk_toward_and_away(self):
        # DECLARED CONSTRUCTED: the test's answer alternates pass / fail, and after each failing
        # board another owner's step takes the player back to the cell the walk started from.
        raw = self.walk_to(6367098)
        policy = self.policy
        board = policy._with_grid_memory(self.board(raw))
        policy._build_grid_index(board)
        drop_seek.seek_observe(policy, board)
        start = board.player.position
        walked = 0
        with mock.patch.object(hunted_fetch, "step_refusal", return_value=None):
            for _round in range(10):
                with mock.patch.object(drop_seek, "_fit",
                                       side_effect=lambda _p, _s, _m, monster: monster.index == SORCERER[0]):
                    key = drop_seek.seek_key(policy, board, [])
                if key is None:
                    continue
                walked += 1
                step = STEPS[key]
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the player one step along the walk on the next board, the fight read as unfit
                moved = replace(board, player=replace(board.player, position=Position(
                    start.y + step[0], start.x + step[1])))
                with mock.patch.object(drop_seek, "_fit", return_value=False):
                    self.assertIsNone(drop_seek.seek_key(policy, moved, []))
        self.assertEqual(walked, 1)
        self.assertEqual(self.memory()["restarted"], 0)


if __name__ == "__main__":
    unittest.main()
