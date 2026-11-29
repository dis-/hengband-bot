"""The destination gates read the weapon the lent hands return to (n1-a life-546, 2026-11-29).

n1-a life-546 (Amberite Rogue CL41; recall depths Angband 50, the Castle 42) came back to town at
18:28:20 from a supply stock-out's one-run mining set (Yeek cave 1F) with ドワーフのショベル in the
main hand and ★シミター『ソウルソード』 {r獄因沌…;視} in the pack.  The hands stayed lent to the digger
(mining_loadout ``hands_lent``) until an ordinary departure asked for the weapon; the visit's swap
waited on ``pack-space-required:1``, so the destination gates read the shovel: resist_neth and
see_invisible missing at the Castle's 42F, no landing safe (row 56, live
``fundraising:no-safe-destination:depth-gate:destination-50``), the fundraising plan exhausted, and
``town:blocked:depth-gate:destination-50`` 24 times to the loop guard.

ability_sources ``lent_hands_abilities``: in town, while the hands are lent, the gates read the
pieces the lending returns them to (slot_lending ``return_item``) as they read the visit target's.

Recorded (tests/extract_n1a_546_lent_hands_gate_1129_fixture.py): the town-arrival checkpoint of
the stop's incident capture, journal rows 0-58, replayed through ``choose_key``, rows 0-55 as
recorded.

DECLARED CONSTRUCTED: row 58's board with the Soul Sword wielded and the shovel in its pack slot,
its abilities added to the worn ones (what row 57's re-arm ``wqn`` would show; the recorded boards
after row 56 are live's, which kept the shovel).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import ability_sources, dive_floor
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-lent-hands-gate-1129"
DEPARTURE_ROW, REARM_ROW, WIELDED_ROW = 56, 57, 58
CASTLE, ANGBAND = 12, 1
TR_RES_NETHER = 60


def _wielded(board):
    """DECLARED CONSTRUCTED (module docstring): the pack's neth weapon in the main hand."""
    sword = next(item for item in board.inventory
                 if item.is_melee_weapon and not item.is_digging_tool and TR_RES_NETHER in item.known_flags)
    shovel = next(item for item in board.equipment if item.slot == "main_hand")
    gained = {ability for ability, flag in ability_sources.object_ability_flags().items()
              if flag in sword.known_flags}
    sources = dict(board.player.ability_sources)
    for ability in gained:
        sources[ability] = frozenset({"equipment"})
    player = replace(board.player, abilities=frozenset(board.player.abilities) | gained,
                     ability_sources=sources)
    return replace(board, player=player,
                   equipment=[replace(sword, slot="main_hand") if item is shovel else item
                              for item in board.equipment],
                   inventory=[replace(shovel, slot=sword.slot) if item is sword else item
                              for item in board.inventory])


class N1a546LentHandsGate1129RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.mismatches, cls.decided = [], {}
        for row, supply in steps:
            board = supply()
            if row["row"] == WIELDED_ROW:
                board = _wielded(board)
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            cls.decided[row["row"]] = (board, key, policy.last_reason, (row["key"], row["reason"]))
            if row["row"] < DEPARTURE_ROW and (key, policy.last_reason) != (row["key"], row["reason"]):
                cls.mismatches.append((row["row"], key, policy.last_reason))
            if row["row"] == WIELDED_ROW:
                break
            posted = key if row["row"] >= DEPARTURE_ROW else row["key"]
            if posted:
                policy.confirm_key_posted(posted)
        cls.policy = policy

    def test_rows_before_the_departure_replay_as_recorded(self):
        self.assertEqual(self.mismatches, [])

    def test_the_departure_asks_for_the_weapon_instead_of_finding_no_destination(self):
        board, key, reason, live = self.decided[DEPARTURE_ROW]
        self.assertTrue(live[1].startswith(
            "town:entrance-step-off:fundraising:no-safe-destination:depth-gate:destination-50"), live)
        self.assertEqual(next(item for item in board.equipment if item.slot == "main_hand").is_digging_tool, True)
        self.assertNotIn("no-safe-destination", reason)
        self.assertEqual((reason, key), ("town:entrance-step-off:town:end-step-off", "9"))
        _board, key, reason, _live = self.decided[REARM_ROW]
        self.assertEqual((reason, key), ("town:restore-combat-weapon", "wqn"))

    def test_with_the_weapon_back_the_castle_band_is_the_destination(self):
        board, _key, _reason, _live = self.decided[WIELDED_ROW]
        self.assertEqual(self.policy._missing_required_abilities(board, 42, owned=True), frozenset())
        self.assertEqual(board.dungeon_recall_depths[CASTLE], 42)
        self.assertEqual(board.dungeon_recall_depths[ANGBAND], 50)
        self.assertEqual(dive_floor.pick_refused(self.policy, board, refused_depth=50), CASTLE)
        self.assertEqual(dive_floor.band(self.policy, board), (38, 42))


if __name__ == "__main__":
    unittest.main()
