"""The conquest target asks the *Destruction* uses of its guardian floor, so n1-a goes back to
Angband 51F instead of recalling to the Graveyard 68F with five uses (n1-a life-546, 2026-12-13).

n1-a life-546 (Amberite Rogue Lv50, HP 1129, speed +36, 17.4M gold, one Staff of *Destruction*)
dived Angband 48-61F until build bot-2cf042dd4 (12:36).  Its commit df6d67cd2d reads the guardian
duel (policy_quest ``_guardian_fight_viable``) with the adjacent chooser's answer
(me_ranged_first.best_expected), and for this Rogue that answer is its melee with both hands at
the guardian's own AC: エンペラー・リッチ『ベクナ』 (lib/edit/MonraceDefinitions.jsonc 804, 65d100
FORCE_MAXHP, AC 85, speed +25, the Graveyard's guardian on 70F: DungeonDefinitions id 6) takes
6500 / 378.9 = 18 attacks (the main hand alone at the reference AC 100: 198.25, 33 attacks over
UNIQUE_COMBAT_MAX_ATTACKS 20).  No device enters it (the Rogue's adjacent options are none).  The
threat tiers read Vecna T3 on the same duel board, and the hunt agrees: the four answers agree.
So the conquest target (``_conquest_target``, owner 2026-11-19: the dungeon lord's kill is the one
thing that changes the destination) became the Graveyard, whose recall landing was 68F.

The depth gates ask one *Destruction* charge whatever the depth (destruction_means ``depth_gate``),
so the Tower's recharge of the one staff (5 charges) opened the Graveyard as it opened Angband 51F,
while the depth table (user 2026-09-23 「50Fで5回、60Fで10回、70Fで15回」) asked 10 at 68F and 15 at
the guardian floor; the forced departure (``town:repetition-depart:recall``) left at 5/10.  Each dive
spent the five charges on sensed T1s (``sensed-t1:approach-destruction``, ``emergency:destruction``),
recalled (``emergency-destruction-means-spent``) and walked 68F with none while the recall counted
down: 34 times, never reaching 69F.  Nothing counted it: the conquest budget counts a trip only on
the guardian floor (conquest_budget ``bottom``), the over-extension streak stood at 3 on the
arrival board, a held character's valve picks no other dungeon (angband_hold ``pick``) and the
ceiling valve acts only while the target is Angband (overextend_ceiling ``applies``).

Fix: a conquest target's guardian floor must be covered by the owned uses
(destruction_means ``covers_depth``), new or latched.

Recorded (tests/extract_n1a_546_graveyard_churn_1213_fixture.py, ``n1a-546-graveyard-churn-1213``):
the town-arrival checkpoint of 2026-12-13 14:22:39 (turn 20343573), the 2 journal rows before the
pause; the staff is empty on it.  DECLARED CONSTRUCTED: the same board with the staff at 5 charges,
as the Tower's ``town:wand-recharge:recharge-all`` left it on every visit (14:13:23: procurement
5/10), and at 15.

Pins: (a) the guardian verdict on the read board (unchanged by the fix: a record of the four
answers).  (b) with 5 charges the destination is Angband at 51F, not the Graveyard 68F; with 15 the
Graveyard is the conquest target again.  (c) the n1-b life-454 board still reads Boldor beatable.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from math import ceil
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import destruction_means, guardian_landing, hunt_target, me_ranged_first, threat_tiers
from hengbot.model import DUNGEON_ANGBAND, DUNGEON_YEEK_CAVE
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import post

FIXTURES = Path(__file__).with_name("fixtures")
FIXTURE = FIXTURES / "n1a-546-graveyard-churn-1213"
N1B_454 = FIXTURES / "n1b-454-yeek-stagnation-1213"
N1B_454_READ_ROW = 65
GRAVEYARD, GUARDIAN_FLOOR, LANDING, VECNA = 6, 70, 68, 804
ANGBAND_LANDING = 51


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


def recharged(board, charges):
    """The read board with the carried Staff of *Destruction* at ``charges`` (module docstring)."""
    inventory = list(board.inventory)
    index = next(i for i, item in enumerate(inventory) if destruction_means.is_staff(item))
    inventory[index] = replace(inventory[index], charges=charges)
    return replace(board, inventory=inventory, turn=board.turn + 10)


class GraveyardChurn546RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        driver = cli_driver(root)
        cls.mismatches = []
        with contextlib.redirect_stdout(io.StringIO()):
            policy, cls.journal, steps = load(FIXTURE, root, driver=driver)
            for row, (recorded, supply) in enumerate(steps):
                board = supply()
                key = driver(policy, board, policy.choose_key(board))
                if (key, policy.last_reason) != (recorded["key"], recorded["reason"]):
                    cls.mismatches.append(row)
                post(policy, recorded["key"])
        cls.policy, cls.board = policy, board

    def test_the_visit_replays(self):
        self.assertEqual(self.mismatches, [])
        self.assertEqual(self.journal[-1]["reason"], "town:recover")
        self.assertEqual(self.board.dungeon_recall_depths[GRAVEYARD], LANDING)
        self.assertEqual(self.board.dungeon_recall_depths[DUNGEON_ANGBAND], ANGBAND_LANDING)
        staff = next(item for item in self.board.inventory if destruction_means.is_staff(item))
        self.assertEqual((staff.count, staff.charges), (1, 0))

    # (a) ------------------------------------------------------------------------------------
    def test_the_guardian_verdict_and_its_inputs(self):
        policy, board = self.policy, self.board
        info = policy._dungeon_knowledge[GRAVEYARD]
        self.assertEqual((info.guardian_id, info.max_depth), (VECNA, GUARDIAN_FLOOR))
        duel, vecna = guardian_landing.race_duel(policy, board, VECNA, "guardian")
        self.assertEqual((vecna.hp, vecna.speed), (6500, 135))
        weapon = next(item for item in board.equipment if item.slot == "main_hand")
        self.assertGreater(ceil(vecna.hp / policy._main_hand_dps(board, weapon)), 20)
        self.assertEqual(me_ranged_first._adjacent_options(
            policy, duel, vecna, me_ranged_first._aim(duel, vecna)), [])
        best = me_ranged_first.best_expected(policy, duel, vecna)
        self.assertEqual(ceil(vecna.hp / best), 18)
        self.assertTrue(policy._guardian_fight_viable(board, info))
        self.assertEqual(guardian_landing.guardian_tier(policy, board, info), threat_tiers.T3)
        self.assertTrue(hunt_target._guardian_beatable(policy, duel, vecna))

    # (b) ------------------------------------------------------------------------------------
    def test_five_uses_go_back_to_angband_51f(self):
        policy = self.policy
        board = recharged(self.board, 5)
        self.assertFalse(policy._missing_required_abilities(board, LANDING + 1, owned=True))
        self.assertFalse(destruction_means.covers_depth(policy, board, GUARDIAN_FLOOR))
        quiet(policy.choose_key, board)
        self.assertEqual(policy._target_dungeon_id, DUNGEON_ANGBAND)
        self.assertIsNone(policy._conquest_target(board))
        self.assertEqual(quiet(policy._town_recall_destination, board), ("angband", DUNGEON_ANGBAND))
        self.assertEqual(policy._dungeon_entry_depth(board, DUNGEON_ANGBAND, via_recall=True),
                         ANGBAND_LANDING)

    def test_a_latched_graveyard_breaks_short_of_the_uses(self):
        policy = self.policy
        policy._conquest_committed = GRAVEYARD
        self.assertIsNone(policy._conquest_target(recharged(self.board, 5)))
        self.assertIsNone(policy._conquest_committed)

    def test_fifteen_uses_keep_the_graveyard_conquest(self):
        policy = self.policy
        board = recharged(self.board, 15)
        self.assertTrue(destruction_means.covers_depth(policy, board, GUARDIAN_FLOOR))
        self.assertEqual(policy._conquest_target(board), GRAVEYARD)
        policy._conquest_committed = None

    # (c) ------------------------------------------------------------------------------------
    def test_the_n1b_454_board_still_reads_boldor_beatable(self):
        with TemporaryDirectory() as scratch, contextlib.redirect_stdout(io.StringIO()):
            policy, _journal, steps = load(N1B_454, Path(scratch))
            board = steps[N1B_454_READ_ROW][1]()
        self.assertTrue(policy._guardian_fight_viable(
            board, policy._dungeon_knowledge[DUNGEON_YEEK_CAVE]))
        self.assertTrue(destruction_means.covers_depth(
            policy, board, policy._dungeon_knowledge[DUNGEON_YEEK_CAVE].max_depth))


if __name__ == "__main__":
    unittest.main()
