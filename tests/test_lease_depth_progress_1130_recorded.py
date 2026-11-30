"""n1-b life-424 2026-11-30: dives the depth gate held at 30F started an Orc cave lease of 40.

Measured (coordinator 2026-11-30): n1-b (Klackon Magic-Eater CL33-35) spent 16.4 of 18.1 h of the
day on a ``no_depth_progress`` lease at the Orc cave 23F (25.8k exp/h); its 1.69 h at Angband 30F
gave 74.9k exp/h.  On its Angband 30F dives it wore no resist_chaos, which 31F asks
(policy_constants ``DEPTH_ABILITY_REQUIREMENTS`` row 31), so the stairs never took it down
(``_is_descent_target``), while the no-depth-progress count (``can_descend_further``) asked only
the bottom, the cap and the guardian floor and counted each dive; five made the 15:19:13 switch,
the fourth lease, doubled to 40 (owner C3 names 5, 10, 20).  From 17:22 it wore resist_chaos and
stayed on the lease (19 of 40 at the 22:02 arrival).

Fixed: (d) the count asks the stairs' question (``_descent_ability_refused``) and leaves a dive the
gate refused uncounted; (a) a lease lasts at most 20 dives (``alternate_lease.LEASE_CAP``), a lease
read above it is read as 20; (b) a ``no_depth_progress`` lease made before (d) (``GATED`` None, as
the live record) ends on a town board once the worn kit meets the floor below its blocked landing
(``alternate_lease.reason_answered``); one made since (d) was made by dives the gate let down.

Recorded (tests/extract_lease_depth_progress_1130_fixture.py): the town-arrival checkpoint of 22:02
(turn 5687118, after an Orc cave 23F dive, resist_chaos worn; its alternate record lease 40, 19
dives) and its arrival board (journal row 0); the boards of the five Angband 30F dives of
14:55-15:19 (the first and last board of each floor segment; resist_chaos not worn) and the posted
decisions' Recall reads of that window (five town:recall-to-angband, then town:recall-to-alt-dungeon).
Every board goes through the policy's own observer (``_observe``, what every decision runs first).
DECLARED CONSTRUCTED: the 14:55 boards are observed by the 22:02 policy (the same character, its
dungeon knowledge), their turns shifted to follow the checkpoint's; the switch state of 14:55 is
set (the Orc cave lease of 20 had ended: Angband held as ``deepest_destination``, lease 20, no
dive counted), as the 15:19 switch to a lease of 40 shows; the decided reason before each board
(``town:wait-recall`` on a dive's first board, ``explore`` in it, ``return:wait-recall`` on the
arrival) -- the escapes of the window feed the over-extension streak, not the subject, and are not
replayed; the lease fields of each lease test (named in it); resist_chaos added to or taken from
the worn abilities of a board (named in the test).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import alternate_dungeon_record, alternate_lease
from hengbot.model import DUNGEON_ANGBAND, parse_snapshot
from hengbot.policy_constants import NO_DEPTH_PROGRESS_DIVE_LIMIT
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "lease-depth-progress-1130"
ORC_CAVE = 3
CHECKPOINT_TURN = 5687118
FIRST_TURN = 5096764
BLOCKED = 30   # the Angband recall landing of the five dives (_last_overextended_depth live)


def _chaos(raw, worn: bool):
    raw = copy.deepcopy(raw)
    raw["player"]["ability_sources"]["resist_chaos"]["equipment"] = worn
    return raw


class LeaseDepthProgress1130(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.policy, self.journal, self.rows = load(FIXTURE, Path(scratch.name))
        self.addCleanup(lambda: self.policy._home_disposal.history_path.unlink(missing_ok=True))
        self.boards = [json.loads(line) for line in lzma.decompress(
            (FIXTURE / "boards.jsonl.xz").read_bytes()).decode("utf-8").splitlines() if line]
        self.decisions = json.loads(lzma.decompress((FIXTURE / "decisions.json.xz").read_bytes()))

    def board(self, raw):
        raw = copy.deepcopy(raw)
        raw["turn"] += CHECKPOINT_TURN + 1000 - FIRST_TURN
        return parse_snapshot(raw, self.policy._monrace_knowledge)

    def replay_dives(self, *, chaos_worn=None):
        """The five dives through ``_observe``; the count read on each town arrival."""
        policy = self.policy
        boards = self.boards if chaos_worn is None else [_chaos(raw, chaos_worn) for raw in self.boards]
        # The checkpoint's own Orc cave dive ends on the first town board of the window.
        policy.last_reason = "return:wait-recall"
        policy._observe(self.board(boards[0]))
        # DECLARED: the 14:55 switch state (the lease of 20 had ended on Angband 30F).
        policy._alternate_dungeon, policy._alternate_dungeon_reason = DUNGEON_ANGBAND, "deepest_destination"
        policy._alternate_lease, policy._alternate_dives = 20, 0
        policy._alternate_lease_gated = False
        policy._no_depth_progress_dives = policy._target_empty_dives = 0
        policy._last_overextended_depth = BLOCKED
        policy._target_dungeon_id = DUNGEON_ANGBAND
        counts, in_dungeon = [], False
        for raw in boards[1:]:
            town = raw["floor"]["dungeon_id"] == 0
            policy.last_reason = ("return:wait-recall" if town and in_dungeon
                                  else "town:wait-recall" if town or not in_dungeon else "explore")
            policy._observe(self.board(raw))
            if town and in_dungeon:
                counts.append((policy._no_depth_progress_dives, policy._alternate_dungeon,
                               policy._alternate_dungeon_reason, policy._alternate_lease))
            in_dungeon = not town
        return counts


class RecordedDivesTest(LeaseDepthProgress1130):
    def test_the_window_is_five_angband_dives_then_the_switch(self):
        reads = [reason for _time, _sequence, reason in self.decisions
                 if reason.startswith("town:recall-to-")]
        self.assertEqual(reads, ["town:recall-to-angband"] * 5 + ["town:recall-to-alt-dungeon"])
        dives = {(raw["floor"]["dungeon_id"], raw["floor"]["level"]) for raw in self.boards}
        self.assertEqual(dives, {(0, 0), (DUNGEON_ANGBAND, 30), (DUNGEON_ANGBAND, 29)})
        for raw in self.boards:
            self.assertEqual(raw["progress"]["dungeon_recall_depths"]["1"], BLOCKED)
            self.assertFalse(raw["player"]["ability_sources"]["resist_chaos"]["equipment"])

    def test_the_stairs_refuse_31f_for_chaos(self):
        arrival = self.board(self.boards[-1])
        self.assertEqual(self.policy._missing_required_abilities(arrival, BLOCKED + 1),
                         frozenset({"resist_chaos"}))
        self.assertTrue(self.policy._descent_ability_refused(arrival, BLOCKED + 1))
        self.assertFalse(self.policy._descent_ability_refused(arrival, BLOCKED))

    def test_the_gated_dives_are_not_counted(self):
        counts = self.replay_dives()
        # Unfixed (d): 1, 2, 3, 4, then the fifth switches to the Orc cave, no_depth_progress, as
        # the live 15:19:13 town:recall-to-alt-dungeon (its lease 40 live, 20 under the cap).
        self.assertEqual(counts, [(0, DUNGEON_ANGBAND, "deepest_destination", 20)] * 5)
        self.assertEqual(self.policy._target_dungeon_id, DUNGEON_ANGBAND)

    def test_with_chaos_worn_the_same_dives_count(self):
        """(4) DECLARED: resist_chaos worn on every board; the stairs allow 31F and the recall depth
        stays 30, so each dive counts and the fifth switches (to a lease capped at 20)."""
        counts = self.replay_dives(chaos_worn=True)
        self.assertEqual([count for count, *_ in counts[:4]], [1, 2, 3, 4])
        self.assertEqual(NO_DEPTH_PROGRESS_DIVE_LIMIT, 5)
        self.assertEqual(counts[4], (0, ORC_CAVE, "no_depth_progress", 20))
        self.assertIs(self.policy._alternate_lease_gated, False)


class LeaseCapTest(LeaseDepthProgress1130):
    def test_the_doubling_stops_at_twenty(self):
        # DECLARED: a bare holder of the lease fields; each switch follows a lease that ended.
        holder = SimpleNamespace(_alternate_lease=0, _alternate_dives=0)
        leases = []
        for _ in range(4):
            alternate_lease.switched(holder, None, None)
            leases.append(holder._alternate_lease)
        self.assertEqual(leases, [5, 10, 20, 20])
        self.assertEqual(alternate_lease.length(40), 20)
        self.assertEqual(alternate_lease.length(80), 20)

    def test_the_live_record_reads_twenty(self):
        """The checkpoint's record (lease 40, 19 dives; written before 2026-11-30, no GATED)."""
        policy = self.policy
        record = json.loads(Path(policy._alternate_dungeon_record_path).read_text(encoding="utf-8"))
        self.assertEqual((record["state"]["_alternate_lease"], record["state"]["_alternate_dives"],
                          record["state"]["_alternate_dungeon_reason"]), (40, 19, "no_depth_progress"))
        self.assertNotIn(alternate_dungeon_record.GATED_FIELD, record["state"])
        arrival = self.rows[0][1]()
        alternate_dungeon_record.restore(policy, arrival)
        self.assertEqual((policy._alternate_lease, policy._alternate_dives), (20, 19))
        self.assertIsNone(policy._alternate_lease_gated)

    def test_the_counted_dives_stay_counted(self):
        """DECLARED: a lease made since 2026-11-30 (GATED False), so only its dives end it."""
        policy = self.policy
        policy._alternate_lease, policy._alternate_lease_gated = 40, False
        policy._alternate_dives = 18
        policy._observe(self.rows[0][1]())   # the Orc cave dive ends: 19 of 20
        self.assertEqual((policy._alternate_dungeon, policy._alternate_lease,
                          policy._alternate_dives), (ORC_CAVE, 20, 19))
        policy._alternate_dives = 19         # DECLARED: as the live checkpoint's record
        policy._floor_key = (ORC_CAVE, 23, 0)
        policy._dive_dungeon = ORC_CAVE
        policy._observe(self.rows[0][1]())   # one more dive: 20 of 20 ends the lease
        self.assertNotEqual(policy._alternate_dungeon, ORC_CAVE)
        self.assertEqual(policy._alternate_dives, 0)


