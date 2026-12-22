"""The walk to a hunted item known on the floor, and the floor leaves it holds back (1215).

Owner 2026-12-14 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、無駄な移動を
省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」; 2026-12-15
「3キャラクターも十時間以上の単位でタイムが悪化しているので運だけで済ますわけにはいかない。」
Supervisor 2026-12-15 (hunted_fetch, DECISIONS.md): of 20 Rings of Speed known on n1-b life-458 /
n1-e life-011 floors, 3 were picked up; 16 were first known by detection on unmapped cells.

DECLARED CONSTRUCTED (every test): the board is built, not captured.  Measured from n1-b
life-458's snapshot log (server ~/hengbot-soak/n1-b/life-458/jsonlog/snapshots, read-only):
visit 474 (Angband 90F, 2026-12-14 23:28, turns 4993131-4994013) knew a Ring of Speed {未鑑定}
(found_items row [49, 88, 1, 45], found_item_ids sval 31) on an unmapped cell from 4993283, 29-45
cells off, with a sleeping ストーム・ワイアーム shown at (23,74); it explored, then left by
``sensed-t1:stairs``.  The constructed board keeps that shape: Angband 90F, HP 832/832, the
player on an up staircase in a known room, the ring 30 cells east on an unmapped cell, a sleeping
グレート・ヘル・ワイアーム (race 1193, the T1 of t1_spell_range's docstring) far south-east with no
line to the route.  The deep T1 verdict is patched to ``LEAVE`` (deep_t1_verdict ``key``, the
stuck ladder): its acting T1s are given per test.  The speed row is the real reading
(depth_gap_gear ``speed_row``: +0 permanent speed at 90F misses it) but in
``test_e_hunt_not_active_is_unchanged``, where it is patched to None (the row met).

Pins: (a) a sleeping T1 without a line → the hunted item, not the stairs; (b) an awake T1 come
nearer → the existing leave at once; (c) the stuck ladder past its frontier bound → the walk to
the ring before Recall; (d) the hunt walker's bound spent → today's answer; (e) the hunt not
active → today's answer.  Revert-proof: (a) and (c) were run with the hooks removed from
deep_t1_verdict.py / deep_teleport.py (they then answer '<' and the Recall read).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from policy_fixtures import grid, item, player
from hengbot import (arrival_record, deep_t1_verdict, deep_teleport, depth_gap_gear, hunt_items,
                     hunted_fetch)
from hengbot.model import (SV_SCROLL_WORD_OF_RECALL, TVAL_SCROLL, MonsterState, Position, Snapshot)
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS, UP_STAIRS_KEY
from tests.support.recorded import EDIT, _policy

FLOOR = (1, 90, 0)
HEIGHT, WIDTH = 40, 90
HERE = Position(10, 10)
RING = Position(10, 40)
ROOM = (range(5, 16), range(5, 21))
WYRM = 1193
RECALL = item("h", TVAL_SCROLL, SV_SCROLL_WORD_OF_RECALL, count=9, name="帰還の詔の巻物")
STEPS_EAST = {DIRECTION_KEYS[(0, 1)], DIRECTION_KEYS[(-1, 1)], DIRECTION_KEYS[(1, 1)]}
_MONRACE = None
# The fates of the abandoned ones (hunted_fetch ``report``, hunted-fetch-abandon-1222): none here.
NO_FATE = {"er": 0, "ep": 0, "eb": 0, "vn": 0}


def monrace():
    global _MONRACE
    if _MONRACE is None:
        _MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    return _MONRACE


def wyrm(y, x, *, asleep=True, index=7):
    return MonsterState(index=index, position=Position(y, x), hp=5750, max_hp=5750,
                        distance=max(abs(y - HERE.y), abs(x - HERE.x)), friendly=False, pet=False,
                        speed=125, asleep=asleep, name="グレート・ヘル・ワイアーム", race_id=WYRM,
                        level=66, perception="esp")


def board(*, here=HERE, monsters=(), ring=True, turn=4993603, upstairs=True):
    grids = {}
    for y in range(HEIGHT):
        for x in range(WIDTH):
            position = Position(y, x)
            if y in (0, HEIGHT - 1) or x in (0, WIDTH - 1):
                grids[position] = grid(y, x, passable=False, permanent=True)
            elif y in ROOM[0] and x in ROOM[1]:
                grids[position] = grid(y, x, upstairs=upstairs and position == HERE, lit=True,
                                       in_view=True)
    found = ((RING.y, RING.x, 1, 45),) if ring else ()
    ids = {RING: ({"sval": 31},)} if ring else {}
    names = {RING: ("スピードの指輪 {未鑑定}",)} if ring else {}
    return Snapshot(player(here.y, here.x, hp=832, max_hp=832, level=50, class_id=-1),
                    grids, [], turn=turn, floor_key=FLOOR, width=WIDTH, height=HEIGHT,
                    inventory=[RECALL], light_radius=3, detected_monsters=list(monsters),
                    found_items=found, found_item_ids=ids, found_item_names=names)


def fresh_policy(test, snapshot):
    directory = tempfile.TemporaryDirectory()
    test.addCleanup(directory.cleanup)
    policy = _policy(Path(directory.name), monrace())
    policy.prime(snapshot)
    return policy


def leave(acting=()):
    return deep_t1_verdict.Verdict(deep_t1_verdict.LEAVE, "deep-t1:leave-no-means", tuple(acting))


def ask(policy, snapshot, verdict, call):
    """``call`` on ``snapshot`` as the decision would see it, the verdict patched."""
    merged = policy._with_grid_memory(snapshot)
    policy._build_grid_index(merged)
    policy._begin_map_predicate_cache(merged)
    with mock.patch.object(deep_t1_verdict, "verdict", return_value=verdict):
        hunted_fetch.observe(policy, merged)
        return call(policy, merged), merged


class HuntedFetch1215Test(unittest.TestCase):
    def test_the_ring_is_a_hunted_pile_while_the_speed_row_is_missed(self):
        snapshot = board()
        policy = fresh_policy(self, snapshot)
        self.assertIsNotNone(depth_gap_gear.speed_row(policy, snapshot))
        self.assertEqual(hunt_items.hunted_piles(policy, snapshot), frozenset({RING}))
        self.assertIn(RING, policy._known_loot)  # detected_loot keeps the unmapped cell

    def test_a_sleeping_t1_without_a_line_holds_the_leave_for_the_ring(self):
        # (a): the LEAVE ladder would take the up staircase underfoot ('<').
        sleeper = wyrm(35, 85)
        snapshot = board(monsters=[sleeper])
        policy = fresh_policy(self, snapshot)
        key, merged = ask(policy, snapshot, leave(), deep_t1_verdict.key)
        self.assertIn(key, STEPS_EAST)
        self.assertEqual(policy.last_reason, hunted_fetch.VERDICT_REASON)
        self.assertIsNone(hunted_fetch.refusal(policy, merged))

    def test_an_awake_t1_come_nearer_fires_the_leave_at_once(self):
        # (b): shown awake, one cell nearer than on the board before: the stairs, unchanged.
        snapshot = board(monsters=[wyrm(30, 60, asleep=False)], turn=4993600)
        policy = fresh_policy(self, snapshot)
        ask(policy, snapshot, leave(), lambda *_: None)
        nearer = wyrm(29, 59, asleep=False)
        later = board(monsters=[nearer], turn=4993603)
        key, merged = ask(policy, later, leave((nearer,)), deep_t1_verdict.key)
        self.assertEqual(key, UP_STAIRS_KEY)
        self.assertIn(hunted_fetch.refusal(policy, merged), ("t1-nearer", "t1-threatens"))
        self.assertIsNone(hunted_fetch.key(policy, merged))

    def test_the_sensed_leave_holds_only_for_a_t1_that_stays_put(self):
        # The sensed T1 leave's T1s are awake inside their sensing radius: the game moves them
        # toward the player (monster-processor.cpp:701), so the leave is not held for them.
        awake = wyrm(35, 85, asleep=False)
        snapshot = board(monsters=[awake])
        policy = fresh_policy(self, snapshot)
        _, merged = ask(policy, snapshot, leave(), lambda *_: None)
        self.assertIsNotNone(hunted_fetch.refusal(policy, merged, leaving=(awake,)))
        self.assertIsNone(hunted_fetch.key(policy, merged, leaving=(awake,)))
        # DECLARED CONSTRUCTED: its casts read as no threat now, so the move alone refuses.
        with mock.patch.object(deep_t1_verdict, "threatens_now", return_value=False):
            self.assertEqual(hunted_fetch.refusal(policy, merged, leaving=(awake,)), "leave-t1-moves")
            self.assertIsNone(hunted_fetch.refusal(policy, merged))

    def test_the_stuck_ladder_walks_to_the_ring_before_recall(self):
        # (c): off the stairs, the leave's frontier tour past its bound reads Recall today.
        snapshot = board(here=Position(10, 12), upstairs=False, monsters=[wyrm(35, 85)])
        policy = fresh_policy(self, snapshot)
        setattr(policy, deep_teleport.LEAVE_TOUR_MEMORY,
                (snapshot.floor_key, deep_teleport.LEAVE_FRONTIER_STEPS, None, None))
        key, _merged = ask(policy, snapshot, leave(), deep_teleport.stuck_key)
        self.assertIn(key, STEPS_EAST)
        self.assertEqual(policy.last_reason, hunted_fetch.STUCK_REASON)

    def test_the_stuck_ladder_reads_recall_without_a_hunted_item(self):
        # The same board with no ring: today's Recall (the revert's answer above).
        snapshot = board(here=Position(10, 12), upstairs=False, monsters=[wyrm(35, 85)], ring=False)
        policy = fresh_policy(self, snapshot)
        setattr(policy, deep_teleport.LEAVE_TOUR_MEMORY,
                (snapshot.floor_key, deep_teleport.LEAVE_FRONTIER_STEPS, None, None))
        ask(policy, snapshot, leave(), deep_teleport.stuck_key)
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_RECALL_REASON)

    def test_d_the_spent_bound_gives_today_s_leave(self):
        snapshot = board(monsters=[wyrm(35, 85)])
        policy = fresh_policy(self, snapshot)
        hunt_items._memory(policy, snapshot)["decisions"] = hunt_items.WALK_DECISIONS_MAX
        key, merged = ask(policy, snapshot, leave(), deep_t1_verdict.key)
        self.assertEqual(key, UP_STAIRS_KEY)
        self.assertEqual(hunted_fetch.report(policy, merged)["why"], "budget")

    def test_e_hunt_not_active_is_unchanged(self):
        snapshot = board(monsters=[wyrm(35, 85)])
        policy = fresh_policy(self, snapshot)
        with mock.patch.object(depth_gap_gear, "speed_row", return_value=None):
            key, merged = ask(policy, snapshot, leave(), deep_t1_verdict.key)
            self.assertEqual(hunted_fetch.piles(policy, merged), frozenset())
        self.assertEqual(key, UP_STAIRS_KEY)

    def test_a_route_cell_in_a_sleeping_t1_s_lethal_line_is_refused(self):
        # The sleeper beside the route: its cells within CONTACT and in its lethal line are kept
        # off; every cell of the route planned is clear of them.
        sleeper = wyrm(14, 30)
        snapshot = board(monsters=[sleeper])
        policy = fresh_policy(self, snapshot)
        _, merged = ask(policy, snapshot, leave(), lambda *_: None)
        route, avoided = hunted_fetch.safe_route(policy, merged, [], frozenset({RING}), (), None)
        self.assertTrue(avoided)
        from hengbot import t1_spell_range
        t1s = t1_spell_range.known_t1s(policy, merged)
        self.assertTrue(t1s)
        for cell in route:
            self.assertFalse(hunted_fetch._refused(policy, merged, cell, (), t1s, {}))

    def test_the_arrival_line_counts_the_known_and_the_fetched(self):
        snapshot = board()
        policy = fresh_policy(self, snapshot)
        ask(policy, snapshot, leave(), lambda *_: None)
        self.assertEqual(hunted_fetch.report(policy, snapshot), {"kn": 1, "fe": 0, "ab": 1, "why": "", **NO_FATE})
        taken = board(here=RING, ring=False, turn=4993700)
        # The game's pickup line (src/inventory/player-inventory.cpp:214), the fetch's evidence
        # (hunted-fetch-abandon-1222).
        taken = replace(taken, grids={**taken.grids, RING: grid(RING.y, RING.x)},
                        messages=("スピードの指輪 {未鑑定}(f)を持っている。",))
        ask(policy, taken, leave(), lambda *_: None)
        counts = hunted_fetch.report(policy, taken)
        self.assertEqual(counts, {"kn": 1, "fe": 1, "ab": 0, "why": "", **NO_FATE})
        arrivals = arrival_record.Arrivals()
        arrivals.open = {"t": 1}
        arrivals.note_hunted(counts)
        self.assertEqual(arrivals.open["hf"], counts)


if __name__ == "__main__":
    unittest.main()
