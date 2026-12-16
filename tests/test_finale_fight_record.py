"""finale_fight_record: one line per 99F/100F fight (supervisor 2026-12-05, melee finale S0).

Record only: the fight opens on the finale floor whose quest is still taken, counts the HP lost
per player turn, the potions, the summons, the uses and the target's health-bar steps, and closes
on the kill, on leaving the floor (the battle's recall cases named) and on the death; the open
fight survives a restart through the life summary.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import angband_finale, finale_fight_record, life_records
from hengbot.model import (
    DUNGEON_ANGBAND, InventoryItem, MonsterState, PlayerState, Position, QuestState, Snapshot,
    SV_POTION_STAR_HEALING, SV_SCROLL_TELEPORT, TVAL_FOOD, TVAL_POTION, TVAL_SCROLL,
)

OBERON = 860


def potion(count, sval=SV_POTION_STAR_HEALING, tval=TVAL_POTION, slot="a"):
    return InventoryItem(slot=slot, name="potion", count=count, tval=tval, sval=sval,
                         aware=True, known=True)


def board(*, depth=99, floor=7, turn=1000, hp=1100, star=10, teleport=5, oberon_hp=None,
          messages=(), quest_status=1, stat_use=(), drained=(), extra=()):
    player = PlayerState(position=Position(5, 5), hp=hp, max_hp=1129, mp=0, max_mp=0,
                         level=50, exp=0, gold=0, stat_use=tuple(stat_use),
                         drained_stats=tuple(drained))
    monsters = []
    if oberon_hp is not None:
        monsters.append(MonsterState(index=1, position=Position(5, 6), hp=oberon_hp,
                                     max_hp=10989, distance=1, friendly=False, pet=False,
                                     race_id=OBERON, name="Oberon"))
    in_town = depth == 0
    return Snapshot(
        player=player, grids={}, visible_monsters=monsters, turn=turn,
        floor_key=(0 if in_town else DUNGEON_ANGBAND, depth, 0 if in_town else floor),
        town_flag=in_town, messages=tuple(messages),
        inventory=[potion(star), potion(teleport, SV_SCROLL_TELEPORT, TVAL_SCROLL, "b"), *extra],
        quests={8: QuestState(id=8, status=quest_status)})


class FinaleFightRecordTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.policy = SimpleNamespace(last_reason=None)
        self.policy._life_summary_path = Path(self.scratch.name) / life_records.SUMMARY_FILE

    def tearDown(self):
        self.scratch.cleanup()

    def observe(self, snapshot, reason="angband-finale:hold", key=";"):
        life_records.observe(self.policy, snapshot, key, reason, None, 0.0, 10_000)

    def lines(self):
        path = Path(self.scratch.name) / finale_fight_record.FILE
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def test_the_targets_are_the_finale_table(self):
        self.assertEqual(finale_fight_record.TARGETS, angband_finale.FINALE)
        self.assertEqual(finale_fight_record.DONE_STATUSES, angband_finale.DONE_STATUSES)

    def test_a_fight_to_the_kill(self):
        self.observe(board(turn=1000, hp=1129, oberon_hp=10989))
        self.observe(board(turn=1010, hp=900, oberon_hp=9000,
                           messages=("『オベロン』が魔法で手下を召喚した。",)))
        self.observe(board(turn=1020, hp=1129, star=9, oberon_hp=5000),
                     reason="angband-finale:star-healing")
        self.observe(board(turn=1030, hp=700, star=9, teleport=4, oberon_hp=600))
        self.observe(board(turn=1040, hp=700, star=9, teleport=4, quest_status=2))
        [line] = self.lines()
        self.assertEqual(line["abort"], "killed")
        self.assertEqual((line["depth"], line["target"], line["quest"]), (99, OBERON, 8))
        self.assertEqual(line["game_turns"], 40)
        self.assertEqual(line["player_turns"], 4)
        self.assertEqual(line["damage_per_player_turn"],
                         {"mean": round((229 + 0 + 429 + 0) / 4, 1), "p95": 429, "max": 429,
                          "turns": 4})
        self.assertEqual(line["potions"], {"star_healing": 1, "healing": 0, "life": 0})
        self.assertEqual(line["summons"], 1)
        self.assertEqual(line["uses"]["teleport"], 1)
        self.assertEqual([step for _turn, step in line["target_hp"]], [10, 9, 5, 1])

    def test_powered_rockets_fired_and_failed(self):
        """Coordinator 2026-12-16 (finale-int-gate-1216): the powered Rockets cast (the key of
        Powerful Activation of the absorbed wand 29) and the ones the next fresh board shows failed
        (cmd-magiceat.cpp:503); another powered key (UA3, the staff list) counts nothing."""
        from hengbot import me_powerful_activation
        self.assertEqual(finale_fight_record.ROCKET_KEY,
                         me_powerful_activation.racial_key("wand", 29))
        powered = "ranged:magic-eater-powerful"
        self.observe(board(turn=1000, oberon_hp=10989), reason=powered, key="UB3@5,6")
        self.observe(board(turn=1010, oberon_hp=10439), reason=powered, key="UB3@5,6")
        self.observe(board(turn=1020, oberon_hp=10439, messages=("呪文をうまく唱えられなかった！",)),
                     reason=powered, key="UB3@5,6")
        self.observe(board(turn=1030, oberon_hp=9889), key="UA3")
        self.observe(board(turn=1040, quest_status=2))
        [line] = self.lines()
        self.assertEqual(line["rockets"], {"fired": 3, "failed": 1})

    def test_mana_storms_cast_failed_and_restore_mana(self):
        """Coordinator 2026-12-16 (chaos-finale-battle-1216, part 6): ``spells`` counts the Mana
        Storms (the battle's reason), the ones the next fresh board shows failed (cmd-spell.cpp:1078)
        and the Potions of Restore Mana drunk; ``max_mp`` is the opening board's; the fields the
        ledger reads (``rockets``) stay."""
        from dataclasses import replace
        from hengbot.model import SV_POTION_RESTORE_MANA
        storm = "angband-finale:mana-storm"

        def mana(count):
            return (potion(count, SV_POTION_RESTORE_MANA, slot="c"),)

        opening = board(turn=1000, oberon_hp=10989, extra=mana(10))
        self.observe(replace(opening, player=replace(opening.player, mp=420, max_mp=420)),
                     reason=storm, key="mcf@5,6")
        self.observe(board(turn=1010, oberon_hp=10000, extra=mana(10)), reason=storm, key="mcf@5,6")
        self.observe(board(turn=1020, oberon_hp=10000, extra=mana(10),
                           messages=("呪文をうまく唱えられなかった！",)),
                     reason="angband-finale:restore-mana", key="qc")
        self.observe(board(turn=1030, oberon_hp=10000, extra=mana(9)), reason=storm, key="mcf@5,6")
        self.observe(board(turn=1040, quest_status=2, extra=mana(9)))
        [line] = self.lines()
        self.assertEqual(line["spells"], {"cast": 3, "failed": 1, "restore_mana": 1})
        self.assertEqual(line["max_mp"], 420)
        self.assertEqual(line["rockets"], {"fired": 0, "failed": 0})

    def test_the_figures_at_the_start(self):
        """Coordinator 2026-12-16 (the owner's 「決戦及び準備時間がどう変化するかは記録すること」): the
        displayed INT and CON as the gate reads them, the permanent speed and the Rockets'
        success on the board the fight opens on; null where the board gives none."""
        from dataclasses import replace
        opening = board(turn=1000, oberon_hp=10989)
        player = replace(opening.player, class_id=16, personality_id=1, speed=135,
                         stat_top=(208, 138, 164, 198, 218, 104),
                         stat_use=(208, 138, 164, 198, 218, 104),
                         stat_index=(34, 27, 29, 33, 35, 23))
        self.observe(replace(opening, player=player))
        self.observe(board(turn=1010, quest_status=2))
        [line] = self.lines()
        self.assertEqual((line["int"], line["con"], line["speed"], line["rocket_success"]),
                         (138, 218, 135, 85))
        self.assertEqual(line["rockets"], {"fired": 0, "failed": 0})

    def test_unread_figures_are_null(self):
        self.observe(board(turn=1000, oberon_hp=10989))
        self.observe(board(turn=1010, quest_status=2))
        [line] = self.lines()
        self.assertIsNone(line["int"])
        self.assertIsNone(line["con"])
        self.assertIsNone(line["rocket_success"])

    def test_stat_drains_and_restores_are_counted(self):
        """Coordinator 2026-12-05: the drains (a drained stat below the previous board) and the
        restores used, to re-measure the S3 table's mushrooms."""
        top = (208, 188, 198, 218, 248, 178)
        mushroom = lambda count: potion(count, sval=19, tval=TVAL_FOOD, slot="c")  # noqa: E731
        self.observe(board(turn=1000, oberon_hp=10989, stat_use=top, extra=[mushroom(3)]))
        self.observe(board(turn=1010, oberon_hp=10989, stat_use=(202, 188, 198, 212, 248, 172),
                           drained=("str", "dex", "chr"), extra=[mushroom(3)]))
        self.observe(board(turn=1020, oberon_hp=10989, stat_use=top, extra=[mushroom(2)]))
        # A stat falling without the drained mark (gear taken off) is no drain.
        self.observe(board(turn=1030, oberon_hp=10989, stat_use=(200, 188, 198, 218, 248, 178),
                           extra=[mushroom(2)]))
        self.observe(board(turn=1040, quest_status=2, stat_use=top, extra=[mushroom(2)]))
        [line] = self.lines()
        self.assertEqual(line["stat_drains"], 1)
        self.assertEqual(line["restores"]["mushroom"], 1)
        self.assertEqual(sum(line["restores"].values()), 1)

    def test_a_recall_names_the_battle_cases(self):
        from hengbot import angband_finale_battle
        self.observe(board(turn=1000, oberon_hp=10989))
        held = angband_finale_battle.Battle(floor=(DUNGEON_ANGBAND, 99, 7))
        held.recall_why = ("teleports-out",)
        setattr(self.policy, angband_finale_battle.MEMORY, held)
        self.observe(board(turn=1010, oberon_hp=10989), reason="angband-finale:recall")
        self.observe(board(depth=0, turn=2000))
        [line] = self.lines()
        self.assertEqual(line["abort"], "recall:teleports-out")

    def test_leaving_without_a_recall_names_the_last_reason(self):
        self.observe(board(turn=1000, oberon_hp=10989))
        self.observe(board(turn=1010), reason="stairs:descend")
        self.observe(board(depth=98, turn=1020))
        [line] = self.lines()
        self.assertEqual(line["abort"], "left-floor:stairs:descend")

    def test_no_fight_on_a_floor_whose_quest_is_done(self):
        self.observe(board(turn=1000, quest_status=2))
        self.observe(board(depth=0, turn=2000))
        self.assertEqual(self.lines(), [])
        self.assertIsNone(life_records.state(self.policy).finale.open)

    def test_the_open_fight_survives_a_restart(self):
        self.observe(board(turn=1000, hp=1129, oberon_hp=10989))
        self.observe(board(turn=1010, hp=1000, oberon_hp=10989))
        life_records.flush(self.policy)
        restarted = SimpleNamespace(last_reason=None,
                                    _life_summary_path=self.policy._life_summary_path)
        life_records.restore(restarted)
        self.policy = restarted
        self.observe(board(turn=1020, hp=900, oberon_hp=10989))
        self.observe(board(depth=0, turn=2000))
        [line] = self.lines()
        self.assertEqual(line["player_turns"], 2)
        self.assertEqual(line["damage_per_player_turn"]["max"], 129)

    def test_the_death_closes_the_fight(self):
        self.observe(board(turn=1000, oberon_hp=10989))
        dead = board(turn=1010, hp=0, oberon_hp=10989)
        life_records.write_end(self.policy, dead, "death", 0.0)
        [line] = self.lines()
        self.assertEqual(line["abort"], "death")
        self.assertEqual(line["hp_end"], 0)

    def test_health_steps_follow_the_game_bar(self):
        cases = {(10989, 10989): 10, (9900, 10989): 10, (9890, 10989): 9, (9000, 10989): 9, (1000, 10989): 1,
                 (500, 10989): 1, (0, 10989): 0}
        for (hp, max_hp), step in cases.items():
            with self.subTest(hp=hp):
                self.assertEqual(finale_fight_record.health_step(hp, max_hp), step)


if __name__ == "__main__":
    unittest.main()
