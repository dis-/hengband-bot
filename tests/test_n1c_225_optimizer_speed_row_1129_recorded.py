"""The loadout search reads a set's speed row through the gate's answer (supervisor 2026-11-29,
MAINTAINABILITY 3; haste_sustain ``row_met_by``, equipment_optimizer ``speed_row_met``).

Recorded (tests/extract_n1c_225_shard_gate_hold_1129_fixture.py): n1-c life-225's town arrival of
2026-11-29 07:59 (zombie Magic-Eater CL41, permanent +3, Angband recall depth 69F).  Its 70-90F speed
row was met at the gate by the sustained Speed doses (haste_sustain ``sustained``), but the search
read the permanent +3 alone: bands 91/90/80 no-set, band 69 chosen, and the Home's ドラゴン・ブーツ
{r酸破} (the 80F shard row's piece) never worn.  Rows 0-3 replay as recorded; on row 4 live
travelled to a shop ('shop:travel').
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import haste_sustain
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-225-shard-gate-hold-1129"
ASKED = 4
BOOTS = "ドラゴン・ブーツ [5,+10] {r酸破}"


class N1c225OptimizerSpeedRow1129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.mismatches, cls.decided = [], None
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            entry = recorded[row["row"]]
            if row["row"] == ASKED:
                cls.decided = (board, key, policy.last_reason, (entry["key"], entry["reason"]))
                break
            if (key, policy.last_reason) != (entry["key"], entry["reason"]):
                cls.mismatches.append((row["row"], key, policy.last_reason))
            if key:
                policy.confirm_key_posted(key)
        cls.policy = policy

    def test_the_search_takes_the_band_the_gate_admits_and_wears_the_shard_boots(self):
        board, _key, _reason, live = self.decided
        report = json.loads(Path(self.policy._loadout_report_path).read_text(
            encoding="utf-8").splitlines()[-1])
        # Recorded: chosen band 69 (91/90/80 no-set).
        self.assertGreaterEqual(report["chosen_band"], 80)
        chosen = report["candidates"][0]
        self.assertEqual(chosen["slots"]["feet"]["origin"], "home")
        self.assertEqual(chosen["slots"]["feet"]["name"], BOOTS)
        self.assertIn("resist_shard", chosen["score"]["resist_coverage"])
        self.assertLess(chosen["score"]["speed"], 10)
        self.assertTrue(haste_sustain.sustained(self.policy, board))
        for depth in (70, 80, 90):
            self.assertEqual(self.policy._missing_required_abilities(board, depth, owned=True),
                             frozenset(), depth)
        self.assertEqual(live, ("\x1b`n%.", "shop:travel"))
        self.assertEqual(self.mismatches, [])


if __name__ == "__main__":
    unittest.main()
