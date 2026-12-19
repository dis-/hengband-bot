"""n1-b life-463: a T1 seen once is remembered below 50F, and its danger is read by the rest, the
Recall wait in place and the countdown's teleport (supervisor 2026-12-20, t1_spell_range
``remembered_danger``, remembered_t1_wait, recall_wait_teleport ``withheld``).

Recorded (tests/extract_n1b_463_remembered_t1_wait_1220_fixture.py,
``n1b-463-remembered-t1-wait-1220``): n1-b life-463 (Golem Magic-Eater, Lv36, max HP 541, no
telepathy), Angband 49F, 2026-12-20 05:29 on bot-2efc0b0a6.  After a flee scroll (3148327) the
absorbed Detect Evil (3148334) showed 『ウートガルザ・ロキ』 (race 683, BR_COLD: min(4000 / 3, 1600)
= 1333, 445 through the cold resistance) asleep at (15,27), 8 cells (the game's distance) from
the player at (8,24), with its giants; the detection lasts one board.  On 3148341 (HP 390) the bot rested there
(``rest``), then read Recall (3148591) and waited the countdown out near the group
(``return:wait-recall`` from 3148654 at (5,27)); every board of the countdown had
``recall-wait-teleport:withheld``; the character died after the unseen Loke's breath.

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``), the staff absorption record and the absorbed
  powers' landed uses of the floor (``_me_power_floor``) are the capture's policy-state.json
  (05:29:47, its floor memory at 3148323, before the asked boards); the boards carry none;
* each board after a posted key carries ``_completed_operation_owner`` (the executor's completion
  of the previous decision, as tests/test_deep_leave_narrow_1210_recorded.py), named with the
  replayed reason when the replayed key is the live one, so the absorbed casts settle;
* the skill experience is primed as tests/test_n1c_243_recall_wait_unseen_sum_1219_recorded.py
  does;
* ``test_rest_kept_when_the_danger_is_under_the_hp`` raises the HP of the rest board to 460 (the
  bot's reading of Loke's danger there is under it, and 460 is under the rest's 90% line);
* ``test_deep_floor_recall_wait_not_withheld`` reads the boards as 50F (every board's level).
The recorded boards are otherwise replayed unchanged, each decision posting the live key.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from unittest import mock

from hengbot import me_powers, me_staff_sequence, recall_wait_teleport, remembered_t1_wait, t1_spell_range
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from hengbot.policy_constants import REST_MACRO, WAIT_KEY
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-463-remembered-t1-wait-1220" / "boards.json.xz"
DETECTED = 3148338      # the Detect Evil's board: Loke shown asleep at (15,27)
REST = 3148341          # live ``rest`` at (8,24), HP 390
RECALL_SEEK = 3148595   # live ``return:seek-loot`` while Recall counts down, HP 471
WAIT = 3148654          # live ``return:wait-recall`` '5' at (5,27), HP 402
LOKE = 683
MAX_HP = 541
LEAVES = (remembered_t1_wait.STEP_REASON, remembered_t1_wait.TELEPORT_REASON)


def _remembered_loke(policy, snapshot):
    return next(monster for monster in t1_spell_range.remembered(policy, snapshot) if monster.race_id == LOKE)


class RememberedT1Wait463Test(unittest.TestCase):
    payload = None

    @classmethod
    def setUpClass(cls):
        if cls.payload is None:
            cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
        cls.live = {row["turn"]: row for row in cls.payload["decisions"]}

    def _floor_memory(self, floor_key, first_turn):
        uses = [me_powers.Use(served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                              position=Position(y=use["position"][0], x=use["position"][1]),
                              turn=use["turn"], reason=use["reason"], key=use["key"])
                for use in self.payload["me_power_floor"]["uses"] if use["turn"] < first_turn]
        return me_powers.FloorMemory(floor=floor_key, turn=first_turn, uses=uses)

    def replay(self, until, change=None):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor's completion of the previous decision (_completed_operation_owner) added to each board
        """The recorded boards up to game turn ``until``, one fresh policy, the live key posted
        after each decision (``change(raw)`` applied to every board first).  (key, reason,
        snapshot, policy) of the last."""
        boards = [copy.deepcopy(raw) for raw in self.payload["boards"] if raw["turn"] <= until]
        decisions = self.payload["decisions"][:len(boards)]
        policy = HengbotPolicy(monrace_knowledge=dict(self.races), dungeon_knowledge=dict(self.dungeons))
        if change is not None:
            for raw in boards:
                change(raw)
        first = parse_snapshot(copy.deepcopy(boards[0]), self.races)
        policy.prime(first)
        me_staff_sequence.state(policy).absorbed = dict(self.payload["absorbed"])
        setattr(policy, me_powers.MEMORY, self._floor_memory(first.floor_key, first.turn))
        answer, previous = None, None
        for count, (raw, live) in enumerate(zip(boards, decisions)):
            self.assertEqual(live["turn"], raw["turn"])
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            skill(policy, raw)
            snapshot = parse_snapshot(raw, self.races)
            policy._me_device_lists = {kind: (snapshot.turn, tuple(rows))
                                       for kind, (_turn, rows) in self.payload["me_device_lists"].items()}
            with contextlib.redirect_stdout(io.StringIO()):
                key = str(policy.choose_key(snapshot))
            answer = (key, policy.last_reason, snapshot, policy)
            if raw["turn"] >= until:
                break
            live_key = live["key"]
            previous = None
            if live_key:
                previous = policy.last_reason if key == live_key else live["reason"]
                policy.confirm_key_posted(live_key)
        return answer

    # the record -----------------------------------------------------------------------------
    def test_the_record(self):
        self.assertEqual((self.live[REST]["reason"], self.live[REST]["key"]), ("rest", REST_MACRO))
        self.assertEqual((self.live[WAIT]["reason"], self.live[WAIT]["key"]), ("return:wait-recall", WAIT_KEY))
        boards = {raw["turn"]: raw for raw in self.payload["boards"]}
        shown = [monster for monster in boards[DETECTED]["detected_monsters"] if monster["race_id"] == LOKE]
        self.assertEqual([(monster["y"], monster["x"], monster["asleep"]) for monster in shown], [(15, 27, True)])
        self.assertFalse(any(monster["race_id"] == LOKE for monster in boards[REST]["detected_monsters"]))
        rest = parse_snapshot(copy.deepcopy(boards[REST]), self.races)
        self.assertEqual((rest.dungeon_level, rest.player.max_hp, rest.player.hp), (49, MAX_HP, 390))
        self.assertEqual(game_distance(rest.player.position, Position(15, 27)), 8)
        # The game's breath (mspell-damage-calculator.cpp:95-100) and the cold resistance's third.
        self.assertEqual((min(4000 // 3, 1600) + 2) // 3, 445)

    # the rest ----------------------------------------------------------------------------------
    def test_rest_board_leaves_lokes_range(self):
        """3148341 (HP 390): Loke, remembered from the detection board, reaches the HP at the
        player's cell; no known cell outside its range is reachable from the room, so the rest is
        replaced by the self-teleport (the absorbed Teleportation first).  Unfixed: ``rest``."""
        key, reason, snapshot, policy = self.replay(REST)
        # Shown asleep, read awake since: the player stands within its sensing (vision 30), where
        # the game lowers its sleep (t1_spell_range ``sleep_holds``); asleep it would count too.
        loke = _remembered_loke(policy, snapshot)
        self.assertFalse(loke.asleep)
        self.assertGreaterEqual(t1_spell_range.remembered_danger(policy, snapshot), snapshot.player.hp)
        self.assertIn(snapshot.player.position, t1_spell_range.remembered_zone(policy, snapshot))
        self.assertTrue(reason.startswith(LEAVES), (reason, key))
        self.assertNotEqual(key, REST_MACRO)
        self.assertEqual(reason, "remembered-t1:teleport:absorbed-power", key)

    def test_without_the_guard_the_rest_is_sent(self):
        with mock.patch.object(remembered_t1_wait, "after_ladder", lambda _policy, _snapshot, key: key):
            key, reason, _snapshot, _policy = self.replay(REST)
        self.assertEqual((reason, key), ("rest", REST_MACRO))

    def test_without_the_memory_below_50f_the_rest_is_sent(self):
        """The 50F condition on the memory's write (main's ``_remember_t1``): nothing is remembered
        and the rest is sent as live."""
        def deep_only(policy, snapshot, _write=t1_spell_range._remember_t1):
            return _write(policy, snapshot) if t1_spell_range.deep_rules_apply(policy, snapshot) else []
        with mock.patch.object(t1_spell_range, "_remember_t1", deep_only):
            key, reason, snapshot, policy = self.replay(REST)
        self.assertEqual(t1_spell_range.remembered(policy, snapshot), [])
        self.assertEqual((reason, key), ("rest", REST_MACRO))

    def test_rest_kept_when_the_danger_is_under_the_hp(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the HP of the rest board raised to 460
        """The control: with HP 460 on the rest board Loke's danger there is under the HP, and the
        rest is sent as live."""
        def healthier(raw):
            if raw["turn"] == REST:
                raw["player"]["hp"] = 460
        key, reason, snapshot, policy = self.replay(REST, healthier)
        self.assertLess(t1_spell_range.remembered_danger(policy, snapshot), 460)
        self.assertEqual((reason, key), ("rest", REST_MACRO))

    # the Recall wait ---------------------------------------------------------------------------
    def test_recall_wait_teleport_not_withheld(self):
        """3148654 (HP 402, Recall counting down): the remembered Loke reaches the HP here, so the
        countdown's teleport is not withheld (live: withheld on every board), and the wait in place
        is replaced by it (no known cell out of range).  Unfixed: ``return:wait-recall`` '5'."""
        key, reason, snapshot, policy = self.replay(WAIT)
        self.assertTrue(snapshot.player.recalling)
        self.assertGreaterEqual(t1_spell_range.remembered_danger(policy, snapshot), snapshot.player.hp)
        self.assertFalse(recall_wait_teleport.withheld(policy, snapshot))
        self.assertEqual(recall_wait_teleport.report(policy),
                         {"branch": recall_wait_teleport.REMEMBERED_BRANCH, "turn": WAIT})
        self.assertEqual(reason, "remembered-t1:teleport:absorbed-power", key)

    def test_without_the_remembered_danger_the_teleport_is_withheld(self):
        with mock.patch.object(t1_spell_range, "remembered_danger", return_value=0):
            key, reason, snapshot, policy = self.replay(WAIT)
            self.assertTrue(recall_wait_teleport.withheld(policy, snapshot))
        self.assertEqual((reason, key), ("return:wait-recall", WAIT_KEY))

    def test_recall_seek_under_the_hp_stays_withheld(self):
        """The control: 3148595 (HP 471): Loke's danger at the player's cell is under the HP, the
        teleport stays withheld and the board is answered as live (``return:seek-loot``)."""
        key, reason, snapshot, policy = self.replay(RECALL_SEEK)
        danger = t1_spell_range.remembered_danger(policy, snapshot)
        self.assertGreater(danger, 0)
        self.assertLess(danger, snapshot.player.hp)
        self.assertTrue(recall_wait_teleport.withheld(policy, snapshot))
        self.assertEqual((reason, key), (self.live[RECALL_SEEK]["reason"], self.live[RECALL_SEEK]["key"]))

    # 50F+ ----------------------------------------------------------------------------------------
    def test_deep_floor_recall_wait_not_withheld(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: every board's dungeon level set to 50
        """The same boards read as 50F: the recall wait reads the remembered Loke there too
        (withheld False on 3148654), while the wait's own guard (below 50F only) does not act;
        with the remembered danger taken away it is withheld as on main."""
        def deep(raw):
            raw["floor"]["level"] = 50
        _key, reason, snapshot, policy = self.replay(WAIT, deep)
        self.assertEqual(snapshot.dungeon_level, 50)
        self.assertTrue(t1_spell_range.deep_rules_apply(policy, snapshot))
        self.assertGreaterEqual(t1_spell_range.remembered_danger(policy, snapshot), snapshot.player.hp)
        self.assertFalse(recall_wait_teleport.withheld(policy, snapshot))
        self.assertFalse(reason.startswith(LEAVES), reason)
        with mock.patch.object(t1_spell_range, "remembered_danger", return_value=0):
            _key, _reason, snapshot, policy = self.replay(WAIT, deep)
            self.assertTrue(recall_wait_teleport.withheld(policy, snapshot))


if __name__ == "__main__":
    unittest.main()
