"""The wanted piles before a *Destruction* that waits for no blow (destruction_loot ``deferred``, 2026-12-15).

Owner 2026-12-14 「…安全を損なわないことが前提だが、無駄な移動を省き、報酬の良いモンスターを可能な限り
倒し、アイテムの回収率を高めなければならない。」 and 2026-12-15 「…効率化を進める必要がある。」.

Recorded boards (tests/fixtures/n1b-411-dloot-approach-1118.jsonl.gz, the capture of
tests/test_destruction_loot_remembered_approach_1118_recorded: n1-b life-411, Magic-Eater Lv49,
Angband 80F, 2026-11-18 01:51-01:52), replayed through ``choose_key`` as that test does.  On
6265525 at (8,103) the approach to the sleeping T1 『リー・ナス』 (index 199, race 1306) at (12,90),
15 off, is committed (the verdict ``CARRY_ON``) and the powered *Destruction* ('UA3') is due.
Before this change ``loot_first`` refused every fetch there (the approach), and today's replay
casts on that board.

* CAPTURED: on 6265525 the wanted piles from which the use is still due (the wand (11,97), the
  potion (7,88)) have no known way: the use is cast at once (test (c)).
* CONSTRUCTED (``_ring_at``): an unidentified ring added on (8,102), one step west, a cell the
  player stands on in the capture (6265530) and from which the T1 is 14 off: the step toward it
  (test (a)), its pickup on 6265530, the cast on the board after (6265530 again, turn 6265531,
  the ring gone); with the T1 made awake on 6265530 (``_awake``) the use is cast at once and the
  deferral counted as cancelled (test (b)).  Revert-proof: ``destruction_loot.deferred`` patched
  to False casts on the step board.
* HeldForAnUnreachableHuntedPileTest: the hold for a hunted pile no way reaches (supervisor
  2026-12-15), on the step board with every detected monster made asleep and the ring a Ring
  of Speed (CONSTRUCTED).
* (d) the urgent sites do not ask the deferral: Teleport Away's use (``before_teleport_away``)
  and the direct use every emergency, flee and threat rung asks (``destruction_use.key``) cast
  on the step board, where the deferral holds.  The 即死 board and the DESTROY verdict's
  no-fetch stay pinned by tests/test_deep_t1_verdict_1201_recorded (n1-b life-423's death
  board: emergency:teleport; n1-c life-224: no fetch).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import dataclasses
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import arrival_record, deep_t1_verdict, destruction_loot, destruction_use, life_records
from hengbot import hunt_items, hunted_fetch, me_capability
from hengbot.model import SV_STAFF_DESTRUCTION, Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy
from tests.test_arrival_record import _Scratch, board, lines, observe

FLOOR = (1, 85, 0)
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-411-dloot-approach-1118.jsonl.gz"
STEP_BOARD = 6265525      # (8,103): the powered use due on the sleeping T1
PICKUP_BOARD = 6265530    # (8,102)
T1_INDEX = 199
RING_CELL = (8, 102)
POWERED = "emergency:destruction:powered"


def _ring_at(raw, cell=RING_CELL):
    """DECLARED CONSTRUCTED: an unidentified ring on ``cell``."""
    raw = copy.deepcopy(raw)
    grid_map = raw["grid_map"]
    y, x = cell
    grid_map["found_items"].append([y, x, 1, 45])
    grid_map["found_item_names"].append([y, x, "指輪 {未鑑定}"])
    grid_map["found_item_ids"].append([y, x, {"sval": -1}])
    grid_map["cells"].append({"o": 1, "t": [45], "x": x, "y": y})
    return raw


def _awake(raw):
    """DECLARED CONSTRUCTED: the T1 shown awake."""
    raw = copy.deepcopy(raw)
    for monster in (*raw.get("detected_monsters", ()), *raw.get("visible_monsters", ())):
        if monster.get("index") == T1_INDEX:
            monster["asleep"] = False
    return raw


class _Board411(unittest.TestCase):
    """The 411 boards replayed (no test of its own)."""

    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.boards = {raw["turn"]: raw for raw in (json.loads(line) for line in stream if line.strip())}
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def policy_before(self, turn):
        """The policy after the recorded boards before ``turn`` (as the 1118 test replays them)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        raws = sorted(self.boards.items())
        first = parse_snapshot(copy.deepcopy(raws[0][1]), self.monrace)
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        # DECLARED RECONSTRUCTED (as the 1118 test): the absorbed *Destruction* list row.
        policy._me_device_lists = {"staff": (first.turn, ({
            "name": me_capability.names("staff", SV_STAFF_DESTRUCTION)[0], "current": 22,
            "max": 22, "fail": 5, "success": 95},))}
        for board_turn, raw in raws:
            if board_turn >= turn:
                break
            self.decide(policy, raw)
        return policy

    def decide(self, policy, raw, turn=None):
        raw = copy.deepcopy(raw)
        if turn is not None:
            raw["turn"] = turn
        snapshot = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        key = policy.choose_key(snapshot)
        if key:
            policy.confirm_key_posted(key)
        return snapshot, key, policy.last_reason

