"""home_route_projection: the decision row's Home route, computed in town only.

Supervisor 2026-12-18 (dungeon-facts-1218): in the dungeon the row keeps the key, every field
None and ``not_computed`` = "dungeon", so a reader cannot take it for "no Home work pending".
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import home_route_projection
from tests.test_life_records import board


class DungeonRowTest(unittest.TestCase):
    def _state(self, snapshot):
        from tests.support.recorded import EDIT, _policy
        from hengbot.monrace_knowledge import load_monrace_knowledge
        with TemporaryDirectory() as scratch:
            policy = _policy(Path(scratch),
                             load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
            policy.prime(snapshot)
            return policy.equipment_optimization_state(snapshot)["home_route_projection"]

    def test_a_dungeon_board_says_not_computed(self):
        projection = self._state(board(depth=49, turn=20))
        self.assertEqual(projection["not_computed"], home_route_projection.NOT_COMPUTED_IN_DUNGEON)
        self.assertEqual({name: projection[name] for name in home_route_projection.FIELDS},
                         dict.fromkeys(home_route_projection.FIELDS))

    def test_a_town_board_is_computed(self):
        projection = self._state(board(depth=0, turn=10))
        self.assertNotIn("not_computed", projection)
        self.assertEqual(set(projection), set(home_route_projection.FIELDS))
        self.assertIsInstance(projection["home_owner_goal_pending"], bool)
        self.assertIsInstance(projection["equipment_work_need_present"], bool)


if __name__ == "__main__":
    unittest.main()
