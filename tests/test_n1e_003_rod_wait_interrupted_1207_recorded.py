"""The wait for the Rod of Detection on 50F+ is given up when the game keeps cutting its rest short
(n1-e life-003, Angband 85F, 2026-12-06 15:30:52, stall:deep-detection-rod:wait-recharge).

n1-e life-003 (zombie Magic-Eater CL47, HP 939/939, speed +35 then +25 once the haste ran out,
telepathy) arrived on Angband 85F at (39,83) at turn 4253401, cast Detect Evil, Detect Traps, Map
Area and Speed from its absorbed staffs, and with its absorbed Rod of Detection charging (no
all-monster detection on the floor, me_powers.all_monster_detection_due) rested ``R10``
(``deep-detection-rod:wait-recharge``) on every decision from then on.  Each rest ended after one
player turn: the boards' turns advance 1-4 game turns a decision (4253634-4253844), of the 29
an uninterrupted ``R10`` lasts at +25.  19 awake チロン・ローカスト (a breeder, level 68, speed +20),
勇者『イケタ』 and a 巨大タコ were sensed by telepathy only, 9-15 cells off, all of races never killed
(the board's level null): every move of one disturbs (monster-floor/monster-move.cpp:458-464,
``disturb_unknown``).  The server's watchdog stopped the bot (50 identical decisions in 300 s,
scripts/linux_soak.py stalled_reason) long before the wait's own deadline.

Fixture n1e-003-rod-wait-interrupted-1207.jsonl.gz: the 83 player_turn boards of the incident
capture's state.jsonl.gz (turns 4253634-4253844), every one decided ``R10`` live
(tests/extract_n1e_003_rod_wait_interrupted_1207_fixture.py).  Replayed open-loop through
``HengbotPolicy.choose_key``.

DECLARED RECONSTRUCTED: the absorbed-device lists (the capture carries none): a staff list with
the four powers cast on the arrival and the escapes, a wand list, and a rod list whose Detection
row is "1 of 1 charging" (the capture shows no rod use on the floor).  The fresh policy casts the
arrival's detections again on the first boards (the live ones were cast before the capture).
DECLARED CONSTRUCTED: the same boards with each turn moved so that every rest lasts the full
``R10`` (``_uninterrupted``).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import deep_detection_rod
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT, _policy

FIXTURE = "n1e-003-rod-wait-interrupted-1207.jsonl.gz"
CELL = (39, 83)
FIRST, LAST = 4253634, 4253844
DETECTION = "全感知"
STAFF = (("邪悪存在感知", 30, 30), ("トラップ感知", 40, 40), ("周辺感知", 20, 20),
         ("スピード", 40, 40), ("*破壊*", 20, 20), ("テレポート", 20, 20))
WAND = (("テレポート・アウェイ", 30, 30), ("岩石溶解", 30, 30), ("ロケット", 4, 4))
ROD = ((DETECTION, 1, 1), ("帰還", 0, 1))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
BOARDS = finale_416.boards(FIXTURE)


def _rows(kind, table):
    if kind == "rod":
        return tuple({"name": name, "charging": charging, "max": count, "fail": 6, "success": 94}
                     for name, charging, count in table)
    return tuple({"name": name, "current": current, "max": count, "fail": 6, "success": 94}
                 for name, current, count in table)


def _uninterrupted(raws):
    """DECLARED CONSTRUCTED: each board's turn the previous one's plus a whole ``R10``."""
    rest = deep_detection_rod._rest_game_turns(parse_snapshot(copy.deepcopy(raws[-1]), MONRACE))
    return [dict(raw, turn=raws[0]["turn"] + index * rest) for index, raw in enumerate(raws)]


def drive(raws):
    """(turn, (y, x), key, reason, stderr) of each board."""
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), MONRACE)
        first = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raws[0]), MONRACE))
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (first.turn, _rows(kind, table))
                                   for kind, table in (("staff", STAFF), ("wand", WAND), ("rod", ROD))}
        decided, owner = [], None
        for raw in raws:
            raw = copy.deepcopy(raw)
            if owner:
                raw["_completed_operation_owner"] = owner
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                key = policy.choose_key(board)
            decided.append((board.turn, (board.player.position.y, board.player.position.x), key,
                            policy.last_reason, err.getvalue()))
            owner = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        return decided
    finally:
        directory.cleanup()


def _waits(rows):
    return [row for row in rows if row[3] == deep_detection_rod.WAIT_REASON]


class RodWaitInterruptedRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recorded = drive(BOARDS)
        cls.uninterrupted = drive(_uninterrupted(BOARDS))

    def test_the_recorded_rests_were_cut_short(self):
        self.assertEqual((BOARDS[0]["turn"], BOARDS[-1]["turn"], len(BOARDS)), (FIRST, LAST, 83))
        self.assertTrue(all((raw["player"]["y"], raw["player"]["x"]) == CELL for raw in BOARDS))
        rest = deep_detection_rod._rest_game_turns(parse_snapshot(copy.deepcopy(BOARDS[-1]), MONRACE))
        gains = [after["turn"] - before["turn"] for before, after in zip(BOARDS, BOARDS[1:])]
        self.assertEqual((rest, max(gains)), (29, 4))
        # The disturbers: awake, sensed only, of races never killed (level unknown).
        unknown = [monster for monster in BOARDS[-1]["detected_monsters"]
                   if not monster["asleep"] and monster["level"] is None]
        self.assertEqual(len(unknown), 21)
        self.assertEqual(BOARDS[-1]["visible_monsters"], [])

    def test_the_wait_is_given_up_after_the_interrupted_rests(self):
        waits = _waits(self.recorded)
        self.assertEqual(len(waits), deep_detection_rod.INTERRUPTED_REST_LIMIT, self.recorded[:12])
        last = self.recorded.index(waits[-1])
        given_up = self.recorded[last + 1]
        self.assertIn(f"<{deep_detection_rod.GIVE_UP_EVENT}>", given_up[4])
        self.assertIn("rests in a row ended by the game", given_up[4])
        self.assertIsNotNone(given_up[2])

    def test_the_wait_is_not_chosen_again_on_the_floor(self):
        last = self.recorded.index(_waits(self.recorded)[-1])
        later = self.recorded[last + 1:]
        self.assertGreater(len(later), 70)
        self.assertEqual([row for row in later if row[3] == deep_detection_rod.WAIT_REASON], [])
        self.assertEqual([row for row in later if row[2] is None], [])

    def test_rests_that_run_their_course_keep_the_wait(self):
        waits = _waits(self.uninterrupted)
        self.assertGreater(len(waits), deep_detection_rod.INTERRUPTED_REST_LIMIT, self.uninterrupted[:12])
        self.assertFalse(any("rests in a row ended by the game" in row[4] for row in self.uninterrupted))


if __name__ == "__main__":
    unittest.main()
