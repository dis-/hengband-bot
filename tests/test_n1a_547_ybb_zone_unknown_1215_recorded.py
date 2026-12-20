"""An immobile summoner's zone reads the unexplored grids open (n1-a life-547, 2026-12-15).

Recorded (tests/extract_n1a_deaths_1215_fixture.py ``death547``, ``n1a-deaths-1215-death547``):
n1-a life-547 (Amberite Chaos Warrior Lv35, HP 652, build a83b0a9e6) died on Angband 47F at
2026-12-15 14:12:27 (turn 5356913, HP -12).  忍耐強きもの『イブ=ツトゥル』 (race 706:
NEVER_MOVE, speed +10, 3025 HP, 1_IN_4 BR_NUKE / BR_CHAO / S_DEMON / S_UNDEAD / TELE_TO, lib/edit
MonraceDefinitions.jsonc) was awake at (9,41), known by telepathy from the capture's start: the
immobile-summoner owner remembered it (policy_combat ``_immobile_summoner_key``).  The bot kept
``explore`` (decisions 48019-48063, walking (23,25) <-> (13,30) and up to (5,33)), then stepped
'7' to (4,32) and '7' to (3,31) on the shallow lava; the nuke and chaos breaths and the lava
burns took HP 625 to -12.

The grids between (9,41) and (3,31) were unexplored.  The zone (the cells the summoner's line of
fire reaches, a routing veto for every owner) was read with ``line_of_fire.straight_line``, which
reads an unknown grid as a wall: the zone held 0 to 11 grids, never the walk's cells.  Now the
zone is the game's projectable() with the unknown grids open (owner 2026-11-08 「未知のマスを壁と
見ない」, the danger reading): on the same boards it holds (4,32) and (3,31), the walk outside it
is spent and the owner leaves the floor (``summoner:recall``) from turn 5356840.

Pins: (a) the record; (b) the board of turn 5356908 (at (4,32)): (3,31) is in the zone and the
step '7' into it is not taken (unfixed: ``('7', 'explore')``, zone 11 grids without it); (c) the
board of turn 5356840 (at (12,30), outside the zone): the owner's exit (unfixed: ``('8',
'explore')``).

DECLARED RECONSTRUCTED: a fresh production policy primed on the capture's first board, every
recorded knowledge line consumed in order and every recorded board decided in order (decisions
whose keys differ from the record still see the recorded next board).  DECLARED CONSTRUCTED: the
skill list marked read before each decision (``_skill_exp_cache``: the capture holds no ``~f``
answer).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run
# DECLARED CONSTRUCTED (2026-12-20): the max HP row of 80F+ and the level row of 45-49F taken as met
# for the recorded boards (tests/support/growth_rows.py); the boards themselves are unchanged.
from tests.support.growth_rows import setUpModule, tearDownModule  # noqa: F401,E402

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.cli import _consume_response_sequence
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-deaths-1215-death547"
BOARDS = ("player_turn", "store")
YIBB = 706
YIBB_AT = Position(9, 41)
LAVA_STEP_TURN = 5356908   # at (4,32): recorded '7' to (3,31)
EXIT_TURN = 5356840        # at (12,30): recorded '8' explore


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _line_of(turn):
    return next(line for line, raw in enumerate(RESPONSES)
                if raw.get("type") in BOARDS and raw.get("turn") == turn)


class YibbZoneTest(unittest.TestCase):
    def replay(self, upto):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        primed = False
        for raw in RESPONSES[:upto]:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
                continue
            if not primed:
                policy.prime(parse_snapshot(copy.deepcopy(raw), MONRACE))
                primed = True
            self.decide(policy, raw)
        return policy

    @staticmethod
    def decide(policy, raw):
        board = parse_snapshot(copy.deepcopy(raw), MONRACE)
        policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
        board = policy.with_known_skill_exp(board)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        by_turn = {row["turn"]: (row["key"], row["reason"]) for row in DECISIONS}
        self.assertEqual(by_turn[LAVA_STEP_TURN], ("7", "explore"))
        self.assertEqual(by_turn[EXIT_TURN], ("8", "explore"))
        board = parse_snapshot(copy.deepcopy(RESPONSES[_line_of(LAVA_STEP_TURN)]), MONRACE)
        self.assertEqual(board.player.position, Position(4, 32))
        yibb = [monster for monster in (*board.visible_monsters, *board.detected_monsters)
                if monster.race_id == YIBB]
        self.assertEqual([(monster.position, monster.asleep) for monster in yibb],
                         [(YIBB_AT, False)])
        # The bolt path (9,41) -> (3,31) crosses these unexplored grids, then open floor and lava.
        for cell in (Position(8, 40), Position(8, 39), Position(7, 38), Position(7, 37)):
            grid = board.grid_at(cell)
            self.assertTrue(grid is None or not grid.known, cell)

    # (b) ----------------------------------------------------------------------------------
    def test_the_lava_cell_is_in_the_zone(self):
        line = _line_of(LAVA_STEP_TURN)
        policy = self.replay(line)
        key, reason = self.decide(policy, RESPONSES[line])
        # Unfixed: ('7', 'explore'), the zone 11 grids without (3,31).
        self.assertIn(Position(3, 31), policy._immobile_summoner_avoid_cells)
        self.assertNotEqual(key, "7", reason)

    # (c) ----------------------------------------------------------------------------------
    def test_the_owner_leaves_the_floor(self):
        line = _line_of(EXIT_TURN)
        policy = self.replay(line)
        key, reason = self.decide(policy, RESPONSES[line])
        # Unfixed: ('8', 'explore').
        self.assertNotIn(Position(12, 30), policy._immobile_summoner_avoid_cells)
        self.assertEqual(reason, "summoner:recall", key)


if __name__ == "__main__":
    unittest.main()
