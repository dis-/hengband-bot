"""Quest 25 on n1-e life-008 (2026-12-10 11:33:21-11:33:56): the hall walk through the tome's fire.

The chain (Zombie Magic-Eater CL40, max HP 716; decisions 203496-203812 of the quest floor, one
process):

 * 203496-203644: the ambush on [13,1]-[10,1]; Healing potions 5 -> 4 (203643).
 * 203645: a nexus breath threw the player into the south-east sealed room 「右」 (quest25_sealed_room
   ``right``, door [10,15]); the room's wait drank Healing 4 -> 3 (203656) -> 2 (203667) -> 1
   (203687); the restock's floor (2) was phase 2's only and never asked.
 * 203775-203786: the pen shots from [13,14]; 203787-203791 the room's hall step (walk to a sight,
   rests on [11,14]); the room done.
 * 203792-203811: the hall step (``_rest_of_hall``: the quylthulgs first) walked [11,14] -> [10,15]
   -> [9,15] -> [8,15] -> [7,14] ... [4,7] toward the quylthulgs' stand [5,2]; every cell in the
   fire of Raal's Tome (557, [9,8]), never seen; the boards read quiet while HP fell 693 -> 66 and
   the last Healing potion went (203796).  Death at 11:33:56.

Supervisor 2026-12-10:
 * S1: while the tome lives no plan walk crosses its fire for another target's stand; the tome
   first, from the nearest cell with a line of fire to it (quest25_tome_first).
 * S2: the room sweep's unseen light (quest_room_sweep ``_unseen_light``) on the Q25 ladder.
 * S3: damaged on a quiet board in a caster's fire: the least exposed walk out and the rest; the
   withdrawals counted (``FIRE_WITHDRAW_LIMIT``), so no rest / re-enter loop runs on.
 * S4: the restock's Healing floor in every phase and the sealed rooms.
 * S5: the 啓蒙の薬 (Home 7) was not carried: the visit's take of 経験値復活の薬 at shelf index 4
   shortened the catalogue's addressable prefix, and the optional carry read the prefix alone.

Recorded: tests/fixtures/n1e-008-q25-hall-1210.json.gz (tests/extract_n1e_008_q25_hall_1210_fixture.py).
A fresh policy (no battle record: the quest's first decision) decides the recorded boards in order
through the public ``choose_key``, each key confirmed as posted; the boards are the recorded cells,
not where the replayed keys lead.

DECLARED PARTIAL STATE:
 * the skill knowledge: none of the life's snapshot files keeps a ``knowledge`` row, so the last
   row of n1-c life-223 before its Q25 floor (tests/fixtures/n1c-223-q25-restock-1127.json.gz,
   a Zombie Magic-Eater of CL42) stands in, at this board's level;
 * the magic-eater device lists: the life's logs keep none, so the replay runs with none
   (``{}``): the absorbed attacks are not offered and the replayed keys differ from the recorded
   ones in the room's fights (203681-203693), as the unchanged code's replay does too.

DECLARED CONSTRUCTED:
 * ``HELD``: every board with at least three Healing potions (the restock's floor 2 not reached),
   so the S4 read does not answer the hall's boards and S1 / S2 / S3 can be read there;
 * ``LIT``: from 203640 (after the ambush's own Enlightenment) a carried 啓蒙の薬 -- the one the
   optional carry would have brought (S5) -- so the room's light has a means;
 * the withdrawal limit: 203797's board decided once more with the phase's withdrawals at the
   limit;
 * S5: the Home's first page (52 of 135 rows) adopted as the catalogue (the ``~9`` result is not in
   the logs), then the recorded take at index 4, through the policy's own address bookkeeping.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.policy import ConservativePolicy  # noqa: F401 -- first: the plan modules import in a cycle alone
from hengbot import (
    quest25_battle_walk as walk, quest25_tome_first as tome_first, quest_exposure, quest_optional_carry,
    quest_room_light,
)
from hengbot.model import SV_POTION_ENLIGHTENMENT, SV_POTION_HEALING, TVAL_POTION, parse_snapshot
from tests import test_n1b_382_q25_patrol_owner_1113_recorded as replay

_FIXTURES = Path(__file__).with_name("fixtures")
with gzip.open(_FIXTURES / "n1e-008-q25-hall-1210.json.gz", "rt", encoding="utf-8") as _stream:
    CASE = json.load(_stream)
with gzip.open(_FIXTURES / "n1c-223-q25-restock-1127.json.gz", "rt", encoding="utf-8") as _stream:
    SKILL = json.load(_stream)["skill"]   # DECLARED PARTIAL STATE (module note)

FRESH = {"version": 1, "floor": [0, 48, 25], "turn": 0, "battle": None}
RESTOCK = "quest25:restock-recall"
FLOOR_REACHED = 203667     # Healing 3 -> 2 on 203666's drink
LIGHT_BOARD = 203659       # the room's wait, 「何かが…」 cast on the player in the dark
HALL_DOOR = 203793         # [10,15], HP 693/716, quiet: the recording walked on north
FIRE_BOARD = 203797        # [9,15], HP 518/716, quiet: the recording walked on to [8,15]
TOME = (9, 8)


def _sequences():
    return [row["sequence"] for row in CASE["second"]["recorded"]]


def _held(raw):
    """DECLARED CONSTRUCTED (``HELD``): at least three Healing potions in the pack."""
    first = CASE["second"]["boards"][0]["inventory"]
    index, proto = next((index, item) for index, item in enumerate(first)
                        if item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_HEALING)
    inventory = raw["inventory"]
    row = next((item for item in inventory
                if item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_HEALING), None)
    if row is None:
        inventory.insert(min(index, len(inventory)), dict(copy.deepcopy(proto), count=3))
    elif row["count"] < 3:
        row["count"] = 3
    return raw


def _lit(raw):
    """DECLARED CONSTRUCTED (``LIT``): one 啓蒙の薬 carried."""
    inventory = raw["inventory"]
    if not any(item["tval"] == TVAL_POTION and item["sval"] == SV_POTION_ENLIGHTENMENT for item in inventory):
        proto = next(item for item in inventory if item["tval"] == TVAL_POTION)
        index = next((index for index, item in enumerate(inventory)
                      if item["tval"] == TVAL_POTION and item["sval"] > SV_POTION_ENLIGHTENMENT),
                     len(inventory))
        inventory.insert(index, dict(copy.deepcopy(proto), name="啓蒙の薬", sval=SV_POTION_ENLIGHTENMENT,
                                     count=1, inscription=""))
    return raw


def _case():
    return dict(CASE, skill=SKILL, battle_record=FRESH)


def drive(*, held=False, lit_from=None, until=None, extra=None):
    """{sequence: (key, reason, cell, battle)} of the replayed boards through ``until``; ``extra``:
    (sequence, before(policy)): that board decided once more after its own decision, as "again"."""
    answers = {}
    with TemporaryDirectory() as directory:
        policy = replay.new_policy(Path(directory), {}, None, _case())
        for raw, sequence in zip(CASE["second"]["boards"], _sequences()):
            raw = copy.deepcopy(raw)
            if held:
                raw = _held(raw)
            if lit_from is not None and sequence >= lit_from:
                raw = _lit(raw)
            for label in (sequence, "again"):
                if label == "again":
                    if extra is None or extra[0] != sequence:
                        break
                    extra[1](policy)
                snapshot = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
                key = policy.choose_key(snapshot)
                answers[label] = (key, policy.last_reason,
                                  (snapshot.player.position.y, snapshot.player.position.x),
                                  copy.deepcopy(policy._quest_navigators[25].phase_battle))
                policy.confirm_key_posted(key)
            if sequence == until:
                break
    return answers


class TheRecordingTest(unittest.TestCase):

    def test_the_hall_walk_crossed_the_tome_fire_to_the_death(self):
        recorded = {row["sequence"]: row for row in CASE["second"]["recorded"]}
        boards = dict(zip(_sequences(), CASE["second"]["boards"]))
        walked = [sequence for sequence in range(203793, 203812) if recorded[sequence]["reason"] == "quest25:walk"]
        self.assertEqual(len(walked), 11)
        self.assertEqual((boards[HALL_DOOR]["player"]["y"], boards[HALL_DOOR]["player"]["x"]), (10, 15))
        self.assertEqual(boards[203811]["player"]["hp"], 66)
        self.assertEqual([row["event"] for row in CASE["attempts"]][-1:], ["entered"])
        self.assertEqual([row["reason"] for row in CASE["home"]["decisions"]],
                         ["store:entry-interrupted-replan", "home:queue-catalogue-shortage",
                          "home:atomic-withdraw", "fixedquest:request"])


class RestockFloorEveryPhaseTest(unittest.TestCase):
    """S4: the Healing floor read in phase 0, in the 右 room's wait."""

    def test_the_floor_reached_in_the_sealed_room_reads_recall(self):
        key, reason, cell, fight = drive(until=FLOOR_REACHED)[FLOOR_REACHED]
        self.assertEqual((cell, fight.phase, fight.room[0]), ((12, 16), 0, "right"))
        self.assertEqual(reason, RESTOCK)
        self.assertTrue(key.startswith("r"), key)


