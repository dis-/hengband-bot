"""A queued batch Home take asks the take admission like the single one (n1-a life-550, 1217).

Recorded (tests/extract_town_stops_1215_fixture.py ``town-stops-1217-batch-take``): n1-a life-550
(Amberite Chaos Warrior) stopped in town at 2026-12-17 01:12:18 on
town:blocked:overweight-surplus-rebuy-loop.  It carried 83 plain bolts; at 01:12:13 the weight
relief sold 58 of them at the Weaponsmith (``town:overweight-surplus-sold:home-full``, 83 -> 25,
response line 23); at 01:12:16 the Home take composed '5    pl2' for the same bolts
(``home:atomic-withdraw``, selecting branch ``home-pending-batch``, 25 -> 27 at line 35), and the
relief, choosing the bolts again, read 27 carried above the 25 its sale left and stopped.

The rule: the take executor (policy_home ``_atomic_home_withdraw_dispatch_key``) asked the
ammunition target (``_home_ammo_shortage``) and home_take_admission ``refusal``
(``SOLD_THIS_VISIT``) only for the single queued take (``home-pending-item``); a batch entry passed
neither.  Now every queued branch asks both (``ADMITTED_HOME_TAKE_BRANCHES``); a refused batch
entry leaves the batch and the rest stays queued.

Pins: (a) the recording; (b) the recorded boards from the sale page to the stop (23-37) through
``choose_key``: no Home take of the bolts and no town:blocked answer (unfixed: the batch take of
the bolts, as recorded).

DECLARED RECONSTRUCTED: a fresh production policy primed on the sale page (line 23), every
recorded knowledge line consumed first as the answer to the visit's '~9' request in flight.
DECLARED CONSTRUCTED: the visit's sale ledger
(``_overweight_surplus_ledger``: the plain bolts' identity and the 25 its sale left, read from
lines 22 and 23), which the live process kept in a runtime file the capture does not hold; the
queued batch entry of the Home's plain bolts, quantity 2 (filed at 01:12:05 with
``home:queue-catalogue-shortage``, before the capture's first board, taken as '5    pl2').  The
boards 24-37 are the recorded walk; where the fixed policy answers with another key the board
still follows the record, so the pins read only what each answer is.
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
from hengbot.model import TVAL_BOLT, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "town-stops-1217-batch-take"
STOP = "town:blocked:overweight-surplus-rebuy-loop"
BOARDS = ("player_turn", "store")
BEFORE_SALE = 22   # the Weaponsmith page, the bolts inscribed {@3}, 83 carried
SALE_PAGE = 23     # after the relief's sale, 25 carried
TAKEN = 35         # the Home page that shows the batch take (25 -> 27)
ENTRANCE = 28      # the Home entrance board where the record composed '5    pl2'
STOP_BOARD = 37
PLAIN_BOLT = "クロスボウの矢 (1d5) (+0,+0)"


def _xz(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8"))


RESPONSES = _xz("responses.json.xz")
DECISIONS = _xz("decisions.json.xz")
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")


def _bolts(board):
    return sum(item.count for item in board.inventory if item.name.startswith(PLAIN_BOLT))


class BatchTakeAdmissionTest(unittest.TestCase):
    def policy(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        scratch = Path(holder.name)
        policy = _policy(scratch, dict(MONRACE))
        policy._in_store_ops_enabled = True
        first = self.board(SALE_PAGE)
        policy.prime(first)
        for raw in RESPONSES:
            if raw.get("type") not in BOARDS:
                # The visit's '~9' (01:12:05, 01:12:08) was in flight when each Home answer came.
                policy._home_knowledge_scan_inflight = True
                policy._home_knowledge_scan_epoch = policy._town_visit_epoch
                with contextlib.redirect_stdout(io.StringIO()):
                    _consume_response_sequence(
                        [json.dumps(raw, ensure_ascii=False) + "\n"], policy, lambda _key: True,
                        MONRACE, parse_snapshots=False, knowledge_ledger_path=scratch / "k.jsonl")
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        bolt = next(item for item in first.inventory if item.name.startswith(PLAIN_BOLT))
        identity = policy._sale_item_identity(bolt)
        policy._overweight_surplus_ledger = {
            "epoch": policy._town_visit_epoch, "sold": [identity],
            "sold_counts": [[list(identity), _bolts(first)]]}
        return policy

    @staticmethod
    def board(line):
        return parse_snapshot(copy.deepcopy(RESPONSES[line]), MONRACE)

    def decide(self, policy, line):
        board = policy.with_known_skill_exp(self.board(line))
        policy.observe_store_screen(board.store is not None)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            key = policy.choose_key(board)
        telemetry = policy._home_atomic_withdraw_telemetry
        if key:
            policy.confirm_key_posted(key)
            chain = policy.peek_staged_prompt_chain()
            if chain is not None and staged_prompt_chain_matches(chain, key):
                policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        return key, policy.last_reason, telemetry

    @staticmethod
    def queue_batch(policy):
        """The bolts' batch entry the visit filed at 01:12:05, before the capture's first board."""
        stack = next(item for item in policy._home_knowledge_items
                     if item.tval == TVAL_BOLT and item.name.startswith(PLAIN_BOLT))
        signature = policy._item_signature(stack)
        policy._home_pending_batch.append(signature)
        policy._home_pending_quantities[signature] = 2   # '5    pl2', recorded
        policy._home_withdrawal_queued = True
        return signature

    def walk(self):
        """(line, key, reason, the Home take's signature when this answer composed one).

        Every board goes through ``choose_key``; on the Home entrance (line 28, where the record
        composed '5    pl2') the Home take producer is asked first as well, since the fresh
        policy's ``choose_key`` there answers another town errand (fixedquest:prepare-return)
        the live process had settled before the capture.
        """
        policy = self.policy()
        signature = self.queue_batch(policy)
        rows = []
        for line in range(SALE_PAGE, STOP_BOARD + 1):
            if line == ENTRANCE:
                board = policy.with_known_skill_exp(self.board(line))
                policy._home_atomic_withdraw_telemetry = None
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy._atomic_home_withdraw_key(board, board.player.position)
                telemetry = policy._home_atomic_withdraw_telemetry
                rows.append((line, key, policy.last_reason,
                             tuple(telemetry["selected_signature"]) if telemetry else None))
                policy._home_atomic_withdraw_pending = None
            policy._home_atomic_withdraw_telemetry = None
            key, reason, telemetry = self.decide(policy, line)
            taken = (tuple(telemetry["selected_signature"])
                     if telemetry and reason == "home:atomic-withdraw" else None)
            rows.append((line, key, reason, taken))
        return rows, policy, signature

    # (a) ----------------------------------------------------------------------------------
    def test_the_record(self):
        last = DECISIONS[-1]
        self.assertEqual((last["key"], last["reason"]), ("5", STOP))
        self.assertEqual(last["turn"], RESPONSES[STOP_BOARD]["turn"])
        self.assertIn(("5    pl2\r\x1b", "home:atomic-withdraw"),
                      [(row["key"], row["reason"]) for row in DECISIONS])
        self.assertEqual([_bolts(self.board(line)) for line in (BEFORE_SALE, SALE_PAGE, TAKEN - 1,
                                                                 TAKEN)],
                         [83, 25, 25, 27])

    # (b) ----------------------------------------------------------------------------------
    def test_the_sold_bolts_are_not_taken_and_the_visit_goes_on(self):
        rows, policy, signature = self.walk()
        # Unfixed: the producer composes the take of the plain bolts (the batch entry,
        # '5    pl2' as recorded).
        self.assertFalse([row for row in rows if row[3] and row[3][1] == TVAL_BOLT], rows)
        entrance = next(row for row in rows if row[0] == ENTRANCE)
        # The ammunition target (trimmed to the 25 the sale left) or the admission
        # (SOLD_THIS_VISIT) answers first; either releases the entry.
        self.assertIn(entrance[2], ("town:entrance-step-off:home:atomic-withdraw-no-longer-needed",
                                    "town:entrance-step-off:home:atomic-withdraw-round-trip"),
                      rows)
        self.assertNotIn(signature, policy._home_pending_batch)
        self.assertFalse([row for row in rows if (row[2] or "").startswith("town:blocked")], rows)


if __name__ == "__main__":
    unittest.main()