class DeferredUse411Test(_Board411):
    # (c) CAPTURED -------------------------------------------------------------------------
    def test_c_wanted_piles_with_no_known_way_cast_at_once(self):
        policy = self.policy_before(STEP_BOARD)
        board_, key, reason = self.decide(policy, self.boards[STEP_BOARD])
        self.assertEqual(board_.player.position, Position(8, 103))
        self.assertEqual(deep_t1_verdict.verdict(policy, board_).kind, deep_t1_verdict.CARRY_ON)
        self.assertEqual((key, reason), ("UA3", POWERED))
        self.assertEqual(destruction_loot.declined(policy, board_), "no-way")

    def test_c_a_ring_outside_the_use_cells_casts_at_once(self):
        # CONSTRUCTED: the ring 6 east, (8,109): the T1 is beyond the powered sure radius 18 there.
        policy = self.policy_before(STEP_BOARD)
        _board, key, reason = self.decide(policy, _ring_at(self.boards[STEP_BOARD], (8, 109)))
        self.assertEqual((key, reason), ("UA3", POWERED))

    # (a) CONSTRUCTED ----------------------------------------------------------------------
    def test_a_the_ring_is_walked_to_and_picked_up_then_the_use_is_cast(self):
        policy = self.policy_before(STEP_BOARD)
        board_, key, reason = self.decide(policy, _ring_at(self.boards[STEP_BOARD]))
        self.assertEqual((key, reason), ("4", destruction_loot.FETCH_REASON))
        self.assertTrue(destruction_loot.deferred(policy, board_))
        board_, key, reason = self.decide(policy, _ring_at(self.boards[PICKUP_BOARD]))
        self.assertEqual(board_.player.position, Position(*RING_CELL))
        self.assertEqual(reason, destruction_loot.PICKUP_REASON, key)
        # The ring taken: the use is cast from where the player stands (no dropped use).
        _board, key, reason = self.decide(policy, self.boards[PICKUP_BOARD], turn=PICKUP_BOARD + 1)
        self.assertEqual((key, reason), ("mA3", destruction_use.REASON + ":absorbed-power"))

    def test_a_revert_casts_on_the_step_board(self):
        policy = self.policy_before(STEP_BOARD)
        with mock.patch.object(destruction_loot, "deferred", return_value=False):
            _board, key, reason = self.decide(policy, _ring_at(self.boards[STEP_BOARD]))
        self.assertEqual((key, reason), ("UA3", POWERED))

    # (b) CONSTRUCTED ----------------------------------------------------------------------
    def test_b_the_t1_awake_casts_at_once_and_counts_the_cancellation(self):
        policy = self.policy_before(STEP_BOARD)
        self.decide(policy, _ring_at(self.boards[STEP_BOARD]))
        board_, key, reason = self.decide(policy, _awake(_ring_at(self.boards[PICKUP_BOARD])))
        self.assertNotEqual(deep_t1_verdict.verdict(policy, board_).kind, deep_t1_verdict.CARRY_ON)
        self.assertTrue(reason.startswith(destruction_use.REASON), (key, reason))
        self.assertFalse(reason.startswith("destruction-loot:"), reason)
        self.assertEqual(getattr(policy, destruction_loot.MEMORY)["cancelled"], 1)
        self.assertEqual(destruction_loot.record(policy, board_)["cancel_turn"], PICKUP_BOARD)

    # (d) the urgent sites ------------------------------------------------------------------
    def test_d_the_urgent_sites_cast_where_the_deferral_holds(self):
        policy = self.policy_before(STEP_BOARD)
        raw = _ring_at(self.boards[STEP_BOARD])
        snapshot = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        policy.choose_key(snapshot)   # the decision of the board: the fetch step
        self.assertEqual(policy.last_reason, destruction_loot.FETCH_REASON)
        t1 = next(monster for monster in snapshot.detected_monsters if monster.index == T1_INDEX)
        # The next decision of the same board asks the use directly (``_falls_back`` is the
        # pending use's only: none is pending).
        self.assertEqual(destruction_use.key(policy, snapshot, leaving=[t1]), "UA3")
        memory = getattr(policy, destruction_use.MEMORY)
        memory.pending = memory.fell_back = None
        self.assertEqual(destruction_use.before_teleport_away(policy, snapshot, t1), "UA3")


