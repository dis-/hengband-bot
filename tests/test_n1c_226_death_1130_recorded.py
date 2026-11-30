"""n1-c life-226's death on Angband 84F to グレート・ヘル・ワイアーム (coordinator 2026-11-30).

n1-c life-226 (Zombie Magic-Eater CL38, HP 843, speed -1 permanent +10 hasted = 119, fire
resistance worn) was climbing to the lowered cap 80 (overextend_ceiling) with no known way to the
up stairs.  The deep all-detect (4952380, shown on 4952394) showed 13 monsters T1 alone from
contact; none had a known way into *Destruction*'s sure radius 13, so the sensed approach owned the
boards without a step and the explore walked (the 11-22 approach-pending, kept).  The detection
lasted one board; the explore went west into the unknown corridor toward グレート・ヘル・ワイアーム
(race 1193: L66, speed +15, 115d50 FORCE_MAXHP, 1_IN_3 BLIND/CONF/SCARE/BR_FIRE, NO_SLEEP -- immune
to being put to sleep, generated asleep all the same).  On 4952501 it was awake 19 cells off and
the step '7' to (22,73) put the player 18 off, inside the spell range (angband-system.cpp:45-48,
mspell-attack.cpp:320): two breaths of min(5750/3, 1600) x 34% = 544, 1088 >= 843.

t1_spell_range: the monster's two actions (policy ``_monster_actions``(125, 119)) each read as a
cast at its p95 (544) give 1088 >= HP 843, so every known cell within 18 of it but the use cells
of *Destruction* joins the shared avoid set; the T1s the detection showed are remembered for the
floor (monster_memory ``DEEP_T1``) and read the same while not shown.

Recorded (tests/extract_n1c_226_death_1130_fixture.py): the 84F boards from the arrival (4951798)
to the death board (4952501), the live decisions and the absorbed-power lists of the town-arrival
checkpoint (4909601).

DECLARED CONSTRUCTED:
* the floor is replayed from a fresh production policy primed with its first board (partial
  state) with the lowered cap 80 of the live record (alternate-dungeon.json), each decision
  completed with the live key; the absorbed Rod of Detection (全感知) shown charging but on the
  board live zapped it (4952380);
* the replay's explore goals are not the live ones (the live explore memory before the floor is
  not reconstructible): the replay walked east where live walked west.  The death board is asked
  with the live walk's committed step toward the wyrm ((22,73), key '7') as the explore's path.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import deep_t1_verdict, deep_teleport, monster_memory, t1_spell_range
from hengbot.model import Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import DIRECTION_KEYS
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-226-death-1130"
WYRM_RACE, WYRM_INDEX, WYRM_CELL = 1193, 63, Position(22, 55)
DETECT_ZAP, DETECTED, DEATH_BOARD = 4952380, 4952394, 4952501
LIVE_DEATH_STEP = Position(22, 73)   # live '7' from (23,74)
LOWERED_CAP = 80
ROD_OF_DETECTION = "全感知"


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1c226Death1130RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-84f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def _rod(self, policy, turn):
        charging = turn != DETECT_ZAP
        policy._me_device_lists["rod"] = (turn, tuple(
            {**row, "charging": row["max"] if charging else 0} if row["name"] == ROD_OF_DETECTION else row
            for row in policy._me_device_lists["rod"][1]))

    def replay(self, asked):
        """The floor to the board before ``asked``: (policy, the asked board, {turn: (reason, key,
        the step's cell, the zone)})."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._overextend_ceiling = LOWERED_CAP
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous = {}, None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            self._rod(policy, raw["turn"])
            if raw["turn"] == asked:
                return policy, board, decided
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            decided[raw["turn"]] = (policy.last_reason, key, _step_cell(board, key),
                                    set(getattr(policy, t1_spell_range.CELLS, set())))
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def test_the_step_into_the_awake_wyrms_range_is_not_taken(self):
        policy, board, _decided = self.replay(DEATH_BOARD)
        wyrm = next(monster for monster in board.detected_monsters if monster.race_id == WYRM_RACE)
        self.assertFalse(wyrm.asleep)
        self.assertEqual(game_distance(wyrm.position, board.player.position), 19)
        self.assertEqual(game_distance(wyrm.position, LIVE_DEATH_STEP), t1_spell_range.SPELL_RANGE)
        self.assertEqual(self.live[DEATH_BOARD], ("explore", "7"))
        # The live walk's committed step toward the wyrm.
        policy._explore_path = [LIVE_DEATH_STEP]
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        # Without the zone the committed step '7' is taken (the live death).
        self.assertNotEqual(key, "7")
        self.assertEqual(t1_spell_range.cast_p95(policy, board, wyrm), 544)
        self.assertEqual(t1_spell_range.cast_sum(policy, board, wyrm), 1088)
        self.assertTrue(t1_spell_range.in_zone(policy, board, LIVE_DEATH_STEP))
        cell = _step_cell(board, key)
        self.assertIsNotNone(cell)
        self.assertGreater(game_distance(wyrm.position, cell), t1_spell_range.SPELL_RANGE)
        # The one verdict (deep_t1_verdict, coordinator 2026-12-01): T1s that can act are known and
        # no walk reaches a *Destruction* cell, so the floor is left by the deep ladder's walk.
        self.assertEqual(policy.last_reason, deep_teleport.STUCK_WALK_REASON)
        self.assertEqual(deep_t1_verdict.report(policy, board)["kind"], deep_t1_verdict.LEAVE)

    def test_the_detected_t1s_are_remembered_and_the_explore_keeps_off_them(self):
        policy, board, decided = self.replay(DEATH_BOARD)
        # Live dosed haste here and explored; the verdict leaves (deep_t1_verdict LEAVE).
        self.assertEqual(decided[DETECTED][0], deep_teleport.STUCK_WALK_REASON)
        remembered = monster_memory.entries(policy, board, monster_memory.DEEP_T1)
        self.assertIn((WYRM_INDEX, WYRM_RACE), remembered)
        self.assertEqual(remembered[(WYRM_INDEX, WYRM_RACE)][0].position, WYRM_CELL)
        walks = [(turn, cell, zone) for turn, (reason, _key, cell, zone) in decided.items()
                 if turn > DETECTED and reason in ("explore", deep_teleport.STUCK_WALK_REASON)]
        self.assertGreaterEqual(len(walks), 15)
        for turn, cell, zone in walks:
            # The remembered wyrm's range (its known cells; the corridor west was unknown) is avoided.
            self.assertTrue(any(game_distance(WYRM_CELL, cell_) <= t1_spell_range.SPELL_RANGE
                                for cell_ in zone), turn)
            self.assertNotIn(cell, zone, turn)
            self.assertGreater(game_distance(WYRM_CELL, cell), t1_spell_range.SPELL_RANGE, turn)


def _step_cell(board, key):
    """The cell a walk key steps to, else None."""
    offsets = {key_: offset for offset, key_ in DIRECTION_KEYS.items()}
    if key not in offsets:
        return None
    dy, dx = offsets[key]
    here = board.player.position
    return Position(here.y + dy, here.x + dx)


if __name__ == "__main__":
    unittest.main()
