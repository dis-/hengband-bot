"""n1-e life-014, Yeek cave 11F, 2026-12-17 11:19 (turns 848642-848996): '5' (warning:blocked-step)
at (49,49) with nothing in sight until the loop guard; two restarts did the same within seconds.

The ring of the warning (活力の警告の指輪) had refused all eight grids round (49,49) (the prompts of
turns 848250-848268, no monster in sight: trap warnings, trap_warning ``note_warned``), and the
search that followed found the traps under seven of them and one more at (48,50).  With the loot
past the ring walled in by traps, sealed_loot beamed Trap/Door Destruction at (48,50) (turn
848642, me-power:trap-to-disarm).  On the next board (48,50) was floor, still a refused grid, and
sealed_loot's walk to the grid it maps from (``_map_key``, ``_first_step``) stepped onto it:
``_step_toward``'s warning gate answered WAIT on every board.  The restarts restored the refusals
(warning_cell_record) and chose the same step.

Now sealed_loot's walks keep off the walks' one veto (policy ``_walk_veto``), and a dungeon decision
whose step the gate refuses falls through to the idle layer (refused_step).

The fixture (tests/extract_n1e_014_blocked_step_1217_fixture.py): the stand's player-turn boards,
the recorded reasons, and the Magic-Eater power uses of the floor visit from the decision logs.

DECLARED REPLAY (open loop), as the restart: a fresh policy is given the stand's boards from turn
848651 through ``choose_key``; its keys are not sent, so every board shows the live stand.  It is
given the absorbed record (the flight recorder's policy-state of turn 848250,
``_me_staff_sequence.absorbed``) and the warning record (warning_cell_record) with the eight grids
round (49,49) refused as trap warnings; the live record file is not in the bundle, its eight grids
are the eight prompts the boards of 848250-848268 show.  The Magic-Eater powers' triggers but
trap-to-disarm are off: no decision of the stand cast a power, and the fresh policy, which has
neither the live process's absorbed-device lists nor its floor memory, casts one on every board
(open loop, the cast is never seen).  Only the first stand board (848651) is the live restart's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import dataclasses
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import me_powers, me_staff_sequence
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-014-blocked-step-1217" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
FLOOR = (2, 11, 0)
FIRST_STAND, LOOP_GUARD = 848651, 848996
HERE = Position(49, 49)
RING = [Position(HERE.y + dy, HERE.x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
ABSORBED = {"staff:10": 19, "staff:12": 12, "staff:13": 15, "staff:15": 14, "staff:22": 8,
            "staff:5": 21, "staff:8": 19, "staff:9": 11, "wand:3": 12}
BLOCKED = "warning:blocked-step"


def _quiet_triggers() -> dict:
    """me_powers' triggers with every one but trap-to-disarm never due (the DECLARED REPLAY)."""
    return {name: trigger if name == "trap-to-disarm"
            else dataclasses.replace(trigger, due=lambda *_: False)
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the policy's me_powers triggers, not a board: the stand cast no power and the open-loop replay never sees a cast (the module's DECLARED REPLAY)
            for name, trigger in me_powers.TRIGGERS.items()}


def replay():
    """[(turn, reason, key)] of the restarted policy over the stand's boards."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
    record = Path(directory.name) / "warning-cells.json"
    record.write_text(json.dumps({"floor": list(FLOOR), "turn": FIRST_STAND - 9, "state": {
        "refused": [[cell.y, cell.x] for cell in RING],
        "trap": [[cell.y, cell.x, 0] for cell in RING]}}), encoding="utf-8")
    policy._warning_cell_record_path = record
    answers = []
    with mock.patch.dict(me_powers.TRIGGERS, _quiet_triggers()):
        for raw in CASE["boards"]:
            if raw["turn"] < FIRST_STAND:
                continue
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
            key = policy.choose_key(board)
            answers.append((board.turn, policy.last_reason, key))
    return answers


DIRECTORIES = []


class N1e014BlockedStep1217Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.answers = replay()

    def test_the_record_stood_on_the_refused_step(self):
        recorded = {int(turn): reason for turn, reason in CASE["reasons"].items()}
        self.assertEqual(recorded[848642], "me-power:trap-to-disarm:destroy-trap-door")
        stand = [reason for turn, reason in recorded.items() if FIRST_STAND <= turn < LOOP_GUARD]
        self.assertGreaterEqual(len(stand), 30)
        self.assertEqual(set(stand), {BLOCKED})

    def test_the_restart_does_not_wait_on_the_refused_step(self):
        # On main the restarted policy answers the stand's first board as the live one did:
        # sealed_loot's walk to its mapping spot steps onto (48,50) and the gate answers '5'.
        self.assertGreater(len(self.answers), 30)
        turn, reason, key = self.answers[0]
        self.assertEqual(turn, FIRST_STAND)
        self.assertNotEqual((reason, key), (BLOCKED, "5"))
        blocked = [answer for answer in self.answers if answer[1] == BLOCKED]
        self.assertEqual(blocked, [])


if __name__ == "__main__":
    unittest.main()
