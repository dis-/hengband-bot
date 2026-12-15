"""The town end yields the board on which a mining set was opened, not close it (n1-c 239, 1215).

Recorded (tests/extract_town_stops_1215_fixture.py ``recall``, ``town-stops-1215-recall``): n1-c
life-239 (Zombie Magic-Eater Lv42, recall depth Angband 90F) stopped on its first town board after
a 90F trip at 2026-12-15 04:22:35 on town:blocked:survival:recall_departure_ready (decision
54045, response line 126): 25 gold, Word of Recall 2 of 11 (the dive's line is 4), the stdout's
last line ``<town-end-mining-close> mode=prepare``.

Where the gold went (the record): the visit before (lines 43-67) waited for the Temple
(``town:wait-restock:temple``), bought a Restore Wisdom potion (677 -> 235, ``restore:quaff-wis``)
and one Word of Recall (235 -> 25), reached the dive's line (4) and left by the town end's waiver
(``town:repetition-depart:recall``, cause top-up-adequate) to 90F, landed beside ten monsters,
teleported, read the Recall and came back with 2.

Why it stopped: the departure seam (policy_town ``_town_special_key``) asked the cross-town
shopping for the Word of Recall no store here sells; the other towns' trip was short of gold, so
``_cross_town_funds_short`` opened the mining set (fundraising_route CROSS_TOWN_FUNDS, a departure
cause that mines whatever the recall depth), cleared the store attempts and returned None.  The
same decision went on to the town end, which read the set just opened as one it could not finish,
closed it (town_end_mining ``close_unfinishable``, no other set this visit) and named the stop.
Now the town end, where it would close a set opened earlier in the same decision
(town_terminal ``opened_on_this_board``), yields the board (``fundraise:departure-shortage-mining``,
the departure shortage's own yield of 2026-12-14) and the town owners take the set up from the
next board.  Where the end departs (the visit before, Recall at the dive's line) it still departs.

Pins: (a) the recording and the replay's fidelity to it (the visit before opens a set and departs
by the waiver as recorded); (b) the stop board: the yield with the set open, no close (unfixed: the
recorded ``('5', STOP)`` with ``<town-end-mining-close>``); (c) the stop board three times more: no
town:blocked, the set stays open.

DECLARED RECONSTRUCTED: a fresh production policy with the capture checkpoint's Magic-Eater staff
record, every recorded knowledge line consumed first, primed on the visit before's first town
board (line 43) and fed every recorded board to the stop board (decisions whose keys differ from
the record still see the recorded next board).  DECLARED CONSTRUCTED: the Home's list
(``consume_home_knowledge``): a shovel and five Treasure Detection scrolls.  The live Home held 98
stacks (checkpoint ``_home_knowledge_valid_before``) that neither the capture nor its checkpoint
lists; without a list the fresh policy walks to the Home to read it.  The skill list is marked
read for the visit before each decision (``_skill_exp_cache``): the capture holds no ``~f``
answer, and without it the stop board repeated asks for one.  The boards after the stop
board are the stop board again (the capture ends there).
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
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import SV_SCROLL_DETECT_TREASURE, TVAL_DIGGING, TVAL_SCROLL, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.policy_fixtures import item
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1215-recall"
STOP = "town:blocked:survival:recall_departure_ready"
YIELD = "fundraise:departure-shortage-mining"
BOARDS = ("player_turn", "store")
VISIT_BEFORE = 43  # the visit before's first town board
DEPARTURE = 64     # recorded rfa town:repetition-depart:recall
STOP_BOARD = 126   # the response line decision 54045 was taken on


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
EXTRA = _xz("extra.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The 1F mining kit at Home (constructed): a shovel and Treasure Detection scrolls.
HOME_KIT = (
    item(0, TVAL_DIGGING, 1, name="シャベル (1d2) (+0,+0) (+1)", fully_known=True,
         is_equipment=True, damage_dice_num=1, damage_dice_sides=2),
    item(1, TVAL_SCROLL, SV_SCROLL_DETECT_TREASURE, count=5, fully_known=True,
         name="財宝感知の巻物"),
)


class RecallShortageSetTest(unittest.TestCase):
    def policy(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        policy._me_staff_sequence = MeStaffSequence(
            absorbed=dict(EXTRA["staff"]["absorbed"]), powers_read=True,
            stage=EXTRA["staff"]["stage"])
        first = self.board(VISIT_BEFORE)
        policy.prime(first)
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy._me_power_resume_reads = False
        policy.consume_home_knowledge(HOME_KIT)
        policy._equipment_catalog.home_scan_complete = True
        return policy

    @staticmethod
    def board(line):
        return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

    def decide(self, policy, line):
        # Constructed: the skill list read this visit (the capture holds no ``~f`` answer).
        board = self.board(line)
        policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
        board = policy.with_known_skill_exp(board)
        policy.observe_store_screen(board.store is not None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason, out.getvalue()

    def to_stop_board(self):
        """The policy after every recorded board before the stop board, and those answers."""
        policy = self.policy()
        rows = {line: self.decide(policy, line)[:2] for line in range(VISIT_BEFORE, STOP_BOARD)
                if RESPONSES[line].get("type") in BOARDS}
        return policy, rows

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        last = DECISIONS[-1]
        self.assertEqual((last["sequence"], last["key"], last["reason"]), (54045, "5", STOP))
        self.assertEqual(last["turn"], RESPONSES[STOP_BOARD]["turn"])
        self.assertIn("<town-end-mining-close> mode=prepare", EXTRA["stdout_tail"])
        by_turn = {row["turn"]: row["reason"] for row in DECISIONS}
        self.assertEqual(by_turn[RESPONSES[DEPARTURE]["turn"]], "town:repetition-depart:recall")
        stop = self.board(STOP_BOARD)
        self.assertTrue(stop.in_town)
        self.assertEqual(stop.player.gold, 25)
        policy, rows = self.to_stop_board()
        self.assertEqual(rows[DEPARTURE][1], "town:repetition-depart:recall")
        recall = policy._supply_ledger(stop, policy._planned_depth())["recall"]
        self.assertEqual((recall.count, recall.required_departure), (2, 11))
        self.assertFalse(policy._recall_adequate(stop))

    # (b) ----------------------------------------------------------------------------------
    def test_the_stop_board_yields_the_opened_set(self):
        policy, _rows = self.to_stop_board()
        key, reason, out = self.decide(policy, STOP_BOARD)
        # Unfixed: ('5', STOP) with <town-end-mining-close> mode=prepare in the stdout.
        self.assertEqual((key, reason), ("5", YIELD), out)
        self.assertNotIn("<town-end-mining-close>", out)
        self.assertEqual(policy._fundraising_mode, "prepare")
        self.assertIsNone(policy._town_blocked_reason)

    # (c) ----------------------------------------------------------------------------------
    def test_the_set_is_then_taken_up(self):
        policy, _rows = self.to_stop_board()
        self.decide(policy, STOP_BOARD)
        after = [self.decide(policy, STOP_BOARD) for _ in range(3)]
        rows = [(key, reason) for key, reason, _out in after]
        self.assertFalse([row for row in rows if (row[1] or "").startswith("town:blocked")], after)
        self.assertFalse([out for _key, _reason, out in after if "<town-end-mining-close>" in out])
        self.assertIn(policy._fundraising_mode, {"prepare", "mine", "scavenge"}, rows)


if __name__ == "__main__":
    unittest.main()
