"""The calibration reads the dump the game wrote, not the empty file the soak made (2026-12-23).

Recorded (n1-b life-467, the first Warrior-Mage, Amberite, Arcane + Chaos, 2026-12-23 14:22-17:57):
the soak ran the bot with ``--character-dump-file .../life-467/user/bot_mindflayer.txt`` (the
class-override dump_name), while the template character is named bot_rogue2, so the game's
``C f`` wrote ``bot_rogue2.txt``.  linux_soak's new_life had created ``bot_mindflayer.txt`` EMPTY at
14:22:26, and ``written_character_dump`` returned the configured file whenever it existed: the
calibration read the empty sheet and answered ``visible-base-missing`` on every decision of the
life (29,674 decisions), so the loadout search never ran.  The life bought no armour, no
launcher and no weapon (126,422 gold all on supplies) and never wore its Ring of Warning; quest 1
was refused on its dps floor.  (The town:blocked:repetition stops of 17:56-17:57 are another
defect: tests/test_n1b_470_walk_in_recall_line_1223_recorded.py.)  Lives 468 (Lv1, killed on 1F at
17:57:59) and 469 (Lv11, killed on 12F at 18:29:38) went down
with the same empty file and only a Short Sword.

The fix (policy_calibration.written_character_dump): a configured file not written since the
dump was posted falls through to the beside-sheet search, which finds the sheet the game wrote.

Fixtures (tests/fixtures/n1b-467-warrior-mage-1223, xz; source: server
~/hengbot-soak/n1-b/life-467):

* departure-dump: jsonlog/town-arrival 20261223-175116.550904159-turn2307161 (policy.pkl sha256
  98860ff605c82b14a1788de6fe06cacf0fdb13b176fa1d5d957b20537304ea1b, journal.jsonl.gz sha256
  7a86ae1fc2485eb8654af9ca2e098241b76f6a4b72e437074416fb6f2ba5a7cc, sidecars unchanged) and the
  sheet user/bot_rogue2.txt the game wrote at 17:51:24 on row 21's town:character-dump (sha256
  4f984de17f96156e4ae6b1f87341e86f9cac15b250e14b0bf382faa40997aa14).  Recorded row 22: 'ric'
  town:recall-to-alt-dungeon with no calibration.
* stop-dump: jsonlog/town-arrival 20261223-175723.509356954-turn2334839 (policy.pkl sha256
  b082200aa46b8b82e12db48bc706e20d1db697993c4cf88572da9f7288adb2d2, journal.jsonl.gz sha256
  47fcdec3c1a91f8af1dfa295e26dfb3cd6134a567e7a3cf42860260772df69f0), the last visit before the
  third repetition stop, and user/bot_rogue2.txt of 17:57:25 written by row 7's
  periodic:character-dump (sha256 a887f8d8c1d61ac20b7c8d4e114db9629201a65860c84ca597cbd1d6ebc27922).
  Recorded row 9: shop:travel back to the Home with no calibration.

Pin: replaying each visit up to the recorded dump key, then putting the recorded sheet beside
the configured file as the game did, the next decisions have a calibration, and the policy goes
to the equipment transaction instead of the recorded recall / shop walk.  Without the fix the
calibration stays visible-base-missing and the recorded key comes back.

DECLARED: the configured file's mtime is set to before the visit (the soak made it at 14:22:26;
restoring the sidecar writes it now) and the sheet is written after the dump key (the game's
answer to the key is not in the journal).  Not verified here: which pieces the transaction then
buys, wears or sells (the store pages after a different key are not recorded).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import tarfile
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import staged_prompt_chain_matches
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import decisions, restore

FIXTURES = Path(__file__).with_name("fixtures") / "n1b-467-warrior-mage-1223"
GAME_SHEET = "bot_rogue2.txt"
DUMP_REASONS = frozenset({"town:character-dump", "periodic:character-dump"})


def replay(fixture: str, rows: int):
    """Replay ``rows`` journal rows of a fixture visit; return (policy, recorded rows, keys)."""
    holder = TemporaryDirectory()
    root = Path(holder.name)
    visit = root / "town-arrival"
    visit.mkdir()
    source = FIXTURES / fixture
    (visit / POLICY_FILE).write_bytes(lzma.decompress((source / "policy.pkl.xz").read_bytes()))
    (visit / JOURNAL_FILE).write_bytes(gzip.compress(
        lzma.decompress((source / "journal.jsonl.xz").read_bytes())))
    with tarfile.open(source / "sidecars.tar.xz") as archive:
        archive.extractall(visit, filter="data")
    runtime = root / "runtime"
    runtime.mkdir()
    policy = restore(visit, runtime)
    configured = Path(policy._character_dump_path)
    # DECLARED: the soak made this empty file at 14:22:26; the sidecar restore writes it now
    stale = time.time_ns() - 3 * 3600 * 10**9
    os.utime(configured, ns=(stale, stale))
    sheet = lzma.decompress((source / f"{GAME_SHEET}.xz").read_bytes())
    seen = []
    for record, supply in list(decisions(policy, visit, runtime))[:rows]:
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        seen.append((record, key, policy.last_reason, policy._character_calibration is not None))
        if record["reason"] in DUMP_REASONS and key == record["key"]:
            # DECLARED: the game's answer to the dump key (the recorded sheet) is written as the game wrote it
            (configured.parent / GAME_SHEET).write_bytes(sheet)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
    return holder, policy, seen


class N1b467DepartureDumpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder, cls.policy, cls.seen = replay("departure-dump", 23)

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_recorded_rows_before_the_dump_are_unchanged(self):
        for record, key, reason, _calibrated in self.seen[:22]:
            self.assertEqual((key, reason), (record["key"], record["reason"]), record["row"])
        self.assertEqual(self.seen[21][0]["reason"], "town:character-dump")
        self.assertEqual(self.seen[22][0]["key"], "ric")

    def test_the_written_sheet_calibrates_the_character(self):
        self.assertTrue(self.seen[22][3])
        self.assertIsNone(self.policy._calibration_unavailable_reason)

    def test_the_departure_waits_for_the_equipment_transaction(self):
        _record, key, reason, _calibrated = self.seen[22]
        self.assertNotEqual(key, "ric")
        self.assertTrue(reason.startswith("equipment-transaction:"), reason)


class N1b467StopDumpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder, cls.policy, cls.seen = replay("stop-dump", 10)

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def test_recorded_rows_up_to_the_dump_are_unchanged(self):
        for record, key, reason, _calibrated in self.seen[:9]:
            self.assertEqual((key, reason), (record["key"], record["reason"]), record["row"])
        self.assertEqual(self.seen[7][0]["reason"], "periodic:character-dump")

    def test_the_sheet_calibrates_on_the_next_board(self):
        self.assertTrue(self.seen[8][3])
        _record, key, reason, _calibrated = self.seen[9]
        self.assertEqual(self.seen[9][0]["reason"], "shop:travel")
        self.assertTrue(reason.startswith("equipment-transaction:"), reason)


if __name__ == "__main__":
    unittest.main()
