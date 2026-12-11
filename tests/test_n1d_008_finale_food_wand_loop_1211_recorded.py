"""The finale food step's split wands stay carried: the Home deposit reads the step's own carry
(n1-d life-008, 2026-12-11).

Recorded (tests/extract_n1d_008_finale_food_wand_loop_1211_fixture.py,
``n1d-008-finale-food-wand-loop-1211``): the town-arrival checkpoint of 20:17:07 (turn 5873051,
Zombie Magic-Eater Lv49, preparing the 99F/100F expeditions) and its 171 journal rows.  The
preparation phase took its supplies from the Home and entered its food step (finale_prep
``_food_key``, owner 2026-11-21 「謎の魔法棒を銘を分けて3本持って食料とする」) with one stack of 15
Wands of Wonder (359 charges).  The step inscribed it {@E1} (row 71), dropped one on the Magic
shop's entrance, which holds no object, so it landed south and seek-loot's step picked it up again
(rows 72-73), dropped one on the floor (74), inscribed the 14 {@E2} (75) and picked the {@E1} up
(76).  The Home deposit then put the split {@E1} wand away (78, ``dpdc1``), and the step split the
next one from the 14, the freed label {@E1} on the rest: 12 rounds, 25 drops, until
town:blocked:stage-deadline:home at 20:18:28 (row 170).

Cause: the finale's carry of the Wand of Wonder (angband_finale ``retention``, the reservation the
Home deposit reads) was three wands of the kind in pack order: the 14-wand stack ahead in the pack
took all three and the split stack's reservation was 0 (surplus), while the food step counts three
inscribed stacks.

Fix: the food step answers its wands' carry per stack (finale_prep ``food_retention``): one wand on
each of the first three stacks, the inscribed ones first, and the wands still to be split on the
first splittable kept stack.  The recorded row 78 deposits the Healing potion only.

Simulated past the recording (DECLARED CONSTRUCTED, tests/support/town_visit_sim): the board of
row 78 with the town map of row 77; the Home is the list the visit read at row 82 with row 78's
deposit (the {@E1} wand and one Healing potion) undone; the stores show the pages the recording
showed.  The food step splits the third stack, finishes with three inscribed stacks and the phase
goes on to its loadout step; no wand goes to the Home.

Revert proof: with the pack-order allocation for the wands the 171 recorded rows replay to the stop.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_finale, finale_prep
from hengbot.policy import HengbotPolicy
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-008-finale-food-wand-loop-1211"
STOP = "town:blocked:stage-deadline:home"
DIVERGENCE = 78
WONDER = "謎の魔法棒"
NO_DUMP = mock.patch.object(HengbotPolicy, "_publish_character_dump",
                            lambda self, *args, **kwargs: None)


def pack_order_retention(policy, snapshot, item):
    """angband_finale ``retention`` before the fix: the kind's carry in pack order."""
    target = angband_finale.carry_target(policy, snapshot, item)
    if target is None or not target:
        return None
    before = 0
    for stack in snapshot.inventory:
        if stack is item or stack.slot == item.slot:
            break
        if angband_finale._kind(stack) == angband_finale._kind(item) and getattr(stack, "aware", True):
            before += stack.count
    return min(item.count, max(0, target - before))


def wands(board, policy):
    """(slot, inscription, count, reservation) of the pack's Wands of Wonder."""
    return [(item.slot, item.inscription, item.count, policy._retention_reservation(board, item))
            for item in finale_prep.food_stacks(board)]


def replay(root: Path):
    """Decide the recorded boards until the first decision that differs.

    (policy, driver, journal, rows, boards): ``rows`` are (recorded reason, recorded key, reason,
    key, wands) per decision, ``boards`` the raw boards decided.
    """
    driver = cli_driver(root)
    policy, journal, steps = load(FIXTURE, root, driver=driver)
    # The Home history lives in the process's runtime directory, shared by the replays (and by
    # the modules of a batch): start from none (the callers leave none).
    policy._home_disposal.history_path.unlink(missing_ok=True)
    rows, boards = [], []
    for index, (recorded, supply) in enumerate(steps):
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            chosen = policy.choose_key(board)
            key = driver(policy, board, chosen)
        rows.append((recorded["reason"], recorded["key"], policy.last_reason, chosen,
                     wands(board, policy)))
        boards.append(json.loads(journal[index]["line"]))
        if (policy.last_reason, chosen) != (recorded["reason"], recorded["key"]):
            return policy, driver, journal, rows, boards, key
        post(policy, key)
    return policy, driver, journal, rows, boards, None


def home_answer(journal, row):
    """The Home list (``~9``) the policy read with ``row``'s board."""
    for line in journal[row]["inputs"]:
        answer = json.loads(line) if isinstance(line, str) else line
        if isinstance(answer, dict) and "knowledge" in answer:
            return answer
    raise AssertionError(row)


