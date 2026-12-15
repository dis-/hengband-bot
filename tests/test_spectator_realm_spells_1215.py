"""The caster's learned spells and their success on the spectator page (owner 2026-12-15).

Owner 2026-12-15 (verbatim): 「n1-a 覚えている魔法と現在の成功率の一覧を観戦画面に追加」.

RECORDED: tests/fixtures/n1a_547_chaos_spell_list_1215.json is the first ``spell_list`` record of
n1-a life-547's state.jsonl (Amberite Chaos Warrior CL34, turn 4950981, the second Chaos book's
list as the game drew it: Teleport Other fail 9, Word of Destruction fail 45, Call the Void
unknown).  Trimmed to the record's type, turn, protocol and the player's level, mana, class, race
and status; the spell rows are as recorded.

DECLARED CONSTRUCTED: the spectator boards are tests/test_spectator's first recorded board with
``class_id`` set (7 Chaos Warrior, 0 Warrior); the policy of the writer tests is a namespace that
holds only ``_realm_spell_lists`` and ``_decision_sequence`` (the writer reads nothing else); the
periodic-read board is tests/test_n1a_chaos_warrior_1214's Chaos Warrior board (its own declared
construction) with its lists at the board's level, and the safe-filler predicates of the policy
answer as on a safe filler (the browse's own gates are what is tested).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import realm_spell_book, realm_spells
from hengbot.cli import _request_due_realm_spells_refresh
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.spectator import SpectatorWriter
from tests.support.recorded import EDIT, _policy
from tests.test_n1a_chaos_warrior_1214 import _xz, chaos_board, chaos_lists
from tests.test_spectator_me_powers import raw_board

RECORD = json.loads((Path(__file__).with_name("fixtures")
                     / "n1a_547_chaos_spell_list_1215.json").read_text(encoding="utf-8"))

# The learned rows of the recorded book (index 1): spell 15 (ログルス発動) is unknown, not listed.
LEARNED = [
    (8, "ワンダー", 17, 16, 95), (9, "カオス・ボルト", 19, 19, 95),
    (10, "ソニック・ブーム", 21, 21, 95), (11, "破滅の矢", 23, 24, 95),
    (12, "ファイア・ボール", 25, 26, 95), (13, "テレポート・アウェイ", 25, 18, 91),
    (14, "破壊の言葉", 30, 32, 55),
]


class Clock:
    def __init__(self, now=1000.0):
        self.now = now

    def __call__(self):
        return self.now


def caster_policy(sequence=1):
    policy = SimpleNamespace(_decision_sequence=sequence)
    realm_spells.observe_list(policy, json.loads(json.dumps(RECORD)))
    return policy


def frame(writer, raw, policy):
    writer.observe(parse_snapshot(raw, {}), "5", "pin", 1, None,
                   state_line=json.dumps(raw), policy=policy)
    writer.last_write = None
    return json.loads(writer.path.read_text(encoding="utf-8"))


class SpellListRecordTest(unittest.TestCase):
    def test_observe_list_keeps_the_drawn_names_and_the_decision(self):
        policy = caster_policy(sequence=42)
        listing = realm_spells.listing(policy, 1)
        self.assertEqual(listing["sequence"], 42)
        self.assertEqual(listing["turn"], 4950981)
        self.assertEqual(listing["rows"][14]["name"], "破壊の言葉")
        self.assertEqual(listing["rows"][15]["status"], "unknown")
        # The policy's own readings are unchanged by the kept name.
        self.assertTrue(realm_spells.learned(policy, 14))
        self.assertFalse(realm_spells.learned(policy, 15))


class SpectatorRealmSpellsTest(unittest.TestCase):
    def test_chaos_warrior_frame_lists_learned_spells_with_success(self):
        with TemporaryDirectory() as tmp:
            writer = SpectatorWriter(Path(tmp) / "spectate.json", clock=Clock(1000.0))
            spells = frame(writer, raw_board(7), caster_policy())["realm_spells"]
            self.assertEqual((spells["class_id"], spells["realm_id"]), (7, 4))
            [book] = spells["books"]
            self.assertEqual((book["book"], book["turn"], book["observed_at"]),
                             (1, 4950981, 1000.0))
            self.assertEqual([(row["spell_id"], row["name"], row["level"], row["mana"],
                               row["success"]) for row in book["rows"]], LEARNED)
            self.assertTrue(all(row["book"] == 1 for row in book["rows"]))

    def test_class_without_spells_has_no_field(self):
        with TemporaryDirectory() as tmp:
            writer = SpectatorWriter(Path(tmp) / "spectate.json")
            self.assertNotIn("realm_spells", frame(writer, raw_board(0), None))
            self.assertNotIn("realm_spells",
                             frame(writer, raw_board(0), SimpleNamespace(_decision_sequence=3)))

    def test_reread_on_the_same_turn_renews_the_age_and_resume_keeps_it(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "spectate.json"
            clock = Clock(1000.0)
            writer = SpectatorWriter(path, clock=clock)
            # The board after the recorded list (a list is never later than the board).
            raw = raw_board(7, turn=RECORD["turn"] + 10)
            policy = caster_policy(sequence=1)
            frame(writer, raw, policy)
            clock.now = 1700.0
            # The same reading seen again is not a new one: its age keeps growing.
            self.assertEqual(frame(writer, raw, policy)["realm_spells"]["books"][0]["observed_at"],
                             1000.0)
            self.assertEqual(writer.realm_spell_stale_books(600), (1,))
            # The browse on another decision at the same game turn is a new reading.
            policy._decision_sequence = 9
            realm_spells.observe_list(policy, json.loads(json.dumps(RECORD)))
            self.assertEqual(frame(writer, raw, policy)["realm_spells"]["books"][0]["observed_at"],
                             1700.0)
            self.assertEqual(writer.realm_spell_stale_books(600), ())
            # A restarted bot (no lists yet) shows the previous process's list and its age.
            restarted = SpectatorWriter(path, clock=clock)
            clock.now = 2400.0
            self.assertEqual(restarted.realm_spell_stale_books(600), (1,))
            spells = frame(restarted, raw, SimpleNamespace(_decision_sequence=1))["realm_spells"]
            self.assertEqual(spells["books"][0]["observed_at"], 1700.0)
            self.assertEqual(len(spells["books"][0]["rows"]), len(LEARNED))
            # A new life (the game turn going back) forgets it.
            self.assertNotIn("realm_spells", frame(restarted, dict(raw, turn=1),
                                                   SimpleNamespace(_decision_sequence=1)))


class RefreshLatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.raw = chaos_board(_xz("boards.json.xz")["emergency"][0])

    def board(self, **status):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        raw = json.loads(json.dumps(self.raw))
        raw["player"].setdefault("status", {}).update(status)
        snapshot = parse_snapshot(raw, self.monrace)
        with contextlib.redirect_stdout(io.StringIO()):
            policy.prime(snapshot)
        chaos_lists(policy, snapshot)
        # The safe filler's predicates as on a calm board (see the module text).
        policy._periodic_threat_present = lambda _snapshot: False
        policy._periodic_filler_is_safe = lambda _snapshot: True
        policy._took_damage = False
        policy.last_reason = "explore"
        return policy, snapshot

    def test_latched_book_is_browsed_on_a_safe_filler_once(self):
        policy, snapshot = self.board()
        self.assertEqual(realm_spell_book.periodic_key(policy, snapshot, "5"), "5")
        realm_spell_book.request_spell_list_refresh(policy, (1,))
        key = realm_spell_book.periodic_key(policy, snapshot, "5")
        self.assertTrue(key.startswith("b") and key != "5", key)
        self.assertEqual(policy.last_reason, realm_spell_book.BROWSE_REASON)
        self.assertEqual(getattr(policy, realm_spell_book.REFRESH_PENDING), ())

    def test_latched_book_waits_while_confused_or_on_a_bookkeeping_key(self):
        for change, key in (({"confused": True}, "5"), ({}, "\x13")):
            with self.subTest(change=change, key=key):
                policy, snapshot = self.board(**change)
                realm_spell_book.request_spell_list_refresh(policy, (1,))
                self.assertEqual(realm_spell_book.periodic_key(policy, snapshot, key), key)
                self.assertEqual(getattr(policy, realm_spell_book.REFRESH_PENDING), (1,))

    def test_cli_latches_only_the_spectators_stale_books(self):
        policy = SimpleNamespace()
        spectator = SimpleNamespace(realm_spell_stale_books=lambda interval: (1,))
        self.assertEqual(_request_due_realm_spells_refresh(policy, None, 10.0, 0.0, 600), 0.0)
        self.assertEqual(_request_due_realm_spells_refresh(policy, spectator, 10.0, 0.0, 600),
                         610.0)
        self.assertEqual(getattr(policy, realm_spell_book.REFRESH_PENDING), (1,))
        fresh = SimpleNamespace(realm_spell_stale_books=lambda interval: ())
        other = SimpleNamespace()
        self.assertEqual(_request_due_realm_spells_refresh(other, fresh, 10.0, 0.0, 600), 0.0)
        self.assertFalse(hasattr(other, realm_spell_book.REFRESH_PENDING))


if __name__ == "__main__":
    unittest.main()
