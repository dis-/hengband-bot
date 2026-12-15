"""A drained experience is restored on its own, without a Potion of Experience (n1-a 550, 1216).

Measured on the server (n1-a life-550, Amberite Chaos Warrior, 2026-12-16): exp 353,825 of
max_exp 635,575, Lv31 after Lv33, drained by melee, gazes and nether breath.  The restore (user
2026-09-22) was wanted only for a carried or stored Potion of Experience, so every town visit
walked into the Temple and left the Restore Life Levels on the shelf.  Supervisor 2026-12-16:
the drain is a reason by itself when it is at least 5% of max_exp or the level is below the
highest reached (experience_restore.drain_wants_restore); one potion per visit, above the
departure supply reserve, drunk in town; never a departure requirement.

Boards (tests/extract_n1a_550_restore_exp_1216_fixture.py, fixture n1a-550-restore-exp-1216):
``visit`` -- the 02:54 town visit (exp 382,875 / 624,832, Lv32 of 33, 19,149 gold at the
Temple, whose page holds Restore Life Levels at 510); ``slight`` -- the 01:45 visit (exp
600,717 / 613,077, 2.0% below, Lv33 of 33; Temple page with the potion at 519).

Replayed by a fresh production policy primed on the slice's first board; every recorded
knowledge line is consumed in order and every recorded board decided in order (decisions whose
keys differ from the record still see the recorded next board).

Pins: (a) the record; (b) the drained visit walks to the Temple for the restore, the page names
the restore as its purchase, and outside the observed shelf owns the walk back in to buy it
(the purchase is composed on that second entry, which the recording does not hold); unfixed: no
claim, the page's purchase is the recorded Cure, no supplier; (c) the bought potion is kept on the
pack and drunk outside (unfixed: surplus, never drunk); (d) a 2% drain does nothing; (e) gold
short of the reserve buys none and the visit goes on; (f) a shelf without the potion ends the
look for the visit; (g) the 2026-09-22 Experience-potion behaviour is unchanged.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.cli import _consume_response_sequence
from hengbot.model import (STORE_TEMPLE, SV_POTION_EXPERIENCE, SV_POTION_RESTORE_EXP,
                           TVAL_POTION, InventoryItem, parse_snapshot)
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-restore-exp-1216"
BOARDS = ("player_turn", "store")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
VISIT_TEMPLE = 35   # source line 598: the Temple page, 19,149 gold
VISIT_OUTSIDE = 37  # source line 600: outside, after the recorded Cure purchase
SLIGHT_TEMPLE = 14  # source line 1606: the Temple page of the 2.0% drain


def _rows(case):
    return json.loads(lzma.decompress((FIXTURE / f"{case}.json.xz").read_bytes()).decode("utf-8"))


VISIT = _rows("visit")
SLIGHT = _rows("slight")


def _restore_letter(board):
    return next(item.letter for item in board.store.items
                if item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_EXP)


def _with_potion(board, sval, name):
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the potion the fixed visit bought (or a carried
    # Potion of Experience) added to the recorded pack
    letter = chr(ord("a") + len(board.inventory))
    potion = InventoryItem(slot=letter, name=name, count=1, tval=TVAL_POTION, sval=sval,
                           weight=4, aware=True, known=True)
    return replace(board, inventory=(*board.inventory, potion))


class RestoreExp550Test(unittest.TestCase):
    def replay(self, rows, upto):
        """The policy after every recorded line before ``upto``."""
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        primed = False
        keys = {}
        for line, raw in enumerate(rows[:upto]):
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
                continue
            if not primed:
                policy.prime(parse_snapshot(copy.deepcopy(raw), MONRACE))
                # The snapshots keep no ~f skill list; its values do not enter this decision.
                policy._skill_exp_cache = (0, 0, 99, None)
                policy._skill_exp_at_max = (True, True)
                primed = True
            keys[line] = self.decide(policy, self.board(policy, rows, line))[:2]
        return policy, keys

    @staticmethod
    def board(policy, rows, line):
        return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(rows[line]), MONRACE))

    @staticmethod
    def decide(policy, board):
        policy.observe_store_screen(board.store is not None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason, out.getvalue()

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        temple = parse_snapshot(copy.deepcopy(VISIT[VISIT_TEMPLE]), MONRACE)
        self.assertEqual(temple.store.store_type, STORE_TEMPLE)
        player = temple.player
        self.assertEqual((player.exp, player.max_exp, player.level, player.max_level),
                         (382875, 624832, 32, 33))
        self.assertTrue(player.exp_drained and player.level_drained)
        self.assertEqual(player.gold, 19149)
        self.assertFalse([item for item in temple.inventory if item.tval == TVAL_POTION
                          and item.sval in {SV_POTION_RESTORE_EXP, SV_POTION_EXPERIENCE}])
        self.assertEqual(next(item.price for item in temple.store.items
                              if item.sval == SV_POTION_RESTORE_EXP
                              and item.tval == TVAL_POTION), 510)
        slight = parse_snapshot(copy.deepcopy(SLIGHT[SLIGHT_TEMPLE]), MONRACE)
        self.assertEqual(slight.store.store_type, STORE_TEMPLE)
        self.assertEqual((slight.player.exp, slight.player.max_exp, slight.player.level,
                          slight.player.max_level), (600717, 613077, 33, 33))

    # (b) ----------------------------------------------------------------------------------
    def test_the_drained_visit_looks_at_the_temple_and_buys(self):
        policy, _keys = self.replay(VISIT, 1)
        arrival = self.board(policy, VISIT, 0)
        # Unfixed: False -- no Experience potion, so no restore was wanted.
        self.assertTrue(policy._experience_restore_check_wanted(arrival))
        policy, _keys = self.replay(VISIT, VISIT_TEMPLE - 1)
        key, reason, out = self.decide(policy, self.board(policy, VISIT, VISIT_TEMPLE - 1))
        # The walk to the Temple is the restore's one look (unfixed: no such claim).
        self.assertIn("experience-restore-check", policy._town_claim_categories, (key, reason))
        temple = self.board(policy, VISIT, VISIT_TEMPLE)
        # The page's wares: the recorded Cure first, then the restore (the recorded page after
        # the Cure, source line 599); unfixed: nothing after the Cure.
        self.assertEqual(policy._restore_life_levels_purchase(temple).letter,
                         _restore_letter(temple))
        after_cure = self.board(policy, VISIT, VISIT_TEMPLE + 1)
        ware = policy._next_purchase(after_cure)
        self.assertEqual(ware.letter, _restore_letter(after_cure))
        self.assertEqual(policy._purchase_quantity(after_cure, ware), 1)  # one per visit
        key, reason, out = self.decide(policy, temple)
        self.assertEqual(reason, "town-progress-invariant:continue-observed-shop")
        # Outside, the observed shelf owns the purchase: the walk back in to buy it.
        outside = self.board(policy, VISIT, VISIT_OUTSIDE)
        self.assertEqual(policy._experience_restore_supplier(outside), STORE_TEMPLE)
        key, reason, out = self.decide(policy, outside)
        self.assertIn("experience-restore", policy._town_claim_categories, (key, reason))

    # (c) ----------------------------------------------------------------------------------
    def test_the_bought_potion_is_kept_and_drunk_outside(self):
        policy, _keys = self.replay(VISIT, VISIT_OUTSIDE)
        board = _with_potion(self.board(policy, VISIT, VISIT_OUTSIDE), SV_POTION_RESTORE_EXP,
                             "経験値復活の薬")
        potion = board.inventory[-1]
        # Unfixed: 0 kept -- the potion was surplus for the sale and the Home deposit.
        self.assertEqual(policy._retention_reservation(board, potion), 1)
        self.assertFalse(policy._experience_restore_purchase_wanted(board))
        key, reason, out = self.decide(policy, board)
        # Unfixed: the visit walks on and the potion is never drunk.
        self.assertEqual(reason, "experience:quaff-restore-life-levels", out)
        self.assertIn(potion.slot, key)

    # (d) ----------------------------------------------------------------------------------
    def test_a_slight_drain_does_nothing(self):
        policy, keys = self.replay(SLIGHT, SLIGHT_TEMPLE)
        arrival = self.board(policy, SLIGHT, 0)
        self.assertFalse(policy._experience_restore_check_wanted(arrival))
        temple = self.board(policy, SLIGHT, SLIGHT_TEMPLE)
        self.assertFalse(policy._experience_restore_purchase_wanted(temple))
        letter = _restore_letter(temple)
        for _ in range(4):
            key, reason, out = self.decide(policy, temple)
            self.assertFalse(key.startswith(f"p{letter}"), (key, reason))
            if reason != "shop:in-store-buy":
                break

    # (e) ----------------------------------------------------------------------------------
    def test_gold_short_of_the_reserve_buys_none_and_goes_on(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the Temple page's gold lowered to just under
        # the departure supply reserve plus the restore's price
        policy, _keys = self.replay(VISIT, VISIT_TEMPLE)
        recorded = self.board(policy, VISIT, VISIT_TEMPLE)
        reserve = policy._required_departure_supply_reserve(recorded)
        self.assertIsNotNone(reserve)
        poor = replace(recorded, player=replace(recorded.player, gold=reserve + 509))
        self.assertTrue(policy._experience_restore_purchase_wanted(poor))
        self.assertIsNone(policy._restore_life_levels_purchase(poor))
        letter = _restore_letter(poor)
        for _ in range(4):
            key, reason, out = self.decide(policy, poor)
            self.assertFalse(key.startswith(f"p{letter}"), (key, reason))
            if reason != "shop:in-store-buy":
                break
        self.assertNotIn("blocked", reason)
        outside = self.board(policy, VISIT, VISIT_OUTSIDE)
        outside = replace(outside, player=replace(outside.player, gold=reserve + 509))
        key, reason, out = self.decide(policy, outside)
        self.assertNotIn("blocked", reason, out)
        self.assertFalse(policy._experience_restore_check_wanted(outside))

    # (f) ----------------------------------------------------------------------------------
    def test_a_shelf_without_the_potion_ends_the_look(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the Temple page without its Restore Life Levels
        policy, _keys = self.replay(VISIT, VISIT_TEMPLE)
        recorded = self.board(policy, VISIT, VISIT_TEMPLE)
        bare = replace(recorded, store=replace(recorded.store, items=tuple(
            item for item in recorded.store.items
            if not (item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_EXP))))
        for _ in range(4):
            key, reason, out = self.decide(policy, bare)
            if reason != "shop:in-store-buy":
                break
        self.assertNotIn("blocked", reason)
        outside = self.board(policy, VISIT, VISIT_OUTSIDE)
        self.assertFalse(policy._experience_restore_check_wanted(outside))
        self.assertIsNone(policy._experience_restore_supplier(outside))

    # (g) ----------------------------------------------------------------------------------
    def test_the_experience_potion_rule_is_unchanged(self):
        """Constructed (``_with_potion``): a carried Potion of Experience added to the 2.0%
        drain's pack; the 2026-09-22 rule restores any drain first."""
        policy, _keys = self.replay(SLIGHT, SLIGHT_TEMPLE)
        temple = _with_potion(self.board(policy, SLIGHT, SLIGHT_TEMPLE), SV_POTION_EXPERIENCE,
                              "経験の薬")
        self.assertTrue(policy._experience_restore_purchase_wanted(temple))
        self.assertIsNotNone(policy._restore_life_levels_purchase(temple))


if __name__ == "__main__":
    unittest.main()
