"""n1-b life-435 2026-12-07 14:41-17:08: the mining run's digger never went in, and the poverty
set sent run after run down (56 runs abandoned as unwieldable, no halt) (recorded).

Recorded: tests/fixtures/n1b-435-digger-loop-1207 (the 17:08:02 town arrival, turn 253975,
Mindflayer Magic-Eater Lv9, 2294 gold, build bot-8ef62e978, and the Yeek cave 1F run after it;
tests/extract_n1b_435_digger_loop_1207_fixture.py).  The visit re-armed the target loadout,
タルワール (2d4) (+4,+7) {Q34} in the main hand and タルワール (2d4) (+1,+3) in the sub hand
(``ta``, ``wj``, ``wjy``), and descended for the poverty set (gold under 3000, fundraising mode
``mine``).  On 1F the mining loadout took the main hand's tulwar off (``ta``, decision 3299); the
game moved the sub hand's tulwar into the main hand (do_cmd_takeoff -> verify_equip_slot,
cmd-item/cmd-equipment.cpp:394-395, action/weapon-shield.cpp:26-50: 「タルワール (2d4) (+1,+3)を
両手で構えた。」).  The take-off's effect was read as "the main hand no longer holds that item":
the two tulwars share the stable identity (tval 23, sval 15, 10.0 lb), so it stayed unobserved,
each later wield request was refused (posting-contract:equipment-mutation-unobserved) and at
DIGGER_WIELD_LIMIT the run left as fundraise:abandon-unwieldable-digger (3305) and climbed (3316).
The return counted a run, the set ended on its five, the poverty opener opened the next one, the
visit re-armed the tulwars and the next run did the same.

1. The recording: the take-off, the shift, the five explores and the abandon.
2. The take-off is observed when one fewer of the kind is worn (equipment_mutation
   ``_effect_observed``): on board 3300 the mining loadout takes the other tulwar off, then the
   two shovels go in (the boards after 3300 DECLARED CONSTRUCTED by tests/support/town_visit_sim.py,
   the game's take-off and wield rules for the hands).
3. A run that leaves without its digger is counted (unwieldable_digger): with the recording's
   observation (DECLARED: the run as it was recorded, the digger never worn) the run replays
   exactly and counts one.
4. At the stay's RUN_LIMIT the return ends the set and no set opens again: the next visit,
   simulated (DECLARED CONSTRUCTED: the stores' observable effects only, the recorded store pages),
   buys the Identify staff and the Word of Recall and reads it -- no descent for mining; the same
   visit one run short of the limit descends to mine again (the recorded loop's town half).
5. Every opening of a mining set asks the same question: each cause is refused at the limit, and
   the town end reads its mining as unable to start; the one-run stockout sets and the rumor's
   gold yield their board instead of a plan or a wait for a set that does not open (DECLARED:
   each opener's other conditions patched true).
6. A run whose wield composes nothing also counts; a worn digger or a dive floor restarts the count.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import types
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import (equipment_mutation, fundraising_route, recall_stockout_travel, restock_wait,
                     town_terminal, unwieldable_digger)
from hengbot.model import parse_snapshot
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-435-digger-loop-1207"
TOWN_KEYS = ["ta", "wj", "wjy", ">\ry"]
STRIP, SHIFTED, ABANDON = 3299, 3300, 3305
WIELD = "fundraise:wield-digging-tool"
ABANDONED = "fundraise:abandon-unwieldable-digger"
TULWAR = (23, 15)
SHOVEL = (20, 1)
LIMIT = 80


def _json(name):
    return json.loads(lzma.decompress((FIXTURE / name).read_bytes()))


RUN = _json("run.json.xz")
PAGES = _json("pages.json.xz")


def recorded_observation(snapshot, expected):
    """The take-off's effect as it was read when recorded: the slot no longer holds an item of
    that identity (DECLARED: the pre-fix reading, to replay the recorded run)."""
    if (isinstance(expected, tuple) and len(expected) in (7, 9)
            and expected[0] == "requested-item" and expected[1] == "takeoff"):
        _marker, _kind, slot, identity, _held, _worn, pack_before = expected[:7]
        return (not equipment_mutation.same_item(identity, equipment_mutation._worn(snapshot, slot))
                and equipment_mutation._pack_count(snapshot, identity) > pack_before)
    return ORIGINAL_OBSERVATION(snapshot, expected)


ORIGINAL_OBSERVATION = equipment_mutation._effect_observed


def decide(policy, driver, raw):
    board = parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)
    driver.visit_before = None
    with contextlib.redirect_stdout(io.StringIO()):
        key = driver(policy, board, policy.choose_key(board))
    return key, policy.last_reason


class Replay:
    """The arrival's four town rows replayed (matching the recording), then the run's rows."""

    def __init__(self, test):
        holder = TemporaryDirectory()
        test.addCleanup(holder.cleanup)
        self.scratch = Path(holder.name)
        self.driver = cli_driver(self.scratch)
        self.policy, self.journal, steps = load(FIXTURE, self.scratch, driver=self.driver)
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.driver(self.policy, board, self.policy.choose_key(board))
            test.assertEqual((key, self.policy.last_reason), (row["key"], row["reason"]))
            post(self.policy, row["key"])

    def rows(self, until=None):
        """Decide the recorded run's boards up to decision ``until``; (recorded, decided) pairs."""
        pairs = []
        for row in RUN["rows"]:
            if until is not None and row["decision_sequence"] > until:
                break
            decided = decide(self.policy, self.driver, row["board"])
            pairs.append(((row["key"], row["reason"]), decided))
            post(self.policy, row["key"])
        return pairs

    def visit(self, raw):
        return TownVisit(self.policy, raw, pages={k: v for k, v in PAGES.items() if k != "7"},
                         shelf=PAGES["7"]["items"], home_answer=None, driver=self.driver,
                         scratch=self.scratch)


