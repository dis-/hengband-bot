"""n1-c life-227: a tunnel pocket walled off by a continuing unseen attack's area (2026-11-30).

n1-c life-227 (Zombie Magic-Eater Lv 33, HP 607/607, build f2e6b9f56), dungeon 12 29F, was stopped
by the server at 14:30:37 (turn 3273703) with ``loop-detected``.  An Anaguma plan for 赤オクタロック
(race 1410, FRIENDS) had dug a zig-zag tunnel north from (27,27) to its pocket (19,27).  On the walk
back down, 「何かが矢を放った。」 hit the player at (24,28) (turn 3273536): the unseen retreat armed
with the direction (-1,-1) and stepped to (23,27), whose choke retired at once (nothing to hold for),
but the attack's area -- every cell with y + x >= 52: the tunnel's mouth (25,27) and the whole floor
past it -- stayed for the quiet window (UNSEEN_LOOT_QUIET_TURNS).  The explore had no frontier on the
tunnel's side, so after the detection of doors ``stuck:wander`` walked (23,27)-(19,27) and back three
times between the octoroks' arrivals until the loop detector, 167 game turns after the hit.  Each of
those boards also wrote one frontier of the room past the mouth off as "no-route" for good: the
walk veto holds the unseen area too (since 2026-11-12), and the global frontier search read it before
its own unseen-area test, which keeps such a cut from writing anything off.

The fixes: the idle fallback waits (``unseen:area-wait``, unseen_area_seal) while a continuing unseen
attack's area holds every way on from the player's side, and the global frontier search reads the
unseen area (and the engagement danger) before the walk veto, so their cut writes no goal off.

Recorded (tests/fixtures/n1c-227-stuck-wander-1130.json.gz, see
tests/extract_n1c_227_stuck_wander_1130_fixture.py): the 39 player-turn boards from turn 3273503 to the
stop, their decision rows, and from the 14:30:17 policy summary the remembered terrain, the visit
counts and the probed frontiers.

DECLARED RECONSTRUCTED: the capture keeps no list of the absorbed powers, so the replay answers the
board of 3273541 with a search where the live bot cast the absorbed Detect Doors ('mAn', its
message 「ドアの存在を感じとった！」 on the next board); the cast is entered into the detection record
(door_detect_cover) at (23,27), radius 10 (DETECT_RAD_DEFAULT 30 read as a DARKNESS dungeon's third,
me_powers ``map_radius``), as the live record held it.  DECLARED CONSTRUCTED (window test): the last
quiet board's turn moved to the end of the quiet window.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import door_detect_cover, unseen_area_seal
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_identification import UNSEEN_LOOT_QUIET_TURNS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-227-stuck-wander-1130.json.gz"
FLOOR = (12, 29, 0)
POCKET = {(19, 27), (20, 28), (21, 27), (22, 28), (23, 27), (24, 28)}
HIT_TURN = 3273536            # 「何かが矢を放った。」 at (24,28)
DETECT_TURN = 3273541         # the live 'mAn'
DETECTED = 3273544            # the first board after it
STOP_TURN = 3273703
QUIET_BOARD = 3273698         # (20,28), nothing in view
# The room's frontiers past the tunnel's mouth that the live bot wrote off "no-route".
ROOM_FRONTIERS = {(27, 20), (29, 17), (26, 21), (28, 20), (27, 21)}
# What the pocket may answer once the door detection is in: the wait, and the ladders above it
# for the octoroks that walk up the tunnel and their drops.
POCKET_ANSWERS = {unseen_area_seal.REASON, "melee", "trigger-autodestroy", "pickup"}


class N1c227StuckWanderRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.data = json.load(stream)
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def board(self, raw):
        return parse_snapshot(copy.deepcopy(raw), self.monrace)

    def policy(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        first = self.board(self.data["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger = ExplorationLedger(None)
        ledger.bind(first)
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
        return policy

    def replay(self, policy, *, until=None):
        rows = []
        for raw in self.data["boards"]:
            if until is not None and raw["turn"] > until:
                break
            board = policy.with_known_skill_exp(self.board(raw))
            if raw["turn"] == DETECTED:
                # DECLARED RECONSTRUCTED (module docstring): the live Detect Doors at (23,27).
                setattr(policy, door_detect_cover.MEMORY, door_detect_cover.Cover(
                    FLOOR, casts=[(Position(23, 27), 10, DETECT_TURN)]))
            key = policy.choose_key(board)
            here = board.player.position
            rows.append((raw["turn"], (here.y, here.x), policy.last_reason, key))
        return rows

    # ------------------------------------------------------------ the record

    def test_the_record_is_the_wander_in_the_tunnel_pocket(self):
        decisions = self.data["decisions"]
        wander = [row for row in decisions if row["reason"] == "stuck:wander"]
        self.assertEqual(len(wander), 17)
        self.assertTrue(all((row["position"]["y"], row["position"]["x"]) in POCKET for row in wander))
        self.assertEqual(min(row["turn"] for row in wander), DETECTED)
        self.assertEqual(decisions[-1]["reason"], "loop-detected")
        self.assertEqual(decisions[-1]["turn"], STOP_TURN)
        hit = next(raw for raw in self.data["boards"] if raw["turn"] == HIT_TURN)
        self.assertIn("何かが矢を放った。", hit["messages"])
        self.assertEqual((hit["player"]["y"], hit["player"]["x"]), (24, 28))
        self.assertEqual(self.data["boards"][0]["floor"]["level"], 29)

    # ------------------------------------------------------------ the pins

    def test_the_pocket_waits_out_the_area_instead_of_walking_it(self):
        policy = self.policy()
        rows = self.replay(policy)
        by_turn = {turn: (reason, key) for turn, _cell, reason, key in rows}
        self.assertEqual(by_turn[HIT_TURN][0], "unseen:reverse-choke")
        after = [row for row in rows if DETECTED <= row[0] <= STOP_TURN]
        self.assertNotIn("stuck:wander", {reason for _turn, _cell, reason, _key in after})
        self.assertLessEqual({reason for _turn, _cell, reason, _key in after}, POCKET_ANSWERS, after)
        waits = [row for row in after if row[2] == unseen_area_seal.REASON]
        self.assertGreaterEqual(len(waits), 15)
        self.assertTrue(all(key == "5" for _turn, _cell, _reason, key in waits))
        self.assertEqual(policy._unseen_last_hit_turn, HIT_TURN)

    def test_the_cut_writes_no_room_frontier_off(self):
        policy = self.policy()
        self.replay(policy)
        written = set(policy._exploration_ledger.writeoffs)
        self.assertEqual(written & ROOM_FRONTIERS, set())
        self.assertEqual({Position(*cell) for cell in ROOM_FRONTIERS} & policy._probed_frontiers, set())

    def test_the_walk_resumes_toward_the_room_when_the_window_passes(self):
        policy = self.policy()
        self.replay(policy, until=QUIET_BOARD - 1)
        raw = copy.deepcopy(next(raw for raw in self.data["boards"] if raw["turn"] == QUIET_BOARD))
        raw["turn"] = HIT_TURN + UNSEEN_LOOT_QUIET_TURNS   # DECLARED CONSTRUCTED: the window's end
        board = policy.with_known_skill_exp(self.board(raw))
        self.assertFalse(unseen_area_seal.seals(policy, board))
        key = policy.choose_key(board)
        self.assertNotIn(policy.last_reason, {unseen_area_seal.REASON, "stuck:wander"})
        self.assertEqual(key, "1")   # (20,28) -> (21,27), down the tunnel toward its mouth


if __name__ == "__main__":
    unittest.main()
