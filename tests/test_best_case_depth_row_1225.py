"""An unread ego that may hide the ability of a deeper row is not sold (coordinator 2026-12-25).

DECLARED CONSTRUCTED, from the first board of n1-b life-472's recorded visit (fixture
n1b-472-gate-destination-1224: Warrior-Mage Lv29, recall depth 21F, eight depth abilities missing,
among them the poison resistance the 26F row asks):

* that checkpoint's Home rows are from before the board's ``ego_id`` was read, so each row of an
  ego gets the id lib/edit gives its name;
* one row, トロルスレイヤーのヌンチャク, is made a ドラゴンスレイヤーの one: that ego shows no resistance
  to poison and may hide it.

``fixtures/n1b-472-best-case-1225.json`` is the background worker's own answer (best_case_gear
``judge_owing_job``) to its own job on that board; ``python tests/test_best_case_depth_row_1225.py
write`` writes it again (about two minutes).  The melee finale's search asks shards, telepathy, nether,
chaos and confusion resistance and free action, so a piece that may hide one of those is found by
it; poison resistance and see invisible are asked by the depth bands alone, and the ordinary search
wears a piece for them only when its whole set meets the band: the answer says ``sell``.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import shutil
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import ability_sources, best_case_gear, item_fate, loadout_worker
from hengbot.equipment_optimizer import equipment_move_identity
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURES = Path(__file__).with_name("fixtures")
ANSWER = FIXTURES / "n1b-472-best-case-1225.json"
WEAPON_TVALS, WEAPON_EGO_SLOT = (20, 21, 22, 23), 24
TR_RES_POIS = 52
TROLL_SLAYER, DRAGON_SLAYER = "トロルスレイヤーのヌンチャク (2d3) (+7,+2) (+1)", 95


def _with_ego_id(item):
    if not item.is_ego or item.ego_id:
        return item
    found = [(len(entry["name"]["ja"]), ego_id) for ego_id, entry in best_case_gear._egos().items()
             if entry["name"].get("ja") and entry["name"]["ja"] in item.name
             and (entry["slot"] == WEAPON_EGO_SLOT) == (item.tval in WEAPON_TVALS)]
    longest = [ego_id for size, ego_id in found if size == max(found)[0]]
    # A name two egos share does not tell which: the row waits, as the recorded one does.
    return replace(item, ego_id=longest[0]) if len(longest) == 1 else item


def _dragon_slayer(item):
    shown = [name for name in best_case_gear._egos()[DRAGON_SLAYER]["flags"] if not name.startswith("XTRA")]
    return replace(item, name=item.name.replace("トロル", "ドラゴン"), ego_id=DRAGON_SLAYER,
                   known_flags=best_case_gear._numbers(shown))


def young_home(directory):
    """(policy, board) of the recorded visit's first board, the Home's egos named (docstring)."""
    with contextlib.redirect_stdout(io.StringIO()):
        policy, _journal, steps = load(FIXTURES / "n1b-472-gate-destination-1224", directory,
                                       driver=cli_driver(directory))
        board = steps[0][1]()
    items = tuple(_dragon_slayer(item) if item.name == TROLL_SLAYER else _with_ego_id(item)
                  for item in policy._home_knowledge_items)
    policy._home_knowledge_items = items
    policy._equipment_catalog.complete_home_scan(items)
    policy._equipment_catalog.refresh_carried(board.inventory, board.equipment)
    policy._best_case_gear_path = directory / best_case_gear.FILE
    return policy, board


class DeeperRowHopeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder = TemporaryDirectory()
        cls.addClassCleanup(cls.holder.cleanup)
        cls.policy, cls.board = young_home(Path(cls.holder.name))
        shutil.copyfile(ANSWER, cls.policy._best_case_gear_path)
        verdicts = json.loads(ANSWER.read_text(encoding="utf-8"))["verdicts"]
        cls.sell = [owned for owned in cls.policy._equipment_catalog.items
                    if best_case_gear.owes_identify(owned.item)
                    and verdicts.get(equipment_move_identity(owned.item)) == best_case_gear.SELL]

    def fates(self, board):
        best_case_gear.refresh_sold_unread(self.policy, board)
        return {owned.id: item_fate.fate(self.policy, board, owned.item, "home") for owned in self.sell}

    def hides(self, owned, flag):
        return flag not in owned.item.known_flags and any(
            flag in case.item.known_flags for case in best_case_gear.best_cases(owned))

    def test_a_hidden_resistance_a_deeper_row_asks_is_read_first(self):
        self.assertIn("resist_pois", ability_sources.gap_abilities(self.policy, self.board))
        hopes = [owned for owned in self.sell if self.hides(owned, TR_RES_POIS)]
        self.assertTrue(hopes)
        fates = self.fates(self.board)
        self.assertEqual({fates[owned.id] for owned in hopes}, {item_fate.IDENTIFY})
        # What closes no row, whatever it hides, is sold as the answer says.
        self.assertIn(item_fate.SELL, fates.values())
        # Without the rule the searches' answer sold them.
        with mock.patch.object(best_case_gear, "_closes_depth_row", lambda *_args: False):
            fates = self.fates(self.board)
        self.assertEqual({fates[owned.id] for owned in hopes}, {item_fate.SELL})

    def test_the_rows_met_by_the_worn_kit_keep_nothing(self):
        # DECLARED: one worn piece gives every ability still missing.
        flags = ability_sources.object_ability_flags()
        lacking = frozenset(flags[name] for name in
                            ability_sources.gap_abilities(self.policy, self.board))
        body = next(piece for piece in self.board.equipment if piece.slot == "body")
        board = replace(self.board, equipment=tuple(
            replace(piece, known_flags=piece.known_flags | lacking) if piece is body else piece
            for piece in self.board.equipment))
        self.assertFalse(ability_sources.gap_abilities(self.policy, board))
        before, after = self.fates(self.board), self.fates(board)
        self.assertLess(sum(fate == item_fate.IDENTIFY for fate in after.values()),
                        sum(fate == item_fate.IDENTIFY for fate in before.values()))


def write():
    with TemporaryDirectory(ignore_cleanup_errors=True) as holder:
        policy, board = young_home(Path(holder))
        job = next(job for job in loadout_worker.compose_jobs(policy, board)
                   if job["mode"] == best_case_gear.MODE)
        answer = best_case_gear.judge_owing_job(job, 600.0)
        print("rounds", answer["rounds"], "complete", answer["complete"])
        if answer["complete"]:
            ANSWER.write_text(json.dumps(answer, sort_keys=True, indent=0) + "\n",
                              encoding="utf-8", newline="\n")


if __name__ == "__main__":
    write() if sys.argv[1:] == ["write"] else unittest.main()