def _with_items(snapshot, *rows):
    return dataclasses.replace(snapshot, found_items=tuple(rows))


class ArrivalLootTallyTest(_Scratch):
    """CONSTRUCTED boards (tests/test_arrival_record's builder): the ``lo`` tally of the line."""

    def test_seen_erased_deferred_pickups_and_cancellations(self):
        ring, potion, far = (5, 8, 2, 45), (6, 9, 1, 75), (5, 30, 1, 40)
        observe(self.policy, _with_items(board(depth=85, turn=30), ring, potion, far))
        # A use from (5,5): the ring and the potion are within the sure radius 13, the far pile not.
        setattr(self.policy, destruction_use.MEMORY,
                destruction_use.Memory(pending=(FLOOR, 40, Position(5, 5))))
        observe(self.policy, _with_items(board(depth=85, turn=40), ring, potion, far),
                reason="emergency:destruction", key="mA3")
        # The flash board: only the far pile is shown.
        observe(self.policy, _with_items(board(depth=85, turn=50, messages=(destruction_use.FLASH[0],)),
                                         far))
        # A pickup the deferred use waited for, and its board.
        setattr(self.policy, destruction_loot.MEMORY,
                {"floor": FLOOR, "deferred": 60, "cancel_turn": None})
        observe(self.policy, board(depth=85, turn=60), reason=destruction_loot.PICKUP_REASON, key="g")
        observe(self.policy, board(depth=85, turn=70, messages=("指輪(c)を拾った。",)))
        # A pickup no deferral asked: not counted.
        observe(self.policy, board(depth=85, turn=75), reason=destruction_loot.PICKUP_REASON, key="g")
        observe(self.policy, board(depth=85, turn=78, messages=("薬(d)を拾った。",)))
        # One cancellation, seen on two decisions.
        getattr(self.policy, destruction_loot.MEMORY)["cancel_turn"] = 80
        observe(self.policy, board(depth=85, turn=80))
        observe(self.policy, board(depth=85, turn=90))
        observe(self.policy, board(depth=86, turn=100), reason="descend")
        (line,) = lines(self.scratch.name)
        self.assertEqual(line["lo"], {"s": 4, "e": 3, "p": 1, "c": 1})
        # The next floor's line starts its own tally.
        self.assertEqual(life_records.state(self.policy).arrivals.open["lo"],
                         {"s": 0, "e": 0, "p": 0, "c": 0})

    def test_a_failed_use_erases_nothing(self):
        ring = (5, 8, 2, 45)
        observe(self.policy, _with_items(board(depth=85, turn=30), ring))
        setattr(self.policy, destruction_use.MEMORY,
                destruction_use.Memory(pending=(FLOOR, 40, Position(5, 5))))
        observe(self.policy, _with_items(board(depth=85, turn=40), ring), reason="emergency:destruction")
        observe(self.policy, board(depth=85, turn=50))   # no flash: failed
        observe(self.policy, board(depth=86, turn=60), reason="descend")
        (line,) = lines(self.scratch.name)
        self.assertEqual(line["lo"]["e"], 0)

    def test_the_tally_survives_a_restart(self):
        observe(self.policy, _with_items(board(depth=85, turn=30), (5, 8, 2, 45)))
        stored = life_records.state(self.policy).arrivals.as_record()
        again = arrival_record.Arrivals.from_record(stored)
        self.assertEqual(again.loot["piles"], {"5,8": 2})


SPEED_CELL = (10, 111)


