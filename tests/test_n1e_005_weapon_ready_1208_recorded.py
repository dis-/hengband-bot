"""The weapon leaf is re-armed, not stopped on, after a closed mining set (n1-e life-005, recorded).

n1-e life-005 (zombie Magic-Eater Lv9, build bot-4121f48f9) stopped in the Outpost on 2026-12-08
17:07:36 (turn 642270) under town:blocked:survival:combat_weapon_ready with シャベル in both hands
and タルワール (2d4) (+3,+7) and ショート・ソード (1d7) in the pack.  The town end's last words were
``<town-end-mining-close> mode=prepare``: a mining set in "prepare" held the hands (mining_loadout
``hands_lent``: the town re-arm declines), the town end closed the set as unfinishable
(town_end_mining ``close_unfinishable``), the weapon leaf's rescue row was empty, and the 12-01
reclaim (asked only while the hands were lent) no longer applied once the set was closed.  The
leaf now has its own rescue (departure_rescues ``combat-rearm``: take the hands back for the
visit, then the town re-arm) before any stop.

The visit's gold went 22,003 -> 2,005 in the tail: the Black Market's optional Stone to Mud rung
(``_black_market_optional_purchase``, "no charged wand carried") bought a wand at 1,645 every time
the staff sequence had absorbed the last one, and each copy rode its own Morivant trip (fares 1,000,
the Tower's recharge 150) before it was absorbed: four wands and four trips.  The owner's table
says Stone to Mud 「1本目だけ買う」 (me_device_policy, answer 3): the absorbed power is the
Magic-Eater's carried wand, and the rung now reads it (me_capability ``has``).  The weapon leaf
needs no gold (both weapons were carried), so the drain did not cause the stop.

Recorded: tests/fixtures/n1e-005-weapon-ready-1208.json.xz
(tests/extract_n1e_005_weapon_ready_1208_fixture.py).  The capture has no town-arrival checkpoint,
so the policy is a fresh one primed on the recorded board.  DECLARED RECONSTRUCTED: the staff
sequence's absorption record from the 17:07:12 checkpoint, with the Stone to Mud power the tail's
boards report absorbed (「岩石溶解の魔法棒 (12回分)の魔力を取り込んだ。」 at turns 638477, 640336 and
641843); the mining set "prepare" of the stop from the stdout's close line, and the run's return
mark ``_mining_hands_returned`` False (with it True the 12-01 reclaim answers: the live process had
ended it).  DECLARED CONSTRUCTED: the skill list; an empty Home (its 7 stacks were not captured);
the visit after the stop is simulated (tests/support/town_visit_sim.py).  The stop's board is asked
of the town end itself (town_terminal ``town_end_key``, the one place a survival halt is named), as
tests/test_n1b_426_weapon_ready_halt_1201_recorded.py does.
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

from hengbot import me_staff_sequence, mining_loadout, town_terminal
from hengbot.cli import _consume_response_sequence
from hengbot.model import STORE_BLACK, SV_WAND_STONE_TO_MUD, TVAL_WAND, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from replay_town_arrival import cli_driver
from support.town_visit_sim import TownVisit, post
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-005-weapon-ready-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
STOP = "town:blocked:survival:combat_weapon_ready"
STOP_BOARD = "76"
BM_PAGE = "11"
STONE_TO_MUD = "wand:6"
WEAPONS = ("タルワール", "ショート・ソード")


def raw(index):
    return copy.deepcopy(DATA["boards"][index])


def fresh_policy(test, index):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    scratch = Path(holder.name)
    policy = _policy(scratch, MONRACE)
    first = parse_snapshot(raw(index), MONRACE)
    policy.prime(first)
    # DECLARED CONSTRUCTED: the skill list.
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    policy._in_store_ops_enabled = True
    # DECLARED RECONSTRUCTED: the absorption record (checkpoint 17:07:12) and the Stone to Mud
    # power the tail's boards report absorbed (12 charges a copy).
    record = me_staff_sequence.state(policy)
    record.absorbed = {**DATA["checkpoint"]["absorbed"], STONE_TO_MUD: 12}
    record.powers_read = True
    return policy, scratch


def home_answer():
    # DECLARED CONSTRUCTED: an empty Home (the capture holds no Home page).
    answer = raw(STOP_BOARD)
    answer["type"] = "knowledge"
    answer["knowledge"] = {"category": "home", "items": [], "menu_key": "9"}
    return answer


def read_home(policy, scratch):
    _consume_response_sequence([json.dumps(home_answer(), ensure_ascii=False) + "\n"], policy,
                               lambda _key: True, MONRACE, parse_snapshots=False,
                               knowledge_ledger_path=scratch / "knowledge.jsonl")


def hands(snapshot):
    return {item.slot: item for item in snapshot.equipment if item.slot in ("main_hand", "sub_hand")}


class N1e005WeaponReadyRecordedTest(unittest.TestCase):
    def test_the_recording(self):
        decisions = DATA["decisions"]
        self.assertEqual(decisions[-1][3], STOP)
        self.assertEqual(DATA["stdout_tail"][0], "<town-end-mining-close> mode=prepare")
        self.assertTrue(DATA["stdout_tail"][1].startswith(f"<{STOP}>"))
        # 22,003 -> 2,005 gold; four Stone to Mud wands at 1,645 and four Morivant trips.
        self.assertEqual((decisions[12][4], decisions[-1][4]), (22003, 2005))
        wands = [row for row in decisions if row[3] == "shop:in-store-buy"
                 and (row[5] or "").startswith("岩石溶解の魔法棒")]
        self.assertEqual([row[6] for row in wands], [1645] * 4)
        self.assertEqual(sum(row[3] == "me-staff:recharge-all" for row in decisions), 4)
        self.assertEqual(len(DATA["absorbed"]), 3)
        board = parse_snapshot(raw(STOP_BOARD), MONRACE)
        self.assertEqual({slot: item.is_digging_tool for slot, item in hands(board).items()},
                         {"main_hand": True, "sub_hand": True})
        carried = [item.name for item in board.inventory if item.is_melee_weapon]
        for weapon in WEAPONS:
            self.assertTrue(any(name.startswith(weapon) for name in carried), carried)

    def test_the_town_end_re_arms_after_the_mining_set_it_closes(self):
        policy, scratch = fresh_policy(self, STOP_BOARD)
        read_home(policy, scratch)
        # DECLARED RECONSTRUCTED: the stop's open set (stdout) and the run's ended return mark.
        policy._fundraising_mode = "prepare"
        policy._mining_hands_returned = False
        board = policy.with_known_skill_exp(parse_snapshot(raw(STOP_BOARD), MONRACE))
        self.assertTrue(mining_loadout.hands_lent(policy, board))
        with contextlib.redirect_stdout(io.StringIO()):
            key = town_terminal.town_end_key(policy, board)
        # Unfixed: '5', town:blocked:survival:combat_weapon_ready after the set's close.
        self.assertIsNone(policy._town_blocked_reason)
        self.assertEqual(policy.last_reason, "town:restore-combat-weapon")
        self.assertTrue(key.startswith("w"), key)
        # The visit goes on from the wield: no stop, a melee weapon in the main hand.
        visit = TownVisit(policy, raw(STOP_BOARD), pages={}, shelf=[], home_answer=home_answer(),
                          driver=cli_driver(scratch), scratch=scratch)
        visit.raw = visit.reply(key)
        post(policy, key)
        with contextlib.suppress(AssertionError):
            # The departure's walk to the dungeon entrance is a key the simulation does not answer.
            visit.run(12)
        reasons = [reason for _key, reason in visit.rows]
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")],
                         visit.rows)
        main = hands(parse_snapshot(visit.raw, MONRACE))["main_hand"]
        self.assertTrue(main.is_melee_weapon and not main.is_digging_tool, main.name)
        self.assertIn("town:travel-entrance", reasons, visit.rows)

    def test_the_black_market_sells_no_second_stone_to_mud(self):
        policy, _scratch = fresh_policy(self, BM_PAGE)
        page = parse_snapshot(raw(BM_PAGE), MONRACE)
        self.assertEqual(page.store.store_type, STORE_BLACK)
        wand = next(item for item in page.store.items
                    if (item.tval, item.sval) == (TVAL_WAND, SV_WAND_STONE_TO_MUD))
        self.assertEqual(wand.price, 1645)
        # Unfixed: the wand (black-market:stone-to-mud), no charged wand being carried.
        self.assertIsNone(policy._black_market_optional_purchase(page))
        self.assertEqual(policy._matching_live_purchase_rungs(page, wand), ())


if __name__ == "__main__":
    unittest.main()
