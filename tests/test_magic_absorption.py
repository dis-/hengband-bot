"""magic_absorption: the floors where the game absorbs ``m`` and ``U``, and the destinations a
Magic-Eater does not take (n1-e life-004, 2026-12-08, the Anti-magic cave).

Boards are the n1-e life-004 capture's last board (tests/fixtures/n1e-004-antimagic-me-1208.json.gz:
a Magic-Eater CL 33 on the Anti-magic cave 43F) moved to the floor each case names.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import anti_magic_watch, class_roles, magic_absorption, me_power_success
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.magic_eater_devices import power_command_refused
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-004-antimagic-me-1208.json.gz"
ANTI_MAGIC_CAVE, ANGBAND, MOUNTAIN, CASTLE = 16, 1, 14, 12
MAGIC_EATER, ROGUE, WARRIOR = 16, 3, 0
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
KNOWLEDGE = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
with gzip.open(FIXTURE, "rt", encoding="utf-8") as _stream:
    _RAW = json.load(_stream)["boards"][-1]


def board(floor=(ANTI_MAGIC_CAVE, 43, 0), *, class_id=MAGIC_EATER, messages=(), town=False,
          completed=None):
    raw = copy.deepcopy(_RAW)
    raw["messages"] = list(messages)
    snapshot = parse_snapshot(raw, MONRACE)
    snapshot = replace(snapshot, floor_key=floor, town_flag=town,
                       player=replace(snapshot.player, class_id=class_id))
    if completed is not None:
        snapshot = replace(snapshot, completed_operation_receipt={
            "accepted_segments": [{"keys": completed}]})
    return snapshot


def stub(knowledge=KNOWLEDGE):
    return SimpleNamespace(_dungeon_knowledge=dict(knowledge))


def without_no_magic(knowledge=KNOWLEDGE):
    info = knowledge[ANTI_MAGIC_CAVE]
    return {**knowledge, ANTI_MAGIC_CAVE: replace(info, flags=info.flags - {"NO_MAGIC"})}


class FloorAnswerTest(unittest.TestCase):
    def test_the_static_flag_is_the_anti_magic_caves_only(self):
        policy = stub()
        self.assertEqual([did for did in KNOWLEDGE
                          if magic_absorption.dungeon_refuses_magic(policy, did)], [ANTI_MAGIC_CAVE])
        self.assertFalse(magic_absorption.dungeon_refuses_magic(policy, 999))

    def test_the_anti_magic_cave_refuses_underground_only(self):
        policy = stub()
        self.assertTrue(magic_absorption.refuses_magic(policy, board()))
        self.assertFalse(magic_absorption.refuses_magic(policy, board((ANGBAND, 43, 0))))
        self.assertFalse(magic_absorption.refuses_magic(policy, board((0, 0, 0), town=True)))

    def test_annotate_sets_the_board_answer_every_gate_reads(self):
        policy = stub()
        here = magic_absorption.annotate(policy, board())
        self.assertTrue(magic_absorption.refused_here(here))
        self.assertTrue(power_command_refused(here))
        self.assertEqual(me_power_success.fail_percent(policy, here, "rod", 30),
                         me_power_success.REFUSED_FAILURE)
        self.assertTrue(anti_magic_watch.spells_blocked(policy, here))
        elsewhere = magic_absorption.annotate(policy, board((ANGBAND, 43, 0)))
        self.assertFalse(magic_absorption.refused_here(elsewhere))
        self.assertFalse(power_command_refused(elsewhere))
        self.assertFalse(anti_magic_watch.spells_blocked(policy, elsewhere))
        # A board annotated once and then moved off answers from its new floor again.
        self.assertFalse(magic_absorption.refused_here(
            magic_absorption.annotate(policy, replace(here, floor_key=(ANGBAND, 43, 0)))))

    def test_the_absorption_message_teaches_an_unknown_dungeon(self):
        policy = stub(without_no_magic())
        self.assertFalse(magic_absorption.refuses_magic(policy, board()))
        magic_absorption.observe(policy, board(messages=(magic_absorption.DUNGEON_MESSAGES[0]
                                                         + " <x2>",)))
        # Every later board of that dungeon, the message gone, still refuses.
        self.assertTrue(magic_absorption.refuses_magic(policy, board()))
        self.assertTrue(magic_absorption.refuses_magic(policy, board((ANTI_MAGIC_CAVE, 44, 0))))
        self.assertFalse(magic_absorption.refuses_magic(policy, board((CASTLE, 43, 0))))
        self.assertTrue(magic_absorption.destination_refused(policy, MAGIC_EATER, ANTI_MAGIC_CAVE))

    def test_the_arena_message_teaches_the_floor_after_a_magic_command_only(self):
        policy = stub()
        arena = (-1, 0, 0)
        magic_absorption.observe(policy, board(arena, messages=magic_absorption.ARENA_MESSAGES[:1],
                                               completed="q"))
        self.assertFalse(magic_absorption.refuses_magic(policy, board(arena)))
        magic_absorption.observe(policy, board(arena, messages=magic_absorption.ARENA_MESSAGES[:1],
                                               completed="mAm"))
        self.assertTrue(magic_absorption.refuses_magic(policy, board(arena)))


class DestinationTest(unittest.TestCase):
    def test_only_a_class_that_plays_by_magic_commands_refuses_the_cave(self):
        policy = stub()
        self.assertTrue(class_roles.plays_by_magic_commands(MAGIC_EATER))
        self.assertFalse(class_roles.plays_by_magic_commands(ROGUE))
        self.assertFalse(class_roles.plays_by_magic_commands(WARRIOR))
        self.assertTrue(magic_absorption.destination_refused(policy, MAGIC_EATER, ANTI_MAGIC_CAVE))
        self.assertFalse(magic_absorption.destination_refused(policy, MAGIC_EATER, MOUNTAIN))
        self.assertFalse(magic_absorption.destination_refused(policy, ROGUE, ANTI_MAGIC_CAVE))
        self.assertFalse(magic_absorption.destination_refused(policy, WARRIOR, ANTI_MAGIC_CAVE))

    def test_the_policys_destination_question_reads_it(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), MONRACE)
        magic_eater, rogue = board(), board(class_id=ROGUE)
        self.assertFalse(policy._destination_allowed(magic_eater, ANTI_MAGIC_CAVE))
        self.assertFalse(policy._fallback_destination_allowed(magic_eater, ANTI_MAGIC_CAVE))
        self.assertTrue(policy._destination_allowed(magic_eater, MOUNTAIN))
        self.assertTrue(policy._fallback_destination_allowed(magic_eater, MOUNTAIN))
        self.assertTrue(policy._destination_allowed(rogue, ANTI_MAGIC_CAVE))
        self.assertTrue(policy._fallback_destination_allowed(rogue, ANTI_MAGIC_CAVE))
        # The Forest stays excluded for every class (dungeon_knowledge).
        self.assertFalse(policy._destination_allowed(rogue, 7))

    def test_the_return_is_due_in_the_cave_for_the_magic_eater_only(self):
        policy = stub()
        self.assertTrue(magic_absorption.return_due(policy, board()))
        self.assertFalse(magic_absorption.return_due(policy, board(class_id=ROGUE)))
        self.assertFalse(magic_absorption.return_due(policy, board((MOUNTAIN, 43, 0))))
        self.assertFalse(magic_absorption.return_due(policy, board((ANTI_MAGIC_CAVE, 43, 5))))
        self.assertFalse(magic_absorption.return_due(policy, board((0, 0, 0), town=True)))


if __name__ == "__main__":
    unittest.main()
