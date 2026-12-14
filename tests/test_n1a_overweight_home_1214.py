"""A weight halt named while the load was over is released once the load is back within the
visit's waiver (n1-a life-546, 2026-12-14, recorded).

n1-a life-546 (Amberite Rogue Lv50, build bot-04840b922) stopped in town 2026-12-14 10:13:37
(turn 21036854) under town:blocked:overweight-home-unreachable, pack 22 of 23, Home 240 of 240,
219.5 lb of a 185.0 lb limit: no speed lost (player-speed.cpp:43-51; the tolerated weight is
221.9 lb, overweight_departure ``tolerated_weight``).

What happened (bot-stdout.log and bot-decisions of the capture):

* the relief had nothing legal left at 220.5 lb and gave way (``<overweight-departure-waived>
  cause=no-legal-relief weight=2205 limit=1850 allowed=2219``);
* the visit then bought two stacks (decisions 53400-53401, ``ph2`` ``pf2``) admitted by the
  weight answer (``addition_departs``: the unsellable 歌集 could be shed after), 222.5 lb, past the
  waiver's 221.9 lb, so the load was over the limit again and Home's route terminal
  (``HOME_ROUTE_TERMINAL``) was named;
* the relief walked Home (nothing to deposit: the Home is full), then the Bookstore, which refused
  the Lv3 歌集[リヴェンデルの竪琴] (shop:unsellable-leave), and destroyed it outside (``01ke``):
  219.5 lb, within the waiver again (overweight_departure ``waiver``), so ``_inventory_overweight``
  read False;
* Home's terminal is a permanent value of the ``_town_blocked_reason`` latch, so it stayed named;
  ``blocked_relief`` answered only an overweight board and left the halt to ``_town_blocked_key``,
  which stopped the bot.

Fix (overweight_departure ``settled_halt``): a weight halt on a board within the limit or the
waiver is settled: Home's terminal (and the town end's weight leaf) is released and the visit
departs.  The departure minimum's own halt keeps its other causes.

Recorded: tests/fixtures/n1a-overweight-home-1214/capture.json.xz
(tests/extract_n1a_overweight_home_1214_fixture.py): the destruction board (222.5 lb) and the stop
board (219.5 lb), the decisions, and the visit's waivers.  The capture has no town-arrival
checkpoint: a fresh policy is primed on the stop board.
DECLARED RECONSTRUCTED from the capture: the visit's waiver (the last ``<overweight-departure-
waived>`` line, given in this visit) and the named terminal (the stop's reason).
DECLARED CONSTRUCTED: the skill list, the Home as full (the 240/240 capacity fact) with a shelf of
one copy of the third Sorcery book (the stop's retention row reserves 1 of the 12 carried, so one
is at Home), the worn loadout as the optimizer's answer, the realm-book list reads as spent
(a fresh process reads each book's list first), and one warm-up decision on the stop board (the
fresh process's first board begins the town visit and resets the visit's fields).

Pins: (a) with Home's terminal named on the stop board, the stop's own rung
(``_town_blocked_key``; the stop row's chain choose_key -> _decide -> _town_special_key ->
_town_blocked_key) names no ``town:blocked:`` halt and releases the terminal, and the relief chain
(``blocked_relief``) answers it; the departure minimum's halt is not released by the settled
weight.  The stop board's ``choose_key`` decision is also a key and no halt, but on the fresh
policy it does not reach that rung (its quest knowledge is the repository's, so it decides a
fixed-quest return first): the rung is asked directly.  (b) counter-case, without the waiver (the
stop board over the limit, the halt named): the weight's disposal chooses none of the own realm
books (12-07) or the reserved supplies, and no key the drive composes sells or destroys one.

Revert (checked 2026-12-14): with ``settled_halt`` reverted (``blocked_relief`` answering only an
overweight board), ``test_the_stop_boards_blocked_key_names_no_halt`` decides
town:blocked:overweight-home-unreachable on the stop board (the recorded stop) and
``test_the_relief_chain_answers_the_settled_halt`` gets ``UNANSWERED``.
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

import hengbot.policy  # noqa: F401 -- import order (circular import when run alone)
from hengbot import overweight_departure, realm_spell_book, realm_spells
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-overweight-home-1214" / "capture.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DESTROY, STOP = "29", "31"
STOP_REASON = "town:blocked:" + overweight_departure.HOME_ROUTE_TERMINAL
SONGBOOK = "Lv3 歌集[リヴェンデルの竪琴]"
THIRD_BOOK = 2
DECISIONS = 12


def _board(index, edit=None):
    raw = copy.deepcopy(DATA["boards"][index])
    if edit is not None:
        edit(raw)
    return parse_snapshot(raw, MONRACE)


def _policy_on(test, board, *, waiver=True):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    policy = _policy(Path(holder.name), MONRACE)
    with contextlib.redirect_stdout(io.StringIO()):
        policy.prime(board)
        # DECLARED CONSTRUCTED (module docstring).
        policy.consume_skill_knowledge({"player": {"level": board.player.level},
                                        "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                                 {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._in_store_ops_enabled = True
    setattr(policy, realm_spell_book.RESUME_ATTEMPTS,
            {book: (realm_spell_book.RESUME_READ_ATTEMPTS, 0) for book in realm_spells.CAST_BOOKS})
    with contextlib.redirect_stdout(io.StringIO()):
        # The fresh process's first board begins its town visit (town_visit ``TownVisit.begin``
        # resets the visit's fields, the named halt and the Home capacity fact among them): one
        # decision on the board first, then the visit's state below.
        key = policy.choose_key(policy.with_known_skill_exp(board))
        if key:
            policy.confirm_key_posted(key)
        third = next(item for item in board.inventory
                     if realm_spell_book.is_cast_book(item) and item.sval == THIRD_BOOK)
        policy.consume_home_knowledge((replace(third, count=1, slot="a"),))
    policy._home_capacity_observation = (240, 240)
    if waiver:
        # DECLARED RECONSTRUCTED: the visit's waiver (the last waived line of the visit).
        given = DATA["waivers"][-1]
        setattr(policy, overweight_departure.NAME, {
            "epoch": policy._town_visit_epoch, "weight": given["weight"],
            "allowed": given["allowed"], "limit": given["limit"], "cause": given["cause"]})
    return policy


def _drive(policy, index, decisions=DECISIONS, edit=None):
    rows = []
    for _ in range(decisions):
        board = policy.with_known_skill_exp(_board(index, edit))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        rows.append((key, policy.last_reason, policy._town_blocked_reason))
        if (policy.last_reason or "").startswith("town:blocked:"):
            break
        if key:
            policy.confirm_key_posted(key)
    return rows


class RecordingTest(unittest.TestCase):
    def test_the_recorded_stop(self):
        reasons = [row[3] for row in DATA["decisions"]]
        self.assertEqual(reasons[-1], STOP_REASON)
        self.assertIn("town:overweight-surplus-destroyed:home-full", reasons)
        waiver = DATA["waivers"][-1]
        self.assertEqual((waiver["weight"], waiver["allowed"], waiver["limit"]), (2205, 2219, 1850))

    def test_the_stop_board_is_within_the_waiver_and_the_tolerated_weight(self):
        board = _board(STOP)
        policy = _policy_on(self, board)
        limit = policy._inventory_weight_limit(board)
        self.assertEqual((policy._inventory_weight(board), limit), (2195, 1850))
        self.assertLessEqual(policy._inventory_weight(board),
                             overweight_departure.tolerated_weight(limit))
        self.assertFalse(policy._inventory_overweight(board))
        destroy = _board(DESTROY)
        self.assertEqual(policy._inventory_weight(destroy), 2225)
        self.assertTrue(any(item.name.startswith(SONGBOOK) for item in destroy.inventory))


class StopBoardTest(unittest.TestCase):
    """(a) the stop board with Home's terminal named."""

    def test_the_stop_boards_blocked_key_names_no_halt(self):
        # The recorded stop's chain (the stop row's town_work chain): choose_key -> _decide ->
        # _town_special_key -> _town_blocked_key, which returned '5' under the halt.  The fresh
        # policy's choose_key does not reach that rung on this board (its quest knowledge is the
        # repository's, so it decides a fixed-quest return first), so the rung is asked directly.
        board = _board(STOP)
        policy = _policy_on(self, board)
        overweight_departure.name_halt(policy, overweight_departure.HOME_ROUTE_TERMINAL)
        with contextlib.redirect_stdout(io.StringIO()):
            policy._town_blocked_key(policy.with_known_skill_exp(board))
        self.assertNotEqual(policy.last_reason, STOP_REASON)
        self.assertFalse((policy.last_reason or "").startswith("town:blocked:"),
                         policy.last_reason)
        self.assertIsNone(policy._town_blocked_reason)

    def test_the_stop_board_decision_is_no_halt(self):
        board = _board(STOP)
        policy = _policy_on(self, board)
        overweight_departure.name_halt(policy, overweight_departure.HOME_ROUTE_TERMINAL)
        # The stop board's own decision through choose_key (it does not reach the halt's rung on
        # a fresh policy, see above): a key, no town:blocked: halt.
        rows = _drive(policy, STOP, decisions=1)
        key, reason, _blocked = rows[0]
        self.assertTrue(key, rows)
        self.assertFalse((reason or "").startswith("town:blocked:"), rows)

    def test_the_relief_chain_answers_the_settled_halt(self):
        board = _board(STOP)
        policy = _policy_on(self, board)
        overweight_departure.name_halt(policy, overweight_departure.HOME_ROUTE_TERMINAL)
        with contextlib.redirect_stdout(io.StringIO()):
            answer = overweight_departure.blocked_relief(policy, board)
        self.assertIsNot(answer, overweight_departure.UNANSWERED)
        self.assertIsNone(policy._town_blocked_reason)

    def test_the_departure_minimum_halt_keeps_its_own_causes(self):
        board = _board(STOP)
        policy = _policy_on(self, board)
        overweight_departure.name_halt(policy, "departure-unsatisfiable")
        with contextlib.redirect_stdout(io.StringIO()):
            answer = overweight_departure.blocked_relief(policy, board)
        self.assertIs(answer, overweight_departure.UNANSWERED)
        self.assertEqual(policy._town_blocked_reason, "departure-unsatisfiable")


