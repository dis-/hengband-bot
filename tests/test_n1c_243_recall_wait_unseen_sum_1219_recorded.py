"""n1-c life-243: the recall wait's big unseen hit reads the standing unseen hits summed
(coordinator 2026-12-19, threat_projection ``unseen_pressure_sum``).

Recorded (tests/extract_n1c_243_recall_wait_unseen_sum_1219_fixture.py,
``n1c-243-recall-wait-unseen-sum-1219``): n1-c life-243 (Zombie Magic-Eater, Lv31, max HP 449),
Angband 49F, 2026-12-19 07:14:40-47.  After an ``emergency:teleport`` at HP 195 (2702441) it read
Word of Recall (2702444, ``return:recall``) and cast Detect Evil (2702451, HP 196); an unseen
archer (not evil, never on the board) then shot 2 arrows for 65 (2702458, HP 131) and 3 for 33
(2702462, HP 98), and the bot walked ``unseen-recall:move`` '7' on both; the character died.
Neither hit reached a fifth of the maximum HP (449 / 5 = 89.8), so recall_wait_teleport
``withheld`` held the 13 Teleportation scrolls back (deep_teleport ``no_means`` asks it at every
depth); the two hits together (98) do reach it.

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``) and the staff absorption record are the
  capture's policy-state.json (07:14:38, before the death); the boards carry neither;
* the skill experience is primed as tests/test_n1c_240_absorbed_teleport_1216_recorded.py does;
* ``test_without_the_sum_the_98_board_walks`` reads the big hit one hit at a time again
  (``unseen_pressure_sum`` patched to the largest standing hit, the line before the fix);
* ``test_one_small_hit_keeps_walking`` lowers the 2702458 board's loss to 44 (HP 405 on it, 449
  on the two boards before).
The recorded boards are otherwise replayed unchanged, each decision posting the live key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from unittest import mock

from hengbot import me_staff_sequence, recall_wait_teleport, threat_projection
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import SV_SCROLL_TELEPORT, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-243-recall-wait-unseen-sum-1219" / "boards.json.xz"
RECALL_READ = 2702444     # return:recall, HP 195
DETECT = 2702451          # Detect Evil, HP 196 (no hit)
FIRST_HIT = 2702458       # 2 arrows, 65: HP 131 (live unseen-recall:move '7')
SECOND_HIT = 2702462      # 3 arrows, 33: HP 98 (live unseen-recall:move '7'), the last decision
MAX_HP = 449
ESCAPES = ("emergency:teleport", "emergency:destruction")


class RecallWaitUnseenSum243Test(unittest.TestCase):
    payload = None

    @classmethod
    def setUpClass(cls):
        if cls.payload is None:
            cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
        cls.live = {row["turn"]: row for row in cls.payload["decisions"]}

    def replay(self, until, change=None):
        """The recorded boards up to game turn ``until``, one fresh policy, the live key posted
        after each decision (``change(raw)`` applied to every board first).  (key, reason,
        snapshot, policy) of the last."""
        boards = [copy.deepcopy(raw) for raw in self.payload["boards"] if raw["turn"] <= until]
        policy = HengbotPolicy(monrace_knowledge=dict(self.races), dungeon_knowledge=dict(self.dungeons))
        policy.prime(parse_snapshot(copy.deepcopy(boards[0]), self.races))
        me_staff_sequence.state(policy).absorbed = dict(self.payload["absorbed"])
        answer = None
        for raw in boards:
            if change is not None:
                change(raw)
            skill(policy, raw)
            snapshot = parse_snapshot(copy.deepcopy(raw), self.races)
            policy._me_device_lists = {kind: (snapshot.turn, tuple(rows))
                                       for kind, (_turn, rows) in self.payload["me_device_lists"].items()}
            with contextlib.redirect_stdout(io.StringIO()):
                key = str(policy.choose_key(snapshot))
            answer = (key, policy.last_reason, snapshot, policy)
            live_key = self.live[raw["turn"]]["key"]
            if raw["turn"] < until and live_key:
                policy.confirm_key_posted(live_key)
        return answer

    # the record -----------------------------------------------------------------------------
    def test_the_record(self):
        self.assertEqual(self.live[RECALL_READ]["reason"], "return:recall")
        self.assertEqual([(self.live[turn]["reason"], self.live[turn]["key"]) for turn in (FIRST_HIT, SECOND_HIT)],
                         [("unseen-recall:move", "7")] * 2)
        hp = {raw["turn"]: raw["player"]["hp"] for raw in self.payload["boards"]}
        self.assertEqual((hp[DETECT], hp[FIRST_HIT], hp[SECOND_HIT]), (196, 131, 98))
        board = parse_snapshot(copy.deepcopy(self.payload["boards"][-1]), self.races)
        self.assertEqual((board.dungeon_level, board.player.max_hp, board.player.level), (49, MAX_HP, 31))
        self.assertTrue(board.player.recalling)
        self.assertEqual(sum(item.count for item in board.inventory if item.is_teleport_scroll
                             and item.sval == SV_SCROLL_TELEPORT), 13)
        # Each hit alone is under the fifth of the maximum HP, the two together are not.
        self.assertLess(65 * recall_wait_teleport.BIG_HIT_SHARE, MAX_HP)
        self.assertLess(33 * recall_wait_teleport.BIG_HIT_SHARE, MAX_HP)
        self.assertGreaterEqual(98 * recall_wait_teleport.BIG_HIT_SHARE, MAX_HP)

    # the summed unseen hits -----------------------------------------------------------------
    def test_summed_hits_teleport_on_the_98_board(self):
        """2702462 (HP 98): the standing unseen hits 65 + 33 = 98 reach the fifth of 449, so the
        big hit answers with the self-teleport (recall_wait_teleport ``big_hit_key``: the absorbed
        *Destruction* is not used here by destruction_use ``key``'s own rules, and the absorbed
        Teleportation is cast before the scroll, me_absorbed_substitutes).  Unfixed:
        ``unseen-recall:move`` '7' (the live answer)."""
        key, reason, snapshot, policy = self.replay(SECOND_HIT)
        self.assertTrue(reason.startswith(ESCAPES), (reason, key))
        self.assertNotEqual(key, "7")
        self.assertEqual(sorted(loss for _turn, loss in threat_projection.pressure_hits(policy, snapshot)),
                         [33, 65])
        self.assertEqual(threat_projection.unseen_pressure_sum(policy, snapshot), 98)
        self.assertTrue(recall_wait_teleport.big_unseen_hit(policy, snapshot))
        self.assertEqual(reason, "emergency:teleport:absorbed-power", key)
        self.assertEqual(recall_wait_teleport.report(policy),
                         {"branch": recall_wait_teleport.SUM_BRANCH, "turn": SECOND_HIT})

    def test_without_the_sum_the_98_board_walks(self):
        """The big hit read one hit at a time (the largest standing hit, 65): the 98 board walks
        as live did."""
        with mock.patch.object(threat_projection, "unseen_pressure_sum", threat_projection.unseen_loss):
            key, reason, _snapshot, _policy = self.replay(SECOND_HIT)
        self.assertEqual((reason, key), ("unseen-recall:move", "7"))

    def test_first_hit_alone_stays_under_the_line(self):
        """2702458 (HP 131): only the 65 stands, under the fifth: not a big hit, and the board is
        answered as before the fix (the live walk)."""
        key, reason, snapshot, policy = self.replay(FIRST_HIT)
        self.assertEqual(threat_projection.unseen_pressure_sum(policy, snapshot), 65)
        self.assertFalse(recall_wait_teleport.big_unseen_hit(policy, snapshot))
        self.assertEqual((reason, key), (self.live[FIRST_HIT]["reason"], self.live[FIRST_HIT]["key"]))

    def test_detect_board_unchanged(self):
        """2702451 (HP 196, no hit yet): the live Detect Evil ('mAp'; the fresh replayed policy names
        its rung 'new-floor' where live's said 'undetected-before-utility')."""
        key, reason, _snapshot, _policy = self.replay(DETECT)
        self.assertEqual(key, self.live[DETECT]["key"], reason)
        self.assertTrue(reason.endswith(":detect-evil"), reason)

    # a small hit keeps walking ----------------------------------------------------------------
    def test_one_small_hit_keeps_walking(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the HP of three recorded boards raised
        """2702458 with its loss 44 (HP 405 on the board, 449 before): under the summed line, the
        recall wait walks as live."""
        def small(raw):
            if raw["turn"] in (DETECT, RECALL_READ):
                raw["player"]["hp"] = MAX_HP
            if raw["turn"] == FIRST_HIT:
                raw["player"]["hp"] = MAX_HP - 44
        key, reason, snapshot, policy = self.replay(FIRST_HIT, small)
        self.assertEqual(threat_projection.unseen_pressure_sum(policy, snapshot), 44)
        self.assertFalse(recall_wait_teleport.big_unseen_hit(policy, snapshot))
        self.assertEqual(reason, "unseen-recall:move", key)


if __name__ == "__main__":
    unittest.main()
