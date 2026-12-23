"""n1-c life-248: ``no_means`` foresees no walk the verdict's leave refuses (deep_teleport
``_walk_offered``, 2026-12-23).

Recorded (tests/extract_n1c_248_deep_teleport_hold_1223_fixture.py,
``n1c-248-deep-teleport-hold-1223``): n1-c life-248 (Zombie Magic-Eater Lv36, HP 647/647), Angband
56F, the random quest floor of 『八岐大蛇』 (race 872, quest 48), 2026-12-23 18:21 on
bot-97ea2ba83, stopped by the loop guard after ``deep-teleport:hold`` ('s') 34 times on (4,32).
The arrival showed the quest target awake; a Teleportation landed 90 cells off.  The target can act
and nothing may walk to it, so the one 50F+ verdict is LEAVE (``leave-no-means``).  At (4,32) a
sleeping summoner (race 572) came into view, 19 cells off, and the emergency ladder asked for an
escape.  Recall is not read on a quest floor.  ``no_means`` foresaw a walk toward the summoner, so
the Teleportation was offered; ``substitute`` refused it, ``_walk_key`` refused the walk under the
leave, and ``_refused_key`` answered the search turn.  Nothing on the board changed by it.

The fix: ``no_means`` and ``_walk_key`` read the walk through one function, so under the leave no
walk is foreseen, the self-teleport is not offered and the ladder goes on as without one (owner
2026-11-14/15).  On these boards its next answers are the Speed dose and its own last Recall
(``emergency:recall``, once_quest_recall: a quest without an approved strategy keeps its reads).
Leaving fails the random quest 48 (quest.cpp leave_quest_check), as the verdict's leave does by stairs.

DECLARED CONSTRUCTED (as tests/test_n1c_248_anaguma_wall_passer_1223_recorded.py):
* the absorbed-power lists (``_me_device_lists``) and the staff absorption record are the capture's
  policy-state.json; the boards carry none;
* each board after a posted key carries ``_completed_operation_owner`` (the executor's completion
  of the previous decision), named with the replayed reason when the replayed key is the live one;
* the skill experience is primed as tests/support/recorded.skill does.
The recorded boards are otherwise replayed unchanged, each decision posting the live key, so every
hold board is asked with the player still on (4,32).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path

from hengbot import deep_t1_verdict, deep_teleport, me_staff_sequence
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-248-deep-teleport-hold-1223" / "boards.json.xz"
HOLD_CELL = Position(4, 32)
SUMMONER = 572
QUEST_TARGET = 872
# What the ladder answers without the teleport: its last Recall, or the Speed dose.
LADDER = (("rh", "emergency:recall"), ("mAw", "emergency:quaff-speed:absorbed-power"))


class DeepTeleportHold248Test(unittest.TestCase):
    rows = None

    @classmethod
    def setUpClass(cls):
        if cls.rows is None:
            cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
            cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
            cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
            cls.rows = cls._replay()

    @classmethod
    def _replay(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor's completion of the previous decision (_completed_operation_owner) added to each board
        """Every recorded board in order, one fresh policy, the live key posted after each decision.
        One row per board the live bot answered."""
        policy = HengbotPolicy(monrace_knowledge=dict(cls.races), dungeon_knowledge=dict(cls.dungeons))
        policy.prime(parse_snapshot(copy.deepcopy(cls.payload["boards"][0]), cls.races))
        me_staff_sequence.state(policy).absorbed = dict(cls.payload["absorbed"])
        rows, previous = [], None
        for count, (raw, live) in enumerate(zip(cls.payload["boards"], cls.payload["decisions"])):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            skill(policy, raw)
            snapshot = parse_snapshot(raw, cls.races)
            policy._me_device_lists = {kind: (snapshot.turn, tuple(lines))
                                       for kind, (_turn, lines) in cls.payload["me_device_lists"].items()}
            with contextlib.redirect_stdout(io.StringIO()):
                key = str(policy.choose_key(snapshot))
            reason, previous = policy.last_reason, None
            if live is None:
                continue
            verdict = deep_t1_verdict.verdict(policy, snapshot)
            targets = deep_teleport.concerned(policy, snapshot)
            rows.append({"live": live, "key": key, "reason": reason, "snapshot": snapshot,
                         "verdict": verdict.kind if verdict else None,
                         "walk": deep_teleport._walk_step(policy, snapshot, targets),
                         "no_means": deep_teleport.no_means(policy, snapshot)})
            if live["key"]:
                previous = reason if key == live["key"] else live["reason"]
                policy.confirm_key_posted(live["key"])
        return rows

    def holds(self):
        return [row for row in self.rows if row["live"]["reason"] == deep_teleport.HOLD_REASON]

    def test_the_record(self):
        holds = self.holds()
        self.assertEqual(len(holds), 34)
        for row in holds:
            snapshot = row["snapshot"]
            self.assertEqual((row["live"]["key"], snapshot.player.position), ("s", HOLD_CELL))
            self.assertEqual((snapshot.floor_key, snapshot.player.hp), ((1, 56, 48), 647))
            self.assertEqual([(m.race_id, m.position, m.asleep) for m in snapshot.visible_monsters],
                             [(SUMMONER, Position(4, 51), True)])
        target = [m for row in self.rows for m in row["snapshot"].visible_monsters if m.race_id == QUEST_TARGET]
        self.assertTrue(target)
        self.assertFalse(target[0].asleep)

    def test_the_leave_refuses_a_walk_that_exists(self):
        """The scene of the hold: a walk toward the summoner exists and the verdict is LEAVE."""
        for row in self.holds():
            with self.subTest(turn=row["live"]["turn"]):
                self.assertEqual(row["verdict"], deep_t1_verdict.LEAVE)
                self.assertIsNotNone(row["walk"])

    def test_no_teleport_is_offered_and_no_turn_is_searched_away(self):
        """Unfixed: ``no_means`` is False and every one of these boards answers the hold."""
        for row in self.holds():
            with self.subTest(turn=row["live"]["turn"], key=row["key"], reason=row["reason"]):
                self.assertTrue(row["no_means"])
                self.assertIn((row["key"], row["reason"]), LADDER)


if __name__ == "__main__":
    unittest.main()
