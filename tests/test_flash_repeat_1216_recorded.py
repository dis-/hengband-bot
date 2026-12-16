"""n1-a life-550, Angband 68F, 2026-12-16 ~18:17-18:19 (turns 6170233-6172368): a *Destruction* flash printed right after a
flash was not read, and the circle stayed on the map.

Owner 2026-12-16 (watching n1-a live): 「n1-a 探索の仕方がおかしい」.

The game appends 「 <xN>」 to a line printed right after the same line (view/display-messages.cpp
message_add / message_str), and the board sends that last line again with its new mark
(bot-json-output.cpp make_recent_messages_json).  destruction_use ``observe`` asked
``message in FLASH``: 「燃えるような閃光が発生した！ <x2>」 is not in it, so the use was settled as
one without a flash (``fallback``), and ``forget_circle``, ``certain_radius``,
monster_memory ``forget_destroyed`` and area_mapping ``note_destruction`` did not run: the circle
stayed on the map as ground to explore, its deleted monsters stayed remembered.  On this visit 5 of
the 11 flashes carry the mark; at game time 23:19 nine flashes came in 76 game turns
around (11, 58)-(12, 64).  Every reader of a board's line now asks game_messages ``shows``.

The fixture (tests/extract_flash_repeat_1216_fixture.py): every player-turn board of the visit.

DECLARED REPLAY (open loop): a fresh policy (tests.support.recorded ``_policy``) is given every
recorded board of the visit in order through ``choose_key`` (which runs destruction_use
``observe``); its keys are not sent, so the live bot's use on the board before each flash is set as destruction_use ``key`` sets it (``pending``: the floor, the turn, the
player's cell; ``pending_monsters``: the hostiles shown); the flash board then settles it through
``choose_key``.  A use the replayed policy chose itself on a board that no flash followed is
settled as one without a flash; the rows count only what each flash board changed.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import tempfile
import unittest
from pathlib import Path

from hengbot import area_mapping, destruction_use
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "flash-repeat-1216" / "boards.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
FLASH_TEXT = "燃えるような閃光が発生した！"
# The visit's first flash with the mark: 「燃えるような閃光が発生した！ <x2>」 at (11, 60).
FIRST_MARKED_TURN = 6172196


def _flash(board) -> str | None:
    """The record's own flash line on ``board`` (the test reads the record, not the bot)."""
    return next((message for message in board.messages if message.startswith(FLASH_TEXT)), None)


def _pend(policy, board) -> None:
    """The live bot's use on ``board`` (destruction_use ``key``: memory.pending and the hostiles
    shown), which the open-loop replay did not send."""
    memory = destruction_use._memory(policy)
    memory.powerful = False
    memory.pending = (board.floor_key, board.turn, board.player.position)
    memory.pending_monsters = tuple(
        (monster.index, monster.race_id, monster.position.y, monster.position.x, monster.name)
        for monster in (*board.visible_monsters, *board.detected_monsters) if monster.hostile)


def replay():
    """(rows, policy, last snapshot): a row per flash board (turn, the line, circles recorded
    after it, the use read as one without a flash)."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    first = policy.with_known_skill_exp(parse_snapshot(CASE["boards"][0], MONRACE))
    policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
    rows, previous, snapshot = [], None, None
    for raw in CASE["boards"]:
        board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
        line = _flash(board)
        fallback = None
        if line is not None and previous is not None:
            _pend(policy, previous)
            fallback = destruction_use._memory(policy).fallback
        policy.choose_key(board)
        snapshot = board
        if line is not None:
            memory = destruction_use._memory(policy)
            rows.append((board.turn, line, area_mapping.circle_count(policy, snapshot),
                         memory.fallback is not None and fallback is None, memory.pending is not None))
        previous = board
    return rows, policy, snapshot


DIRECTORIES = []


class FlashRepeat1216Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.policy, cls.snapshot = replay()

    def test_the_record_has_marked_flashes(self):
        marked = [row for row in self.rows if row[1] != FLASH_TEXT]
        self.assertEqual(len(self.rows), 11)
        self.assertEqual(len(marked), 5, marked)
        self.assertIn(FIRST_MARKED_TURN, [row[0] for row in marked])

    def test_every_flash_records_its_circle(self):
        # Each flash after the first adds one circle of the floor visit (the first one, at the
        # visit's third board, is not kept by the fresh replayed policy; not looked into).  On main
        # the five marked flashes added none.
        added = [after[2] - before[2] for before, after in zip(self.rows, self.rows[1:])]
        self.assertEqual(added, [1] * (len(self.rows) - 1), self.rows)

    def test_a_marked_flash_is_no_use_without_a_flash(self):
        # On main the use was settled as one without a flash (``fallback`` set).
        unsettled = [row for row in self.rows if row[3] or row[4]]
        self.assertEqual(unsettled, [], unsettled)


if __name__ == "__main__":
    unittest.main()
