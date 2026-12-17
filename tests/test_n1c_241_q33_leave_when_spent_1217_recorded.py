"""Quest 33 on n1-c life-241 (2026-12-17 14:45:40-14:54:30): the Healing and the teleports spent, the
Recall never read.

n1-c life-241 (Zombie Magic-Eater Lv46, max HP 982, permanent +14) entered with 10 Potions of Healing
and 15 Teleportation scrolls.  The last Healing was drunk at 14:48:16; from 14:48:22 to 14:48:40 the
room sweep's withdrawal line (quest_plan_base ``_below_line``) teleported on every board below 40% HP,
seven times on landings where the 3-turn prediction read 0, and the absorbed Teleportation and the six
scrolls were gone.  At 14:53:16 (the first board below) the pack held no Healing, no Teleportation
scroll and one Word of Recall; the plan fought on, the absorbed staff was found empty on the 103-hostile
landing at 14:53:25 (the second board), ``emergency:cornered-attack`` answered most of the boards after
it, and the player died at 14:54:30.  QUEST_33 reads no Recall for a shortage of teleports (``recall_below_teleports`` 0).

Now (quest_supply_leave): no Healing and the teleports in hand down to ``LEAVE_TELEPORT_RESERVE``
with a Recall readable give the floor up and read it at once; and below the line with no Healing and
nothing acting on the player the sweep rests instead of teleporting (quest_plan_base
``quiet_rest_key``).

Recorded: tests/fixtures/n1c-241-q33-leave-when-spent-1217
(tests/extract_n1c_241_q33_leave_when_spent_1217_fixture.py): the two capture boards and the floor's
decisions.

DECLARED CONSTRUCTED: the capture holds no restorable policy.  A fresh production policy (the quest's
knowledge and approved plan) decides the recorded boards; it knows no absorbed power, so the absorbed
staff's charges count 0 (the record had found it empty at 14:53:25, 9 seconds after the first board).
The rest test lowers the first board's HP to 350 (below the 40% line of 982), turns the Word of
Recall into the six Teleportation scrolls the chain began with (no Recall, so the leave does not
answer first), drops its detected monsters and puts one awake 巨大火アリ (copied from the second
board) six cells east in view: an enemy on the board and nothing acting, as on the record's quiet
landings of 14:48:22-14:48:40 (whose boards were not captured).  The board's map, pack and cell are
the recorded ones.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot import quest_supply_leave
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.quest_knowledge import load_quest_knowledge
from hengbot.quest_strategies import load_quest_strategies

ROOT = Path(__file__).resolve().parents[1]
EDIT = Path("C:/hengband/lib/edit")
FIXTURE = ROOT / "tests" / "fixtures" / "n1c-241-q33-leave-when-spent-1217" / "death.json.xz"
QUEST = 33
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
QUIET, CROWDED = CASE["boards"]
RECALL_TVAL, RECALL_SVAL = 70, 11
TELEPORT_SVAL = 9
ANT = 548                          # 巨大火アリ


class Deciding:
    """DECLARED CONSTRUCTED: a fresh policy (module docstring)."""

    monraces = None

    def __init__(self):
        if Deciding.monraces is None:
            Deciding.monraces = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        self.policy = HengbotPolicy(
            quest_knowledge={QUEST: load_quest_knowledge(EDIT / "quests")[QUEST]},
            quest_strategies={QUEST: load_quest_strategies(ROOT / "strategy/quests")[QUEST]},
            monrace_knowledge=Deciding.monraces,
        )

    def decide(self, raw):
        snapshot = parse_snapshot(copy.deepcopy(raw), Deciding.monraces)
        self.policy.prime(snapshot)
        # The capture has no knowledge rows (the ~f skill list): an empty cache, as n1b-421's test.
        self.policy._skill_exp_cache = (0, 0, snapshot.player.level, self.policy._town_visit_epoch)
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return snapshot, key, self.policy.last_reason


def recalls(raw) -> int:
    return sum(item["count"] for item in raw["inventory"]
               if item["tval"] == RECALL_TVAL and item["sval"] == RECALL_SVAL)


class _Quest(unittest.TestCase):
    def setUp(self):
        if not (EDIT / "quests").is_dir():
            self.skipTest("the Hengband quest data is not available")


class TheRecordingTest(unittest.TestCase):

    def test_the_boards_hold_one_recall_and_no_healing_or_teleport(self):
        for raw in (QUIET, CROWDED):
            names = [item["name"] for item in raw["inventory"]]
            self.assertEqual(recalls(raw), 1, names)
            self.assertFalse([name for name in names if "体力回復" in name or "テレポートの巻物" in name], names)

    def test_the_record_never_read_the_recall_and_died_fighting(self):
        floor = CASE["recorded"]
        self.assertFalse([row for row in floor if "recall" in row["reason"]])
        last = [row["reason"] for row in floor if row["turn"] >= CROWDED["turn"]]
        self.assertGreaterEqual(last.count("emergency:cornered-attack"), 15)


class TheLeaveTest(_Quest):

    def test_the_quiet_board_reads_the_recall(self):
        snapshot, key, reason = Deciding().decide(QUIET)
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON, key)
        self.assertTrue(key.startswith("r"), key)

    def test_the_crowded_landing_reads_the_recall(self):
        snapshot, key, reason = Deciding().decide(CROWDED)
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON, key)


class TheQuietRestTest(_Quest):

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the quiet landings of 14:48:22-14:48:40 were not captured; HP, pack and monsters are set to theirs (module docstring)
    def test_below_the_line_with_nothing_acting_rests(self):
        raw = copy.deepcopy(QUIET)
        raw["player"]["hp"] = 350
        # The Word of Recall becomes the six Teleportation scrolls the chain began with (no Recall: the
        # leave does not answer first).
        for item in raw["inventory"]:
            if item["tval"] == RECALL_TVAL and item["sval"] == RECALL_SVAL:
                item.update(sval=TELEPORT_SVAL, count=6, name="6巻の テレポートの巻物")
        deciding = Deciding()
        # One awake ant in view six cells east and nothing detected: an enemy on the board and nothing
        # acting (as the record's quiet landings, e.g. (2,73) with one ant and a 0 prediction).
        here = parse_snapshot(copy.deepcopy(raw), Deciding.monraces).player.position
        ant = copy.deepcopy(next(monster for monster in CROWDED["visible_monsters"] if monster["race_id"] == ANT))
        ant.update(asleep=False, y=here.y, x=here.x + 6)
        raw["visible_monsters"], raw["detected_monsters"] = [ant], []
        snapshot = parse_snapshot(copy.deepcopy(raw), Deciding.monraces)
        self.assertLess(snapshot.player.hp_ratio, 0.4)
        _snapshot, key, reason = deciding.decide(raw)
        self.assertFalse(reason.startswith("quest-strategy:sweep-teleport"), (reason, key))
        self.assertEqual(reason, "rest", key)


if __name__ == "__main__":
    unittest.main()
