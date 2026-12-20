"""The secret-wall search answers as the whole-floor scan and flood did, on recorded boards (2026-12-20).

Speed watch: n1-a life-550 (Orc cave 23F, 10:06-10:49, ``search`` x1544 at ~362 ms, a profile put
about 65 % of a decision in policy_fundraising ``_secret_wall_search_step``) and n1-b life-464 (the
same floor, 11:40-11:50, ``seek-secret-wall`` x645 at ~614 ms): every board scanned the ~10,000
remembered floor cells for the walls still to search and flooded the whole known floor.
secret_wall_search keeps the scan while what it reads is unchanged and ends the flood once no
farther cell can score better: a speed fix, the keys must not change.

Recorded: the 51 boards before n1-a life-550's stop (tests/fixtures/n1a-550-bottom-floor-1220, the
policy built as tests/test_n1a_550_bottom_floor_1220_recorded.py builds it: the floor's remembered
terrain, visit counts, probed frontiers and its exploration ledger with the live search counts).
The keys and reasons of those boards were recorded on origin/main 42ad02b82, before the change
(tests/fixtures/secret-wall-speed-1220-keys.json).

DECLARED RECONSTRUCTED (as the bottom-floor test): explored_floor's stalled window.  DECLARED
CONSTRUCTED: the Orc cave's last floor is moved below 23F for this replay, so the ladder searches
for the hidden way down there as it did live (f9e7b2918f stopped that on the dungeon's last floor);
the search and the walk to the walls are what this pins.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import dataclasses
import io
import json
import lzma
import unittest
from collections import deque
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import damaging_ground, explored_floor, search_ban, secret_wall_search
from hengbot.exploration_ledger import ExplorationLedger
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
SOURCE = FIXTURES / "n1a-550-bottom-floor-1220" / "bottom.json.xz"
KEYS = FIXTURES / "secret-wall-speed-1220-keys.json"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
FLOOR = (3, 23, 0)
DATA = json.loads(lzma.decompress(SOURCE.read_bytes()).decode("utf-8"))


def board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


def recorded_policy(directory: Path):
    """The policy of n1-a life-550's last floor boards (as the bottom-floor test builds it)."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the Orc cave's last floor moved below 23F
    policy = _policy(directory, MONRACE)
    first = board(DATA["boards"][0])
    policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
    ledger_path = directory / "exploration-ledger.json"
    ledger_path.write_text(json.dumps(DATA["ledger"]), encoding="utf-8")
    ledger = ExplorationLedger(ledger_path)
    assert ledger.bind(first)
    policy._exploration_ledger = ledger
    with redirect_stdout(io.StringIO()):
        policy.prime(first)
    terrain = DATA["terrain"]
    for name in ("floor", "wall", "door", "rubble", "known", "marked"):
        getattr(policy, f"_remembered_{name}_t").update(tuple(cell) for cell in terrain[f"{name}_t"])
    policy._remembered_downstairs.update(Position(*cell) for cell in terrain["downstairs"])
    policy._remembered_upstairs.update(Position(*cell) for cell in terrain["upstairs"])
    for y, x, count in DATA["visit_counts"]:
        policy._visit_counts[Position(y, x)] = count
    policy._probed_frontiers |= {Position(*cell) for cell in DATA["probed_frontiers"]}
    known = len(terrain["known_t"])
    setattr(policy, explored_floor.MEMORY, {
        "floor": FLOOR, "seen": {tuple(cell) for cell in terrain["known_t"]},
        "counts": (known,) * (explored_floor.WINDOW + 1)})
    info = policy._dungeon_knowledge[FLOOR[0]]
    policy._dungeon_knowledge[FLOOR[0]] = dataclasses.replace(info, max_depth=FLOOR[1] + 10)
    return policy


def former_step(policy, snapshot):
    """(first step, wall cell) of origin/main 42ad02b82's policy_fundraising ``_secret_wall_search_step``."""
    if search_ban.banned(snapshot):
        return None, None
    walk_veto = policy._walk_veto(snapshot)
    candidates = {
        Position(y, x)
        for y, x in policy._remembered_floor_t
        if policy._undersearched_walls(Position(y, x))
        and not damaging_ground.hurts_at(policy, snapshot, Position(y, x))
    }
    start = snapshot.player.position
    seen = {start}
    queue = deque([(start, None, 0)])
    best = None
    while queue:
        pos, first_step, distance = queue.popleft()
        if pos != start and pos in candidates and first_step is not None:
            score = (len(policy._walkable_neighbors(snapshot, pos)), distance, pos.y, pos.x)
            if best is None or score < best[0]:
                best = (score, first_step)
        for neighbor in policy._walkable_neighbors(snapshot, pos):
            if (neighbor in seen or neighbor in walk_veto
                    or policy._in_unseen_attack_area(snapshot, neighbor)):
                continue
            seen.add(neighbor)
            queue.append((neighbor, neighbor if first_step is None else first_step, distance + 1))
    return (None, None) if best is None else (best[1], Position(best[0][2], best[0][3]))


def new_step(policy, snapshot):
    policy._claim_target_capture = []
    try:
        step = secret_wall_search.step(policy, snapshot)
        return step, policy._claim_target_capture[-1]
    finally:
        policy.__dict__.pop("_claim_target_capture", None)


def replay(policy, *, compare=None):
    rows = []
    for raw in DATA["boards"]:
        snapshot = policy.with_known_skill_exp(board(raw))
        with redirect_stdout(io.StringIO()):
            key = policy.choose_key(snapshot)
        rows.append([raw["turn"], policy.last_reason, key])
        if compare is not None:
            compare(snapshot)
    return rows


class SecretWallSearchRecordedTest(unittest.TestCase):
    def test_keys_and_reasons_are_those_before_the_change(self):
        policy = recorded_policy(Path(self.enterContext(TemporaryDirectory())))
        rows = replay(policy)
        expected = json.loads(KEYS.read_text(encoding="utf-8"))
        self.assertEqual(rows, expected)
        reasons = {reason for _turn, reason, _key in rows}
        # The search and the walk to the next wall are on these boards (the live stretch's).
        self.assertTrue({"search", "seek-secret-wall"} & reasons, reasons)

    def test_every_board_walks_to_the_wall_the_whole_flood_chose(self):
        policy = recorded_policy(Path(self.enterContext(TemporaryDirectory())))
        answers = []

        def compare(snapshot):
            got = new_step(policy, snapshot)
            self.assertEqual(got, former_step(policy, snapshot), snapshot.turn)
            answers.append(got)

        replay(policy, compare=compare)
        self.assertEqual(len(answers), len(DATA["boards"]))
        self.assertTrue(any(step is not None for step, _cell in answers))
        # The scan was kept between boards whose facts did not change (one entry, this floor).
        self.assertEqual(secret_wall_search._UNDERSEARCHED[policy][0][0], FLOOR)
        self.assertEqual(secret_wall_search._NEIGHBOURS[policy][0][0], FLOOR)


if __name__ == "__main__":
    unittest.main()
