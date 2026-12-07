"""n1-c life-232: the haste upkeep's dose reset the stuck count at 60, an hour of ``stuck:wander`` (2026-12-07).

n1-c life-232 (Zombie Magic-Eater CL 45, HP 1008/1008, permanent speed +6, the 70-90F row met by
its absorbed Speed), Angband 90F (floor (1, 90, 0), the Ring of Speed band's ceiling: its down
stairs are no goal), was stopped by the owner at 20:59:05 with ``stall:floor-dwell:stuck:wander``.
For an hour its decisions were ``stuck:wander`` round a pocket of (33..38, 70..79), visit counts
~350 a cell, with nothing in view and 9-14 monsters sensed by telepathy.  Its own *Destruction*
(4194948) had remade the ground: the four stairs and the far frontiers were written off
``no-route``, the pocket's own cells ``visits-exhausted``, and the explore found nothing.

The cause: the stuck count (policy_observation ``_observe``, STUCK_ESCAPE_LIMIT 60) reached 60
and the stuck escape (deep_teleport ``stuck_key``: no walk reaches a goal, so Stone to Mud toward
the up stair and the frontiers) answered its melt walk ``stuck:deep-stone-to-mud``.  That is a WALK
row (coordinator 2026-12-04), so the 70-90F haste upkeep (haste_sustain ``after_ladder``) posted its
due Speed dose ('mAw') in that step's place -- the haste had run out long before, but the wander is
no ordinary step and the dose waits for one -- and the next board's count read the dose's reason
and reset to 0.  Between the doses of the last 300 decisions: 34, 60, 60, 60, 60 wanders.

The fix: an upkeep posted in place of the ladder's stuck answer holds the count
(upkeep_substitute), so the escape answers again on the next board.

Recorded (tests/fixtures/n1c-232-wander-90f-1207.json.gz, see
tests/extract_n1c_232_wander_90f_1207_fixture.py): the 88 player-turn boards before the stop
(4234403-4234780), the last 174 decision rows, and from the 20:59:00 policy summary the remembered
terrain, the visit counts, the probed frontiers and the floor's absorbed-power uses, and the ledger.

DECLARED RECONSTRUCTED: (1) the absorbed-power lists (``_me_device_lists``) are not in the capture:
the staff list is entered from the summary's absorption record (``_me_staff_sequence.absorbed``) at
95% success, and Stone to Mud (the melt the live escape walked for: its decision 38054 consulted
``_melt_key``) with 16 uses at 94%.  (2) The stuck count: the live dose before the boards was decision
37993; the first board (decision 38035) is entered with the 40 wanders after it counted, so the
board of the dose (38054) reads 60 as live.  (3) The power floor memory's turn is set to the first
board's (the summary's is later and would start a new floor visit).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import deep_teleport, haste_sustain, me_capability, me_powers
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import SV_WAND_STONE_TO_MUD, Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import STUCK_ESCAPE_LIMIT
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-232-wander-90f-1207.json.gz"
DOSE = haste_sustain.REASON + ":absorbed-power"
DOSE_KEY = "mAw"
DOSE_TURNS = (4234522, 4234755)   # the live doses on the boards (decisions 38054, 38115)
# DECLARED RECONSTRUCTED (2): the count the first board starts from.
STREAK_BEFORE = 40
ESCAPE = {deep_teleport.STUCK_MELT_REASON, deep_teleport.STUCK_MELT_REASON + ":absorbed-power",
          deep_teleport.STUCK_WALK_REASON, deep_teleport.STUCK_RECALL_REASON}
POCKET_Y, POCKET_X = range(33, 39), range(70, 80)
UP_STAIR = Position(29, 38)


class N1c232Wander90fRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.live = {row["turn"]: row for row in cls.data["decisions"]}

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def policy(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        boards = self.data["boards"]
        first = self.board(boards[0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger_path = Path(directory.name) / "exploration-ledger.json"
        ledger_path.write_text(json.dumps(self.data["ledger"]), encoding="utf-8")
        ledger = ExplorationLedger(ledger_path)
        self.assertTrue(ledger.bind(first))
        policy._exploration_ledger = ledger
        policy.prime(first)
        terrain = self.data["terrain"]
        for name in ("floor", "wall", "door", "rubble", "known", "marked"):
            getattr(policy, f"_remembered_{name}_t").update(
                tuple(cell) for cell in terrain[f"{name}_t"])
        policy._remembered_downstairs.update(Position(*cell) for cell in terrain["downstairs"])
        policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
        for y, x, count in self.data["visit_counts"]:
            policy._visit_counts[Position(y, x)] = count
        policy._probed_frontiers |= {Position(*cell) for cell in self.data["probed_frontiers"]}
        # DECLARED RECONSTRUCTED (1): the absorbed powers.
        absorbed = {"staff:5": 98, "staff:8": 70, "staff:9": 74, "staff:10": 92, "staff:12": 60,
                    "staff:13": 81, "staff:15": 76, "staff:22": 8, "staff:26": 5, "staff:29": 5}
        policy._me_staff_sequence = MeStaffSequence(absorbed=dict(absorbed), powers_read=True)
        staffs = tuple({"name": me_capability.names("staff", int(key.split(":")[1]))[0],
                        "current": count, "max": count, "fail": 5, "success": 95}
                       for key, count in absorbed.items())
        mud = sorted(me_capability.names("wand", SV_WAND_STONE_TO_MUD))[0]
        policy._me_device_lists = {
            "staff": (boards[0]["turn"], staffs),
            "wand": (boards[0]["turn"], ({"name": mud, "current": 16, "max": 16, "fail": 6,
                                          "success": 94},))}
        recorded = self.data["me_power_floor"]
        policy._me_power_floor = me_powers.FloorMemory(
            # DECLARED RECONSTRUCTED (3): the first board's turn.
            floor=tuple(recorded["floor"]), turn=boards[0]["turn"],
            uses=[me_powers.Use(
                served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                position=Position(*use["position"]), turn=use["turn"], reason=use["reason"],
                key=use["key"], target=None if use["target"] is None else Position(*use["target"]),
                map_forgotten=use["map_forgotten"]) for use in recorded["uses"]])
        # DECLARED RECONSTRUCTED (2): the previous decision a wander, the count after it.
        policy.last_reason = "stuck:wander"
        policy._stuck_escape_streak = STREAK_BEFORE
        return policy

    def replay(self, policy, *, until=None):
        rows = []
        for raw in self.data["boards"]:
            if until is not None and raw["turn"] > until:
                break
            key = policy.choose_key(policy.with_known_skill_exp(self.board(raw)))
            if key:
                policy.confirm_key_posted(key)
            rows.append((raw["turn"], policy.last_reason, key, policy._stuck_escape_streak))
        return rows

    # ------------------------------------------------------------ the record

    def test_the_record_is_sixty_wanders_between_doses(self):
        rows = self.data["decisions"]
        self.assertEqual({row["reason"] for row in rows}, {"stuck:wander", DOSE})
        runs, run = [], 0
        for row in rows:
            if row["reason"] == "stuck:wander":
                self.assertIn(row["position"]["y"], POCKET_Y)
                self.assertIn(row["position"]["x"], POCKET_X)
                run += 1
            else:
                self.assertEqual(row["key"], DOSE_KEY)
                runs.append(run)
                run = 0
        # The first run is cut by the capture's start; the full ones are the count's limit.
        self.assertEqual(runs[1:], [STUCK_ESCAPE_LIMIT, STUCK_ESCAPE_LIMIT])
        self.assertEqual(sorted(turn for turn, row in self.live.items() if row["reason"] == DOSE)[1:],
                         list(DOSE_TURNS))
        self.assertEqual(self.data["boards"][0]["floor"]["level"], 90)

    def test_no_walk_reaches_a_goal_of_the_stuck_escape(self):
        policy = self.policy()
        self.replay(policy, until=DOSE_TURNS[0] - 1)
        board = policy.with_known_skill_exp(self.board(
            next(raw for raw in self.data["boards"] if raw["turn"] == DOSE_TURNS[0])))
        stairs, frontiers = deep_teleport._stuck_goals(policy, board)
        # At the band's ceiling the down stairs are no goal; the up stair and the far frontiers
        # are, and the walk reaches none of them: the escape's answer is the melt.
        self.assertEqual(stairs, {UP_STAIR})
        self.assertTrue(frontiers)
        self.assertIsNone(policy._nearest_goal_step(board, lambda grid: grid.position in stairs | frontiers))
        self.assertIsNone(policy._explore_step(board))

    # ------------------------------------------------------------ the pins

    def test_the_restored_policy_wanders_and_doses_as_live(self):
        policy = self.policy()
        rows = self.replay(policy, until=DOSE_TURNS[0])
        # The reasons as live; the wander's steps read the summary's visit counts (taken at the
        # stop, not on these boards), so its direction is not pinned.
        self.assertEqual([reason for _turn, reason, _key, _streak in rows],
                         [self.live[turn]["reason"] for turn, _reason, _key, _streak in rows])
        self.assertEqual(rows[-1][2], DOSE_KEY)
        self.assertEqual(rows[-1][3], STUCK_ESCAPE_LIMIT)

    def test_the_dose_holds_the_count_and_the_escape_answers_next(self):
        policy = self.policy()
        rows = self.replay(policy)
        after = [row for row in rows if row[0] > DOSE_TURNS[0]]
        # Live: 60 more wanders from a count of 0.
        self.assertNotIn("stuck:wander", {reason for _turn, reason, _key, _streak in after}, after)
        self.assertLessEqual({reason for _turn, reason, _key, _streak in after}, ESCAPE | {DOSE}, after)
        self.assertEqual(after[0][1], deep_teleport.STUCK_MELT_REASON)
        self.assertTrue(all(streak >= STUCK_ESCAPE_LIMIT for _turn, _reason, _key, streak in after))
        casts = [row for row in after if row[1] == deep_teleport.STUCK_MELT_REASON + ":absorbed-power"]
        self.assertTrue(casts, after)


if __name__ == "__main__":
    unittest.main()
