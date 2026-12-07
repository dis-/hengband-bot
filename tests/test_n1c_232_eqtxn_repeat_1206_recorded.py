"""A Home copy of a worn piece is no swap, and a plan the visit already ran is not run again.

n1-c life-232 (Zombie Magic-Eater Lv39, bot-3daf181b7) stopped at the Outpost Home 2026-12-06
14:34:08 with ``town:blocked:stage-deadline:equipment`` (turn 2989466).  The visit (epoch
2986144) decided its target at turn 2986156 (visit journal: ``target_added``
``home:87da3596a88cac77:0`` ダメージの指輪 (+12), ``home:b802e6705d07850b:0`` 耐混乱の指輪 and
``pack:2a21364d86305d81:0`` ★スロール王の鉄鋲底の靴): the main ring's 耐混乱の指輪 went to the Home
and its Home copy, of the same content hash, to sub_ring.  That swap ran (turns 2987558-2988128).
From then on the shelved copy carried the id ``home:b802...:0`` again, and the visit's target,
mapped on each board by catalogue id first (equipment_target ``mapped_visit_target``), chose it
over the copy worn in sub_ring: withdraw ``pM``, take sub_ring off ``te``, wear the copy ``wn)``,
shelve the other ``dn`` -- state.jsonl shows the same ring taken, worn (e) and put back four times
(turns 2989073, 2989400, 2989423, 2989444), no slot changed, until the stage deadline.

1. The mapping keeps the piece worn in the slot (the root cause): the recorded target on the
   recorded catalogue (the stop's board and Home list) wears what is worn and plans nothing.
2. The visit journal refuses a plan the visit already ran to its end on the same inputs (the
   class guard, equipment_visit_journal ``refuses_repeat``): the recorded four-step plan, built
   from the target as the id-first mapping placed it, installs once; after its completion the
   same plan on the same worn set and target closes the visit's transaction instead.

DECLARED CONSTRUCTED: the capture holds no town-arrival checkpoint (only the stop's state.jsonl,
decision tail and policy-state), so no visit is replayed through ``choose_key``.  The catalogue
is built by the real ``OwnedEquipmentCatalog`` from the recorded board and Home list; the held
target's loadout is the board's worn set with the three slots the journal names on the ids it
names (the search's own result object is not in the capture; its metrics are zero); the guard's
completion is told through ``note_completed``, the call the policy's completion branch makes.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path

from hengbot import equipment_target, equipment_visit_journal
from hengbot.cli import _parse_items
from hengbot.equipment_optimizer import (EvaluatedLoadout, Loadout, LoadoutMetrics,
                                         OptimizationResult, OwnedEquipmentCatalog,
                                         current_loadout)
from hengbot.equipment_transaction_planner import plan_equipment_transactions
from hengbot.equipment_transaction_session import EquipmentTransactionSession
from hengbot.model import parse_snapshot, snapshot_protocol_version
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-232-eqtxn-repeat-1206"
EPOCH = 2986144
# The visit target's ids the journal names (turn 2986156, ``target_added``).
RECORDED_TARGET = {"main_ring": "home:87da3596a88cac77:0",
                   "sub_ring": "home:b802e6705d07850b:0",
                   "feet": "pack:2a21364d86305d81:0"}
WORN_RING = "equipped:b802e6705d07850b:0"
HOME_RING = "home:b802e6705d07850b:0"
# The loop's plan as the bot ran it: withdraw ``pM``, take off ``te``, wear ``wn)``, shelve ``dn``.
LOOP = [("withdraw", None), ("takeoff", "sub_ring"), ("equip", "sub_ring"), ("deposit", None)]


def _row(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()))


def recorded():
    """(board snapshot, catalogue, worn loadout, the held visit target as recorded)."""
    board = parse_snapshot(_row("board.json.xz"))
    home = _row("home.json.xz")
    catalog = OwnedEquipmentCatalog()
    catalog.refresh_carried(board.inventory, board.equipment)
    catalog.complete_home_scan(tuple(_parse_items(
        home["knowledge"]["items"], protocol=snapshot_protocol_version(home))))
    worn = current_loadout(catalog.items)
    by_id = {owned.id: owned for owned in catalog.items}
    slots = []
    for slot, owned in worn.slots:
        named = RECORDED_TARGET.get(slot)
        if named is None:
            slots.append((slot, owned))
            continue
        origin = named.split(":")[0]
        slots.append((slot, replace(by_id.get(named, owned), id=named, origin=origin,
                                    equipped_slot=slot if origin == "equipped" else None)))
    result = OptimizationResult(
        EvaluatedLoadout(Loadout(tuple(slots), worn.hand_mode), LoadoutMetrics(0.0, 0.0, 0.0)),
        (), (), frozenset(), 0, 0, 0, 0.0, False, frozenset())
    held = equipment_target.VisitTarget(
        EPOCH, equipment_target.candidate_counts(catalog.items, lambda _owned: False),
        (None, None, None, None, (False, False)), result)
    return board, catalog, worn, held


def loop_target(catalog, worn):
    """The target as the id-first mapping put it on the stop's board (the recorded ids of main_ring
    and feet are owned no more under them: those slots keep their worn pieces either way)."""
    home_copy = next(owned for owned in catalog.items if owned.id == HOME_RING)
    return Loadout(tuple((slot, home_copy if slot == "sub_ring" else owned)
                         for slot, owned in worn.slots), worn.hand_mode)


def _plan(board, catalog, worn, target):
    return plan_equipment_transactions(catalog.items, worn, target,
                                       current_pack_items=len(board.inventory),
                                       home_scan_complete=True)


class N1c232EquipmentTransactionRepeatTest(unittest.TestCase):
    def test_the_mapping_keeps_the_worn_copy(self):
        board, catalog, worn, held = recorded()
        # The premise: the ring worn in sub_ring and its copy on the shelf share the hash.
        ids = {owned.id for owned in catalog.items}
        self.assertTrue({WORN_RING, HOME_RING} <= ids)
        self.assertEqual(worn.item_at("sub_ring").id, WORN_RING)
        mapped, events = equipment_target.mapped_visit_target(held, catalog.items)
        self.assertEqual(events, ())
        target = mapped.best.loadout
        self.assertEqual(target.item_at("sub_ring").id, WORN_RING)
        self.assertEqual(target.slots, worn.slots)
        plan = _plan(board, catalog, worn, target)
        self.assertEqual((plan.actions, plan.blockers), ((), ()))

    def test_a_completed_plan_is_not_run_again_on_the_same_inputs(self):
        board, catalog, worn, held = recorded()
        # The loop's plan, from the target the id-first mapping made of the recorded one.
        plan = _plan(board, catalog, worn, loop_target(catalog, worn))
        self.assertEqual([(action.kind, action.target_slot) for action in plan.actions], LOOP)
        self.assertEqual({action.item_id for action in plan.actions}, {WORN_RING, HOME_RING})

        def session():
            return EquipmentTransactionSession(plan, max_unconfirmed_observations=3,
                                               physical_context="home")

        policy = HengbotPolicy()
        policy._town_visit_epoch = EPOCH
        policy._equipment_catalog = catalog
        equipment_target.fix_visit_target(policy, EPOCH, held.candidates, held.context,
                                          held.result)
        first = session()
        policy._set_equipment_transaction_session(first)
        self.assertIs(policy._equipment_transaction_session, first)
        # It ran to its end on the stop's board: the copy worn, the other shelved.
        equipment_visit_journal.note_completed(policy, board, first)
        policy._equipment_transaction_session = None
        # The same plan on the same worn set and target: the visit's transaction closes.
        policy._set_equipment_transaction_session(session())
        self.assertIsNone(policy._equipment_transaction_session)
        closure = policy._equipment_transaction_visit_closure
        self.assertEqual((closure["epoch"], closure["reason"]),
                         (EPOCH, equipment_visit_journal.REPEAT_CLOSURE))
        kinds = [row["kind"] for row in equipment_visit_journal.journal(policy)["rows"]]
        self.assertEqual(kinds, [equipment_visit_journal.COMPLETED_EVENT,
                                 equipment_visit_journal.REPEAT_EVENT])

    def test_a_new_target_may_run_the_plan_again(self):
        board, catalog, worn, held = recorded()
        plan = _plan(board, catalog, worn, loop_target(catalog, worn))
        policy = HengbotPolicy()
        policy._town_visit_epoch = EPOCH
        policy._equipment_catalog = catalog
        equipment_target.fix_visit_target(policy, EPOCH, held.candidates, held.context,
                                          held.result)
        equipment_visit_journal.note_completed(
            policy, board, EquipmentTransactionSession(plan, max_unconfirmed_observations=3,
                                                       physical_context="home"))
        # A named event decided the target again (another context): the inputs changed.
        equipment_target.fix_visit_target(policy, EPOCH, held.candidates,
                                          (None, 49, None, None, (False, False)), held.result)
        again = EquipmentTransactionSession(plan, max_unconfirmed_observations=3,
                                            physical_context="home")
        policy._set_equipment_transaction_session(again)
        self.assertIs(policy._equipment_transaction_session, again)
        self.assertIsNone(policy._equipment_transaction_visit_closure)


if __name__ == "__main__":
    unittest.main()