def _all_asleep(raw):
    """DECLARED CONSTRUCTED: every detected monster shown asleep."""
    raw = copy.deepcopy(raw)
    for monster in raw.get("detected_monsters", ()):
        monster["asleep"] = True
    return raw


def _speed_ring(raw, cell=SPEED_CELL):
    """DECLARED CONSTRUCTED: the captured unidentified ring on ``cell`` (追加射撃の指輪, tval 45
    sval 51) made a Ring of Speed (hunt_items ``RING_OF_SPEED``), its flavour known."""
    raw = copy.deepcopy(raw)
    grid_map = raw["grid_map"]
    y, x = cell
    tval, sval = hunt_items.RING_OF_SPEED
    for row in grid_map["found_item_names"]:
        if (row[0], row[1]) == cell:
            row[2] = "スピードの指輪 {未鑑定}"
    for row in grid_map["found_item_ids"]:
        if (row[0], row[1]) == cell:
            row[2] = {"sval": sval}
    return raw


class HeldForAnUnreachableHuntedPileTest(_Board411):
    """Supervisor 2026-12-15 (under the owner's 2026-12-15 delegation 「ゲームに関する決定は君が判断
    してよい」): a deferred use whose circle holds a hunted pile (hunted_fetch ``piles``) no known
    way reaches -- the ring on (10,111), CAPTURED, 8 from the player and 21 from the T1, made a
    Ring of Speed (CONSTRUCTED ``_speed_ring``) -- is not cast while every shown hostile sleeps
    out of view (CONSTRUCTED ``_all_asleep``: the captured board shows 16 awake ones, test (c)
    casts there); the hunt's own bound (``HUNT_DECISIONS_MAX``, 40) ends the hold.

    Since 2027-01-01 (hunted-item-own-cast-0101) hunted_fetch ``before_cast`` is asked first and
    fetches this ring over the cells not on the map, asleep or awake board alike (the first
    test: the 16 awake ones are no T1 and the walk survives them).  The hold here is what answers
    where it declines: DECLARED CONSTRUCTED, the other tests run with it declining."""

    def setUp(self):
        super().setUp()
        self.before_cast = hunted_fetch.before_cast
        patcher = mock.patch.object(hunted_fetch, "before_cast", return_value=None)
        patcher.start()
        self.addCleanup(patcher.stop)

    def board(self, raw):
        return _speed_ring(_all_asleep(raw))

    def test_the_ring_is_fetched_over_cells_not_on_the_map(self):
        for name, raw in (("asleep", self.board(self.boards[STEP_BOARD])),
                          ("awake", _speed_ring(self.boards[STEP_BOARD]))):
            with self.subTest(name), mock.patch.object(hunted_fetch, "before_cast", self.before_cast):
                policy = self.policy_before(STEP_BOARD)
                _board, _key, reason = self.decide(policy, raw)
                self.assertEqual(reason, hunted_fetch.CAST_REASON)

    def test_the_use_is_held_and_the_approach_goes_on(self):
        policy = self.policy_before(STEP_BOARD)
        board_, key, reason = self.decide(policy, self.board(self.boards[STEP_BOARD]))
        self.assertIn(Position(*SPEED_CELL), hunt_items.hunted_piles(policy, board_))
        self.assertFalse(reason.startswith(destruction_use.REASON), (key, reason))
        self.assertEqual(destruction_loot.declined(policy, board_), destruction_loot.HELD_CAUSE)

    def test_a_ring_not_hunted_does_not_hold(self):
        # CAPTURED ring kind (追加射撃, a hunt pile but not a hunted one): the use as before.
        policy = self.policy_before(STEP_BOARD)
        _board, key, reason = self.decide(policy, _all_asleep(self.boards[STEP_BOARD]))
        self.assertEqual((key, reason), ("UA3", POWERED))

    def test_an_awake_monster_casts(self):
        policy = self.policy_before(STEP_BOARD)
        _board, key, reason = self.decide(policy, _speed_ring(self.boards[STEP_BOARD]))
        self.assertEqual((key, reason), ("UA3", POWERED))

    def test_revert_casts(self):
        policy = self.policy_before(STEP_BOARD)
        with mock.patch.object(destruction_loot, "deferred", return_value=False):
            _board, key, reason = self.decide(policy, self.board(self.boards[STEP_BOARD]))
        self.assertEqual((key, reason), ("UA3", POWERED))


if __name__ == "__main__":
    unittest.main()
