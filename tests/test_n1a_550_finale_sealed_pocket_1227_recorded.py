"""n1-a life-550 (Chaos Warrior, Mana Storm), Angband 99F, 2026-12-27 20:19:35-20:20, loop-detected.

After a *Destruction* the teleport landed in a pocket of five floor cells, (1,51) (1,52) (2,52)
(2,53) (3,51), every other grid around them a known wall.  The Wands of Stone to Mud were empty (an
Arch-Lich's UN_POWER touch on 25093371), the last-seen cell of Oberon was dropped for want of a melt
and the search lap walked eight steps over the five cells, again and again.  Coordinator 2026-12-27:
the ordinary *Destruction* at the player opens the pocket; with none usable, or the target shown
inside the circle, the battle's Teleportation.

The record: ``fixtures/n1a-550-finale-sealed-pocket-1227`` (every board of the capture, and the keys
and reasons of its decisions).  DECLARED: the policy is the town arrival's of
``n1a-550-finale-requirement-1227`` with the finale's preparation marked done; the battle starts in
its battle phase on the first board; the replay is open-loop (the recorded boards do not show the
new keys' effects, so a *Destruction* shows no flash and its next ask falls back)."""
import contextlib
import copy
import gzip
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import (
    angband_finale_battle, destruction_use, finale_prep, pingpong_guard, quest_target_search,
    realm_spells, sealed_pocket,
)
from hengbot.model import Position, parse_snapshot
from hengbot.policy import HengbotPolicy
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
RECORD = FIXTURES / "n1a-550-finale-sealed-pocket-1227"
POCKET = {Position(1, 51), Position(1, 52), Position(2, 52), Position(2, 53), Position(3, 51)}
OBERON = 860            # MonraceDefinitions.jsonc
LOOP_FROM = 25095803    # the last-seen cell dropped ("no-melt"): the lap's first step
LAP = "quest-search:loop"
OPENED = ("mbg", "emergency:destruction:angband-finale-sealed-pocket:realm-spell")
TELEPORT = "angband-finale:teleport"


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def started(testcase):
    directory = TemporaryDirectory(ignore_cleanup_errors=True)
    testcase.addClassCleanup(directory.cleanup)
    policy, _, _ = load(FIXTURES / "n1a-550-finale-requirement-1227", Path(directory.name))
    phase = finale_prep.phase(policy)
    phase.step, phase.lifted, phase.stopped = finale_prep.DONE, True, None
    return policy


def parsed(policy, row):
    return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(row), policy._monrace_knowledge))


def began(policy, board):
    policy.prime(board)
    angband_finale_battle.battle(policy, board).phase = angband_finale_battle.BATTLE


def answer(policy, board):
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    if key:
        policy.confirm_key_posted(key)
    return key, policy.last_reason


