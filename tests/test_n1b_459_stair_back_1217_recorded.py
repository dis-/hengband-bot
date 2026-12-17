"""n1-b life-459 (Golem Magic-Eater Lv48), Angband 89F -> 87F, 2026-12-17 13:13:44-56: the death.

After a fight with a Colossus on 89F the bot rested at HP 360; the rest broke at 467 (the haste
ran out).  The floor was quiet (no hostile in view, an Ent sensed), and ``stuck:ascend`` took the
up shaft at (32, 144).  It landed on 87F (turn 6957270, HP 498/638) in the middle of 57 hostiles
in view, 23 of them with a line of fire, and read the board as 即死 (next-action p95 1848,
expected 732).  The owner's 即死 rule (2026-11-08/09) put the Teleportation scroll before
*Destruction*; the scroll landed it next to a Great Bile Wyrm (acid breath: HP 230), and the
second teleport did not come in time.

The game put a down staircase under the bot when it arrived by the up shaft (floor-changer.cpp
``set_stairs``: a connected stair back, a shaft here) that leads back to the saved 89F as it was
left: a quiet floor.  That escape has no failure and no unknown landing.  The stair escape
(``_escape_by_stairs``) took up stairs only; it now also takes the way back to a floor left
quietly by stairs (fled_floor_stairs ``quiet_way_back``).

The fixture (tests/extract_n1b_459_stair_back_1217_fixture.py): the capture's player-turn boards
from the rest's break on, the live decisions of the same turns and the absorption record.

DECLARED REPLAY (open loop): a fresh policy (tests.support.recorded ``_policy``) with the capture's
absorption record is given the recorded boards in order through ``choose_key``; its keys are not
sent.  The fresh policy decided other keys on the 89F boards (it had none of the live life's
floor memory), so on the board before the arrival the live bot's own key ('<', ``stuck:ascend``)
is noted as ``choose_key``'s last word notes the key it sends (fled_floor_stairs ``note_leave``).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from pathlib import Path

from hengbot import fled_floor_stairs, me_staff_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-459-stair-back-1217" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
ASCEND_TURN = 6957269   # 89F: the live ``stuck:ascend`` '<'
ARRIVAL_TURN = 6957270  # 87F: the live ``emergency:teleport``
DIRECTORIES = []


def _index(turn):
    return next(i for i, raw in enumerate(CASE["boards"]) if raw["turn"] == turn)


def replay(*, quiet=None):
    """(policy, arrival snapshot, key) of the open-loop replay up to the 87F arrival board.

    ``quiet``: None leaves the leave's quiet as fled_floor_stairs reads the 89F board; False notes
    the leave as one from a floor with hostiles near (the counterfactual of the test that keeps
    the teleport)."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    me_staff_sequence.state(policy).absorbed = dict(CASE["absorbed"])
    boards = CASE["boards"]
    last = _index(ARRIVAL_TURN)
    for raw in boards[:last]:
        skill(policy, raw)
        snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
        key = policy.choose_key(snapshot)
        if key:
            policy.confirm_key_posted(key)
        if raw["turn"] == ASCEND_TURN and hasattr(fled_floor_stairs, "note_leave"):
            # DECLARED REPLAY (module docstring): the live key of this board.
            if quiet is False:
                # DECLARED CONSTRUCTED: the counterfactual leave with hostiles near.
                setattr(policy, fled_floor_stairs.LEAVE, (snapshot.floor_key, False))
            else:
                fled_floor_stairs.note_leave(policy, snapshot, "<")
    raw = boards[last]
    skill(policy, raw)
    arrival = parse_snapshot(copy.deepcopy(raw), MONRACE)
    return policy, arrival, str(policy.choose_key(arrival))


class RecordTest(unittest.TestCase):
    def test_the_record(self):
        """The live sequence the fix answers: the quiet ascent, then the teleport on arrival."""
        live = {row["turn"]: (row["reason"], row["key"]) for row in CASE["decisions"]}
        self.assertEqual(live[ASCEND_TURN], ("stuck:ascend", "<"))
        self.assertEqual(live[ARRIVAL_TURN][0], "emergency:teleport")
        before = parse_snapshot(copy.deepcopy(CASE["boards"][_index(ASCEND_TURN)]), MONRACE)
        arrival = parse_snapshot(copy.deepcopy(CASE["boards"][_index(ARRIVAL_TURN)]), MONRACE)
        self.assertEqual((before.dungeon_level, arrival.dungeon_level), (89, 87))
        self.assertEqual([m for m in before.visible_monsters if m.hostile], [])
        self.assertEqual((arrival.player.hp, arrival.player.max_hp), (498, 638))
        self.assertGreaterEqual(sum(1 for m in arrival.visible_monsters if m.hostile), 50)
        here = arrival.grid_at(arrival.player.position)
        self.assertTrue(here.has_down_stairs)


class StairBackTest(unittest.TestCase):
    def test_the_arrival_takes_the_stair_back_to_the_quiet_floor(self):
        policy, arrival, key = replay()
        self.assertEqual(key, ">")
        self.assertEqual(policy.last_reason, "emergency:stairs")

    def test_a_leave_with_hostiles_near_keeps_the_teleport(self):
        policy, arrival, key = replay(quiet=False)
        self.assertEqual(policy.last_reason, "emergency:teleport")
        self.assertNotEqual(key, ">")

    def test_the_stuck_ascent_does_not_take_the_stair_back_to_a_fled_floor(self):
        """Back on the quiet 89F the bot stands on the up shaft the game connected to 87F: the
        ascent that would carry it into the pack again does not count it.

        DECLARED CONSTRUCTED: the 89F board of the live '<' (turn 6957269: the player on the up
        shaft at (32, 144)) stands for the board of the way back, which was never played.  The
        game puts the player returning by a connected stair on the stair it left by
        (floor-changer.cpp: the saved floor's ``special`` stair), so the cell is that shaft."""
        policy, arrival, key = replay()
        self.assertEqual(key, ">")
        policy.confirm_key_posted(key)
        raw = copy.deepcopy(CASE["boards"][_index(ASCEND_TURN)])
        skill(policy, raw)
        back = parse_snapshot(raw, MONRACE)
        policy.choose_key(back)
        here = back.grid_at(back.player.position)
        self.assertTrue(here.has_up_stairs)
        self.assertTrue(fled_floor_stairs.leads_back(policy, back, back.player.position))
        self.assertFalse(policy._is_return_upstairs(back, here))
        self.assertNotEqual(policy.last_reason, "stuck:ascend")


if __name__ == "__main__":
    unittest.main()
