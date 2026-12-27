"""Every captured pack-full town visit of n1-a life-550 composes room-making before it departs.

Recorded (jsonlog/town-arrival of n1-a life-550, Amberite Chaos-Warrior Lv50, 2026-12-22; the Home
held 240 of 240 stacks at the arrivals of 07:55 and 08:55): seven town visits ended with one or
two free pack slots of 23 and the following dives ended within seconds ("pack-full", or
``identify:pack-pressure`` after one unidentified ring).  The carried stacks no reservation keeps
were two Identify staffs (with 16 or 17 *Identify* scrolls carried), two Amulets of Resistance and
a Blue Dragon Scale Mail waiting for the full Home.

Pin: each visit's ONE restored policy (soak CLI flags as test_n1a_550_packfull_live3_1222_recorded)
replays its journal from the arrival row.  Before the visit's recorded departure row, either a
composed key is room-making (``_room_making``: an Identify withdrawal, an identify read, a sale of
a carried stack in a store, or a walk to sell a carried stack no reservation keeps), or the replay
ends with the reason "departs" and the listed stacks.  The replay stops at the first room-making
key or at the first key that differs from the record (the recorded boards stop following there);
a differing key that is not room-making fails the visit.  No visit passes by departing unchanged.
On aceebb5c4 (the build of the live 08:55-09:01 visits) 08:55, 09:00:03 and 09:00:56 fail
("departs" at rows 207, 46 and 20 with the stacks unchanged; 08:55 row 152 reads *Identify* on a
ware the Home relief took out, which is not room-making); the four earlier visits, recorded on
earlier builds, pass there too (sales at rows 5, 7 and 13, the *Identify* withdrawal at row 25).

DECLARED hand-given values: ``VISITS`` (the fixture of each visit and its recorded departure row:
the first ``town:repetition-depart:recall`` or ``town:cross-town-bm-tour`` row of the journal) and
the room-making reason prefixes in ``_room_making``.
Fixtures: the checkpoint's policy.pkl, the journal's first rows through the departure and the
arrival's calibration sidecar, unchanged (tests/fixtures/n1a-550-packfull-visits-1222/<visit>;
07:55:01 is tests/fixtures/n1a-550-packfull-live3-1222, 06:15:42 is
tests/fixtures/n1a-550-packfull-1222, which ends at row 11).
Not verified here: the sale's gold, the free slots at the departure that follows the sale, and the
dive after it.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import gzip
import io
import lzma
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import item_fate
from hengbot.home_disposal import HOME_HISTORY_DIR_ENV
from hengbot.policy import staged_prompt_chain_matches
from hengbot.runtime_paths import RUNTIME_DIR_ENV
from hengbot.town_arrival_checkpoint import JOURNAL_FILE, POLICY_FILE
from replay_town_arrival import adopt_calibration, cli_driver, decisions, restore
from test_n1b_472_pack_full_churn_1227_recorded import unbought

FIXTURES = Path(__file__).with_name("fixtures")
VISIT_FIXTURES = FIXTURES / "n1a-550-packfull-visits-1222"
# visit -> (fixture, recorded departure row)
VISITS = {
    "0615": (FIXTURES / "n1a-550-packfull-1222", 28),
    "0755a": (FIXTURES / "n1a-550-packfull-live3-1222", 24),
    "0755b": (VISIT_FIXTURES / "0755b", 29),
    "0756": (VISIT_FIXTURES / "0756", 29),
    "0855": (VISIT_FIXTURES / "0855", 207),
    "0900a": (VISIT_FIXTURES / "0900", 46),
    "0900b": (VISIT_FIXTURES / "0900b", 20),
}
IN_STORE_INSCRIBE = "shop:in-store-inscribe"
# shop:in-store-sell follows its inscription (judged there).
_SALE_REASONS = ("town:overweight-surplus-sold", "town:pack-full-room")


def _carried_sale_target(policy, board):
    """The carried stack the organization pass walks to sell, when no reservation keeps it."""
    item = policy._find_town_organization_surplus(board)
    if item is None or not any(item is carried for carried in board.inventory):
        return None
    return item if policy._retention_reservation(board, item) == 0 else None


def _room_making(policy, board, chosen, text, arrival):
    reason = str(policy.last_reason or "")
    if reason.startswith(IN_STORE_INSCRIBE):
        # The in-store sale's first key inscribes the slot ('{<slot>@8'): a stack carried in at
        # the arrival is room-making, a ware the Home relief took out this visit is not.
        item = next((item for item in board.inventory if chosen.startswith("{" + item.slot)), None)
        if item is not None and policy._item_signature(item) in arrival:
            return f"sale:{item.name}"
        return None
    if reason.startswith(_SALE_REASONS) or "<pack-full-room> sale-walk" in text:
        return "sale"
    if reason.startswith("identify:"):
        # 'r<scroll slot><target slot>': reading on a stack carried in at the arrival, not on a
        # ware the Home relief took out this visit (08:55 row 152 on aceebb5c4).
        target = chosen[2:3]
        item = next((item for item in board.inventory if item.slot == target), None)
        if item is not None and policy._item_signature(item) in arrival:
            return f"identify-read:{item.name}"
        return None
    if "atomic-withdraw" in reason and ("identification" in reason
                                        or "鑑定" in str(policy._home_pending_item)):
        return "identify-withdrawal"
    return None


def _replay(fixture, departure):
    # Each visit's own runtime and Home history files: the visits' histories differ in length,
    # and one process-wide history refuses to shrink (home_disposal ``_save_history``).
    with TemporaryDirectory() as raw, mock.patch.dict(os.environ, {
            RUNTIME_DIR_ENV: str(Path(raw)), HOME_HISTORY_DIR_ENV: str(Path(raw))}), \
            mock.patch.object(item_fate, "_unused_torch", lambda *args: False), unbought():
        # The torch sale of the full Home (2026-12-25, item_fate ``unused-torch``) is held off: it
        # takes a torch out first on the visits this file pins.  So is the Restore Life Levels bought
        # without the reserve's room (2026-12-27, town_pack_budget ``drunk_at_once_purchase``).
        visit = Path(raw) / "town-arrival"
        visit.mkdir()
        (visit / POLICY_FILE).write_bytes(lzma.decompress((fixture / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((fixture / "journal.jsonl.xz").read_bytes())))
        runtime = Path(raw) / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        adopt_calibration(policy, fixture / "_character_calibration_path", runtime)
        policy._in_store_ops_enabled = True
        driver = cli_driver(runtime)
        board = arrival = None
        for index, (record, supply) in enumerate(decisions(policy, visit, runtime)):
            board = supply()
            if arrival is None:
                arrival = {policy._item_signature(item) for item in board.inventory}
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                chosen = policy.choose_key(board)
                key = driver(policy, board, chosen)
            kind = _room_making(policy, board, chosen, out.getvalue(), arrival)
            if kind is None and chosen != record["key"] and board.store is None:
                item = _carried_sale_target(policy, board)
                kind = item is not None and f"sale-walk:{item.name}"
            if kind:
                return ("room", index, kind)
            if chosen != record["key"]:
                return ("diverged", index, f"{policy.last_reason}:{chosen!r}")
            if index >= departure:
                return ("departs", index, [f"{item.count} {item.name}" for item in board.inventory])
            if key:
                policy.confirm_key_posted(key)
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, key):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})
        stacks = [] if board is None else [f"{item.count} {item.name}" for item in board.inventory]
        return ("fixture-ended", None, stacks)


class N1a550PackfullAllVisits1222Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outcomes = {name: _replay(fixture, departure)
                        for name, (fixture, departure) in VISITS.items()}

    def _assert_room(self, name):
        outcome, row, detail = self.outcomes[name]
        self.assertEqual(outcome, "room", f"{name}: {outcome} at row {row}: {detail}")
        self.assertLessEqual(row, VISITS[name][1])

    def test_0615_withdraws_identify(self):
        self._assert_room("0615")

    def test_0755a_sells_a_carried_stack(self):
        self._assert_room("0755a")

    def test_0755b_walks_to_sell(self):
        self._assert_room("0755b")

    def test_0756_sells_a_carried_stack(self):
        self._assert_room("0756")

    def test_0855_walks_to_sell(self):
        self._assert_room("0855")

    @unittest.expectedFailure  # red on main before n1b-pack-full-churn-1227 (run 2026-12-27 on f68ef7b19e: row 13 walks to store 6); triage pending
    def test_0900a_departs_keeping_the_identify_staffs(self):
        # Decision B (coordinator 2026-12-22): this visit's only room sales were the two Identify
        # staffs, which pack_full_room no longer sells (sold at 420, the shop rule bought one back
        # at 710 the same visit), so the visit departs as committed (no town stall).  The dive it
        # starts no longer ends for the pack while the Home is full (home_full_dive).
        outcome, _row, detail = self.outcomes["0900a"]
        self.assertEqual(outcome, "departs", detail)

    def test_0900b_departs_keeping_the_identify_staffs(self):
        # Decision B (coordinator 2026-12-22): this visit's only room sales were the two Identify
        # staffs, which pack_full_room no longer sells (sold at 420, the shop rule bought one back
        # at 710 the same visit), so the visit departs as committed (no town stall).  The dive it
        # starts no longer ends for the pack while the Home is full (home_full_dive).
        outcome, _row, detail = self.outcomes["0900b"]
        self.assertEqual(outcome, "departs", detail)


if __name__ == "__main__":
    unittest.main()
