"""The walk to a good dropper known by detection (supervisor 2026-12-16, drop_seek).

Owner 2026-12-14 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、無駄な移動を
省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」  Of 271 good
droppers the measurement filter kept and the bots left alive at 80F+, 244 were only ever detected.

Recorded (tests/fixtures/drop-seek-1216/n1b-458-90f-boards.jsonl.gz, server
~/hengbot-soak/n1-b/life-458/jsonlog/snapshots/snapshots-20261216-005926-2dcc90.jsonl.gz lines
2610-2625): n1-b life-458 (Golem Magic-Eater CL50, permanent speed under the +25 row), Angband 90F,
2026-12-16 00:47.  On turn 7154940 the powered all-detect showed 14 monsters, none in view, among
them a sleeping グレート・ロア・ドレイク (race 1202, DROP_GOOD) at (26,6) and グレート・ドラコリスク
(race 1242) at (4,14); the player at (29,44), HP 923/985.  The live answer was ``explore`` '1'
(bot-decisions.jsonl.3, decision 9699), and the floor was left with both alive.

The boards are replayed through ``choose_key`` from the first, completed as the executor would.

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``) are the same life's town checkpoint of turn
  7297643 (2026-12-16 02:18, tests/fixtures/drop-seek-1216/me-device-lists.json.xz): the board's
  own lists were read before the window;
* the skill experience is primed as tests/test_drop_hunt_1128_recorded.py does;
* (b), (c), (e) add a monster or a found item to the recorded board (each says what);
* (d) raises the town return latch (``_returning_to_town``) on one board.

(a), (c), (d), (e) ask drop_seek and hunted_fetch themselves on the detection board (``seek_on``):
since then the approach to *Destruction* on a sensed T1 (threat_tiers ``approach_key``), a rung
above them, answers it first through ``choose_key`` (``destruction-loot:fetch-frontier``).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import lzma
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import drop_hunt, drop_seek, hunted_fetch, threat_tiers
from hengbot.model import MonsterState, Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "drop-seek-1216"
DETECTED = 7154940
TARRASQUE = 838


def _raws():
    with gzip.open(FIXTURE / "n1b-458-90f-boards.jsonl.gz", "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()
                and json.loads(line).get("type") != "power_list"]


class DropSeek1216RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.lists = json.loads(lzma.decompress(
            (FIXTURE / "me-device-lists.json.xz").read_bytes()).decode("utf-8"))
        cls.raws = _raws()

    def replay_to(self, turn):
        """(policy, the raw board of ``turn`` completed as the executor would), every board before
        it decided through ``choose_key``."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.raws[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        self.previous = None
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the executor completion fields (sequence and owner) the live executor adds to each board
        for number, raw in enumerate(self.raws, 1):
            raw = copy.deepcopy(raw)
            if self.previous is not None:
                raw["_completed_operation_sequence"] = number
                raw["_completed_operation_owner"] = self.previous
            if raw["turn"] == turn:
                return policy, raw
            self.decide(policy, raw)
        raise AssertionError(f"board {turn} is not in the fixture")

    def board(self, policy, raw):
        return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))

    def decide(self, policy, raw, board=None):
        board = self.board(policy, raw) if board is None else board
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        self.previous = policy.last_reason if key else None
        if key:
            policy.confirm_key_posted(key)
        return board, key, policy.last_reason

    @staticmethod
    def memory(policy):
        return getattr(policy, drop_seek.MEMORY, None) or {"started": set(), "walking": None}

    def droppers(self, policy, board):
        return {(monster.index, monster.race_id): monster for monster in board.detected_monsters
                if drop_hunt.race_qualifies(policy, board, monster)}

    def test_a_walks_to_the_nearest_detected_dropper_it_would_fight(self):
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        _merged, key = self.seek_on(policy, board)
        self.assertIsNotNone(key)      # live: explore '1'
        self.assertEqual(policy.last_reason, drop_seek.REASON)
        walking = self.memory(policy)["walking"]
        droppers = self.droppers(policy, board)
        self.assertIn(walking, droppers)
        target = droppers[walking]
        self.assertTrue(target.asleep)
        self.assertNotIn(target.index, {monster.index for monster in board.visible_monsters})
        # the nearest of the droppers drop_hunt would fight with their company
        fit = [monster for monster in droppers.values() if drop_hunt.fight_holds(
            policy, board, monster, drop_seek._company(policy, board, monster))]
        here = board.player.position
        self.assertEqual(target, min(fit, key=lambda monster: game_distance(here, monster.position)))
        self.assertEqual(self.memory(policy)["started"], {walking})

    def test_b_an_awake_t1_in_line_refuses_the_walk(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: an awake 『タラスク』 in view 4 cells off, read T1
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        here = board.player.position
        tarrasque = MonsterState(index=900, position=Position(here.y, here.x - 4), hp=8500,
                                 max_hp=8500, distance=4, friendly=False, pet=False, speed=120,
                                 asleep=False, name="『タラスク』", race_id=TARRASQUE, level=84)
        board = replace(board, visible_monsters=[*board.visible_monsters, tarrasque])
        # DECLARED CONSTRUCTED: this Magic-Eater's absorbed powers read every monster beatable
        # alone on the board (none is T1), so the added one is read T1 here.
        alone_t1 = threat_tiers.alone_t1
        with mock.patch.object(threat_tiers, "alone_t1", side_effect=lambda policy_, board_, monster,
                               **kw: monster.index == 900 or alone_t1(policy_, board_, monster, **kw)):
            merged = policy._with_grid_memory(board)
            self.assertEqual(hunted_fetch.step_refusal(policy, merged, [tarrasque]), "t1-in-fire")
            _board, _key, reason = self.decide(policy, raw, board)
        self.assertNotEqual(reason, drop_seek.REASON)
        self.assertEqual(self.memory(policy)["started"], set())

    def test_c_a_monster_at_the_fighting_place_fails_the_projection(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: a second sleeping グレート・ロア・ドレイク beside the first
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        drake = next(monster for monster in board.detected_monsters if monster.race_id == 1202)
        twin = replace(drake, index=901, position=Position(drake.position.y + 1,
                                                           drake.position.x + 1))
        board = replace(board, detected_monsters=[*board.detected_monsters, twin])
        self.assertTrue(drop_hunt.fight_holds(policy, board, drake))   # alone it is fought
        self.seek_on(policy, board)
        memory = self.memory(policy)
        self.assertIs(memory["verdicts"][(drake.index, drake.race_id)][3], False)
        self.assertNotIn(memory["walking"], {(drake.index, 1202), (twin.index, 1202)})

    def test_d_an_abandoned_dropper_is_not_walked_to_again_on_the_visit(self):
        policy, raw = self.replay_to(DETECTED)
        self.seek_on(policy, self.board(policy, raw))
        first = self.memory(policy)["walking"]
        self.assertIsNotNone(first)
        later = [raw for raw in self.raws if raw["turn"] > DETECTED]
        # DECLARED CONSTRUCTED: a town return latched on the next board ends the walk.
        policy._returning_to_town = True
        board = self.board(policy, later[0])
        merged = policy._with_grid_memory(board)
        policy._build_grid_index(merged)
        drop_seek.seek_observe(policy, merged)
        self.assertIsNone(drop_seek.seek_key(policy, merged))
        memory = self.memory(policy)
        self.assertEqual(memory["ended"][first], "returning")
        self.assertEqual(memory["why"], {"returning": 1})
        policy._returning_to_town = False
        for raw_next in later[1:]:
            board = self.board(policy, raw_next)
            merged = policy._with_grid_memory(board)
            policy._build_grid_index(merged)
            drop_seek.seek_observe(policy, merged)
            drop_seek.seek_key(policy, merged)
            self.assertNotEqual(self.memory(policy)["walking"], first)
        self.assertEqual(drop_seek.seek_report(policy, merged)["ab"], 1)

    def test_e_a_known_ring_of_speed_goes_first(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: an unknown Ring of Speed detected on an unmapped cell 3-10 off
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        here = board.player.position
        ring = min((Position(y, x) for y in range(here.y - 10, here.y + 11)
                    for x in range(here.x - 10, here.x + 11)
                    if board.in_bounds(Position(y, x)) and Position(y, x) not in board.grids
                    and 3 <= game_distance(here, Position(y, x))),
                   key=lambda cell: (game_distance(here, cell), cell.y, cell.x))
        board = replace(board, found_items=(*(board.found_items or ()), (ring.y, ring.x, 1, 45)),
                        found_item_ids={**(board.found_item_ids or {}), ring: ({"sval": 31},)},
                        found_item_names={**(board.found_item_names or {}),
                                          ring: ("スピードの指輪 {未鑑定}",)})
        # The objectives layer asks hunted_fetch before drop_seek (ladder_objectives).
        merged = policy._with_grid_memory(board)
        policy._build_grid_index(merged)
        hunted_fetch.observe(policy, merged)
        self.assertIsNotNone(hunted_fetch.key(policy, merged))
        # The unmapped cell is mapped first (hunted_fetch ``_map_key``).
        self.assertEqual(policy.last_reason, "me-power:loot-enclosure:map-area")
        self.assertEqual(self.memory(policy)["started"], set())

    def seek_on(self, policy, board):
        """drop_seek's own observe and key on ``board`` (the rungs above it not asked)."""
        merged = policy._with_grid_memory(board)
        policy._build_grid_index(merged)
        drop_seek.seek_observe(policy, merged)
        return merged, drop_seek.seek_key(policy, merged)

    @staticmethod
    def later_board(board, hp):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: (f)/(g) read the detection board again one turn later with the player's HP changed
        """``board`` one game turn later with the player's HP at ``hp``."""
        return replace(board, turn=board.turn + 1, player=replace(board.player, hp=hp))

    def test_f_a_fight_read_at_full_hp_is_read_again_after_the_hp_fell(self):
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        _merged, key = self.seek_on(policy, board)
        self.assertIsNotNone(key)
        walking = self.memory(policy)["walking"]
        target = self.droppers(policy, board)[walking]
        low = self.later_board(board, board.player.max_hp // 3)
        self.assertFalse(drop_hunt.fight_holds(policy, low, target,
                                               drop_seek._company(policy, low, target)))
        _merged, key = self.seek_on(policy, low)
        self.assertIsNone(key)
        # Paused, not ended (supervisor 2027-01-01, dropper-walk-loss-0101).
        self.assertIn(walking, self.memory(policy)["paused"])
        self.assertNotIn(walking, self.memory(policy)["ended"])
        self.assertEqual(self.memory(policy)["why"], {"unfit": 1})
        self.assertIsNone(self.memory(policy)["walking"])

    def test_g_a_no_fight_read_at_low_hp_is_read_again_after_the_hp_came_back(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the detection board with the player's HP at a third, then one turn later at its recorded HP
        policy, raw = self.replay_to(DETECTED)
        board = self.board(policy, raw)
        low = replace(board, player=replace(board.player, hp=board.player.max_hp // 3))
        _merged, key = self.seek_on(policy, low)
        self.assertIsNone(key)
        self.assertIsNone(self.memory(policy)["walking"])
        self.assertFalse(any(kept[3] for kept in self.memory(policy)["verdicts"].values()))
        _merged, key = self.seek_on(policy, self.later_board(board, board.player.hp))
        self.assertIsNotNone(key)
        self.assertIn(self.memory(policy)["walking"], self.droppers(policy, board))


if __name__ == "__main__":
    unittest.main()
