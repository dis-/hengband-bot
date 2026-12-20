"""n1-e life-022 (Magic-Eater Lv37): the bot process died with RecursionError on the Dark cave 49F (2026-12-20 23:03:08).

The cycle (build bot-61541a65d): tiering a monster asks the escape means (threat_tiers ``_assess``
4.2); the Teleport Level means asks whether the floor below is a guardian floor no Word of Recall
lands on (deep_fall_guard ``guardian_floor_below``, f9e7b2918f, 2026-12-20); that asks whether the
guardian there is T1 (guardian_landing ``t1_landing``), which tiered the guardian on its duel board
through the same ``tiered`` -- whose escape means asked the floor below again.

The cut: the guardian's landing tier reads the tier alone (threat_tiers ``tier_alone``).  The tier
is classified before the escape means and never reads them, so the landing answer is unchanged.

Recorded (tests/extract_n1e_022_guardian_tier_recursion_1220_fixture.py): the capture's last 12
player-turn boards and their decisions.  The policy is primed on the first kept board (the live
policy's memory of the earlier floors is not in the capture).  DECLARED GIVEN BY HAND: the kit
passes the 50F guardian (policy ``_guardian_floor_blocked`` False) and the 49F fall is sanctioned
(deep_fall_guard ``fall_unsanctioned`` False), as the live traceback shows (both are the first
halves of an ``or`` whose second half it asks).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from hengbot import deep_fall_guard, guardian_landing, threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-022-guardian-tier-recursion-1220.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


class N1e022GuardianTierRecursionTest(unittest.TestCase):
    def policy(self):
        policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        first = board(DATA["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        with redirect_stdout(io.StringIO()):
            policy.prime(first)
        # DECLARED GIVEN BY HAND (module docstring): live, the kit was judged able to pass the
        # 50F guardian (policy ``_guardian_floor_blocked`` False: the traceback asks
        # ``t1_landing``, the second half of the ``or``).  The fresh policy's guardian-fight
        # memory is not in the capture.
        policy._guardian_floor_blocked = lambda *_args: False
        # DECLARED GIVEN BY HAND: live, the 49F fall was sanctioned (deep_fall_guard
        # ``teleport_level_refused`` asked its second half, ``guardian_floor_below``).
        self.enterContext(patch.object(deep_fall_guard, "fall_unsanctioned",
                                       lambda *_args, **_kwargs: False))
        return policy

    def test_record(self):
        last = board(DATA["boards"][-1])
        dungeon, level, _quest = last.floor_key
        self.assertEqual(level, 49)
        policy = self.policy()
        info = policy._dungeon_knowledge[dungeon]
        # The floor below is the dungeon's unconquered guardian floor.
        self.assertEqual(info.max_depth, 50)
        self.assertGreater(info.guardian_id, 0)
        self.assertNotIn(dungeon, last.conquered_dungeon_ids)

    def test_every_board_decides(self):
        # Before: RecursionError on the boards with the strong monster in view.
        policy = self.policy()
        rows = []
        for raw in DATA["boards"]:
            snapshot = policy.with_known_skill_exp(board(raw))
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            rows.append((raw["turn"], policy.last_reason, key))
            self.assertTrue(key, rows)
        print(rows[-3:])

    def test_the_landing_answers_keep_their_tier(self):
        # The two answers of the cycle on the stop board: the guardian's tier is the full
        # assessment's tier (the escape means never enter it), and the Teleport Level question
        # reads it.
        policy = self.policy()
        last = policy.with_known_skill_exp(board(DATA["boards"][-1]))
        info = policy._dungeon_knowledge[last.floor_key[0]]
        duel_board, guardian = guardian_landing.race_duel(policy, last, info.guardian_id,
                                                          "guardian")
        tier = guardian_landing.guardian_tier(policy, last, info)
        self.assertEqual(tier, threat_tiers.tier_alone(policy, duel_board, [guardian],
                                                       contact=True))
        self.assertEqual(deep_fall_guard.guardian_floor_below(policy, last),
                         policy._recall_landing_guardian_blocked(
                             last, last.floor_key[0], last.dungeon_level + 1))
        print("guardian tier", tier, "floor below refused",
              deep_fall_guard.guardian_floor_below(policy, last))


if __name__ == "__main__":
    unittest.main()
