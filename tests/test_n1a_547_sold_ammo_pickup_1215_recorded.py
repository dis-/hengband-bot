"""A town pile of the ammunition this visit's weight relief sold is not loot (n1-a life-547, 1215).

Recorded (tests/extract_town_stops_1215_fixture.py ``rebuy``, ``town-stops-1215-rebuy``): n1-a
life-547 (Amberite Chaos Warrior Lv33, a heavy crossbow worn) stopped in town at 2026-12-15
05:25:32 on town:blocked:overweight-surplus-rebuy-loop (decision 83384, response line 76).  The
visit's weight relief sold plain bolts twice (``town:overweight-surplus-sold:home-full``: 39 -> 36
at line 7, 35 -> 27 at line 60); between them the Home take of the mining set's five Treasure
Detection scrolls (``home:atomic-withdraw``, line 36) put the pack over again, and one bolt was
fired at a town monster (``ranged:fire-target``, 36 -> 35 at line 56).  After the second sale the
floor loot walked to a potion pile at (34,82) and then to that bolt at (32,81) and picked it up
(``seek-loot`` decisions 83371-83381, 27 -> 28 at line 72); the relief, choosing the bolts again,
read 28 carried above the 27 its sale left as a rebuy and stopped.

The two rules that disagreed: the relief's sale (policy_home ``_overweight_surplus_sale_key``,
``_overweight_surplus_candidates``) trims the rounds for the visit, and every Home take
(home_take_admission ``SOLD_THIS_VISIT``) and purchase (``_ammo_procurement_target``) reads that
trim (``_overweight_surplus_sold`` / ``_sold_ammo``); the floor loot (policy_helpers
``_floor_pile_is_junk`` -> ``_known_loot`` -> ``_normal_loot_key``) did not.  Now it reads the same
trim (``_town_pile_of_sold_ammunition``).

Pins: (a) the recording; (b) the board after the potion was taken (line 70, the recorded walk
to the bolt): not ``seek-loot`` (unfixed: ``seek-loot``); (c) the recorded boards from the sale
page to the Home page (60-75): the bolt's cell is never loot (unfixed: it is from line 63) and
no answer is town:blocked.  The potion pile stays loot.

DECLARED RECONSTRUCTED: a fresh production policy primed on the Weaponsmith page after the second
sale (line 60), every recorded knowledge line consumed first.  DECLARED CONSTRUCTED: the visit's
sale ledger (``_overweight_surplus_ledger``: the plain bolts' identity, the counts 36 and 27 its
two sales left, read from lines 7 and 60), which the live process kept in a runtime file the
capture does not hold.  The boards 61-75 are the recorded walk; where the fixed policy answers
with another key the board still follows the record, so the pins read only what each answer is.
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

from hengbot.cli import _consume_response_sequence
from hengbot.model import TVAL_BOLT, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1215-rebuy"
STOP = "town:blocked:overweight-surplus-rebuy-loop"
BOARDS = ("player_turn", "store")
SALE_PAGE = 60      # the Weaponsmith page after the second sale (35 -> 27)
FIRST_OUTSIDE = 61  # the first board outside, recorded seek-loot
POTION_TAKEN = 70   # the potion pile gone, the recorded walk on to the bolt
PICKED = 72         # the board that shows the bolt picked up (27 -> 28)
HOME_PAGE = 75      # recorded home:leave-for-pending-withdraw
STOP_BOARD = 76     # decision 83384
PLAIN_BOLT = "クロスボウの矢 (1d5) (+0,+0)"


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _bolts(board):
    return sum(item.count for item in board.inventory if item.name.startswith(PLAIN_BOLT))


class SoldAmmoPickupTest(unittest.TestCase):
    def policy(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        first = self.board(SALE_PAGE)
        policy.prime(first)
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        bolt = next(item for item in first.inventory if item.name.startswith(PLAIN_BOLT))
        identity = policy._sale_item_identity(bolt)
        policy._overweight_surplus_ledger = {
            "epoch": policy._town_visit_epoch, "sold": [identity],
            "sold_counts": [[list(identity), 36], [list(identity), 27]]}
        return policy

    @staticmethod
    def board(line):
        return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

    def decide(self, policy, line):
        board = policy.with_known_skill_exp(self.board(line))
        policy.observe_store_screen(board.store is not None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason, board

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        last = DECISIONS[-1]
        self.assertEqual((last["sequence"], last["key"], last["reason"]), (83384, "9", STOP))
        self.assertEqual(last["turn"], RESPONSES[STOP_BOARD]["turn"])
        self.assertEqual([_bolts(self.board(line)) for line in (6, 7, 55, 56, 59, 60, 71, PICKED)],
                         [39, 36, 36, 35, 35, 27, 27, 28])
        by_turn = {row["turn"]: row["reason"] for row in DECISIONS}
        self.assertEqual(by_turn[RESPONSES[FIRST_OUTSIDE]["turn"]], "seek-loot")
        piles = [grid.object_tvals for grid in self.board(FIRST_OUTSIDE).grids.values()
                 if grid.object_count > 0]
        self.assertIn([TVAL_BOLT], [list(tvals) for tvals in piles])

    def walk(self):
        """(line, key, reason, bolt cells known as loot, other piles known as loot) per board."""
        policy = self.policy()
        rows = []
        for line in range(SALE_PAGE, HOME_PAGE + 1):
            key, reason, board = self.decide(policy, line)
            piles = {grid.position: set(grid.object_tvals) for grid in board.grids.values()
                     if grid.object_count > 0}
            known = set(policy._known_loot)
            rows.append((line, key, reason,
                         {cell for cell, tvals in piles.items() if tvals == {TVAL_BOLT}} & known,
                         {cell for cell, tvals in piles.items() if tvals != {TVAL_BOLT}} & known))
        return rows

    # (b) ----------------------------------------------------------------------------------
    def test_the_walk_on_to_the_bolt_is_not_taken(self):
        rows = {row[0]: row for row in self.walk()}
        # Unfixed: seek-loot, as recorded.
        self.assertNotEqual(rows[POTION_TAKEN][2], "seek-loot", rows[POTION_TAKEN])
        self.assertTrue([row for row in rows.values() if row[4]], rows)  # the potion stays loot

    # (c) ----------------------------------------------------------------------------------
    def test_the_bolt_is_never_loot_and_nothing_stops(self):
        rows = self.walk()
        # Unfixed: the bolt's cell is known loot from line 63.
        self.assertFalse([row for row in rows if row[3]], rows)
        self.assertFalse([row for row in rows if (row[2] or "").startswith("town:blocked")], rows)


if __name__ == "__main__":
    unittest.main()
