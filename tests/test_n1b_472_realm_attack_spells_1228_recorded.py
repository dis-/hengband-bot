"""A caster's attack spells answer where they are worth more than its arrows (n1-b life-472, 2026-12-27).

Owner 2026-12-28 (verbatim): 「n1-bは攻撃呪文を潤沢に持つキャラクタだが本当に矢は要るのか？」

Recorded (tests/extract_n1b_472_realm_attack_spells_1228_fixture.py): five boards of the Lv40
Warrior-Mage on 64F, 196 mana or more left of 231: on four it fired a plain arrow, on one it struck the
hostile beside it.

DECLARED RECONSTRUCTED: each board is decided by the policy restored from the same life's 12:48 town
checkpoint (fixtures/n1b-472-pack-full-churn-1227), which holds the spell lists the game showed it.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import dataclasses
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import me_ranged_first, realm_attack_spells, realm_spell_book, realm_spells
from hengbot.me_device_attacks import race_flags
from hengbot.model import TVAL_ARCANE_BOOK, TVAL_ARROW, TVAL_CHAOS_BOOK, parse_snapshot
from hengbot.realm_spells_input import compile_spell
from support.town_arrival_fixture import load
from test_n1b_warrior_mage_1222 import wm_lists
import test_realm_spells_input_1126 as spell_input
from tests.support.recorded import EDIT, _policy
from hengbot.monrace_knowledge import load_monrace_knowledge

FIXTURES = Path(__file__).with_name("fixtures")
TOWN = FIXTURES / "n1b-472-pack-full-churn-1227" / "visit"
BOARDS = FIXTURES / "n1b-472-realm-attack-spells-1228" / "boards.json.xz"
ON_RAY, BESIDE, IMMUNE = "13501713", "13504084", "13507374"
OFF_RAY, CORNER = "13510220", "13520059"
SECOND = realm_spells.SECOND_REALM_OFFSET
FIRE_BALL, DOOM_BOLT = "ranged:realm-spell:fire-ball", "ranged:realm-spell:doom-bolt"


class RecordedShotsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(lzma.decompress(BOARDS.read_bytes()))

    def decide(self, turn, change=None):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy = load(TOWN, Path(scratch.name))[0]
        raw = copy.deepcopy(self.rows[turn]["board"])
        if change is not None:
            change(raw)
        board = policy.with_known_skill_exp(parse_snapshot(raw, policy._monrace_knowledge))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return policy, board, key

    def book(self, board, tval, sval):
        return next(item for item in board.inventory if (item.tval, item.sval) == (tval, sval))

    def assert_cast(self, turn, reason, aim):
        policy, board, key = self.decide(turn)
        self.assertTrue(self.rows[turn]["reason"].startswith("ranged:fire"))
        self.assertEqual(policy.last_reason, reason)
        prefix, (step,) = compile_spell(key, reason)   # the executor's reading of the key
        self.assertEqual((prefix, step.purpose), ("m", "cast"))
        self.assertEqual(step.book, self.book(board, TVAL_CHAOS_BOOK, 1).slot)
        self.assertEqual(step.letter, {FIRE_BALL: "e", DOOM_BOLT: "d"}[reason])
        self.assertRegex(key, aim)
        return policy, board, key

    def test_an_arrow_board_with_mana_casts_the_ball_along_the_ray(self):
        _policy_, _board, key = self.assert_cast(ON_RAY, FIRE_BALL, r"^m[a-w]e[1-9]$")
        self.assertEqual(key[-1], self.rows[ON_RAY]["key"][-1])   # the arrow's direction

    def test_off_the_rays_the_cast_names_the_cell(self):
        self.assert_cast(OFF_RAY, FIRE_BALL, r"^m[a-w]e@\d+,\d+$")

    def test_a_resisted_element_is_not_chosen(self):
        policy, board, _key = self.assert_cast(IMMUNE, DOOM_BOLT, r"^m[a-w]d")
        target = min((each for each in board.visible_monsters if each.hostile),
                     key=lambda each: each.distance)
        self.assertIn("IM_FIRE", race_flags(policy, target))

    def test_past_a_corner_a_ball_would_fly_over_the_target(self):
        self.assert_cast(CORNER, DOOM_BOLT, r"^m[a-w]d@\d+,\d+$")

    def test_under_the_reserve_the_arrow_is_shot(self):
        policy, board, _key = self.decide(ON_RAY)
        reserve = realm_attack_spells.mana_reserve(policy, board, board.dungeon_level)
        teleport = realm_spells.escape_reserve(policy, board)
        word = realm_spells.cost(policy, realm_spells.CHAOS_WORD_OF_DESTRUCTION + SECOND)
        self.assertEqual(reserve, teleport + word)   # ten staff charges hold the 60F table's ten uses
        self.assertEqual(realm_attack_spells.mana_reserve(policy, board, 80), teleport + 10 * word)

        def drained(raw):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the mana one short of the cheapest attack above the reserve
            raw["player"]["mp"] = reserve + min(
                realm_spells.cost(policy, spell.spell_id)
                for spell, _power, _rate in realm_attack_spells.held(policy, board)) - 1
        policy, _board, key = self.decide(ON_RAY, drained)
        self.assertEqual((policy.last_reason, key),
                         (self.rows[ON_RAY]["reason"], self.rows[ON_RAY]["key"]))

    def test_a_shot_worth_more_than_the_spell_is_shot(self):
        def seeker(raw):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the plain arrows named as rounds worth 300 a shot
            for raw_item in raw["inventory"]:
                if raw_item["tval"] == TVAL_ARROW:
                    raw_item["name"] = raw_item["name"].replace("(78/shot 78/turn)", "(300/shot 300/turn)")
        policy, _board, key = self.decide(ON_RAY, seeker)
        self.assertEqual((policy.last_reason, key),
                         (self.rows[ON_RAY]["reason"], self.rows[ON_RAY]["key"]))

    def test_the_pack_keeps_the_books_it_casts_from(self):
        policy, board, _key = self.decide(ON_RAY)
        kept = {(item.tval, item.sval) for item in board.inventory
                if realm_spell_book.own_cast_book(policy, board, item)
                and not realm_spell_book.shelved(policy, board, item)}
        self.assertLessEqual({(TVAL_CHAOS_BOOK, 1), (TVAL_ARCANE_BOOK, 0), (TVAL_ARCANE_BOOK, 2)}, kept)
        # Magic Rocket (book 3) is not learned at Lv40: its book waits at Home.
        self.assertNotIn((TVAL_CHAOS_BOOK, 2), kept)
        self.assertTrue(realm_attack_spells.book_cast_from(
            policy, board, self.book(board, TVAL_CHAOS_BOOK, 1)))
        # Learned and reliable, it goes along.
        listing = getattr(policy, realm_spells.POLICY_LISTS)[(21 + SECOND) // realm_spells.SPELLS_PER_BOOK]
        # DECLARED CONSTRUCTED: Magic Rocket learned at a 10% fail.
        listing["rows"][21 + SECOND].update(status="available", level=40, fail=10)
        self.assertFalse(realm_spell_book.shelved(policy, board, self.book(board, TVAL_CHAOS_BOOK, 2)))

    def test_out_of_rounds_the_spell_answers(self):
        def spent(raw):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the arrows gone
            raw["inventory"] = [item for item in raw["inventory"] if item["tval"] != TVAL_ARROW]
        policy, _board, _key = self.decide(ON_RAY, spent)
        self.assertEqual(policy.last_reason, FIRE_BALL)

    def test_beside_a_hostile_the_better_blow_stays_and_without_it_the_spell_answers(self):
        policy, _board, key = self.decide(BESIDE)
        self.assertEqual((policy.last_reason, key), ("melee", self.rows[BESIDE]["key"]))

        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the player afraid (the game refuses the blow)
        def afraid(raw):
            raw["player"]["status"]["afraid"] = True
        policy, board, _key = self.decide(BESIDE, afraid)
        target = next(each for each in board.visible_monsters if each.hostile and each.distance == 1)
        self.assertIsNotNone(me_ranged_first.attack_key(policy, board, target))
        self.assertTrue(policy.last_reason.startswith(realm_attack_spells.REASON), policy.last_reason)

    def test_the_plain_arrows_leave_the_pack_and_the_best_stay(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, _journal, steps = load(TOWN, Path(scratch.name))
        board = steps[0][1]()   # the recorded town arrival of 12:48
        self.assertTrue(board.in_town)
        launcher = policy._equipped_launcher(board)
        # As recorded (an 84F dive whose reserve is over the whole mana bar, and quest 31 asking
        # rounds) both stacks stay.
        self.assertEqual(realm_attack_spells.pool_cast(policy, board, policy._intended_dive_depth(board)), 0)
        self.assertIsNone(realm_attack_spells.sole_stack(policy, board, launcher))
        self.assertEqual(len(policy._retained_ammo_slots(board, launcher.ammo_tval)), 2)
        both = policy._ammo_procurement_target(board)
        # DECLARED CONSTRUCTED: the same visit before a 64F dive.
        with mock.patch.object(policy, "_intended_dive_depth", lambda _snapshot: 64):
            self.assertIsNone(realm_attack_spells.sole_stack(policy, board, launcher))   # quest 31
            with mock.patch.object(policy, "_quest_strategy_for_errand_or_floor", lambda _snapshot: None):
                best = realm_attack_spells.sole_stack(policy, board, launcher)
                self.assertIn("追尾", best.name)
                self.assertEqual(policy._ammo_procurement_target(board), best.count)
                self.assertLess(best.count, both)
                self.assertEqual(policy._retained_ammo_slots(board, launcher.ammo_tval), {best.slot})


class StudyOrderTest(unittest.TestCase):
    def test_the_attack_spells_come_after_the_escapes_and_before_the_rest(self):
        """The Warrior-Mage board of tests/test_n1b_warrior_mage_1222.py (DECLARED CONSTRUCTED there)."""
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        raw = json.loads(lzma.decompress(BOARDS.read_bytes()))[ON_RAY]["board"]
        wonder, fire_ball, teleport_other = 8 + SECOND, 12 + SECOND, realm_spells.CHAOS_TELEPORT_OTHER + SECOND
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), monrace)
            board = parse_snapshot(raw, monrace)
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a study offered on the board
            board = dataclasses.replace(board, player=dataclasses.replace(board.player, can_study=True))
            for unknown, expected in (({wonder, fire_ball, teleport_other}, teleport_other),
                                      ({wonder, fire_ball}, fire_ball), ({wonder}, wonder)):
                wm_lists(policy, board, unknown=unknown)
                self.assertEqual(realm_spell_book.study_choice(policy, board)[1], expected)


class AimedAtACellTest(unittest.TestCase):
    send, port = spell_input.SpellInputTest.send, spell_input.SpellInputTest.port

    def test_the_cast_answers_the_direction_question(self):
        game = spell_input.SpellGame(aimed=("e",))
        self.send(game, "mae4", FIRE_BALL)
        self.assertEqual(game.accepted, ["m", "a", "e", "4"])
        self.assertEqual(game.state["turn"], 5001)


if __name__ == "__main__":
    unittest.main()
