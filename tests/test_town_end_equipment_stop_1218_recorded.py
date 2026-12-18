"""The town end departs to the deepest enterable dungeon instead of stopping on
town:blocked:equipment-work-home-route-exhausted (n1-a life-550, 2026-12-18 06:47:49 and 07:40:18).

Recorded (tests/extract_town_end_equipment_stop_1218_fixture.py, ``town-end-equipment-stop-1218``):
the stop board of n1-a life-550 (Amberite Chaos Warrior Lv47, 126,601 gold).  Angband's recall lands
at 90F and is refused for shard resistance; the entered landings are the Castle 65F, dungeon 19
55F, the Mountain 50F, 18 30F, 7 15F and the Yeek-cave family 13-23F.  The fallback depth floor
(owner 2026-11-13, the deepest reached less 20F) is 70F, so the unsafe-recall fallback's alternate
pick found nothing; live, its Castle/Mountain dive (dive_floor ``pick_refused``) answered None as
well, with an armour piece and unread Home pieces counting as outstanding equipment work and Home
blocked, and the town stopped.  Between 06:42 and 06:47 the no-safe fundraising had taken it to a
1F run three times, each back within seconds to minutes.

Pins (coordinator 2026-12-18, town_end_dive): (a) refused Angband, the town end holds the deepest
dungeon the character may enter, picked without the depth floor (dungeon 19, landing 55F), and
yields the board; (b) the hold outlives the town boards before the recall (the Angband hold and the
depth floor do not end it: they would make the town pick again on every board) and the dungeon
boards of the dive; (c) the first town board after the dive drops it, so the town judges the
destination again.

DECLARED RECONSTRUCTED: a fresh production policy primed on the stop board, its target set to
Angband (the live target); the capture holds no town-arrival checkpoint, so why the live
``pick_refused`` answered None (a fresh policy answers the Mountain) is not reproduced.  The town's
decision at the two call sites is not replayed: this pins the departure they now hand over to.
"""
import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_hold, fallback_depth_floor, town_end_dive
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import WAIT_KEY
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-end-equipment-stop-1218"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = json.loads(lzma.decompress((FIXTURE / "stop.json.xz").read_bytes()).decode("utf-8"))
ANGBAND = 1
DEEPEST_ENTERABLE = 19


