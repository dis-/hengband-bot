"""50F+: one answer for "I cannot move on", and one failed *Destruction* cast abandons no floor.

n1-c life-227 (Zombie Magic-Eater Lv 41-42, Angband 50-90F, 2026-11-30 23:01 - 2026-12-01 00:21)
made 37.6 town round trips an hour; of its 49 Recall reads, 10 were ``stuck:recall-escape``, 4
``livelock:recall-escape`` and 10 ``deep-teleport:recall``.

1. ``stuck:recall-escape`` is the idle ladder's last Recall (policy ``_town_idle_key``) and
   ``livelock:recall-escape`` the navigation livelock's valve (policy_navigation
   ``_navigation_livelock_key``).  On 50F+ off the 即死 board the stuck escape answers the same
   question through deep_teleport ``stuck_key`` (owner 2026-11-15 「岩石溶解で掘る・だめなら帰還」:
   the walk to a known stair or frontier, Stone to Mud, Recall last); these two read Recall at
   once.  Both now ask ``stuck_key`` first (the valve once per floor visit, ``livelock_key``).
   On the stuck boards the walks are vetoed by t1_spell_range's zone (the cells within 18 of a T1
   shown on the floor visit, read as able to cast once it is not shown): on 87F 23:46 Stone to Mud
   gets out; on 90F 23:56 and 84F 00:02 nothing did, and ``stuck_key``'s own Recall was read
   (2026-12-05: the player stands inside the zone there, so it walks off it first,
   deep_t1_verdict ``zone_exit_step``).
2. ``deep-teleport:recall`` came on 8 of 10 boards right after 「呪文をうまく唱えられなかった！」: the
   failed use left the asking rung's fallback (the teleport), which deep_teleport replaced by
   Recall.  The use is now asked again there (destruction_use ``retry_key``) while its scene and
   means hold, up to me_powers ``FAILURES_PER_PLACE`` failures in a row.
3. A return begun with no trigger recorded the previous return's (``quest-unviable`` long after the
   quest); it now records its own reason (return_start ``settle``).

Recorded (tests/fixtures/deep-stuck-one-answer-1201.json.gz, see
tests/extract_deep_stuck_one_answer_1201_fixture.py): the player-turn boards of each case's floor
(the 00:16 livelock: its last 60) to two past the recorded board.  Each case replays its boards
through the real ``choose_key`` from a fresh policy.

DECLARED CONSTRUCTED:
- the absorbed power lists are n1-c life-216's (the capture has none);
- the replay's previous key counts as taken (``_completed_operation_owner`` its reason), so the
  absorbed detections settle as the live ones did;
- a Recall the replay reads before the recorded board is undone on the next board that does not
  show it counting down (the live process read none there);
- the livelock boards: the valve's trip (``_nav_exhausted``) is set on the recorded board (the
  fresh replay counts no 400 stalled decisions, nor the live ping-pong escalation);
- the means-spent board empties the *Destruction* row; the bound board sets the failures in a row
  to ``FAILURES_PER_PLACE``; the 即死 board (tests/fixtures/escape-los-1114.jsonl.gz, n1-c life-207
  60F 7836533) carries a failed cast's fallback; the below-50F board turns deep_teleport
  ``applies`` off;
- ``without_verdict``: deep_t1_verdict (coordinator 2026-12-01) is asked nowhere on that replay;
- ``powered``: the powered *Destruction* (destruction_use ``_powered_ready``, owner 2026-12-12) is
  ready on one named board only, or on none.  The replay posts the live keys, so a replayed cast
  never flashes and the board after it is the asking rung's own fallback: with it ready on every
  board the floors diverge from their first board with a dangerous monster at 14-18 (87F 5911487
  クトゥルフの落とし子 at 17, 90F 6500623 the sleeping 巨大サイバーワイアーム天使悪魔リッチ at 18, 84F
  6646116 サイバー『レムス』 at 18, 84F 6150485 the シャウラス・ハンター pack at 14-18, 82F 6603892
  変幻の魔公 at 18) and never meet the recorded boards again.  The answers of sections 1 and 2 are
  those of the powered cast unready; ready on the recorded board alone it keeps them but on 90F
  23:56 (below).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
from dataclasses import replace
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, deep_teleport, destruction_use, me_powers, return_start, t1_spell_range
from hengbot.baseitem_knowledge import load_baseitem_costs
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.me_device_attacks import observe_lists
from hengbot.model import game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import NAV_ESCAPE_STEP_LIMIT
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "deep-stuck-one-answer-1201.json.gz"
LOS_FIXTURE = Path(__file__).with_name("fixtures") / "escape-los-1114.jsonl.gz"
LOS_SHA256 = "bd7a897acf9b3bb2a5f604dcc053cda87023989d3ec762d72f23f2a8e1fdbab3"
RECALLS = {"stuck:recall-escape", "livelock:recall-escape", deep_teleport.RECALL_REASON,
           deep_teleport.STUCK_RECALL_REASON}
RETRY = destruction_use.REASON + deep_teleport.DESTRUCTION_SUFFIX + ":absorbed-power"
FAILED = "呪文をうまく唱えられなかった！"
UNREADY = -1  # no board: the powered *Destruction* unready on the whole replay
READY = destruction_use._powered_ready


class DeepStuckOneAnswerRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def replay(self, name, *, at_target=None, after=0):
        """(policy, {turn: (reason, key)}, the recorded board) of case ``name``; ``at_target``
        edits the policy before the recorded board's decision."""
        case = self.data["cases"][name]
        target = case["target"]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = self.board(case["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger = ExplorationLedger(None)
        ledger.bind(first)
        policy._exploration_ledger = ledger
        policy.prime(first)
        policy._me_device_lists = {kind: (first.turn, tuple(dict(row) for row in rows))
                                   for kind, rows in self.data["device_lists"].items()}
        decided, previous, recorded = {}, None, None
        for raw in case["boards"]:
            if raw["turn"] > target + after:
                break
            raw = dict(raw)
            if previous is not None:
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(self.board(raw))
            if (raw["turn"] < target and policy._returning_to_town
                    and not board.player.recalling):
                # DECLARED CONSTRUCTED: the replay's own Recall was not read by the live process.
                policy._returning_to_town = False
                policy._note_return_end()
                policy._last_return_trigger = None
            if raw["turn"] == target:
                recorded = board
                if at_target is not None:
                    at_target(policy, board)
            key = policy.choose_key(board)
            decided[raw["turn"]] = (policy.last_reason, key)
            previous = policy.last_reason
        return policy, decided, recorded

    def powered(self, ready_at=UNREADY):
        """DECLARED CONSTRUCTED: the powered *Destruction* ready on board ``ready_at`` only."""
        patcher = mock.patch.object(destruction_use, "_powered_ready",
                                    lambda policy, snapshot: snapshot.turn == ready_at and READY(policy, snapshot))
        patcher.start()
        self.addCleanup(patcher.stop)

    def target(self, name):
        return self.data["cases"][name]["target"]

    # ------------------------------------------------------------ the record

    def test_the_record(self):
        expected = {"stuck-2346": "stuck:recall-escape", "stuck-2356": "stuck:recall-escape",
                    "stuck-0002": "stuck:recall-escape", "cast-2323": deep_teleport.RECALL_REASON,
                    "cast-2350": deep_teleport.RECALL_REASON, "cast-0000": deep_teleport.RECALL_REASON,
                    "livelock-0016": "livelock:recall-escape",
                    "livelock-0020": "livelock:recall-escape"}
        for name, reason in expected.items():
            case = self.data["cases"][name]
            self.assertEqual(case["recorded"], [reason], name)
            board = next(raw for raw in case["boards"] if raw["turn"] == case["target"])
            self.assertGreaterEqual(board["floor"]["level"], 50, name)
            self.assertEqual(board["player"]["hp"] * 10 // board["player"]["max_hp"] >= 9, True, name)
        for name in ("cast-2323", "cast-2350", "cast-0000"):
            boards = self.data["cases"][name]["boards"]
            self.assertTrue(any(FAILED in raw["messages"] for raw in boards
                                if raw["turn"] <= self.target(name)), name)

    # ------------------------------------------------------------ 1. the stuck boards

    def without_verdict(self):
        """DECLARED CONSTRUCTED: deep_t1_verdict (2026-12-01) asked nowhere on the replay, so the
        stuck escape alone answers as on the live floor."""
        patcher = mock.patch.object(deep_t1_verdict, "in_scope", lambda *args: False)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_the_stuck_board_melts_out_instead_of_recalling(self):
        self.without_verdict()
        self.powered()
        policy, decided, board = self.replay("stuck-2346")
        reason, key = decided[self.target("stuck-2346")]
        self.assertEqual(reason, deep_teleport.STUCK_MELT_REASON + deep_teleport.CAST_SUFFIX)
        self.assertNotIn(reason, RECALLS)
        self.assertTrue(deep_teleport.movement_refused(policy, board))
        self.assertFalse(policy._returning_to_town)

    def test_the_stuck_boards_inside_the_zone_walk_off_it(self):
        """Until 2026-12-05 these two read the one answer's Recall: stairs known, the zone vetoing
        every way to them.  The player stands inside the zone there, so the one answer walks off
        it first (deep_t1_verdict ``zone_exit_step``, tests/test_deep_zone_exit_1205_recorded.py)."""
        self.powered()
        for name in ("stuck-2356", "stuck-0002"):
            policy, decided, board = self.replay(name)
            reason, key = decided[self.target(name)]
            self.assertEqual(reason, deep_teleport.STUCK_WALK_REASON, name)
            self.assertNotIn(reason, RECALLS)
            self.assertTrue(policy._remembered_downstairs or policy._remembered_upstairs, name)
            self.assertTrue(getattr(policy, "_t1_spell_range_cells", None), name)
            found = t1_spell_range.threats(policy, board)
            self.assertGreaterEqual(
                t1_spell_range.danger_at(policy, board, board.player.position, found), board.player.hp, name)
            self.assertIsNotNone(deep_t1_verdict.zone_exit_step(policy, board), name)

    def test_without_the_walk_off_the_zone_the_stuck_boards_read_recall(self):
        """The revert: ``zone_exit_step`` answering None, the Recall of the live floor."""
        self.powered()
        with mock.patch.object(deep_t1_verdict, "zone_exit_step", lambda policy, snapshot: None):
            for name in ("stuck-2356", "stuck-0002"):
                _policy_, decided, _board = self.replay(name)
                reason, key = decided[self.target(name)]
                self.assertEqual(reason, deep_teleport.STUCK_RECALL_REASON, name)
                self.assertTrue(key.startswith("r"), name)

    def test_the_powered_cast_answers_the_zone_board(self):
        """Owner 2026-12-12 (「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる危険な
        モンスターを消す」): on 90F 23:56 the zone the player stands in is that of T1s within 14-18
        (the sleeping 巨大サイバーワイアーム天使悪魔リッチ, the awake 悪の魔術師『クリングゾール』 at 16),
        none within 13 and nothing spared within 22: with the powered *Destruction* ready on the
        recorded board it removes them in place of the walk off their zone."""
        name = "stuck-2356"
        self.powered(self.target(name))
        policy, decided, board = self.replay(name)
        self.assertEqual(decided[self.target(name)], ("emergency:destruction:powered", "UA3"))
        here = board.player.position
        shown = list(board.visible_monsters) + list(board.detected_monsters)
        distances = [game_distance(here, monster.position) for monster in shown
                     if destruction_use._alone_t1(policy, board, monster)]
        self.assertTrue(any(distance <= destruction_use.POWERED_RADIUS for distance in distances))
        self.assertFalse(any(distance <= destruction_use.GUARANTEED_RADIUS for distance in distances))

    def test_the_powered_cast_leaves_the_other_stuck_answers(self):
        """Ready on the recorded board alone, the powered *Destruction* replaces neither the melt-out
        (87F: no dangerous monster within 18), the walk off the zone (84F: its T1 not shown within
        18) nor the failed cast's retry (71F, 82F: the threat within 13, the sure cast's)."""
        for name, expected in (("stuck-0002", deep_teleport.STUCK_WALK_REASON),
                               ("cast-2323", RETRY), ("cast-0000", RETRY)):
            with self.subTest(name):
                self.powered(self.target(name))
                _policy_, decided, _board = self.replay(name)
                self.assertEqual(decided[self.target(name)][0], expected, name)
        self.without_verdict()
        self.powered(self.target("stuck-2346"))
        _policy_, decided, _board = self.replay("stuck-2346")
        self.assertEqual(decided[self.target("stuck-2346")][0],
                         deep_teleport.STUCK_MELT_REASON + deep_teleport.CAST_SUFFIX)

    def test_the_stuck_board_under_the_leave_verdict(self):
        # deep_t1_verdict (coordinator 2026-12-01): three awake クトゥルフの落とし子 (each 1088 >=
        # HP 763) and no walk to a *Destruction* cell: LEAVE, answered by the same stuck_key.  On
        # this replay the floor's walk and melt goals were spent on the boards before (its earlier
        # leaves), so its Recall is read.
        policy, decided, board = self.replay("stuck-2346")
        reason, _key = decided[self.target("stuck-2346")]
        self.assertEqual(deep_t1_verdict.report(policy, board)["kind"], deep_t1_verdict.LEAVE)
        self.assertIn(reason, {deep_teleport.STUCK_WALK_REASON, deep_teleport.STUCK_RECALL_REASON,
                               deep_teleport.STUCK_MELT_REASON + deep_teleport.CAST_SUFFIX})

    def test_below_50f_the_last_resort_is_unchanged(self):
        self.without_verdict()

        def shallow(policy, board):
            patcher = mock.patch.object(deep_teleport, "applies", lambda *args: False)
            patcher.start()
            self.addCleanup(patcher.stop)
        _policy_, decided, _board = self.replay("stuck-0002", at_target=shallow)
        self.assertEqual(decided[self.target("stuck-0002")][0], "stuck:recall-escape")

    # ------------------------------------------------------------ 1. the livelock valve

    def exhausted(self, policy, board):
        policy._nav_exhausted = True  # DECLARED CONSTRUCTED: the valve's trip

    def test_the_livelock_boards_walk_instead_of_recalling(self):
        for name in ("livelock-0016", "livelock-0020"):
            policy, decided, board = self.replay(name, at_target=self.exhausted)
            reason, key = decided[self.target(name)]
            self.assertEqual(reason, deep_teleport.STUCK_WALK_REASON, name)
            self.assertIn(key, "12346789", name)
            self.assertEqual(getattr(policy, deep_teleport.VALVE_MEMORY), (board.floor_key, False))

    def test_the_valve_still_ends_in_recall(self):
        def spent(policy, board):
            self.exhausted(policy, board)
            setattr(policy, deep_teleport.VALVE_MEMORY, (board.floor_key, True))
        _policy_, decided, _board = self.replay("livelock-0020", at_target=spent)
        self.assertEqual(decided[self.target("livelock-0020")][0], "livelock:recall-escape")

        def last(policy, board):
            self.exhausted(policy, board)
            policy._nav_escape_steps = deep_teleport.NAV_ESCAPE_STEP_LIMIT - 1 \
                if hasattr(deep_teleport, "NAV_ESCAPE_STEP_LIMIT") else 199
        _policy_, decided, _board = self.replay("livelock-0020", at_target=last)
        self.assertEqual(decided[self.target("livelock-0020")][0], "livelock:recall-escape")

        def own_oscillation(policy, board):
            self.exhausted(policy, board)
            policy.last_reason = deep_teleport.STUCK_WALK_REASON
        _policy_, decided, _board = self.replay("livelock-0020", at_target=own_oscillation)
        self.assertEqual(decided[self.target("livelock-0020")][0], "livelock:recall-escape")

    # ------------------------------------------------------------ 2. the failed cast

    def test_a_failed_cast_is_cast_again(self):
        self.powered()
        for name in ("cast-2323", "cast-2350", "cast-0000"):
            policy, decided, board = self.replay(name)
            reason, key = decided[self.target(name)]
            if name == "cast-2350":
                # 2026-12-04 (deep_t1_verdict ``walk_on``): under the verdict's move the detected
                # choke no longer steps the replay back three boards before (6150547-6150554);
                # the deep teleport's *Destruction* is cast there (6150551) and the target board
                # casts it again from the emergency rung: the same cast, the same key.
                self.assertEqual(decided[6150551], (RETRY, "mA3"), name)
                self.assertIn(reason, (RETRY, destruction_use.REASON + ":absorbed-power"), name)
            else:
                self.assertEqual(reason, RETRY, name)
            self.assertEqual(key, "mA3", name)
            self.assertFalse(deep_teleport.allows(policy, board), name)

    def test_the_spent_means_still_recalls(self):
        def empty(policy, board):
            lists = policy._me_device_lists
            turn, rows = lists["staff"]
            policy._me_device_lists = dict(lists, staff=(turn, tuple(
                dict(row, current=0) if row["name"] == "*破壊*" else row for row in rows)))
        policy, decided, board = self.replay("cast-2323", at_target=empty)
        reason, key = decided[self.target("cast-2323")]
        self.assertTrue(key.startswith("r"), reason)
        self.assertNotEqual(reason, RETRY)
        self.assertTrue(destruction_use.means_spent(policy, board))

    def test_the_failures_in_a_row_are_bounded(self):
        def failing(policy, board):
            # The earlier failures in a row; this board's settles the last one allowed.
            memory = getattr(policy, destruction_use.MEMORY)
            memory.failed_casts = (board.floor_key, me_powers.FAILURES_PER_PLACE - 1)
        _policy_, decided, _board = self.replay("cast-2323", at_target=failing)
        self.assertEqual(decided[self.target("cast-2323")][0], deep_teleport.RECALL_REASON)

    def test_the_instant_death_board_still_teleports(self):
        self.assertEqual(hashlib.sha256(LOS_FIXTURE.read_bytes()).hexdigest(), LOS_SHA256)
        with gzip.open(LOS_FIXTURE, "rt", encoding="utf-8") as stream:
            boards = [json.loads(line)["board"] for line in stream
                      if json.loads(line)["role"] == "1654"]
        costs = load_baseitem_costs(EDIT / "BaseitemDefinitions.jsonc")
        destruction = {"kind": "staff", "rows": [{"name": "*破壊*", "current": 6, "max": 9,
                                                  "fail": 5, "success": 95}]}
        policy = HengbotPolicy(monrace_knowledge=self.monrace, baseitem_costs=costs)
        policy._skill_exp_request_key = lambda snapshot: None
        with mock.patch.object(HengbotPolicy, "_missing_required_abilities",
                               lambda self, *args, **kwargs: frozenset()):
            for index, raw in enumerate(boards):
                snapshot = parse_snapshot(copy.deepcopy(raw), self.monrace)
                if index == 0:
                    observe_lists(policy, replace(snapshot, turn=snapshot.turn - 1,
                                                  magic_eater_power_list=destruction))
                if raw["turn"] == 7836533:
                    memory = destruction_use._memory(policy)
                    memory.failed_casts = (snapshot.floor_key, 1)
                    memory.fallback = snapshot.floor_key
                    memory.pending = None
                key = policy.choose_key(snapshot)
                if raw["turn"] == 7836533:
                    break
                if key:
                    policy.confirm_key_posted(key)
        self.assertTrue(deep_teleport.allows(policy, snapshot))
        self.assertEqual(policy.last_reason, "emergency:teleport")

    # ------------------------------------------------------------ 3. the trigger

    def test_the_return_records_its_own_trigger(self):
        def stale(policy, board):
            # The previous return's trigger, and the failures' bound so this board reads Recall.
            policy._last_return_trigger = "quest-unviable"
            memory = getattr(policy, destruction_use.MEMORY)
            memory.failed_casts = (board.floor_key, me_powers.FAILURES_PER_PLACE - 1)
        policy, decided, _board = self.replay("cast-2323", at_target=stale)
        self.assertEqual(decided[self.target("cast-2323")][0], deep_teleport.RECALL_REASON)
        self.assertTrue(policy._returning_to_town)
        self.assertEqual(policy._last_return_trigger, deep_teleport.RECALL_REASON)

    def test_a_named_trigger_is_kept(self):
        policy = HengbotPolicy(monrace_knowledge=self.monrace)
        policy._decision_sequence = 7
        return_start.set_trigger(policy, "next-depth-kit")
        return_start.start(policy)
        policy.last_reason = "return:recall"
        return_start.settle(policy)
        self.assertEqual(policy._last_return_trigger, "next-depth-kit")
        # A running return re-latched with no trigger keeps its own.
        policy._decision_sequence = 8
        return_start.start(policy)
        policy.last_reason = "return:wait-recall"
        return_start.settle(policy)
        self.assertEqual(policy._last_return_trigger, "next-depth-kit")


if __name__ == "__main__":
    unittest.main()
