"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-29 07:27-08:37: search laps for an hour.

The third form of 2026-12-27 and 2026-12-28 (tests/test_n1a_550_finale_sealed_pocket_1227_recorded.py,
tests/test_n1a_550_search_lap_1228_recorded.py).  The battle's *Destruction*s left the player on 117
cells at the east end of the 22x198 floor (the lap walked 35 of them), no Stone to Mud charge left,
forgotten ground beside them.
``sealed_region`` read that ground as a way on, and the ping-pong guard, whose escalation was the
other proof of a closed region, sees rounds of at most ten steps: this one is longer.  The lap went
round until Oberon had healed whole.  The proof is the lap itself now (quest_target_search
``closed_by_walking``).

The record: ``fixtures/n1a-550-99f-search-churn-1229`` (the boards from the flash at (9,175) on, and
the keys and reasons of their decisions).  DECLARED: the policy is the town arrival's of
``n1a-550-finale-requirement-1227`` with the finale's preparation marked done; the battle starts in
its battle phase on the first board; the replay is open-loop: the recorded walk goes on whatever the
replay answers, so it is stopped at the first answer that is not the search's."""
import copy
import gzip
import json
import unittest
from pathlib import Path

from hengbot import (
    angband_finale_battle, monster_memory, pingpong_guard, quest_target_search, realm_spells,
    sealed_pocket,
)
from hengbot.model import Position
import test_n1a_550_finale_sealed_pocket_1227_recorded as sealed_record

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-99f-search-churn-1229"
LAP, OPENED, TELEPORT = sealed_record.LAP, sealed_record.OPENED, sealed_record.TELEPORT


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


class LongRound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sent = rows("decisions.jsonl.gz")
        cls.policy, cls.answers = sealed_record.started(cls), []
        for row in rows("state.jsonl.gz"):
            if row["type"] == "spell_list":
                realm_spells.observe_list(cls.policy, row)
                continue
            before = copy.deepcopy(cls.policy) if len(cls.answers) % 40 == 0 else None
            if before is not None:
                kept, since = before, []
            since.append(row)
            board = sealed_record.parsed(cls.policy, row)
            if not cls.answers:
                sealed_record.began(cls.policy, board)
                kept, since = copy.deepcopy(cls.policy), [row]
            cls.answers.append((board, *sealed_record.answer(cls.policy, board)))
            if not cls.answers[-1][2].startswith("quest-search:"):
                break
        # The policy just before the board that closed the region.
        for row in since[:-1]:
            sealed_record.answer(kept, sealed_record.parsed(kept, row))
        cls.before, cls.closing = kept, since[-1]

    def at_the_close(self, change=None):
        policy, row = copy.deepcopy(self.before), copy.deepcopy(self.closing)
        if change is not None:
            change(row)
        return policy, sealed_record.parsed(policy, row)

    def test_the_record(self):
        """Only laps and detections, over a few cells, in rounds the ping-pong guard does not see."""
        later = [row for row in self.sent if row["turn"] > 25514941]
        self.assertGreater(len(later), 200)
        self.assertEqual({row["reason"] for row in later}, {LAP, "quest-search:detect"})
        self.assertEqual({row["pingpong"] for row in later}, {None})
        cells = {(row["position"]["y"], row["position"]["x"]) for row in later}
        self.assertEqual(len(cells), 35)

    def test_a_whole_lap_without_the_target_opens_the_region(self):
        board, key, reason = self.answers[-1]
        self.assertEqual((key, reason), OPENED)
        self.assertLess(board.turn, self.sent[-1]["turn"])
        self.assertTrue(all(each[2].startswith("quest-search:") for each in self.answers[:-1]))
        shown = self.policy._with_grid_memory(board)
        self.assertIsNone(sealed_pocket.sealed_region(self.policy, shown))
        self.assertEqual(sealed_pocket.melt_charges(self.policy, shown), 0)
        self.assertGreater(quest_target_search._memory(self.policy, board).unreached, 0)

    def test_a_failed_cast_is_cast_again_and_the_flash_ends_it(self):
        policy, board = self.at_the_close()
        self.assertEqual(sealed_record.answer(policy, board), OPENED)
        # DECLARED CONSTRUCTED: the next board's messages
        def after(messages):
            asked = copy.deepcopy(policy)
            row = copy.deepcopy(self.closing)
            row["turn"], row["messages"] = row["turn"] + 2, messages
            return asked, sealed_record.parsed(asked, row)
        self.assertEqual(sealed_record.answer(*after(["呪文をうまく唱えられなかった！"])), OPENED)
        asked, flashed = after(["燃えるような閃光が発生した！"])
        self.assertNotEqual(sealed_record.answer(asked, flashed)[1], OPENED[1])
        self.assertFalse(quest_target_search.closed_by_walking(asked, flashed))

    def test_with_no_destruction_usable_the_battle_teleports(self):
        # DECLARED CONSTRUCTED: the MP and the staves of *Destruction*
        def bare(row):
            row["player"]["mp"] = 0
            row["inventory"] = [item for item in row["inventory"] if "*破壊*の杖" not in item["name"]]
        policy, board = self.at_the_close(bare)
        key, reason = sealed_record.answer(policy, board)
        self.assertEqual((key[0], reason), ("r", TELEPORT))
        self.assertIn("sealed-pocket", angband_finale_battle.battle(policy, board).escape["rules"])

    def test_off_the_ground_walked_it_ends(self):
        board = self.answers[-1][0]
        self.assertTrue(quest_target_search.closed_by_walking(self.policy, board))
        # DECLARED CONSTRUCTED: the next board's player cell (where a teleport landed that day)
        row = copy.deepcopy(self.closing)
        row["turn"], row["player"]["y"], row["player"]["x"] = row["turn"] + 2, 11, 64
        away = sealed_record.parsed(self.policy, row)
        self.assertFalse(quest_target_search.closed_by_walking(self.policy, away))

    def test_a_lap_that_can_cover_the_floor_goes_round(self):
        """Nothing out of the walk's reach: the lap is drawn again (``finale_swept`` ends it)."""
        policy, board = self.at_the_close()
        quest_target_search._memory(policy, board).unreached = 0  # DECLARED CONSTRUCTED
        self.assertNotEqual(sealed_record.answer(policy, board)[1], OPENED[1])


if __name__ == "__main__":
    unittest.main()
