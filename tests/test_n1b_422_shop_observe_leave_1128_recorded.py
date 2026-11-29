"""The light out in town is bought before the mining kit's reserve, and no producer walks back into
a shop whose page composes nothing (n1-b life-422, MAINTAINABILITY.md 2-3).

Recorded (tests/extract_n1b_422_shop_observe_leave_1128_fixture.py,
``n1b-422-shop-observe-leave-1128``): the town-arrival checkpoint of 2026-11-28 23:30:09 (Klackon
Magic-Eater CL3, build bot-482cacd58, arrival turn 24414), 102 rows.  The worn torch has 0 turns
(light radius 0), the gold is 75, the fundraising set is ``scavenge`` and the mining kit's reserve
(``_fundraising_kit_reserve``) is 85: a digger's price the scavenge set does not buy.  The light
restore (policy_supply ``_town_light_restore_key``, requester survival) named the General Store
(the oil row's store); on its page the composer (``_next_purchase``) refused the Brass Lantern (56)
and the torches (3) for the reserve ("reserved"), so the page left (shop:observe-and-leave, row 50).
Outside, the light restore named the store again on every board: 44 rounds of observe-and-leave and
approach, then town:blocked:stage-deadline:buy.  The router had already skipped the store on the
same page's dry run (shelf evidence: absent, unaffordable); the light restore did not ask it.

The fix: (1) a light ware that gives light back while the worn light is inadequate (light_ready's
adequacy) comes before the kit's reserve, as one trip's food does (``_light_restores``); (2) every
producer naming its shop reads the shop page's dry run, the composer's own answer
(``_store_observed_unavailable``); (3) a shop left after observing twice at the same gold and pack
is settled for the visit (``_note_observed_without_operation``, TOWN_CYCLE_BREAK_LIMIT).

Rows 0-49 replay through the public ``choose_key`` posting the recorded key with the three parts
of the fix reverted (they reproduce); the fix then decides row 50 from that checkpoint.  With the
fix the arrival itself goes to the General Store first (row 0): the light is buyable.
DECLARED CONSTRUCTED: the purchase's reply (row-50 page with the lantern in the pack, the gold less
its price, then the row-49 outside board at the store's entrance with that pack), and the wield's
reply (the lantern worn, light radius 2).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import InventoryItem, Position, STORE_GENERAL
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from hengbot.policy_shop import OBSERVED_WITHOUT_OPERATION_LIMIT
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-422-shop-observe-leave-1128"
OUTSIDE_ROW, PAGE_ROW, STOP_ROW = 49, 50, 101
LEAVE = ("\x1b", "shop:observe-and-leave")
STOP_REASON = "town:blocked:stage-deadline:buy"
ENTRANCE = Position(31, 119)
LANTERN_LETTER = "i"
LOOP_ROWS = 30  # the recorded rows after the first entry the revert is driven through


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        key = policy.choose_key(board)
    return key, policy.last_reason, out.getvalue()


def no_light_first():
    return mock.patch.object(HengbotPolicy, "_light_restores", lambda *_args: False)


def no_dry_run_answer():
    """Revert of (2): only the settled-store ledgers answer, as before (the round count's
    settlement, read by every route since n1-b life-424 2026-11-29)."""
    return mock.patch.object(
        HengbotPolicy, "_store_observed_unavailable",
        lambda self, store, _requester, router, snapshot=None: (
            self._store_settled_for_visit(store, snapshot)
            or (not router
                and store in self._town_visit_ledger.nonhome_attempted_without_effect)))


def no_round_count():
    return mock.patch.object(HengbotPolicy, "_note_observed_without_operation", lambda *_a: None)


def replay(scratch, *patches, through=PAGE_ROW):
    """Decide rows 0..``through`` (posting the recorded key); (decided, journal, boards,
    checkpoint before ``PAGE_ROW``)."""
    with contextlib.ExitStack() as stack:
        for patch in patches:
            stack.enter_context(patch)
        policy, journal, steps = load(FIXTURE, scratch)
        decided, boards, checkpoint = [], {}, None
        for row, (recorded, supply) in enumerate(steps):
            if row > through:
                break
            board = supply()
            boards[row] = board
            if row == PAGE_ROW:
                checkpoint = checkpoint_bytes(policy)
            key, reason, _ = decide(policy, board)
            decided.append((key, reason))
            post(policy, recorded["key"])
        return decided, journal, boards, checkpoint


class ShopObserveLeave422RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        root = Path(cls.scratch.name)
        for name in ("revert", "counted"):
            (root / name).mkdir()
        loop_end = PAGE_ROW + LOOP_ROWS
        cls.revert, cls.journal, cls.boards, cls.checkpoint = replay(
            root / "revert", no_light_first(), no_dry_run_answer(), no_round_count(),
            through=loop_end)
        (root / "fix").mkdir()
        cls.fix_first, _, _, _ = replay(root / "fix", through=0)
        cls.counted, _, _, _ = replay(root / "counted", no_light_first(), no_dry_run_answer(),
                                      through=loop_end)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def recorded(self, row):
        return self.journal[row]["key"], self.journal[row]["reason"]

    def test_the_replay_follows_the_record_to_the_page(self):
        self.assertEqual(self.recorded(PAGE_ROW), LEAVE)
        self.assertEqual(self.journal[STOP_ROW]["reason"], STOP_REASON)
        self.assertEqual([row for row, decided in enumerate(self.revert[:PAGE_ROW])
                          if decided != self.recorded(row)], [])
        page = self.boards[PAGE_ROW]
        self.assertEqual(page.store.store_type, STORE_GENERAL)
        policy = restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)
        self.assertEqual(page.player.gold, 75)
        self.assertEqual(policy._fundraising_mode, "scavenge")
        self.assertEqual(policy._fundraising_kit_reserve(page), 85)
        self.assertEqual(policy._worn_light(page).fuel, 0)

    def test_the_lantern_is_bought_on_the_first_entry(self):
        policy = restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)
        key, reason, _ = decide(policy, self.boards[PAGE_ROW])
        self.assertEqual((key, reason), ("pi1\r\r", "shop:in-store-buy"))

    def test_the_arrival_goes_for_the_light_first(self):
        # The recorded row 0 travelled to the Magic shop ('&'); the light is buyable now.
        self.assertEqual(self.recorded(0), ("\x1b`n&.", "shop:travel"))
        self.assertEqual(self.fix_first[0], ("\x1b`n!.", "shop:travel"))

    def test_revert_leaves_the_page_and_walks_back_in(self):
        # Without the fix the replay decides the recorded rows past the page: leave, walk back
        # in, leave again (rows 50-54).  Further on the replay's own idle retirement
        # (town:blocked:owner-retired) answers where the live bot kept alternating.
        rows = range(PAGE_ROW, PAGE_ROW + 1 + OBSERVED_WITHOUT_OPERATION_LIMIT + 2)
        self.assertEqual([self.revert[row] for row in rows], [self.recorded(row) for row in rows])
        self.assertEqual(sum(1 for row in rows if self.revert[row] == LEAVE),
                         OBSERVED_WITHOUT_OPERATION_LIMIT)

    def test_the_round_count_alone_ends_the_alternation(self):
        rows = self.counted[PAGE_ROW:]
        entries = [index for index, decided in enumerate(rows) if decided == LEAVE]
        self.assertEqual(len(entries), OBSERVED_WITHOUT_OPERATION_LIMIT)
        after = rows[entries[-1] + 2]
        self.assertNotEqual(after, self.recorded(PAGE_ROW + entries[-1] + 2))
        self.assertTrue(after[0], after)
        self.assertFalse(after[1].startswith("town:blocked"), after)

    def test_after_the_lantern_the_visit_goes_on(self):
        policy = restore_checkpoint_bytes(HengbotPolicy, self.checkpoint)
        page = self.boards[PAGE_ROW]
        key, reason, _ = decide(policy, page)
        self.assertEqual((key, reason), ("pi1\r\r", "shop:in-store-buy"))
        post(policy, key)
        ware = next(item for item in page.store.items if item.letter == LANTERN_LETTER)
        lantern = InventoryItem(slot="f", name=ware.name, count=1, tval=ware.tval, sval=ware.sval,
                                aware=True, known=True, fuel=ware.fuel, weight=ware.weight)
        bought = replace(page, inventory=tuple(page.inventory) + (lantern,),
                         player=replace(page.player, gold=page.player.gold - ware.price),
                         turn=page.turn + 3)
        key, reason, _ = decide(policy, bought)
        self.assertEqual((key, reason), ("\x1b", "shop:in-store-done"))
        post(policy, key)
        outside = self.boards[OUTSIDE_ROW]
        outside = replace(outside, inventory=bought.inventory, turn=bought.turn + 3,
                          player=replace(outside.player, gold=bought.player.gold,
                                         position=ENTRANCE))
        key, reason, _ = decide(policy, outside)
        self.assertEqual((key, reason), ("wf", "wield-light"))
        post(policy, key)
        torch = next(item for item in outside.equipment if item.slot == "light")
        lit = replace(
            outside, light_radius=2, turn=outside.turn + 10,
            equipment=tuple(replace(lantern, slot="light", is_equipment=True)
                            if item.slot == "light" else item for item in outside.equipment),
            inventory=tuple(item for item in outside.inventory if item.slot != "f")
            + (replace(torch, slot="f", is_equipment=False),))
        key, reason, _ = decide(policy, lit)
        self.assertTrue(key, reason)
        self.assertEqual(reason, "shop:travel")
        self.assertNotEqual(policy._shopping_approach_store_type, STORE_GENERAL)


if __name__ == "__main__":
    unittest.main()
