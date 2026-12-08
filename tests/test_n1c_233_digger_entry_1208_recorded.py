"""A committed departure enters past a queued Home digger take (n1-c life-233, recorded).

n1-c life-233 (Zombie Magic-Eater) stopped twice on 2026-12-08 under town:blocked:repetition at
the Yeek cave entrance (31, 150) of the Outpost: 17:07:41 (Lv14, bot-4121f48f9, turn 489099) and
17:24 (Lv17, bot-fd23481c9, turn 657601).  Both visits ran the same way:

1. the mining set (fundraising ``prepare``) wanted two diggers; Home gave the first (``5pm``) and,
   on the next Home entry, the digger filer (``_queue_standing_home_digger``) queued the shovel
   for the second (home:queue-digging-tool-withdraw, ESC), setting ``_home_digger_withdraw_pending``;
2. that entry was Home's second at one (gold, pack, listing) state, so Home was settled for the
   visit (``<observed-without-operation> store=7 entries=2``): no route takes the queued shovel;
3. the kit was ready with one digger, the set went to ``mine`` and the walk-in walked to the
   entrance (seek-downstairs, 32 steps);
4. on the entrance the town end committed the departure, waiving ``digger_withdrawal_resolved``
   (OPTIONAL: ``<town-end-waived> ...digger_withdrawal_resolved... cause=top-up-adequate``), but the
   town-to-dungeon boundary (``_dungeon_entry_allowed``) still refused the entry on the pending
   digger flag; the repetition rung found no walk-in and no recall, waited, the wait became a
   step-off, and the next board stopped.

The fix: the boundary asks the leaf classes (departure_leaf_classes ``boundary_holds``): a
committed departure is not refused on an OPTIONAL leaf it was decided without.

Recorded: tests/fixtures/n1c-233-digger-entry-1208.json.xz
(tests/extract_n1c_233_digger_entry_1208_fixture.py).  No town-arrival checkpoint exists, so the
policy is a fresh one primed on the last walk board.  DECLARED CONSTRUCTED: the skill list, the
worn loadout as the optimizer's answer, empty absorbed-device lists.  DECLARED RECONSTRUCTED from
the capture: the Home list (row 110), the staff sequence's record (policy-state), the shops the
visit had tried (decision rows: every shop but Home), the mining set (``mine``, decision 8415 on),
the queued digger take (decision 8414; the filer itself is driven on the recorded Home page below),
and Home's settlement (the stdout line, two entries at the Home page's state).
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

from hengbot import me_staff_sequence
from hengbot.cli import _parse_items
from hengbot.model import STORE_HOME, parse_snapshot, snapshot_protocol_version
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_shop import OBSERVED_WITHOUT_OPERATION_LIMIT
from policy_fixtures import set_completed_equipment_optimization
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-233-digger-entry-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
ENTRANCE = (31, 150)
QUEUE = "home:queue-digging-tool-withdraw"
STOP = "town:blocked:repetition"
STEP_OFF = "town:entrance-step-off:town:blocked:repetition"
SHOPS = range(9)


def board(index):
    return parse_snapshot(copy.deepcopy(DATA["boards"][str(index)]), MONRACE)


def policy_at(test, first, *, mode):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    policy = _policy(Path(holder.name), MONRACE)
    policy.prime(first)
    home = DATA["boards"]["110"]
    policy.consume_home_knowledge(tuple(_parse_items(
        home["knowledge"]["items"], protocol=snapshot_protocol_version(home))))
    # DECLARED CONSTRUCTED: the skill list, the worn loadout, the absorbed-device lists.
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._me_device_lists = {kind: (first.turn, ()) for kind in ("staff", "wand", "rod")}
    policy._in_store_ops_enabled = True
    policy._crossarea_fundraising_enforced = True
    # DECLARED RECONSTRUCTED from the capture (module docstring).
    recorded = DATA["staff_sequence"]
    record = me_staff_sequence.state(policy)
    record.stage = recorded["stage"]
    record.completed_stages = {int(k): v for k, v in recorded["completed_stages"].items()}
    record.bought = frozenset(recorded["bought"])
    record.absorbed = dict(recorded["absorbed"])
    record.powers_read = True
    for store in SHOPS:
        if store != STORE_HOME:
            policy._set_town_store_attempted(store, first.turn, "recorded-visit")
    policy._fundraising_mode = mode
    policy._target_dungeon_id = 2
    policy._last_return_trigger = "emergency-repeat"
    return policy


def decide(policy, snapshot):
    snapshot = policy.with_known_skill_exp(snapshot)
    policy.observe_store_screen(snapshot.store is not None)
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(snapshot)
    if key:
        policy.confirm_key_posted(key)
    return key, policy.last_reason


def entrance_run(test):
    """[(key, reason)] of the last walk board, the entrance and the halt's board."""
    policy = policy_at(test, board(153), mode="mine")
    policy._home_digger_withdraw_pending = True
    page = board(121)
    policy._town_visit_ledger.observed_without_operation[STORE_HOME] = (
        policy._home_entry_state(page), OBSERVED_WITHOUT_OPERATION_LIMIT)
    return [decide(policy, board(index)) for index in (153, 154, 155)]


class N1c233DiggerEntryRecordedTest(unittest.TestCase):
    def test_the_recording(self):
        for capture in (DATA, DATA["second"]):
            with self.subTest(first=capture["decisions"][0][0]):
                reasons = [row[3] for row in capture["decisions"]]
                modes = [row[4] for row in capture["decisions"]]
                queued = max(i for i, reason in enumerate(reasons) if reason == QUEUE)
                self.assertEqual(modes[queued], "prepare")
                self.assertEqual(set(reasons[queued + 1:-2]), {"seek-downstairs"})
                self.assertEqual(set(modes[queued + 1:]), {"mine"})
                self.assertEqual([row[2:4] for row in capture["decisions"][-2:]],
                                 [["2", STEP_OFF], [None, STOP]])
                out = capture["stdout"]
                self.assertTrue(out[0].startswith("<observed-without-operation> store=7 entries=2"))
                waived = next(line for line in out if line.startswith("<town-end-waived>"))
                self.assertIn("digger_withdrawal_resolved", waived)
                self.assertIn("<no-key:town:blocked:repetition>", out)

    def test_the_filer_queues_the_second_digger_on_the_recorded_home_page(self):
        page = board(121)
        policy = policy_at(self, page, mode="prepare")
        self.assertEqual(decide(policy, page), ("\x1b", QUEUE))
        self.assertTrue(policy._home_digger_withdraw_pending)

    def test_the_committed_departure_enters(self):
        rows = entrance_run(self)
        self.assertEqual(rows[0], ("9", "seek-downstairs"))
        # Unfixed: ("2", STEP_OFF) on the entrance, then (None, STOP) as recorded.
        self.assertEqual(rows[1], (">\ry", "town:repetition-depart:enter"))
        self.assertFalse([row for row in rows if row[1].startswith("town:blocked")], rows)


if __name__ == "__main__":
    unittest.main()
