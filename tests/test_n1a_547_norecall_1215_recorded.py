"""n1-a life-547 (Amberite Chaos Warrior Lv29, HP 392) in town, 2026-12-15 00:37:
town:blocked:no-safe-recall-destination after the Orc cave's 23F return.

Recorded (tests/extract_n1a_547_norecall_1215_fixture.py, ``n1a-547-norecall-1215``): the stop
board (turn 2792288) and the stop decision's summary.  On 23F, the Orc cave's last floor, the
dive returned (guardian-kit-insufficient: the guardian ウルク=ハイの大王『アゾグ』, race 373, read
unbeatable).  In town the identify-staff stock-out opened its one-run mining set (fundraising
``prepare``), which could not start (no digger, no Treasure Detection on any shelf).  While a
mining set is open the departure's guardian valve is skipped (policy_town ``guardian_blocked``,
2cc7afb2ee), so the target's guardian-only refusal reached the unsafe-target branch, whose
too-deep fallback (a landing below 23 and below the over-extended 20) found none: the visit
stopped although the valve's choice (Angband 22F) was open.

Fix: that branch answers a guardian-only refusal with the guardian valve's choice
(policy_town ``_unsafe_recall_target_fallback``).

DECLARED CONSTRUCTED:
- The fallback is asked directly (the branch's call), on a fresh policy primed with the stop
  board; the visit that reached the branch is not replayed (a fresh policy decides the town's
  other work first).
- The policy fields the stop decision records are set from it: fundraising ``prepare``, target
  3 with its conquest committed, last over-extended depth 20.
- The guardian's unbeatable reading: a fresh policy reads Azog beatable on this board (the
  recorded kit, every captured board); the live policy did not, and the only live-only input
  found that turns it is melee_effect's futile record (FUTILE_LANDED landed blows that did no
  damage), not persisted and built before the capture's first board.  The record is set here.
"""
import tests  # noqa: F401 -- isolate live runtime files

import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import guardian_viable_memo, melee_effect
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1a-547-norecall-1215"
ORC_CAVE = 3
LANDING = 23


class NoSafeRecallTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = json.loads(lzma.decompress((DIRECTORY / "board.json.xz").read_bytes()))
        cls.stop = json.loads((DIRECTORY / "stop-decision.json").read_text(encoding="utf-8"))

    def policy(self, *, futile: bool):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        snapshot = parse_snapshot(self.board, self.monrace)
        policy.prime(snapshot)
        guardian_viable_memo._VERDICTS.pop(policy, None)
        policy._fundraising_mode = self.stop["fundraising"]["mode"]
        policy._target_dungeon_id = self.stop["over_extension"]["target_dungeon_id"]
        policy._conquest_committed = ORC_CAVE
        policy._last_overextended_depth = self.stop["over_extension"]["last_overextended_depth"]
        if futile:
            setattr(policy, melee_effect.RECORD,
                    (melee_effect._weapons(snapshot), melee_effect.FUTILE_LANDED))
        return policy, snapshot

    def test_record(self):
        self.assertEqual(self.stop["reason"], "town:blocked:no-safe-recall-destination")
        self.assertEqual(self.stop["fundraising"]["mode"], "prepare")
        self.assertEqual(self.stop["over_extension"]["target_dungeon_id"], ORC_CAVE)
        self.assertEqual(self.stop["over_extension"]["last_return_trigger"],
                         "guardian-kit-insufficient")
        self.assertEqual(self.stop["depth_safety"]["destination_depth"], LANDING)
        self.assertEqual(self.stop["depth_safety"]["destination_missing"], [])

    def test_landing_refused_only_for_its_guardian(self):
        policy, snapshot = self.policy(futile=True)
        self.assertEqual(policy._dungeon_entry_depth(snapshot, ORC_CAVE, via_recall=True), LANDING)
        self.assertFalse(policy._recall_destination_safe(snapshot, ORC_CAVE))
        self.assertTrue(policy._recall_refused_only_for_guardian(snapshot, ORC_CAVE))
        self.assertTrue(policy._destination_depth_allowed(snapshot, LANDING))

    def test_guardian_only_refusal_selects_the_valves_landing(self):
        policy, snapshot = self.policy(futile=True)
        chosen = policy._unsafe_recall_target_fallback(snapshot, ORC_CAVE, LANDING)
        self.assertIsNotNone(chosen)
        self.assertNotEqual(chosen, ORC_CAVE)
        self.assertEqual(policy._target_dungeon_id, chosen)
        self.assertTrue(policy._recall_destination_safe(snapshot, chosen))

    def test_beatable_guardian_keeps_the_target(self):
        policy, snapshot = self.policy(futile=False)
        self.assertTrue(policy._recall_destination_safe(snapshot, ORC_CAVE))


if __name__ == "__main__":
    unittest.main()