class SealedPocket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.boards = rows("state.jsonl.gz")
        cls.lap = [row for row in rows("decisions.jsonl.gz")
                   if (row["turn"] or 0) >= LOOP_FROM and row["reason"] == LAP]
        cls.policy, cls.answers = started(cls), []
        for row in cls.boards:
            if row["type"] == "spell_list":
                realm_spells.observe_list(cls.policy, row)
            elif row["type"] == "player_turn":
                board = parsed(cls.policy, row)
                if not cls.answers:
                    began(cls.policy, board)
                cls.answers.append((board, *answer(cls.policy, board)))
                if board.turn == LOOP_FROM:
                    cls.last_seen = angband_finale_battle.battle(cls.policy, board).last_seen

    def one(self, change=None):
        """(a new policy that has the spell lists and the map of the boards before ``LOOP_FROM``, that
        turn's board)."""
        policy = started(type(self))
        for row in self.boards:
            if row["type"] == "spell_list":
                realm_spells.observe_list(policy, row)
            elif row["type"] == "player_turn":
                if row["turn"] == LOOP_FROM:
                    break
                board = parsed(policy, row)
                if getattr(policy, angband_finale_battle.MEMORY, None) is None:
                    began(policy, board)
                policy._with_grid_memory(board)
        row = copy.deepcopy(row)
        if change is not None:
            change(row)
        return policy, parsed(policy, row)

    def test_the_record(self):
        self.assertEqual(len(self.lap), 38)
        self.assertEqual({Position(row["position"]["y"], row["position"]["x"]) for row in self.lap},
                         POCKET)
        keys = [row["key"] for row in self.lap]
        self.assertTrue(all(key == keys[index % 8] for index, key in enumerate(keys)), keys)
        for board, _, _ in self.answers:
            if board.turn >= LOOP_FROM:
                shown = self.policy._with_grid_memory(board)
                self.assertEqual(set(sealed_pocket.sealed_region(self.policy, shown)), POCKET)
                self.assertEqual(sealed_pocket.melt_charges(self.policy, shown), 0)

    def test_the_pocket_is_never_walked_round(self):
        looped = [(board.turn, key, reason) for board, key, reason in self.answers
                  if board.turn >= LOOP_FROM]
        self.assertEqual(looped[0][1:], OPENED)
        self.assertFalse([row for row in looped if row[2].startswith("quest-search:")])

    def test_the_last_seen_cell_is_kept(self):
        """Oberon was last shown at (24,30): not given up for want of a melt (the record did)."""
        self.assertEqual(self.last_seen and tuple(self.last_seen), (24, 30))

    def test_the_search_makes_no_lap_and_the_pocket_answers(self):
        """The search's own ask (``_lost_key``, the melee battle's too): no lap in the sealed region.
        DECLARED CONSTRUCTED: the Rods of Detection all charging."""
        # DECLARED CONSTRUCTED: the rods' charging count
        def spent(row):
            rod = next(item for item in row["inventory"] if item["name"].startswith("全感知のロッド"))
            rod["charging"], rod["charging_count"] = True, rod["count"]
        policy, board = self.one(spent)
        board = policy._with_grid_memory(board)
        self.assertIsNone(quest_target_search.loop_key(policy, board))
        self.assertEqual(angband_finale_battle._lost_key(policy, board), OPENED[0])
        self.assertEqual(policy.last_reason, OPENED[1])

    def test_the_first_ask_is_the_destruction(self):
        policy, board = self.one()
        self.assertEqual(answer(policy, board), OPENED)

    def test_a_failed_cast_is_cast_again(self):
        """DECLARED CONSTRUCTED: the next board shows the cast's failure."""
        # DECLARED CONSTRUCTED: the next board's messages
        policy, board = self.one()
        self.assertEqual(answer(policy, board), OPENED)
        row = copy.deepcopy(next(row for row in self.boards if row["type"] == "player_turn"
                                 and row["turn"] == LOOP_FROM))
        row["turn"] = LOOP_FROM + 2
        row["messages"] = ["呪文をうまく唱えられなかった！"]
        self.assertEqual(answer(policy, parsed(policy, row)), OPENED)

    def test_with_no_destruction_usable_the_battle_teleports(self):
        """DECLARED CONSTRUCTED: no MP for the realm spell and no staff (the scrolls stay)."""
        # DECLARED CONSTRUCTED: the MP and the staves of *Destruction*
        def bare(row):
            row["player"]["mp"] = 0
            row["inventory"] = [item for item in row["inventory"] if "*破壊*の杖" not in item["name"]]
        policy, board = self.one(bare)
        key, reason = answer(policy, board)
        self.assertEqual((key[0], reason), ("r", TELEPORT))
        self.assertIn("sealed-pocket", angband_finale_battle.battle(policy, board).escape["rules"])

    def test_the_target_inside_the_circle_is_not_taken_in(self):
        """DECLARED CONSTRUCTED: Oberon shown 14 cells away beyond the rock (the *Destruction* would
        heal it)."""
        # DECLARED CONSTRUCTED: the shown target's cell
        def near(row):
            shown = next(row for row in self.boards if row["type"] == "player_turn" and any(
                monster["race_id"] == OBERON for monster in row["detected_monsters"]))
            oberon = copy.deepcopy(next(monster for monster in shown["detected_monsters"]
                                        if monster["race_id"] == OBERON))
            player = row["player"]
            oberon["y"], oberon["x"] = player["y"] + 14, player["x"]
            row["detected_monsters"] = [oberon]
        policy, board = self.one(near)
        target = angband_finale_battle.target_monster(board)
        self.assertIsNotNone(target)
        _key, reason = answer(policy, board)
        self.assertEqual(reason, TELEPORT)

    def test_the_livelock_leave_opens_the_pocket(self):
        """The ping-pong guard's escalation asks ``_navigation_livelock_key``: no visible stop."""
        policy, board = self.one()
        board = policy._with_grid_memory(board)
        policy._nav_exhausted = True
        self.assertEqual(policy._navigation_livelock_key(board), OPENED[0])
        self.assertEqual(policy.last_reason, OPENED[1])

    def test_the_guard_sees_the_recorded_round(self):
        """The eight recorded moves over five cells, twice, are the guard's round."""
        boards = {board.turn: board for board, _, _ in self.answers}
        policy, reports = HengbotPolicy(), []
        for row in self.lap:
            board = boards[row["turn"]]
            pingpong_guard.observe(policy, board)
            reports.append(pingpong_guard.report(policy))
            policy._decision_entry_reason = row["reason"]
            pingpong_guard.note_emitted(policy, board, row["key"])
            policy._decision_sequence += 1
        self.assertEqual(reports[:16], [None] * 16)
        self.assertEqual(reports[16], "pingpong:" + "/".join([LAP] * 8))


if __name__ == "__main__":
    unittest.main()
