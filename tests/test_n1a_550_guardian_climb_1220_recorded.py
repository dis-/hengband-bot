"""A dungeon pinned on its guardian floor is landed on only to climb at once (n1-a life-550, 2026-12-20).

n1-a life-550 (Amberite Chaos Warrior Lv48, max HP 1055) arrived in town at 10:05:06 with the Dark
cave saved on its 72F (Null the Living Void, T1), the Castle on its 65F (T1) and the Mountain on
its 50F (a guardian the kit cannot pass): every landing refused, and the town end's dive took the
conquered Orc cave 23F.  The Scroll of Reset Recall that sets such a depth (reset_recall, A(1)) is
a Black Market or floor find and was not carried.

Supervisor 2026-12-20 (n1a-550-unlock-1220 A(2)): the landing on such a guardian floor is admitted
only to climb at once (guardian_landing ``climb_landing``: the permanent max HP at least the
guardian's next-action p95 on the duel board; no carried scroll; no failed attempt this town
visit), as the town end's dive's last resort only (town_end_dive ``_pick``: an ordinary landing
that progresses first, a conquered last floor after), and while that planned attempt is in
progress (guardian_landing ``attempting``) the guardian floor is a climb floor (dive_floor ``climbing_floor``, guardian_landing
``climb_floor``: no guardian-kit-insufficient Recall out of it), and on the floor above the
reset-recall question is answered y (dive_floor ``observe_recall_reset``, guardian_landing
``reset_hold``; spells-world.cpp recall_player: asked when the saved depth is deeper than the
floor, outside a quest, with no Recall running).

Recorded (tests/extract_n1a_550_guardian_unlock_1220_fixture.py): the 10:05 arrival board with the
live policy's spell lists; the Dark cave 71F board before the bot's own Teleport Level (turn
12626213) and the 72F boards after it (12626216, 12626219).
"""
import tests  # noqa: F401 -- isolate runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from hengbot import dive_floor, guardian_landing, town_end_dive
from hengbot.model import parse_snapshot
from tests import test_n1a_550_guardian_unlock_1220_recorded as unlock

ANGBAND, CASTLE, DARK_CAVE, MOUNTAIN = unlock.ANGBAND, unlock.CASTLE, unlock.DARK_CAVE, unlock.MOUNTAIN
CASE, MONRACE, board = unlock.CASE, unlock.MONRACE, unlock.board

DARK = json.loads(lzma.decompress(
    (Path(__file__).with_name("fixtures") / "n1a-550-guardian-unlock-1220"
     / "dark-cave.json.xz").read_bytes()).decode("utf-8"))
RECALL_PROMPT_LEVEL = 71


