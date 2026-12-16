"""n1-a life-550: a Home swap that stages part of its set does not take off the worn resist_pois.

Recorded (tests/extract_n1a_550_exchange_loses_poison_1216_fixture.py,
``n1a-550-exchange-loses-poison-1216``): n1-a life-550 (Amberite Chaos Warrior Lv40, build
bot-16b144fcb), the town visit of 2026-12-16 16:16-16:24, destination 70F (decision 18789:
destination_missing []).

The loadout search took the band-90 set (chosen_band 90): ウルクのパーシャル・プレート・メイル {r酸電火冷破}
on the body, the Home's unidentified バジリスクの金の冠 {r毒} on the head, ★北極の聖獣ムックの毛皮の
クローク and 秩序の指輪.  The crown waited for its *Identify* (``pending-random-teleport-suppression``,
not actionable on the visit), so ``_ready_equipment_transaction_target`` staged the other slots:
19174-19183 took off and stowed 全耐性の強化鎖かたびら {r酸電火冷毒乱} -- the worn kit's only
resist_pois -- and wore the plate; 19184-19199 wore the cloak and the ring.  From 19200 the
destination missed resist_pois, the stored target's stage equalled the worn kit (no swap, no
session, result_source signature-cache-hit on every board), and 19254 stopped as
town:blocked:supply-load-retained:depth_abilities on a refused *鑑定*の巻物 (no depth ability).

Fix: (1) the stage never takes off a depth ability both the worn kit and the selected set hold:
the slot of the worn piece giving it waits with the waiting piece; (2) the stop is named
supply-load-retained only when a refused ware supplies one of its conditions.

Pins: (a) the record: the arrival checkpoint on decision 19034's board selects the band-90 set
with the crown waiting and the chain mail worn; (b) ``choose_key`` there opens the swap without
the chain mail's takeoff and the staged kit keeps resist_pois (on bot-16b144fcb the session's
first action took the chain mail off, as the live 19174 did); (c) on the stop board the refused
*Identify* scroll does not name the stop for depth_abilities; (d) on the stop board ``choose_key``
answers the missing resist_pois with a Home swap (survival_room_swap_key, unchanged; it already
does so from the arrival's state: the live process held a stored target instead -- see the report).

DECLARED RECONSTRUCTED: the arrival checkpoint is the live policy before decision 18789; the boards
of 18789-19033 are not replayed (the search reads the worn kit, the catalogue and the
calibration, which the checkpoint and the board carry).  The live process's state on 19200-19254
is not restorable (the journal stopped at 19118).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import base64
import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import equipment_target, town_terminal
from hengbot.cli import _consume_response_sequence
from hengbot.equipment_optimizer import loadout_abilities
from hengbot.model import parse_snapshot
from hengbot.town_arrival_checkpoint import POLICY_FILE, SIDECAR_DIRECTORY, SIDECAR_MANIFEST
from replay_town_arrival import adopt_calibration, restore

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-exchange-loses-poison-1216"
BOARDS = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8"))
CHAIN = "全耐性の強化鎖かたびら"
CROWN = "バジリスクの金の冠"


class ExchangeLosesPoison550Test(unittest.TestCase):
    def arrival(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        visit = scratch / "town-arrival"
        (visit / SIDECAR_DIRECTORY).mkdir(parents=True)
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        sidecars = json.loads(lzma.decompress((FIXTURE / "sidecars.json.xz").read_bytes()))
        (visit / SIDECAR_MANIFEST).write_text(json.dumps(sidecars["manifest"], ensure_ascii=False),
                                              encoding="utf-8")
        for role, data in sidecars["files"].items():
            (visit / SIDECAR_DIRECTORY / role).write_bytes(base64.b64decode(data))
        runtime = scratch / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        # The Home history is this test's own: the shared HENGBOT_HOME_HISTORY_DIR may already
        # hold a longer history another test of the process wrote (home_disposal refuses to shrink).
        (runtime / "home").mkdir()
        policy._home_disposal.relocate(runtime / "home")
        adopt_calibration(policy, visit / SIDECAR_DIRECTORY / "_character_calibration_path", runtime)
        policy._in_store_ops_enabled = True
        return policy, runtime

    @staticmethod
    def feed(policy, runtime, lines):
        with contextlib.redirect_stdout(io.StringIO()):
            _consume_response_sequence(
                [line if line.endswith("\n") else line + "\n" for line in lines], policy,
                lambda _key: True, policy._monrace_knowledge, parse_snapshots=False,
                knowledge_ledger_path=runtime / "knowledge.jsonl")

    def swap_board(self):
        policy, runtime = self.arrival()
        inputs = BOARDS["swap"]["inputs"]
        self.feed(policy, runtime, inputs)
        board = policy.with_known_skill_exp(
            parse_snapshot(json.loads(inputs[-1]), policy._monrace_knowledge))
        return policy, board

    def stop_board(self):
        policy, runtime = self.arrival()
        self.feed(policy, runtime, [BOARDS["shelf"], BOARDS["stop"]])
        board = policy.with_known_skill_exp(
            parse_snapshot(json.loads(BOARDS["stop"]), policy._monrace_knowledge))
        return policy, board

    @staticmethod
    def quiet(call):
        with contextlib.redirect_stdout(io.StringIO()):
            return call()

    # (a) ------------------------------------------------------------------------------------
    def test_record(self):
        policy, board = self.swap_board()
        self.assertEqual(BOARDS["swap"]["decision_sequence"], 19034)
        self.assertTrue(board.in_town)
        self.assertTrue(any(item.slot == "body" and item.name.startswith(CHAIN)
                            for item in board.equipment))
        prep = self.quiet(lambda: policy._prepare_equipment_optimization(board))
        self.assertEqual(prep.result.chosen_depth, 90)
        self.assertEqual(prep.blockers, ("pending-random-teleport-suppression",))
        best = prep.result.best.loadout
        self.assertTrue(best.item_at("head").item.name.startswith(CROWN))
        self.assertEqual(best.item_at("head").origin, "home")
        self.assertIn("resist_pois", loadout_abilities(prep.current))
        self.assertIn("resist_pois", loadout_abilities(best))

    # (b) ------------------------------------------------------------------------------------
    def test_swap_keeps_worn_resist_pois(self):
        policy, board = self.swap_board()
        self.quiet(lambda: policy.choose_key(board))
        prep = equipment_target.loadout_target(policy)
        chain = prep.current.item_at("body")
        self.assertTrue(chain.item.name.startswith(CHAIN))
        session = policy._equipment_transaction_session
        self.assertIsNotNone(session)
        moved = [(action.kind, action.item_id) for action in session.plan.actions]
        self.assertNotIn(("takeoff", chain.id), moved)
        staged = policy._ready_equipment_transaction_target(
            prep.current, prep.result.best.loadout, tuple(policy._equipment_catalog.items))
        kept = loadout_abilities(prep.current) & loadout_abilities(prep.result.best.loadout)
        self.assertLessEqual(kept, loadout_abilities(staged))
        self.assertIs(staged.item_at("body"), chain)

    # (c) ------------------------------------------------------------------------------------
    def test_refused_identify_scroll_does_not_name_depth_abilities_stop(self):
        # The composer's wanted ware and the load's refusal are the stop's recorded ones
        # (<supply-load-retained> at 19254: store 4, the 0.5 lb *鑑定*の巻物), patched in; the
        # row is the Home page's row of the same scroll (the shelf page itself was not captured).
        policy, board = self.stop_board()
        shelf = parse_snapshot(json.loads(BOARDS["shelf"]), policy._monrace_knowledge)
        scroll = next(item for item in shelf.store.items if item.name.startswith("*鑑定*の巻物"))
        end = town_terminal.TownEnd("stop", ("depth_abilities",))
        with mock.patch.object(policy, "_visit_supplier_pages",
                               return_value={4: shelf.store}), \
                mock.patch.object(policy, "_next_purchase_unreserved", return_value=scroll), \
                mock.patch.object(policy, "_shelf_row_composable", return_value=False):
            record = self.quiet(lambda: town_terminal.supply_load_retained(policy, board, end))
        self.assertIsNone(record)

    # (d) ------------------------------------------------------------------------------------
    def test_stop_board_wears_home_resist_pois(self):
        policy, board = self.stop_board()
        key = self.quiet(lambda: policy.choose_key(board))
        self.assertTrue(policy.last_reason.startswith("equipment-transaction:"), policy.last_reason)
        self.assertIsNotNone(key)
        prep = equipment_target.loadout_target(policy)
        self.assertNotIn("resist_pois", loadout_abilities(prep.current))
        self.assertIn("resist_pois", loadout_abilities(prep.result.best.loadout))


if __name__ == "__main__":
    unittest.main()
