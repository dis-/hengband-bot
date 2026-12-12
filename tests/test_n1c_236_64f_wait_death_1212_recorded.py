"""With no other means, a breath at a grid beside the player offers the 50F+ teleport (n1-c life-236, 1212).

Recorded (鉄獄 64F, the Zombie Magic-Eater Lv37, max HP 556, speed +0, absorbed *Destruction* 14
charges at 93% at the town's reading; tests/extract_n1c_236_64f_wait_death_1212_fixture.py):

- 5015382: 『八岐大蛇』 (race 872, speed +13) awake, known by telepathy alone at 18: 'deep-teleport:recall'
  'rh' (Word of Recall read).
- 5015392 (Recall counting down, HP 555): the Orochi at 16 in the dark, no line to the player's
  corridor cell (line_of_fire ``danger`` False) but its balls and breaths reach a grid beside the
  player from where it stands (policy ``_offset_spell_reach`` (0, False), mspell-lite.cpp:208-230
  adjacent_grid_check).  The tiers' 即死 held (next action's p95 1294), but the 50F+ teleport's sum
  of the monsters in fire (deep_teleport ``fire_p95``) read 0, so no teleport was offered
  (``no_means``: Recall already counting, the Orochi outside *Destruction*'s sure radius 13, no
  known way toward it): 'emergency:wait' '5'.  The Orochi breathed fire and disenchantment
  (「『八岐大蛇』が火炎のブレスを吐いた。」「…劣化のブレスを吐いた。」, the autodump) and the character
  died from 555 to -489.

Why: the owner's 2026-11-14 rule reads the teleport's 即死 from the monsters with a line of fire;
off that board *Destruction* or the walk toward it answers, else Recall.  With none of them the
ladder waited in place under a breath the damage estimate counts (the cast at a grid beside the
player, owner 2026-11-15 maintainability review Q5 「被害の見積りと同じにする」).  There, and only
there, the sum with those casters counted (deep_teleport ``offset_fire_p95``) reaching the HP now
offers the teleport (``lethal_without_means``), so the Teleportation scroll is read.  The boards
where *Destruction* or Recall answers keep the 2026-11-14 order (tests/test_deep_teleport_1114_recorded).

DECLARED CONSTRUCTED: a fresh production policy primed with the window's first board (5014705, the
start of the death capture's own state tail; the visit landed at 5008181), with the absorbed-power
lists of the capture's town-arrival policy (5007476); each decision is completed with the live key,
and the next board carries the live reason as the completed operation's owner.  The replay
diverges from the live decisions before the pinned boards (the floor's memory before the window
is missing: e.g. 5015373 reads Recall where the live approached); 5015382 and 5015392 replay as
live without the fix.  The powered *Destruction* (destruction_use ``_powered_ready``) is read as not
ready on every board: since 2026-12-12 it erases the Orochi on 5015373 and 5015392 (owner
「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険なモンスターを消す」,
tests/test_powered_destruction_reach_1212_recorded), so the teleport is pinned for a character whose
Powerful Activation cannot be cast (below level 10, or HP at the low-HP walk line after its cost).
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

from hengbot import deep_teleport, destruction_use, line_of_fire, threat_tiers
from hengbot.model import SV_SCROLL_TELEPORT, TVAL_SCROLL, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-236-64f-wait-death-1212"
FIRST, RECALL, WAIT = 5014705, 5015382, 5015392
OROCHI = 872
LIVE_RECALL = ("deep-teleport:recall", "rh")
LIVE_WAIT = ("emergency:wait", "5")
TELEPORT = ("emergency:teleport", "rg")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class N1c236WaitDeathRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.replayed, cls.facts = cls.replay(probe=(WAIT,))

    @classmethod
    def replay(cls, probe=()):
        """({turn: (reason, key)}, {turn: the probe's reading before the decision})."""
        from tempfile import TemporaryDirectory

        directory = TemporaryDirectory()
        unready = mock.patch.object(destruction_use, "_powered_ready", lambda *_args: False)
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
        self.assertEqual((turns[0], turns[-1]), (FIRST, WAIT))
        self.assertEqual(self.live[RECALL], LIVE_RECALL)
        self.assertEqual(self.live[WAIT], LIVE_WAIT)
        board = next(board for board in self.boards if board["turn"] == WAIT)
        self.assertEqual(board["floor"]["level"], 64)
        self.assertEqual((board["player"]["hp"], board["player"]["max_hp"]), (555, 556))
        self.assertTrue(board["player"]["recalling"])
        self.assertEqual(board["visible_monsters"], [])
        orochi = next(monster for monster in board["detected_monsters"] if monster["race_id"] == OROCHI)
        self.assertEqual((orochi["y"], orochi["x"], orochi["asleep"]), (1, 79, False))
        # The key the fix reads: slot g is the Teleportation scroll.
        scroll = board["inventory"][ord("g") - ord("a")]
        self.assertEqual((scroll["tval"], scroll["sval"]), (TVAL_SCROLL, SV_SCROLL_TELEPORT))

    def test_the_death_board_reading(self):
        """No line to the player's cell, a breath at a grid beside it from where it stands, out
        of *Destruction*'s sure radius, Recall counting: the 即死 holds, the strict in-fire sum is
        0 and the sum with the beside-grid breath reaches the HP."""
        fact = self.facts[WAIT]
        self.assertEqual(fact["orochi"], (16, False, (0, False), False))
        self.assertTrue(fact["instant_death"])
        self.assertEqual(fact["fire_p95"], 0)
        self.assertGreaterEqual(fact["offset_fire_p95"], 555)
        self.assertTrue(fact["lethal_without_means"])
        self.assertTrue(fact["allows"])
        self.assertFalse(fact["usable"])
        self.assertFalse(fact["no_means"])

    def test_the_teleport_is_read(self):
        self.assertEqual(self.replayed[RECALL], LIVE_RECALL)
        self.assertEqual(self.replayed[WAIT], TELEPORT)

    def test_revert_waits(self):
        with mock.patch.object(deep_teleport, "_offset_from_here", lambda *_args: False):
            decided, facts = self.replay(probe=(WAIT,))
        self.assertFalse(facts[WAIT]["lethal_without_means"])
        self.assertTrue(facts[WAIT]["no_means"])
        self.assertEqual(decided[RECALL], LIVE_RECALL)
        self.assertEqual(decided[WAIT], LIVE_WAIT)


def _reading(policy, board) -> dict:
    engagement = threat_tiers.engagement(policy, board)
    orochi = next(monster for monster in engagement if monster.race_id == OROCHI)
    targets = deep_teleport.concerned(policy, board)
    return {
        "orochi": (game_distance(orochi.position, board.player.position),
                   line_of_fire.danger(policy, board, orochi),
                   policy._offset_spell_reach(board, orochi),
                   destruction_use.in_sure_radius(board, orochi)),
        "instant_death": threat_tiers.instant_death(policy, board, engagement).holds,
        "fire_p95": deep_teleport.fire_p95(policy, board),
        "offset_fire_p95": deep_teleport.offset_fire_p95(policy, board),
        "lethal_without_means": deep_teleport.lethal_without_means(policy, board),
        "allows": deep_teleport.allows(policy, board),
        "usable": destruction_use.usable(policy, board, leaving=targets),
        "no_means": deep_teleport.no_means(policy, board),
    }


if __name__ == "__main__":
    unittest.main()
