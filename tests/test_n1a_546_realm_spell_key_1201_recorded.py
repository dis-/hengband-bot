"""n1-a life-546: the map cast selects its book by the game's tag rule, and a no-time cast is not
repeated at its turn.

n1-a life-546 (Rogue Lv50, Sorcery, HP 1129) was stopped by the owner-halt ``loop-detected`` on
Angband 90F at 2026-12-01 16:00:11 (turn 10641128, build bot-84dd5fdf0).  [入門書] {@ma!k} had
burned on 45F at 14:09 (turn 10561131, 「…が壊れてしまった！」), so the pack held [仙人の書] {@mb!k},
[紋様仙術] {@mc!k} at a/b, and [力の魔道書] {@md!k} picked up on 90F at c (picktype.prf inscribes
each realm book ``@m`` + a..d by its number).  The town visit of 15:59 studied Clairvoyance
('Gcd': ``G`` reads no ``@m`` tag, so the slot c was right).  On the next floor the
stairs-needed map (me_powers ``stairs-needed-and-unknown``, Clairvoyance preferred) composed ``m`` +
the book's slot ``c`` + Clairvoyance's letter ``d``.  The game answers a book question with an
``@m`` tag before the slot label (inventory/inventory-util.cpp:95-130 get_tag), so ``c`` took
[紋様仙術] and ``d`` cast its fourth spell, Teleport to town: 「この魔法は地上でしか使えない！」
(spell-kind/spells-world.cpp:263-266), cancelled without a turn (cmd-spell.cpp:1121-1125), and the
same key went out 16 times, two of them failed casts.

Fixture ``n1a-546-realm-spell-key-1201`` (tests/extract_n1a_546_realm_spell_key_1201_fixture.py):
the town-arrival checkpoint of 15:59:26, the visit's 94 journal rows and the dive's 57 decisions
and the stop board, replayed through the public ``choose_key`` with the live CLI's rewrites
(replay_town_arrival.cli_driver), each row posting the recorded key.

DECLARED CONSTRUCTED: the dive rows (see the extract); from the first dive decision on, the
board's completed operation is the replay's previous decision (the operation the replay sent),
while the board itself is live's: after the replay's ``mdd`` the live board shows the refusal of
the live ``mcd``, so the replay reads it as its own cast's no-time completion.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import dataclasses
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import realm_spells
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-realm-spell-key-1201"
FIRST_DIVE_ROW, MAP_ROW, STOP_ROW = 94, 135, 151
MAP_REASON = "realm-spell:stairs-needed-and-unknown:map-area"
LIVE_KEY = "mcd"


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


class RealmSpellKey546Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = []
        with TemporaryDirectory() as scratch:
            driver = cli_driver(Path(scratch))
            policy, _journal, steps = load(FIXTURE, Path(scratch), driver=driver)
            previous = None
            for index, (recorded, supply) in enumerate(steps):
                board = supply()
                if index > FIRST_DIVE_ROW and previous is not None:
                    board = dataclasses.replace(
                        board, completed_operation_owner=previous,
                        completed_operation_receipt=dict(board.completed_operation_receipt or {},
                                                         owner=previous))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = driver(policy, board, policy.choose_key(board))
                cls.rows.append((index, recorded, board, key, policy.last_reason))
                post(policy, recorded["key"])
                previous = policy.last_reason if key else None

    def test_the_visit_and_the_dive_replay_as_recorded_to_the_map_cast(self):
        self.assertEqual(len(self.rows), STOP_ROW + 1)
        for index, recorded, _board, key, reason in self.rows[:MAP_ROW]:
            with self.subTest(row=index):
                self.assertEqual((key, reason), (recorded["key"], recorded["reason"]))
        self.assertEqual(self.rows[0][1]["key"], "Gcd")       # Clairvoyance studied in town
        self.assertEqual((self.rows[MAP_ROW][1]["key"], self.rows[MAP_ROW][1]["reason"]),
                         (LIVE_KEY, MAP_REASON))
        self.assertEqual(self.rows[STOP_ROW][1]["reason"], "loop-detected")

    def test_the_map_cast_selects_the_book_of_clairvoyance(self):
        _index, _recorded, board, key, reason = self.rows[MAP_ROW]
        books = sorted((item.slot, item.sval, item.inscription) for item in board.inventory
                       if item.tval == realm_spells.BOOK_TVAL)
        self.assertEqual(books, [("a", 1, "@mb!k"), ("b", 2, "@mc!k"), ("c", 3, "@md!k")])
        # The game's answers: the live slot ``c`` is [紋様仙術]'s tag, ``d`` [力の魔道書]'s.
        self.assertEqual(realm_spells.book_answered(board, "m", "c").sval, 2)
        self.assertEqual(realm_spells.book_answered(board, "m", "d").sval, 3)
        self.assertEqual(realm_spells.BY_ID[2 * 8 + 3].tag, "Teleport_to_town")
        self.assertEqual((key, reason), ("mdd", MAP_REASON))
        self.assertEqual(realm_spells.cast_key(board, realm_spells.CLAIRVOYANCE), "mdd")

    def test_no_cast_is_sent_again_at_the_turn_it_took_no_time(self):
        for (index, _recorded, board, key, reason), (_next, _r, after, again, _reason) in zip(
                self.rows[FIRST_DIVE_ROW:], self.rows[FIRST_DIVE_ROW + 1:]):
            if not (reason.startswith("realm-spell:") and key.startswith("m")):
                continue
            if (after.turn, after.player.position) == (board.turn, board.player.position):
                with self.subTest(row=index, key=key):
                    self.assertNotEqual(again, key)

    def test_the_stop_board_does_not_cast_the_refused_spells(self):
        _index, _recorded, board, key, reason = self.rows[STOP_ROW]
        self.assertEqual((board.turn, board.player.position.y, board.player.position.x),
                         (10641128, 32, 180))
        self.assertTrue(key, reason)
        self.assertNotIn(key, {LIVE_KEY, "mdd", "maa"}, reason)
        self.assertFalse(reason.startswith(("town:blocked", "loop", "livelock")), reason)


if __name__ == "__main__":
    unittest.main()
