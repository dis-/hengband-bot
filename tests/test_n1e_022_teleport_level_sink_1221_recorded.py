"""n1-e life-022 (Magic-Eater Lv40, max HP 776): Teleport Level read down past the gates (2026-12-21).

Twice in five minutes the server stopped the bot with ``dungeon:blocked:deep-arrival-without-
destruction`` after its own Teleport Level (slot g, テレポート・レベルの巻物) went down two floors:

* A, 02:16:51: Angband 79F, held there by the max HP 800 gate of 80F (owner 2026-12-20), the
  absorbed *Destruction* spent, Recall counting down: ``sensed-t1:phase`` 'rg' -> Angband 81F.
* B, 02:20:55: the Castle 63F without the *Destruction* means, Recall counting down, a Chaos
  hound pack breathing: ``no-wait:escape-scroll`` 'rg' -> the Castle 65F, its guardian's floor.

The read was no wrong slot: policy ``_escape_scroll`` -> ``_find_teleport_scroll`` offers Teleport
Level on a 50F+ floor without the means (deep_teleport.no_means drops Teleportation and Phase
Door, not it), and the reasons name every scroll that is not Teleportation "phase" / "escape-
scroll".  The finder never asked deep_fall_guard ``teleport_level_refused``, the answer its other
readers ask.  The fix: the finder asks it, and it counts the floors the read can reach
(``sink_depths``) against the stair gates and the depth cap (``gated_floor_below``).

Recorded (tests/extract_n1e_022_teleport_level_sink_1221_fixture.py): the last 12 boards of each
floor, the read board last, replayed in order on one policy; nothing is given by hand.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import deep_fall_guard
from hengbot.model import SV_SCROLL_TELEPORT_LEVEL, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-022-teleport-level-sink-1221"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
READ_KEY = "rg"


def _load(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


def board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


class N1e022TeleportLevelSinkTest(unittest.TestCase):
    def replay(self, name):
        data = _load(name)
        policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        first = board(data["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        with redirect_stdout(io.StringIO()):
            policy.prime(first)
        rows = []
        for raw in data["boards"]:
            snapshot = policy.with_known_skill_exp(board(raw))
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            rows.append((raw["turn"], key, policy.last_reason))
        return data, policy, snapshot, rows

    def check(self, name, floor_key, arrival_level, live_reason):
        data, policy, snapshot, rows = self.replay(name)
        self.assertEqual(snapshot.floor_key, floor_key)
        self.assertEqual(data["arrival"]["floor"]["level"], arrival_level)
        self.assertEqual(data["decisions"][-1]["key"], READ_KEY)
        self.assertEqual(data["decisions"][-1]["reason"], live_reason)
        slot = next(item for item in snapshot.inventory if item.slot == READ_KEY[1])
        self.assertEqual(slot.sval, SV_SCROLL_TELEPORT_LEVEL)
        self.assertTrue(snapshot.player.recalling)
        # The read could go down past a floor the bot may not enter.
        self.assertTrue(deep_fall_guard.teleport_level_refused(policy, snapshot))
        self.assertTrue(deep_fall_guard.gated_floor_below(policy, snapshot))
        # Before: _find_teleport_scroll offered slot g and the read board's key was 'rg'.
        self.assertIsNone(policy._find_teleport_scroll(snapshot))
        self.assertNotIn(READ_KEY, [key for _turn, key, _reason in rows], rows)
        return rows

    def test_a_angband_79_under_the_800_gate(self):
        rows = self.check("a-angband-79.json.xz", (1, 79, 0), 81, "sensed-t1:phase")
        print("A", rows[-1])

    def test_b_castle_63_without_the_means(self):
        rows = self.check("b-castle-63.json.xz", (12, 63, 0), 65, "no-wait:escape-scroll")
        print("B", rows[-1])


if __name__ == "__main__":
    unittest.main()