class TownEndEquipmentStop1218Test(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            self.policy.prime(parse_snapshot(copy.deepcopy(STOP), MONRACE))
        self.board = parse_snapshot(copy.deepcopy(STOP), MONRACE)
        self.policy._target_dungeon_id = ANGBAND

    def depart(self):
        with redirect_stdout(io.StringIO()) as out:
            key = town_end_dive.key(self.policy, self.board, ANGBAND)
        return key, out.getvalue()

    def test_record(self):
        board = self.board
        self.assertTrue(board.in_town)
        self.assertEqual(board.dungeon_recall_depths[ANGBAND], 90)
        self.assertIn("resist_shard",
                      self.policy._missing_required_abilities(board, 90, owned=True))
        self.assertEqual(fallback_depth_floor.floor(self.policy, board), 70)
        self.assertEqual(board.dungeon_recall_depths[DEEPEST_ENTERABLE], 55)

    def test_refused_angband_departs_to_the_deepest_enterable_dungeon(self):
        key, out = self.depart()
        policy = self.policy
        self.assertEqual(key, WAIT_KEY)
        self.assertEqual(policy.last_reason, town_end_dive.TOWN_REASON)
        self.assertEqual(policy._target_dungeon_id, DEEPEST_ENTERABLE)
        self.assertEqual(policy._alternate_dungeon, DEEPEST_ENTERABLE)
        self.assertTrue(town_end_dive.held(policy))
        self.assertIn(f"dungeon={DEEPEST_ENTERABLE}", out)
        # Its landing is above the depth floor: the floor is what the pick leaves out.
        self.assertLess(self.board.dungeon_recall_depths[DEEPEST_ENTERABLE],
                        fallback_depth_floor.floor(policy, self.board))
        self.assertTrue(policy._recall_destination_safe(self.board, DEEPEST_ENTERABLE))

    def test_the_hold_outlives_the_town_boards_and_the_dive(self):
        self.depart()
        policy, board = self.policy, self.board
        for _ in range(3):
            self.assertFalse(angband_hold.settle(policy, board))
            self.assertFalse(fallback_depth_floor.settle(policy, board))
            self.assertFalse(town_end_dive.settle(policy, board, returned=False))
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the capture holds no board of the dive; the stop board moved into dungeon 19 stands for its dungeon boards (only in_town is read)
        dungeon = replace(board, town_flag=False, floor_key=(DEEPEST_ENTERABLE, 55, 0))
        self.assertFalse(town_end_dive.settle(policy, dungeon, returned=False))
        self.assertEqual(policy._target_dungeon_id, DEEPEST_ENTERABLE)
        self.assertTrue(town_end_dive.held(policy))

    def test_the_first_town_board_after_the_dive_drops_the_hold(self):
        self.depart()
        self.assertTrue(town_end_dive.settle(self.policy, self.board, returned=True))
        self.assertFalse(town_end_dive.held(self.policy))
        self.assertIsNone(self.policy._alternate_dungeon)


SURVIVAL = json.loads(lzma.decompress((FIXTURE / "survival.json.xz").read_bytes()).decode("utf-8"))
ABILITY_LEAVES = ("depth_abilities", "equipment_departure_ready")


class TownEndSurvivalDepthAbilities1218Test(unittest.TestCase):
    """09:44:13 the town end's leaves were depth_abilities and equipment_departure_ready
    (<town-end-safer>), it adopted the open 1F set (mode prepare, 100,000+ gold), closed it, and
    stopped on town:blocked:survival:depth_abilities.  Pins: (d) those leaves with nothing to buy
    take the deepest enterable dungeon (town_end_dive ``town_end_key``); (e) a purchase gap among
    them, a leaf the town end may not depart without, or the dive already held leave the town
    end's verdict as it was."""

    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.policy = _policy(Path(holder.name), dict(MONRACE))
        with redirect_stdout(io.StringIO()):
            self.policy.prime(parse_snapshot(copy.deepcopy(SURVIVAL), MONRACE))
        self.board = parse_snapshot(copy.deepcopy(SURVIVAL), MONRACE)
        self.policy._target_dungeon_id = ANGBAND

    def answer(self, unmet=ABILITY_LEAVES, gaps=()):
        with redirect_stdout(io.StringIO()):
            return town_end_dive.town_end_key(self.policy, self.board, unmet, gaps)

    def test_record(self):
        self.assertTrue(self.board.in_town)
        self.assertGreaterEqual(self.board.player.gold, 100_000)
        self.assertEqual(self.board.dungeon_recall_depths[ANGBAND], 90)
        self.assertIn("resist_shard",
                      self.policy._missing_required_abilities(self.board, 90, owned=True))

    def test_the_ability_leaves_take_the_deepest_enterable_dungeon(self):
        self.assertEqual(self.answer(), WAIT_KEY)
        self.assertEqual(self.policy._target_dungeon_id, DEEPEST_ENTERABLE)
        self.assertTrue(town_end_dive.held(self.policy))

    def test_other_leaves_keep_the_verdict(self):
        self.assertIsNone(self.answer(gaps=("depth_abilities",)))
        # A MUST_HAVE leaf beside the abilities is never one the town end departs without.
        self.assertIsNone(self.answer(unmet=(*ABILITY_LEAVES, "destruction_carried")))
        self.assertIsNone(self.answer(unmet=("equipment_departure_ready",)))
        self.assertEqual(self.policy._target_dungeon_id, ANGBAND)

    def test_a_held_dive_is_not_picked_again(self):
        self.assertEqual(self.answer(), WAIT_KEY)
        self.assertIsNone(self.answer())
        self.assertEqual(self.policy._target_dungeon_id, DEEPEST_ENTERABLE)


if __name__ == "__main__":
    unittest.main()
