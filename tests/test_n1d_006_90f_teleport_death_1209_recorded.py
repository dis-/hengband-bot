"""The emergency ladder's idle wait gives way to the haste upkeep's dose (n1-d life-006, 1209).

Recorded (鉄獄 90F; the Magic-Eater Lv41, max HP 732, permanent speed +2, absorbed Speed 43 and
*Destruction* 10 charges at the town's reading, both 96%; tests/extract_n1d_006_90f_teleport_death_1209_fixture.py):

- 3482959: the awake 『タラスク』 (speed +20) sensed by telepathy 19 cells away, no line of fire; the
  haste ran out on this board (「動きの素早さがなくなったようだ。」).  deep_t1_verdict LEAVE with no
  route: 'deep-teleport:recall' 'rg'.
- 3482967 / 3482975 (Recall counting down): the tiers' 即死 holds (next-action p95 1088 / 1588 of
  the Tarrasque at 16 / 14), but it has no line of fire, so the 50F+ teleport is refused (owner
  2026-11-14, deep_teleport ``fire_p95`` 0); it is outside *Destruction*'s sure radius 13 with no
  known way toward it, and Recall already counts down (deep_teleport ``no_means``).  The emergency
  ladder had no rung left: 'emergency:wait' '5' twice, unhasted.
- 3482985: the Tarrasque at 11, in the sure radius and with a line of fire: the sum in fire 2088
  reaches the HP, the 即死 board where the Teleportation scroll is read before *Destruction*
  (owner 2026-11-13 「今のまま即死はテレポート」, 2026-11-14 the first teleport keeps that order):
  'emergency:teleport' 'rf'.  The character landed among the wyrms at speed +2 and died.

Why: the haste upkeep (haste_sustain, owner 2026-11-27: with an awake hostile in view or sensed the
ordinary actions -- a fight, a walk, a rest -- give way to the dose; escapes, heals and cures keep
their boards) read the ladder's wait as a survival reason.  The wait is none of those, so it takes
the dose now (haste_sustain ``IDLE_WAITS``); the escapes keep their boards.

DECLARED CONSTRUCTED: a fresh production policy primed with the visit's first board, with the
absorbed-power lists of the capture's town-arrival policy (3479803); each decision is completed with
the live key, and the next board carries the live reason as the completed operation's owner.  The
replayed boards are the live ones, so the board after a replayed dose is still unhasted.  The
powered *Destruction* (destruction_use ``_powered_ready``) is read as not ready: since 2026-12-12 it
erases the Tarrasque at 16 and 14 (owner 「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠く
にいる危険なモンスターを消す」, ``test_the_powered_cast_answers_the_wait``), and in a replay whose cast
never shows its flash every board after one is the failed use's fallback; the dose is pinned for a
character whose Powerful Activation cannot be cast.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
import unittest
from unittest import mock

from hengbot import deep_teleport, destruction_use, haste_sustain, line_of_fire, threat_tiers
from hengbot.model import game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-006-90f-teleport-death-1209"
ARRIVAL, RECALL, WAIT1, WAIT2, TELEPORT = 3482461, 3482959, 3482967, 3482975, 3482985
TARRASQUE = 838
LIVE_WAIT = ("emergency:wait", "5")
LIVE_TELEPORT = ("emergency:teleport", "rf")
DOSE = ("haste-sustain:dose:absorbed-power", "mAw")
HASTE_ENDED = "動きの素早さがなくなったようだ。"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1d006TeleportDeathRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.replayed, cls.facts = cls.replay()

    @classmethod
    def replay(cls, probe=(), ready_from=None):
        """({turn: (reason, key)}, {turn: the probe's reading before the decision}).  The powered
        *Destruction* (destruction_use ``_powered_ready``) is not ready before ``ready_from`` (on
        no board without it): the module docstring."""
        from tempfile import TemporaryDirectory

        directory = TemporaryDirectory()
        ready = destruction_use._powered_ready
        unready = mock.patch.object(destruction_use, "_powered_ready", lambda policy, snapshot: (
            ready_from is not None and snapshot.turn >= ready_from and ready(policy, snapshot)))
        unready.start()
        try:
            policy = _policy(Path(directory.name), cls.monrace)
            start = parse_snapshot(copy.deepcopy(cls.boards[0]), cls.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(found))
                                       for kind, (_turn, found) in cls.lists.items()}
            decided, facts, previous = {}, {}, None
            for count, raw in enumerate(cls.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, cls.monrace))
                if board.turn in probe:
                    facts[board.turn] = _reading(policy, board)
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                decided[board.turn] = (policy.last_reason, key)
                live_reason, live_key = cls.live[board.turn]
                policy.confirm_key_posted(live_key)
                previous = live_reason
            return decided, facts
        finally:
            unready.stop()
            directory.cleanup()

    def test_the_record(self):
        turns = sorted(self.live)
        self.assertEqual((turns[0], turns[-1]), (ARRIVAL, TELEPORT))
        self.assertEqual(self.live[RECALL], ("deep-teleport:recall", "rg"))
        self.assertEqual(self.live[WAIT1], LIVE_WAIT)
        self.assertEqual(self.live[WAIT2], LIVE_WAIT)
        self.assertEqual(self.live[TELEPORT], LIVE_TELEPORT)
        boards = {board["turn"]: board for board in self.boards}
        self.assertIn(HASTE_ENDED, boards[RECALL]["messages"])
        self.assertEqual(boards[TELEPORT]["floor"]["level"], 90)
        self.assertEqual(boards[TELEPORT]["player"]["hp"], 732)
        self.assertEqual(boards[TELEPORT]["visible_monsters"], [])

    def test_the_owner_rules_held_on_the_last_boards(self):
        """The waits: no line of fire (no teleport), out of the sure radius (no *Destruction*), no
        way toward it.  The teleport: the in-fire sum reaches the HP (11-14) and the scroll goes
        first on that board (11-13)."""
        _decided, facts = self.replay(probe=(WAIT1, WAIT2, TELEPORT))
        for turn, distance in ((WAIT1, 16), (WAIT2, 14)):
            fact = facts[turn]
            self.assertEqual(fact["tarrasque"], (distance, False, False), turn)
            self.assertTrue(fact["instant_death"], turn)
            self.assertEqual(fact["fire_p95"], 0, turn)
            self.assertFalse(fact["allows"], turn)
            self.assertFalse(fact["usable"], turn)
            self.assertIsNone(fact["walk"], turn)
            self.assertTrue(fact["no_means"], turn)
        fact = facts[TELEPORT]
        self.assertEqual(fact["tarrasque"], (11, True, True))
        self.assertGreaterEqual(fact["fire_p95"], 732)
        self.assertTrue(fact["allows"])
        self.assertTrue(fact["usable"])

    def test_the_idle_wait_takes_the_dose(self):
        for turn, live in self.live.items():
            if turn in (WAIT1, WAIT2):
                continue
            self.assertEqual(self.replayed[turn], live, turn)
        self.assertEqual(self.replayed[WAIT1], DOSE)
        # The replayed boards are the live ones: the next board is still unhasted.
        self.assertEqual(self.replayed[WAIT2], DOSE)
        self.assertEqual(self.replayed[TELEPORT], LIVE_TELEPORT)

    def test_the_powered_cast_answers_the_wait(self):
        """With the powered *Destruction* ready from the first wait board on: the Tarrasque at 16,
        beyond the sure radius 13, within the powered 18, nothing spared within 22."""
        decided, facts = self.replay(probe=(WAIT1,), ready_from=WAIT1)
        self.assertEqual(facts[WAIT1]["tarrasque"], (16, False, False))
        self.assertTrue(facts[WAIT1]["usable"])
        self.assertFalse(facts[WAIT1]["no_means"])
        self.assertEqual(decided[RECALL], self.live[RECALL])
        self.assertEqual(decided[WAIT1], ("emergency:destruction:deep-teleport:powered", "UA3"))

    def test_revert_waits(self):
        with mock.patch.object(haste_sustain, "IDLE_WAITS", frozenset()):
            decided, _facts = self.replay()
        self.assertEqual(decided[WAIT1], LIVE_WAIT)
        self.assertEqual(decided[WAIT2], LIVE_WAIT)

    def test_escapes_keep_their_boards(self):
        for reason in ("emergency:teleport", "emergency:recall", "emergency:destruction:absorbed-power",
                       "emergency:heal", "deep-teleport:recall"):
            self.assertFalse(haste_sustain.takes_place_of(reason), reason)
        # The wait is read by the key composed (maint-1210 wait table): the idle key only.
        self.assertTrue(haste_sustain.takes_place_of("emergency:wait", "5"))


def _reading(policy, board) -> dict:
    tarrasque = next(monster for monster in threat_tiers.engagement(policy, board)
                     if monster.race_id == TARRASQUE)
    targets = deep_teleport.concerned(policy, board)
    return {
        "tarrasque": (game_distance(tarrasque.position, board.player.position),
                      line_of_fire.danger(policy, board, tarrasque),
                      destruction_use.in_sure_radius(board, tarrasque)),
        "instant_death": threat_tiers.instant_death(
            policy, board, threat_tiers.engagement(policy, board)).holds,
        "fire_p95": deep_teleport.fire_p95(policy, board),
        "allows": deep_teleport.allows(policy, board),
        "usable": destruction_use.usable(policy, board, leaving=targets),
        "walk": deep_teleport._walk_step(policy, board, targets),
        "no_means": deep_teleport.no_means(policy, board),
    }


if __name__ == "__main__":
    unittest.main()
