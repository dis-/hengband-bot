"""n1-b's next class: a Warrior-Mage of realm1 Arcane and realm2 Chaos (owner 2026-12-22).

Owner 2026-12-22 (verbatim): 「n1-bはゴーレムやクラッコンではあまり差がないことが分かった。次から別の
職業をトライする枠にして」.  The supervisor chose an Amberite Warrior-Mage (class 6) whose Chaos
realm2 gives the Chaos Warrior's escape, Teleport Other and Word of Destruction.

Game facts checked here against C:/hengband/lib/edit and src:

- SpellDefinitions.jsonc ARCANE: every base row of realm_spells.ARCANE_SPELLS.
- ClassMagicDefinitions.jsonc WARRIOR_MAGE: ARCANE with no aptitude (0), CHAOS aptitude -1 and no
  aptitude_as_second (so the realm2 table is the realm1 table, magic-reader.cpp:451-488).
- cmd-spell.cpp:719/1003: a realm2 spell is the game's index spell_id + 32; the menu letter is the
  spell's place in its book (spell_id % 8); spell-info.cpp spell_chance adds no realm2 term for this
  class (the +5 at :189 is the Mage's and the Priest's).

HAND-DERIVED from magic-aptitude.cpp derive_magic_by_aptitude (steps L30 / M15 / D3, aptitude -1):
Word of Destruction (L30 M20 D80) -> (34, 23, 83); Teleport Self (L15 M9 D35) -> (18, 10, 38);
Teleport Other (L25 M18 D60) -> (29, 21, 63).  spell_chance at level 40, INT index 15
(adj_mag_stat 3, adj_mag_fail 6): the Warrior-Mage's Word 83 - 18 - 6 = 59, the Chaos Warrior's
80 - 30 - 6 = 44.

The board (tests/fixtures/n1a-destruction-thrift-1213, n1-a life-546 at turn 20408421, the board the
Chaos Warrior's tests use).  DECLARED CONSTRUCTED on it: player ``class_id`` 6, ``mp``/``max_mp``
(MANA), the carried Sorcery books replaced by Arcane book 0 and Chaos books 0 and 1 (the same slots,
inscriptions as each test says); on the policy ``_own_book_tvals`` {Arcane, Chaos} and the books'
``spell_list`` records (each fail formula_fail, the spells up to the board's level learned).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import dataclasses
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import caster_mana, realm_spell_book, realm_spells
from hengbot.class_roles import (
    PLAYER_CLASS_WARRIOR_MAGE, casts_realm_spells, class_row, fights_finale_with_devices,
    fights_finale_with_spells, keeps_device_staves, plays_as_warrior, plays_by_magic_commands,
    realm_books_unusable, refused_by_anti_magic,
)
from hengbot.equipment_class_profile import EQUIPMENT_CLASS_PROFILES, class_extra_blows
from hengbot.model import (
    SV_SCROLL_PHASE_DOOR, SV_SCROLL_TELEPORT, TVAL_ARCANE_BOOK, TVAL_CHAOS_BOOK, TVAL_SORCERY_BOOK,
    parse_snapshot,
)
from hengbot.monrace_knowledge import _strip_jsonc, load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1a-destruction-thrift-1213"
EMERGENCY = 20408421
WM = PLAYER_CLASS_WARRIOR_MAGE
MANA = 200
OFFSET = realm_spells.SECOND_REALM_OFFSET
WORD2 = realm_spells.CHAOS_WORD_OF_DESTRUCTION + OFFSET
TELEPORT2 = realm_spells.CHAOS_TELEPORT_SELF + OFFSET


def _edit(name):
    return json.loads(_strip_jsonc((EDIT / name).read_text(encoding="utf-8-sig")))


def wm_board(raw, inscriptions=("", "", "")):
    """DECLARED CONSTRUCTED: the recorded board as a Warrior-Mage's (the module text)."""
    raw = copy.deepcopy(raw)
    raw["player"].update(class_id=WM, mp=MANA, max_mp=MANA)
    books = [entry for entry in raw["inventory"] if entry.get("tval") == TVAL_SORCERY_BOOK]
    if len(books) < 3:
        raise AssertionError("the recorded pack holds fewer than three Sorcery books")
    for entry, (tval, sval), inscription in zip(
            books, ((TVAL_ARCANE_BOOK, 0), (TVAL_CHAOS_BOOK, 0), (TVAL_CHAOS_BOOK, 1)), inscriptions):
        entry.update(tval=tval, sval=sval, name=f"[{tval} {sval}]", inscription=inscription,
                     count=1)
    raw["inventory"] = [entry for entry in raw["inventory"]
                        if entry.get("tval") != TVAL_SORCERY_BOOK]
    return raw


