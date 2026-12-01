"""A shadower (『あやしい影』) is read as the worst race it can be at the depth (n1-b life-424,
Angband 88F, 2026-12-01 22:03:03).

n1-b life-424 (Klackon Magic-Eater Lv46, HP 687, permanent speed +20) walked the deep_t1_verdict
LEAVE ladder at HP 405-468 after a fight with 邪神『モッコス』.  Telepathy showed an 『あやしい影』 from
turn 16805735 (race 964, the apparent race of a shadower: 1d1 HP, speed +0, no blows, no spells)
and the detection at 16805737 showed it among four サイバーデーモン.  The bot read 964 literally: tier T3, ``free_damage`` 1,
threat_prediction 0 on every board.  At 16806040 it fired an absorbed device at it (「あやしい影は
攻撃を気にとめていない。」), cast Speed, and from 16806050 meleed it eleven times beside it
(me_ranged_first ``_strongest_adjacent_key``: melee 1 against the devices' 0.97, both capped by
the 1 HP), while it hit back for 30, 22, 28, 34 and 45.  Its rocket killed the character from
HP 313: the real race was サイバーデーモン (7070 HP; rocket min(HP/4, 800), 400 through the
character's shard resistance).

The answer (hidden_race): ``model.parse_snapshot`` reads a race whose definition carries the
KAGE flag as the worst race a shadower can be at the floor's depth.

Recorded (tests/extract_n1b_424_kage_death_1201_fixture.py): the 88F boards from the detection
(16805735, the first board showing the shadower) to the death board (16806077), the live decisions and the absorbed-power lists of the
town-arrival checkpoint before the dive (16802132).

DECLARED CONSTRUCTED:
* the window is replayed from a fresh production policy primed with its first board, each
  decision completed with the live key: the boards are live's, so after a replayed escape the next
  board still shows the fight (a replay of the whole floor from the arrival, 16802870, chose the
  same keys on the fight's boards);
* the absorbed-power lists are the town-arrival checkpoint's;
* the revert replays with ``hidden_race.reading_race`` returning the shown race.
"""
import tests  # noqa: F401 -- isolate live runtime files

import collections
import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import hidden_race
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-424-kage-death-1201"
DETECTED = 16805737      # the detect-all: the shadower among four サイバーデーモン
FIRST_MELEE = 16806050   # HP 470: the first blow beside it
MID_FIGHT = 16806062     # HP 420 after two of its turns (30 and 22)
DEATH = 16806077         # HP 313: the rocket
SHADOWER = 964           # lib/edit/MonraceDefinitions.jsonc 『あやしい影』 (asserted below)
CYBERDEMON = 816         # its real race (the character dump: 「あやしい影(サイバーデーモン)に殺された」)


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1b424KageDeath1201RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-88f.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.fixed = cls.replay()
        with mock.patch.object(hidden_race, "reading_race", lambda _known, race_id, _depth: race_id):
            cls.reverted = cls.replay()

    @classmethod
    def replay(cls):
        """[(turn, hp, reason, key, read race of the first visible monster)] of every board."""
        by_turn = collections.defaultdict(list)
        for row in cls.live:
            by_turn[row[1]].append(row)
        directory = TemporaryDirectory()
        try:
            policy = _policy(Path(directory.name), cls.monrace)
            start = parse_snapshot(copy.deepcopy(cls.boards[0]), cls.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                       for kind, (_turn, rows) in cls.lists.items()}
            used, decided, previous = collections.Counter(), [], None
            for count, raw in enumerate(cls.boards):
                rows = by_turn[raw["turn"]]
                live = rows[min(used[raw["turn"]], len(rows) - 1)] if rows else None
                used[raw["turn"]] += 1
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, cls.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                read = board.visible_monsters[0].race_id if board.visible_monsters else None
                decided.append((board.turn, board.player.hp, policy.last_reason, key, read))
                previous = live[2] if live is not None and live[3] else None
                if previous is not None:
                    policy.confirm_key_posted(live[3])
            return decided
        finally:
            directory.cleanup()

    def at(self, decided, turn):
        return [row for row in decided if row[0] == turn][-1]

    # ------------------------------------------------------------ the record

    def test_the_record(self):
        self.assertEqual(self.monrace[SHADOWER].names[0], "あやしい影")
        self.assertIn(hidden_race.HIDDEN_RACE_FLAG, self.monrace[SHADOWER].flags)
        detected = [raw for raw in self.boards if raw["turn"] == DETECTED][-1]
        races = sorted(monster["race_id"] for monster in detected["detected_monsters"])
        self.assertEqual(races.count(CYBERDEMON), 4)
        self.assertIn(SHADOWER, races)
        self.assertIn(SHADOWER, [monster["race_id"] for monster in self.boards[0]["detected_monsters"]])
        fight = [(row[1], row[2], row[3]) for row in self.live if row[1] >= FIRST_MELEE]
        self.assertEqual({(reason, key) for _turn, reason, key in fight}, {("melee", "6")})
        self.assertEqual(len(fight), 11)
        last = self.boards[-1]
        self.assertEqual((last["turn"], last["player"]["hp"], last["floor"]["level"]), (DEATH, 313, 88))
        self.assertEqual([monster["race_id"] for monster in last["visible_monsters"]], [SHADOWER])
        # The real race's rocket: min(7070 / 4, 800) = 800, halved by the shard resistance.
        self.assertEqual(min(self.monrace[CYBERDEMON].max_hp // 4, 800) // 2, 400)

    # ------------------------------------------------------------ the reading

    def test_the_shadower_is_read_as_the_worst_race_at_88f(self):
        worst = hidden_race.worst_race(self.monrace, 88)
        self.assertNotEqual(worst, SHADOWER)
        self.assertIn(CYBERDEMON, hidden_race.shadower_candidates(self.monrace, 88))
        for turn in (FIRST_MELEE, MID_FIGHT, DEATH):
            self.assertEqual(self.at(self.fixed, turn)[4], worst)
            self.assertEqual(self.at(self.reverted, turn)[4], SHADOWER)

    def test_the_first_melee_board_answers_with_destruction(self):
        _turn, hp, reason, key, _read = self.at(self.fixed, FIRST_MELEE)
        self.assertEqual(hp, 470)
        self.assertEqual(reason, "emergency:destruction:absorbed-power")
        self.assertNotIn(key, DIRECTION_KEYS.values())

    def test_mid_fight_reads_teleport(self):
        _turn, hp, reason, key, _read = self.at(self.fixed, MID_FIGHT)
        self.assertEqual(hp, 420)
        self.assertEqual(reason, "emergency:teleport")
        self.assertNotIn(key, DIRECTION_KEYS.values())

    def test_no_board_of_the_fight_melees(self):
        fight = [row for row in self.fixed if row[0] >= FIRST_MELEE]
        self.assertEqual([row for row in fight if row[2] == "melee"], [])

    def test_revert_melees_as_live(self):
        for turn in (FIRST_MELEE, MID_FIGHT, DEATH):
            _turn, _hp, reason, key, _read = self.at(self.reverted, turn)
            self.assertEqual((reason, key), ("melee", "6"))


if __name__ == "__main__":
    unittest.main()
