"""The SPELL style's attack provider in the 99F/100F battle (chaos-finale-battle-1216, part 1).

Owner 2026-12-16 (verbatim) 「n1-a 混沌の戦士(カオス)は最終戦を魔力の嵐で戦う方が条件を満たしやすい
ことが多い。」; coordinator 2026-12-16 (stage b part 1): one seam where the Rocket is fired
(angband_finale_battle ``_shot_key``); the SPELL style casts Mana Storm from the fourth book, never
with less MP than its cost, a Restore Mana when the MP is below one cast; the lines, distances,
retreat and recovery are the DEVICE battle's.

Recorded: n1-b life-411's Angband 99F board (tests/fixtures/n1b-411-angband-cap-1119, Lv50
Magic-Eater, 1103 HP) and its town-arrival policy, the fixture the DEVICE battle's own recorded
tests read (test_angband_finale_battle_1120_recorded).

DECLARED CONSTRUCTED -- the DEVICE fixture with the class and the spell swapped
(``DeviceFixtureClassAndSpellSwapped``): the class changed to the Chaos Warrior (7) and the realm
to Chaos (the policy's own book tval), a spell list with Mana Storm learned, the fourth Chaos book
in the pack, the MP asked, a Restore Mana stack, Oberon placed in the open in line at distance 4,
haste and the Resistance shown, resist curse worn, the readiness latch set; the SPELL style played
(finale_style ``ACTIVE_STYLES`` patched with ``SPELL``, as part 5 would once the readiness holds).
The DEVICE test runs the recorded class on the same constructed board.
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
from unittest import mock

from hengbot import angband_finale, angband_finale_battle as battle, finale_prep, finale_style
from hengbot import area_mapping, me_powerful_activation, realm_spells
from hengbot.me_device_attacks import POWERFUL_REASON
from hengbot.model import (
    AbilitySources, GridState, InventoryItem, Position, SV_POTION_RESTORE_MANA, TVAL_CHAOS_BOOK,
    TVAL_POTION, parse_snapshot,
)
from support.town_arrival_fixture import load

try:
    from hengbot import spell_finale
    STORM_REASON = getattr(spell_finale, "STORM_REASON", "angband-finale:mana-storm")
except ImportError:  # main before stage (a): the assertions below fail, not the import
    spell_finale = None
    STORM_REASON = "angband-finale:mana-storm"

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-411-angband-cap-1119"
OBERON = 860
STORM = 29
OPPOSITION = ("resist_acid", "resist_elec", "resist_fire", "resist_cold", "resist_pois")
SPELL_STYLES = frozenset({finale_style.DEVICE, "spell"})


def decide(policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


class DeviceFixtureClassAndSpellSwappedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.arrival, _, _ = load(FIXTURE, Path(cls.scratch.name))
        cls.raw = json.loads(lzma.decompress((FIXTURE / "angband-99f-board.json.xz").read_bytes()))
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the food state full, as the DEVICE battle tests (the eat ahead is not this test's subject)
        cls.raw["player"]["food_state"] = "full"

    @classmethod
    def tearDownClass(cls):
        cls.arrival._home_disposal.history_path.unlink(missing_ok=True)
        cls.scratch.cleanup()

    def setUp(self):
        self.policy = copy.deepcopy(self.arrival)
        finale_prep.phase(self.policy).lifted = True
        self.policy.__dict__.pop(area_mapping.MEMORY, None)
        self.recorded = parse_snapshot(copy.deepcopy(self.raw), self.policy._monrace_knowledge)
        self.here = self.recorded.player.position
        battle.battle(self.policy, self.recorded).phase = battle.BATTLE

    def at(self, dy, dx):
        return Position(self.here.y + dy, self.here.x + dx)

    def board(self, *, swapped=True, mp=400, restore=True, blind=False, oberon=True):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the DEVICE fixture with the class and the spell swapped (Chaos Warrior, Mana Storm, the fourth book, MP, Restore Mana, Oberon in the open)
        board = self.recorded
        grids = dict(board.grids)
        for dy in range(-6, 7):
            for dx in range(-6, 7):
                cell = self.at(dy, dx)
                base = grids.get(cell) or GridState(cell, True, True, False, False, False, False, False)
                grids[cell] = replace(base, known=True, passable=True, wall=False, can_dig=False,
                                      permanent=False, is_closed_door=False, is_door=False,
                                      trap=False, marked=True, in_view=True, lit=True,
                                      has_up_stairs=False, has_down_stairs=False)
        monsters = []
        if oberon:
            template = board.visible_monsters[1]
            hp = getattr(self.policy._monrace_knowledge.get(OBERON), "max_hp", 10000)
            monsters.append(replace(template, index=900, race_id=OBERON, position=self.at(0, 4),
                                    asleep=False, hp=hp, max_hp=hp, name="オベロン", distance=4))
        sources = {name: board.player.ability_sources[name] for name in board.player.ability_sources}
        sources["resist_curse"] = frozenset({"equipment"})
        player = replace(board.player, abilities=board.player.abilities | {"resist_curse"},
                         ability_sources=AbilitySources(sources),
                         speed_display=(board.player.speed, "+35", "yellow", False),
                         status_bar=tuple(OPPOSITION))
        inventory = list(board.inventory)
        healing = next(item for item in inventory if item.tval == TVAL_POTION)
        if swapped:
            player = replace(player, class_id=7, mp=mp, max_mp=max(mp, 400))
            if blind:
                player = replace(player, blind=True)
            inventory.append(InventoryItem(slot="v", name="混沌の魔法書[ハルマゲドン大全]", count=1,
                                           tval=TVAL_CHAOS_BOOK, sval=3, weight=30, aware=True,
                                           known=True))
            if restore:
                inventory.append(replace(healing, slot="w", sval=SV_POTION_RESTORE_MANA, count=20,
                                         name="魔力復活の薬"))
            self.policy._own_book_tvals = {TVAL_CHAOS_BOOK}
            level, mana, _ = realm_spells.derived(realm_spells.realm_spell(realm_spells.REALM_CHAOS,
                                                                           STORM))
            realm_spells.observe_list(self.policy, {
                "type": "spell_list", "turn": board.turn,
                "player": {"mp": mp, "level": 50, "status": {"stun_rank": 0}},
                "spell_list": {"realm_id": realm_spells.REALM_CHAOS, "spells": [
                    {"spell_id": STORM, "level": level, "mana": realm_spells.need_mana(mana),
                     "fail": 25, "status": "available"}]}})
        return replace(board, grids=grids, visible_monsters=monsters, detected_monsters=[],
                       player=player, inventory=inventory)

    def test_device_keeps_the_rocket(self):
        """The recorded class on the same board: the powered Rocket, as before the seam."""
        board = self.board(swapped=False)
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, POWERFUL_REASON)
        oberon = self.at(0, 4)
        self.assertEqual(key, me_powerful_activation.racial_key("wand", 29) + f"@{oberon.y},{oberon.x}")

    def test_swapped_casts_mana_storm_at_the_target(self):
        board = self.board()
        self.assertEqual(finale_style.finale_style(board), "spell")
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            key, reason = decide(self.policy, board)
        self.assertEqual(reason, STORM_REASON)
        oberon = self.at(0, 4)
        # m + the fourth book's answer + Mana Storm's letter (29 % 8 = 5: f) + the target's cell
        self.assertRegex(key, rf"^m.f@{oberon.y},{oberon.x}$")

    def test_swapped_restore_mana_below_one_cast(self):
        cost = realm_spells.need_mana(realm_spells.derived(
            realm_spells.realm_spell(realm_spells.REALM_CHAOS, STORM))[1])
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            _key, reason = decide(self.policy, self.board(mp=cost - 1))
            self.assertEqual(reason, battle.RESTORE_MANA_REASON)
            _key, reason = decide(self.policy, self.board(mp=cost))
            self.assertEqual(reason, STORM_REASON)

    def test_swapped_short_without_restore_mana_recalls(self):
        """Part 5 (coordinator 2026-12-17): MP short of one cast and no Restore Mana left -- the
        battle's own leave: Word of Recall (``spell_out`` among the recall cases), never a cast."""
        cost = realm_spells.need_mana(realm_spells.derived(
            realm_spells.realm_spell(realm_spells.REALM_CHAOS, STORM))[1])
        board = self.board(mp=cost - 1, restore=False)
        # Absent on main: the assertion fails there, not the lookup.
        spell_out = getattr(battle, "spell_out", lambda *_: False)
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            self.assertTrue(spell_out(self.policy, board))
            _key, reason = decide(self.policy, board)
            self.assertEqual(reason, battle.RECALL_REASON)
            self.assertIn("spell-out", battle.battle(self.policy, board).recall_why)
            self.assertFalse(spell_out(self.policy, self.board(mp=cost - 1)))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the swapped board with the recall counting down
    def test_swapped_short_while_recalling_teleports_off_the_line(self):
        """While the recall counts down, the board in Oberon's line (distance 4, the open) with
        no cast left teleports away instead of standing there."""
        cost = realm_spells.need_mana(realm_spells.derived(
            realm_spells.realm_spell(realm_spells.REALM_CHAOS, STORM))[1])
        board = self.board(mp=cost - 1, restore=False)
        board = replace(board, player=replace(board.player, recalling=True))
        held = battle.battle(self.policy, board)
        target = battle.target_monster(board)
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            key = battle._shot_key(self.policy, board, held, target)
        self.assertIsNotNone(key)
        self.assertIn(self.policy.last_reason,
                      {battle.TELEPORT_REASON, battle.TELEPORT_STAFF_REASON})

    def test_swapped_blind_heals_before_the_cast(self):
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            _key, reason = decide(self.policy, self.board(blind=True))
        self.assertIn(reason, {battle.HEAL_REASON, battle.ABSORBED_HEAL_REASON})

    def test_swapped_recovery_restores_mana_below_one_cast_only(self):
        cost = realm_spells.need_mana(realm_spells.derived(
            realm_spells.realm_spell(realm_spells.REALM_CHAOS, STORM))[1])
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            short = self.board(mp=cost - 1, oberon=False)
            self.assertIsNotNone(battle._restore_mana(self.policy, short))
            self.assertEqual(self.policy.last_reason, battle.RESTORE_MANA_REASON)
            self.assertIsNone(battle._restore_mana(self.policy, self.board(mp=cost, oberon=False)))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the swapped board's abilities with resist light only, then with resist blindness
    def test_swapped_gate_asks_resist_blindness_not_light(self):
        """Part 2: Oberon's BLIND and BRAIN_SMASH blind a player without resist blindness, and the
        cast command is refused while blind (cmd-spell.cpp:948); resist light does not stand in."""
        either = "|".join(angband_finale.BLIND_OR_LITE)
        board = self.board()
        lite = replace(board, player=replace(
            board.player, abilities=(board.player.abilities - {"resist_blind"}) | {"resist_lite"}))
        self.assertNotIn(either, angband_finale.board_missing(self.policy, lite))
        self.assertIn("resist_blind", spell_finale.board_missing(self.policy, lite))
        blind = replace(board, player=replace(
            board.player, abilities=board.player.abilities | {"resist_blind"}))
        self.assertNotIn("resist_blind", spell_finale.board_missing(self.policy, blind))
        self.assertNotIn(either, spell_finale.board_missing(self.policy, blind))

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a monster added beside the swapped board after a failed cast's chaotic effect
    def test_swapped_chaotic_summon_teleports(self):
        """chaos-finale-wild-magic-1217: a failed Chaos-book cast's wild_magic summons with no
        monster's summon message (cmd-spell.cpp:1123, spells-random.cpp:253); a hostile not on the
        previous board after our chaotic effect is that summon, answered as one: the teleport."""
        before = self.board()
        held = battle.battle(self.policy, before)
        battle._observe(self.policy, before, held)
        template = self.recorded.visible_monsters[0]   # a recorded non-target
        newcomer = replace(template, index=901, position=self.at(-1, -1), distance=1)
        for text in ("カオス的な効果を発生した！", "You produce a chaotic effect!"):
            with self.subTest(text):
                after = replace(before, visible_monsters=[*before.visible_monsters, newcomer],
                                messages=(text,))
                battle._observe(self.policy, after, held)
                self.assertTrue(held.summoned)
                battle._observe(self.policy, before, held)   # the newcomer gone again
        # The same newcomer with no chaotic effect: not a summon by this rule.
        walked_in = replace(before, visible_monsters=[*before.visible_monsters, newcomer])
        battle._observe(self.policy, walked_in, held)
        self.assertFalse(held.summoned)
        # The chaotic effect with no newcomer (a teleport, a mutation...): not a summon.
        battle._observe(self.policy, replace(before, messages=("カオス的な効果を発生した！",)), held)
        self.assertFalse(held.summoned)
        battle._observe(self.policy, before, held)
        after = replace(before, visible_monsters=[*before.visible_monsters, newcomer],
                        messages=("カオス的な効果を発生した！",))
        with mock.patch.object(finale_style, "ACTIVE_STYLES", SPELL_STYLES):
            _key, reason = decide(self.policy, after)
        self.assertIn(reason, {battle.TELEPORT_REASON, battle.TELEPORT_STAFF_REASON})

    def test_spell_not_played_without_its_preparation_phase(self):
        """Part 5: SPELL joins ACTIVE_STYLES only with its preparation phase and every readiness
        row met; the battle_loop row names the phase, not the (written) battle."""
        self.assertIs(getattr(spell_finale, "BATTLE_PROVIDER_IMPLEMENTED", None), True)
        self.assertIs(getattr(spell_finale, "PREPARATION_IMPLEMENTED", None), False)
        self.assertNotIn(finale_style.SPELL, finale_style.ACTIVE_STYLES)
        row = spell_finale.readiness(self.policy, self.board())["battle_loop"]
        self.assertEqual(row, {"ready": False, "reason": "spell preparation phase not implemented"})

    def test_swapped_overspend_reads_the_storm_plan(self):
        board = self.board()
        goal = angband_finale.restore_mana_goal(self.policy, board)
        from hengbot import mana_storm
        self.assertEqual(goal, mana_storm.board(self.policy, board).target)


if __name__ == "__main__":
    unittest.main()
