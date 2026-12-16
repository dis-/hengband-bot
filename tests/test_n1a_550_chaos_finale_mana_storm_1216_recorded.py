"""n1-a life-550's Mana Storm finale preparation on its recorded town visit (stage a).

Owner 2026-12-16 (verbatim): 「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすい
ことが多い。最終戦用の準備をしておいて」.  Supervisor 2026-12-16 (chaos-finale-mana-storm-1216, stage
a): the Chaos Warrior's finale style is SPELL (finale_style), reported, its stock kept, its book
bought and its spell learned; the 95F cap stays (finale_style ``ACTIVE_STYLES``).

Recorded: the fixture of tests/test_n1a_550_exchange_loses_poison_1216_recorded.py
(``n1a-550-exchange-loses-poison-1216``): n1-a life-550 (Amberite Chaos Warrior Lv40), the town
visit of 2026-12-16 16:16-16:24 -- the live policy at the arrival checkpoint and the recorded
boards; the ``stop`` board is the Lv40 town board this test reads (books 1-3 carried, no fourth
book anywhere; the Home's Restore Mana, *Healing* and Healing).

Pins: (a) the record: a Chaos Warrior of the Chaos realm in town at Lv40 whose max MP (276) is
the formula's with the board's armour weight (mana_storm ``max_mana``); (b) the style is SPELL and
not played (the 95F cap stays);
(c) the town board's report lists the book, the spell, the supplies and the provider
(life_records ``finale_unmet``: on main the report is empty); (d) the Teleportation scrolls of the
pack are kept for the carry (item_fate ``supply_kept``); (e) CONSTRUCTED (level raised, the fourth
book added to the recorded pack): Mana Storm is the first spell studied at Lv45 with the book, the
book is wanted from Lv42, and a Home copy waits there below Lv42; (f) the Healing reserve is 0 on
the recorded board and holds the carry (30) only with Mana Storm learned, the fourth book owned and
the 95F recall depth (CONSTRUCTED: the list row, the book and the depth), each alone short.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import base64
import contextlib
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (angband_finale, finale_style, healing_reserve, item_fate, life_records,
                     realm_spell_book)
from hengbot import realm_spells
from hengbot.cli import _consume_response_sequence
from hengbot.model import (DUNGEON_ANGBAND, SV_POTION_HEALING, SV_SCROLL_TELEPORT, TVAL_CHAOS_BOOK,
                           TVAL_POTION, TVAL_SCROLL, InventoryItem, parse_snapshot)
from hengbot.town_arrival_checkpoint import POLICY_FILE, SIDECAR_DIRECTORY, SIDECAR_MANIFEST
from replay_town_arrival import adopt_calibration, restore

try:  # the module of this change: on a main without it the pins fail by assertion
    from hengbot import mana_storm
except ImportError:  # pragma: no cover
    mana_storm = None

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-exchange-loses-poison-1216"
BOARDS = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8"))
STORM = 29


class ChaosFinaleManaStorm550Test(unittest.TestCase):
    def town(self):
        """(policy, board): the arrival checkpoint fed the recorded shelf and stop boards."""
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
        (runtime / "home").mkdir()
        policy._home_disposal.relocate(runtime / "home")
        adopt_calibration(policy, visit / SIDECAR_DIRECTORY / "_character_calibration_path", runtime)
        lines = [BOARDS["shelf"], BOARDS["stop"]]
        with contextlib.redirect_stdout(io.StringIO()):
            _consume_response_sequence(
                [line if line.endswith("\n") else line + "\n" for line in lines], policy,
                lambda _key: True, policy._monrace_knowledge, parse_snapshots=False,
                knowledge_ledger_path=runtime / "knowledge.jsonl")
        board = policy.with_known_skill_exp(
            parse_snapshot(json.loads(BOARDS["stop"]), policy._monrace_knowledge))
        return policy, board

    def observed(self):
        policy, board = self.town()
        angband_finale.observe(policy, board)
        return policy, board

    # (a) ------------------------------------------------------------------------------------
    def test_a_record(self):
        policy, board = self.town()
        self.assertIsNotNone(mana_storm, "hengbot.mana_storm is missing")
        player = board.player
        self.assertEqual((player.class_id, player.level, board.in_town), (7, 40, True))
        self.assertIs(realm_spells.realm_of(policy, board), realm_spells.CHAOS)
        # The swapped-in plate puts the counted weight over 450: 278 less the cut, as the game's.
        weight = mana_storm.armour_weight(board.equipment)
        self.assertGreater(weight, mana_storm.ARMOUR_WEIGHT_LIMIT)
        self.assertEqual(player.max_mp, mana_storm.max_mana(40, realm_spells._int_index(player),
                                                             armour_weight=weight))
        self.assertEqual(player.max_mp, 276)
        self.assertFalse(any(item.tval == TVAL_CHAOS_BOOK and item.sval == 3
                             for item in (*board.inventory, *policy._home_knowledge_items)))

    # (b) ------------------------------------------------------------------------------------
    def test_b_style_spell_not_played(self):
        _policy, board = self.town()
        self.assertEqual(finale_style.finale_style(board), "spell")
        self.assertFalse(finale_style.active(board))
        self.assertFalse(angband_finale.preparing(board))

    # (c) ------------------------------------------------------------------------------------
    def test_c_finale_unmet_report(self):
        policy, board = self.observed()
        unmet = life_records.finale_unmet(policy)
        self.assertIn("owned:book_chaos_4 0/1", unmet)
        self.assertIn("carried:book_chaos_4 0/1", unmet)
        self.assertIn("spell:mana_storm", unmet)
        self.assertIn("battle_loop:spell preparation phase not implemented", unmet)
        report = policy._angband_finale.report
        self.assertEqual(report["style"], "spell")
        self.assertFalse(report["ready"])
        figures = report["figures"]
        self.assertEqual((figures["level"], figures["max_mp"]), (40, 276))
        restore = report["owned"]["restore_mana"]
        self.assertEqual(restore["required"], figures["restore_mana_carry"])
        self.assertFalse(restore["ready"])
        self.assertTrue(any(row.startswith("owned:star_healing ") for row in unmet))
        self.assertEqual(report["int_line"], mana_storm.INT_LINE)

    def test_c_heartbeat_block_has_the_spell_rows(self):
        """Coordinator 2026-12-16 (n1-a's heartbeat 22:49, build f5e86546a, had no finale_unmet):
        the heartbeat's block (life_records ``current``) on the recorded town board carries the
        report's spell rows (angband_finale ``has_report``)."""
        policy, board = self.observed()
        block = life_records.current(policy, board, 0.0)
        unmet = block.get("finale_unmet") or []
        self.assertIn("spell:mana_storm", unmet)
        self.assertIn("owned:book_chaos_4 0/1", unmet)
        self.assertTrue(angband_finale.has_report(board))

    # (d) ------------------------------------------------------------------------------------
    def test_d_teleport_scrolls_kept(self):
        policy, board = self.town()
        scroll = next((item for item in board.inventory
                       if (item.tval, item.sval) == (TVAL_SCROLL, SV_SCROLL_TELEPORT)), None)
        self.assertIsNotNone(scroll)
        self.assertLess(angband_finale.owned(policy, board, (TVAL_SCROLL, SV_SCROLL_TELEPORT)),
                        angband_finale.CARRY[(TVAL_SCROLL, SV_SCROLL_TELEPORT)])
        self.assertTrue(item_fate.supply_kept(policy, board, scroll))

    # (e) ------------------------------------------------------------------------------------
    def with_book(self, board, level, *, carried=True):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the level raised and the fourth book added
        book = InventoryItem(slot="w", name="混沌の魔法書[ハルマゲドン大全]", count=1,
                             tval=TVAL_CHAOS_BOOK, sval=3, weight=30, aware=True, known=True)
        player = replace(board.player, level=level, can_study=True)
        inventory = (*board.inventory, book) if carried else board.inventory
        return replace(board, player=player, inventory=inventory), book

    def test_e_study_first_at_45(self):
        policy, board = self.town()
        board, _book = self.with_book(board, 45)
        rows = []
        for spell in realm_spells.CHAOS_SPELLS:
            if spell.book == 3:
                level, mana, _ = realm_spells.derived(spell)
                rows.append({"spell_id": spell.spell_id, "level": level,
                             "mana": realm_spells.need_mana(mana),
                             "fail": realm_spells.formula_fail(spell, board.player),
                             "status": "unknown" if level > 40 else "available"})
        realm_spells.observe_list(policy, {
            "type": "spell_list", "turn": board.turn,
            "player": {"mp": board.player.mp, "level": 45, "status": {"stun_rank": 0}},
            "spell_list": {"realm_id": realm_spells.REALM_CHAOS, "spells": rows}})
        self.assertEqual(realm_spell_book.study_choice(policy, board), (3, STORM))

    def test_e_book_wanted_from_42_and_kept_home_below(self):
        policy, board = self.town()
        at42, _ = self.with_book(board, 42, carried=False)
        at41, _ = self.with_book(board, 41, carried=False)
        self.assertIn(3, realm_spell_book.wanted_books(policy, at42))
        self.assertNotIn(3, realm_spell_book.wanted_books(policy, at41))
        # A Home copy (constructed) is taken out from Lv42, not before.
        _, book = self.with_book(board, 41)
        policy._home_knowledge_items = [*policy._home_knowledge_items, book]
        self.assertEqual(realm_spell_book.home_missing(policy, at41, book), 0)
        self.assertEqual(realm_spell_book.home_missing(policy, at42, book), 1)


    # (f) ------------------------------------------------------------------------------------
    def test_f_healing_reserve_only_near_the_finale(self):
        policy, board = self.town()
        healing = (TVAL_POTION, SV_POTION_HEALING)
        # Recorded: Lv40, 23 Healing owned, recall depth below 95F: no reserve (drunk as on main).
        self.assertLess(board.dungeon_recall_depths.get(DUNGEON_ANGBAND, 0), 95)
        self.assertEqual(healing_reserve.gate(policy, board, healing), 0)
        # CONSTRUCTED: Mana Storm learned (a list row), the fourth book in the pack, the 95F recall
        # depth; each condition alone short.
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the learned spell, the book and the recall depth
        near, _book = self.with_book(board, 45)
        near = replace(near, dungeon_recall_depths={**board.dungeon_recall_depths,
                                                    DUNGEON_ANGBAND: 95})
        self.assertEqual(healing_reserve.gate(policy, near, healing), 0)   # not learned
        level, mana, _ = realm_spells.derived(realm_spells.realm_spell(realm_spells.REALM_CHAOS,
                                                                       STORM))
        realm_spells.observe_list(policy, {
            "type": "spell_list", "turn": near.turn,
            "player": {"mp": near.player.mp, "level": 45, "status": {"stun_rank": 0}},
            "spell_list": {"realm_id": realm_spells.REALM_CHAOS, "spells": [
                {"spell_id": STORM, "level": level, "mana": realm_spells.need_mana(mana),
                 "fail": 43, "status": "available"}]}})
        self.assertEqual(healing_reserve.gate(policy, near, healing), 30)
        no_book = replace(near, inventory=board.inventory)
        self.assertEqual(healing_reserve.gate(policy, no_book, healing), 0)
        shallow = replace(near, dungeon_recall_depths=board.dungeon_recall_depths)
        self.assertEqual(healing_reserve.gate(policy, shallow, healing), 0)

    # (g) ------------------------------------------------------------------------------------
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the learned spell (a list row) and the fourth book added at Lv45
    def test_g_black_market_buys_restore_mana_and_star_healing(self):
        """Stage b part 3 (coordinator 2026-12-16): the visited Black Market's optional purchase
        owes Restore Mana and *Healing* up to the carry, only once Mana Storm is learned and the
        fourth book owned; never Healing or Resistance for this style."""
        from hengbot.model import SV_POTION_RESTORE_MANA, SV_POTION_STAR_HEALING
        policy, board = self.town()
        restore = (TVAL_POTION, SV_POTION_RESTORE_MANA)
        star = (TVAL_POTION, SV_POTION_STAR_HEALING)
        self.assertEqual(angband_finale.shortage(policy, board, restore), 0)   # recorded Lv40
        learned, _book = self.with_book(board, 45)
        self.assertEqual(angband_finale.shortage(policy, learned, star), 0)     # not learned
        level, mana, _ = realm_spells.derived(realm_spells.realm_spell(realm_spells.REALM_CHAOS,
                                                                       STORM))
        realm_spells.observe_list(policy, {
            "type": "spell_list", "turn": learned.turn,
            "player": {"mp": learned.player.mp, "level": 45, "status": {"stun_rank": 0}},
            "spell_list": {"realm_id": realm_spells.REALM_CHAOS, "spells": [
                {"spell_id": STORM, "level": level, "mana": realm_spells.need_mana(mana),
                 "fail": 43, "status": "available"}]}})
        figures = mana_storm.board(policy, learned)
        self.assertEqual(angband_finale.shortage(policy, learned, restore),
                         figures.carry - angband_finale.owned(policy, learned, restore))
        self.assertEqual(angband_finale.shortage(policy, learned, star),
                         max(0, 15 - angband_finale.owned(policy, learned, star)))
        self.assertGreater(angband_finale.shortage(policy, learned, restore), 0)
        self.assertEqual(angband_finale.shortage(policy, learned, (TVAL_POTION, SV_POTION_HEALING)), 0)
        ware = InventoryItem(slot="a", name="魔力復活の薬", count=5, tval=TVAL_POTION,
                             sval=SV_POTION_RESTORE_MANA, aware=True, known=True)
        self.assertTrue(angband_finale.black_market_wanted(policy, learned, ware))
        no_book = replace(learned, inventory=board.inventory)
        self.assertEqual(angband_finale.shortage(policy, no_book, restore), 0)


if __name__ == "__main__":
    unittest.main()
