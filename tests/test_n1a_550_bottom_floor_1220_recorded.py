"""n1-a life-550 (Amberite Chaos Warrior Lv48): why a Lv48 character searched the Orc cave 23F (2026-12-20).

Stopped by the server at 10:49:21 with ``stall:floor-dwell:search`` on the Orc cave 23F (floor
(3, 23, 0)), the dungeon's last floor, where the game makes no down stairs
(floor/object-allocator.cpp:88-90).  The visit (from about 10:06) was the town end's dive
(town_end_dive, ``<town-end-dive> refused=1@90 dungeon=3``): Angband 90F refused for shard
resistance, and every deeper entered dungeon's recall depth on a guardian floor no Word of Recall
lands on -- the Castle 65F and the Dark cave 72F (T1 guardians, owner 2026-11-10), the Mountain
50F (a guardian the kit cannot pass) -- so the deepest landing left was the conquered Orc cave
23F.  Two of those three were the bot's own doing: its summoner:teleport-level went down onto the
Castle's 65F (2026-12-18) and the Dark cave's 72F (2026-12-20 09:52, turn 12626215), and the
arrival saved the recall depth there.

On the floor the explore stopped opening ground (explored_floor ``spent``) and the ladder below
searched every wall for a way down that cannot exist (ladder_idle, "no known downstairs"):
search x1544, seek-secret-wall x169, breakout:seek-frontier x108 from 10:37 to the stop; each
oscillation's breakout cleared the stuck streak whose Recall would have ended the floor.

The fixes: (1) no hidden way down is searched for on the dungeon's last floor (explored_floor
``no_way_down``, the one answer deep_fall_guard and the dead-end floor read too): the floor ends
by its stairs; (2) no Teleport Level goes down onto a guardian floor no Word of Recall may land on
(deep_fall_guard ``guardian_floor_below``).

Recorded (tests/extract_n1a_550_bottom_floor_1220_fixture.py): the 51 boards before the stop with
their decisions, the 10:48:46 summary's terrain, visit counts and probed frontiers and the floor's
ledger; the Dark cave 71F boards up to the Teleport Level read.

DECLARED RECONSTRUCTED: explored_floor's window memory is not in the capture.  The live rung
(``_explore_step#2`` answering ``search``) is below the explore's spent walk, so the window is set
stalled (every count the summary's known cells), as live.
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

from hengbot import deep_fall_guard, explored_floor
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-bottom-floor-1220"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
FLOOR = (3, 23, 0)
STOP_TURN = 12676935
DARK_CAVE, CASTLE = 19, 12
TELEPORT_LEVEL_TURN = 12626215
SEARCHES = {"search", "seek-secret-wall", "breakout:seek-frontier"}
LEAVES = {"stuck:seek-stairs", "stuck:ascend"}


def _load(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


DATA = _load("bottom.json.xz")
TELEPORT = _load("teleport-level.json.xz")


def board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


class N1a550BottomFloorTest(unittest.TestCase):
    def policy(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), MONRACE)
        first = board(DATA["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        ledger_path = Path(directory.name) / "exploration-ledger.json"
        ledger_path.write_text(json.dumps(DATA["ledger"]), encoding="utf-8")
        ledger = ExplorationLedger(ledger_path)
        self.assertTrue(ledger.bind(first))
        policy._exploration_ledger = ledger
        with redirect_stdout(io.StringIO()):
            policy.prime(first)
        terrain = DATA["terrain"]
        for name in ("floor", "wall", "door", "rubble", "known", "marked"):
            getattr(policy, f"_remembered_{name}_t").update(
                tuple(cell) for cell in terrain[f"{name}_t"])
        policy._remembered_downstairs.update(Position(*cell) for cell in terrain["downstairs"])
        policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
        for y, x, count in DATA["visit_counts"]:
            policy._visit_counts[Position(y, x)] = count
        policy._probed_frontiers |= {Position(*cell) for cell in DATA["probed_frontiers"]}
        # DECLARED RECONSTRUCTED (module docstring): the stalled window.
        known = len(terrain["known_t"])
        setattr(policy, explored_floor.MEMORY, {
            "floor": FLOOR, "seen": {tuple(cell) for cell in terrain["known_t"]},
            "counts": (known,) * (explored_floor.WINDOW + 1)})
        return policy

    def replay(self, policy, count):
        rows = []
        for raw in DATA["boards"][:count]:
            snapshot = policy.with_known_skill_exp(board(raw))
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            rows.append((raw["turn"], policy.last_reason, key))
            if policy.last_reason in LEAVES:
                break
        return rows

    def test_record(self):
        decisions = DATA["decisions"]
        self.assertEqual(DATA["boards"][-1]["turn"], STOP_TURN)
        self.assertEqual(DATA["boards"][0]["floor"]["dungeon_id"], FLOOR[0])
        self.assertEqual(DATA["boards"][0]["floor"]["level"], FLOOR[1])
        self.assertLessEqual({row["reason"] for row in decisions}, SEARCHES)
        self.assertTrue(all(row["down_stairs"] == [] for row in decisions))
        self.assertEqual(DATA["terrain"]["upstairs"], [[25, 160]])
        policy = self.policy()
        snapshot = board(DATA["boards"][-1])
        # The Orc cave's last floor: no stair down is made there.
        self.assertEqual(policy._dungeon_knowledge[FLOOR[0]].max_depth, FLOOR[1])
        self.assertTrue(explored_floor.no_way_down(policy, FLOOR[0], FLOOR[1]))
        self.assertFalse(explored_floor.no_way_down(policy, FLOOR[0], FLOOR[1] - 1))
        self.assertTrue(explored_floor.spent(policy, snapshot))

    def test_the_explored_last_floor_is_left_by_its_stairs(self):
        policy = self.policy()
        rows = self.replay(policy, 20)
        reasons = [reason for _turn, reason, _key in rows]
        # Before: search / seek-secret-wall / breakout:seek-frontier on every board (the record).
        self.assertFalse(set(reasons) & {"search", "seek-secret-wall"}, rows)
        self.assertIn(reasons[-1], LEAVES, rows)

    def test_teleport_level_does_not_go_down_onto_the_guardian_floor(self):
        live = [raw for raw in TELEPORT if raw["turn"] == TELEPORT_LEVEL_TURN]
        self.assertEqual(len(live), 1)
        policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        first = board(TELEPORT[0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        with redirect_stdout(io.StringIO()):
            policy.prime(first)
        snapshot = board(live[0])
        self.assertEqual(snapshot.floor_key, (DARK_CAVE, 71, 0))
        info = policy._dungeon_knowledge[DARK_CAVE]
        self.assertEqual(info.max_depth, 72)
        # The floor below is the Dark cave's guardian floor, a landing the town refuses.
        self.assertTrue(policy._recall_landing_guardian_blocked(snapshot, DARK_CAVE, 72))
        # Before: False (the *Destruction* means held, so the fall guard admitted the read).
        self.assertTrue(deep_fall_guard.teleport_level_refused(policy, snapshot))
        self.assertTrue(deep_fall_guard.guardian_floor_below(policy, snapshot))
        # Its last floor (always up there) is not; two floors above it is (the floor two below
        # counts: deep_fall_guard sink_depths, n1-e life-022 79F -> 81F, 2026-12-21), three not.
        self.assertFalse(deep_fall_guard.guardian_floor_below(
            policy, _moved(snapshot, DARK_CAVE, 72)))
        self.assertTrue(deep_fall_guard.guardian_floor_below(
            policy, _moved(snapshot, DARK_CAVE, 70)))
        self.assertFalse(deep_fall_guard.guardian_floor_below(
            policy, _moved(snapshot, DARK_CAVE, 69)))


def _moved(snapshot, dungeon, level):
    """DECLARED CONSTRUCTED: the recorded board re-labelled to another floor of the dungeon."""
    moved = copy.copy(snapshot)
    object.__setattr__(moved, "floor_key", (dungeon, level, 0))
    return moved


if __name__ == "__main__":
    unittest.main()
