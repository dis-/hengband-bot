"""n1-b life-423's death on Angband 90F to せっかくだから『コンバット越前』 (supervisor 2026-11-29).

n1-b life-423 (Klackon Magic-Eater CL42, HP 757, speed +4 permanent and +10 hasted = 124, worn
shard resistance) explored a 90F floor.  The monster (race 873: L85, speed +60, 20d100 FORCE_MAXHP,
alertness 0, 1_IN_2 ROCKET / HEAL / BLINK / INVULNER, GOOD, MonraceDefinitions.jsonc) is outside
Detect Evil's reach (GOOD) and was first known by telepathy at 16 cells on 8970685 (the telepathy's
20, monster-update.cpp:433 and gamevalue.h:19), awake.  Its rocket is min(hp/4, 800) = 500
(mspell-damage-calculator.cpp:81-83), 250 through the shard resistance.

Two answers, asked on the recorded boards through ``choose_key`` and the tiers:

* the sensed T1: from contact the free fight takes 1431 against HP 757 and the supply plan is past
  the projection's cost cap (tier None, skipped "cost", no bounds); ``cannot_win`` read only the
  bounds, so the monster was no sensed T1 for the *Destruction* and its approach.
* the reaction: at HP 507 after the first rocket (8970693, stunned) the 50F+ teleport's 即死 sum
  read 500 (2 actions by ``_monster_actions``' cap), under 507, so the teleport was refused and
  Word of Recall read (``deep-teleport:recall``, 'rj'); three rockets landed before the player's
  next action.  At the p95 count of the game's energy law (3, action_count) the sum is 750: the
  Teleportation scroll is read.  The full-HP board before it (8970688, 750 < 757) keeps the
  emergency *Destruction* (the 11-14 rule's order).

Recorded (tests/extract_n1b_423_echizen_death_1129_fixture.py): the 90F boards from the arrival
(8970549) to the death board, the live decisions and the absorbed-power lists of the town-arrival
checkpoint.

DECLARED CONSTRUCTED:
* the absorbed-power lists are those of the town-arrival checkpoint (turn 8920721), with the
  absorbed Rod of Detection (全感知) all charging, as live had used it on the floors before (live
  cast Detect Evil on the floor's arrival, the rod row's fallback);
* the floor is replayed from a fresh production policy primed with its first board (partial
  state), each decision completed with the live key.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import action_count, deep_detection_rod, me_powers, threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-423-echizen-death-1129"
ECHIZEN = 873
FIRST, SENSED, FULL_HP, DEATH_BOARD = 8970549, 8970685, 8970688, 8970693
# The arrival's Detect Evil cast and the first explore step after the new-floor casts.
DETECT_EVIL_BOARD, EXPLORE_BOARD = 8970565, 8970576
ROD_OF_DETECTION = "全感知"


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1b423EchizenDeath1129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-90f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        for row in cls.lists["rod"][1]:
            if row["name"] == ROD_OF_DETECTION:
                row["charging"] = row["max"]

    def replay(self, asked):
        """The floor from its arrival to the board before ``asked``: (policy, the asked board,
        {turn: (reason, key)})."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous = {}, None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            if raw["turn"] == asked:
                return policy, board, decided
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            decided[raw["turn"]] = (policy.last_reason, key)
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def decide(self, policy, board):
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return policy.last_reason, key

    def test_after_the_first_rocket_the_teleport_scroll_is_read(self):
        policy, board, decided = self.replay(DEATH_BOARD)
        # The full-HP board keeps the emergency *Destruction* (as live; it failed, 4%).
        self.assertEqual(decided[FULL_HP], ("emergency:destruction:absorbed-power", "mA3"))
        self.assertEqual(board.player.hp, 507)
        self.assertTrue(board.player.stunned)
        self.assertEqual(self.live[DEATH_BOARD], ("deep-teleport:recall", "rj"))
        reason, key = self.decide(policy, board)
        self.assertEqual((reason, key), ("emergency:teleport", "ri"))
        self.assertEqual(next(item for item in board.inventory if item.slot == "i").name[:6], "テレポートの")

    def test_the_sensed_rocketeer_is_a_t1(self):
        policy, board, _decided = self.replay(SENSED)
        echizen = [monster for monster in board.detected_monsters if monster.race_id == ECHIZEN]
        self.assertEqual(len(echizen), 1)
        self.assertFalse(echizen[0].asleep)
        # With the cap's action count (before action_count, 2026-11-29) the supply plan is past the
        # projection's cost cap: tier None, skipped "cost", no bounds; cannot_win reads the exact
        # free incoming.
        with mock.patch.object(action_count, "p95_by_energy", return_value=0):
            reading = threat_tiers.assess(policy, board, echizen, contact=True)
        self.assertEqual((reading.tier, reading.skipped, reading.free_incoming_bounds), (None, "cost", None))
        self.assertGreaterEqual(reading.free_incoming, board.player.hp)
        self.assertTrue(threat_tiers.cannot_win(reading, board.player.hp))
        # With the p95 count it cannot be won against either.
        self.assertTrue(threat_tiers.cannot_win(
            threat_tiers.assess(policy, board, echizen, contact=True), board.player.hp))
        self.assertIn(ECHIZEN, [monster.race_id for monster in threat_tiers._sensed_strong(policy, board)[1]])


    def test_no_step_before_every_monster_is_detected(self):
        """Supervisor 2026-11-29: the arrival's Detect Evil (the absorbed rod charging) shows no GOOD
        monster; the first step of the floor waits for the rod's real recharge (deep_detection_rod),
        as live explored ('explore', '4')."""
        policy, board, decided = self.replay(EXPLORE_BOARD)
        self.assertEqual(decided[DETECT_EVIL_BOARD], ("me-power:new-floor:detect-evil", "mAp"))
        self.assertEqual(self.live[EXPLORE_BOARD], ("explore", "4"))
        self.assertTrue(me_powers.all_monster_detection_due(policy, board))
        self.assertEqual(self.decide(policy, board),
                         (deep_detection_rod.WAIT_REASON, f"R{deep_detection_rod.WAIT_PLAYER_TURNS}\r"))
        # The rod ready (its list shows a use), me_powers casts it in place of the step.
        policy._me_device_lists["rod"] = (board.turn, tuple(
            {**row, "charging": 0} if row["name"] == ROD_OF_DETECTION else row
            for row in policy._me_device_lists["rod"][1]))
        reason, key = self.decide(policy, board)
        self.assertIn("deep-monsters-undetected:detect-all", reason)


class ActionCountTest(unittest.TestCase):
    def test_the_p95_count_of_the_game_energy_law(self):
        # +60 (47 energy) against +14 (24): the old cap (floor + 1) said 2, the draws give 3 at p95,
        # and the one count reads it since 2026-11-29.
        self.assertEqual(47 // 24 + 1, 2)
        self.assertEqual(HengbotPolicy._monster_actions(170, 124, 1), 3)
        self.assertEqual(action_count.p95(HengbotPolicy, 170, 124), 3)
        # Equal speeds: the cap's 2 is the p95 too.
        self.assertEqual(action_count.p95(HengbotPolicy, 120, 120), 2)
        self.assertEqual(HengbotPolicy._monster_actions(120, 120, 1), 2)


if __name__ == "__main__":
    unittest.main()
