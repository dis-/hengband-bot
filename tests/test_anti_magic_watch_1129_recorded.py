"""A hidden anti-magic is learned from the barrier message, cast no more and taken off (n1-a life-546).

n1-a life-546 (Amberite Rogue CL32, Sorcery) wore ☆金属帽子『忍び足』 [3,+15] (+4隠密) {.} (a random
artifact, not fully known, ``known_flags`` empty) from the town visit of 2026-11-29 07:56:49.  On
dungeon 2 1F every ``m`` answered 「反魔法バリアが魔法を邪魔した！」 with no game turn; the bot kept
choosing spells, went up and down, and stopped with loop-detected at 07:57:14 (112 messages).

Game facts (C:/hengband/src): io/input-key-processor.cpp:424-455 (``m`` refused under anti_magic,
reset_player_turn); player/player-status-flags.cpp:809-812 (TR_NO_MAGIC of a worn item);
system/item/item-entity.cpp:902-927 (an artifact's or ego's extra flags are known only once fully
known).

Recorded (tests/extract_n1a_546_anti_magic_1129_fixture.py, ``n1a-546-anti-magic-1129``): the
town-arrival checkpoint of 07:57:11 (turn 3777356, the helm worn; its one row descends) and the
snapshot ring's boards of the descent to 1F (turn 3777357): [0] the arrival, [1] the board the live
bot cast 'mba' on, [2] and [3] the first two barrier messages (live: 'mba' again on both).

DECLARED CONSTRUCTED:
* ``test_the_next_town_takes_the_helm_off`` gives the restored town policy the watch the dungeon
  replay learned (the live process had none; the ring's boards cannot be replayed back to town);
* the record test writes the watch to a scratch file and reads it into a fresh watch;
* ``test_a_cast_that_passed_clears_the_pieces_then_worn`` gives the barrier board a cleared set;
* the message tests are constructed lines (the English one, a monster's spell line).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import mock

from hengbot import anti_magic_watch, equipment_target, realm_spells
from hengbot.me_power_success import TR_NO_MAGIC
from hengbot.latch_onset_capture import checkpoint_bytes, restore_checkpoint_bytes
from hengbot.model import parse_snapshot
from hengbot.policy import HengbotPolicy, staged_prompt_chain_matches
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-anti-magic-1129"
HELM = "☆金属帽子『忍び足』 [3,+15] (+4隠密) {.}"
FIRST_BARRIER, SECOND_BARRIER = 2, 3
DESCEND = ">\ry"


def _post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def _decide(policy, board):
    with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return policy.choose_key(board)


_REPLAYED: dict = {}


def replayed():
    """(arrival checkpoint, town board, dungeon boards, [(key, reason, culprits)] per board)."""
    if not _REPLAYED:
        scratch = TemporaryDirectory()
        _REPLAYED["scratch"] = scratch
        with mock.patch.object(HengbotPolicy, "_publish_character_dump", lambda *a, **k: None):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                policy, _journal, steps = load(FIXTURE, Path(scratch.name))
        _REPLAYED["arrival"] = checkpoint_bytes(policy)
        (recorded, supply), = steps
        town = supply()
        _REPLAYED["town"] = town
        key = _decide(policy, town)
        # The calibration lives in its runtime file, outside the checkpoint: the one this
        # decision read (as tests/test_caster_equipment_1127_recorded.py).
        _REPLAYED["calibration"] = policy._character_calibration
        assert policy._character_calibration is not None
        assert (key, policy.last_reason) == (recorded["key"], recorded["reason"]), recorded
        _post(policy, key)
        lines = lzma.decompress((FIXTURE / "dungeon-boards.jsonl.xz").read_bytes()).decode("utf-8")
        boards = [parse_snapshot(json.loads(line), policy._monrace_knowledge)
                  for line in lines.splitlines() if line.strip()]
        _REPLAYED["boards"] = boards
        decided = []
        for board in boards:
            key = _decide(policy, board)
            decided.append((key, policy.last_reason, list(anti_magic_watch.state(policy)["culprits"]),
                            anti_magic_watch.spells_blocked(policy, board)))
            _post(policy, key)
        _REPLAYED["decided"] = decided
        _REPLAYED["watch"] = json.loads(json.dumps(anti_magic_watch.state(policy)))
    return _REPLAYED


def _arrival_policy():
    policy = restore_checkpoint_bytes(HengbotPolicy, replayed()["arrival"])
    policy._character_calibration = replayed()["calibration"]
    policy._character_calibration_loaded = True
    return policy


def _helm(board):
    return next(item for item in board.equipment if item.slot == "head")


class AntiMagicWatch546RecordedTest(unittest.TestCase):
    def test_recorded_boards_hide_the_flag(self):
        boards = replayed()["boards"]
        helm = _helm(boards[FIRST_BARRIER])
        self.assertEqual(helm.name, HELM)
        self.assertTrue(helm.is_artifact)
        self.assertFalse(helm.fully_known)
        self.assertNotIn(TR_NO_MAGIC, helm.known_flags)
        self.assertFalse(realm_spells.anti_magic_worn(boards[FIRST_BARRIER]))
        self.assertTrue(anti_magic_watch.barrier_message(boards[FIRST_BARRIER]))
        self.assertFalse(anti_magic_watch.barrier_message(boards[1]))

    def test_the_first_barrier_names_the_helm_and_no_spell_follows(self):
        decided = replayed()["decided"]
        boards = replayed()["boards"]
        # Before the message the hidden flag is unknown: the live cast (the only way to learn it).
        self.assertEqual(decided[1][:2], ("mba", "realm-spell:new-floor:map-area"))
        self.assertEqual(decided[1][2], [])
        culprit = anti_magic_watch._identity(_helm(boards[FIRST_BARRIER]))
        for index in (FIRST_BARRIER, SECOND_BARRIER):
            key, reason, culprits, blocked = decided[index]
            with self.subTest(board=index):
                self.assertEqual(culprits, [culprit])
                self.assertTrue(blocked)
                self.assertFalse(key.startswith("m"), (key, reason))
                self.assertFalse(reason.startswith("realm-spell"), reason)
                self.assertNotEqual(reason, "fundraise:detect-treasure")

    def test_the_next_town_takes_the_helm_off(self):
        policy = _arrival_policy()
        policy._anti_magic_watch = json.loads(json.dumps(replayed()["watch"]))
        town = replayed()["town"]
        key = _decide(policy, town)
        self.assertNotEqual(key, DESCEND)
        best = equipment_target.loadout_target(policy).result.best.loadout
        head = dict(best.slots).get("head")
        self.assertTrue(head is None or head.item.name != HELM, head)

    def test_without_the_watch_the_town_keeps_the_helm(self):
        policy = _arrival_policy()
        key = _decide(policy, replayed()["town"])
        self.assertEqual(key, DESCEND)
        best = equipment_target.loadout_target(policy).result.best.loadout
        self.assertEqual(dict(best.slots)["head"].item.name, HELM)

    def test_the_record_carries_the_culprit_across_a_restart(self):
        boards = replayed()["boards"]
        with TemporaryDirectory() as raw:
            path = Path(raw) / anti_magic_watch.FILE_NAME
            first = SimpleNamespace(_anti_magic_watch_record_path=path)
            anti_magic_watch.observe(first, boards[1])
            anti_magic_watch.observe(first, boards[FIRST_BARRIER])
            self.assertEqual(len(first._anti_magic_watch["culprits"]), 1)
            restarted = SimpleNamespace(_anti_magic_watch_record_path=path)
            # The new process's first board: no message, the helm still worn.
            anti_magic_watch.observe(restarted, boards[1])
            self.assertEqual(restarted._anti_magic_watch["culprits"],
                             first._anti_magic_watch["culprits"])
            self.assertTrue(anti_magic_watch.spells_blocked(restarted, boards[1]))

    def test_a_cast_that_passed_clears_the_pieces_then_worn(self):
        board = replayed()["boards"][FIRST_BARRIER]
        helm = anti_magic_watch._identity(_helm(board))
        order = [anti_magic_watch._identity(item) for item in anti_magic_watch.suspects(board, None)]
        self.assertEqual(order[0], helm)
        cleared = [anti_magic_watch._identity(item) for item in board.equipment
                   if anti_magic_watch._identity(item) != helm]
        self.assertEqual([anti_magic_watch._identity(item)
                          for item in anti_magic_watch.suspects(board, cleared)], [helm])
        # The helm cleared (worn when a cast passed): the next suspect, never the cleared helm.
        others = anti_magic_watch.suspects(board, [helm])
        self.assertNotIn(helm, [anti_magic_watch._identity(item) for item in others])

    def test_a_barrier_with_no_suspect_holds_until_the_set_changes(self):
        boards = replayed()["boards"]
        policy = SimpleNamespace()
        anti_magic_watch.observe(policy, boards[1])
        board = boards[FIRST_BARRIER]
        bare = replace(board, equipment=tuple(item for item in board.equipment
                                              if item.slot != "head"))
        anti_magic_watch.observe(policy, bare)
        # No worn piece can hide the flag (the amulet and the cloak are plain kinds): no culprit,
        # but the spells stay refused while this set is worn.
        self.assertEqual(policy._anti_magic_watch["culprits"], [])
        self.assertTrue(anti_magic_watch.spells_blocked(policy, bare))
        self.assertFalse(anti_magic_watch.spells_blocked(policy, boards[1]))

    def test_a_passed_cast_clears_the_worn_culprit(self):
        boards = replayed()["boards"]
        policy = SimpleNamespace()
        anti_magic_watch.observe(policy, boards[1])
        anti_magic_watch.observe(policy, boards[FIRST_BARRIER])
        self.assertTrue(anti_magic_watch.spells_blocked(policy, boards[1]))
        passed = replace(boards[1], turn=boards[1].turn + 10, completed_operation_receipt={
            "accepted_segments": [{"keys": "m", "ordinal": 0, "role": "transaction"}]})
        anti_magic_watch.observe(policy, passed)
        self.assertEqual(policy._anti_magic_watch["culprits"], [])
        self.assertFalse(anti_magic_watch.spells_blocked(policy, passed))


class BarrierMessageTest(unittest.TestCase):
    def _board(self, line):
        return SimpleNamespace(messages=(line,))

    def test_the_game_lines(self):
        for line in ("反魔法バリアが魔法を邪魔した！", "反魔法バリアが魔法を邪魔した！ <x38>",
                     "An anti-magic shell disrupts your magic!"):
            with self.subTest(line=line):
                self.assertTrue(anti_magic_watch.barrier_message(self._board(line)))

    def test_a_monster_spell_line_is_not_the_player_command(self):
        # melee/melee-spell.cpp:50 「反魔法バリアが{}の呪文をかき消した。」
        self.assertFalse(anti_magic_watch.barrier_message(
            self._board("反魔法バリアがオークの呪文をかき消した。")))


if __name__ == "__main__":
    unittest.main()
