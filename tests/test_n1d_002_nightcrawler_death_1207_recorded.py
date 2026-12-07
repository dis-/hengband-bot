"""A left T1 that resists the Teleport Away too often gives way to the leave's scroll (n1-d life-002, 1207).

Recorded (鉄獄 49F; the Zombie Magic-Eater Lv36, max HP 620; build bot-1092e1397;
tests/extract_n1d_002_nightcrawler_death_1207_fixture.py):

- 3528033 (HP 596/620, ナイトクローラー race 744 beside the player, T1, the tiers' leave decided):
  'me-power:unbeatable-in-range:teleport-away' 'mBd9'.  The board after: 「ナイトクローラーには耐性が
  ある！」, its stings drained CON (max HP 593).
- 3528036 (HP 556/593): the same Teleport Away again, resisted again.
- 3528043 (HP 524/593, a second ナイトクローラー 2 off): 'emergency:teleport' 're'.
- 3528047 (the landing, nine エア・ハウンド awake): 'anaguma:walk' '9'.
- 3528051 (HP 525, a sleeping あやしい影 5 off read as the worst race of the depth: 即死):
  'emergency:teleport' 're'; three nether breaths (two from a ナイトクローラー not in view) killed
  the character before its next board.

Why: ナイトクローラー is RES_TELE, not UNIQUE, level 54: the game leaves it where it stands when
54 > randint1(100), 53% of the casts (monster/monster-info.cpp:206-223).  me_powers counted only
the sure resistance (UNIQUE or RES_ALL), so the THREAT power was aimed at it while 13 Teleportation
scrolls could be read and the tiers' leave would have read one.  Now the left target the beam sends
away less often than me_capability.RELIABLE_MIN_SUCCESS gives way to that scroll, as a stunned cast
does (me_powers ``_resisted_scroll_first``).  The absorbed *Destruction* (12 charges) was shown at
78% success, below the owner's 80% line (2026-11-04), so no board had it as a means.

DECLARED CONSTRUCTED: a fresh production policy primed with the floor's arrival board, with the
absorbed-power lists of the capture's town-arrival policy; each decision is completed with the live
key, and the next board carries the live reason as the completed operation's owner.  The no-scroll
case removes the Teleportation scrolls from the two Teleport Away boards; the low-level case reads
race 744 at level 10.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import dataclasses
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import me_powers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-002-nightcrawler-death-1207"
FIRST_AWAY, SECOND_AWAY, TELEPORT, LANDING, LAST = 3528033, 3528036, 3528043, 3528047, 3528051
LIVE_AWAY = ("me-power:unbeatable-in-range:teleport-away", "mBd9")
SCROLL = ("flee:scroll", "re")
EMERGENCY = ("emergency:teleport", "re")
NIGHTCRAWLER = 744
RESISTED = "ナイトクローラーには耐性がある！"
TELEPORT_SCROLL = "テレポートの巻物"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class NightcrawlerDeathRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, *, board=None, monrace=None, last=SECOND_AWAY):
        """{turn: (reason, key)} up to ``last``; ``board`` edits a raw board before it is read,
        ``monrace`` the race knowledge."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        knowledge = dict(self.monrace)
        if monrace is not None:
            monrace(knowledge)
        policy = _policy(Path(directory.name), knowledge)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), knowledge)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(found)) for kind, (_turn, found) in self.lists.items()}
        decided, previous = {}, None
        for count, raw in enumerate(self.boards):
            if raw["turn"] > last:
                break
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            if board is not None:
                board(raw)
            snapshot = policy.with_known_skill_exp(parse_snapshot(raw, knowledge))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            decided[snapshot.turn] = (policy.last_reason, key)
            live_reason, live_key = self.live[snapshot.turn]
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return decided

    def test_the_record(self):
        self.assertEqual(self.live[FIRST_AWAY], LIVE_AWAY)
        self.assertEqual(self.live[SECOND_AWAY], LIVE_AWAY)
        self.assertEqual(self.live[TELEPORT], EMERGENCY)
        self.assertEqual(self.live[LANDING], ("anaguma:walk", "9"))
        self.assertEqual(self.live[LAST], EMERGENCY)
        by_turn = {raw["turn"]: raw for raw in self.boards}
        self.assertEqual(by_turn[LAST]["floor"]["level"], 49)
        self.assertIn(RESISTED, by_turn[SECOND_AWAY]["messages"])
        self.assertIn(RESISTED, by_turn[TELEPORT]["messages"])
        self.assertEqual(by_turn[SECOND_AWAY]["player"]["max_hp"], 593)
        staff = {row["name"]: row for row in self.lists["staff"][1]}
        self.assertEqual((staff["*破壊*"]["current"], staff["*破壊*"]["success"]), (12, 78))

    def test_the_resist_chance_is_the_games(self):
        self.assertAlmostEqual(me_powers.teleport_resist_chance(self.monrace[NIGHTCRAWLER]), 0.53)
        unique = next(race for race in self.monrace.values()
                      if {"RES_TELE", "UNIQUE"} <= race.flags)
        self.assertEqual(me_powers.teleport_resist_chance(unique), 1.0)
        self.assertEqual(me_powers.teleport_resist_chance(self.monrace[338]), 0.0)  # エア・ハウンド
        self.assertEqual(me_powers.teleport_resist_chance(None), 0.0)

    def test_the_left_resister_gives_way_to_the_scroll(self):
        decided = self.replay(last=TELEPORT)
        self.assertEqual(decided[FIRST_AWAY], SCROLL)
        self.assertEqual(decided[SECOND_AWAY], SCROLL)
        self.assertEqual(decided[TELEPORT], EMERGENCY)

    def test_revert_aims_teleport_away(self):
        with mock.patch.object(me_powers, "_resisted_scroll_first", lambda *args, **kwargs: False):
            decided = self.replay()
        self.assertEqual(decided[FIRST_AWAY], LIVE_AWAY)
        self.assertEqual(decided[SECOND_AWAY], LIVE_AWAY)

    def test_without_a_scroll_the_beam_is_still_aimed(self):
        def no_scroll(raw):
            if raw["turn"] in (FIRST_AWAY, SECOND_AWAY):
                raw["inventory"] = [item for item in raw["inventory"]
                                    if TELEPORT_SCROLL not in item.get("name", "")]

        decided = self.replay(board=no_scroll)
        self.assertEqual(decided[FIRST_AWAY], LIVE_AWAY)
        self.assertEqual(decided[SECOND_AWAY], LIVE_AWAY)

    def test_a_target_that_seldom_resists_is_still_sent_away(self):
        def low_level(knowledge):
            knowledge[NIGHTCRAWLER] = dataclasses.replace(knowledge[NIGHTCRAWLER], level=10)

        decided = self.replay(monrace=low_level)
        self.assertEqual(decided[FIRST_AWAY], LIVE_AWAY)


if __name__ == "__main__":
    unittest.main()
