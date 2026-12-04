"""Property: the weight answers and the relief's disposal agree on recorded town boards.

The class (maintainability review 2026-12-03, recurrence A, and n1-a life-546 2026-12-04 12:47):
the Home take admission (town_pack_budget ``home_take_fits``) and the weight relief
(overweight_departure, policy_home ``_overweight_surplus_sale_key``) are separate owners.  The
admission let a take in on a shed the relief then could not make (reserved quantities the
reservation refuses), and the relief's last step read the same shed as still possible, so no owner
deposited, shed or departed and the town end stopped on inventory_weight_ready.

Two properties, on every recorded town board of the weight fixtures (each replayed through the
public ``choose_key`` posting the recorded keys, ``SOURCES``):

P1 (take): a Home take ``home_take_fits`` admits leaves a load the relief can depart with: on the
   board after the take (the item added as a new pack stack), the load is within the tolerated
   weight (overweight_departure ``tolerated_weight``) once every quantity the reservation lets the
   relief dispose of (item_reservation ``reservation_verdict`` for the relief's own sink, an upper
   bound of any shed) is gone.  Checked independently of ``shed_candidates``.
P2 (end): an overweight board outside a store with nothing pressing (full hit points, no hostile),
   with the town end's weight leaf named (``survival:inventory_weight_ready``), is answered by the
   ladder (``blocked_relief``): a key or the departure, never the halt.

DECLARED CONSTRUCTED: the after-board of P1 (the Home item appended to the pack) and P2's named
leaf on boards where the town end did not name it.  The revert tests patch the 2026-12-04 fix out
and find the recorded violation on n1-a life-546's rows 169 (P1) and 180 (P2).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import overweight_departure, town_pack_budget
from hengbot.item_reservation import reservation_verdict
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from test_n1a_546_weight_halt_1204_recorded import post, reverted

FIXTURES = Path(__file__).with_name("fixtures")
# (fixture, the row after which the row's character dump is written, or None)
SOURCES = (
    ("n1a-546-weight-halt-1204", 109),
    ("n1a-546-weight-ready-1130", None),
    ("n1a-546-weight-halt-1201", None),
    ("n1a-545-weight-ready-1128", None),
)
VIOLATING = "n1a-546-weight-halt-1204"
TAKE_ROW = 169
STOP_ROW = 180
LEAF_HALT = "survival:" + overweight_departure.WEIGHT_LEAF


def disposable_weight(policy, board) -> int:
    """The most the relief may shed from ``board``: every quantity the reservation lets its own
    disposal (overweight_departure ``DISPOSAL_OWNER``/``DISPOSAL_SINK``) take."""
    total = 0
    for item in board.inventory:
        verdict = reservation_verdict(policy, board, item, overweight_departure.DISPOSAL_OWNER,
                                      overweight_departure.DISPOSAL_SINK)
        if verdict.owner is None and item.weight > 0:
            quantity = item.count if verdict.quantity is None else verdict.quantity
            total += item.weight * max(0, min(item.count, quantity))
    return total


def take_violations(policy, board) -> list[str]:
    """P1 on ``board``: the admitted Home takes whose after-board cannot depart."""
    limit = policy._inventory_weight_limit(board)
    if limit is None or not board.in_town or not policy._home_knowledge_current:
        return []
    tolerated = overweight_departure.tolerated_weight(limit)
    load = policy._inventory_weight(board)
    out = []
    for item in policy._home_knowledge_items:
        added = max(0, item.weight)
        if load + added <= tolerated:
            continue
        if not town_pack_budget.home_take_fits(board, item, 1, policy=policy):
            continue
        stack = replace(item, count=1, slot=chr(ord("a") + len(board.inventory)))
        after = replace(board, inventory=[*board.inventory, stack])
        left = policy._inventory_weight(after) - disposable_weight(policy, after)
        if left > tolerated:
            out.append(f"turn {board.turn}: take {item.name} -> {load + added} "
                       f"(tolerated {tolerated}, {left} after every disposable quantity)")
    return out


def end_violation(checkpoint, board) -> str | None:
    """P2 on ``board`` (the policy restored from ``checkpoint``)."""
    policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
    if (not board.in_town or board.store is not None or not policy._inventory_overweight(board)
            or board.player.hp < board.player.max_hp or policy._physical_hostiles(board)):
        return None
    overweight_departure.name_halt(policy, LEAF_HALT)
    with contextlib.redirect_stdout(io.StringIO()):
        answer = overweight_departure.blocked_relief(policy, board)
    if answer is overweight_departure.UNANSWERED:
        return (f"turn {board.turn}: {policy._inventory_weight(board)} on "
                f"{policy._inventory_weight_limit(board)} names the halt "
                f"{policy._town_blocked_reason!r}")
    return None


def survey(name, dump_row, *, rows=None):
    """(P1 violations, P2 violations) over the fixture's recorded boards (``rows``: only those)."""
    takes, ends = [], []
    with TemporaryDirectory() as raw:
        scratch = Path(raw)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURES / name, scratch, driver=driver)
        for index, (row, supply) in enumerate(steps):
            board = supply()
            if rows is None or index in rows:
                takes += [f"{name} row {index}: {line}" for line in take_violations(policy, board)]
                if board.store is None and policy._inventory_overweight(board):
                    found = end_violation(checkpoint_bytes(policy), board)
                    if found:
                        ends.append(f"{name} row {index}: {found}")
            if rows is not None and index >= max(rows):
                break
            with contextlib.redirect_stdout(io.StringIO()):
                driver(policy, board, policy.choose_key(board))
            post(policy, row["key"])
            if index == dump_row:
                Path(policy._character_dump_path).write_bytes(lzma.decompress(
                    (FIXTURES / name / f"character-dump-step{dump_row}.txt.xz").read_bytes()))
    return takes, ends


class WeightAnswerPropertyTest(unittest.TestCase):
    def test_recorded_town_boards_hold_both_properties(self):
        for name, dump_row in SOURCES:
            with self.subTest(fixture=name):
                takes, ends = survey(name, dump_row)
                self.assertEqual(takes, [])
                self.assertEqual(ends, [])


class WeightAnswerPropertyRevertTest(unittest.TestCase):
    """With the 2026-12-04 fix patched out, the properties find n1-a life-546's violations."""

    def test_the_reverted_answers_break_both_properties(self):
        with reverted():
            takes, ends = survey(VIOLATING, 109, rows={TAKE_ROW, STOP_ROW})
        self.assertTrue(any(f"row {TAKE_ROW}:" in line and "ナイン" in line for line in takes),
                        takes)
        self.assertTrue(any(f"row {STOP_ROW}:" in line for line in ends), ends)


if __name__ == "__main__":
    unittest.main()