class TomeFirstTest(unittest.TestCase):
    """S1: from the room's door the tome first, from the stand the map gives."""

    def test_the_hall_step_walks_to_the_tome_stand_not_across_its_fire(self):
        answers = drive(held=True, until=HALL_DOOR)
        key, reason, cell, fight = answers[HALL_DOOR]
        self.assertEqual((cell, fight.phase), ((10, 15), 0))
        self.assertEqual(reason, tome_first.TOME_FIRST_REASON)
        self.assertEqual(key, "8")
        self.assertNotEqual(answers[HALL_DOOR - 1][1], "quest25:walk")

    def test_the_stand_is_read_from_the_map(self):
        with TemporaryDirectory() as directory:
            policy = replay.new_policy(Path(directory), {}, None, _case())
            for raw, sequence in zip(CASE["second"]["boards"], _sequences()):
                snapshot = parse_snapshot(_held(copy.deepcopy(raw)), policy._monrace_knowledge)
                if sequence == HALL_DOOR:
                    from hengbot.quest25_battle_board import _ctx
                    ctx = _ctx(policy, snapshot)
                    stand = tome_first.stand(ctx)
                    self.assertEqual(stand, (9, 15))
                    self.assertEqual(quest_exposure.game_distance(stand, TOME), 7)
                    self.assertIn(stand, tome_first.tome_fire(ctx))
                    break
                key = policy.choose_key(snapshot)
                policy.confirm_key_posted(key)


