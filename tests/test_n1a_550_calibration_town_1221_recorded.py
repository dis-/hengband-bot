"""The town's equipment search asks for its calibration again once the timed effect is gone
(2026-12-21).

Recorded (tests/extract_n1a_550_dropped_weapon_1221_fixture.py, ``n1a-550-dropped-weapon-1221``,
lines 74..93): n1-a life-550 (Amberite Chaos Warrior Lv50) back in town from Angband 94F at turn
14272033 without its only confusion resistance (the Cutlass the pack overflow dropped).  Every
decision row of the visit shows ``equipment_optimization.calibration`` = present false,
``unavailable_reason`` ``unknown-timed-effect:resist_acid,resist_cold,resist_elec,resist_fire,
resist_pois`` (a cadence dump refused in the dungeon while Potions of Resistance ran), and the
town board's status bar is empty.  The search answered ``calibration-required`` and searched
nothing (the heartbeat: compose_skipped ``calibration:unknown-timed-effect`` 49 times since
09:48), so no owned confusion resistance (Home: 227 catalogued pieces) was worn, and at turn
14272350 the depth gate stopped the visit:
``town:blocked:depth-gate:destination-94:missing-resist_conf``.  The cadence dump
(cli CharacterDumpCadence, every 1800 s) was the only asker; the same shape as n1-c life-235
2026-12-11, whose fix asked again only from the finale preparation (finale_prep).

Pin: replaying lines 74..93 in order on one policy, the town search asks for the character dump
(``_periodic_dump_requested``, posted as ``CHARACTER_DUMP_MACRO`` on a quiet filler) before any
``town:blocked`` reason.

DECLARED: a fresh production policy primed on line 74; the capture has no restorable checkpoint
(its policy-state.json is the stop's summary).  The visit's calibration state is the recorded
decision rows' (``_calibration_unavailable_reason`` as recorded, the calibration record read and
absent, the dump file configured under a temporary directory).  The replay's own rungs walk
another visit (the Home knowledge is not restored); what the dump answers and what the search then
wears is not verified here.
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

from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import CHARACTER_DUMP_MACRO
from tests.support.recorded import EDIT, _policy, decide

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-dropped-weapon-1221" / "boards.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
ROWS = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
TOWN_FIRST, TOWN_LAST = 74, 93
RECORDED_REASON = "unknown-timed-effect:resist_acid,resist_cold,resist_elec,resist_fire,resist_pois"


class N1a550CalibrationTown1221Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.holder = holder
        policy = _policy(Path(holder.name), dict(MONRACE))
        policy.prime(parse_snapshot(copy.deepcopy(ROWS[TOWN_FIRST]), MONRACE))
        policy._character_dump_path = Path(holder.name) / "dump.txt"
        policy._character_calibration_path = None
        policy._character_calibration = None
        policy._character_calibration_loaded = True
        policy._calibration_unavailable_reason = RECORDED_REASON
        cls.trace = []
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(TOWN_FIRST, TOWN_LAST + 1):
                key = decide(policy, copy.deepcopy(ROWS[index]))
                cls.trace.append((index, policy.last_reason, key, policy._periodic_dump_requested))

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_the_town_boards_show_no_timed_effect(self):
        for index in range(TOWN_FIRST, TOWN_LAST + 1):
            self.assertEqual(ROWS[index]["player"]["status_bar"], [], index)

    def test_the_dump_is_asked_before_any_town_block(self):
        asked = next((row for row in self.trace if row[3] or row[2] == CHARACTER_DUMP_MACRO), None)
        self.assertIsNotNone(asked, self.trace)
        blocked = next((row for row in self.trace if "town:blocked" in (row[1] or "")), None)
        if blocked is not None:
            self.assertLess(asked[0], blocked[0], self.trace)


if __name__ == "__main__":
    unittest.main()
