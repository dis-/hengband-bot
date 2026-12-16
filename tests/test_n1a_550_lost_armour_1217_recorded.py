"""n1-a life-550: the Home body armour the 60F landing needs is taken out for its inscription.

Recorded (tests/extract_n1a_550_lost_armour_1217_fixture.py, ``n1a-550-lost-armour-1217``):
n1-a life-550 (Amberite Chaos Warrior Lv43, build bot-095e0a105), the restarted process of
2026-12-17 01:54:26-01:55:03, decisions 0-20.  The curse's dark aura had broken the worn
ウルクのパーシャル・プレート・メイル {r酸電火冷破} into (粗悪品)パーシャル・プレート・メイル [0,-7]; the 60F
landing missed resist_elec and resist_fire.  The band-69 set wore the Home's ウルクの汚れたボロ服
(+3,+4) [1,+14] (known, not fully identified), which waits for its random-teleport inscription
(blocker pending-random-teleport-suppression).  At decision 12 an identification batch that was
never taken deferred every incomplete Home piece, this one among them
(town-item-processing-missing-pending).  The inscription's producer refused the deferred piece
(and the pack's 3 free slots), so the exchange held with no session, the Home passes closed as
home:route-claim-unfulfilled (14, 17) and the town end stopped as
town:blocked:survival:depth_abilities (20).

Fix (suppression_take): the deferral made for identification does not refuse the take of a piece
recovering a missing depth ability (retried once this visit), the take may use the recovery's
pack reserve, and a piece whose take failed is left out of the search.

Pins: (a) decision 13 (outside, walking to the Home; the dump's calibration is read by its
``choose_key``): the piece's deferral on the record; ``choose_key`` keeps the recorded walk, the
search's target is the band-69 set wearing the piece with the blocker, and the take is armed
(``_home_pending_item``); on the Home page of decision 14 the take admission accepts it and the page
does not close as home:route-claim-unfulfilled (bot-095e0a105's answer); (b) a failed take of the
piece: the search chooses a set without it.  The stop board (20) is not pinned: the branch leaves the record at 14.

DECLARED RECONSTRUCTED: the calibration is the arrival's sidecar (Lv42) and decision 12's dump is
the game's 01:54:33 dump copied from the server, written to the restored dump path after that
decision (the replay has no game to write it).  (b) rewrites the piece's deferral site to a failed
take.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import equipment_target, town_pack_budget
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from tests.support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-lost-armour-1217"
PIECE = "ウルクの汚れたボロ服"
DUMP_ROW, HOME_ROW = 12, 14


def quiet(call):
    with contextlib.redirect_stdout(io.StringIO()):
        return call()


class LostArmour550Test(unittest.TestCase):
    def replay_to(self, last_row):
        """The policy and the board of ``last_row``, the rows before it replayed through
        ``choose_key`` as the live CLI ran them (each recorded key and reason asserted)."""
        policy, board, _rest = self.replay_from_arrival(last_row)
        return policy, board

    def replay_from_arrival(self, last_row):
        """``replay_to``, with the journal's later (recorded, board supplier) pairs."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        driver = cli_driver(scratch)
        policy, _rows, decisions = load(FIXTURE, scratch, driver=driver)
        # The Home history is this test's own (home_disposal refuses to shrink a longer one).
        (scratch / "runtime" / "home").mkdir()
        policy._home_disposal.relocate(scratch / "runtime" / "home")
        pairs = iter(decisions)
        for recorded, supply in pairs:
            board = supply()
            if recorded["row"] == last_row:
                self.recorded = recorded
                return policy, board, pairs
            chosen = quiet(lambda: policy.choose_key(board))
            key = driver(policy, board, chosen)
            self.assertEqual((chosen, policy.last_reason), (recorded["key"], recorded["reason"]),
                             recorded["row"])
            if recorded["row"] == DUMP_ROW:
                Path(policy._character_dump_path).write_bytes(
                    lzma.decompress((FIXTURE / "dump-0154.txt.xz").read_bytes()))
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        raise AssertionError(f"row {last_row} not in the journal")

    @staticmethod
    def body(policy, board):
        # choose_key's own board: the ~f skill list filled in (the raw board refuses a search).
        board = policy._with_cached_skill_exp(board)
        prep = quiet(lambda: policy._prepare_equipment_optimization(board))
        return prep, prep.result.best.loadout.item_at("body")

    # (a) ------------------------------------------------------------------------------------
    def test_home_trip_takes_body_piece(self):
        policy, board, rest = self.replay_from_arrival(HOME_ROW - 1)
        self.assertIsNone(board.store)
        self.assertEqual(len(board.inventory), 20)
        signature = next(s for s in policy._deferred_home_item_sites if s[0].startswith(PIECE))
        self.assertEqual(policy._deferred_home_item_sites[signature],
                         "town-item-processing-missing-pending")
        # The walk to the Home is the recorded one; it now carries the armed take.
        key = quiet(lambda: policy.choose_key(board))
        self.assertEqual((key, policy.last_reason), (self.recorded["key"], self.recorded["reason"]))
        prep, body = self.body(policy, board)
        self.assertEqual(prep.result.chosen_depth, 69)
        self.assertEqual(prep.blockers, ("pending-random-teleport-suppression",))
        self.assertEqual(body.origin, "home")
        self.assertFalse(body.item.fully_known)
        self.assertEqual(policy._item_signature(body.item), signature)
        self.assertEqual(policy._home_pending_item, signature)
        self.assertNotIn(signature, policy._deferred_home_items)
        policy.confirm_key_posted(key)
        recorded, supply = next(rest)
        self.assertEqual(recorded["reason"], "home:route-claim-unfulfilled")
        board = supply()
        self.assertTrue(town_pack_budget.home_take_fits(board, body.item, 1, policy=policy))
        quiet(lambda: policy.choose_key(board))
        self.assertNotEqual(policy.last_reason, "home:route-claim-unfulfilled")
        self.assertEqual(policy._home_pending_item, signature)

    # (b) ------------------------------------------------------------------------------------
    def test_failed_take_search_chooses_without_piece(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the piece's deferral site set to a failed take
        policy, board = self.replay_to(HOME_ROW - 1)
        quiet(lambda: policy.choose_key(board))   # reads the dump's calibration (see (a))
        _prep, body = self.body(policy, board)
        self.assertTrue(body.item.name.startswith(PIECE))
        signature = policy._item_signature(body.item)
        policy._deferred_home_items.add(signature)
        policy._deferred_home_item_sites[signature] = "atomic-withdraw-observed-failure"
        equipment_target.invalidate_loadout_search(policy)
        _prep, chosen = self.body(policy, board)
        self.assertFalse(chosen.item.name.startswith(PIECE), chosen.item.name)


if __name__ == "__main__":
    unittest.main()
