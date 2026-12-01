"""The realm cast's book answer against the game's rule and data (n1-a life-546, 2026-12-01).

The game answers a book question (choose_item, inventory/floor-item-getter.cpp:829-870) by
get_tag first (inventory/inventory-util.cpp:95-130: the first pack item the question's tester
admits whose inscription holds ``@`` + the command + the character), then by the pack label
(label_to_inventory, :219).  n1-a life-546 carried [仙人の書] {@mb!k}, [紋様仙術] {@mc!k},
[力の魔道書] {@md!k} at a/b/c after [入門書] burned, and ``m`` + the slot ``c`` cast [紋様仙術]'s
Teleport to town in place of Clairvoyance (「この魔法は地上でしか使えない！」, 16 times).

The independent table: each spell's book and letter come from lib/edit/SpellDefinitions.jsonc
(realm SORCERY: the book is the list's place in ``books``, the letter the spell's place in its
book, as get_spell lists them), and each pack's book answers are written out by hand from the
rule above.  Every spell the bot casts (me_powers' spell rows, the escape, identification,
level-escape, recall and treasure stand-ins) is composed by ``realm_spells.cast_key`` on each pack.

The executor half: the book question publishes only its first and last pack labels
(floor-item-getter.cpp:371-372), so a tag answer past them is still sent, and a spell the game
cancels without a turn (「この魔法は地上でしか使えない！」, spell-kind/spells-world.cpp:263-266) is a
refused cast.

DECLARED CONSTRUCTED: the packs; the game model of test_realm_spells_input_1126 with three books.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import dataclasses
import json
import unittest
from pathlib import Path

from policy_fixtures import item
from test_realm_spells_1126 import board, caster
from test_realm_spells_input_1126 import SpellGame, SpellInputTest
from hengbot import me_powers, realm_spell_book, realm_spells, realm_spells_input
from hengbot.model import TVAL_SORCERY_BOOK
from hengbot.monrace_knowledge import _strip_jsonc
from tests.support.recorded import EDIT

TVAL_LIFE_BOOK = 90         # ItemKindType::LIFE_BOOK, a realm the Rogue does not read
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"


def edit_table() -> dict[int, tuple[int, str]]:
    """spell_id -> (book, letter) of the Sorcery realm in lib/edit/SpellDefinitions.jsonc."""
    data = json.loads(_strip_jsonc((EDIT / "SpellDefinitions.jsonc").read_text(encoding="utf-8-sig")))
    realms = data["realms"] if isinstance(data, dict) else data
    sorcery = next(realm for realm in realms if realm["name"] == "SORCERY")
    return {spell["spell_id"]: (book_index, chr(ord("a") + place))
            for book_index, book in enumerate(sorcery["books"])
            for place, spell in enumerate(book["spells"])}


def cast_spells() -> frozenset[int]:
    """Every spell the bot composes a cast of."""
    rows = {row.sval for row in realm_spells._rows()}
    return frozenset(rows | set(realm_spells.ESCAPE_SPELLS.values())
                     | set(realm_spells.IDENTIFY_SPELLS.values())
                     | {realm_spells.TELEPORT_LEVEL, realm_spells.WORD_OF_RECALL,
                        realm_spells.DETECT_OBJECTS})


def book(slot, sval, inscription="", count=1, tval=TVAL_SORCERY_BOOK):
    return item(slot, tval, sval, name=f"book {sval}", count=count, inscription=inscription)


# pack -> {book sval: the ``m`` question's answer that selects it (None: no answer does)}.
PACKS = {
    "one book": ([book("a", 1, "@mb!k")], {1: "a"}),
    "two copies in one stack": ([book("a", 1, "@mb!k", count=2)], {1: "a"}),
    "two stacks of one book": ([book("a", 1), book("b", 1, "@mb!k")], {1: "a"}),
    "all four books": ([book("a", 0, "@ma!k"), book("b", 1, "@mb!k"), book("c", 2, "@mc!k"),
                        book("d", 3, "@md!k")], {0: "a", 1: "b", 2: "c", 3: "d"}),
    # n1-a life-546 16:00:10: [入門書] burned; ``c`` is [紋様仙術]'s tag, ``d`` [力の魔道書]'s.
    "a missing lower book": ([book("a", 1, "@mb!k"), book("b", 2, "@mc!k"), book("c", 3, "@md!k")],
                             {1: "a", 2: "c", 3: "d"}),
    "a missing lower book, no inscriptions": ([book("a", 2), book("b", 3)], {2: "a", 3: "b"}),
    # The tester refuses another realm's book, so its tag is passed over.
    "books of two realms": ([book("a", 0, "@mc!k", tval=TVAL_LIFE_BOOK), book("b", 1, "@mb!k"),
                             book("c", 2, "@mc!k")], {1: "b", 2: "c"}),
    # [紋様仙術]'s slot b is [仙人の書]'s tag and it has none: no answer selects it.
    "a book no answer reaches": ([book("a", 1, "@mb!k"), book("b", 2)], {1: "a", 2: None}),
}


class EditTableTest(unittest.TestCase):
    def test_the_bot_spell_table_is_the_game_data(self):
        table = edit_table()
        self.assertEqual(len(table), 32)
        for spell in realm_spells.SPELLS:
            with self.subTest(spell=spell.tag):
                self.assertEqual((spell.book, spell.letter), table[spell.spell_id])
        # The live key's book and letter: [紋様仙術]'s d is Teleport to town, the refused spell.
        self.assertEqual(table[19], (2, "d"))
        self.assertEqual(table[realm_spells.CLAIRVOYANCE], (3, "d"))


class BookAnswerTest(unittest.TestCase):
    def test_every_cast_on_every_pack(self):
        table = edit_table()
        spells = cast_spells()
        self.assertIn(realm_spells.CLAIRVOYANCE, spells)
        self.assertIn(realm_spells.MAGIC_MAPPING, spells)
        for name, (pack, answers) in PACKS.items():
            snapshot = board(inventory=pack)
            for spell_id in sorted(spells):
                spell_book, letter = table[spell_id]
                if spell_book not in answers:
                    self.assertIsNone(realm_spells.book_letter(snapshot, spell_book))
                    continue
                answer = answers[spell_book]
                with self.subTest(pack=name, spell=realm_spells.BY_ID[spell_id].tag):
                    self.assertEqual(realm_spells.book_letter(snapshot, spell_book), answer)
                    if answer is None:
                        with self.assertRaises(ValueError):
                            realm_spells.cast_key(snapshot, spell_id)
                        continue
                    self.assertEqual(realm_spells.cast_key(snapshot, spell_id), "m" + answer + letter)
                    self.assertEqual(realm_spells.book_answered(snapshot, "m", answer).sval,
                                     spell_book)

    def test_an_unreachable_book_is_not_a_means(self):
        snapshot = board(inventory=PACKS["a book no answer reaches"][0], mp=40, level=30)
        policy = caster()
        rows = [{"spell_id": spell.spell_id, "status": "available", "level": 1, "mana": 1,
                 "fail": 5} for spell in realm_spells.SPELLS if spell.book in (1, 2)]
        for book_index in (1, 2):
            realm_spells.observe_list(policy, {
                "type": "spell_list", "turn": 9000,
                "player": {"mp": 40, "level": 30, "status": {"stun_rank": 0}},
                "spell_list": {"realm_id": realm_spells.REALM_SORCERY,
                               "spells": [row for row in rows if row["spell_id"] // 8 == book_index]}})
        self.assertTrue(realm_spells.known_reliable(policy, snapshot, realm_spells.MAGIC_MAPPING, 80))
        self.assertFalse(realm_spells.known_reliable(policy, snapshot, realm_spells.TELEPORT_LEVEL, 50))

    def test_study_and_browse_read_their_own_command_tags(self):
        # ``G`` and ``b`` match no ``@m`` tag: the slot answers (the town study 'Gcd' of 15:59).
        snapshot = board(inventory=PACKS["a missing lower book"][0])
        self.assertEqual(realm_spells.book_letter(snapshot, 3, "G"), "c")
        self.assertEqual(realm_spells.book_letter(snapshot, 3, "b"), "c")
        snapshot = board(inventory=[book("a", 1, "@Gc"), book("c", 3)])
        self.assertEqual(realm_spells.book_letter(snapshot, 3, "G"), None)
        self.assertEqual(realm_spells.book_letter(snapshot, 1, "G"), "a")

    def test_no_realm_module_composes_a_book_answer_from_a_slot(self):
        # The one composer is realm_spells.book_letter: ``"m"/"G"/"b" + <...>.slot`` elsewhere in
        # the realm modules would bring the slot back.
        for name in ("realm_spells.py", "realm_spell_book.py", "area_mapping.py", "me_powers.py"):
            tree = ast.parse((SRC / name).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)
                        and isinstance(node.left, ast.Constant) and node.left.value in {"m", "G", "b"}
                        and isinstance(node.right, ast.Attribute) and node.right.attr == "slot"):
                    self.fail(f"{name}:{node.lineno} composes a book answer from a slot")


class TaggedBookGame(SpellGame):
    """Three books published as labels a..c; ``d`` is [力の魔道書]'s ``@md`` tag; the spell
    letters in ``surface_only`` are cancelled without a turn (tele_town below the surface)."""

    def __init__(self, *, answers=("a", "b", "c", "d"), surface_only=(), **kwargs):
        self.answers, self.surface_only = answers, surface_only
        super().__init__(**kwargs)

    def key(self, char):
        if self.mode == "book" and char != "\x1b":
            if char not in self.answers:
                raise AssertionError(f"book {char!r} not offered")
            self.mode = "spell"
            return
        if self.mode == "spell" and self.command == "m" and char in self.surface_only:
            self.message, self.mode, self.energy_use = "この魔法は地上でしか使えない！", "command", 0
            return
        super().key(char)

    def render(self):
        screen = super().render()
        if self.mode == "book":
            screen["input_context"] = dict(screen["input_context"], last_label="c")
        return screen


class TaggedBookInputTest(unittest.TestCase):
    port = SpellInputTest.port
    send = SpellInputTest.send

    def test_a_tag_answer_past_the_published_labels_is_sent(self):
        game = TaggedBookGame()
        receipt = self.send(game, "mdd", "realm-spell:stairs-needed-and-unknown:map-area")
        self.assertEqual(game.accepted, ["m", "d", "d"])
        self.assertIsNone(receipt.get("refusal"))
        self.assertEqual(game.state["turn"], 5001)

    def test_a_spell_cancelled_below_the_surface_is_a_refused_cast(self):
        game = TaggedBookGame(surface_only=("d",))
        receipt = self.send(game, "mcd", "realm-spell:stairs-needed-and-unknown:map-area")
        self.assertEqual(receipt.get("refusal"), realm_spells_input.CAST_REFUSED)
        self.assertEqual(game.state["turn"], 5000)


class NoTimeCastSpendsThePlaceTest(unittest.TestCase):
    def test_a_cast_completed_at_its_turn_spends_the_spell_for_every_trigger(self):
        snapshot = board(inventory=PACKS["a missing lower book"][0], turn=7000)
        policy = caster()
        me_powers.observe(policy, snapshot)
        memory = getattr(policy, me_powers.MEMORY)
        used = ("spell", realm_spells.CLAIRVOYANCE)
        reason = "realm-spell:stairs-needed-and-unknown:map-area"
        memory.pending = me_powers.Use(("spell", realm_spells.MAGIC_MAPPING), used,
                                      "stairs-needed-and-unknown", snapshot.player.position,
                                      snapshot.turn, reason, "mdd")
        after = dataclasses.replace(board(inventory=PACKS["a missing lower book"][0], turn=7000),
                                    completed_operation_owner=reason)
        me_powers.observe(policy, after)
        for trigger in ("stairs-needed-and-unknown", "new-floor", "outside-mapped-area"):
            self.assertGreaterEqual(memory.failed[(used, trigger, snapshot.player.position)],
                                    me_powers.FAILURES_PER_PLACE)
        self.assertEqual(memory.uses, [])


del SpellInputTest      # its tests run in their own module


if __name__ == "__main__":
    unittest.main()
