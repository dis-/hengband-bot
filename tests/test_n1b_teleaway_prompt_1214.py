"""A Teleport Away aimed by the target cursor names a cell on the floor (n1-b lives 457/458, 2026-12-14).

Recorded (tests/extract_n1b_teleaway_prompt_1214_fixture.py; the Golem Magic-Eater Lv20, 迷宮 16F,
22 rows by 66 columns; build bot-04840b922): a Teleportation scroll ('status-threat:scroll' 'ri')
landed the player at (12,2) by the west edge; decision 23458 posted
'me-power:unbeatable-in-range:teleport-away' 'mBd@-2,3' and the admission
(me_device_attacks_input ``compile_device``) refused it: ``<stuck-prompt> ... phase=admission ...
reason=invalid Magic-Eater device attack``.  The restarted bot read its lists ('bA'/'bB'/'bC') and
posted the same key (decision 4), and the harness escalated to a new character.  Life 458 (17F,
05:59) stopped the same way.

Why: the THREAT occasion aims at a cell when no straight line reaches the target (me_powers
``Context.aim``, since 2026-12-13); ``beam_cell`` took the nearest passing cell among every cell
within range of the player, off the map too (row -2).  The free target cursor stands only on
1..height-2 by 1..width-2 (target/target-setter.cpp:562-564), and the key's ``@y,x`` admits no
negative row.  Now ``beam_cell`` takes only cells inside the floor's edge
(anaguma_geometry ``interior``).  On the recorded board no such cell carries the beam past the
target, the Teleport Away is not offered, and the flee ladder reads a Teleportation scroll.

DECLARED CONSTRUCTED: the absorbed-power lists the restarted bot read are not in the capture; the
test gives the wand list Teleport Away alone (sval 3, letter 'd', as the live key names it) and
empty staff and rod lists, read on the board's turn.  The policy is a fresh production policy primed
with the recorded board, as the restarted bot was.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot.policy import ConservativePolicy  # noqa: F401 -- first: the plan modules import in a cycle alone
from hengbot.input_executor import ScreenKind
from hengbot.me_powers import beam_cell
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.observed_input import compile_observed_input
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1b-teleaway-prompt-1214"
AWAY = "me-power:unbeatable-in-range:teleport-away"
REFUSED = "invalid Magic-Eater device attack"
LISTS = {"wand": [{"name": "テレポート・アウェイ", "fail": 20, "success": 80, "current": 8, "max": 8}],
         "staff": [], "rod": []}


def _xz(name):
    return json.loads(lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8"))


class TeleportAwayPromptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.board = _xz("board.json.xz")
        cls.live = _xz("live-decisions.json.xz")

    def decide(self):
        """(reason, key, policy, snapshot) of a fresh policy on the recorded board."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        snapshot = parse_snapshot(copy.deepcopy(self.board), self.monrace)
        policy.prime(snapshot)
        policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (snapshot.turn, tuple(rows)) for kind, rows in LISTS.items()}
        snapshot = policy.with_known_skill_exp(snapshot)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(snapshot)
        return policy.last_reason, key, policy, snapshot

    def test_the_record(self):
        self.assertIn([23458, AWAY, "mBd@-2,3"], self.live)
        self.assertIn([4, AWAY, "mBd@-2,3"], self.live)
        self.assertEqual((self.board["player"]["y"], self.board["player"]["x"]), (12, 2))
        self.assertEqual((self.board["floor"]["height"], self.board["floor"]["width"]), (22, 66))

    def test_the_decided_key_is_admitted(self):
        reason, key, _policy_, _snapshot = self.decide()
        self.assertTrue(key, reason)
        # The admission the live send ran (cli ``_send`` -> compile_observed_input) on the ready board.
        compile_observed_input(key, ScreenKind.COMMAND, copy.deepcopy(self.board), reason, [])
        # No cell on the floor carries a beam past ドワーフ『ナル』 at (4,3) through the maze, so the
        # Teleport Away is not offered and the flee ladder reads a Teleportation scroll (11 carried).
        self.assertEqual((reason, key), ("flee:scroll", "ri"))

    def test_every_aimed_cell_is_on_the_floor(self):
        _reason, _key, policy, snapshot = self.decide()
        origin = snapshot.player.position
        for monster in snapshot.visible_monsters:
            cell = beam_cell(policy, snapshot, origin, monster.position)
            with self.subTest(monster=monster.name, cell=cell):
                if cell is not None:
                    self.assertTrue(1 <= cell.y <= snapshot.height - 2 and 1 <= cell.x <= snapshot.width - 2)
        self.assertIsNone(beam_cell(policy, snapshot, origin, Position(4, 3)))

    def test_a_malformed_device_key_is_still_refused(self):
        for key in ("mBd@-2,3", "mBd", "mBz@5,5", "mBd@5"):
            with self.subTest(key=key):
                with self.assertRaisesRegex(ValueError, REFUSED):
                    compile_observed_input(key, ScreenKind.COMMAND, copy.deepcopy(self.board), AWAY, [])


if __name__ == "__main__":
    unittest.main()
