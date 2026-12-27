"""Quest 33 on n1-e life-027 (2026-12-26 00:27-00:38): no Healing left, a teleport on every 即死 board
to the death, three Recalls unread.

The tenth Potion of Healing was drunk at turn 6053436.  From the 即死 board of 6053443 (HP 839/939, 31
hostiles in view) to the death at 6054566+ each 即死 board was answered by the absorbed Teleportation;
its charges kept the teleports in hand above ``LEAVE_TELEPORT_RESERVE``, so the leave of
quest_supply_leave (n1-c life-241) never came due.

Now (coordinator 2026-12-26, quest_supply_leave ``instant_death_leave_key``): with no Healing left an
即死 board reads Word of Recall, whatever the teleports in hand; 1123 game turns were left at the first
of them, against the Recall's 150-350.

Recorded: tests/fixtures/n1e-027-q33-healing-gone-leave-1226
(tests/extract_n1e_027_q33_healing_gone_leave_1226_fixture.py).

DECLARED CONSTRUCTED: the boards are the recorded ones; the policy is a fresh production one with the
quest navigator and the absorbed-device lists of the death's capture.  The lists were shown later than
the boards (a list from a later turn is dropped as another life's, me_device_attacks
``observe_lists``), so they are dated one game turn before the first board: the charges are the ones
shown at the end, not the ones of the board.  The record's own keys (``mAe``, and ``qe`` on the last
Healing) come back on the 即死 boards with them; replayed from turn 6053293 over all 200 kept boards,
every 即死 board gives its recorded reason and key.  Decided alone, two boards miss what the boards
before them told: the summon of 6054283 is answered by the same cast under the 即死 rung's reason, and
the quiet board of 6053452 holds where the record cast its haste, so that board is compared with the
leave taken out instead of with the record.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import (
    once_quest_recall, quest_attempt_ledger, quest_plan_base, quest_supply_leave, threat_tiers,
)
from hengbot.model import SV_POTION_HEALING, parse_snapshot
from tests.support.recorded import _policy
from tests.test_n1e_021_q33_walled_firing_1220_recorded import MONRACE, _restore

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "n1e-027-q33-healing-gone-leave-1226" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
BOARDS = {raw["turn"]: raw for raw in CASE["boards"]}
RECORDED = {row["turn"]: (row["reason"], row["key"]) for row in reversed(CASE["decisions"])}
ONE_LEFT, LAST_HEALING, FIRST_GONE, QUIET, SUMMONED, HP_411 = sorted(BOARDS)
GONE = (FIRST_GONE, SUMMONED, HP_411)      # 即死 boards with no Healing left
DEATH = 6054566
RECALL_SVAL, SCROLL = 11, 70


class Deciding:
    """DECLARED CONSTRUCTED: the restored policy of the module docstring."""

    def __init__(self, test: unittest.TestCase, absorbed_recall=True):
        self.unlisted = () if absorbed_recall else ("帰還",)
        directory = tempfile.TemporaryDirectory()
        test.addCleanup(directory.cleanup)
        self.policy = _policy(Path(directory.name), MONRACE)
        self.ledger = Path(directory.name) / quest_attempt_ledger.FILE_NAME
        setattr(self.policy, quest_attempt_ledger.PATH, self.ledger)
        self.first = True

    def decide(self, raw):
        policy = self.policy
        snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
        if self.first:
            policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
        navigator = quest_plan_base._navigator(policy, snapshot, QUEST)
        if self.first:
            self.first = False
            _restore(navigator, CASE["navigator"])
            navigator.sweep_heal_next = False
            policy._me_device_lists = {kind: (snapshot.turn - 1, tuple(row for row in rows if row["name"] not in self.unlisted))
                                       for kind, (_turn, rows) in CASE["me_device_lists"].items()}
        key = str(policy.choose_key(snapshot))
        policy.confirm_key_posted(key)
        return snapshot, policy.last_reason, key

    def rows(self):
        if not self.ledger.exists():
            return []
        return [json.loads(line) for line in self.ledger.read_text(encoding="utf-8").splitlines()]


def _without_the_leave():
    return mock.patch.object(quest_supply_leave, "instant_death_leave_key", return_value=None)


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: no Recall was ever read in the life, so the later recorded boards are shown with it counting down
def _recalling(raw):
    """The board with the Recall just read counting down."""
    raw = copy.deepcopy(raw)
    raw["player"]["recalling"] = True
    return raw


class TheRecordTest(unittest.TestCase):

    def test_no_recall_was_read_and_every_gone_board_teleported(self):
        self.assertFalse([row for row in CASE["decisions"] if "recall" in row["reason"]])
        for turn in GONE:
            self.assertIn("teleport:absorbed-power", RECORDED[turn][0], turn)

    def test_reverted_the_boards_give_the_recorded_keys(self):
        with _without_the_leave():
            deciding = Deciding(self)
            answers = [deciding.decide(BOARDS[turn])[1:] for turn in (ONE_LEFT, LAST_HEALING, FIRST_GONE)]
            answers.append(Deciding(self).decide(BOARDS[HP_411])[1:])
            _snapshot, reason, key = Deciding(self).decide(BOARDS[SUMMONED])
        self.assertEqual(answers, [RECORDED[turn] for turn in (ONE_LEFT, LAST_HEALING, FIRST_GONE, HP_411)])
        self.assertEqual(key, RECORDED[SUMMONED][1], reason)


class TheLeaveTest(unittest.TestCase):

    def test_a_healing_left_keeps_the_record(self):
        # The control: 即死 with a Healing in the pack still teleports, then drinks, as recorded.
        deciding = Deciding(self)
        for turn in (ONE_LEFT, LAST_HEALING):
            snapshot, reason, key = deciding.decide(BOARDS[turn])
            self.assertGreater(quest_plan_base.healing_potion_count(deciding.policy, snapshot), 0)
            self.assertTrue(threat_tiers.instant_death(deciding.policy, snapshot).holds)
            self.assertEqual((reason, key), RECORDED[turn])

    def test_the_first_board_with_none_left_reads_the_recall(self):
        deciding = Deciding(self)
        for turn in (ONE_LEFT, LAST_HEALING, FIRST_GONE):
            snapshot, reason, key = deciding.decide(BOARDS[turn])
        self.assertEqual(snapshot.player.hp, 839)
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON, key)
        self.assertTrue(key.startswith("r"), key)
        self.assertGreater(quest_supply_leave.teleports_left(deciding.policy, snapshot),
                           quest_supply_leave.LEAVE_TELEPORT_RESERVE)
        self.assertGreater(DEATH - snapshot.turn, quest_supply_leave.RECALL_LONGEST_GAME_TURNS)

    def test_a_summon_received_and_the_hp_411_board_read_it_too(self):
        for turn in (SUMMONED, HP_411):
            _snapshot, reason, key = Deciding(self).decide(BOARDS[turn])
            self.assertEqual(reason, quest_supply_leave.RECALL_REASON, (turn, key))

    def test_off_the_instant_death_the_plan_goes_on(self):
        deciding = Deciding(self)
        snapshot, reason, key = deciding.decide(BOARDS[QUIET])
        self.assertEqual(quest_plan_base.healing_potion_count(deciding.policy, snapshot), 0)
        self.assertFalse(threat_tiers.instant_death(deciding.policy, snapshot).holds)
        self.assertNotIn("recall", reason)
        with _without_the_leave():
            self.assertEqual(Deciding(self).decide(BOARDS[QUIET])[1:], (reason, key))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the life never ran out of Recall; the scroll is taken out of the recorded pack
    def test_without_a_recall_the_teleport_stays(self):
        """None of the four means (supervisor 2026-12-27): no scroll, no carried rod, no spell and no
        absorbed Rod of Recall.  The recorded lists hold one: with it the leave casts it."""
        raw = copy.deepcopy(BOARDS[HP_411])
        raw["inventory"] = [item for item in raw["inventory"]
                            if (item["tval"], item["sval"]) != (SCROLL, RECALL_SVAL)]
        _snapshot, reason, key = Deciding(self, absorbed_recall=False).decide(raw)
        self.assertEqual((reason, key), RECORDED[HP_411])
        _snapshot, reason, _key = Deciding(self).decide(raw)
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON + ":absorbed-power")


class TheCountdownTest(unittest.TestCase):

    def test_the_teleports_answer_and_no_second_recall_is_read(self):
        deciding = Deciding(self)
        _snapshot, reason, _key = deciding.decide(BOARDS[FIRST_GONE])
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON)
        self.assertEqual(deciding.rows(), [])
        answers = []
        for turn in (QUIET, SUMMONED, HP_411):
            snapshot, reason, key = deciding.decide(_recalling(BOARDS[turn]))
            self.assertTrue(quest_supply_leave.counting_down(deciding.policy, snapshot))
            self.assertIsNone(once_quest_recall.read_key(deciding.policy, snapshot, "again", deliberate=True))
            answers.append((reason, key))
        self.assertEqual(answers[0][0], quest_supply_leave.REST_REASON)
        for reason, key in answers[1:]:
            self.assertEqual((reason, key), (quest_plan_base.TELEPORT_REASON + ":absorbed-power", "mAe"))
        # The row of the ledger: once, the reading board's counts.
        rows = [row for row in deciding.rows() if row["event"] == quest_supply_leave.LEAVE_EVENT]
        self.assertEqual(len(rows), 1, deciding.rows())
        row = rows[0]
        self.assertEqual((row["quest"], row["turn"], row["hp"], row["arm"], row["healing"], row["phase"]),
                         (QUEST, FIRST_GONE, 839, quest_supply_leave.ARM_INSTANT_DEATH, 0,
                          CASE["navigator"]["sweep_stage"]))
        self.assertGreater(row["teleports"], quest_supply_leave.LEAVE_TELEPORT_RESERVE)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the quiet recorded board is shown again some turns later, the Recall counting down
    def test_a_carried_unseen_hit_costs_one_teleport_not_one_a_board(self):
        deciding = Deciding(self)
        for turn in (ONE_LEFT, LAST_HEALING, FIRST_GONE):
            _snapshot, reason, _key = deciding.decide(BOARDS[turn])
        self.assertEqual(reason, quest_supply_leave.RECALL_REASON)
        reasons = []
        for later in (0, 5, 10):
            board = _recalling(BOARDS[QUIET])
            board["turn"] += later
            deciding.policy._unseen_hit_pending_floor = (
                deciding.policy._unviable_quest_floor if later == 0
                else deciding.policy._unseen_hit_pending_floor)
            reasons.append(deciding.decide(board)[1])
        self.assertEqual(reasons, [quest_plan_base.TELEPORT_REASON + ":absorbed-power",
                                   quest_supply_leave.REST_REASON, quest_supply_leave.REST_REASON])

    def test_the_healing_the_leave_counts_is_the_plans(self):
        healing = [item for item in BOARDS[ONE_LEFT]["inventory"]
                   if item["tval"] == 75 and item["sval"] == SV_POTION_HEALING]
        self.assertEqual(sum(item["count"] for item in healing), 1)


if __name__ == "__main__":
    unittest.main()
