"""A recall depth pinned on a guardian floor is set one floor above it (n1-a life-550, 2026-12-20).

n1-a life-550 (Amberite Chaos Warrior Lv48) arrived in town at 10:05:06 (turn 12642701) and the
town end's dive picked the conquered Orc cave 23F: Angband's 90F landing lacked shard resistance,
and the Dark cave (saved 72F), the Castle (65F) and the Mountain (50F) were each saved on their
guardian floor, refused as a landing (policy ``_recall_landing_guardian_blocked``).

Supervisor 2026-12-20 (n1a-550-unlock-1220): the Scroll of Reset Recall (spells-world.cpp
reset_recall: any entered dungeon, any level from its minimum to the saved one) sets such a
dungeon one floor above its guardian floor (reset_recall ``pinned_guardian``: the deepest whose
floor above is a landing the alternates admit), through the one owner of the read (reset_recall
``key``, its ``wanted`` read by the Black Market purchase and the carry); and the town end's dive
takes a conquered last floor only when nothing else is legal (town_end_dive ``dead_end_landing``).

Recorded (tests/extract_n1a_550_guardian_unlock_1220_fixture.py): the arrival board and the spell
lists the live policy held (``_realm_spell_lists``: the *Destruction* spell at 97%).
"""
import tests  # noqa: F401 -- isolate runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import guardian_landing, realm_spells, reset_recall, town_end_dive
from hengbot.model import TVAL_SCROLL, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-guardian-unlock-1220" / "arrival.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
ANGBAND, ORC_CAVE, CASTLE, MOUNTAIN, DARK_CAVE = 1, 3, 12, 14, 19


def board(raw=None):
    return parse_snapshot(copy.deepcopy(raw or CASE["board"]), MONRACE)


def with_scroll(raw):
    """DECLARED CONSTRUCTED (recorded-mutated): the pack's last scroll stack made one Scroll of
    Reset Recall (the live pack, 23 of 23, had none: the scroll is a Black Market or floor find,
    BaseitemDefinitions id 630)."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the last scroll stack made a Scroll of Reset Recall
    raw = copy.deepcopy(raw)
    index = max(i for i, item in enumerate(raw["inventory"]) if item.get("tval") == TVAL_SCROLL)
    raw["inventory"][index] = dict(raw["inventory"][index], sval=reset_recall.SV_SCROLL_RESET_RECALL,
                                   count=1, name="フロア・リセットの巻物", inscription="")
    return raw


class N1a550GuardianUnlockTest(unittest.TestCase):
    def policy(self):
        policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        snapshot = board()
        policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        with redirect_stdout(io.StringIO()):
            policy.prime(snapshot)
        # JSON keeps the lists' integer keys (book, spell id) as strings.
        setattr(policy, realm_spells.POLICY_LISTS, {
            int(book): {**listing, "rows": {int(spell): row for spell, row in listing["rows"].items()}}
            for book, listing in CASE["realm_spell_lists"].items()})
        return policy

    def test_record(self):
        snapshot = board()
        self.assertEqual(snapshot.dungeon_recall_depths[DARK_CAVE], 72)
        self.assertEqual(snapshot.dungeon_recall_depths[CASTLE], 65)
        self.assertEqual(snapshot.dungeon_recall_depths[MOUNTAIN], 50)
        self.assertEqual(snapshot.dungeon_recall_depths[ORC_CAVE], 23)
        self.assertIn(ORC_CAVE, snapshot.conquered_dungeon_ids)
        policy = self.policy()
        self.assertEqual(realm_spells.destruction_spell_success(policy, snapshot), 97)
        for dungeon_id, depth in ((DARK_CAVE, 72), (CASTLE, 65), (MOUNTAIN, 50)):
            self.assertTrue(policy._recall_landing_guardian_blocked(snapshot, dungeon_id, depth))
        # The live pick (``<town-end-dive> refused=1@90 dungeon=3``), with the guardian floors'
        # climb landing (guardian_landing ``climb_landing``, A(2), its own test) left out.
        with mock.patch.object(guardian_landing, "climb_landing", return_value=False):
            self.assertEqual(town_end_dive._pick(policy, snapshot, ANGBAND), (90, ORC_CAVE))

    def test_the_dark_cave_is_set_one_floor_above_its_guardian(self):
        policy = self.policy()
        snapshot = board()
        # Before: wanted False (only Angband's 95F cap and ceilings were read).
        self.assertEqual(reset_recall.target(policy, snapshot), (DARK_CAVE, 71))
        self.assertTrue(reset_recall.wanted(policy, snapshot))
        self.assertTrue(policy._fallback_landing_allowed(snapshot, DARK_CAVE, 71, depth_floor=False))

    def test_a_carried_scroll_is_read_for_the_dark_cave(self):
        policy = self.policy()
        snapshot = board(with_scroll(CASE["board"]))
        scroll = reset_recall.carried(snapshot)
        self.assertIsNotNone(scroll)
        with redirect_stdout(io.StringIO()):
            key = reset_recall.key(policy, snapshot)
        letter = policy._recall_selection_key(snapshot, DARK_CAVE)
        self.assertTrue(key and key.endswith(letter + "71\r"), key)
        self.assertEqual(policy.last_reason, reset_recall.REASON)

    def test_a_conquered_last_floor_is_taken_only_when_nothing_else_is_legal(self):
        policy = self.policy()
        snapshot = board()
        self.assertTrue(town_end_dive.dead_end_landing(policy, snapshot, ORC_CAVE))
        self.assertFalse(town_end_dive.dead_end_landing(policy, snapshot, DARK_CAVE))
        # Once the Dark cave is set to 71F, the dive goes there, not to the Orc cave.
        self.enterContext(mock.patch.object(guardian_landing, "climb_landing", return_value=False))
        reset = board()
        object.__setattr__(reset, "dungeon_recall_depths",
                           {**snapshot.dungeon_recall_depths, DARK_CAVE: 71})
        self.assertEqual(town_end_dive._pick(policy, reset, ANGBAND), (90, DARK_CAVE))


if __name__ == "__main__":
    unittest.main()
