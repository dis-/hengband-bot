"""The melee finale's readiness, keeps and Black Market answers (supervisor 2026-12-05, melee S2).

Owner 2026-12-05 (verbatim): 「n1-a そろそろ近接戦闘での99F 100Fの戦術を決め、必要なステータスや物資を
逆算する時期」, and on the summons 「仙術の魔法で召喚された敵に対応できないケースは非常に多いが、その場合
どう立ち回るつもりか。基本的にはテレポートで離脱しなければならないはずである。」.  The table is
melee_finale_table (DECISIONS.md rows tagged ``[melee-finale:*]``); the battle loop (stage S4) is
not written, so the readiness is reported and never ready, and nothing lifts the 95F cap.

Recorded: n1-a life-546, tests/fixtures/n1a-546-melee-finale-1205
(tests/extract_n1a_546_melee_finale_1205_fixture.py): the town-arrival checkpoint at game turn
12767104 in Angwil, Rogue level 50, Oberon and the Serpent alive, the Home's census current.
The rows below are its measured counts (pack and Home): *Healing* 0 + 28, Life 0 + 4, Healing
10 + 280, Heroism 14 + 0, Speed 9 + 1836, Teleportation scrolls 15 + 0, *Destruction* scrolls
0 + 39 (and the carried Staffs of *Destruction*' 2 + 1 charges); worn: every ability of the table but resist curse, equipment speed +26, HP 1129.

The character dump of 2026-12-04 (the design note's 「ダンプ」) wore no telepathy, no resist shards
and no resist curse (its 耐破片・耐呪力・テレパシー columns are empty), with speed +28 and HP 1129:
three gates were missing then, one now.

DECLARED CONSTRUCTED: the level-49, Magic-Eater and Serpent-dead variants (dataclasses.replace on
the recorded board), the boards of the no-battle property (the recorded board with the dungeon,
depth and recall depth replaced).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (
    angband_cap, angband_finale, angband_finale_battle, finale_descent, finale_hold, finale_prep,
    finale_style, item_fate, melee_finale,
)
from hengbot import melee_finale_table as table
from hengbot.class_roles import PLAYER_CLASS_MAGIC_EATER
from hengbot.equipment_optimizer import current_loadout, melee_finale_gate_failures, melee_finale_rank
from hengbot.model import DUNGEON_ANGBAND, QuestState
from hengbot.speed_valuation import BASE_SPEED
from hengbot.warrior_optimization import prepare_warrior_optimization
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
GATES = dict((name, flag) for name, flag, _why in table.EQUIPMENT_ABILITIES)
STAR_HEALING, HEROISM, SPEED = (75, 38), (75, 32), (75, 29)


def flags(*missing):
    return frozenset(flag for name, flag in GATES.items() if name not in missing)


class GateTableTest(unittest.TestCase):
    def test_the_dump_and_the_live_board(self):
        rows = [
            # (board, abilities missing, equipment speed, max HP, gates missing)
            ("dump 2026-12-04", ("resist_shard", "resist_curse", "telepathy"), 28, 1129,
             ("resist_shard", "resist_curse", "telepathy")),
            ("live 12767104", ("resist_curse",), 26, 1129, ("resist_curse",)),
            ("slow", (), 24, 1129, (table.SPEED_GATE,)),
            ("frail", (), 25, 1099, (table.HP_GATE,)),
            ("met", (), 25, 1100, ()),
        ]
        for name, missing, speed, max_hp, expected in rows:
            with self.subTest(board=name):
                self.assertEqual(tuple(melee_finale_gate_failures(flags(*missing), BASE_SPEED + speed,
                                                                  max_hp)),
                                 expected)


class N1aReadinessTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.policy, _journal, steps = load(FIXTURE, Path(cls.scratch.name))
        board = steps[0][1]()
        cls.board = cls.policy._with_cached_skill_exp(board)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def setUp(self):
        angband_finale.memory(self.policy).owned_best = None
        angband_finale.memory(self.policy).owned_current = None

    def variant(self, **player):
        return replace(self.board, player=replace(self.board.player, **player))

    def unmet(self, report, side):
        return {name: (row["measured"], row["required"])
                for name, row in report[side].items() if not row["ready"]}

    def test_the_candidate(self):
        self.assertEqual(finale_style.finale_style(self.board), finale_style.MELEE)
        self.assertTrue(melee_finale.candidate(self.board))
        self.assertFalse(melee_finale.candidate(self.variant(level=49)))
        self.assertFalse(melee_finale.candidate(self.variant(class_id=PLAYER_CLASS_MAGIC_EATER)))
        dead = replace(self.board, quests={**self.board.quests,
                                           9: QuestState(id=9, status=4)})
        self.assertFalse(melee_finale.candidate(dead))

    def test_the_rows_of_the_recorded_board(self):
        report = melee_finale.readiness(self.policy, self.board)
        self.assertEqual(report["target"], table.OBERON)
        self.assertEqual(self.unmet(report, "owned"), {"heroism": (14, 15), "teleport": (15, 40)})
        self.assertEqual(self.unmet(report, "serpent"),
                         {"star_healing": (28, 60), "heroism": (14, 30), "teleport": (15, 40)})
        self.assertEqual(self.unmet(report, "carried"), {
            "star_healing": (0, 20), "life": (0, 4), "healing": (10, 20), "speed": (9, 15),
            "heroism": (14, 15), "restore_mana": (0, 5), "teleport": (15, 40),
            "destruction_uses": (3, 12), "stat_restore": (0, 3)})
        self.assertEqual(report["owned"]["star_healing"]["provisional"],
                         table.STAR_HEALING_PROVISIONAL)
        self.assertEqual(report["equipment_worn"]["missing"], ["resist_curse"])
        self.assertEqual(report["equipment_owned"]["judged"], "worn")
        self.assertEqual(report["battle_loop"],
                         {"ready": False, "reason": "melee battle loop not implemented"})
        self.assertFalse(report["ready"])

    def test_the_owned_search_finds_the_resist_curse(self):
        """The read-only search in the melee rank (warrior_optimization reads finale_style):
        the owned 腕力のセスタス {r呪} replaces the worn ★カンベレグ, every gate met."""
        policy, board = self.policy, self.board
        calibration = policy._validated_character_calibration(board)
        live = current_loadout(policy._equipment_catalog.items)
        candidates = policy._collect_equipment_candidates(board, None, calibration, live)
        inputs = policy._equipment_optimizer_inputs(board, candidates, calibration)
        preparation = prepare_warrior_optimization(
            board, candidates.search_catalog, policy._monrace_knowledge,
            **{**inputs, "loadout_report_path": None}, finale=True, cap_lifted=True)
        angband_finale.keep_owned_best(policy, board, preparation)
        report = melee_finale.readiness(policy, board)
        owned = report["equipment_owned"]
        self.assertEqual((owned["judged"], owned["missing"]), ("owned-search", []))
        self.assertIn("r呪", owned["set"]["set"]["pieces"]["arms"])
        self.assertGreaterEqual(owned["set"]["set"]["max_hp"], table.MAX_HP)
        self.assertGreaterEqual(owned["set"]["set"]["speed"], table.EQUIPMENT_SPEED)
        self.assertTrue(melee_finale_rank(preparation.result.best)[0])
        self.assertEqual(report["equipment_worn"]["missing"], ["resist_curse"])
        self.assertFalse(report["ready"])   # the battle loop's row
        # The kept pieces: the set's resist-curse gloves and telepathy amulet; a spare
        # telepathy crown at Home is not the set's.
        pieces = {owned_piece.item.name: owned_piece.item
                  for _slot, owned_piece in preparation.result.best.loadout.slots}
        cestus = next(item for name, item in pieces.items() if "r呪" in name)
        self.assertEqual(melee_finale.gear_keep_reason(policy, board, cestus), "melee-finale-gear")
        crowns = [item for item in policy._home_knowledge_items
                  if "テレパシーの鉄冠" in (item.name or "")]
        for crown in crowns:
            self.assertIsNone(melee_finale.gear_keep_reason(policy, board, crown))

    def test_the_kept_supplies(self):
        home = {(item.tval, item.sval): item for item in self.policy._home_knowledge_items}
        pack = {(item.tval, item.sval): item for item in self.board.inventory}
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, home[STAR_HEALING]))
        self.assertTrue(item_fate.supply_kept(self.policy, self.board, pack[HEROISM]))
        # 1845 Potions of Speed: the Home's 1836 stack is beyond the table's 30.
        self.assertFalse(melee_finale.kept_supply(self.policy, self.board, home[SPEED]))
        self.assertFalse(melee_finale.kept_supply(self.policy, self.variant(level=49),
                                                  home[STAR_HEALING]))

    def test_the_black_market_star_healing(self):
        """The *Healing* row is owed up to the Serpent's 60: 32 short of the owned 28.  The
        hold (supervisor 2026-12-05): the style is not played on this board, so the purchase's
        shortage is 0 (was 32 before the hold) and the row is listed as held."""
        self.assertEqual(melee_finale.owed(self.policy, self.board, STAR_HEALING), 32)
        self.assertEqual(angband_finale.shortage(self.policy, self.board, STAR_HEALING), 0)
        self.assertIn("star_healing",
                      melee_finale.readiness(self.policy, self.board)["held_purchases"])
        self.assertAlmostEqual(angband_finale.owned_share(self.policy, self.board, STAR_HEALING),
                               28 / 60)
        # Stage S3: every table row is owed to its Serpent count (the Heroism 30 - 14).
        self.assertEqual(melee_finale.owed(self.policy, self.board, HEROISM), 16)
        self.assertEqual(melee_finale.owed(self.policy, self.variant(level=49), STAR_HEALING), 0)

    def test_no_melee_board_reaches_the_battle(self):
        """Property: on every Angband depth 95-100 with a recall depth 95-100, in the dungeon
        and in town, a melee candidate's observed boards never prepare, lift the 95F cap,
        take a finale battle or descent key, or hold the relay floor."""
        policy = self.policy
        for recall in range(95, 101):
            for depth in (0, *range(95, 101)):
                town = depth == 0
                board = replace(self.board, town_flag=town,
                                floor_key=(0, 0, 0) if town else (DUNGEON_ANGBAND, depth, 3),
                                dungeon_recall_depths={**(self.board.dungeon_recall_depths or {}),
                                                       DUNGEON_ANGBAND: recall})
                with self.subTest(recall=recall, depth=depth):
                    angband_finale.observe(policy, board)
                    self.assertFalse(angband_finale.preparing(board))
                    self.assertFalse(finale_prep.lifted(policy))
                    self.assertIsNotNone(angband_cap.cap(DUNGEON_ANGBAND, policy))
                    self.assertLessEqual(angband_cap.cap(DUNGEON_ANGBAND, policy), 95)
                    if not town:
                        self.assertIsNone(angband_finale_battle.key(policy, board))
                        self.assertIsNone(finale_descent.key(policy, board))
                        self.assertFalse(finale_hold.relay_floor(policy, board))
                    report = angband_finale.memory(policy).report
                    if town:
                        self.assertFalse(report["ready"])


if __name__ == "__main__":
    unittest.main()
