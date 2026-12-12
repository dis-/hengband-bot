"""*Destruction* through Powerful Activation erases a dangerous monster a little beyond the sure radius.

Owner 2026-12-12 (verbatim): 「破壊に巻き込んではいけない敵がいないときは強力発動で少し遠くにいる
危険なモンスターを消すロジックを入れて」.  Game: cmd-usestaff.cpp:282 destroy_area's radius is
13 + randint0(5), 18 + randint0(5) when ``powerful`` (the Magic-Eater's Powerful Activation,
cmd-magiceat.cpp:554; a carried staff passes false, use-execution.cpp:83).  destruction_use
``_powered_scene``: where the sure circle 13 reaches none of the monsters the use is for, one of them
within 18 and no monster the use must not reach (``_use_spared_positions``: a damaged quest target,
the floor's guardian to be kept) within 22, the absorbed power is cast through Powerful Activation
when it is ready (``_powered_ready``: a charge, a reliable success, level 10 and the HP above the
low-HP walk line after the cost).

Recorded: n1-c life-236 (鉄獄 64F, the Zombie Magic-Eater Lv37, HP 552/556, absorbed *Destruction*
14 charges at 93%; tests/fixtures/n1c-236-64f-wait-death-1212, the replay of
tests/test_n1c_236_64f_wait_death_1212_recorded).  『八岐大蛇』 (race 872) awake, known by telepathy
alone, at 18 on 5015373 (live: 'sensed-t1:approach-destruction' '3', the walk toward it), 18 on
5015382 (live: Word of Recall) and 16 on 5015392 (live: 'emergency:wait'; two breaths killed the
character).

DECLARED CONSTRUCTED: the replay is that test's (a fresh production policy primed with the window's
first board, each decision completed with the live key, so a replayed cast never shows its flash and
the next board is the failed use's fallback, destruction_use ``_falls_back``).  The spared case adds
one sleeping monster (race 369, from board 5015382's record) 20 cells off on 5015373 and makes that
race the floor's guardian (DungeonDefinitions' 鉄獄 entry with ``max_depth`` 64 and ``guardian_id``
369) for that board only; the spared cells are then the real producer's.  The far case moves the
Orochi on 5015373 one column west, 19 cells off.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
from dataclasses import replace
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_teleport, destruction_use, me_powerful_activation, threat_escape, threat_tiers
from hengbot.model import game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-236-64f-wait-death-1212"
APPROACH, RECALL, WAIT = 5015373, 5015382, 5015392
OROCHI, GUARD = 872, 369
POWERED = ("emergency:destruction:deep-teleport:powered", "UA3")
LIVE_APPROACH = ("sensed-t1:approach-destruction", "3")
LIVE_RECALL = ("deep-teleport:recall", "rh")
# The answers without the powered reach (tests/test_n1c_236_64f_wait_death_1212_recorded).
REPLAYED_RECALL = ("deep-teleport:recall", "rh")
TELEPORT = ("emergency:teleport", "rg")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _old_scene(policy, snapshot, leaving, in_range):
    """The 2026-11-22 reading this change widened: the given-up quest target alone (none is on
    these boards: ``test_the_first_board_facts`` asserts no quest target)."""
    return False


class PoweredDestructionReach1212RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.replayed, cls.facts = cls.replay(probe=(APPROACH,))

    @classmethod
    def replay(cls, probe=(), edit=None, guardian=False):
        """({turn: (reason, key)}, {turn: the probe's reading before the decision}).  ``edit``:
        a change to the raw board of APPROACH; ``guardian``: race GUARD is the floor's guardian on
        that board."""
        directory = TemporaryDirectory()
        try:
            policy = _policy(Path(directory.name), cls.monrace)
            start = parse_snapshot(copy.deepcopy(cls.boards[0]), cls.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(found))
                                       for kind, (_turn, found) in cls.lists.items()}
            decided, facts, previous = {}, {}, None
            for count, raw in enumerate(cls.boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                if raw["turn"] == APPROACH and edit is not None:
                    edit(raw)
                board = policy.with_known_skill_exp(parse_snapshot(raw, cls.monrace))
                kept = policy._dungeon_knowledge.get(board.floor_key[0])
                if raw["turn"] == APPROACH and guardian:
                    policy._dungeon_knowledge[board.floor_key[0]] = replace(
                        kept, max_depth=board.dungeon_level, guardian_id=GUARD)
                try:
                    if board.turn in probe:
                        facts[board.turn] = _reading(policy, board)
                    with contextlib.redirect_stdout(io.StringIO()):
                        key = policy.choose_key(board)
                finally:
                    policy._dungeon_knowledge[board.floor_key[0]] = kept
                decided[board.turn] = (policy.last_reason, key)
                live_reason, live_key = cls.live[board.turn]
                policy.confirm_key_posted(live_key)
                previous = live_reason
            return decided, facts
        finally:
            directory.cleanup()

    def test_the_first_board_facts(self):
        """The conditions the owner's rule asks, read on the recorded board."""
        fact = self.facts[APPROACH]
        self.assertEqual(fact["orochi"], (18, False))
        self.assertEqual(fact["level_hp"], (37, 552, 556))
        self.assertGreaterEqual(37, me_powerful_activation.MIN_LEVEL)
        self.assertTrue(fact["pays_safely"])
        self.assertEqual(fact["charges_success"], (14, 93))
        self.assertTrue(fact["clear_head"])
        self.assertTrue(fact["floor_destroyed"])
        self.assertIsNone(fact["quest_target"])
        self.assertFalse(fact["given_up"])
        self.assertEqual(fact["spared"], [])
        self.assertEqual(fact["concerned"], [(OROCHI, 18)])
        self.assertTrue(fact["usable"])
        self.assertEqual(fact["worst_radius"], destruction_use.POWERED_WORST_RADIUS)
        # The 11-04 reading's count of *Destruction* as a way out (threat_escape) agrees.
        self.assertIn("destruction", fact["escape_means"])

    def test_the_powered_cast_in_place_of_the_walk(self):
        self.assertEqual(self.live[APPROACH], LIVE_APPROACH)
        self.assertEqual(self.replayed[APPROACH], POWERED)
        # The replayed cast shows no flash on the recorded next board: its fallback, the rung's own
        # Recall (destruction_use ``_falls_back``).
        self.assertEqual(self.replayed[RECALL], LIVE_RECALL)
        # The death board (the Orochi at 16, Recall counting): the powered cast, not the teleport.
        self.assertEqual(self.replayed[WAIT], POWERED)

    def test_revert_reads_recall_and_the_teleport(self):
        with mock.patch.object(destruction_use, "_powered_scene", _old_scene):
            decided, facts = self.replay(probe=(APPROACH,))
        self.assertEqual(decided[APPROACH], REPLAYED_RECALL)
        self.assertEqual(decided[WAIT], TELEPORT)
        self.assertFalse(facts[APPROACH]["usable"])
        self.assertNotIn("destruction", facts[APPROACH]["escape_means"])

    def test_revert_of_the_escape_count(self):
        """threat_escape counts the powered use as a way out (destruction_use ``scene_holds``)."""
        with mock.patch.object(destruction_use, "scene_holds",
                               lambda policy, snapshot: destruction_use._scene_holds(policy, snapshot)):
            _decided, facts = self.replay(probe=(APPROACH,))
        self.assertNotIn("destruction", facts[APPROACH]["escape_means"])

    def test_a_spared_monster_within_22_refuses_it(self):
        def add_guard(raw):
            record = next(monster for monster in next(
                board for board in self.boards if board["turn"] == RECALL)["detected_monsters"]
                if monster["race_id"] == GUARD)
            raw["detected_monsters"].append(dict(copy.deepcopy(record), index=200, y=10, x=70, asleep=True))

        decided, facts = self.replay(probe=(APPROACH,), edit=add_guard, guardian=True)
        self.assertEqual([distance for _position, distance in facts[APPROACH]["spared"]], [20])
        self.assertFalse(facts[APPROACH]["usable"])
        self.assertFalse(decided[APPROACH][0].endswith(destruction_use.POWERED_SUFFIX), decided[APPROACH])
        self.assertEqual(decided[APPROACH], REPLAYED_RECALL)

    def test_a_subject_at_19_is_not_reached(self):
        def move_orochi(raw):
            orochi = next(monster for monster in raw["detected_monsters"] if monster["race_id"] == OROCHI)
            orochi["x"] -= 1

        decided, facts = self.replay(probe=(APPROACH,), edit=move_orochi)
        self.assertEqual(facts[APPROACH]["orochi"], (19, False))
        self.assertFalse(facts[APPROACH]["usable"])
        with mock.patch.object(destruction_use, "_powered_scene", _old_scene):
            reverted, _facts = self.replay(edit=move_orochi)
        self.assertFalse(decided[APPROACH][0].endswith(destruction_use.POWERED_SUFFIX), decided[APPROACH])
        self.assertEqual(decided[APPROACH], reverted[APPROACH])


def _reading(policy, board) -> dict:
    player = board.player
    orochi = next(monster for monster in (*board.visible_monsters, *board.detected_monsters)
                  if monster.race_id == OROCHI)
    targets = deep_teleport.concerned(policy, board)
    target = destruction_use.quest_target_race(policy, board)
    return {
        "orochi": (game_distance(player.position, orochi.position),
                   destruction_use.in_sure_radius(board, orochi)),
        "level_hp": (player.level, player.hp, player.max_hp),
        "pays_safely": me_powerful_activation.pays_safely(policy, board),
        "charges_success": (destruction_use.destruction_means.Means(policy, board).absorbed_charges,
                            destruction_use.absorbed_success(policy, board, destruction_use.POWER)),
        "clear_head": destruction_use._clear_headed(player),
        "floor_destroyed": destruction_use._floor_destroyed(policy, board),
        "quest_target": target,
        "given_up": destruction_use.target_given_up(policy, board),
        "spared": [(position, game_distance(player.position, position)) for position
                   in destruction_use._use_spared_positions(policy, board, target)],
        "concerned": [(monster.race_id, game_distance(player.position, monster.position))
                      for monster in targets],
        "usable": destruction_use.usable(policy, board, leaving=targets),
        "worst_radius": destruction_use.worst_radius(policy, board, targets),
        "escape_means": threat_escape.escape_means(policy, board, threat_tiers.engagement(policy, board)),
    }


if __name__ == "__main__":
    unittest.main()
