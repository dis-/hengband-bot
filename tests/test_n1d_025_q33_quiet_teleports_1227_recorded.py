"""Quest 33 on n1-d life-025 (2026-12-27, the death at 13:27:09): 85 absorbed teleports after the last
Potion of Healing, a charged absorbed Rod of Recall unread.

Healing was gone at turn 6808933 and the Recall scrolls at 6808889.  From the first 即死 board after
that (6813787, HP 758/1078, 54 hostiles in view) every escape was one more absorbed Teleportation, 38 of
the 85 on landings where the three-turn prediction read 0; the staff held one charge at the end.

Now (supervisor 2026-12-27):

* A: the absorbed Rod of Recall is a dungeon's Recall, the last of policy ``_recall_in_hand``'s four
  (relocation_means ``absorbed_recall``), so the 即死 board's leave (quest_supply_leave) reads it;
* B: below the low-HP walk line a board on which nothing acts on the player is rested on, or its planned
  step taken (policy ``_low_hp_walk_gate``), not teleported from; and the absorbed Teleportation's landing
  ends the unseen hit it left behind, as a scroll's does (policy_observation, owner 2026-10-03).

Recorded: tests/fixtures/n1d-025-q33-quiet-teleports-1227
(tests/extract_n1d_025_q33_quiet_teleports_1227_fixture.py).

DECLARED CONSTRUCTED: the boards are the recorded ones; the policy is a fresh production one with the
quest navigator and the absorbed-device lists of the death's capture, dated one game turn before the
first board (tests/test_n1e_027_q33_healing_gone_leave_1226_recorded.py does the same).  The rod list was
shown at 6818207: 帰還 7 of 7 ready, 96%.
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import (
    deep_floor_checkpoint, deep_teleport, destruction_use, me_absorbed_substitutes, me_capability,
    me_device_attacks, me_powers, no_ac_recall, once_quest_recall,
    quest_attempt_ledger, quest_plan_base, quest_supply_leave, relocation_means, threat_escape,
    threat_projection, threat_tiers,
)
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import DIRECTION_KEYS, REST_MACRO
from tests.support.recorded import _policy
from tests.test_n1e_021_q33_walled_firing_1220_recorded import MONRACE, _restore

FIXTURE = (Path(__file__).with_name("fixtures") / "n1d-025-q33-quiet-teleports-1227" / "case.json.xz")
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
QUEST = 33
BOARDS = {raw["turn"]: raw for raw in CASE["boards"]}
RECORDED = {row["turn"]: (row["reason"], row["key"]) for row in reversed(CASE["decisions"])}
SUFFIX = me_absorbed_substitutes.CAST_SUFFIX
FIRST_GONE = 6813787
RECALL_CAST = (quest_supply_leave.RECALL_REASON + SUFFIX, "mCd")
SCROLL, RECALL_SVAL, HEALING_SVAL, POTION = 70, 11, 37, 75


class Deciding:
    """DECLARED CONSTRUCTED: the restored policy of the module docstring."""

    def __init__(self, test: unittest.TestCase, recall=None):
        directory = tempfile.TemporaryDirectory()
        test.addCleanup(directory.cleanup)
        self.policy = _policy(Path(directory.name), MONRACE)
        self.ledger = Path(directory.name) / quest_attempt_ledger.FILE_NAME
        setattr(self.policy, quest_attempt_ledger.PATH, self.ledger)
        self.recall = recall  # the 帰還 row's changes; False: no such row
        self.first = True

    def _lists(self, turn):
        lists = {}
        for kind, (_shown, rows) in CASE["me_device_lists"].items():
            if kind == "rod" and self.recall is not None:
                rows = [row if row["name"] != "帰還" else {**row, **(self.recall or {})}
                        for row in rows if row["name"] != "帰還" or self.recall is not False]
            lists[kind] = (turn, tuple(rows))
        return lists

    def observe(self, raw):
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
            policy._me_device_lists = self._lists(snapshot.turn - 1)
        return snapshot

    def decide(self, raw):
        snapshot = self.observe(raw)
        # The turn-free re-read of a list a cast made stale is no part of these decisions.
        setattr(self.policy, me_device_attacks.STALE, frozenset())
        key = str(self.policy.choose_key(snapshot))
        self.policy.confirm_key_posted(key)
        return snapshot, self.policy.last_reason, key

    def rows(self):
        if not self.ledger.exists():
            return []
        return [json.loads(line) for line in self.ledger.read_text(encoding="utf-8").splitlines()]


class TheAbsorbedRecallTest(unittest.TestCase):

    def test_the_first_board_with_the_healing_gone_casts_recall(self):
        self.assertEqual(RECORDED[FIRST_GONE], ("quest-strategy:summoned-teleport" + SUFFIX, "mAe"))
        deciding = Deciding(self)
        snapshot, reason, key = deciding.decide(BOARDS[FIRST_GONE])
        self.assertTrue(threat_tiers.instant_death(deciding.policy, snapshot).holds)
        self.assertFalse([item for item in snapshot.inventory if item.is_recall_scroll or item.is_recall_rod])
        self.assertEqual((reason, key), RECALL_CAST)
        self.assertEqual(deciding.policy._unviable_quest_floor, snapshot.floor_key)
        self.assertIn("rod", me_device_attacks.stale_kinds(deciding.policy))
        # Until the list is shown again no second cast is offered: a second one would call Recall off.
        self.assertIsNone(deciding.policy._recall_in_hand(snapshot))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the life never cast the rod; the next recorded board is shown with the Recall counting down
    def test_the_leave_is_recorded_and_the_next_decision_reads_the_rungs_own_name(self):
        deciding = Deciding(self)
        deciding.decide(BOARDS[FIRST_GONE])
        raw = copy.deepcopy(BOARDS[6813790])
        raw["player"]["recalling"] = True
        snapshot = deciding.observe(raw)
        self.assertEqual(deciding.policy.last_reason, RECALL_CAST[0])
        me_powers.drop_standing_label(deciding.policy)
        self.assertEqual(deciding.policy.last_reason, quest_supply_leave.RECALL_REASON)
        _snapshot, _reason, key = deciding.decide(raw)
        self.assertTrue(quest_supply_leave.counting_down(deciding.policy, snapshot))
        self.assertNotIn(key, ("mCd", "mAe"))
        self.assertEqual([(row["quest"], row["turn"], row["arm"], row["healing"])
                          for row in deciding.rows() if row["event"] == quest_supply_leave.LEAVE_EVENT],
                         [(QUEST, FIRST_GONE, quest_supply_leave.ARM_INSTANT_DEATH, 0)])

    # DECLARED CONSTRUCTED: the rod's row is changed (a charge short, below 80%, not absorbed)
    def test_a_rod_not_ready_or_not_reliable_is_no_recall(self):
        reliable = me_capability.RELIABLE_MIN_SUCCESS
        for change in ({"charging": 7}, {"success": reliable - 1, "fail": 101 - reliable}, False):
            with self.subTest(change=change):
                _snapshot, reason, key = Deciding(self, change).decide(BOARDS[FIRST_GONE])
                # A board without its history: the sweep's 即死 rung names the same teleport.
                self.assertEqual((reason, key), (quest_plan_base.TELEPORT_REASON + SUFFIX, "mAe"))
        _snapshot, reason, key = Deciding(
            self, {"success": reliable, "fail": 100 - reliable, "charging": 6}).decide(BOARDS[FIRST_GONE])
        self.assertEqual((reason, key), RECALL_CAST)

    # DECLARED CONSTRUCTED: a scroll is put into the recorded pack
    def test_a_carried_scroll_comes_first(self):
        raw = copy.deepcopy(BOARDS[FIRST_GONE])
        item = copy.deepcopy(next(item for item in raw["inventory"] if item["tval"] == SCROLL)) if any(
            item["tval"] == SCROLL for item in raw["inventory"]) else copy.deepcopy(raw["inventory"][0])
        item.update(slot=chr(ord("a") + len(raw["inventory"])), tval=SCROLL, sval=RECALL_SVAL,
                    name="帰還の詔の巻物", count=1, aware=True, known=True)
        raw["inventory"].append(item)
        _snapshot, reason, key = Deciding(self).decide(raw)
        self.assertEqual((reason, key), (quest_supply_leave.RECALL_REASON, "r" + item["slot"]))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded board is read as a surface board and as a blind and a confused player's
    def test_it_is_a_dungeons_recall_only_and_needs_the_command(self):
        deciding = Deciding(self)
        snapshot = deciding.observe(BOARDS[FIRST_GONE])
        self.assertIsNotNone(relocation_means.absorbed_recall(deciding.policy, snapshot))
        self.assertIn("recall", threat_escape.escape_means(
            deciding.policy, snapshot, list(snapshot.visible_monsters)))
        for change in ({"floor_key": (snapshot.floor_key[0], 0, 0)}, {"player": replace(snapshot.player, blind=True)},
                       {"player": replace(snapshot.player, confused=True)}):
            with self.subTest(change=list(change)):
                self.assertIsNone(relocation_means.absorbed_recall(deciding.policy, replace(snapshot, **change)))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the board is read as an ordinary floor, where these rungs ask for the Recall
    def test_every_rung_that_names_its_read_keeps_the_casts_suffix(self):
        """The label me_device_attacks_input answers the prompts for is the last thing written."""
        for name, rung, reason in (
                ("deep", lambda p, s: deep_teleport._recall_key(p, s, deep_teleport.RECALL_REASON),
                 deep_teleport.RECALL_REASON),
                ("breeder", destruction_use.breeder_comeback_recall_key,
                 destruction_use.BREEDER_COMEBACK_RECALL_REASON),
                ("no_ac", no_ac_recall.key, no_ac_recall.RECALL_REASON)):
            deciding = Deciding(self)
            snapshot = deciding.observe(BOARDS[FIRST_GONE])
            snapshot = replace(snapshot, floor_key=(*snapshot.floor_key[:2], 0))
            with self.subTest(name), mock.patch.object(no_ac_recall, "worn", return_value=True), \
                    mock.patch.object(threat_tiers, "acts_here", return_value=True), \
                    mock.patch.object(destruction_use, "comeback_races", return_value=frozenset({1})), \
                    mock.patch.object(deep_teleport, "allows", return_value=False):
                self.assertEqual(rung(deciding.policy, snapshot), "mCd")
                self.assertEqual(deciding.policy.last_reason, reason + SUFFIX)

    def test_the_stuck_exit_is_the_casts_too(self):
        deciding = Deciding(self)
        deciding.policy.last_reason = deep_teleport.STUCK_RECALL_REASON + SUFFIX
        self.assertEqual(deep_floor_checkpoint.stuck_exit(deciding.policy), deep_teleport.STUCK_RECALL_REASON)


class TheQuietBoardTest(unittest.TestCase):
    """Below the 60% walk line (policy ``_low_hp_walk_gate``); without the absorbed Rod of Recall
    where the board would leave by it."""

    def acting(self, snapshot):
        return [m for m in (*snapshot.visible_monsters, *snapshot.detected_monsters)
                if m.hostile and not m.asleep]

    def gated(self, raw, recall=False):
        """(what the gate was asked last, snapshot, policy, reason, key)."""
        deciding = Deciding(self, recall)
        gate, asked = deciding.policy._low_hp_walk_gate, []

        def spy(snapshot, key):
            asked.append((deciding.policy.last_reason, key))
            return gate(snapshot, key)

        with mock.patch.object(deciding.policy, "_low_hp_walk_gate", spy):
            snapshot, reason, key = deciding.decide(raw)
        self.assertTrue(asked)
        self.assertIn(asked[-1][1][:1], "12346789")
        return asked[-1], snapshot, deciding.policy, (reason, key)

    def test_a_landing_nothing_acts_on_is_rested_on(self):
        self.assertEqual(RECORDED[6818279], ("emergency:teleport" + SUFFIX, "mAe"))
        _planned, snapshot, policy, decision = self.gated(BOARDS[6818279])
        self.assertFalse(threat_projection.acts_on_player(policy, snapshot, self.acting(snapshot)))
        self.assertEqual(decision, ("rest", REST_MACRO))

    def test_where_no_rest_is_taken_the_planned_step_goes_on(self):
        """6818026, 6818028: a harmless ant in view.  6818276: nothing in view, a sensed awake monster
        that would end the rest (supervisor 2026-12-26)."""
        for turn, in_view in ((6818026, True), (6818028, True), (6818276, False)):
            with self.subTest(turn=turn):
                self.assertEqual(RECORDED[turn], ("emergency:teleport" + SUFFIX, "mAe"))
                planned, snapshot, policy, decision = self.gated(BOARDS[turn])
                self.assertEqual(any(m.hostile for m in snapshot.visible_monsters), in_view)
                if not in_view:
                    self.assertIsNotNone(policy._esp_threat_assess(snapshot)[0])
                self.assertEqual(decision, planned)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded ant is put beside the player, asleep, and the gate asked with the recorded board's planned step
    def test_a_sleeper_beside_the_player_is_passed_by(self):
        (reason, key), snapshot, policy, _decision = self.gated(BOARDS[6818026])
        here = snapshot.player.position
        dy, dx = {name: step for step, name in DIRECTION_KEYS.items()}[key[:1]]
        beside = Position(here.y - dy, here.x - dx)
        snapshot = replace(snapshot, visible_monsters=list(
            replace(m, position=beside, asleep=True) if m.hostile else m for m in snapshot.visible_monsters))
        self.assertTrue(any(m.hostile and m.asleep for m in snapshot.visible_monsters))
        policy.last_reason = reason
        self.assertEqual((policy._low_hp_walk_gate(snapshot, key), policy.last_reason), (key, reason))

    def test_no_recall_is_read_on_it(self):
        (reason, key), snapshot, policy, _decision = self.gated(BOARDS[6818026])
        policy.last_reason = reason
        with mock.patch.object(once_quest_recall, "read_key", return_value="rz"):
            self.assertEqual(policy._low_hp_walk_gate(snapshot, key), key)

    # DECLARED CONSTRUCTED: the predicted damage, the unseen hit or the monster no step outruns is given to the recorded quiet board
    def test_a_threatened_board_still_teleports(self):
        for name, patched in (
                ("damage", mock.patch.object(HengbotPolicy, "threat_prediction",
                                             side_effect=HengbotPolicy.threat_prediction, autospec=True)),
                ("unseen", mock.patch.object(once_quest_recall, "_hit_by_unseen", return_value=True)),
                ("outrun", mock.patch.object(HengbotPolicy, "_low_hp_step_cannot_outrun", return_value=True))):
            with self.subTest(name), patched as spy:
                if name == "damage":
                    real = spy.side_effect
                    spy.side_effect = lambda *args, **kwargs: {
                        **real(*args, **kwargs), "operational_total": 1}
                _snapshot, reason, key = Deciding(self, False).decide(BOARDS[6818026])
                self.assertEqual((reason, key), RECORDED[6818026])

    # DECLARED CONSTRUCTED: a Potion of Healing is put into the recorded pack
    def test_a_healing_potion_is_drunk_first(self):
        raw = copy.deepcopy(BOARDS[6818026])
        item = copy.deepcopy(next(item for item in raw["inventory"] if item["tval"] == POTION))
        item.update(slot=chr(ord("a") + len(raw["inventory"])), sval=HEALING_SVAL, name="体力回復の薬",
                    count=5, aware=True, known=True)
        raw["inventory"].append(item)
        _snapshot, _reason, key = Deciding(self, False).decide(raw)
        self.assertEqual(key, "q" + item["slot"])


class TheAbsorbedLandingTest(unittest.TestCase):
    """The 14 ``sweep-teleport`` casts of 6814569-6814756 on landings nothing acted on: an unseen hit of an
    earlier board (``_unseen_hit_pending_floor``, still set in the death's capture) made every landing read
    as under attack, so ``quiet_rest_key`` stood aside."""

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the landing board's messages are given (none, or the failed cast's)
    def landing(self, messages=()):
        """6814576 with the hit carried, its teleport posted, then the landing 6814578."""
        deciding = Deciding(self, False)
        deciding.observe(BOARDS[6814576])
        observed = deciding.policy._observe

        def carried(snapshot, *args, **kwargs):
            result = observed(snapshot, *args, **kwargs)
            if snapshot.turn == 6814576:
                deciding.policy._unseen_hit_pending_floor = snapshot.floor_key
            return result

        with mock.patch.object(deciding.policy, "_observe", carried):
            snapshot, reason, key = deciding.decide(BOARDS[6814576])
            self.assertEqual((reason, key), RECORDED[6814576])
            self.assertEqual(deciding.policy._unseen_hit_pending_floor, snapshot.floor_key)
            raw = copy.deepcopy(BOARDS[6814578])
            raw["messages"] = list(messages)
            _snapshot, reason, key = deciding.decide(raw)
        return deciding.policy, reason, key

    def test_the_landing_ends_the_hit_it_left_behind(self):
        self.assertEqual(RECORDED[6814578], ("quest-strategy:sweep-teleport" + SUFFIX, "mAe"))
        policy, reason, key = self.landing()
        self.assertIsNone(policy._unseen_hit_pending_floor)
        self.assertEqual((reason, key), ("rest", REST_MACRO))

    def test_a_failed_cast_left_nothing(self):
        policy, _reason, _key = self.landing(["呪文をうまく唱えられなかった！"])
        self.assertIsNotNone(policy._unseen_hit_pending_floor)


if __name__ == "__main__":
    unittest.main()