def store_pages(boards):
    """The last page the recording showed of each store."""
    return {raw["store"]["store_type"]: raw["store"] for raw in boards if raw.get("store")}


class FinaleFoodWandLoop008Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        with NO_DUMP:
            (cls.policy, driver, cls.journal, cls.rows, cls.boards,
             cls.posted) = replay(cls.root)
        cls.drivers = (driver,)  # a plain class attribute would bind as a method

    @classmethod
    def tearDownClass(cls):
        cls.policy._home_disposal.history_path.unlink(missing_ok=True)
        cls._tmp.cleanup()

    def test_recorded_rows_until_the_deposit(self):
        self.assertEqual(len(self.rows), DIVERGENCE + 1)
        for index, (recorded_reason, recorded_key, reason, key, _wands) in enumerate(self.rows[:-1]):
            self.assertEqual((reason, key), (recorded_reason, recorded_key), index)
        self.assertEqual(self.rows[76][2:4], ("finale-prep:food:pickup", "g"))
        recorded_reason, recorded_key, reason, key, held = self.rows[DIVERGENCE]
        self.assertEqual((recorded_reason, recorded_key), ("home:atomic-deposit", "dpdc1\r\x1b"))
        # The split wand (p) is the step's: only the Healing potion goes to the Home.
        self.assertEqual((reason, key), ("home:atomic-deposit", "dc1\r\x1b"))
        self.assertEqual(held, [("o", "@E2", 14, 2), ("p", "@E1", 1, 1)])

    def visit(self, limit=120):
        """Simulate the visit from row 78's decision on."""
        policy, driver = self.policy, self.drivers[0]
        raw = copy.deepcopy(self.boards[DIVERGENCE])
        raw["grid_map"] = copy.deepcopy(self.boards[DIVERGENCE - 1]["grid_map"])
        knowledge = copy.deepcopy(home_answer(self.journal, 82))
        shelf = knowledge["knowledge"]["items"]
        # Undo row 78's recorded deposit: the {@E1} wand merged into the Home's 23-charge wand,
        # and one Healing potion.
        before = home_answer(self.journal, 66)["knowledge"]["items"]
        index = next(i for i, item in enumerate(shelf) if WONDER in item["name"])
        shelf[index] = copy.deepcopy(next(item for item in before if WONDER in item["name"]))
        healing = next(item for item in shelf if (item["tval"], item["sval"]) == (75, 37))
        healing["count"] -= 1
        town = TownVisit(policy, raw, pages=store_pages(self.boards), shelf=shelf,
                         home_answer=knowledge, driver=driver, scratch=self.root)
        town.raw = town.reply(self.posted)  # row 78's deposit
        post(policy, self.posted)
        with NO_DUMP, contextlib.redirect_stdout(io.StringIO()):
            for _ in range(limit):
                board, key = town.decide()
                reason = policy.last_reason or ""
                if reason.startswith("town:blocked:") or finale_prep.phase(policy).step not in (
                        finale_prep.FOOD,):
                    break
                try:
                    following = town.reply(key)
                except UnknownKey:
                    break
                post(policy, key)
                town.raw = following
                if key.startswith("~9"):
                    town.consume_home_answer()
        return town, board

    def test_visit_finishes_the_food_step(self):
        town, board = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked:")],
                         reasons)
        self.assertTrue(finale_prep.food_done(board), wands(board, self.policy))
        self.assertNotEqual(finale_prep.phase(self.policy).step, finale_prep.FOOD)
        self.assertEqual(sorted(item.inscription for item in finale_prep.food_stacks(board)),
                         ["@E1", "@E2", "@E3"])
        self.assertFalse([event for event in town.events
                          if event[0] == "deposit" and WONDER in event[1]], town.events)
        self.assertLessEqual(reasons.count("finale-prep:food:drop"), 2, reasons)

    def test_revert_replays_the_loop_to_the_stop(self):
        with TemporaryDirectory() as tmp, NO_DUMP, mock.patch.object(
                angband_finale, "retention", pack_order_retention):
            policy, _driver, _journal, rows, _boards, _posted = replay(Path(tmp))
            policy._home_disposal.history_path.unlink(missing_ok=True)
        self.assertEqual(len(rows), 171)
        for recorded_reason, recorded_key, reason, key, _wands in rows:
            self.assertEqual((reason, key), (recorded_reason, recorded_key))
        self.assertEqual(rows[-1][2], STOP)
        self.assertEqual(sum(row[2] == "finale-prep:food:drop" for row in rows), 25)


if __name__ == "__main__":
    unittest.main()
