"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 100F, 2026-12-29 19:58-20:02: 22 of the battle's
35 teleports were for the Serpent of Chaos within 2 cells, for 25 casts in the whole battle.

Coordinator 2026-12-29: in the Mana Storm battle that distance alone is no reason to teleport while
the cast is available (angband_finale_battle ``_storm_stays_near``); every other leave is unchanged.

The record: ``fixtures/n1a-550-storm-too-close-1229``, the 22 boards with the Serpent within 2 cells
and the last spell list before them (the live ring's ``snapshots-20261229-201409-0667c4.jsonl.gz``).
DECLARED: the policy is that of test_n1a_550_finale_sealed_pocket_1227_recorded; a new one for each
board, in the battle's phase, hasted."""
import copy
import gzip
import json
import unittest
from pathlib import Path
from unittest import mock

import tests.test_n1a_550_finale_sealed_pocket_1227_recorded as pocket
from hengbot import angband_finale, angband_finale_battle as battle
from hengbot import finale_style, realm_spells, spell_finale

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-storm-too-close-1229" / "state.jsonl.gz"
SERPENT = 862  # MonraceDefinitions.jsonc
# In view with the MP of a cast; the record teleported on each.
CASTS = (26499496, 26500005, 26500137, 26500207, 26501168, 26501661, 26502297, 26502401)
NO_LINE = (26499282, 26499881, 26500376, 26500663, 26501541, 26501787)  # behind rock
RECALLING = 26503374
RESTORE_MANA = tuple(angband_finale.RESTORE_MANA)  # (tval, sval)


class StormTooClose(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(RECORD, "rt", encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream]
        cls.spells = [row for row in rows if row["type"] == "spell_list"]
        cls.rows = {row["turn"]: row for row in rows if row["type"] == "player_turn"}

    def started(self, turn, change=None):
        policy = pocket.started(type(self))
        for row in self.spells:
            realm_spells.observe_list(policy, row)
        row = copy.deepcopy(self.rows[turn])
        if change is not None:
            change(row)
        board = pocket.parsed(policy, row)
        pocket.began(policy, board)
        return policy, board

    def answer(self, turn, change=None):
        policy, board = self.started(turn, change)
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            return pocket.answer(policy, board)

    def test_the_record(self):
        self.assertEqual(len(self.rows), 22)
        for turn, row in self.rows.items():
            here = row["player"]
            near = [m for m in (*row["visible_monsters"], *row["detected_monsters"])
                    if m["race_id"] == SERPENT
                    and max(abs(m["y"] - here["y"]), abs(m["x"] - here["x"])) <= battle.TELEPORT_WITHIN]
            self.assertTrue(near, turn)

    def test_the_cast_in_the_teleports_place(self):
        for turn in CASTS:
            with self.subTest(turn=turn):
                key, reason = self.answer(turn)
                self.assertEqual(reason, spell_finale.STORM_REASON)
                self.assertTrue(key.startswith("mcf@"), key)

    def test_the_cast_before_the_sweep(self):
        """DECLARED CONSTRUCTED: the arrival's sweep not ended yet."""
        policy, board = self.started(26501661)
        battle.battle(policy, board).phase = battle.SWEEP
        with mock.patch("hengbot.haste_read.hasted", return_value=True):
            self.assertEqual(pocket.answer(policy, board)[1], spell_finale.STORM_REASON)

    def test_no_line_still_teleports(self):
        for turn in NO_LINE:
            with self.subTest(turn=turn):
                self.assertEqual(self.answer(turn)[1], battle.TELEPORT_REASON)

    def test_the_other_leaves_stay_in_front(self):
        """DECLARED CONSTRUCTED on 26501661 (the Serpent adjacent, HP 1132, MP 322): the MP below a
        cast, the 即死 board, a hit below 800, a summon.  The recorded recall's countdown too."""
        turn = 26501661

        def dry(row):  # DECLARED CONSTRUCTED: the MP, and no Restore Mana in the pack
            row["player"]["mp"] = 10
            row["inventory"] = [item for item in row["inventory"]
                                if (item.get("tval"), item.get("sval")) != RESTORE_MANA]
        # No stay there: the leave for want of a cast (``spell_out``) reads Word of Recall.
        self.assertEqual(self.answer(turn, dry)[1], battle.RECALL_REASON)
        with mock.patch("hengbot.deep_teleport.instant_death_in_fire", return_value=True):
            self.assertEqual(self.answer(turn)[1], battle.TELEPORT_REASON)
        self.assertEqual(self.answer(RECALLING)[1], battle.TELEPORT_REASON)
        for field, hp in (("hit_below", 700), ("summoned", 1132)):
            def lower(row):  # DECLARED CONSTRUCTED: the HP
                row["player"]["hp"] = hp
            policy, board = self.started(turn, lower)
            held = battle.battle(policy, board)
            setattr(held, field, True)
            with mock.patch.object(battle, "_observe"), \
                    mock.patch("hengbot.haste_read.hasted", return_value=True):
                battle.key(policy, board)
            self.assertEqual(policy.last_reason, battle.TELEPORT_REASON, field)

    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the recorded board's MP lowered below a cast
    def test_the_restore_mana_in_the_teleports_place(self):
        """DECLARED CONSTRUCTED on 26501661 (the Serpent adjacent, the Restore Mana of the record in
        the pack): the MP below a cast.  Coordinator 2026-12-30: the quaff there, not the
        teleport for the distance alone (n1-a life-550 100F 12:30-12:32, 15 such teleports)."""
        def dry(row):  # DECLARED CONSTRUCTED: the MP
            row["player"]["mp"] = 10
        self.assertTrue(any((item.get("tval"), item.get("sval")) == RESTORE_MANA
                            for item in self.rows[26501661]["inventory"]))
        self.assertEqual(self.answer(26501661, dry)[1], battle.RESTORE_MANA_REASON)

    def test_the_device_battle_is_unchanged(self):
        policy, board = self.started(26501661)
        target = battle.target_monster(board)
        self.assertTrue(battle._storm_stays_near(policy, board, target))
        with mock.patch.object(finale_style, "finale_style", return_value=finale_style.DEVICE):
            self.assertFalse(battle._storm_stays_near(policy, board, target))


if __name__ == "__main__":
    unittest.main()
