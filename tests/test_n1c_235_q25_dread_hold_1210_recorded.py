"""Quest 25 on n1-c life-235 (2026-12-10 23:04-23:29): the teleported dreadmaster fight held forever.

n1-c life-235 (Zombie Magic-Eater CL40, HP 836, build bot-17c6b11a8) was in the corpse masses'
phase (quest25_battle ``phase`` 6) when its Teleportation from the summoned undead (23:04:23,
``summons:leave-teleport``) landed it on [2,23], in the east room and the dreadmaster's sensing
range.  Owner 2026-11-19 (verbatim): 「テレポートで飛ばされてドリードマスターの感知範囲内に行ってしまったら
優先してドリードマスターを倒す」 -- ``_teleported_dreadmaster_key`` ran the dreadmaster phase's fight on
its stand [1,19] (owner 2026-11-22: the east room's cell its movement brings it to).  The
dreadmaster came (23:04:36), was struck (decisions 8073, 8074), and the character's chaotic blade
teleported it away (decision 8075's board: 「ドリードマスターは消えた！」,
player-attack/attack-chaos-effect.cpp attack_teleport_away, distance 50).  It never came back: the fight held on [1,19] with nothing in
view, 12,151 times, until the server's stop (``stall:floor-dwell:quest-strategy:hold``).  The fight
had no end but the dreadmaster's death or the player leaving its range; the dreadmaster phase's own
wait is bounded (``long_wait_actions`` and the presence check), the fight run ahead of it was not.

The repair (``quest25_battle_rooms._note_dread_wait``): the fight counts its boards in the range
since the dreadmaster was last shown; at ``wait_limits.quiet_actions`` (50: owner 2026-11-06
「50回来なければ終える」, 2026-11-19 「来ないなら待ち続けない」) it ends, and is not begun again by the
stranded rule (``_stranded_in_dread_range_key``) -- the running phase's order goes on (here the
masses' walk to [1,6]), and the dreadmaster is waited for in its own phase.

Recorded: tests/fixtures/n1c-235-q25-dread-hold-1210.json.gz
(tests/extract_n1c_235_q25_dread_hold_1210_fixture.py): ``hold``, decisions 8073-8177 (the second
strike, the vanish, the first 103 holds); ``stop``, decisions 19896-19901 before the stop.  A fresh
policy restores the battle record of the stop through the real path (quest25_battle_record) and
decides the boards through the public ``choose_key``, each key confirmed as posted; the boards are
the recorded cells, not where the replayed keys lead.

DECLARED PARTIAL STATE:
 * the record is the stop's (turn 3151743; every kill in it was read by turn 3052529); its turn is
   set to the first decided board's so the restore does not read it as from a later save;
 * the skill knowledge: the life's snapshot files keep no ``knowledge`` row, so the last row of
   n1-c life-223 before its Q25 floor (tests/fixtures/n1c-223-q25-restock-1127.json.gz, a Zombie
   Magic-Eater of CL42) stands in, at this board's level;
 * the magic-eater device lists: none (the replay offers no absorbed power).
DECLARED CONSTRUCTED: ``resume`` decides the stop's last board again with its game turn advanced
(the board the restarted process finds: the player on [1,19], nothing in view).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hengbot.policy import ConservativePolicy  # first: the plan modules import in a cycle alone
from hengbot import quest25_battle as battle
from hengbot import quest25_battle_rooms as rooms
from hengbot.model import parse_snapshot
from hengbot.quest_plan_base import HOLD_REASON
from hengbot.unseen_strike import message_text
from tests.support import q25_house as q25

_FIXTURES = Path(__file__).with_name("fixtures")
with gzip.open(_FIXTURES / "n1c-235-q25-dread-hold-1210.json.gz", "rt", encoding="utf-8") as _stream:
    CASE = json.load(_stream)
with gzip.open(_FIXTURES / "n1c-223-q25-restock-1127.json.gz", "rt", encoding="utf-8") as _stream:
    SKILL = json.load(_stream)["skill"]   # DECLARED PARTIAL STATE (module note)

VANISHED = 8075     # 「ドリードマスターは消えた！」 on this board: no dreadmaster in view after it
QUIET_ACTIONS = 50  # strategy/quests/QUEST_25.jsonc wait_limits.quiet_actions
STAND = (1, 19)


def new_policy(directory: Path, first: dict) -> ConservativePolicy:
    record = dict(CASE["battle_record"], turn=first["turn"])   # DECLARED (module note)
    (directory / "q25-battle.json").write_text(json.dumps(record), encoding="utf-8")
    policy = ConservativePolicy(monrace_knowledge=q25.RACES, quest_knowledge=q25.QUESTS,
                                quest_strategies=q25.STRATEGIES)
    policy._q25_battle_record_path = directory / "q25-battle.json"
    policy._warning_cell_record_path = directory / "warning-cells.json"
    policy.prime(parse_snapshot(copy.deepcopy(first), policy._monrace_knowledge))
    policy.consume_skill_knowledge(dict(
        copy.deepcopy(SKILL), turn=first["turn"],
        player=dict(SKILL["player"], level=first["player"]["level"])))
    policy._me_device_lists = {}
    return policy


def decide(policy, raw):
    key = policy.choose_key(parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge))
    if key:
        policy.confirm_key_posted(key)
    fight = policy._quest_navigators[25].phase_battle
    return key, policy.last_reason, fight.dread_teleported


def replay_hold():
    """[(sequence, key, reason, fighting)] of the ``hold`` boards, and the record the last one wrote."""
    boards, recorded = CASE["hold"]["boards"], CASE["hold"]["recorded"]
    with TemporaryDirectory() as directory:
        directory = Path(directory)
        policy = new_policy(directory, boards[0])
        answers = [(row["sequence"], *decide(policy, raw)) for raw, row in zip(boards, recorded)]
        written = json.loads((directory / "q25-battle.json").read_text(encoding="utf-8"))
    return answers, written


def resume(extra: int = 2 * QUIET_ACTIONS):
    """[(key, reason, fighting)]: the stop's boards, then its last one ``extra`` times more."""
    boards = CASE["stop"]["boards"]
    with TemporaryDirectory() as directory:
        policy = new_policy(Path(directory), boards[0])
        answers = [decide(policy, raw) for raw in boards]
        raw = copy.deepcopy(boards[-1])
        raw["messages"] = []
        for _ in range(extra):
            raw["turn"] += 10   # DECLARED CONSTRUCTED (module note)
            answers.append(decide(policy, raw))
    return answers