class OutOfFireTest(unittest.TestCase):
    """S3: damaged on a quiet board in the fire, out of it; the withdrawals counted."""

    def test_damaged_in_the_fire_walks_out(self):
        key, reason, cell, fight = drive(held=True, until=FIRE_BOARD)[FIRE_BOARD]
        self.assertEqual(cell, (9, 15))
        self.assertEqual(reason, walk.OUT_OF_FIRE_REASON)
        self.assertEqual(key, "2")
        self.assertTrue(fight.fire_withdraw)
        self.assertEqual(fight.fire_withdrawals, (0, 1))

    def test_past_the_limit_recall_is_read(self):
        def before(policy):
            fight = policy._quest_navigators[25].phase_battle
            fight.fire_withdraw = False
            fight.fire_withdrawals = (fight.phase, walk.FIRE_WITHDRAW_LIMIT)

        answers = drive(held=True, until=FIRE_BOARD, extra=(FIRE_BOARD, before))
        key, reason = answers["again"][:2]
        self.assertEqual(reason, RESTOCK)
        self.assertTrue(key.startswith("r"), key)


class UnseenLightTest(unittest.TestCase):
    """S2: acted on by what is not seen in the dark room, the light (the shared room-sweep rule)."""

    def test_the_unseen_cast_in_the_dark_room_quaffs_the_light(self):
        key, reason, cell, fight = drive(held=True, lit_from=203640, until=LIGHT_BOARD)[LIGHT_BOARD]
        self.assertEqual((cell, fight.room[0]), ((12, 16), "right"))
        self.assertEqual(reason, quest_room_light.UNSEEN_LIGHT_REASON)
        self.assertTrue(key.startswith("q"), key)


class OptionalCarryTest(unittest.TestCase):
    """S5: the Home's 啓蒙の薬 beyond the take's shortened prefix is still the carry's."""

    def test_the_take_at_index_four_leaves_the_enlightenment_stored(self):
        home = CASE["home"]
        with TemporaryDirectory() as directory:
            policy = replay.new_policy(Path(directory), {}, None, _case())
            board = dict(copy.deepcopy(CASE["second"]["boards"][0]), store=home["store"],
                         inventory=home["inventory"])
            snapshot = parse_snapshot(board, policy._monrace_knowledge)
            items = tuple(snapshot.store.items)
            self.assertEqual(items[10].sval, SV_POTION_ENLIGHTENMENT)
            self.assertEqual(items[10].count, 7)
            policy._adopt_home_catalogue(items)
            taken = policy._item_signature(items[4])
            self.assertEqual(items[4].name, "経験値復活の薬")
            policy._confirm_home_withdrawal_address(taken, 4, 1)
            self.assertEqual(policy._home_knowledge_valid_before, 4)
            self.assertTrue(policy._home_knowledge_current)
            stored = quest_optional_carry._stored(policy, SV_POTION_ENLIGHTENMENT)
            self.assertIsNotNone(stored)
            self.assertEqual((stored.sval, stored.count), (SV_POTION_ENLIGHTENMENT, 7))


if __name__ == "__main__":
    unittest.main()
