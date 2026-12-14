"""n1-a's next character: an Amberite Chaos Warrior whose Word of Destruction is its *Destruction*
(supervisor 2026-12-14).

Owner 2026-12-14 (verbatim): 「n1-aの長時間の進展のなさから、現状君には破壊の杖の在庫をキープする
能力がないことが明確になった。踏まえて、同じキャラクタで勝利可能にする方針を考えるか別のキャラクタを
始めるか選択しなさい。」「n1-aは魔道具術師以外を選択する必要がある」.

Game facts checked here against C:/hengband/lib/edit:

- SpellDefinitions.jsonc CHAOS: every base row of realm_spells.CHAOS_SPELLS (Word of Destruction:
  id 14, the second book's seventh spell, L30 M20 D80); ClassMagicDefinitions.jsonc CHAOS_WARRIOR:
  realms CHAOS and DEMON with no aptitude (0), so the derived numbers are the base ones
  (magic-aptitude.cpp), the cost at no proficiency 19/12 of it (mod_need_mana).
- The fail the board's list is built with is realm_spells.formula_fail (spell-info.cpp
  spell_chance), the game formula on the board's own level and INT index.

The board (tests/fixtures/n1a-destruction-thrift-1213, n1-a life-546, Amberite Rogue CL50, HP 906
of 1129 on Angband 57F at turn 20408421): the HP emergency rung used the Staff of *Destruction*
(``emergency:destruction`` ``ur``).

DECLARED CONSTRUCTED on that board: player ``class_id`` 7 (Chaos Warrior), ``mp``/``max_mp``
(MANA), the carried Sorcery books replaced by the Chaos books 0 and 1 (tval 93, the same slots,
inscriptions dropped); on the policy ``_own_book_tvals`` {93} (the Chaos realm's sheet) and the
two books' ``spell_list`` records (realm_id 4) with the spells up to the board's level learned and
each fail formula_fail.  The Magic-Eater case keeps the board's class and the policy as recorded.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import destruction_means, destruction_use, realm_spell_book, realm_spells
from hengbot.class_roles import (
    PLAYER_CLASS_MAGIC_EATER, casts_absorbed_powers, casts_realm_spells, plays_as_warrior,
    plays_by_magic_commands,
)
from hengbot.model import (
    SV_STAFF_DESTRUCTION, TVAL_CHAOS_BOOK, TVAL_SORCERY_BOOK, TVAL_STAFF, parse_snapshot,
)
from hengbot.monrace_knowledge import _strip_jsonc, load_monrace_knowledge
from hengbot.policy_constants import DESTRUCTION_GATE_LABEL
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1a-destruction-thrift-1213"
EMERGENCY = 20408421
STAFF_KEY = ("emergency:destruction", "ur")
CHAOS_WARRIOR = 7
MANA = 150
WORD = realm_spells.CHAOS_WORD_OF_DESTRUCTION


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


def _edit(name):
    return json.loads(_strip_jsonc((EDIT / name).read_text(encoding="utf-8-sig")))


def chaos_board(raw, *, staff=True):
    """DECLARED CONSTRUCTED: the recorded board as a Chaos Warrior's (see the module text)."""
    raw = copy.deepcopy(raw)
    raw["player"].update(class_id=CHAOS_WARRIOR, mp=MANA, max_mp=MANA)
    books = [entry for entry in raw["inventory"] if entry.get("tval") == TVAL_SORCERY_BOOK]
    if len(books) < 2:
        raise AssertionError("the recorded pack holds fewer than two Sorcery books")
    for sval, entry in enumerate(books[:2]):
        entry.update(tval=TVAL_CHAOS_BOOK, sval=sval, name=f"[chaos {sval}]", inscription="", count=1)
    raw["inventory"] = [entry for entry in raw["inventory"]
                        if entry.get("tval") != TVAL_SORCERY_BOOK
                        and (staff or (entry.get("tval"), entry.get("sval"))
                             != (TVAL_STAFF, SV_STAFF_DESTRUCTION))]
    return raw


