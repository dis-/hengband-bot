"""The finale's preparation makes its room, or goes with less (n1-a life-550, 2027-01-02 04:28:26).

Recorded (tests/extract_n1a_550_finale_tidy_room_0102_fixture.py): the check step ran on the Alchemist's
page that had just sold a Potion of Restore Wisdom.  The pack (20 stacks, 3 free) lacked three slots for
the *Healing*, the Restore Mana and the town's reserve of four, and held two stacks the finale does not
use (the Staff of Identify, the arrows): the phase ended as ``check:tidy-pack-short:3`` and the town
stopped.  The next decision drank the potion: two slots short, two stacks to give.

DECLARED: the live phase entered for a set the background search had kept (15 Potions of Restore Mana,
15 owned).  No search runs beside the replay, so that count is given (``storm_plan``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import angband_finale, finale_prep, finale_use, spell_finale, town_pack_budget
from hengbot.model import RESTORE_POTION_SVAL_BY_STAT, TVAL_ARROW, TVAL_POTION, TVAL_STAFF
from hengbot.policy_constants import STORE_HOME
import test_n1a_550_finale_funds_treadmill_1231_recorded as treadmill

DUMPED = 14          # the board after the game wrote the character dump
CHECK = 50           # the Alchemist's page the check step ends on
QUAFF = 51           # the town board that drinks the Restore Wisdom
MANA, STAR, HEALING, RESISTANCE = (angband_finale.RESTORE_MANA, angband_finale.STAR_HEALING,
                                   angband_finale.HEALING, angband_finale.RESISTANCE)


def kinds(items):
    return {(item.tval, item.sval) for item in items}


class FinaleTidyRoomTest(treadmill._Base):
    FIXTURE = treadmill.FIXTURE.with_name("n1a-550-finale-tidy-room-0102")

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the plan's computed Restore Mana count, as the live search kept it
    def setUp(self):
        super().setUp()
        plan = spell_finale.storm_plan
        given = mock.patch.object(spell_finale, "storm_plan",
                                  lambda *asked: replace(plan(*asked), carry=15))
        given.start()
        self.addCleanup(given.stop)

    def at_tidy(self):
        """The policy at the tidy step the recorded check now ends in, and the recorded board: every
        decision up to it as recorded."""
        policy = self.policy
        self.assertEqual(self.replay(policy, self.steps[:DUMPED]), [])
        Path(policy._character_dump_path).write_bytes(
            lzma.decompress((self.FIXTURE / "character-dump.txt.xz").read_bytes()))
        self.assertEqual(self.replay(policy, self.steps[DUMPED:CHECK + 1]), [])
        held = finale_prep.phase(policy)
        self.assertEqual((held.step, held.stopped), (finale_prep.TIDY, None), held.log)
        return held, self.steps[CHECK][1]()

    def prepared(self, held):
        """The simulated visit up to the phase's recall step, its set worn and its cap lifted.  The
        recall itself is not simulated: the simulator writes no dump and leaves the restored
        Wisdom drained, so the town shops for that potion again past this step."""
        town = self.visit(QUAFF)
        for _decision in range(120):
            town.run(1)
            if held.step == finale_prep.RECALL or held.stopped:
                break
        self.assertEqual((held.step, held.stopped), (finale_prep.RECALL, None), (held.log, town.rows))
        self.assertTrue(held.lifted)
        self.assertEqual(held.left, ())
        self.assertEqual(angband_finale.board_missing(self.policy, town.board), [])
        self.assertEqual([reason for _key, reason in town.rows if "blocked" in reason], [])
        self.assertEqual([event for event in town.events if event[0] in ("buy", "sell")], [])
        self.assertEqual([angband_finale.carried(town.board, kind)
                          for kind in (MANA, STAR, HEALING, RESISTANCE)], [15, 24, 21, 20])
        return town

    def test_the_visit_ends_in_the_finales_recall(self):
        policy = self.policy
        held, board = self.at_tidy()
        self.assertEqual(len(board.inventory), 20)
        self.assertEqual(town_pack_budget.drunk_next_slots(board), 1)
        self.assertEqual(finale_prep.room_short(policy, board), 2)
        self.assertEqual({item.tval for item in finale_prep.releases(policy, board)},
                         {TVAL_STAFF, TVAL_ARROW})
        with mock.patch.object(town_pack_budget, "drunk_next_slots", return_value=0):
            self.assertEqual(finale_prep.room_short(policy, board), 3)   # as recorded
        # The recorded visit had blocked the Home after three passes: the deposits open it again,
        # and no round is bought beside the 45 the tidy gives.
        self.assertNotIn(STORE_HOME, policy._town_visit_ledger.blocked_stores)
        self.assertEqual(policy._ammo_procurement_target(board), 45)
        self.prepared(held)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded pack with more stacks the finale uses
    def test_what_gives_way_to_the_supplies(self):
        """DECLARED CONSTRUCTED: more stacks of the finale's own, so the unused ones are too few: the
        restore potions, then the Resistance, then the town's reserve."""
        policy = self.policy
        held, board = self.at_tidy()
        unused = finale_prep.releases(policy, board)
        rod = next(item for item in board.inventory if finale_use.claim(policy, board, item) == "device")
        kept = [item for item in board.inventory if item not in unused]
        restoring = {(TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT[stat]) for stat in ("int", "con")}
        wisdom = (TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT["wis"])   # drunk next, never given
        star = finale_prep._home_stacks(policy, STAR)[0][1]
        for more, left, short in ((2, (), 0), (3, (RESISTANCE,), 0), (5, (RESISTANCE,), 2)):
            with self.subTest(more=more):
                held.left = ()
                finale_prep._go(policy, held, finale_prep.TIDY)
                crowded = replace(board, inventory=[*kept, *[rod] * more])
                given = []
                for _deposit in range(4):
                    finale_prep.tidy_done(policy, crowded, held)
                    if held.step != finale_prep.TIDY:
                        break
                    gone = finale_prep.releases(policy, crowded)
                    given += gone
                    crowded = replace(crowded, inventory=[i for i in crowded.inventory if i not in gone])
                self.assertEqual((held.step, held.left), (finale_prep.SUPPLIES, left), held.log)
                self.assertEqual(kinds(given), restoring | set(left))
                self.assertIn(wisdom, kinds(crowded.inventory))
                self.assertEqual(finale_prep.room_short(policy, crowded), short)
                targets = angband_finale.phase_targets(policy, crowded)
                self.assertFalse(set(left) & set(targets))
                self.assertLessEqual({MANA, STAR, HEALING, angband_finale.TELEPORT}, set(targets))
                for item in given:
                    if (item.tval, item.sval) in left:
                        self.assertEqual(angband_finale.carry_target(policy, crowded, item), 0)
                # The slots still short come out of the town's reserve, for the supplies alone.
                self.assertEqual(finale_prep.reserve_use(policy, crowded, star), short)
                self.assertEqual(finale_prep.reserve_use(policy, crowded, rod), 0)
                if short:
                    self.assertTrue(town_pack_budget.home_take_fits(crowded, star, 24, policy=policy))
                    with mock.patch.object(finale_prep, "reserve_use", return_value=0):
                        self.assertFalse(
                            town_pack_budget.home_take_fits(crowded, star, 24, policy=policy))

        # The Home refused both unused stacks: the restore potions go in their place.
        finale_prep._go(policy, held, finale_prep.TIDY)
        policy._home_rejected_deposits.update(policy._item_signature(item) for item in unused)
        finale_prep.tidy_done(policy, board, held)
        self.assertEqual((held.step, held.left), (finale_prep.TIDY, ()), held.log)
        self.assertTrue(finale_prep.tidy_routed(policy, board))
        self.assertEqual(kinds(finale_prep.releases(policy, board)), restoring)
        # Every other count carried: the supplies step does not wait for the kind left at Home.
        rows = {"carried": {"resistance": {"ready": False}, "star_healing": {"ready": True}}}
        for left, step in (((), finale_prep.SUPPLIES), ((RESISTANCE,), finale_prep.LOADOUT)):
            with (self.subTest(left=left), mock.patch.object(finale_prep, "routed", return_value=False),
                  mock.patch.object(finale_prep, "_kept_stack", return_value=None)):
                finale_prep._go(policy, held, finale_prep.SUPPLIES)
                held.left = left
                finale_prep.observe(policy, board, rows)
                self.assertEqual(held.step, step)


if __name__ == "__main__":
    unittest.main()
