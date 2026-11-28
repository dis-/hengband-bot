"""The depth table's shard row is met outside the ring slots (owner 2026-11-28, verbatim
「今のまま。貴重な指輪枠を使うべきではない。」; policy_constants RING_EXCLUDED_ABILITIES).

Recorded (tests/fixtures/n1c-224-loot-danger-1128, tests/extract_n1c_224_loot_danger_1128_fixture.py):
n1-c life-224 (zombie Magic-Eater CL47, Angband 95F, no shard resistance worn).  On turn 9050899
the hunt fetch stood one cell from 「耐破片の指輪 {未鑑定}」 at (46,82) after walking 15 decisions to it
(the owner's pick rules then destroyed it on 9050902).

DECLARED CONSTRUCTED: ``test_b`` gives the recorded 95F board's worn speed ring (sub_ring) and then
its worn body armour the shard flag (TR_RES_SHARDS 59), with the board's ``equipment`` source of
shard resistance; ``test_c`` builds the shelf and loadout pieces from the recorded board's worn ring
and body armour.
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
from dataclasses import replace
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import ability_sources, equipment_optimizer, hunt_items
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-224-loot-danger-1128"
TR_RES_SHARDS = 59
SHARD_RING = Position(46, 82)
SHARD = "resist_shard"


class ShardNoRingSlot1128RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        lines = lzma.decompress((FIXTURE / "boards-95f.jsonl.xz").read_bytes()).decode("utf-8")
        cls.boards = {row["turn"]: row for row in map(json.loads, filter(str.strip, lines.splitlines()))}

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.policy = _policy(Path(directory.name), self.monrace)

    def board(self, raw):
        board = parse_snapshot(copy.deepcopy(raw), self.monrace)
        self.policy.prime(board)
        return board

    def test_a_the_shard_ring_is_no_hunt_item(self):
        board = self.board(self.boards[9050899])
        names = board.found_item_names.get(SHARD_RING)
        self.assertEqual(names, ("耐破片の指輪 {未鑑定}",))
        # Recorded: a hunt pile (the jewellery clause), walked to from 9050860.
        self.assertNotIn(SHARD_RING, hunt_items.hunt_piles(self.policy, board))

    def _worn_shard(self, slot):
        raw = copy.deepcopy(self.boards[9050899])
        for item in raw["equipment"]:
            if item["slot"] == slot:
                item["known_flags"] = sorted(set(item.get("known_flags", [])) | {TR_RES_SHARDS})
        raw["player"]["ability_sources"][SHARD] = {
            "equipment": True, "permanent": False, "temporary": False}
        return self.board(raw)

    def test_b_a_worn_ring_does_not_meet_the_row_and_body_armour_does(self):
        ring = self._worn_shard("sub_ring")
        self.assertIn(SHARD, ring.player.abilities)
        self.assertIn(SHARD, self.policy._missing_required_abilities(ring, 95))
        body = self._worn_shard("body")
        self.assertNotIn(SHARD, self.policy._missing_required_abilities(body, 95))

    def test_c_a_ring_shelf_row_closes_no_row_and_a_ring_slot_gives_none(self):
        board = self.board(self.boards[9050899])
        worn = {item.slot: item for item in board.equipment}
        ring = replace(worn["sub_ring"], known_flags=worn["sub_ring"].known_flags | {TR_RES_SHARDS})
        body = replace(worn["body"], known_flags=worn["body"].known_flags | {TR_RES_SHARDS})
        flags = {TR_RES_SHARDS}
        self.assertEqual(ability_sources.row_flags(ring, flags), frozenset())
        self.assertEqual(ability_sources.row_flags(body, flags), frozenset(flags))
        owned = equipment_optimizer.OwnedEquipment
        with_ring = equipment_optimizer.Loadout(
            (("sub_ring", owned("r", ring, "equipped", "sub_ring")),), "one")
        with_body = equipment_optimizer.Loadout(
            (("body", owned("b", body, "equipped", "body")),), "one")
        self.assertNotIn(SHARD, equipment_optimizer.loadout_abilities(with_ring))
        self.assertIn(SHARD, equipment_optimizer.loadout_abilities(with_body))


if __name__ == "__main__":
    unittest.main()
