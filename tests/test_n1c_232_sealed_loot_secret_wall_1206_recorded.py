"""n1-c life-232: the walled loot's melt and the secret-wall walk took turns over one corridor (2026-12-06).

n1-c life-232 (Zombie Magic-Eater Lv 31, build bot-5f1b037a1), Orc cave 23F (floor (3, 23, 0), no
down stairs known), was stopped by the server at 07:59:07 with ``stall:floor-dwell:seek-secret-wall``.
Its last decisions went round one loop: ``seek-secret-wall`` walked east from [31,54] to [49,113]
(the secret-wall walk's target lay at [21,174]); there the stuck escape (STUCK_ESCAPE_LIMIT) asked
sealed_loot, whose ``stuck:sealed-loot-stone-to-mud`` walked back west to [31,54] and cast the
absorbed Stone to Mud ('mBg7', decision 21293, turn 1838517); the cast failed
(「呪文をうまく唱えられなかった！」) and the very next decision (21294) was ``seek-secret-wall`` east
again.  One cast a lap of about 120 steps.

The cause: the cast's label ``stuck:sealed-loot-stone-to-mud:absorbed-power`` is a Magic-Eater menu
label, dropped at the next decision's start (me_powers.drop_standing_label, policy ``choose_key``)
before the observation counts the stuck streak (policy_observation ``_observe``).  The count read an
empty label, not one of sealed_loot.REASONS that hold it, and reset to 0; the stuck escape, the only
asker of the melt above the secret-wall walk, was then silent for the next 60 decisions.  Any
absorbed-power cast the streak holds (the melt's success too) reset it the same way.

The fix: the streak reads the label the decision started with when the bare one was dropped, as the
escape count of the same observation already does.

Recorded (tests/fixtures/n1c-232-sealed-loot-secret-wall-1206.json.gz, see
tests/extract_n1c_232_sealed_loot_secret_wall_1206_fixture.py): the 32 player-turn boards before the
stop, the last 159 decision rows, and from the 07:58:36 policy summary and the floor's ledger the
remembered terrain, visit counts, probed frontiers, the floor visit's absorbed-power uses (its door
detections cover the corridor's walls, door_detect_cover), searches and write-offs.

DECLARED RECONSTRUCTED: (1) the absorbed wand list (``_me_device_lists``) is not in the capture; the
live 'mBg7' shows Stone to Mud absorbed, its row is entered with 16 uses and 94% success.  (2) The
stuck streak: the live stuck escape answered at [49,113] after the secret-wall walk's run; the pins
set it at STUCK_ESCAPE_LIMIT as it stood on the live melt walk.
DECLARED CONSTRUCTED: the capture's boards end at [49,105]; the melt boards are its last board with
the player put on the live cells ([32,55], [31,54]) and the turns and messages of the live decisions
21292-21294, one player turn apart after the last board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import me_capability, me_powers, sealed_loot
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import STUCK_ESCAPE_LIMIT
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-232-sealed-loot-secret-wall-1206.json.gz"
STOP_TURN = 1839084
CAST_CELL = (31, 54)
BEFORE_CAST = (32, 55)
CAST = "mBg7"
MELT = sealed_loot.REASON
MELT_CAST = sealed_loot.REASON + ":absorbed-power"
FAILED = "呪文をうまく唱えられなかった！"


class N1c232SealedLootSecretWallRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.live = {row["sequence"]: row for row in cls.data["decisions"]}

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def policy(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = self.board(self.data["boards"][0])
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
        recorded = self.data["me_power_floor"]
        policy._me_power_floor = me_powers.FloorMemory(
            floor=tuple(recorded["floor"]), turn=recorded["turn"],
            uses=[me_powers.Use(
                served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                position=Position(*use["position"]), turn=use["turn"], reason=use["reason"],
                key=use["key"], target=None if use["target"] is None else Position(*use["target"]),
                map_forgotten=use["map_forgotten"]) for use in recorded["uses"]])
        return policy

    def absorb(self, policy):
        # DECLARED RECONSTRUCTED (1): the absorbed Stone to Mud row.
        name = sorted(me_capability.names("wand", 6))[0]
        policy._me_device_lists = {"wand": (self.data["boards"][0]["turn"], (
            {"name": name, "current": 16, "max": 16, "fail": 6, "success": 94},))}

    def replay(self, policy):
        rows = []
        for raw in self.data["boards"]:
            board = policy.with_known_skill_exp(self.board(raw))
            key = policy.choose_key(board)
            if key:
                policy.confirm_key_posted(key)
            rows.append((raw["turn"], policy.last_reason, key))
        return rows

    def melt_board(self, cell, sequence):
        """DECLARED CONSTRUCTED: the last board, the player on ``cell``, the live decision's
        messages, one player turn (the live decisions' 10-12 game turns) after the board before."""
        raw = copy.deepcopy(self.data["boards"][-1])
        raw["player"]["y"], raw["player"]["x"] = cell
        self.turn = getattr(self, "turn", raw["turn"]) + 10
        raw["turn"] = self.turn
        raw["messages"] = list(self.live[sequence]["messages"])
        return raw

    def decide(self, policy, raw):
        key = policy.choose_key(policy.with_known_skill_exp(self.board(raw)))
        if key:
            policy.confirm_key_posted(key)
        return policy.last_reason, key

    def on_the_melt_walk(self):
        policy = self.policy()
        self.replay(policy)
        self.absorb(policy)
        # DECLARED RECONSTRUCTED (2): the streak the live melt walk held.
        policy._stuck_escape_streak = STUCK_ESCAPE_LIMIT
        self.assertEqual(self.decide(policy, self.melt_board(BEFORE_CAST, 21292)), (MELT, "7"))
        self.assertEqual(self.decide(policy, self.melt_board(CAST_CELL, 21293)), (MELT_CAST, CAST))
        return policy

    # ------------------------------------------------------------ the record

    def test_the_record_is_one_cast_a_lap(self):
        rows = self.data["decisions"]
        cast = self.live[21293]
        self.assertEqual((cast["reason"], cast["key"]), (MELT_CAST, CAST))
        self.assertEqual((cast["position"]["y"], cast["position"]["x"]), CAST_CELL)
        after = self.live[21294]
        self.assertEqual(after["reason"], "seek-secret-wall")
        self.assertEqual(after["messages"], [FAILED])
        self.assertEqual([row["key"] for row in rows].count(CAST), 1)
        self.assertEqual(self.data["boards"][-1]["turn"], STOP_TURN)

    def test_the_restored_policy_walks_the_boards_as_live(self):
        policy = self.policy()
        rows = self.replay(policy)
        live = {row["turn"]: (row["reason"], row["key"]) for row in self.data["decisions"]}
        for turn, reason, key in rows:
            if turn in live:
                self.assertEqual((reason, key), live[turn], turn)

    # ------------------------------------------------------------ the pins

    def test_a_failed_cast_keeps_the_melt_at_the_wall(self):
        policy = self.on_the_melt_walk()
        # Live: 21294 walked '3' away under seek-secret-wall with the streak reset to 0.
        self.assertEqual(self.decide(policy, self.melt_board(CAST_CELL, 21294)), (MELT_CAST, CAST))
        self.assertGreaterEqual(policy._stuck_escape_streak, STUCK_ESCAPE_LIMIT)

    def test_a_wall_that_will_not_melt_is_given_up_without_the_secret_wall_walk(self):
        policy = self.on_the_melt_walk()
        reasons = []
        for _ in range(me_powers.FAILURES_PER_PLACE + 2):
            raw = self.melt_board(CAST_CELL, 21294)
            reasons.append(self.decide(policy, raw))
        self.assertNotIn("seek-secret-wall", [reason for reason, _key in reasons], reasons)
        self.assertEqual([key for _reason, key in reasons].count(CAST),
                         me_powers.FAILURES_PER_PLACE - 1, reasons)


if __name__ == "__main__":
    unittest.main()
