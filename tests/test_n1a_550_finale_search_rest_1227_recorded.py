"""n1-a life-550, Angband 99F, 2026-12-27 20:13:49-20:19:55: the search for Oberon rested.

The quest search's cast stops waited for the 1000-turn search spacing with a game rest
(``quest-search:wait-redetect``, ``R<n>``): 47,017 of the floor's 49,190 game turns, with a Rod of
Detection ready on 1,333 of the 1,339 waiting boards.  Coordinator 2026-12-27 (decision W), on the
owner's 2026-11-21 「99F 100Fでの休憩は許可していない」: on a floor of the battle no rest is made, a
ready detection is cast on the cast stop without the spacing, and with none ready the lap goes on.

The record: ``fixtures/n1a-550-finale-search-rest-1227`` (two waits).  DECLARED: as
tests/test_n1a_550_finale_sealed_pocket_1227_recorded.py (its policy, open-loop: the recorded boards
do not show the new keys' effects)."""
import copy
import gzip
import json
import unittest
from pathlib import Path
from unittest import mock

from hengbot import angband_finale_battle, me_powers, quest_target_search
from hengbot.monrace_knowledge import load_monrace_knowledge

from tests.support import finale_416
from tests.support.recorded import EDIT
from tests.test_finale_lap_after_loss_1123_recorded import GIVE_UP
from tests.test_n1a_550_finale_sealed_pocket_1227_recorded import answer, began, parsed, started

RECORD = Path(__file__).with_name("fixtures") / "n1a-550-finale-search-rest-1227"
STOP = 25085792      # on the cast stop (10,23), 8 game turns after the last cast
LAP = "quest-search:loop"
DETECT = "quest-search:detect"


def rows(name):
    with gzip.open(RECORD / name, "rt", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


class NoRest(unittest.TestCase):
    def play(self, last=None, change=None):
        """[(board, key, reason)] of the record up to the turn ``last``, whose row ``change`` edits."""
        policy, answers = started(type(self)), []
        for row in rows("state.jsonl.gz"):
            if row["type"] != "player_turn" or (last is not None and row["turn"] > last):
                continue
            if change is not None and row["turn"] == last:
                row = copy.deepcopy(row)
                change(row)
            board = parsed(policy, row)
            if not answers:
                began(policy, board)
            answers.append((board, *answer(policy, board)))
        return answers

    def test_the_record_rested(self):
        rested = [row for row in rows("decisions.jsonl.gz")
                  if row["reason"] == quest_target_search.REDETECT_WAIT_REASON]
        self.assertGreater(len(rested), 20)
        self.assertTrue(all(row["key"].startswith("R") for row in rested))

    def test_no_rest_and_the_cast_without_the_spacing(self):
        answers = self.play()
        self.assertFalse([(board.turn, key) for board, key, reason in answers
                          if reason == quest_target_search.REDETECT_WAIT_REASON
                          or (key or "").startswith("R")])
        self.assertEqual({board.turn: reason for board, _, reason in answers}[STOP], DETECT)

    def test_with_no_detection_ready_the_lap_goes_on(self):
        """DECLARED CONSTRUCTED: all three Rods of Detection charging on the cast stop."""
        # DECLARED CONSTRUCTED: the rods' charging count
        def spent(row):
            rod = next(item for item in row["inventory"] if item["name"].startswith("全感知のロッド"))
            rod["charging_count"] = rod["count"]
        _board, _key, reason = self.play(STOP, spent)[-1]
        self.assertEqual(reason, LAP)


class AbsorbedDetection(unittest.TestCase):
    def test_the_absorbed_row_casts_on_the_cast_stop_without_the_spacing(self):
        """n1-b life-416 (Magic-Eater, Angband 99F, the fixture and the DECLARED state of
        tests/test_finale_lap_after_loss_1123_recorded.py): the absorbed Detection is cast on
        CAST_TURN.  DECLARED CONSTRUCTED: the search spacing read as not come (``redetect_due``
        False), and the board as a cast stop whose cast is due (``cast_stop_due``, pinned above on
        the record) or not."""
        CAST_TURN = 4298041
        CAST = "me-power:hunt-target-unseen:detect-all:powerful"
        boards = [row for row in finale_416.boards("finale-floor-2108-n1b-416-1123.jsonl.gz")
                  if row["turn"] <= CAST_TURN]
        monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        spaced = me_powers.redetect_due

        def prepare(policy, board):
            held = getattr(policy, angband_finale_battle.MEMORY, None)
            if held is not None and board.turn >= GIVE_UP:
                held.last_seen = None

        def drive(on_stop):
            with mock.patch.object(me_powers, "redetect_due", side_effect=lambda board, *rest: (
                    board.turn != CAST_TURN and spaced(board, *rest))), \
                    mock.patch.object(quest_target_search, "cast_stop_due", side_effect=(
                        lambda _policy, board: on_stop and board.turn == CAST_TURN)):
                return finale_416.drive(boards, monrace, prepare=prepare)[-1][3]
        self.assertNotEqual(drive(False), CAST)
        self.assertEqual(drive(True), CAST)


if __name__ == "__main__":
    unittest.main()