class N1a550GuardianClimbTest(unittest.TestCase):
    # The arrival policy of the A(1) test (the board primed, the live spell lists set).
    policy = unlock.N1a550GuardianUnlockTest.policy

    def test_the_dark_cave_72f_is_the_climb_landing(self):
        policy = self.policy()
        snapshot = board()
        for dungeon_id in (DARK_CAVE, CASTLE, MOUNTAIN):
            info = policy._dungeon_knowledge[dungeon_id]
            self.assertTrue(guardian_landing.hp_covers_guardian(policy, snapshot, info))
        # No ordinary landing that progresses: the Orc cave 23F, a conquered last floor, is all.
        self.assertIsNone(policy._pick_alternate_dungeon(
            snapshot, max_entry_depth=89, prefer_deepest=True, refused_dungeon=ANGBAND,
            depth_floor=False, excluded=frozenset({3})))
        # The ordinary readers do not admit the climb landing; the dive's last resort does.
        self.assertFalse(policy._fallback_landing_allowed(snapshot, DARK_CAVE, 72, depth_floor=False))
        self.assertTrue(policy._fallback_landing_allowed(snapshot, DARK_CAVE, 72, depth_floor=False,
                                                         guardian_climb=True))
        # Before: the Orc cave 23F (the live pick).
        self.assertEqual(town_end_dive._pick(policy, snapshot, ANGBAND), (90, DARK_CAVE))
        self.assertFalse(policy._recall_destination_safe(snapshot, DARK_CAVE))
        with redirect_stdout(io.StringIO()):
            town_end_dive.key(policy, snapshot, ANGBAND)
        self.assertEqual(policy._target_dungeon_id, DARK_CAVE)
        self.assertTrue(guardian_landing.attempting(policy, DARK_CAVE))
        self.assertTrue(policy._recall_destination_safe(snapshot, DARK_CAVE))

    def test_an_ordinary_landing_is_taken_before_any_climb_landing(self):
        policy = self.policy()
        # DECLARED CONSTRUCTED: the Dark cave saved on 55F (as on 2026-12-18), an ordinary landing
        # shallower than the Castle's pinned 65F.
        snapshot = board()
        object.__setattr__(snapshot, "dungeon_recall_depths",
                           {**snapshot.dungeon_recall_depths, DARK_CAVE: 55})
        self.assertEqual(town_end_dive._pick(policy, snapshot, ANGBAND), (90, DARK_CAVE))
        self.assertFalse(town_end_dive.climb_landing_picked(policy, snapshot, DARK_CAVE))

    def test_below_the_guardians_p95_the_dungeon_is_skipped(self):
        policy = self.policy()
        raw = copy.deepcopy(CASE["board"])
        # DECLARED CONSTRUCTED: the max HP set to 100, below every guardian's next-action p95.
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the player's max HP lowered below the p95
        raw["player"]["max_hp"] = 100
        raw["player"]["hp"] = 100
        snapshot = parse_snapshot(raw, MONRACE)
        for dungeon_id in (DARK_CAVE, CASTLE, MOUNTAIN):
            info = policy._dungeon_knowledge[dungeon_id]
            self.assertFalse(guardian_landing.climb_landing(policy, snapshot, dungeon_id,
                                                            info.max_depth))

    def test_an_accidental_arrival_on_72f_keeps_the_recall(self):
        policy = self.policy()
        snapshot = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(DARK[1]), MONRACE))
        self.assertEqual(snapshot.dungeon_level, 72)
        with redirect_stdout(io.StringIO()):
            policy.choose_key(snapshot)
        self.assertFalse(dive_floor.climbing(policy, snapshot))
        # Today's return off a guardian floor the kit cannot pass (policy_town).
        self.assertTrue(policy._should_start_town_return(snapshot))
        self.assertEqual(policy._last_return_trigger, "guardian-kit-insufficient")

    def test_on_72f_the_floor_is_climbed_not_recalled_from(self):
        policy = self.policy()
        guardian_landing.plan(policy, DARK_CAVE)  # the town end's dive picked the climb landing
        for raw in DARK:
            snapshot = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), MONRACE))
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            if snapshot.dungeon_level != 72:
                continue
            # Before: False (the guardian floor read as guardian-kit-insufficient, Recall).
            self.assertTrue(dive_floor.climbing(policy, snapshot))
            self.assertNotEqual(policy._should_start_town_return(snapshot) and
                                policy._last_return_trigger, "guardian-kit-insufficient")
            self.assertNotEqual(policy._last_return_trigger, "guardian-kit-insufficient")
            self.assertFalse(str(policy.last_reason).startswith("return:"), (key, policy.last_reason))
        self.assertEqual(getattr(policy, guardian_landing.CLIMB_ATTEMPTS),
                         {DARK_CAVE: guardian_landing.OPEN})

    def test_on_71f_the_reset_recall_question_is_answered_y(self):
        policy = self.policy()
        guardian_landing.plan(policy, DARK_CAVE)
        raw = copy.deepcopy(DARK[0])
        self.assertEqual(raw["floor"]["level"], RECALL_PROMPT_LEVEL)
        # DECLARED CONSTRUCTED: the 71F board with the saved depth the 72F arrival left (72); the
        # recorded board was drawn before it (71).
        depths = raw["progress"]["dungeon_recall_depths"]
        key = next(k for k in depths if int(k) == DARK_CAVE)
        depths[key] = 72
        snapshot = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), MONRACE))
        with redirect_stdout(io.StringIO()):
            policy.choose_key(snapshot)
        held = getattr(policy, dive_floor.RECALL_RESET)
        self.assertEqual(held, (DARK_CAVE, policy._dungeon_knowledge[DARK_CAVE].min_depth, 71))
        self.assertTrue(dive_floor.reset_recall_depth(raw, held))

    def test_a_failed_attempt_is_not_retried_in_the_same_town_visit(self):
        policy = self.policy()
        setattr(policy, guardian_landing.CLIMB_ATTEMPTS, {DARK_CAVE: guardian_landing.OPEN})
        snapshot = board()
        guardian_landing.observe_climb(policy, snapshot, returned=True)
        self.assertEqual(getattr(policy, guardian_landing.CLIMB_ATTEMPTS),
                         {DARK_CAVE: guardian_landing.FAILED})
        self.assertFalse(guardian_landing.climb_landing(policy, snapshot, DARK_CAVE, 72))
        self.assertEqual(town_end_dive._pick(policy, snapshot, ANGBAND), (90, CASTLE))
        # A dive elsewhere clears it.
        guardian_landing.observe_climb(policy, _orc_cave_board(), returned=False)
        self.assertIsNone(getattr(policy, guardian_landing.CLIMB_ATTEMPTS))


def _orc_cave_board():
    """DECLARED CONSTRUCTED: the arrival board re-labelled to the Orc cave's 23F (a dive elsewhere)."""
    snapshot = board()
    moved = copy.copy(snapshot)
    object.__setattr__(moved, "floor_key", (3, 23, 0))
    object.__setattr__(moved, "town_flag", False)
    return moved


if __name__ == "__main__":
    unittest.main()