class ReasonRecheckTest(LeaseDepthProgress1130):
    def arrive(self, *, reason="no_depth_progress", gated=None, chaos_worn=None):
        policy = self.policy
        # DECLARED: five dives of the lease done (far from the 20), the lease fields named.
        policy._alternate_dungeon_reason, policy._alternate_lease_gated = reason, gated
        policy._alternate_lease, policy._alternate_dives = 20, 5
        policy._last_overextended_depth = BLOCKED
        entry = self.journal[0]
        raw = json.loads(entry["line"] if entry["line"] is not None else entry["inputs"][-1])
        if chaos_worn is not None:
            raw = _chaos(raw, chaos_worn)
        self.rows[0][1]()   # the recorded inputs before the board (as the replay supplies it)
        arrival = parse_snapshot(raw, policy._monrace_knowledge)
        policy._observe(arrival)
        return arrival

    def test_chaos_worn_ends_the_no_depth_progress_lease(self):
        arrival = self.arrive()
        self.assertFalse(self.policy._descent_ability_refused(arrival, BLOCKED + 1))
        self.assertNotEqual(self.policy._alternate_dungeon, ORC_CAVE)
        self.assertEqual((self.policy._alternate_dives, self.policy._no_depth_progress_dives), (0, 0))
        self.assertEqual(self.policy._target_dungeon_id, DUNGEON_ANGBAND)

    def test_chaos_missing_keeps_it(self):
        """DECLARED: resist_chaos taken from the arrival board's worn abilities."""
        arrival = self.arrive(chaos_worn=False)
        self.assertTrue(self.policy._descent_ability_refused(arrival, BLOCKED + 1))
        self.assertEqual((self.policy._alternate_dungeon, self.policy._alternate_dives), (ORC_CAVE, 6))

    def test_a_lease_made_since_keeps_it(self):
        """GATED False: made by dives the gate let down (the count of 2026-11-30)."""
        self.arrive(gated=False)
        self.assertEqual((self.policy._alternate_dungeon, self.policy._alternate_dives), (ORC_CAVE, 6))

    def test_an_over_extended_lease_is_untouched(self):
        self.arrive(reason="over_extended_dives")
        self.assertEqual((self.policy._alternate_dungeon, self.policy._alternate_dungeon_reason,
                          self.policy._alternate_dives), (ORC_CAVE, "over_extended_dives", 6))


if __name__ == "__main__":
    unittest.main()
