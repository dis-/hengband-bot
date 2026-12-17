"""A lifted expedition goes to Angband and departs first (coordinator 2026-12-17).

n1-d life-012 (Lv50 Magic-Eater, build bot-14195d8ae, 2026-12-17), decision log
C:/hengband-backups/state-logs/n1e-013-finale-death-20261217/n1d-012-decisions-1044-1059.jsonl.gz
(decision lines only, no raw boards):

- 10:44:52-10:53:07: at the phase's recall step (``lifted`` True, every finale supply carried,
  restore_mana 84/84) the recall read's arena errand went to the arena seven times
  (``town:arena:travel``, dungeon_id -1).  Each arena exit is a town arrival, which starts the
  phase over (check -> ammo -> supplies -> loadout -> swap -> recall).
- 10:53:49-10:58:34: lifted again, the read was ``town:recall-to-alt-dungeon`` to the Mountain
  (14, 50F) and the Castle (12, 65F) by turns (conquest-budget trips {"14": 3, "12": 2}): the
  conquest target (policy_quest ``_conquest_target``) asks finale_prep ``forbids_hunting``,
  which is False once the cap is lifted, so on the expedition alone the conquest took the
  destination over Angband.

The fixes: ``_conquest_target`` is None while ``finale_prep.lifted`` (the conquest target is the
selector that changes the recall's dungeon; ``forbids_hunting`` stays False on the expedition for
its other askers, Angband's 99F/100F guardians being the battle's), and the arena's judgement
(arena ``judge``) does not go while ``finale_prep.lifted``.

Recorded boards (the n1-d boards were not kept):
- tests/fixtures/n1c-222-finale-prep-no-guardian-1126.json.gz (n1-c life-222, Angband recall
  depth 99): ``town``, the town board of 2026-11-26 01:13:26 the conquest target turned the
  destination from Angband to the Castle; ``castle``, its Castle 65F board; with the same life's
  absorbed power lists (tests/fixtures/n1c-222-me-lists-1125.json).
- tests/fixtures/calib-recall-20261031.json.gz (test_arena_at_the_read_recorded): the Outpost board
  of a recorded Word of Recall read, the sheet's arena line ``0勝`` (a winnable opponent).

DECLARED CONSTRUCTED: the finale phase set at its recall step with the cap lifted (the state of
n1-d life-012's 10:44:52 and 10:53:49 boards); on the arena's Lv24 board that phase is no real
expedition, it stands for the phase's mark alone.  The Castle's conquest latch set before the
town board's observation (that board's own pick reads the guardian not viable).  The arena helper's departure leaves are
declared held as test_arena_at_the_read_recorded declares them.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import arena, finale_prep
from hengbot.me_device_attacks import observe_lists
from hengbot.model import DUNGEON_ANGBAND, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy
from tests import test_arena_at_the_read_recorded as _arena_read

FIXTURES = Path(__file__).with_name("fixtures")
with gzip.open(FIXTURES / "n1c-222-finale-prep-no-guardian-1126.json.gz", "rt",
               encoding="utf-8") as _stream:
    BOARDS = json.load(_stream)
LISTS = json.loads((FIXTURES / "n1c-222-me-lists-1125.json").read_text(encoding="utf-8"))["lists"]
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
CASTLE = 12


def _lift(policy) -> None:
    """DECLARED CONSTRUCTED: the phase at its recall step, the cap lifted (finale_prep ``observe``
    sets it at the swap step's end)."""
    held = finale_prep.phase(policy)
    held.step, held.since, held.lifted = finale_prep.RECALL, policy._decision_sequence, True
    held.in_town = True


class ExpeditionConquest1217RecordedTest(unittest.TestCase):
    def board(self, name):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy = _policy(Path(scratch.name), MONRACE)
        raw = BOARDS[name]
        board = parse_snapshot(copy.deepcopy(raw), MONRACE)
        policy.prime(board)
        # The same life's absorbed power lists (the *Destruction* means its guardian floor asks).
        for kind in ("staff", "wand", "rod"):
            listed = dict(copy.deepcopy(raw), turn=raw["turn"] - 1,
                          _magic_eater_power_list={"kind": kind, "rows": LISTS[kind]})
            observe_lists(policy, parse_snapshot(listed, MONRACE))
        return policy, board

    def test_the_town_board_takes_angband_on_the_expedition(self):
        policy, board = self.board("town")
        self.assertNotIn(CASTLE, board.conquered_dungeon_ids)
        _lift(policy)
        # DECLARED CONSTRUCTED: the latch of the Castle (n1-d life-012's recalls to the Castle and
        # the Mountain held a latch; this board's own pick reads the Castle's guardian not viable).
        policy._conquest_committed = CASTLE
        policy._observe(board)

        self.assertTrue(finale_prep.lifted(policy))
        # Before: the Castle (12) under "conquest", the recall away from Angband.
        self.assertIsNone(policy._conquest_target(board))
        self.assertEqual((policy._target_dungeon_id, policy._target_dungeon_reason),
                         (DUNGEON_ANGBAND, "angband_recall_unlocked"))

    def test_the_latch_is_dropped_on_the_expedition(self):
        policy, board = self.board("castle")
        _lift(policy)
        policy._conquest_committed = CASTLE  # the latch the earlier town board made

        # Before: the Castle (the latch held, its guardian beatable).
        self.assertIsNone(policy._conquest_target(board))
        self.assertIsNone(policy._conquest_committed)

    def test_the_other_askers_of_the_gate_are_unchanged(self):
        policy, board = self.board("castle")
        _lift(policy)
        # The descent onto an unconquered guardian floor and the target's final floor read the gate
        # open on the expedition (Angband's 99F/100F are the battle's): not changed here.
        self.assertFalse(finale_prep.forbids_hunting(policy, board))

    def test_without_the_expedition_the_town_board_still_prepares(self):
        policy, board = self.board("town")
        self.assertFalse(finale_prep.lifted(policy))
        # The 2026-11-26 gate: no conquest while the finale is prepared (Angband the target).
        self.assertTrue(finale_prep.forbids_hunting(policy, board))
        self.assertIsNone(policy._conquest_target(board))


class ExpeditionArena1217RecordedTest(unittest.TestCase):
    # The recall read of test_arena_at_the_read_recorded (its board and declared leaves), borrowed
    # without its own tests.
    setUpClass = classmethod(_arena_read.ArenaAtTheRead.setUpClass.__func__)
    at_the_read = _arena_read.ArenaAtTheRead.at_the_read

    def test_a_lifted_expedition_reads_the_recall_before_the_arena(self):
        policy, board = self.at_the_read("闘技場:  0勝")
        _lift(policy)
        policy._town_special_key(board)
        record = arena.state(policy)

        # Before: town:arena:travel (the trip to Telmora, record.holding True).
        self.assertNotEqual(policy.last_reason, arena.TRAVEL_REASON)
        self.assertEqual(record.last_verdict["why"], "finale-expedition")
        self.assertFalse(record.last_verdict["go"])
        self.assertFalse(record.holding)

    def test_without_the_mark_the_trip_starts(self):
        policy, board = self.at_the_read("闘技場:  0勝")
        policy._town_special_key(board)
        self.assertEqual(policy.last_reason, arena.TRAVEL_REASON)


if __name__ == "__main__":
    unittest.main()
