"""A shovel in each hand goes back to the weapon before the cornered blow (n1-a life-549, 1215).

Recorded (tests/extract_n1a_deaths_1215_fixture.py ``swarm549``, ``n1a-deaths-1215-swarm549``):
n1-a life-549 (Amberite Chaos Warrior Lv1, HP 51, build bot-5ec8b1902) died on Yeek cave 1F at
2026-12-15 16:20:07 to 巨大ハツカネズミ (race 27: 1d3 HP, speed +0, BITE 1d5, MULTIPLY, lib/edit
MonraceDefinitions.jsonc).  The mining run wore a shovel in each hand (decisions 256-258
fundraise:wield-digging-tool 'ta' 'wh' 'why', the second with 「二刀流で戦いますか？」 y: both
shovels add to the digging, player-status.cpp calc_skill_dig), the broad sword in the pack
(slot g).  Decision 268 struck ('3', melee) and 269-277 struck nine times
(emergency:cornered-attack, the emergency ladder with no relocation, no Recall, no up-stair route
and no flee step): every blow missed, HP 51 -> 0.

The blow answer's re-arm (combat_answer, 1c558fb9fd) answered only a digger beside a main-hand
weapon; here both hands held one.  Now every blow answer asks the re-arm whenever a weapon hand
holds a digger: the broad sword into the main hand, then the off-hand shovel off, then the blow.

Pins: (a) the record; (b) decision 268's board (the first blow) and decision 269's board with 268
undecided (the survival rung's blow): the sword is wielded first (unfixed: ``('3', 'melee')``, ``('6',
'emergency:cornered-attack')``); (c) that board with the sword in the main hand: the off-hand
shovel comes off; (d) that board with the sword alone: the blow.

DECLARED RECONSTRUCTED: a fresh production policy primed on the capture's first board, every
recorded knowledge line consumed and every recorded board decided in order (decisions whose keys
differ from the record still see the recorded next board).  DECLARED CONSTRUCTED: the skill list
marked read before each decision (``_skill_exp_cache``: the capture holds no ``~f`` answer);
(c) and (d) are decision 269's board with the hands moved as named (sword from pack slot g;
shovels to the pack's end) and the turn advanced.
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

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-deaths-1215-swarm549"
BOARDS = ("player_turn", "store")
FIRST_BLOW = 268
CORNERED = 269
SHOVEL = "シャベル"
SWORD = "ブロード・ソード"
RESTORE = "melee:restore-weapon"


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _line_of(sequence):
    turn = next(row["turn"] for row in DECISIONS if row["sequence"] == sequence)
    return next(index for index, raw in enumerate(RESPONSES)
                if raw.get("type") in BOARDS and raw.get("turn") == turn)


def _hands(raw):
    return {item["slot"]: item["name"] for item in raw["equipment"]
            if item["slot"] in ("main_hand", "sub_hand")}


# TEST_FAKERY_LINT_ALLOW: recorded-mutated: (c)/(d) are declared constructed hands on board 269; (b) proves the fix on the captured boards unmodified
def _moved(raw, *, sword_in_main: bool, shovels_off: tuple):
    """``raw`` with the sword wielded from the pack and the named hands' shovels in the pack."""
    board = copy.deepcopy(raw)
    pack = board["inventory"]
    if sword_in_main:
        sword = next(item for item in pack if item["name"].startswith(SWORD))
        pack.remove(sword)
        main = next(item for item in board["equipment"] if item["slot"] == "main_hand")
        board["equipment"].remove(main)
        board["equipment"].append(dict(sword, slot="main_hand"))
        pack.append(main)
    for slot in shovels_off:
        worn = next(item for item in board["equipment"] if item["slot"] == slot)
        board["equipment"].remove(worn)
        pack.append(worn)
    for index, item in enumerate(pack):
        item["slot"] = chr(ord("a") + index)
    board["turn"] += 10
    board["messages"] = []
    return board