def wm_lists(policy, snapshot, *, unknown=()):
    """DECLARED CONSTRUCTED: the lists as the game draws them (realm-local spell ids, the board's
    class in the record's player)."""
    player = snapshot.player
    policy._own_book_tvals = frozenset({TVAL_ARCANE_BOOK, TVAL_CHAOS_BOOK})
    for realm, books in ((realm_spells.ARCANE, (0,)), (realm_spells.CHAOS_SECOND, (0, 1))):
        for book in books:
            rows = []
            for spell in realm.spells:
                if spell.book != book:
                    continue
                level, mana, _ = realm_spells.derived(spell)
                known = level <= player.level and spell.spell_id not in unknown
                rows.append({"spell_id": spell.spell_id % 32, "level": level,
                             "mana": realm_spells.need_mana(mana),
                             "fail": realm_spells.formula_fail(spell, player),
                             "status": "available" if known else "unknown"})
            realm_spells.observe_list(policy, {
                "type": "spell_list", "turn": snapshot.turn,
                "player": {"class_id": WM, "mp": player.mp, "level": player.level,
                           "status": {"stun_rank": 0}},
                "spell_list": {"realm_id": realm.realm_id, "spells": rows}})


class GameDataTest(unittest.TestCase):
    def test_the_arcane_table_is_the_game_data(self):
        realms = _edit("SpellDefinitions.jsonc")
        realms = realms["realms"] if isinstance(realms, dict) else realms
        arcane = next(realm for realm in realms if realm["name"] == "ARCANE")
        edit = {spell["spell_id"]: (book_index, place, spell["spell_tag"], spell["learn_level"],
                                    spell["mana_cost"], spell["difficulty"])
                for book_index, book in enumerate(arcane["books"])
                for place, spell in enumerate(book["spells"])}
        ours = {spell.spell_id: (spell.book, ord(spell.letter) - ord("a"), spell.tag,
                                 spell.base_level, spell.base_mana, spell.base_difficulty)
                for spell in realm_spells.ARCANE_SPELLS}
        self.assertEqual(ours, edit)
        self.assertEqual(edit[realm_spells.ARCANE_BLINK][2], "Blink")
        self.assertEqual(edit[realm_spells.ARCANE_TELEPORT][2], "Teleport")

    def test_the_warrior_mage_aptitudes(self):
        classes = _edit("ClassMagicDefinitions.jsonc")
        classes = classes["classes"] if isinstance(classes, dict) else classes
        row = next(entry for entry in classes if entry.get("name") == "WARRIOR_MAGE")
        realms = {realm["name"]: realm for realm in row["realms"]}
        self.assertEqual(realms["ARCANE"].get("aptitude", 0), 0)
        self.assertEqual(realms["CHAOS"].get("aptitude"), -1)
        self.assertNotIn("aptitude_as_second", realms["CHAOS"])
        self.assertNotIn("overrides", realms["CHAOS"])
        self.assertEqual((row["magic_status"], row["armour_weight_limit"],
                          row["has_glove_mp_penalty"]), ("INT", 430, True))
        self.assertEqual(realm_spells.class_aptitude(realm_spells.REALM_CHAOS, second=True), -1)
        self.assertEqual(realm_spells.class_aptitude(realm_spells.REALM_CHAOS), 0)  # the CW's
        self.assertEqual(realm_spells.class_aptitude(realm_spells.REALM_ARCANE), 0)
        self.assertEqual(caster_mana.caster_mana(WM).armour_weight_limit, 430)

    def test_realm2_derived_numbers(self):
        def numbers(spell_id):
            return realm_spells.derived(realm_spells.realm_spell(realm_spells.REALM_CHAOS, spell_id))
        self.assertEqual(numbers(WORD2), (34, 23, 83))
        self.assertEqual(numbers(TELEPORT2), (18, 10, 38))
        self.assertEqual(numbers(realm_spells.CHAOS_TELEPORT_OTHER + OFFSET), (29, 21, 63))
        self.assertEqual(numbers(realm_spells.CHAOS_WORD_OF_DESTRUCTION), (30, 20, 80))  # the CW's

    def test_realm2_index_letter_and_book(self):
        spell = realm_spells.realm_spell(realm_spells.REALM_CHAOS, WORD2)
        self.assertEqual((spell.spell_id, spell.book, spell.letter, spell.list_key), (46, 1, "g", 5))

    def test_realm2_fail_formula(self):
        word2 = realm_spells.realm_spell(realm_spells.REALM_CHAOS, WORD2)
        word1 = realm_spells.realm_spell(realm_spells.REALM_CHAOS,
                                         realm_spells.CHAOS_WORD_OF_DESTRUCTION)
        self.assertEqual(realm_spells.spell_chance(word2, 40, 15), 59)
        self.assertEqual(realm_spells.spell_chance(word1, 40, 15), 44)

    def test_class_predicates(self):
        self.assertTrue(plays_as_warrior(WM))
        self.assertTrue(casts_realm_spells(WM))
        self.assertTrue(refused_by_anti_magic(WM))
        self.assertTrue(keeps_device_staves(WM))
        self.assertFalse(realm_books_unusable(WM))
        self.assertFalse(plays_by_magic_commands(WM))
        self.assertFalse(fights_finale_with_devices(WM))
        self.assertFalse(fights_finale_with_spells(WM))
        self.assertEqual(class_row({"0": "warrior"}, WM), "warrior")
        profile = EQUIPMENT_CLASS_PROFILES[WM]
        self.assertEqual((profile.max_blows, profile.minimum_weapon_weight,
                          profile.strength_multiplier), (5, 70, 3))
        self.assertEqual(class_extra_blows(WM, level=50, weapon_weight=40, dex_idx=37), 0)


class WarriorMageBoardTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        rows = json.loads(lzma.decompress((DIRECTORY / "boards.json.xz").read_bytes())
                          .decode("utf-8"))["emergency"]
        cls.raw = next(row for row in rows if row.get("turn") == EMERGENCY)

    def board(self, inscriptions=("", "", ""), unknown=()):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        snapshot = parse_snapshot(wm_board(self.raw, inscriptions), self.monrace)
        wm_lists(policy, snapshot, unknown=unknown)
        return policy, snapshot

    def test_lists_are_kept_at_the_realm2_index(self):
        policy, _snapshot = self.board()
        lists = getattr(policy, realm_spells.POLICY_LISTS)
        self.assertEqual(sorted(lists), [0, 4, 5])
        self.assertIn(WORD2, lists[5]["rows"])
        self.assertTrue(realm_spells.learned(policy, WORD2))

    def test_realms_and_escape_means(self):
        policy, snapshot = self.board()
        self.assertEqual([(realm.realm_id, realm.second)
                          for realm in realm_spells.realms_of(policy, snapshot)],
                         [(realm_spells.REALM_CHAOS, True), (realm_spells.REALM_ARCANE, False)])
        teleport = realm_spells.escape_means(policy, snapshot, SV_SCROLL_TELEPORT)
        self.assertEqual((teleport.realm_id, teleport.spell_id), (realm_spells.REALM_CHAOS, TELEPORT2))
        phase = realm_spells.escape_means(policy, snapshot, SV_SCROLL_PHASE_DOOR)
        self.assertEqual((phase.realm_id, phase.spell_id),
                         (realm_spells.REALM_ARCANE, realm_spells.ARCANE_BLINK))
        self.assertFalse(realm_spells.is_sorcery(policy, snapshot))

    def test_word_of_destruction_is_the_destruction_means(self):
        policy, snapshot = self.board()
        word = realm_spells.destruction_spell(policy, snapshot)
        self.assertEqual(word.spell_id, WORD2)
        letter = realm_spells.book_letter(snapshot, 1, "m", TVAL_CHAOS_BOOK)
        self.assertEqual(realm_spells.destruction_cast_key(policy, snapshot), "m" + letter + "g")
        self.assertGreater(realm_spells.destruction_spell_uses(policy, snapshot), 0)
        self.assertIsNone(realm_spells.destruction_spell(*self.board(unknown=(WORD2,))))

    def test_the_book_question_admits_both_realms(self):
        # The Arcane book's @mb takes the answer b from the Chaos book 0 in slot b; its own @mk
        # answers it (check_book_realm admits both realms' books to get_tag).
        policy, snapshot = self.board(("@mb", "@mk", ""))
        chaos0 = realm_spells.book_item(snapshot, 0, TVAL_CHAOS_BOOK)
        self.assertEqual(chaos0.slot, "b")
        self.assertEqual(realm_spells.book_letter(snapshot, 0, "m", TVAL_CHAOS_BOOK), "k")
        self.assertEqual(realm_spells.cast_key(snapshot, TELEPORT2, realm_id=realm_spells.REALM_CHAOS),
                         "mkh")

    def test_study_takes_the_priority_spells_of_both_realms(self):
        policy, snapshot = self.board(unknown=(TELEPORT2, realm_spells.ARCANE_BLINK))
        snapshot = dataclasses.replace(
            snapshot, player=dataclasses.replace(snapshot.player, can_study=True))
        self.assertEqual(realm_spell_book.study_choice(policy, snapshot), (0, TELEPORT2))
        letter = realm_spells.book_letter(snapshot, 0, "G", TVAL_CHAOS_BOOK)
        self.assertEqual(realm_spell_book.study_key(policy, snapshot), "G" + letter + "h")
        policy, snapshot = self.board(unknown=(realm_spells.ARCANE_BLINK,))
        snapshot = dataclasses.replace(
            snapshot, player=dataclasses.replace(snapshot.player, can_study=True))
        self.assertEqual(realm_spell_book.study_choice(policy, snapshot),
                         (0, realm_spells.ARCANE_BLINK))

    def test_both_realms_books_are_kept_and_bought(self):
        policy, snapshot = self.board()
        for item in snapshot.inventory:
            if item.tval in (TVAL_ARCANE_BOOK, TVAL_CHAOS_BOOK):
                self.assertEqual(realm_spell_book.retained_count(policy, snapshot, item), 1)
        wares = realm_spell_book.wanted_wares(policy, snapshot)
        self.assertIn((TVAL_ARCANE_BOOK, 2), wares)          # Teleport's book, not carried
        self.assertNotIn((TVAL_CHAOS_BOOK, 1), wares)        # carried
        self.assertNotIn((TVAL_CHAOS_BOOK, 3), wares)        # Mana Storm: no finale plan yet
        self.assertEqual(realm_spell_book.errand_store(policy, snapshot), 8)


if __name__ == "__main__":
    unittest.main()
