"""A sleeper out of view does not make the whole floor one decided group (threat_tier_memory
``engagement_reading``), and the deep T1 verdict's row names the T1s it was read from
(deep_t1_verdict ``report``'s ``t1s``).

n1-c life-232 (zombie Magic-Eater Lv49, HP 909-934, Angband 90F, 2026-12-08 07:24:36): the deep
all-detect showed a yeek nest, 23 awake yeeks; on the next board (5428776) the decision row's
engagement read T3 and every one of them was decided T1 and "leave" (the deep verdict read a
T1 known asleep).  虚弱なイーク (index 166, race 1395: L1, 1d6 HP, one 1d4 blow) was shown alone at
5428837 and still decided T1, its group's mates out of view (threat_tier_memory ``held_tier``).
The writer was deep_t1_verdict ``walk_on``: it reads every hostile sighted or detected (policy
``_perceived_hostiles``), the sleepers out of view among them, as the engagement.
Recorded: tests/fixtures/tier-hold-sleeper-1208 (tests/extract_tier_hold_sleeper_1208_fixture.py),
the decision rows (no board was kept).

DECLARED CONSTRUCTED: the boards are n1-c life-228's recorded 90F visit (Angband 90F, the same
class, race and depth; tests/fixtures/n1c-228-deep-pending-1203) replayed with the live keys to
its 39028925 board, which gets the yeek nest of the n1-c life-232 rows (their indices and races,
awake, at constructed cells 20-24 cells off) and a sleeping Amberite out of view (陰謀家『ケイン』,
race 799, 40 cells off: the rows do not name the sleeping T1; an Amberite reads T1 whatever its
distance, amberite_curse ``t1_amberites``); the next board shows 虚弱なイーク alone.  The revert
patches ``engagement_reading`` to the reading before 2026-12-08 (every strategic hostile in view,
whatever else the set holds).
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
from unittest import mock

from hengbot import deep_t1_verdict, t1_spell_range, threat_tier_memory, threat_tiers
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
ROWS = FIXTURES / "tier-hold-sleeper-1208" / "n1c232-yeek-nest-rows.json.xz"
BOARDS = FIXTURES / "n1c-228-deep-pending-1203"
FIRST, ONSET = 39028364, 39028925
FRAIL_YEEK = (166, 1395)
SLEEPING_AMBERITE = (801, 799)


def _xz(path):
    return lzma.decompress(path.read_bytes()).decode("utf-8")


def _before_1208(policy, snapshot, hostiles) -> bool:
    """``engagement_reading`` before 2026-12-08: every strategic hostile in view is in the set."""
    indices = {monster.index for monster in hostiles}
    return bool(indices) and all(monster.index in indices
                                 for monster in policy._strategic_hostiles(snapshot))


class TierHoldSleeper1208Test(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.rows = json.loads(_xz(ROWS))
        cls.boards = [json.loads(line) for line in _xz(BOARDS / "boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz(BOARDS / "live-decisions.json.xz"))}
        cls.lists = json.loads(_xz(BOARDS / "me-device-lists.json.xz"))

    def test_the_record(self):
        """The rows: the engagement read T3 while every yeek was decided T1 and left."""
        after_detection = next(row for row in self.rows if row["turn"] == 5428776)
        self.assertEqual(after_detection["tier"], "T3")
        self.assertEqual(len(after_detection["monsters"]), 23)
        self.assertTrue(all(tier == "T1" and leave for _index, tier, leave in after_detection["decided"]))
        alone = next(row for row in self.rows if row["turn"] == 5428837)
        self.assertEqual([monster[:2] for monster in alone["monsters"]], [list(FRAIL_YEEK)])
        self.assertEqual(alone["decided"], [[FRAIL_YEEK[0], "T1", True]])

    def _monster(self, template, key, y, x, asleep):
        index, race = key
        monster = dict(template)
        monster.update(index=index, race_id=race, name=self.monrace[race].names[0],
                       level=self.monrace[race].level, y=y, x=x, asleep=asleep)
        return monster

    def replay(self):
        """(policy, the nest board, the board showing 虚弱なイーク alone)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        visit = [board for board in self.boards if FIRST <= board["turn"] <= ONSET]
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(visit[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
        previous = None
        for count, raw in enumerate(visit[:-1]):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(board)
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        onset = copy.deepcopy(visit[-1])
        template = onset["detected_monsters"][0]
        after_detection = next(row for row in self.rows if row["turn"] == 5428776)
        nest = [self._monster(template, (index, race), 20 + count // 6, 60 + count % 6, False)
                for count, (index, race, _name) in enumerate(after_detection["monsters"])]
        onset["detected_monsters"] += [*nest, self._monster(template, SLEEPING_AMBERITE, 35, 85, True)]
        onset["_completed_operation_sequence"] = len(visit)
        onset["_completed_operation_owner"] = previous
        alone = copy.deepcopy(visit[-1])
        alone["turn"] += 4
        alone["detected_monsters"] = [monster for monster in nest if monster["index"] == FRAIL_YEEK[0]]
        return policy, onset, alone

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            policy.choose_key(board)
        return board

    def run_pair(self):
        """(the yeek's decided side after the nest board, leave_due of it alone, its alone_t1,
        the nest board's known T1 race ids)."""
        policy, onset, alone = self.replay()
        board = self.decide(policy, onset)
        known = {monster.race_id for monster in t1_spell_range.known_t1s(policy, board)}
        board = self.decide(policy, alone)
        yeek = next(monster for monster in board.detected_monsters if monster.index == FRAIL_YEEK[0])
        return (threat_tier_memory.leave_side(policy, board, yeek),
                threat_tiers.leave_due(policy, board, [yeek]),
                threat_tiers.alone_t1(policy, board, yeek, contact=True), known)

    def test_a_sleeper_out_of_view_does_not_hold_the_weak_yeek_t1(self):
        side, leave, alone_t1, known = self.run_pair()
        self.assertFalse(alone_t1)
        self.assertNotEqual(side, True)
        self.assertNotEqual(leave, True)
        # The sleeping Amberite is still the verdict's known T1 (unchanged).
        self.assertIn(SLEEPING_AMBERITE[1], known)
        with mock.patch.object(threat_tier_memory, "engagement_reading", _before_1208), \
                mock.patch.object(threat_tiers, "engagement_reading", _before_1208):
            side, leave, alone_t1, known = self.run_pair()
        self.assertFalse(alone_t1)
        self.assertIs(side, True)
        self.assertIs(leave, True)
        self.assertIn(SLEEPING_AMBERITE[1], known)

    def test_a_leave_row_names_its_t1s(self):
        """n1-c life-226 84F, the death board (tests/test_deep_t1_verdict_1201_recorded, LEAVE):
        the row's ``deep_t1`` lists the T1s, at most REPORT_T1S, the threatening first; the wyrm
        that killed the character (グレート・ヘル・ワイアーム, race 1193) among them."""
        from tests import test_n1c_226_death_1130_recorded as death_226

        death_226.N1c226Death1130RecordedTest.setUpClass()
        helper = death_226.N1c226Death1130RecordedTest("test_the_step_into_the_awake_wyrms_range_is_not_taken")
        self.addCleanup(helper.doCleanups)
        policy, board, _decided = helper.replay(death_226.DEATH_BOARD)
        policy._explore_path = [death_226.LIVE_DEATH_STEP]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            policy.choose_key(board)
        report = deep_t1_verdict.report(policy, board)
        self.assertEqual(report["kind"], deep_t1_verdict.LEAVE)
        t1s = report["t1s"]
        self.assertTrue(0 < len(t1s) <= deep_t1_verdict.REPORT_T1S)
        self.assertTrue({"race", "name", "distance", "awake", "shown", "casts"} <= set(t1s[0]))
        self.assertIn(1193, {row["race"] for row in t1s})
        self.assertEqual(threat_tiers.facts(policy, board)["deep_t1"], report)


if __name__ == "__main__":
    unittest.main()
