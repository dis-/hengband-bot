"""A Home piece the visit cannot take out for its random-teleport mark leaves the loadout search
while the worn kit misses a depth row, so the deepest set that can be worn now is the target
(2026-12-21).

Recorded (the lines of tests/fixtures/n1a-550-conf-procure-1221, n1-a life-550 12:45:55 to
12:46:10, Amberite Chaos Warrior Lv50, Angband 94F, confusion resistance lost on 94F; the Home's
knowledge page and the C screen among them): the live search's band 91 (ratio 0.653) wore the
worn set with two Home pieces, ☆鉄鋲底の靴『嵐龍』 {r乱, .} and アンデッドスレイヤーのフレイル (not
fully identified, no mark; pack 20 of 23, under the town's four free slots, so its take for the
mark is refused).  The flail's ``pending-random-teleport-suppression`` held the target not ready,
the destination read resist_conf missing and, from build 3d69d3685 (14:14-14:30), gate_ware_wait
waited for a Black Market restock while the optional pick bought a Healing and a Resistance
(96,050 -> 15,846 gold).

Pins, on one policy that replayed every line in order, on the board of the visit's first search
(the Black Market page after the Home's knowledge page): (a) no piece of the chosen set waits for
its mark and the target is ready; (b) the chosen set takes a confusion-resistance piece from the
Home and meets the 94F rows (``_missing_required_abilities(owned=True)`` empty); (c) gate_ware_wait
names no ware and does not answer the depth_abilities stop; (d) the left-out pieces stay out on
the later boards of the visit (no flip back).

DECLARED: a fresh production policy primed on line 0 (no restorable checkpoint); the character
calibration is the live one written at 14:13 (tests/fixtures/n1a-550-reachable-band-1221,
observed turn 14273235, the same worn set), hand-given as the capture holds none.  After the
search the boards are the recorded ones, so the replay's own withdrawal is not observed and the
later decisions diverge (not pinned).  Red before the fix: (a)-(d) fail (blocker
pending-random-teleport-suppression, resist_conf missing, the restock wait armed).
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

from hengbot import equipment_target, gate_ware_wait, suppression_take
from hengbot.model import _parse_items, parse_snapshot
from hengbot.protocol import snapshot_protocol_version
from hengbot.warrior_optimization import load_character_calibration
from tests.support.recorded import _policy, decide
from tests.test_n1a_550_conf_procure_1221_recorded import BOARD_TYPES, FIXTURE, MONRACE

# Every recorded line in order: the boards, and the Home's knowledge page and the C screen the CLI
# consumes beside them.
LINES = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
BOARDS = [row for row in LINES if row.get("type") in BOARD_TYPES]
CALIBRATION = (Path(__file__).with_name("fixtures") / "n1a-550-reachable-band-1221"
               / "character-calibration.json")
CONFUSION_PIECES = ("★イシルドゥアのフル・プレート・メイル", "★黒のガラドリエル", "★聖騎士の首飾り",
                    "☆鉄鋲底の靴『嵐龍』")


def _feed(policy, row) -> bool:
    """One recorded line as the CLI consumes it; True for a board."""
    if row.get("type") in BOARD_TYPES:
        decide(policy, row)
        return True
    if row.get("type") == "knowledge" and (row.get("knowledge") or {}).get("category") == "home":
        policy.consume_home_knowledge(tuple(_parse_items(
            row["knowledge"].get("items", ()), protocol=snapshot_protocol_version(row))))
    elif row.get("type") == "character" and isinstance(row.get("character"), dict):
        policy.observe_character_snapshot(row["character"], envelope=row)
    return False


class N1a550ReachableBand1221Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        holder = TemporaryDirectory()
        cls.holder = holder
        policy = _policy(Path(holder.name), dict(MONRACE))
        policy._character_calibration = load_character_calibration(CALIBRATION)
        policy._character_calibration_loaded = True
        policy.prime(parse_snapshot(copy.deepcopy(BOARDS[0]), MONRACE))
        cls.searched = None
        cls.later_excluded = []
        with contextlib.redirect_stdout(io.StringIO()):
            for row in LINES:
                row = copy.deepcopy(row)
                if not _feed(policy, row):
                    continue
                preparation = equipment_target.loadout_target(policy)
                if getattr(preparation, "result", None) is None:
                    continue
                board = policy.with_known_skill_exp(parse_snapshot(row, MONRACE))
                excluded = suppression_take.search_excluded_ids(
                    policy, policy._equipment_catalog.items, board)
                if cls.searched is not None:
                    cls.later_excluded.append(
                        (getattr(policy, suppression_take.UNREACHABLE_STATE, None) or (None, frozenset()))[1])
                    continue
                names = {owned.id: owned.item.name for owned in policy._equipment_catalog.items}
                cls.searched = {
                    "preparation": preparation,
                    "pending": policy._selected_random_teleport_suppressions(preparation),
                    "selected": [names.get(item_id, item_id) for item_id in sorted(
                        policy._equipment_preparation_selected_ids(preparation))
                        if not item_id.startswith("equipped")],
                    "depth": policy._equipment_departure_destination_depth(board),
                    "missing": policy._missing_required_abilities(
                        board, policy._equipment_departure_destination_depth(board), owned=True),
                    "wares": gate_ware_wait.wares(policy, board),
                    "wait": gate_ware_wait.town_end_key(policy, board, ("depth_abilities",)),
                    "excluded": excluded,
                }

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def setUp(self):
        self.assertIsNotNone(self.searched, "the visit's search ran on a recorded board")

    def test_the_destination_is_angband_94(self):
        self.assertEqual(self.searched["depth"], 94)

    def test_no_piece_waiting_for_its_mark_holds_the_target(self):
        preparation = self.searched["preparation"]
        self.assertEqual(self.searched["pending"], ())
        self.assertNotIn("pending-random-teleport-suppression", preparation.blockers)
        self.assertTrue(preparation.ready, preparation.blockers)

    def test_the_chosen_set_takes_a_home_confusion_piece_and_meets_the_94f_rows(self):
        self.assertTrue(any(name.startswith(CONFUSION_PIECES) for name in self.searched["selected"]),
                        self.searched["selected"])
        self.assertEqual(self.searched["missing"], frozenset())

    def test_gate_ware_wait_does_not_arm(self):
        self.assertEqual(self.searched["wares"], frozenset())
        self.assertIsNone(self.searched["wait"])

    def test_the_left_out_pieces_stay_out_for_the_visit(self):
        self.assertTrue(self.searched["excluded"])
        for excluded in self.later_excluded:
            self.assertLessEqual(self.searched["excluded"], excluded)


if __name__ == "__main__":
    unittest.main()
