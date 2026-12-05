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

The hands (2026-12-05, n1a-546-combat-weapon-1205): each admitted plan that moves a hand ends,
by the game's own hand rules (do_cmd_wield's slot and 「二刀流で戦いますか？」, do_cmd_takeoff's
verify_equip_slot), with a combat weapon in the main hand whenever its target puts one there
(equipment_optimizer ``holds_combat_weapon``, the departure's combat_weapon_ready).  n1-a
life-546 2026-12-05 03:12: back from the mining run with the ドワーフのつるはし in the main hand, the
reserve plan's sub-hand batch alone wielded the carried war hammer beside it ('wuy'), the main
hand's batch (the Home's quarterstaff) did not fit, and the town end stopped on
town:blocked:survival:combat_weapon_ready.  The sweep adds that arrival and two-weapon targets
(main and off hand from the carried and Home weapons).

DECLARED CONSTRUCTED: the fills (the recorded stacks dropped or one-slot fillers of no weight) and
the targets (any wearable owned piece per slot, and the two-weapon pairs; the optimizer's choice is
not asked).  The Home accepts every deposit (a full Home is the deposit's own refusal, step-1.5a).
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
from hengbot.equipment_optimizer import (
    Loadout, OwnedEquipment, current_loadout, equipment_identity, equipment_move_identity, slot_for,
)
from support.town_arrival_fixture import load
from support.transaction_walk import walk

FIXTURES = Path(__file__).with_name("fixtures")
SOURCES = (
    "n1a-546-feet-swap-1202",
    "n1a-546-equip-recover2-1201",
    "n1a-546-equip-atomic-1201",
    "n1b-411-equipment-departure-1120",
    "n1c-224-mainhand-flipflop-1128",
    "n1a-546-combat-weapon-1205",
)
FILLS = range(17, 24)
SINGLE_LIMIT = 10
PAIR_LIMIT = 6
DUAL_LIMIT = 4
COMBAT_WEAPON_TVALS = frozenset({21, 22, 23})  # equipment_optimizer ``_is_weapon``
GAME_MELEE_TVALS = frozenset({20, 21, 22, 23})  # BaseitemKey::is_melee_weapon (digger included)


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


def dual_targets(catalog, current):
    """The two-weapon targets: a carried or Home combat weapon in each hand, the rest worn."""
    weapons = [owned for owned in catalog if owned.origin in ("pack", "home")
               and owned.item.tval in COMBAT_WEAPON_TVALS][:DUAL_LIMIT]
    for main, sub in itertools.permutations(weapons, 2):
        slots = dict(current.slots)
        slots["main_hand"], slots["sub_hand"] = main, sub
        yield Loadout(tuple(sorted(slots.items())), "dual_wield")


def _names(action, owned) -> bool:
    return (equipment_identity(owned.item) == action.item_identity
            or bool(action.move_identity)
            and equipment_move_identity(owned.item) == action.move_identity)


def hands_after(plan, current, catalog):
    """The hands after the game runs ``plan``'s hand steps from ``current``: {slot: owned}."""
    hands = {slot: owned for slot, owned in current.slots if slot in ("main_hand", "sub_hand")}
    for action in plan.actions:
        if action.target_slot not in ("main_hand", "sub_hand"):
            continue
        if action.kind == "takeoff":
            hands.pop(action.target_slot, None)
            sub = hands.get("sub_hand")
            if (action.target_slot == "main_hand" and sub is not None
                    and sub.item.tval in GAME_MELEE_TVALS and not sub.item.is_cursed):
                hands["main_hand"] = hands.pop("sub_hand")  # verify_equip_slot
        elif action.kind in {"equip", "reposition"}:
            owned = next((piece for piece in catalog if _names(action, piece)), None)
            for slot in [slot for slot, piece in hands.items() if piece is owned]:
                del hands[slot]
            hands[action.target_slot] = owned
    return hands


def unarmed_hands(plan, current, target, catalog):
    """The plan moves a hand and leaves no combat weapon in the main hand its target arms."""
    armed = target.item_at("main_hand")
    if armed is None or armed.item.tval not in COMBAT_WEAPON_TVALS:
        return False
    if not any(action.target_slot in ("main_hand", "sub_hand")
               and action.kind in {"takeoff", "equip", "reposition"} for action in plan.actions):
        return False
    main = hands_after(plan, current, catalog).get("main_hand")
    return main is None or main.item.tval not in COMBAT_WEAPON_TVALS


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
        walked, refusals, unarmed = 0, [], []
        catalog = catalog_of(policy, board, home)
        current = current_loadout(catalog)
        for fill, recovery in itertools.product(FILLS, (False, True)):
            sized = filled(board, fill)
            if sized is None:
                continue
            for target in [*targets(catalog, current), *dual_targets(catalog, current)]:
                with equipment_capacity.survival_room(recovery):
                    plan = equipment_capacity.plan_equipment_transactions(
                        catalog, current, target, current_pack_items=len(sized.inventory),
                        home_scan_complete=True, home_deposit_available=True)
                if not plan.executable or not any(
                        action.kind in {"takeoff", "withdraw"} for action in plan.actions):
                    continue
                if unarmed_hands(plan, current, target, catalog):
                    unarmed.append((fill, recovery, [(action.kind, action.target_slot)
                                                     for action in plan.actions]))
                walked += 1
                for refusal in walk(policy, sized, plan, home):
                    if refusal[2] != "missing":
                        refusals.append((fill, recovery, plan.peak_pack_items,
                                         getattr(plan, "reserve_use", None), refusal))
        return walked, refusals, unarmed

    def test_every_admitted_plan_passes_every_step(self):
        total = 0
        for name, (walked, refusals, _unarmed) in self.results.items():
            with self.subTest(source=name):
                self.assertGreater(walked, 0)
                self.assertEqual(refusals, [])
            total += walked
        # The sweep is wide enough to mean something (boards x targets x fills x room).
        self.assertGreaterEqual(total, 200)

    def test_no_admitted_plan_leaves_the_main_hand_without_its_weapon(self):
        for name, (_walked, _refusals, unarmed) in self.results.items():
            with self.subTest(source=name):
                self.assertEqual(unarmed, [])


if __name__ == "__main__":
    unittest.main()