class TwoShovelsCorneredTest(unittest.TestCase):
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
        raw = RESPONSES[_line_of(CORNERED)]
        hands = _hands(raw)
        self.assertTrue(hands["main_hand"].startswith(SHOVEL))
        self.assertTrue(hands["sub_hand"].startswith(SHOVEL))
        self.assertTrue(any(item["name"].startswith(SWORD) for item in raw["inventory"]))
        self.assertTrue(any(monster["race_id"] == 27 for monster in raw["visible_monsters"]))
        rows = [(row["key"], row["reason"]) for row in DECISIONS if row["sequence"] >= CORNERED]
        self.assertEqual(rows, [("6", "emergency:cornered-attack")] * 9)

    # (b) ----------------------------------------------------------------------------------
    def test_the_sword_comes_first(self):
        line = _line_of(FIRST_BLOW)
        policy = self.replay(line)
        key, reason = self.decide(policy, RESPONSES[line])
        # Unfixed: ('3', 'melee') with a shovel in each hand.
        self.assertEqual(reason, RESTORE, key)
        self.assertTrue(key.startswith("w"), key)

    def test_the_cornered_blow_asks_the_sword_too(self):
        # Constructed order: decision 268's board is consumed undecided, so the survival rung's
        # board 269 is the first blow (the re-arm decided on 268 would be pending there).
        policy = self.replay(_line_of(FIRST_BLOW))
        line = _line_of(CORNERED)
        key, reason = self.decide(policy, RESPONSES[line])
        # Unfixed: ('6', 'emergency:cornered-attack') with a shovel in each hand.
        self.assertEqual(reason, RESTORE, key)
        self.assertTrue(key.startswith("w"), key)

    # (c) ----------------------------------------------------------------------------------
    def test_the_off_hand_shovel_then_comes_off(self):
        line = _line_of(CORNERED)
        policy = self.replay(line)
        self.decide(policy, RESPONSES[line])
        key, reason = self.decide(policy, _moved(RESPONSES[line], sword_in_main=True,
                                                 shovels_off=()))
        self.assertEqual(reason, RESTORE, key)
        self.assertTrue(key.startswith("t"), key)

    # (d) ----------------------------------------------------------------------------------
    def test_the_blow_follows(self):
        line = _line_of(CORNERED)
        policy = self.replay(line)
        self.decide(policy, RESPONSES[line])
        key, reason = self.decide(policy, _moved(RESPONSES[line], sword_in_main=True,
                                                 shovels_off=("sub_hand",)))
        self.assertNotEqual(reason, RESTORE, key)
        self.assertEqual(key, "6", reason)


class WormSwarmTwoShovelsTest(unittest.TestCase):
    """The recorded worm swarm of 2026-09-21 (tests/fixtures/choke-hold-lower-bound-20260921.jsonl,
    also replayed by test_policy_combat ``test_recorded_worm_swarm_below_ten_percent_never_starts_choke``)
    wears a shovel in each hand: its first contact now re-arms (``_digger_off``) where it struck
    ('7', 'melee') before.  The rest of that test's pins hold: no choke hold, no wait."""

    def test_first_contact_rearms_and_no_choke_starts(self):
        from hengbot.policy import HengbotPolicy
        capture = Path(__file__).with_name("fixtures") / "choke-hold-lower-bound-20260921.jsonl"
        knowledge = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        policy = HengbotPolicy(monrace_knowledge=knowledge)
        decisions = []
        first = None
        for line in capture.read_text(encoding="utf-8").splitlines():
            snapshot = parse_snapshot(json.loads(line), knowledge)
            first = first or snapshot
            key = policy.choose_key(snapshot)
            decisions.append((snapshot.turn, key, policy.last_reason))

        # Both weapon hands hold a digger on the first contact board.
        worn = [item for item in first.equipment if item.slot in {"main_hand", "sub_hand"}]
        self.assertTrue(worn and all(item.is_digging_tool for item in worn), worn)
        # Its decision is the re-arm: wield the pack's melee weapon (wield command, its pack
        # slot, then the hand the prompt asks for).
        weapons = {item.slot for item in first.inventory
                   if item.is_melee_weapon and not item.is_digging_tool}
        turn, key, reason = decisions[0]
        self.assertEqual((turn, reason), (4324256, RESTORE))
        self.assertIn(key[1:2], weapons, (key, weapons))
        self.assertFalse(any(reason.startswith("melee:choke") for _turn, _key, reason in decisions))
        self.assertFalse(any(reason.endswith(":wait") or reason.endswith("-hold")
                             for _turn, _key, reason in decisions), decisions)
        self.assertEqual(policy.choke_engagement_state(), {})


if __name__ == "__main__":
    unittest.main()
