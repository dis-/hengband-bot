"""A digger left in the off hand comes off before the cornered blow (n1-a life-548, 2026-12-15).

Recorded (tests/extract_n1a_deaths_1215_fixture.py ``swarm548``, ``n1a-deaths-1215-swarm548``):
n1-a life-548 (Amberite Chaos Warrior Lv1, HP 51, build a83b0a9e6) mined Yeek cave 1F with a
shovel in each hand (fundraise:dig-to-treasure).  A 蟲の大群 (race 38: 2d2 HP, AC 4, speed +10,
BITE 1d5 / STING 1d5, not a breeder) came beside it at (40,44).  Decision 330 struck ('2', melee,
two shovels), 331 re-armed the main hand ('wga', melee:restore-weapon: ブロード・ソード into the
main hand, the off-hand shovel kept), and from 332 the survival rung (emergency:cornered-attack,
no Teleportation scroll, no Recall, the swarm faster) struck five times with ブロード・ソード
beside シャベル: the dump reads 打撃修正 (-73,+2) / (-78,+2) (player-status.cpp
calc_double_weapon_penalty), nearly every blow missed and HP 41 -> 0 at decision 339.

The contact re-arm takes the off-hand digger off on the board after the wield
(``_restore_mining_combat_hand_key``, sub_hand ``take_back``); the survival rung's blow took
that board.  Now every blow answer (combat_answer ``_stray_digger_off``) takes such a digger off
first.

Pins: (a) the record (the off-hand shovel on the board of decision 332, the recorded blow);
(b) decision 332's board: the takeoff of the sub hand (unfixed: ``('2',
'emergency:cornered-attack')``); (c) the board after the takeoff strikes.

DECLARED RECONSTRUCTED: a fresh production policy fed every recorded response from the
capture's first line (mid-run on 1F) and decided on every recorded board before the pinned one.
DECLARED CONSTRUCTED: the skill list marked read before each decision (``_skill_exp_cache``: the
capture holds no ``~f`` answer); (c)'s board is decision 332's board with the shovel moved from the sub
hand to the pack and the turn advanced.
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

from hengbot.cli import _consume_response_sequence
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-deaths-1215-swarm548"
BOARDS = ("player_turn", "store")
CORNERED = 332  # the decision whose board first had the sword beside the shovel
SHOVEL = "シャベル"


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _line_of(sequence):
    turn = next(row["turn"] for row in DECISIONS if row["sequence"] == sequence)
    return next(index for index, raw in enumerate(RESPONSES)
                if raw.get("type") in BOARDS and raw.get("turn") == turn)


class StrayDiggerTest(unittest.TestCase):
    def policy(self, upto):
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
        # Constructed: the skill list read (the capture starts mid-run with no ``~f`` answer).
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
        line = _line_of(CORNERED)
        hands = {item["slot"]: item["name"] for item in RESPONSES[line]["equipment"]}
        self.assertTrue(hands["sub_hand"].startswith(SHOVEL))
        self.assertFalse(hands["main_hand"].startswith(SHOVEL))
        row = next(row for row in DECISIONS if row["sequence"] == CORNERED)
        self.assertEqual((row["key"], row["reason"]), ("2", "emergency:cornered-attack"))
        self.assertTrue(any(monster["race_id"] == 38 for monster in RESPONSES[line]["visible_monsters"]))

    # (b) ----------------------------------------------------------------------------------
    def test_the_digger_comes_off_first(self):
        line = _line_of(CORNERED)
        policy = self.policy(line)
        key, reason = self.decide(policy, RESPONSES[line])
        # Unfixed: ('2', 'emergency:cornered-attack') with the shovel in the sub hand.
        self.assertEqual(reason, "melee:restore-weapon")
        self.assertTrue(key.startswith("t"), key)

    # (c) ----------------------------------------------------------------------------------
    def test_the_blow_follows(self):
        line = _line_of(CORNERED)
        policy = self.policy(line)
        self.decide(policy, RESPONSES[line])
        after = copy.deepcopy(RESPONSES[line])
        shovel = next(item for item in after["equipment"] if item["slot"] == "sub_hand")
        after["equipment"] = [item for item in after["equipment"] if item["slot"] != "sub_hand"]
        after["inventory"].append(dict(shovel, slot=chr(ord("a") + len(after["inventory"]))))
        after["turn"] += 10
        after["messages"] = []
        key, reason = self.decide(policy, after)
        self.assertNotEqual(reason, "melee:restore-weapon")
        self.assertEqual(key, "2", reason)


if __name__ == "__main__":
    unittest.main()
