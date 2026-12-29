"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-28 07:19:12-07:19:23, loop-detected.

The same form as 2026-12-27 (tests/test_n1a_550_finale_sealed_pocket_1227_recorded.py), after its
fix.  The battle's *Destruction* at (3,43) left eight floor cells the search lap walked and a ninth,
(8,43), beside grids the flash had forgotten: not sealed by the map's walls, so ``pocket_key`` was
silent.  The ping-pong guard saw the round (25209294) and escalated it (25209334, 25209370); its
livelock leave answered nothing, for the lap's own step had taken the exhausted mark off, and the
lap walked on until the loop detector stopped the run.  Coordinator 2026-12-28: decision A
(the ordinary *Destruction* at the player, else the battle's Teleportation) answers a region the
search has proved closed by walking, too.  2026-12-29: the proof is one whole lap (quest_target_search
``closed_by_walking``), no longer the guard's escalation, so the answer comes before 25209334.

The record: ``fixtures/n1a-550-search-lap-1228`` (every board of the capture, and the keys, reasons
and guard events of its decisions).  DECLARED: the policy is the town arrival's of
``n1a-550-finale-requirement-1227`` with the finale's preparation marked done; the battle starts in
its battle phase on the first board; the recorded key and reason are what each board before the
closing one sent (the replayed lap, without the floor's earlier map, may draw other stops)."""
import copy
import gzip
import json
import unittest
from pathlib import Path

from hengbot import (
    angband_finale_battle, destroyed_ground, pingpong_guard, quest_target_search, realm_spells,
    sealed_pocket,
)
from hengbot.model import Position
import test_n1a_550_finale_sealed_pocket_1227_recorded as sealed_record

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-search-lap-1228"
CELLS = {Position(3, 43), Position(4, 43), Position(4, 44), Position(4, 45), Position(5, 46)}
FLASHED, SEEN, ESCALATED, LAST = 25209247, 25209294, 25209334, 25209386
LAP, LANDED = sealed_record.LAP, "燃えるような閃光が発生した！"
OPENED, TELEPORT = sealed_record.OPENED, sealed_record.TELEPORT


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


class ClosedByWalking(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        boards = rows("state.jsonl.gz")
        cls.sent = {}
        for row in rows("decisions.jsonl.gz"):
            cls.sent.setdefault(row["turn"], row)
        cls.rows = {row["turn"]: row for row in boards if row["type"] == "player_turn"}
        cls.policy, cls.answers, began = sealed_record.started(cls), {}, False
        for row in boards:
            if row["type"] == "spell_list":
                realm_spells.observe_list(cls.policy, row)
            elif row["type"] == "player_turn" and row["turn"] < ESCALATED:
                before = copy.deepcopy(cls.policy) if row["turn"] > FLASHED else cls.policy
                board = sealed_record.parsed(cls.policy, row)
                if not began:
                    sealed_record.began(cls.policy, board)
                    began = True
                cls.answers[board.turn] = sealed_record.answer(cls.policy, board)
                # DECLARED: what the record sent on this board is what was sent.
                sent = cls.sent.get(board.turn)
                cls.before = before
                if sent is not None and sent["key"]:
                    cls.policy.last_reason = sent["reason"]
                    pingpong_guard.note_emitted(cls.policy, board, sent["key"])
                if cls.answers[board.turn] == OPENED:
                    cls.closing = row
                    break

    def at_the_close(self, change=None):
        """(a copy of the policy before the board that closed the region, that board)."""
        policy, row = copy.deepcopy(self.before), copy.deepcopy(self.closing)
        if change is not None:
            change(row)
        return policy, sealed_record.parsed(policy, row)

    def next_board(self, policy, messages):
        """DECLARED CONSTRUCTED: the closing board again, two turns on, showing ``messages``."""
        row = copy.deepcopy(self.closing)
        row["turn"], row["messages"] = row["turn"] + 2, messages
        return sealed_record.parsed(policy, row)

    def test_the_record(self):
        lap = [row for turn, row in self.sent.items() if SEEN < turn <= LAST]
        self.assertEqual({row["reason"] for row in lap}, {LAP})
        self.assertEqual({Position(**row["position"]) for row in lap}, CELLS)
        events = {turn: row["pingpong"].split(":")[0] for turn, row in self.sent.items()
                  if row["pingpong"]}
        self.assertEqual(events, {SEEN: "pingpong", ESCALATED: "pingpong-escalate",
                                  25209370: "pingpong-escalate"})

    def test_the_region_is_open_only_to_destroyed_ground(self):
        policy, board = self.at_the_close()
        board = policy._with_grid_memory(board)
        self.assertIsNone(sealed_pocket.sealed_region(policy, board))
        self.assertEqual(sealed_pocket.melt_charges(policy, board), 0)
        unknown = {(cell.y, cell.x) for here in (*CELLS, Position(8, 43))
                   for cell in sealed_pocket._neighbours(here) if board.grid_at(cell) is None}
        self.assertEqual(unknown, {(8, 44), (9, 42), (9, 43)})
        self.assertLessEqual(unknown, destroyed_ground.cells(policy, board))

    def test_the_first_whole_round_is_answered_by_the_destruction(self):
        policy, board = self.at_the_close()
        self.assertEqual(sealed_record.answer(policy, board), OPENED)

    def test_nothing_is_cast_on_the_flash_board(self):
        """Its region ends at forgotten ground on every side; only a lap walked whole closes one."""
        self.assertNotEqual(self.answers[FLASHED], OPENED)
        self.assertLess(FLASHED, self.closing["turn"])
        self.assertLess(self.closing["turn"], ESCALATED)

    def test_the_search_makes_no_lap(self):
        """The search's own ask (``_lost_key``, the melee battle's too)."""
        policy, board = self.at_the_close()
        quest_target_search.observe(policy, board)
        board = policy._with_grid_memory(board)
        self.assertIsNone(quest_target_search.loop_key(policy, board))

    def test_a_failed_cast_is_cast_again(self):
        # DECLARED CONSTRUCTED: the next board
        policy, board = self.at_the_close()
        self.assertEqual(sealed_record.answer(policy, board), OPENED)
        failed = self.next_board(policy, ["呪文をうまく唱えられなかった！"])
        self.assertEqual(sealed_record.answer(policy, failed), OPENED)

    def test_the_flash_ends_it(self):
        # DECLARED CONSTRUCTED: the next board (the same walls; the flash alone is read)
        policy, board = self.at_the_close()
        self.assertEqual(sealed_record.answer(policy, board), OPENED)
        flashed = self.next_board(policy, [LANDED])
        self.assertNotEqual(sealed_record.answer(policy, flashed)[1], OPENED[1])
        self.assertFalse(quest_target_search.closed_by_walking(policy, flashed))

    def test_off_the_rounds_cells_it_ends(self):
        # DECLARED CONSTRUCTED: the next board's player cell
        policy, board = self.at_the_close()
        self.assertEqual(sealed_record.answer(policy, board), OPENED)
        self.assertTrue(quest_target_search.closed_by_walking(policy, board))
        row = copy.deepcopy(self.closing)
        row["turn"], row["player"]["y"], row["player"]["x"] = row["turn"] + 2, 12, 60
        away = sealed_record.parsed(policy, row)
        self.assertFalse(quest_target_search.closed_by_walking(policy, away))

    def test_with_no_destruction_usable_the_battle_teleports(self):
        # DECLARED CONSTRUCTED: the MP and the staves of *Destruction*
        def bare(row):
            row["player"]["mp"] = 0
            row["inventory"] = [item for item in row["inventory"] if "*破壊*の杖" not in item["name"]]
        policy, board = self.at_the_close(bare)
        key, reason = sealed_record.answer(policy, board)
        self.assertEqual((key[0], reason), ("r", TELEPORT))
        self.assertIn("sealed-pocket", angband_finale_battle.battle(policy, board).escape["rules"])

    def test_the_target_shown_is_the_battles(self):
        # DECLARED CONSTRUCTED: Oberon shown, by the 2026-12-27 record's row, 19 cells away
        def shown(row):
            source = next(each for each in sealed_record.rows("state.jsonl.gz")
                          if each["type"] == "player_turn" and any(
                              monster["race_id"] == sealed_record.OBERON
                              for monster in each["detected_monsters"]))
            oberon = copy.deepcopy(next(monster for monster in source["detected_monsters"]
                                        if monster["race_id"] == sealed_record.OBERON))
            oberon["y"], oberon["x"] = row["player"]["y"], row["player"]["x"] + 19
            row["detected_monsters"] = [oberon]
        policy, board = self.at_the_close(shown)
        self.assertIsNotNone(angband_finale_battle.target_monster(board))
        policy = copy.deepcopy(self.policy)
        self.assertTrue(quest_target_search.closed_by_walking(policy, board))
        board = policy._with_grid_memory(board)
        self.assertIsNone(angband_finale_battle.pocket_key(policy, board))


if __name__ == "__main__":
    unittest.main()
