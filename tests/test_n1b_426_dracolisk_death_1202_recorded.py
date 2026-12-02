"""A hit the projection explains is no lethal observed loss (n1-b life-426, Angband 44F,
2026-12-02 07:48:07).

n1-b life-426 (Klackon Magic-Eater Lv33, HP 403, permanent speed +6) recalled to Angband 44F
(2476501), read Teleportation twice from awake T1 dragons sensed by telepathy (古代万色ドラゴン at
2476580, 万色デイドラ・ドラゴン at 2476650), landed beside a sleeping ダークエルフ・ワーロック group, dug
a pocket (anaguma) and held while one awake warlock stood out of sight, then walked toward the
down staircase (approach-descent) into that warlock's view (2476871, next-action p95 104).  Its
mana bolt took 113 (BO_MANA 50+1d(23*7/2), mspell-damage-calculator.cpp:288-291: at most 130).
At HP 290/403 the emergency ladder read Teleportation: ``observed_loss_lethal`` (113 x 3 >= 290)
was the only lethal cause; the 3-turn projection was 136, the 即死 test false, the tiers T3.  The
teleport landed among dragons no board had shown (デイドラ・ブラック・ドラゴン's acid breath,
ドラコリスク's nether breath) and the character died on that turn (HP -106).

The answer (threat_tiers.visible_loss_missed): a hit the monsters in view dealt counts as the
observed lethal loss only when their projection over three turns did not explain it.

Recorded (tests/extract_n1b_426_dracolisk_death_1202_fixture.py): the 44F boards from the recall
arrival (2476501) to the death board (2476875), the live decisions and the absorbed-power lists of
the town-arrival checkpoint before the dive (2468337).

DECLARED CONSTRUCTED:
* the window is replayed from a fresh production policy primed with its first board, each
  decision completed with the live key (the boards are live's); from the first sensed-T1 read
  (2476580) to the last walk the replay chooses live's keys, fixed and reverted;
* the absorbed-power lists are the town-arrival checkpoint's;
* the revert replays with ``threat_tiers.visible_loss_missed`` answering True (the ungated x3).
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

from hengbot import threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-426-dracolisk-death-1202"
FIRST_SENSED_T1 = 2476580  # the first sensed-T1 Teleportation (古代万色ドラゴン awake)
IN_VIEW = 2476871          # the walk that met the warlock's view (HP 403)
DEATH = 2476875            # HP 290 after the mana bolt: the emergency Teleportation
WARLOCK = 375              # ダークエルフ・ワーロック (lib/edit/MonraceDefinitions.jsonc, asserted below)
DRACOLISK = 703            # ドラコリスク (the character dump: 「鉄獄の44階でドラコリスクに殺された」)


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1b426DracoliskDeath1202RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-44f.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.fixed = cls.replay()
        with mock.patch.object(threat_tiers, "visible_loss_missed", lambda *_args: True):
            cls.reverted = cls.replay()

    @classmethod
    def replay(cls):
        """[(turn, hp, reason, key)] of every board."""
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
                decided.append((board.turn, board.player.hp, policy.last_reason, key))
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
        self.assertEqual(self.monrace[WARLOCK].names[0], "ダークエルフ・ワーロック")
        self.assertEqual(self.monrace[DRACOLISK].names[0], "ドラコリスク")
        last = self.boards[-1]
        self.assertEqual((last["turn"], last["player"]["hp"], last["player"]["max_hp"],
                          last["floor"]["level"]), (DEATH, 290, 403, 44))
        self.assertEqual([monster["race_id"] for monster in last["visible_monsters"]], [WARLOCK])
        self.assertIn("ダークエルフ・ワーロックが魔力の矢の呪文を唱えた。", last["messages"])
        before = [raw for raw in self.boards if raw["turn"] == IN_VIEW][-1]
        self.assertEqual(before["player"]["hp"] - last["player"]["hp"], 113)
        # BO_MANA: 50 + 1d(rlev * 7 / 2) (mspell-damage-calculator.cpp:288-291), at most 130.
        self.assertLessEqual(113, 50 + self.monrace[WARLOCK].level * 7 // 2)
        # The killer was on no board: neither seen nor sensed before the teleport.
        shown = {monster["race_id"] for raw in self.boards
                 for monster in raw["visible_monsters"] + raw["detected_monsters"]}
        self.assertNotIn(DRACOLISK, shown)
        live = {row[1]: (row[2], row[3]) for row in self.live}
        self.assertEqual(live[FIRST_SENSED_T1], ("sensed-t1:teleport", "rh"))
        self.assertEqual(live[DEATH], ("emergency:teleport", "rh"))

    # ------------------------------------------------------------ the replay

    def test_the_replay_follows_live_up_to_the_hit(self):
        for decided in (self.fixed, self.reverted):
            replayed = [(row[0], row[2], row[3]) for row in decided
                        if FIRST_SENSED_T1 <= row[0] < DEATH]
            self.assertEqual(replayed, [tuple(row[1:4]) for row in self.live
                                        if FIRST_SENSED_T1 <= row[1] < DEATH])

    def test_the_explained_hit_reads_no_teleport(self):
        turn, hp, reason, key = self.at(self.fixed, DEATH)
        self.assertEqual(hp, 290)
        self.assertFalse(reason.startswith("emergency:"), (reason, key))
        self.assertNotEqual(key, "rh")

    def test_the_revert_reads_the_teleport_as_live(self):
        self.assertEqual(self.at(self.reverted, DEATH)[2:], ("emergency:teleport", "rh"))


if __name__ == "__main__":
    unittest.main()