def hands(raw):
    return {item["slot"]: (item["tval"], item["sval"], item["name"]) for item in raw["equipment"]
            if item["slot"] in ("main_hand", "sub_hand")}


class N1b435DiggerLoopRecordedTest(unittest.TestCase):
    def test_the_recording_takes_one_tulwar_off_and_abandons(self):
        replay = Replay(self)
        self.assertEqual([row["key"] for row in replay.journal], TOWN_KEYS)
        rows = {row["decision_sequence"]: row for row in RUN["rows"]}
        self.assertEqual((rows[STRIP]["key"], rows[STRIP]["reason"]), ("ta", WIELD))
        self.assertEqual([rows[seq]["reason"] for seq in range(SHIFTED, ABANDON)], ["explore"] * 5)
        self.assertEqual(rows[ABANDON]["reason"], ABANDONED)
        self.assertEqual(RUN["rows"][-1]["key"], "<")
        before, after = hands(rows[STRIP]["board"]), hands(rows[SHIFTED]["board"])
        self.assertEqual({slot: kind[:2] for slot, kind in before.items()},
                         {"main_hand": TULWAR, "sub_hand": TULWAR})
        self.assertIn("{Q34}", before["main_hand"][2])
        # The sub hand's tulwar moved into the main hand; the {Q34} one is in the pack.
        self.assertEqual(list(after), ["main_hand"])
        self.assertEqual(after["main_hand"][2], before["sub_hand"][2])
        self.assertTrue(any("両手で構えた" in message
                            for message in rows[SHIFTED]["board"]["messages"]))
        self.assertTrue(any("{Q34}" in item["name"] for item in rows[SHIFTED]["board"]["inventory"]))
        self.assertEqual(RUN["arrival"]["floor"]["in_town"], True)
        self.assertLess(RUN["arrival"]["player"]["gold"], 3000)

    def test_the_takeoff_is_observed_and_the_shovels_go_in(self):
        replay = Replay(self)
        pairs = replay.rows(until=STRIP)
        self.assertEqual([decided for _recorded, decided in pairs],
                         [recorded for recorded, _decided in pairs])
        policy, driver = replay.policy, replay.driver
        raw = next(row["board"] for row in RUN["rows"] if row["decision_sequence"] == SHIFTED)
        # DECLARED: an earlier run of the stay left undug; the worn digger restarts the count.
        policy._unwieldable_digger_runs = 1
        key, reason = decide(policy, driver, raw)
        # The recording explored here (the take-off unobserved); the other tulwar comes off.
        self.assertEqual((key, reason), ("ta", WIELD))
        # DECLARED CONSTRUCTED from here: the game's answers to the hands' keys (town_visit_sim).
        sim = replay.visit(raw)
        worn = []
        for _ in range(4):
            post(policy, key)
            raw = sim.reply(key)
            sim.raw = raw
            key, reason = decide(policy, driver, raw)
            worn.append((key, reason, hands(raw)))
            if reason != WIELD:
                break
        self.assertEqual([kind[:2] for kind in hands(raw).values()], [SHOVEL, SHOVEL], worn)
        self.assertEqual(sorted(hands(raw)), ["main_hand", "sub_hand"])
        self.assertTrue(worn[1][0].endswith("y"), worn)  # 「二刀流で戦いますか？」 y
        self.assertNotIn(reason, (WIELD, ABANDONED))
        self.assertEqual(unwieldable_digger.runs(policy), 0)
        self.assertEqual(policy._fundraising_mode, "mine")

    def test_a_run_that_leaves_undug_is_counted(self):
        replay = Replay(self)
        with mock.patch.object(equipment_mutation, "_effect_observed", recorded_observation):
            pairs = replay.rows()
        self.assertEqual([decided for _recorded, decided in pairs],
                         [recorded for recorded, _decided in pairs])
        self.assertEqual(unwieldable_digger.runs(replay.policy), 1)
        self.assertFalse(unwieldable_digger.refuses(replay.policy))

    def _visit_after_the_run(self, earlier_runs):
        replay = Replay(self)
        # DECLARED: the stay's earlier runs that left undug (the recording had 55 before this one)
        # and a set one run into its five (the recording's was at its fifth, ended by the count).
        replay.policy._unwieldable_digger_runs = earlier_runs
        with mock.patch.object(equipment_mutation, "_effect_observed", recorded_observation):
            replay.rows()
        replay.policy._mining_runs_completed = 0
        return replay, replay.visit(RUN["arrival"])

    def test_at_the_limit_the_set_ends_and_the_visit_departs(self):
        replay, visit = self._visit_after_the_run(unwieldable_digger.RUN_LIMIT - 1)
        self.assertTrue(unwieldable_digger.refuses(replay.policy))
        self.assertTrue(visit.run(LIMIT), visit.rows)
        reasons = [reason or "" for _key, reason in visit.rows]
        self.assertFalse([reason for reason in reasons
                          if reason.startswith(("fundraise", "descend", "town:end-mining"))
                          or "blocked" in reason], visit.rows)
        self.assertIsNone(replay.policy._fundraising_mode)
        self.assertIn(("read", "帰還の詔の巻物"), visit.events)
        self.assertEqual(visit.refusals, [])

    def test_below_the_limit_the_visit_descends_to_mine_again(self):
        replay, visit = self._visit_after_the_run(0)
        self.assertFalse(unwieldable_digger.refuses(replay.policy))
        with self.assertRaises(UnknownKey) as raised:
            visit.run(LIMIT)
        key, reason, _tail = raised.exception.args[0]
        self.assertEqual((key, reason), (">\ry", "descend"))
        self.assertEqual(replay.policy._fundraising_mode, "mine")

    def test_every_opening_asks_the_same_question(self):
        replay = Replay(self)
        policy = replay.policy
        board = parse_snapshot(copy.deepcopy(RUN["arrival"]), policy._monrace_knowledge)
        policy._end_mining_set()
        policy._unwieldable_digger_runs = unwieldable_digger.RUN_LIMIT
        for cause in sorted(fundraising_route.DEPARTURE_CAUSES):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(fundraising_route.open_set(policy, board, cause), cause)
            self.assertIsNone(policy._fundraising_mode, cause)
        for cause in sorted(fundraising_route.DIVE_CAUSES):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(fundraising_route.open_set(policy, board, cause), cause)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(policy._start_fundraising(board, fundraising_route.POVERTY))
            with mock.patch.object(type(policy), "_identification_deadlock_recoverable",
                                   lambda _self, _board: True):
                self.assertFalse(policy._start_identification_fundraising(board))
            self.assertFalse(policy._start_no_safe_destination_fundraising(board, 40))
            policy._break_town_cycle(board)
        self.assertIsNone(policy._fundraising_mode)
        material = town_terminal.gather_town_end(policy, board)
        self.assertFalse(material.mining_startable)
        policy._unwieldable_digger_runs = 0
        material = town_terminal.gather_town_end(policy, board)
        self.assertTrue(material.mining_startable)

    def _refused(self):
        """The arrival board at the stay's limit, no set open.  The one-run sets below open
        nothing there and leave no plan of a run behind (DECLARED: each opener's other conditions
        patched true)."""
        replay = Replay(self)
        policy = replay.policy
        policy._end_mining_set()
        policy._unwieldable_digger_runs = unwieldable_digger.RUN_LIMIT
        self.addCleanup(self._no_set_opened, policy)
        return policy, parse_snapshot(copy.deepcopy(RUN["arrival"]), policy._monrace_knowledge)

    def _no_set_opened(self, policy):
        self.assertIsNone(policy._fundraising_mode)
        self.assertIsNone(policy._planned_mining_runs)

    def test_the_identify_staff_stockout_yields_its_board(self):
        policy, board = self._refused()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(policy._identify_staff_stockout_key(board))
        self.assertFalse(policy._identify_staff_mining_plan)

    def test_the_unobtainable_recall_stockout_opens_nothing(self):
        policy, board = self._refused()
        cls = type(policy)
        with mock.patch.object(cls, "_recall_stockout_persists", lambda _s, _b: True),                 mock.patch.object(cls, "_food_ready", lambda _s, _b: True),                 mock.patch.object(recall_stockout_travel, "leg_chosen_here", lambda _p, _b: False),                 mock.patch.object(recall_stockout_travel, "start", lambda _p, _b: False),                 contextlib.redirect_stdout(io.StringIO()):
            self.assertFalse(policy._start_unobtainable_recall_stockout_mining(board))
        self.assertFalse(policy._recall_stockout_mining_plan)

    def test_the_recall_restock_wait_with_an_owned_kit_opens_nothing(self):
        """The recall restock wait with Home's digger and detection (an owned kit)."""
        policy, board = self._refused()
        cls = type(policy)
        policy._town_restock_wait_until = None
        policy._town_restock_rechecked.update(restock_wait.RECALL_STORES)
        policy._town_supplier_stock = {}
        with mock.patch.object(cls, "_food_ready", lambda _s, _b: True),                 mock.patch.object(recall_stockout_travel, "start", lambda _p, _b: False),                 mock.patch.object(restock_wait, "recall_wait_admissible", lambda _p, _b: True),                 mock.patch.object(cls, "_has_withdrawable_digging_tool", lambda _s, _b: True),                 mock.patch.object(cls, "_has_withdrawable_treasure_detection",
                                  lambda _s, _b: True),                 contextlib.redirect_stdout(io.StringIO()):
            policy._recall_restock_key(board)
        self.assertNotEqual(policy.last_reason, "town:recall-stockout-mining")
        self.assertFalse(policy._recall_stockout_mining_plan)

    def test_the_supply_stockout_names_its_stop(self):
        """The supply stockout: the same named stop as its spent cycles."""
        policy, board = self._refused()
        cls = type(policy)
        with mock.patch.object(town_terminal, "stockout_mining_supply_terminal",
                               lambda _p, _b, failed: "supply"),                 mock.patch.object(cls, "_departure_block_state", lambda _s, _b: {"failed": ()}),                 mock.patch.object(cls, "_town_blocked_key", lambda _s, _b: "STOP"),                 contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(policy._supply_stockout_mining_dispatch_key(board), "STOP")
        self.assertEqual(policy._town_blocked_reason, "departure-unsatisfiable")

    def test_a_run_with_no_wield_to_compose_is_counted(self):
        """DECLARED: on board 3299 the wield composes nothing and reports nothing (a hand that
        cannot be emptied): the run leaves undug and counts, as the abandon does."""
        replay = Replay(self)
        replay.rows(until=STRIP - 1)
        policy = replay.policy
        raw = next(row["board"] for row in RUN["rows"] if row["decision_sequence"] == STRIP)
        with mock.patch.object(type(policy), "_wield_digging_tool_key", lambda *_args: None), \
                mock.patch.object(policy, "_equipment_mutation_result",
                                  types.SimpleNamespace(report=None)):
            key, reason = decide(policy, replay.driver, raw)
        self.assertNotEqual(reason, WIELD, key)
        self.assertEqual(unwieldable_digger.runs(policy), 1, (key, reason))

    def test_the_rumor_waits_for_no_set_it_cannot_open(self):
        """DECLARED: a rumor to read on the arrival board with 100 gold (under the rumor's reserve).
        Below the limit the rumor opens a set for its gold; at the limit it yields the board
        (without the yield it would wait for a set's gold with no set open, board after board)."""
        for earlier_runs, waits in ((0, True), (unwieldable_digger.RUN_LIMIT, False)):
            replay = Replay(self)
            policy = replay.policy
            poor = copy.deepcopy(RUN["arrival"])
            poor["player"]["gold"] = 100
            policy._end_mining_set()
            policy._unwieldable_digger_runs = earlier_runs
            policy._rumor_unlock_pending = True
            cls = type(policy)
            with mock.patch.object(cls, "_defer_town_errand", lambda *_args, **_kw: False), \
                    mock.patch.object(cls, "_town_departure_ready", lambda *_args, **_kw: True), \
                    contextlib.redirect_stdout(io.StringIO()):
                key = policy._town_special_key(parse_snapshot(poor, policy._monrace_knowledge))
            self.assertEqual(policy.last_reason == "town:rumor-needs-funds", waits, (key, earlier_runs))
            self.assertEqual(policy._fundraising_mode, "prepare" if waits else None)

    def test_a_worn_digger_or_a_dive_floor_restarts_the_count(self):
        replay = Replay(self)
        policy = replay.policy
        policy._unwieldable_digger_runs = unwieldable_digger.RUN_LIMIT
        with mock.patch.object(equipment_mutation, "_effect_observed", recorded_observation):
            decide(policy, replay.driver, RUN["rows"][0]["board"])  # Yeek cave 1F: the stay goes on
        self.assertTrue(unwieldable_digger.refuses(policy))
        dive = copy.deepcopy(RUN["rows"][0]["board"])
        dive["floor"]["dungeon_id"] = 1  # DECLARED: the same board on Angband 1F
        decide(policy, replay.driver, dive)
        self.assertEqual(unwieldable_digger.runs(policy), 0)


if __name__ == "__main__":
    unittest.main()