def _holds_in_a_row(reasons) -> int:
    longest = run = 0
    for reason in reasons:
        run = run + 1 if reason == HOLD_REASON else 0
        longest = max(longest, run)
    return longest


class TheRecordingTest(unittest.TestCase):

    def test_the_fight_held_with_nothing_in_view(self):
        record = CASE["battle_record"]["battle"]
        self.assertEqual(record["phase"], battle.phase_index("corpse-masses"))
        self.assertTrue(record["dread_teleported"])
        self.assertNotIn(690, {race for race, _count in record["kills"]["dict"]})
        boards, recorded = CASE["hold"]["boards"], CASE["hold"]["recorded"]
        index = next(index for index, row in enumerate(recorded) if row["sequence"] == VANISHED)
        texts = [message_text(message) for message in boards[index]["messages"]]
        self.assertIn("ドリードマスターは消えた！", texts)
        for raw, row in zip(boards[index:], recorded[index:]):
            self.assertEqual((row["key"], row["reason"]), ("5", HOLD_REASON), row["sequence"])
            self.assertEqual((raw["player"]["y"], raw["player"]["x"]), STAND)
            self.assertFalse(raw["visible_monsters"] or raw["detected_monsters"], row["sequence"])
        self.assertEqual({(row["key"], row["reason"]) for row in CASE["stop"]["recorded"]}, {("5", HOLD_REASON)})


class DreadHoldRecordedTest(unittest.TestCase):

    def test_the_fight_ends_when_the_dreadmaster_does_not_come(self):
        answers, written = replay_hold()
        after = [answer for answer in answers if answer[0] >= VANISHED]
        reasons = [reason for _sequence, _key, reason, _fighting in after]
        self.assertLessEqual(_holds_in_a_row(reasons), QUIET_ACTIONS)
        ended = next(index for index, answer in enumerate(after) if not answer[3])
        self.assertLessEqual(ended, QUIET_ACTIONS)
        # The running phase's own order goes on: the corpse masses' walk west to [1,6] (owner
        # 2026-11-06 phase4), first through the east room's door [1,18].
        _sequence, key, reason, _fighting = after[ended]
        self.assertEqual((key, reason), ("4", battle.WALK_REASON))
        self.assertFalse(any(fighting for *_rest, fighting in after[ended:]))
        self.assertNotIn(HOLD_REASON, reasons[ended:])
        # The record carries the spent wait, so a restart does not begin the fight again.
        self.assertFalse(written["battle"]["dread_teleported"])
        self.assertGreaterEqual(written["battle"]["dread_quiet"], QUIET_ACTIONS)

    def test_the_restart_on_the_stop_ends_the_hold(self):
        answers = resume()
        self.assertLessEqual(_holds_in_a_row([reason for _key, reason, _fighting in answers]), QUIET_ACTIONS)
        self.assertEqual(answers[-1][:2], ("4", battle.WALK_REASON))
        self.assertFalse(answers[-1][2])

    def test_control_without_the_count_the_hold_has_no_end(self):
        with patch.object(rooms, "_note_dread_wait", lambda _ctx: None), \
                patch.object(battle, "_note_dread_wait", lambda _ctx: None):
            answers = resume()
        self.assertEqual({answer[:2] for answer in answers}, {("5", HOLD_REASON)})


if __name__ == "__main__":
    unittest.main()