def chaos_lists(policy, snapshot, *, learn_word=True):
    """DECLARED CONSTRUCTED: the Chaos books' lists as the game draws them on ``snapshot``."""
    player = snapshot.player
    policy._own_book_tvals = frozenset({TVAL_CHAOS_BOOK})
    for book_index in (0, 1):
        rows = []
        for spell in realm_spells.CHAOS_SPELLS:
            if spell.book != book_index:
                continue
            level, mana, _ = realm_spells.derived(spell)
            known = level <= player.level and (learn_word or spell.spell_id != WORD)
            rows.append({"spell_id": spell.spell_id, "level": level,
                         "mana": realm_spells.need_mana(mana),
                         "fail": realm_spells.formula_fail(spell, player),
                         "status": "available" if known else "unknown"})
        realm_spells.observe_list(policy, {
            "type": "spell_list", "turn": snapshot.turn,
            "player": {"mp": player.mp, "level": player.level, "status": {"stun_rank": 0}},
            "spell_list": {"realm_id": realm_spells.REALM_CHAOS, "spells": rows}})


class GameDataTest(unittest.TestCase):
    def test_the_chaos_table_is_the_game_data(self):
        realms = _edit("SpellDefinitions.jsonc")
        realms = realms["realms"] if isinstance(realms, dict) else realms
        chaos = next(realm for realm in realms if realm["name"] == "CHAOS")
        edit = {spell["spell_id"]: (book_index, place, spell["spell_tag"], spell["learn_level"],
                                    spell["mana_cost"], spell["difficulty"])
                for book_index, book in enumerate(chaos["books"])
                for place, spell in enumerate(book["spells"])}
        ours = {spell.spell_id: (spell.book, ord(spell.letter) - ord("a"), spell.tag,
                                 spell.base_level, spell.base_mana, spell.base_difficulty)
                for spell in realm_spells.CHAOS_SPELLS}
        self.assertEqual(ours, edit)
        self.assertEqual(edit[WORD][:3], (1, 6, "Word_of_Destruction"))
        self.assertEqual(edit[realm_spells.CHAOS_TELEPORT_SELF][2], "Teleport_Self")
        self.assertEqual(edit[realm_spells.CHAOS_TELEPORT_OTHER][2], "Teleport_Other")

    def test_the_chaos_warrior_has_no_aptitude(self):
        classes = _edit("ClassMagicDefinitions.jsonc")
        classes = classes["classes"] if isinstance(classes, dict) else classes
        row = next(entry for entry in classes if entry.get("name") == "CHAOS_WARRIOR")
        self.assertEqual([(realm["name"], realm.get("aptitude", 0)) for realm in row["realms"]],
                         [("CHAOS", 0), ("DEMON", 0)])
        self.assertEqual((row["magic_status"], row["armour_weight_limit"]), ("INT", 450))
        self.assertEqual(realm_spells.class_aptitude(realm_spells.REALM_CHAOS), 0)

    def test_word_of_destruction_numbers(self):
        spell = realm_spells.realm_spell(realm_spells.REALM_CHAOS, WORD)
        self.assertEqual(realm_spells.derived(spell), (30, 20, 80))
        self.assertEqual(realm_spells.need_mana(20), 32)        # 20 * 19 / 12, no proficiency
        self.assertEqual(realm_spells.need_mana(20, realm_spells.SPELL_EXP_EXPERT), 20)

    def test_the_chaos_warrior_plays_as_a_warrior_and_not_as_a_magic_eater(self):
        self.assertTrue(plays_as_warrior(CHAOS_WARRIOR))
        self.assertTrue(casts_realm_spells(CHAOS_WARRIOR))
        self.assertFalse(casts_absorbed_powers(CHAOS_WARRIOR))
        self.assertFalse(plays_by_magic_commands(CHAOS_WARRIOR))


class ChaosWarriorBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.rows = _xz("boards.json.xz")["emergency"]
        cls.live = {turn: (reason, key) for turn, reason, key in _xz("live-decisions.json.xz")}

    def drive(self, change=None, lists=None):
        """(policy, the emergency board, (reason, key)) after replaying the window with each
        board passed through ``change`` and the policy through ``lists`` before the decision."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = parse_snapshot(change(self.rows[0]) if change else copy.deepcopy(self.rows[0]),
                               self.monrace)
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        previous = None
        for count, raw in enumerate(self.rows):
            raw = change(raw) if change else copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            if lists is not None:
                lists(policy, board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if board.turn == EMERGENCY:
                return policy, board, (policy.last_reason, key)
            live_reason, live_key = self.live[board.turn]
            policy.confirm_key_posted(live_key or key)
            previous = live_reason
        raise AssertionError("the emergency board is not in the window")

    def test_the_record(self):
        self.assertEqual(self.live[EMERGENCY], STAFF_KEY)

    def test_the_word_is_reliable_on_the_board(self):
        policy, board, _ = self.drive(chaos_board, chaos_lists)
        self.assertEqual((board.player.class_id, board.player.level, board.dungeon_level),
                         (CHAOS_WARRIOR, 50, 57))
        spell = realm_spells.realm_spell(realm_spells.REALM_CHAOS, WORD)
        self.assertGreaterEqual(realm_spells.success(policy, board, WORD),
                                realm_spells.RELIABLE_MIN_SUCCESS)
        self.assertIs(realm_spells.destruction_spell(policy, board), spell)
        reserve = realm_spells.escape_reserve(policy, board)
        self.assertEqual(reserve, realm_spells.need_mana(9))     # Teleport Self, M9
        self.assertEqual(realm_spells.destruction_spell_uses(policy, board),
                         (MANA - reserve) // realm_spells.need_mana(20))

    def test_a_the_50f_gate_is_met_by_the_learned_word(self):
        def no_staff(raw):
            return chaos_board(raw, staff=False)

        policy, board, _ = self.drive(no_staff, chaos_lists)
        self.assertFalse(any(item.tval == TVAL_STAFF for item in board.inventory
                             if item.sval == SV_STAFF_DESTRUCTION))
        self.assertTrue(destruction_use.holds_means(policy, board))
        self.assertGreater(destruction_means.Means(policy, board).spell_uses, 0)
        self.assertNotIn(DESTRUCTION_GATE_LABEL, policy._missing_required_abilities(board, 57))

    def test_a_the_50f_gate_is_unmet_without_the_word(self):
        def no_staff(raw):
            return chaos_board(raw, staff=False)

        def unlearned(policy, snapshot):
            chaos_lists(policy, snapshot, learn_word=False)

        policy, board, _ = self.drive(no_staff, unlearned)
        self.assertFalse(destruction_use.holds_means(policy, board))
        self.assertEqual(destruction_means.Means(policy, board).spell_uses, 0)
        self.assertIn(DESTRUCTION_GATE_LABEL, policy._missing_required_abilities(board, 57))

    def test_b_the_emergency_ladder_casts_the_word_where_it_used_the_staff(self):
        policy, board, decided = self.drive(chaos_board, chaos_lists)
        expected = realm_spells.cast_key(board, WORD, realm_id=realm_spells.REALM_CHAOS)
        self.assertEqual(expected[0], "m")
        self.assertEqual(expected[2], "g")                       # the second book's seventh spell
        self.assertEqual(decided, (STAFF_KEY[0] + destruction_use.SPELL_SUFFIX, expected))
        self.assertGreaterEqual(destruction_use.success(policy, board),
                                realm_spells.RELIABLE_MIN_SUCCESS)

    def test_the_chaos_books_are_kept(self):
        policy, board, _ = self.drive(chaos_board, chaos_lists)
        for item in board.inventory:
            if item.tval == TVAL_CHAOS_BOOK:
                with self.subTest(sval=item.sval):
                    self.assertTrue(realm_spell_book.own_cast_book(policy, board, item))

    def test_c_the_recorded_rogue_board_is_unchanged(self):
        policy, board, decided = self.drive()
        self.assertEqual(decided, STAFF_KEY)
        self.assertIs(realm_spells.realm_of(policy, board), realm_spells.SORCERY)
        self.assertIsNone(realm_spells.destruction_spell(policy, board))
        self.assertEqual(destruction_means.Means(policy, board).spell_uses, 0)

    def test_c_a_magic_eater_board_is_unchanged(self):
        """DECLARED CONSTRUCTED: the recorded board with ``class_id`` 16 (Magic-Eater)."""
        def magic_eater(raw):
            raw = copy.deepcopy(raw)
            raw["player"]["class_id"] = PLAYER_CLASS_MAGIC_EATER
            return raw

        policy, board, _ = self.drive(magic_eater)
        self.assertIsNone(realm_spells.realm_of(policy, board))
        means = destruction_means.Means(policy, board)
        self.assertEqual(means.spell_uses, 0)
        self.assertEqual(means.power_uses, means.absorbed_charges)
        self.assertIsNone(destruction_use._spell_key(policy, board))


if __name__ == "__main__":
    unittest.main()
