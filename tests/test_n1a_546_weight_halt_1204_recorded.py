"""n1-a life-546: a Home take is not admitted on a shed the relief cannot make, and the town end departs.

n1-a life-546 (Amberite Rogue Lv50, permanent speed +16, build bot-ca28e3a36) stopped on
2026-12-04 12:47:16 (turn 12449217) on town:blocked:survival:inventory_weight_ready, right after it
was resumed in town.  Journal rows (fixture ``n1a-546-weight-halt-1204``):

* row 135 (home:atomic-withdraw, the mining set ``prepare``) took the Dwarven pick (20.0 lb) out of
  Home: 175.3 -> 195.3 lb on a 185.0 lb limit (221.9 lb tolerated, no speed lost); the set's second
  digger ★ナインの戦闘用つるはし (25.0 lb) stayed in the queued batch;
* row 145 (home:weight-overload-deposit) could deposit only 2 rations: 194.9 -> 192.9 lb;
* rows 146-166, the equipment swap of the 50F landing's resist_conf: the boots ☆南蛮王孟獲 (STR
  +4) for the ドラゴン・ブーツ {r乱}, a speed ring for the extra-attack ring.  STR index 34 -> 30
  lowered the limit to 175.0 lb (adj_str_wgt x 50, player/player-status.cpp:2556-2563), the
  tolerated weight to 209.9 lb (player-status/player-speed.cpp:43-51); the load was 194.9 lb;
* row 168 handed the second digger's take off (home:leave-for-pending-withdraw) and row 169 took
  it: 219.9 lb, one speed lost.  ``home_take_fits`` asked ``addition_departs``, which counted the
  15 Potions of Heroism (``heroism-carry``) and the Dwarven pick (``mining:digging-tool``) as shed;
* rows 170-179: no owner relieved the weight.  The relief's chosen shed rows were reserved, its
  destruction composed nothing (ownership:item-reserved:overweight-surplus:serializer-error), and
  ``blocked_relief`` read the load as ``sheddable`` (so no forced give-way): row 180 stopped.

The fix: the shed every weight answer of the relief and of a Home take counts is what the relief's
disposal composes (overweight_departure ``composable_quantity``, ``take_departs``,
``sheddable``; town_pack_budget ``take_weight_departs``).  The revert patches both back.

All 181 rows are replayed through the public ``choose_key`` with the live CLI's rewrites, each
step posting the recorded key (the row-109 character dump written after row 109).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import overweight_departure, town_pack_budget, town_terminal
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-weight-halt-1204"
DUMP_STEP = 109
HANDOFF_ROW = 168
TAKE_ROW = 169
STOP_ROW = 180
STOP = "town:blocked:survival:inventory_weight_ready"
SECOND_DIGGER = "ナインの戦闘用つるはし"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def reverted() -> contextlib.ExitStack:
    """The weight answers before the fix: a Home take asks ``addition_departs`` (every reserved
    quantity counted as shed) and every quantity is composable."""
    stack = contextlib.ExitStack()
    stack.enter_context(mock.patch.object(
        town_pack_budget, "take_weight_departs", town_pack_budget.weight_departs))
    stack.enter_context(mock.patch.object(
        overweight_departure, "composable_quantity", lambda policy, snapshot, item: item.count))
    return stack


def replay(*, revert: bool, until: int, checkpoints=()):
    """(recorded rows, decided (key, reason) rows, {row: (checkpoint, board)}) of rows 0..until."""
    rows, saved = [], {}
    with contextlib.ExitStack() as stack:
        raw = stack.enter_context(TemporaryDirectory())
        if revert:
            stack.enter_context(reverted())
        scratch = Path(raw)
        driver = cli_driver(scratch)
        policy, _journal, steps = load(FIXTURE, scratch, driver=driver)
        recorded = [row for row, _supply in steps]
        for index, (row, supply) in enumerate(steps[:until + 1]):
            board = supply()
            if index in checkpoints:
                saved[index] = (checkpoint_bytes(policy), board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = driver(policy, board, policy.choose_key(board))
            rows.append((key, policy.last_reason))
            post(policy, row["key"])
            if index == DUMP_STEP:
                Path(policy._character_dump_path).write_bytes(
                    lzma.decompress((FIXTURE / "character-dump-step109.txt.xz").read_bytes()))
    return recorded, rows, saved


def decide(checkpoint, board, *, revert=False):
    policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
    with contextlib.ExitStack() as stack:
        if revert:
            stack.enter_context(reverted())
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
    return policy, key, policy.last_reason


def second_digger(policy):
    return next(item for item in policy._home_knowledge_items if SECOND_DIGGER in item.name)


class WeightHalt546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded, cls.reverted_rows, cls.saved = replay(
            revert=True, until=STOP_ROW, checkpoints=(HANDOFF_ROW, TAKE_ROW, STOP_ROW))
        _recorded, cls.fixed_rows, _saved = replay(revert=False, until=HANDOFF_ROW)

    def test_the_recording_takes_the_digger_then_stops(self):
        self.assertEqual(self.recorded[HANDOFF_ROW]["reason"], "home:leave-for-pending-withdraw")
        self.assertEqual(self.recorded[TAKE_ROW]["reason"], "home:atomic-withdraw")
        self.assertEqual(self.recorded[STOP_ROW]["reason"], STOP)

    def test_the_reverted_answers_replay_the_recording_to_the_stop(self):
        for index, (key, reason) in enumerate(self.reverted_rows):
            with self.subTest(row=index):
                self.assertEqual((key, reason),
                                 (self.recorded[index]["key"], self.recorded[index]["reason"]))

    def test_the_fix_changes_nothing_before_the_handoff(self):
        for index, (key, reason) in enumerate(self.fixed_rows[:HANDOFF_ROW]):
            with self.subTest(row=index):
                self.assertEqual((key, reason),
                                 (self.recorded[index]["key"], self.recorded[index]["reason"]))

    def test_the_second_digger_is_not_handed_off(self):
        key, reason = self.fixed_rows[HANDOFF_ROW]
        self.assertNotEqual(reason, "home:leave-for-pending-withdraw", key)
        checkpoint, board = self.saved[HANDOFF_ROW]
        policy, _key, _reason = decide(checkpoint, board)
        self.assertFalse(any(SECOND_DIGGER in str(entry) for entry in policy._home_pending_batch))

    def test_the_take_is_refused_on_the_recorded_numbers(self):
        checkpoint, board = self.saved[TAKE_ROW]
        policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
        limit = policy._inventory_weight_limit(board)
        self.assertEqual((policy._inventory_weight(board), limit,
                          overweight_departure.tolerated_weight(limit)), (1949, 1750, 2099))
        digger = second_digger(policy)
        self.assertEqual(digger.weight, 250)
        # 1949 + 250 = 2199 > 2099; nothing the relief composes is left to shed.
        self.assertEqual(overweight_departure.shed_candidates(
            policy, board, [], extra=250, composable=True), [])
        self.assertFalse(town_pack_budget.home_take_fits(board, digger, 1, policy=policy))
        with reverted():
            self.assertTrue(town_pack_budget.home_take_fits(board, digger, 1, policy=policy))

    def test_the_stopped_board_departs(self):
        """The saved game as it stands (the digger carried, 219.9 lb of 175.0, one speed lost): the
        fixed build's first decision names no stop, and the town end, asked on the same board,
        gives way with force (nothing the relief composes is left) and departs by recall."""
        checkpoint, board = self.saved[STOP_ROW]
        _policy, key, reason = decide(checkpoint, board)
        self.assertFalse(reason.startswith("town:blocked"), (key, reason))
        policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
        with contextlib.redirect_stdout(io.StringIO()):
            key = town_terminal.town_end_key(policy, board)
        self.assertTrue(key, policy.last_reason)
        self.assertFalse(policy.last_reason.startswith("town:blocked"), (key, policy.last_reason))
        self.assertIn("depart", policy.last_reason)
        waiver = getattr(policy, overweight_departure.NAME)
        self.assertEqual((waiver["weight"], waiver["limit"], waiver["cause"]),
                         (2199, 1750, "nothing-to-shed"))
        self.assertFalse(policy._inventory_overweight(board))
        with reverted():
            policy = restore_checkpoint_bytes(HengbotPolicy, checkpoint)
            with contextlib.redirect_stdout(io.StringIO()):
                town_terminal.town_end_key(policy, board)
        self.assertEqual(policy.last_reason, STOP)
        _policy, key, reason = decide(checkpoint, board, revert=True)
        self.assertEqual(reason, STOP)

if __name__ == "__main__":
    unittest.main()
