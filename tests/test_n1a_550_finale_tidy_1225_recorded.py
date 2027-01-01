"""The finale's preparation makes its room from what the finale does not use (n1-a life-550).

Coordinator 2026-12-26 (n1a-550-spell-finale-prep-1225, round 3): on the town arrival of 2026-12-25
17:44 (23 of 23 pack stacks) the preparation, its supplies owned, stopped as
``check:tidy-pack-short:6``: the tidy step released no spellbook and no magic device, and found three
stacks for six slots.  A stack the finale has no use for is deposited (finale_use ``claim`` names the
user of every other); the ordinary carry does not take it out again before the expedition
(finale_prep ``packed``).

Recorded: tests/fixtures/n1a-550-finale-tidy-1225 (tests/extract_n1a_550_finale_tidy_1225_fixture.py):
the arrival's rows up to the Home list replayed with the recorded keys posted, the visit then
simulated (tests/support/town_visit_sim.py).

DECLARED CONSTRUCTED: the finale's short supplies added to the Home, and the Home cut to 200 stacks
(recorded: 238 of 240, where the six deposits do not fit: ``test_a_full_home_does_not_end_the_phase``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import os
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (
    angband_finale, finale_prep, finale_use, loadout_memory, policy_equipment, realm_spell_book,
)
from hengbot.equipment_optimizer import equipment_identity, equipment_move_identity
from hengbot.equipment_transaction_planner import (
    PHASE_EQUIP, EquipmentTransaction, EquipmentTransactionPlan,
)
from hengbot.equipment_transaction_session import EquipmentTransactionSession
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.model import TVAL_ROD, TVAL_STAFF, TVAL_WAND
from hengbot.runtime_paths import RUNTIME_DIR_ENV
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, post
from test_n1a_550_spell_finale_gear_1225_recorded import FIXTURE as GEAR
from test_n1b_472_pack_full_churn_1227_recorded import held_off

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-finale-tidy-1225"
START = 17      # the board whose response lines bring the Home list
LIMIT = 12
ROOMY = 200
RELEASED = {"Lv3 カオスの魔法書[カオス魔導] {@mc!k}", "Lv3 自然の魔法書[自然の恵み]", "知能の薬",
            "*解呪*の巻物", "鑑定の杖 (7回分)", "鑑定の杖 (6回分)"}
CLAIMED = {
    "Lv1 カオスの魔法書[カオスの徴] {@ma!k}": "cast-book", "Lv2 カオスの魔法書[カオス秘術] {@mb!k}": "cast-book",
    "Lv4 カオスの魔法書[ハルマゲドン大全] {@md!k}": "supplies", "スピードの薬 {@6}": "haste",
    "帰還の詔の巻物 {90%引き}": "recall", "帰還のロッド {@9}": "recall",
    "テレポート・アウェイのロッド {@2}": "device", "*破壊*の杖 (3回分)": "destruction",
    "*破壊*の巻物": "supplies"}


def quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()):
        return call(*args)


class FinaleTidy1225Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a store board repeats no map; the visit's earlier one
        holder = TemporaryDirectory(ignore_cleanup_errors=True)
        cls.addClassCleanup(holder.cleanup)
        scratch = Path(holder.name)
        # Its own Home history: one process-wide history refuses to shrink (home_disposal ``_save_history``).
        cls.enterClassContext(mock.patch.dict(os.environ, {RUNTIME_DIR_ENV: holder.name,
                                                           HOME_HISTORY_DIR_ENV: holder.name}))
        cls.driver = cli_driver(scratch)
        cls.policy, journal, steps = load(FIXTURE, scratch, driver=cls.driver)
        # The background search's answer remembered for the owned set (the gear test's).
        memory = scratch / "remembered-finale"
        memory.write_bytes(lzma.decompress((GEAR / "remembered-finale.xz").read_bytes()))
        cls.policy._loadout_memory_path = memory
        cls.enterClassContext(mock.patch.object(
            loadout_memory, "CODE_DIGEST", loadout_memory.read_entries(memory)[-1].parts["code"]))
        with held_off():   # the recorded build's pack: its keys are posted (2026-12-27)
            for row, supply in steps[:START]:
                board = supply()
                cls.driver(cls.policy, board, quiet(cls.policy.choose_key, board))
                post(cls.policy, row["key"])
        cls.board = steps[START][1]()
        cls.raw = json.loads(journal[START]["line"])
        if "grid_map" not in cls.raw:   # a store's board repeats no map
            cls.raw["grid_map"] = next(
                line["grid_map"] for row in reversed(journal[:START])
                if "grid_map" in (line := json.loads(row["line"])))
        cls.answer = [entry for entry in map(json.loads, journal[START]["inputs"])
                      if entry.get("type") == "knowledge" and "items" in entry.get("knowledge", {})][-1]
        cls.scratch = scratch
        cls.crowded = copy.deepcopy(cls.policy)
        cls.visit = cls.visited(cls.policy, ROOMY)

    @classmethod
    def visited(cls, policy, stacks):
        """The visit from the Home list on, its Home cut to ``stacks`` with the supplies owned."""
        shelf = copy.deepcopy(cls.answer["knowledge"]["items"])
        shelf = ([item for item in shelf if not 19 <= item["tval"] <= 45]
                 + [item for item in shelf if 19 <= item["tval"] <= 45])[:stacks]
        for kind in angband_finale.SUPPLY_NAMES:
            lack = angband_finale.shortage(policy, cls.board, kind)
            if lack > 0:
                source = next(item for item in [*shelf, *cls.raw["inventory"]]
                              if (item["tval"], item.get("sval")) == tuple(kind))
                if any(source is item for item in shelf) and source["count"] + lack <= 99:
                    source["count"] += lack
                else:
                    shelf.append(dict(source, count=lack))
        visit = TownVisit(policy, cls.raw, pages=json.loads(lzma.decompress(
            (FIXTURE / "pages.json.xz").read_bytes())), shelf=shelf, home_answer=cls.answer,
            driver=cls.driver, scratch=cls.scratch)
        visit.consume_home_answer()
        visit.steps = []
        for _ in range(LIMIT):
            policy._realm_spell_refresh_pending = policy._me_power_refresh_pending = None
            quiet(visit.run, 1)
            held = finale_prep.phase(policy)
            if held.step not in (finale_prep.IDLE, finale_prep.TIDY):
                break
        return visit

    def test_the_tidy_makes_the_supplies_room(self):
        held = finale_prep.phase(self.policy)
        self.assertEqual([step for _sequence, step, _note in held.log],
                         [finale_prep.HOME, finale_prep.CHECK, finale_prep.TIDY, finale_prep.SUPPLIES],
                         held.log)
        self.assertEqual({event[1] for event in self.visit.events if event[0] == "deposit"}, RELEASED)
        self.assertEqual({event[0] for event in self.visit.events}, {"deposit"})
        self.assertEqual(self.visit.refusals, [])
        self.assertEqual(finale_prep.room_short(self.policy, self.visit.board), 0)

    def test_a_full_home_does_not_end_the_phase(self):
        """The Home as recorded, full with the supplies: the two stacks that merge are deposited, the
        Home is read again, and no stack it cannot hold is sent; the Resistance, merging there, is
        the next to go (coordinator 2027-01-02) while the visit's sales go on."""
        policy = copy.deepcopy(self.crowded)
        visit = self.visited(policy, len(self.answer["knowledge"]["items"]))
        held = finale_prep.phase(policy)
        self.assertEqual((held.step, held.stopped), (finale_prep.TIDY, None), (held.log, visit.rows))
        self.assertEqual(len([event for event in visit.events if event[0] == "deposit"]), 2)
        self.assertEqual(visit.refusals, [])
        self.assertEqual(held.left, (angband_finale.RESISTANCE,))
        self.assertEqual([(item.tval, item.sval) for item in finale_prep.releases(policy, visit.board)],
                         [angband_finale.RESISTANCE])

    def test_what_the_finale_uses_is_claimed(self):
        claims = {item.name: finale_use.claim(self.policy, self.board, item)
                  for item in self.board.inventory}
        for name, user in CLAIMED.items():
            self.assertEqual(claims[name], user, name)
        self.assertEqual({name for name, user in claims.items() if user is None} & RELEASED, RELEASED)
        # The Chaos realm is the character's only one: no spell of the Nature book is castable.
        self.assertEqual(self.policy._own_book_tvals, frozenset({93}))

    def test_what_stayed_at_home_is_not_taken_out_again(self):
        """13 Identify charges at the Home and none carried: the departure asks for none before the
        expedition, and the third Chaos book is no missing cast book."""
        policy, board = self.policy, self.visit.board
        self.assertTrue(finale_prep.packed(policy))
        self.assertEqual(policy._total_identify_staff_charges(board), 0)
        self.assertTrue(policy._identify_staff_ready(board))
        book = next(item for item in policy._home_knowledge_items
                    if item.name.startswith("Lv3 カオスの魔法書"))
        self.assertEqual(realm_spell_book.home_missing(policy, board, book), 0)
        held = finale_prep.phase(policy)
        with mock.patch.object(held, "packed", False):
            self.assertFalse(policy._identify_staff_ready(board))
            # An ordinary expedition casts its Magic Rocket (realm_attack_spells, 2026-12-28).
            self.assertEqual(realm_spell_book.home_missing(policy, board, book), 1)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the simulated pack filled to 19 stacks, one probed
    def test_a_probed_stack_does_not_drop_the_swap(self):
        """The finale's swap at 19 of 23 slots: the takeoff fits the room its plan recorded, and a
        board that asks about one more stack (the sale gates' probe) leaves the session.
        DECLARED CONSTRUCTED: the plan (the simulated visit's first: the worn amulet off) and the
        pack filled to 19; that visit went on to ``recall`` with the twelve pieces worn."""
        policy = copy.deepcopy(self.policy)
        worn = next(item for item in self.visit.board.equipment if item.slot == "neck")
        filler = next(item for item in self.board.inventory if item.name.startswith("Lv3 カオス"))
        pack = list(self.visit.board.inventory)
        board = replace(self.visit.board, inventory=[*pack, *[filler] * (19 - len(pack))])
        session = EquipmentTransactionSession(EquipmentTransactionPlan((EquipmentTransaction(
            PHASE_EQUIP, "takeoff", "worn-neck", "neck", equipment_identity(worn),
            equipment_move_identity(worn)),), (), 20, reserve_use=1))
        policy._equipment_transaction_owned_items = []
        policy._equipment_mutation_counted_board = board
        probe = replace(board, inventory=[*board.inventory, filler])
        for asked, probing, kept in ((board, True, True), (probe, True, True), (probe, False, False)):
            with self.subTest(stacks=len(asked.inventory), probing=probing):
                policy._equipment_transaction_session = session
                with contextlib.ExitStack() as patches:
                    if not probing:   # reverted: every board releases
                        patches.enter_context(mock.patch.object(
                            policy_equipment, "probe_board", return_value=False))
                    patches.enter_context(mock.patch.object(
                        type(policy), "_equipment_optimization_unavailable", return_value=None))
                    policy._prepare_equipment_optimization_stages(asked)
                self.assertEqual(policy._equipment_transaction_session is session, kept)

    def test_the_finale_keeps_no_stack_by_its_kind(self):
        """Reverted to the kinds the tidy step never released (spellbooks, magic devices), the
        supplies' room stays short."""
        real = finale_prep._release_candidates
        def by_kind(policy, snapshot):
            return [item for item in real(policy, snapshot)
                    if not (item.is_spellbook or item.tval in (TVAL_STAFF, TVAL_WAND, TVAL_ROD))]
        policy = copy.deepcopy(self.crowded)
        with mock.patch.object(finale_prep, "_release_candidates", by_kind):
            visit = self.visited(policy, ROOMY)
        self.assertEqual(finale_prep.phase(policy).step, finale_prep.TIDY)
        self.assertGreater(finale_prep.room_short(policy, visit.board), 0)


if __name__ == "__main__":
    unittest.main()
