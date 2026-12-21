"""The digger swap never takes a combat hand off a pack that cannot hold it (2026-12-21).

Recorded (tests/extract_n1a_550_dropped_weapon_1221_fixture.py, ``n1a-550-dropped-weapon-1221``):
n1-a life-550 (Amberite Chaos Warrior Lv50), Angband 94F, 22 of 23 pack slots used, ★Ringil in
the main hand and ☆Cutlass 『破凰』 (the character's only confusion resistance) in the off hand.
Line 67 (turn 14271779): ``stuck:walled-off-wield-digger`` took Ringil off ('ta'); the game moved
the Cutlass to the main hand (line 68) and the pack was full.  Line 71 (turn 14271786): the swap
took the Cutlass off ('ta') into the full pack; the game's pack overflow
(src/inventory/pack-overflow.cpp:29-33, ``drop_near`` of the item in the overflow slot) dropped
it on the floor, the bot read Recall, and in town the destination's depth gate stopped the visit on
``town:blocked:depth-gate:destination-94:missing-resist_conf``.

Pins: (a) after replaying lines 0..66 in order on one policy, the digger swap asked on line 67
(one free slot, two combat hands) takes no hand off and reports ``STRIP_NO_PACK_ROOM_REPORT``;
(b) on the Cutlass board (line 71, the full pack) it takes nothing off either.

DECLARED: the replay's own rungs walk elsewhere on lines 0..66 (approach-descent; the live
summoner retreat that led to the walled-off pocket is not in the capture), so the seam the recorded
reason used (``_wield_digging_tool_key`` with ``stuck:walled-off-wield-digger``) is asked directly
on lines 67 and 71; between them the never-posted strip is released (``release()``).  Line 71 is
a board the fixed policy no longer reaches.  What the game does with the dig that follows
(walkout_dig ``dig_step_key`` tunnelling with the worn weapon) is not verified here.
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

from hengbot.mining_loadout import STRIP_NO_PACK_ROOM_REPORT
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.retreat_enclosure import DIG_WIELD_REASON
from tests.support.recorded import EDIT, _policy, decide

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-dropped-weapon-1221" / "boards.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
ROWS = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
STRIP_BOARD, CUTLASS_BOARD = 67, 71


class N1a550DroppedWeapon1221Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.holder = holder
        policy = _policy(Path(holder.name), dict(MONRACE))
        policy.prime(parse_snapshot(copy.deepcopy(ROWS[0]), MONRACE))
        cls.trace = []
        with contextlib.redirect_stdout(io.StringIO()):
            for index in range(STRIP_BOARD):
                key = decide(policy, copy.deepcopy(ROWS[index]))
                cls.trace.append((index, policy.last_reason, key))
            cls.strip = cls.wield_digger(policy, STRIP_BOARD)
            # The strip's prepared mutation was never posted in this replay: release it as the
            # production bound does, so the Cutlass board is asked fresh.
            policy._equipment_mutation.release()
            cls.cutlass = cls.wield_digger(policy, CUTLASS_BOARD)
        cls.policy = policy

    @staticmethod
    def wield_digger(policy, index):
        """The recorded asker's call (retreat_enclosure ``_dig_key`` -> walkout_dig
        ``dig_step_key``): the replay's own rungs walked elsewhere (approach-descent: the live
        summoner retreat memory is not in the capture), so the seam is asked directly."""
        snapshot = parse_snapshot(copy.deepcopy(ROWS[index]), MONRACE)
        key = policy._wield_digging_tool_key(snapshot, DIG_WIELD_REASON)
        return policy._equipment_mutation_result.report, key

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_strip_board_keeps_both_hands(self):
        self.assertEqual(len(ROWS[STRIP_BOARD]["inventory"]), 22)
        report, key = self.strip
        self.assertIsNone(key, (report, key))
        self.assertEqual(report, STRIP_NO_PACK_ROOM_REPORT)

    def test_full_pack_cutlass_board_takes_nothing_off(self):
        self.assertEqual(len(ROWS[CUTLASS_BOARD]["inventory"]), 23)
        report, key = self.cutlass
        self.assertIsNone(key, (report, key))
        self.assertEqual(report, STRIP_NO_PACK_ROOM_REPORT)


if __name__ == "__main__":
    unittest.main()
