"""n1-b life-438 (2026-12-08 17:53): a new Mindflayer Magic-Eater waited at the Q34 opening into its stage deadline.

The chain (Lv1, STR 12, 236 gold; every new life takes Q34, owner 2026-11-28 「Q34は開始直後に固定で受ける」):
the absorbed-power lists were read at the birth, before anything was absorbed, and the birth Wand of Magic
Missile (17 uses) was absorbed after (``magic-eater:absorb`` 'Gb', turn 12); nothing read the wand list again,
so Q34's offence row measured the blows alone (0.86 against 3.5) although the absorbed missile meets it
(quest_absorbed_attack, owner 2026-11-29 「魔道具術師は開始直後にマジックミサイルを取り込むだけでQ34をクリアできる」).
The opening then bought 15 torches, a shovel and 5 flasks of oil: 970 against the weight limit 950.  The
fixed-quest rung's overweight gate deferred the readiness to the Home weight relief, a rung below the opening,
and the opening answered "an earlier owner holds the readiness" with '5' (``opening-q34:wait``) for 13
decisions until ``town:blocked:stage-deadline:quest`` -- three times, and the server replaced the character.

Now: an absorption marks its kind's list stale (magic_eater ``absorb_key``, me_device_attacks ``mark_stale``),
so the next board reads it (me_powers_refresh ``resume_read_key``); and QUEST_34 accepts the opening's own
weight as QUEST_1 does (``entry_requirements.allow_overweight``).  The stocked board requests Q34.

Recorded: tests/fixtures/n1b-438-q34-opening-wait-1208.json.xz (tests/extract_n1b_438_q34_opening_wait_1208_fixture.py):
the life's boards up to turn 175 and its decisions, fed in the recorded order through ``choose_key`` of a fresh
production policy with the live argv (``--in-store-shop-ops``, the CLI's absorbed-list reads).

DECLARED CONSTRUCTED: the list the game shows after each ``b`` browse (the executor puts it on the operation's
board as ``_magic_eater_power_list``; the capture keeps no lists).  Before the recorded absorption the game
answered every kind with 「その種類の魔法は覚えていない！」 (the recorded messages), an empty list; after it the
wand list holds the absorbed Magic Missile at 17 of 17 uses (the absorption's line 「(17回分)」), its fail rate
5% (not recorded).  A browse takes no game time, so its board is the last recorded board again.
"""
import tests  # noqa: F401 -- isolate runtime files before policy imports

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.cli import _consume_response_sequence
from hengbot.me_powers_refresh import KIND_LETTER, REFRESH_REASON
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.quest_absorbed_attack import uses
from hengbot.quest_opening_readiness import RELEASED
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-438-q34-opening-wait-1208.json.xz"
ABSORBED_LINE = "の魔力を取り込んだ"
BEE = 174
MISSILE_ROW = {"name": "マジック・ミサイル", "fail": 5, "success": 95, "max": 1, "current": 17}
BROWSE_KIND = {"b" + letter: kind for kind, letter in KIND_LETTER.items()}
OPENING_WAIT = "opening-q34:wait"
REQUEST = "fixedquest:request:approach"


class RecordedQ34OpeningWait(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.case = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))

    def replay(self):
        """[(recorded decision or None for a browse's answer, board, key, reason)] of the whole capture."""
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        policy = _policy(root, self.monrace)
        policy._crossarea_fundraising_enforced = True   # live argv
        policy._in_store_ops_enabled = True              # live argv (--in-store-shop-ops)
        policy._me_power_resume_reads = True             # the CLI's (cli.py, every process)
        lines, out = self.case["lines"], []
        state = {"key": None, "absorbed": False, "first": True}

        def decide(segment, recorded):
            state["absorbed"] = state["absorbed"] or any(ABSORBED_LINE in line for line in segment)
            if state["key"]:
                row = json.loads(segment[-1])
                row["_completed_operation_sequence"] = policy._decision_sequence
                row["_completed_operation_owner"] = policy.last_reason
                kind = BROWSE_KIND.get(state["key"])
                if kind is not None:
                    rows = [dict(MISSILE_ROW)] if kind == "wand" and state["absorbed"] else []
                    row["_magic_eater_power_list"] = {"kind": kind, "rows": rows}
                segment = segment[:-1] + [json.dumps(row, ensure_ascii=False)]
            _, boards = _consume_response_sequence(
                [line + "\n" for line in segment], policy, lambda _key: True, self.monrace,
                knowledge_ledger_path=root / "knowledge.jsonl")
            board = boards[-1]
            if state["first"]:
                policy.prime(board)
                state["first"] = False
            board = policy.with_known_skill_exp(board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            if key:
                policy.confirm_key_posted(key)
            state["key"] = key
            out.append((recorded, board, key, policy.last_reason))
            return key

        start = 0
        for recorded, end in zip(self.case["decisions"], self.case["ends"]):
            segment = lines[start:end]
            start = end
            key = decide(segment, recorded)
            # A browse takes no game time: its answer is the same board with the list shown.
            for _ in range(len(KIND_LETTER)):
                if not (key in BROWSE_KIND and policy.last_reason == REFRESH_REASON):
                    break
                key = decide([segment[-1]], None)
        return policy, out

    def test_the_absorbed_wand_list_is_read_again(self):
        policy, out = self.replay()
        first = next(index for index, (recorded, *_rest) in enumerate(out)
                     if recorded is not None and recorded["turn"] == 24)
        recorded, board, key, reason = out[first]
        self.assertEqual(recorded["reason"], "shop:travel")   # the recording went shopping
        self.assertEqual((key, reason), ("bB", REFRESH_REASON))
        self.assertGreaterEqual(uses(policy, out[first + 1][1], BEE), 4)

    def test_the_stocked_board_requests_q34(self):
        policy, out = self.replay()
        stocked = [entry for entry in out if entry[0] is not None and entry[0]["turn"] in (163, 175)]
        self.assertEqual(len(stocked), 2)
        for recorded, board, key, reason in stocked:
            with self.subTest(turn=board.turn):
                self.assertIn(OPENING_WAIT, recorded["reason"])
                # The scene: the opening's purchases are over the weight limit.
                self.assertTrue(policy._inventory_overweight(board))
                self.assertEqual(reason, REQUEST, key)
        self.assertIsNone(getattr(policy, RELEASED, None))
        readiness = policy._fixed_quest_readiness
        self.assertEqual((readiness["quest_id"], readiness["verdict"]), (34, True))
        dps = readiness["strategy_force"]["dps"]
        self.assertGreaterEqual(dps["measured"], dps["required"])
        self.assertLess(readiness["strategy_force"]["melee_dps"], dps["required"])   # the blows: 0.86
        self.assertNotIn(OPENING_WAIT, [entry[3] for entry in out])


if __name__ == "__main__":
    unittest.main()
