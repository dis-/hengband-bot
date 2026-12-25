"""decision-stall-loadout-1224: a WIS drain on the way home keeps the background search's answer.

n1-e life-026 (Zombie Magic-Eater Lv30, 2026-12-24): the town decisions 48200
(11:20:33, 30.6 s, cut) and 48241 (11:21:13, 28.7 s, complete) ran the whole equipment search
inside the decision while the background worker's complete answer of 11:19:55 waited under a key
differing in ``inputs`` only.  A WIS drain just before the recall had taken the board's saving
throw from 106 to 105, and ``saving_base`` took out the worn set's WIS term at the undrained
maximum, so the drain read as one point less for every loadout.

The fixture is the call of ``prepare_warrior_optimization`` at decision 48200 (captured by
replaying the visit's town-arrival checkpoint through ``choose_key``) and the digest of the
``inputs`` part of the worker's recorded key.
"""

import tests  # noqa: F401 -- isolate runtime paths

import hashlib
import json
import lzma
import pickle
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import warrior_optimization
from hengbot.loadout_memory import SearchMemory
from hengbot.me_loadout_offense import attack_uses_as_read
from hengbot.monrace_knowledge import load_monrace_knowledge

FIXTURE = Path(__file__).parent / "fixtures" / "n1e-026-wis-drain-key-1224.pkl.xz"
RECORDED = pickle.loads(lzma.decompress(FIXTURE.read_bytes()))
EDIT = Path("C:/hengband/lib/edit")
BOARD_SAVING, WORKER_SAVING = 105, 106


class _Keyed(Exception):
    pass


class WisDrainKeyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs, cls.parts = cls.search_key(RECORDED["snapshot"])

    @staticmethod
    def search_key(snapshot):
        """The evaluator's inputs and the memory key's parts of the search on ``snapshot``."""
        call = dict(RECORDED["inputs"])
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the calibration's stat key read off the given board; on the recorded board it is the recorded one
        call["calibration"] = replace(
            call["calibration"], visible_stat_key=snapshot.player.printed_stat_cur_key)
        seen = {}
        keyed = warrior_optimization._search_memory_key

        def key(*arguments):
            seen["inputs"], seen["parts"] = arguments[5], keyed(*arguments)[1]
            raise _Keyed

        with mock.patch.object(warrior_optimization, "_search_memory_key", key):
            try:
                warrior_optimization.prepare_warrior_optimization(
                    snapshot, RECORDED["items"], load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"),
                    **call,
                    search_memory=SearchMemory(None))
            except _Keyed:
                pass
        return seen["inputs"], seen["parts"]

    def test_the_recorded_board_is_wis_drained(self):
        player = RECORDED["snapshot"].player
        self.assertIn("wis", player.drained_stats)
        self.assertEqual(player.saving_skill, BOARD_SAVING)

    def test_the_drained_board_has_the_workers_inputs(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the comparison value: the recorded digest was taken over the raw inputs, saving throw 106
        worker = replace(
            self.inputs, current_hp=0, magic_eater=attack_uses_as_read(self.inputs.magic_eater),
            defense=replace(self.inputs.defense, saving_skill=WORKER_SAVING))
        # The digest was recorded before the inputs carried ``storm`` (the SPELL finale's, None here).
        form = warrior_optimization._canonical_optimizer_input(worker)
        self.assertIsNone(form.pop("storm"))
        encoded = json.dumps(form, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        self.assertEqual(hashlib.sha256(encoded.encode("utf-8")).hexdigest(),
                         RECORDED["worker_inputs_digest"])

    def test_the_drained_boards_key_is_the_undrained_ones(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the WIS drain taken back (the worker's
        # dungeon board was not kept): WIS at its printed top, the saving throw 106.
        player = RECORDED["snapshot"].player
        use = list(player.stat_use)
        use[2] = 8  # the board's printed "top"
        undrained = replace(RECORDED["snapshot"], player=replace(
            player, saving_skill=WORKER_SAVING, stat_use=tuple(use),
            drained_stats=tuple(name for name in player.drained_stats if name != "wis")))
        inputs, parts = self.search_key(undrained)
        self.assertEqual(inputs.saving_base, self.inputs.saving_base)
        self.assertEqual(parts, self.parts)

    def test_another_saving_throw_is_another_key(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: ten points less that no drain explains.
        player = RECORDED["snapshot"].player
        lower = replace(RECORDED["snapshot"], player=replace(
            player, saving_skill=BOARD_SAVING - 10))
        self.assertNotEqual(self.search_key(lower)[1]["inputs"], self.parts["inputs"])


if __name__ == "__main__":
    unittest.main()
