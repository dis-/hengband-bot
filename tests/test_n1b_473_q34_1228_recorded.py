"""n1-b lives 473 and 474 (2026-12-28 21:03-21:04): a newborn Warrior-Mage out of torches in Q34.

Recorded (tests/extract_n1b_473_q34_1228_fixtures.py): the birth visit and every board of the quest
floor, all through the public ``choose_key`` on the one restored policy.

life-473 (CL1) threw its 21 torches at the cloaker from [7,13] without a hit, 13 of them broken, gave the
quest up and looped: the leave's step off the stand '7', the plan's walk back '6' '2'.  life-474 (CL4)
killed the cloaker, threw 18 at the death sword at [9,11] from [11,11] for two hits, gave up, and the
leave's first step '8' put it beside the sword, which killed it from 64 HP.  Both had learned Magic
Missile at birth and never cast it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import quest_absorbed_attack, quest_sweep_end
from hengbot.model import parse_snapshot
from hengbot.q34_recharge import REST_KEY
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from town_work_corpus import replay_window

FIXTURES = Path(__file__).with_name("fixtures")
CAST = "ranged:realm-spell:magic-missile"
THROW = "quest-strategy:throw-torch"
SWORD = (9, 11)
OUT_OF_TORCHES = {"473": 1348, "474": 1190}   # the recorded give-up's first board
FIRST_SWORD_BOARD = 992
OFF_THE_STAND = 1358                          # life-473 one step into its leave, on [6,12]
STEPS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1), "6": (0, 1),
         "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}


class Q34OutOfTorchesTest(unittest.TestCase):
    def at(self, life, turn):
        """The policy driven by the recorded visit and floor up to ``turn``, and that board."""
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        driver = cli_driver(root)
        policy, _journal, steps = load(FIXTURES / f"n1b-{life}-q34-1228", root / "visit", driver=driver)
        replay_window(f"n1b-{life}", policy, iter(steps), driver)
        self.rows = {}
        for line in lzma.decompress(
                (FIXTURES / f"n1b-{life}-q34-1228" / "floor.jsonl.xz").read_bytes()).decode("utf-8").splitlines():
            raw = json.loads(line)
            self.rows.setdefault(raw["turn"], raw)
        for earlier in sorted(each for each in self.rows if each < turn):
            key = self.decide(policy, self.rows[earlier])
            if key:
                policy.confirm_key_posted(key)
        return policy, copy.deepcopy(self.rows[turn])

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge))
        with contextlib.redirect_stdout(io.StringIO()):
            return policy.choose_key(board)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the mana and the counted rests spent
    def spent(self, life):
        """The out-of-torches board with no mana and the floor's rests taken."""
        policy, raw = self.at(life, OUT_OF_TORCHES[life])
        raw["player"]["mp"] = 0
        floor = raw["floor"]
        policy._final_target_recharge_rests = {
            (floor["dungeon_id"], floor["level"], floor["quest_id"]): quest_absorbed_attack.RECHARGE_REST_LIMIT}
        return policy, raw

    def test_the_stand_out_of_torches_casts(self):
        for life, direction in (("473", "6"), ("474", "8")):
            with self.subTest(life=life):
                policy, raw = self.at(life, OUT_OF_TORCHES[life])
                key = self.decide(policy, raw)
                self.assertEqual(policy.last_reason, CAST)
                self.assertRegex(key, rf"^m[a-w0-9]a{direction}$")

    def test_the_fire_immune_sword_is_cast_at_with_torches_in_hand(self):
        policy, raw = self.at("474", FIRST_SWORD_BOARD)
        self.assertEqual(self.decide(policy, raw)[-1], "8")
        self.assertEqual(policy.last_reason, CAST)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the mana spent on the recorded board
    def test_the_torches_go_on_while_the_mana_is_spent(self):
        policy, raw = self.at("473", 1118)
        raw["player"]["mp"] = 0
        self.decide(policy, raw)
        self.assertEqual(policy.last_reason, THROW)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the mana spent on the recorded board
    def test_the_spent_mana_is_rested_back(self):
        policy, raw = self.at("473", OUT_OF_TORCHES["473"])
        raw["player"]["mp"] = 0
        self.assertEqual(self.decide(policy, raw), REST_KEY)
        self.assertEqual(policy.last_reason, quest_absorbed_attack.RECHARGE_REASON)

    def test_the_leave_does_not_step_beside_the_sword(self):
        policy, raw = self.spent("474")
        key = self.decide(policy, raw)
        self.assertEqual(policy.last_reason, quest_sweep_end.GIVE_UP_WALK_REASON)
        dy, dx = STEPS[key[-1]]
        y, x = raw["player"]["y"] + dy, raw["player"]["x"] + dx
        self.assertGreaterEqual(max(abs(y - SWORD[0]), abs(x - SWORD[1])), 2)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the mana and the counted rests spent
    def test_the_leave_is_not_walked_back_to_the_stand(self):
        policy, raw = self.spent("473")
        policy.confirm_key_posted(self.decide(policy, raw))
        self.assertEqual(policy.last_reason, quest_sweep_end.GIVE_UP_WALK_REASON)
        raw_after = copy.deepcopy(self.rows[OFF_THE_STAND])
        raw_after["player"]["mp"] = 0
        self.decide(policy, raw_after)
        self.assertEqual(policy.last_reason, quest_sweep_end.GIVE_UP_WALK_REASON)


if __name__ == "__main__":
    unittest.main()
