"""Property: every equipment plan the planner admits passes the real step admissions.

The question "may this step of an equipment swap use pack slot N" has one answer
(town_pack_budget ``transaction_room``, recorded on the plan by equipment_capacity
``plan_equipment_transactions``; 2026-12-02 pack-room-one-answer).  Before it, the plan, the
executor (equipment_mutation ``request_takeoff``), the Home take (``home_take_fits``) and the
release (equipment_capacity ``release_unaffordable_session``) each answered with their own
exception, and the plan admitted steps the executor refused (n1-a life-546 2026-12-02 01:55,
03:01 and 10:45).

Boards: the item sets of recorded town arrivals (n1-a life-546 at 01:55, 03:01 and 10:45 on
2026-12-02, n1-b life-411 and n1-c life-224, both Magic-Eaters with small packs): the worn kit, the
carried and the Home equipment of the first town board of each.  For each: every single-slot
swap to a carried or Home piece, and pairs of them, at pack fills 17..23 (non-equipment stacks
dropped, or one-slot fillers added), with and without the recovery room (equipment_capacity
``survival_room``).  Each plan the planner admits (executable, with a takeoff or a withdrawal) is
walked step by step (tests/support/transaction_walk.py): no takeoff, wear, Home withdrawal or
release refuses it for the pack.

DECLARED CONSTRUCTED: the fills (the recorded stacks dropped or one-slot fillers of no weight) and
the targets (any wearable owned piece per slot; the optimizer's choice is not asked).  The Home
accepts every deposit (a full Home is the deposit's own refusal, step-1.5a).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import itertools
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import equipment_capacity
from hengbot.model import STORE_HOME
from hengbot.equipment_optimizer import Loadout, OwnedEquipment, current_loadout, slot_for
from support.town_arrival_fixture import load
from support.transaction_walk import walk

FIXTURES = Path(__file__).with_name("fixtures")
SOURCES = (
    "n1a-546-feet-swap-1202",
    "n1a-546-equip-recover2-1201",
    "n1a-546-equip-atomic-1201",
    "n1b-411-equipment-departure-1120",
    "n1c-224-mainhand-flipflop-1128",
)
FILLS = range(17, 24)
SINGLE_LIMIT = 10
PAIR_LIMIT = 6


def wear_slots(item) -> tuple[str, ...]:
    if item.tval == 45:
        return ("main_ring", "sub_ring")
    if item.tval == 34:
        return ("sub_hand",)
    if item.tval in (21, 22, 23):
        return ("main_hand",)
    slot = slot_for(item)
    return () if slot is None else (slot,)


def town_board(policy, steps):
    """(board, Home pieces): the first town board outside a store from which the Home's
    equipment is known (``home_pieces``; the recorded Home pages seen so far count), else the
    first town board.  The boards are supplied in order, without deciding them."""
    first, seen = None, {}
    for _recorded, supply in steps:
        board = supply()
        if board.store is not None and board.store.store_type == STORE_HOME:
            for item in board.store.items:
                if item.is_equipment:
                    seen.setdefault((item.name, item.tval, item.sval), item)
        if board.in_town and board.store is None:
            first = first or (board, home_pieces(policy, seen.values()))
            if home_pieces(policy, seen.values()):
                return board, home_pieces(policy, seen.values())
    return first


def home_pieces(policy, seen=()):
    """The Home's equipment the arrival policy knows: its owned-equipment catalog's, else the
    Home knowledge list's, else the equipment of the recorded Home pages supplied (``seen``)."""
    pieces = [owned.item for owned in policy._equipment_catalog.items if owned.origin == "home"]
    if not pieces:
        pieces = [item for item in
                  policy._home_knowledge_items[:policy._home_knowledge_valid_before]
                  if getattr(item, "is_equipment", False)]
    return pieces or list(seen)


def catalog_of(policy, board, home):
    items = [OwnedEquipment(f"eq:{piece.slot}", piece, "equipped", piece.slot)
             for piece in board.equipment]
    items += [OwnedEquipment(f"pack:{piece.slot}", piece, "pack")
              for piece in board.inventory if piece.is_equipment]
    items += [OwnedEquipment(f"home:{index}", piece, "home") for index, piece in enumerate(home)]
    return items


def filled(board, fill):
    gear = [piece for piece in board.inventory if piece.is_equipment]
    rest = [piece for piece in board.inventory if not piece.is_equipment]
    if len(gear) > fill:
        return None
    if len(gear) + len(rest) >= fill:
        return replace(board, inventory=gear + rest[:fill - len(gear)])
    template = rest[0] if rest else None
    if template is None:
        return None
    fillers = [replace(template, slot=f"f{index}", name=f"filler {index}", sval=900 + index,
                       count=1, weight=0, inscription="")
               for index in range(fill - len(gear) - len(rest))]
    return replace(board, inventory=gear + rest + fillers)


def targets(catalog, current):
    worn = dict(current.slots)
    options = []
    for owned in catalog:
        if owned.origin not in ("pack", "home") or not owned.item.is_equipment:
            continue
        for slot in wear_slots(owned.item):
            if slot in worn and worn[slot].id != owned.id:
                options.append((slot, owned))
                break
    home = [option for option in options if option[1].origin == "home"][:SINGLE_LIMIT // 2]
    pack = [option for option in options if option[1].origin == "pack"][:SINGLE_LIMIT // 2]
    singles = home + pack
    pairs = [(first, second) for first, second in itertools.combinations(singles, 2)
             if first[0] != second[0] and first[1].id != second[1].id][:PAIR_LIMIT]
    for change in [(single,) for single in singles] + pairs:
        slots = dict(worn)
        for slot, owned in change:
            slots[slot] = owned
        yield Loadout(tuple(sorted(slots.items())), current.hand_mode)


class TransactionRoomPropertyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {}
        for name in SOURCES:
            with TemporaryDirectory() as scratch, \
                    contextlib.redirect_stdout(io.StringIO()):
                policy, _journal, steps = load(FIXTURES / name, Path(scratch))
                board, home = town_board(policy, steps)
                cls.results[name] = cls._sweep(policy, board, home)

    @classmethod
    def _sweep(cls, policy, board, home):
        walked, refusals = 0, []
        catalog = catalog_of(policy, board, home)
        current = current_loadout(catalog)
        for fill, recovery in itertools.product(FILLS, (False, True)):
            sized = filled(board, fill)
            if sized is None:
                continue
            for target in targets(catalog, current):
                with equipment_capacity.survival_room(recovery):
                    plan = equipment_capacity.plan_equipment_transactions(
                        catalog, current, target, current_pack_items=len(sized.inventory),
                        home_scan_complete=True, home_deposit_available=True)
                if not plan.executable or not any(
                        action.kind in {"takeoff", "withdraw"} for action in plan.actions):
                    continue
                walked += 1
                for refusal in walk(policy, sized, plan, home):
                    if refusal[2] != "missing":
                        refusals.append((fill, recovery, plan.peak_pack_items,
                                         getattr(plan, "reserve_use", None), refusal))
        return walked, refusals

    def test_every_admitted_plan_passes_every_step(self):
        total = 0
        for name, (walked, refusals) in self.results.items():
            with self.subTest(source=name):
                self.assertGreater(walked, 0)
                self.assertEqual(refusals, [])
            total += walked
        # The sweep is wide enough to mean something (boards x targets x fills x room).
        self.assertGreaterEqual(total, 200)


if __name__ == "__main__":
    unittest.main()