def _without_songbook(raw):
    raw["inventory"] = [row for row in raw["inventory"] if not row["name"].startswith(SONGBOOK)]
    for index, row in enumerate(raw["inventory"]):
        row["slot"] = "abcdefghijklmnopqrstuvw"[index]


class ProtectedItemsTest(unittest.TestCase):
    """(b) the weight's disposal never picks the protected items."""

    def _protected(self, policy, board):
        return {item.slot for item in board.inventory
                if realm_spell_book.own_book(policy, board, item)
                or policy._retention_surplus(board, item) <= 0}

    def test_the_stop_board_disposal_picks_no_protected_item(self):
        board = _board(STOP)
        policy = _policy_on(self, board, waiver=False)
        self.assertTrue(policy._inventory_overweight(board))
        relief = policy._weight_relief_selection(board)
        chosen = [*relief.surplus, *overweight_departure.shed_candidates(
            policy, board, list(relief.surplus), composable=True)]
        protected = self._protected(policy, board)
        self.assertEqual([entry[2].name for entry in chosen if entry[2].slot in protected], [])
        self.assertTrue(all(not realm_spell_book.own_book(policy, board, entry[2])
                            for entry in chosen))

    def test_the_drive_without_the_waiver_disposes_of_no_protected_item(self):
        # Without the waiver the stop board's load is over the limit: the ladder answers it, and
        # no key it composes names an own book or a reserved supply.
        board = _board(STOP, _without_songbook)
        policy = _policy_on(self, board, waiver=False)
        protected = {item.slot: item.name for item in board.inventory
                     if realm_spell_book.own_book(policy, board, item)
                     or policy._retention_surplus(board, item) <= 0}
        overweight_departure.name_halt(policy, overweight_departure.HOME_ROUTE_TERMINAL)
        rows = _drive(policy, STOP, edit=_without_songbook)
        for key, reason, _blocked in rows:
            if reason and reason.startswith(("town:overweight-surplus", "shop:sell")) and key:
                self.assertFalse(any(key.endswith(slot) for slot in protected), (key, reason))


if __name__ == "__main__":
    unittest.main()
