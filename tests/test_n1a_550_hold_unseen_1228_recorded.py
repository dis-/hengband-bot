"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-28 10:57:42-10:58:47,
stationary:exhausted:angband-finale:hold with the target known nowhere.

The battle's teleport landed at (5,193) with no Stone to Mud; the last-seen cell of Oberon was
dropped ("no-melt").  A walk reaches five cells there, one stop of the search's lap, so the search
drew no lap; unmapped ground beside them keeps the region from being sealed, so ``pocket_key`` was
silent; and the stalemate's count is asked only with the target shown.  The battle waited until the
stationary bound stopped the run.  Coordinator 2026-12-28: the same count (``STALEMATE_BOARDS``),
then the battle's Teleportation.

The record: ``fixtures/n1a-550-hold-unseen-1228`` (every board of the capture; the capture begins
inside the wait).  DECLARED: the policy is that of test_n1a_550_finale_sealed_pocket_1227_recorded,
the battle in its battle phase on the first board; open-loop (the boards do not show the teleport)."""
import copy
import gzip
import json
import unittest
from pathlib import Path

import test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
import test_n1a_550_search_lap_1228_recorded as lap
from hengbot import angband_finale_battle, quest_target_search, sealed_pocket
from hengbot.model import Position

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-hold-unseen-1228"
HERE, HOLD = Position(5, 193), angband_finale_battle.HOLD_REASON
CELLS = {HERE, Position(5, 194), Position(6, 194), Position(4, 195), Position(4, 196)}
BOUND = angband_finale_battle.STALEMATE_BOARDS


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


class HoldUnseen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = [row for row in rows("state.jsonl.gz") if row["type"] == "player_turn"]
        cls.sent = rows("decisions.jsonl.gz")

    def replay(self, boards):
        """(the policy, [(key, reason)] of the first ``boards`` boards)."""
        policy, answers = pocket.started(type(self)), []
        for row in self.rows[:boards]:
            board = pocket.parsed(policy, row)
            if not answers:
                pocket.began(policy, board)
            answers.append(pocket.answer(policy, board))
        return policy, answers

    def test_the_record(self):
        held = [row for row in self.sent if row["reason"] == HOLD]
        self.assertGreater(len(held), 20 * BOUND)
        for row in held:
            self.assertEqual((Position(**row["position"]), row["visible_hostiles"]), (HERE, 0))
            battle = row["battle"]
            self.assertEqual((battle["last_seen"], battle["stand"], battle["hurt_holds"],
                              battle["melt_charges"]), (None, None, None, 0))
            self.assertEqual(battle["dropped"][1:], [[6, 99], "no-melt"])
        self.assertEqual(self.sent[-1]["reason"], f"stationary:exhausted:{HOLD}")

    def test_neither_the_lap_nor_the_pocket_answers(self):
        policy, _ = self.replay(1)
        board = policy._with_grid_memory(pocket.parsed(policy, self.rows[1]))
        self.assertTrue(angband_finale_battle.lost(policy, board))
        self.assertTrue(quest_target_search.searching(policy, board))
        routes = quest_target_search._routes(policy, board)
        self.assertEqual(set(routes), CELLS)
        memory = quest_target_search._memory(policy, board)
        self.assertEqual(quest_target_search._draw(policy, board, memory, routes), (HERE,))
        self.assertIsNone(quest_target_search.loop_key(policy, board))
        self.assertIsNone(sealed_pocket.sealed_region(policy, board))
        self.assertIsNone(angband_finale_battle.pocket_key(policy, board, melts_answer=False))

    def test_the_hold_is_counted_and_the_battle_teleports(self):
        policy, answers = self.replay(BOUND)
        self.assertEqual([reason for _, reason in answers],
                         [HOLD] * (BOUND - 1) + [pocket.TELEPORT])
        self.assertEqual(answers[-1][0][0], "r")
        held = getattr(policy, angband_finale_battle.MEMORY)
        self.assertIn("stalemate-unseen", held.escape["rules"])
        self.assertTrue(held.detect_due)      # the full detection where it lands
        self.assertIsNone(held.hurt_holds)    # a new count there

    def test_with_no_teleport_to_read_it_waits(self):
        # DECLARED CONSTRUCTED: no Teleportation scroll carried
        policy, _ = self.replay(BOUND - 1)
        unread = copy.deepcopy(self.rows[BOUND - 1])
        unread["inventory"] = [item for item in unread["inventory"]
                               if (item["tval"], item["sval"]) != (70, 9)]
        board = policy._with_grid_memory(pocket.parsed(policy, unread))
        held = angband_finale_battle.battle(policy, board)
        angband_finale_battle._wait_key(policy, board, held)
        self.assertEqual(policy.last_reason, HOLD)


class TheLapEndsTheCount(unittest.TestCase):
    def test_a_step_of_the_search_starts_the_count_again(self):
        """The search's own steps (the 07:19 record's boards after its flash)."""
        policy, held = pocket.started(type(self)), None
        for row in lap.rows("state.jsonl.gz"):
            if row["type"] != "player_turn" or not lap.FLASHED <= row["turn"] < lap.SEEN:
                continue
            board = pocket.parsed(policy, row)
            if held is None:
                pocket.began(policy, board)
                held = angband_finale_battle.battle(policy, board)
            # DECLARED CONSTRUCTED: one board short of the bound, counted where the player stands
            held.hurt_holds = (board.turn - 2, BOUND - 1, (row["player"]["y"], row["player"]["x"]))
            _key, reason = pocket.answer(policy, board)
            if reason == pocket.LAP:
                break
        self.assertEqual(reason, pocket.LAP)
        self.assertIsNone(held.hurt_holds)


if __name__ == "__main__":
    unittest.main()
