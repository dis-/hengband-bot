"""Landed blows that never hurt are measured as no melee (n1-c life-238, 2026-12-14).

Recorded (tests/extract_n1c_238_town_death_1214_fixture.py, ``n1c-238-town-death-1214``): n1-c
life-238 (Zombie Magic-Eater, quick-start template, build bot-a5b8789e3) left Quest 1 by the stair
at HP 21 (decision 972, emergency:stairs-quest-fail), rested to 117 in town, walked to report the
failure and at decision 1021 (turn 89210) the town hunt (``_town_kill_mob_key``) turned to a
sleeping 貧しげな傭兵 (race 17: level 0, 5d8 HP, one 1d10 blow).  Its duel projection
(``_town_monster_unbeatable`` -> ``_duel_fight_viable``) counted the main hand's 18.4 damage an
action against 22 HP.  The character's blows landed 44 times (``貧しげな傭兵を攻撃した。``) and
the mercenary's health band stayed ``unhurt`` on every board (the screen's health bar was full at
the death); its earlier 54 landed blows at a 汚いイタズラ小僧 (race 1, 1d4 HP, decisions 730-797)
never killed it either.  The melee went on from HP 117 to 43, then the town last stand
(town_last_stand, owner 2026-10-31: nothing to heal or escape with) answered with 20 more blows
(flee:cornered-attack, emergency:cornered-attack) to the death at turn 89671.

Now melee_effect measures the landed blows: FUTILE_LANDED of them in a row that leave their target
unhurt make attack_expectation ``blows_cannot_hurt`` true, so the duel projection's main hand
counts nothing (``_unique_fight_projection``) and the last stand does not melee (its ranged
order alone, else the flee step).

Pins: (a) on the hunt's first mercenary board, with the urchin's record, the main hand alone no
longer wins the duel; the hunt's verdict rests on the ranged order (the absorbed missile the life
fired on Quest 1, ``mBp``), so it still walks there; (b) replaying the recorded fight, the record
crosses FUTILE_LANDED within it (HP 102) and the first low-HP board (decision 1058, HP 43) is no
blow but the missile; (c) without a record (melee that works) the hunt walks to the mercenary as
recorded.

DECLARED RECONSTRUCTED: a fresh production policy (the capture holds no restorable checkpoint),
the recorded character line consumed first and the first town board primed.  DECLARED
CONSTRUCTED (pin a): the record the urchin fight leaves -- the worn weapons of the board and the
landed blows counted from the recorded messages of decisions 700-800; the boards of that fight
are not in the capture, so the urchin's band is not read (it was never killed by melee).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import melee_effect
from hengbot.cli import _consume_response_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-238-town-death-1214"
HUNT_TURN = 89210       # decision 1021: town:kill-mob-approach '4' toward the mercenary
FIGHT_TURN = 89312      # decision 1032: the first blow
LOW_HP_TURN = 89554     # decision 1058: HP 43, flee:cornered-attack '1'
DEATH_TURN = 89671
MERCENARY = 17
CORNERED = ("flee:cornered-attack", "emergency:cornered-attack")


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
BOARDS = [raw for raw in RESPONSES if raw.get("type") == "player_turn"]
BY_TURN = {raw["turn"]: raw for raw in BOARDS}
DECISION_AT = {row["turn"]: row for row in DECISIONS}


def _urchin_landed() -> int:
    """The urchin fight's landed blows, from the recorded messages (pin a's construction)."""
    return sum(melee_effect._landed(row["messages"]).get("汚いイタズラ小僧", 0)
               for row in DECISIONS if 700 <= row["sequence"] <= 800)


class TownDeath238Test(unittest.TestCase):
    def policy(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy.prime(self.board(HUNT_TURN))
        for raw in RESPONSES:
            if raw.get("type") != "player_turn":
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        # The life had read its skill list and Magic-Eater lists long before these boards.
        policy._skill_exp_cache = (0, 0, self.board(HUNT_TURN).player.level,
                                   policy._town_visit_epoch)
        policy._me_power_resume_reads = False
        # DECLARED CONSTRUCTED: the Home list (read in the life, not in the capture), empty.
        policy._equipment_catalog.complete_home_scan(())
        return policy

    @staticmethod
    def board(turn):
        return parse_snapshot(copy.deepcopy(BY_TURN[turn]), MONRACE)

    @staticmethod
    def decide(policy, board):
        board = policy.with_known_skill_exp(board)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
        return key, policy.last_reason

    # the record ------------------------------------------------------------------------------
    def test_the_record(self):
        self.assertEqual((DECISIONS[-1]["turn"], DECISIONS[-1]["reason"], DECISIONS[-1]["hp"]),
                         (DEATH_TURN, "emergency:cornered-attack", 4))
        self.assertEqual((DECISION_AT[HUNT_TURN]["key"], DECISION_AT[HUNT_TURN]["reason"]),
                         ("4", "town:kill-mob-approach"))
        self.assertEqual((DECISION_AT[LOW_HP_TURN]["reason"], DECISION_AT[LOW_HP_TURN]["hp"]),
                         ("flee:cornered-attack", 43))
        landed = 0
        for turn in sorted(BY_TURN):
            if FIGHT_TURN < turn <= DEATH_TURN:
                board = self.board(turn)
                self.assertTrue(board.in_town)
                mercenary = [m for m in board.visible_monsters if m.race_id == MERCENARY]
                self.assertEqual([m.health for m in mercenary], ["unhurt"], turn)
                landed += melee_effect._landed(board.messages).get("貧しげな傭兵", 0)
        self.assertEqual(landed, 44)
        self.assertEqual(_urchin_landed(), 54)
        self.assertFalse(any("イタズラ小僧" in message and ("死んだ" in message or "倒した" in message)
                             for row in DECISIONS if 700 <= row["sequence"] <= 800
                             for message in row["messages"]))

    # (a) -------------------------------------------------------------------------------------
    def test_with_the_urchin_record_the_duel_counts_no_blow(self):
        policy = self.policy()
        board = self.board(HUNT_TURN)
        setattr(policy, melee_effect.RECORD, (melee_effect._weapons(board), _urchin_landed()))
        mercenary = next(m for m in board.visible_monsters if m.race_id == MERCENARY)
        # Unfixed: the main hand's 18.4 an action wins the duel alone.
        self.assertFalse(policy._duel_fight_viable(board, mercenary, board.player.hp))
        # The hunt's verdict now rests on the ranged order alone (the absorbed missile, mBp):
        # it still walks to the mercenary, and beside it the answer is no blow (pin b).
        self.assertFalse(policy._town_monster_unbeatable(board, mercenary))
        self.assertEqual(self.decide(policy, board), ("4", "town:kill-mob-approach"))

    # (b) -------------------------------------------------------------------------------------
    def test_the_fight_is_measured_and_the_low_hp_board_strikes_no_blow(self):
        policy = self.policy()
        crossed = None
        for turn in sorted(BY_TURN):
            if FIGHT_TURN <= turn < LOW_HP_TURN:
                self.decide(policy, self.board(turn))
                if crossed is None and melee_effect.futile(policy, self.board(turn)):
                    crossed = (turn, DECISION_AT[turn]["hp"])
        self.assertIsNotNone(crossed)
        self.assertGreaterEqual(crossed[1], 100)  # measured while HP was still 100+ of 117
        key, reason = self.decide(policy, self.board(LOW_HP_TURN))
        # Unfixed: the recorded ('1', 'flee:cornered-attack'), a blow at the mercenary (36,116).
        self.assertNotIn(reason, CORNERED + ("melee",), (key, reason))
        print("n1c-238 (b):", crossed, repr(key), reason)

    # (c) -------------------------------------------------------------------------------------
    def test_without_a_record_the_hunt_walks_to_the_mercenary(self):
        policy = self.policy()
        self.assertEqual(self.decide(policy, self.board(HUNT_TURN)), ("4", "town:kill-mob-approach"))
        self.assertEqual(policy._town_hunt_commit[1], MERCENARY)


if __name__ == "__main__":
    unittest.main()
