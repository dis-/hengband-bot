"""The 70-90F speed row met by sustained haste is a haste the floor actually keeps up (n1-c life-230, 1204).

Recorded (Angband 89F, the zombie Magic-Eater Lv39, max HP 613, permanent speed +0;
tests/extract_n1c_230_landing_death_1204_fixture.py): the town's Recall landed it on 89F at turn
4017451 and it died 310 game turns later, to グレーター・バルログ's nether after a 灰色の掠奪者 pulled
it back (the Autodump: 加速 (+0-10), HP -23/613).  The depth row ``speed+10`` was met by 35
absorbed Speed charges (95%, haste_sustain ``sustained``; the decision record's
``depth_safety.missing`` was empty on every board), yet none of the floor's 32 decisions was
hasted: the upkeep (haste_sustain ``after_ladder``) takes the place of an ordinary action only,
and the floor's ordinary action, the deep_t1_verdict leave walk ``stuck:deep-walk`` (13 of the 32
decisions), was in none of its prefixes.  The other 19 were escapes, *Destruction* and the cure of
its flash (they keep their boards, owner 2026-11-27 「逃げ・回復・治療の手はそのまま」).

Coordinator 2026-12-04: what the upkeep takes the place of is read from the reason registry
(hengbot.reasons: an attack, a ``WALK`` row) besides the old prefixes; the leave walk and its
Stone to Mud are ``WALK`` rows.

- 4017524 (スピリット・トロル awake at 17, sensed): the absorbed Speed 'mAw', not the walk '7'.
  Reverted (the prefixes alone): the walk.
- Every board of the visit: an escape, a *Destruction*, a cure keeps the recorded key; every leave
  walk with an awake hostile known is the dose (the replay posts the recorded key, so the game
  never shows the haste and each such board asks again).

Machine checks of the class (the row's claim and the upkeep's act are one answer):

- ``DoseClaimIsTheActPropertyTest`` (2,000 seeded draws of the Speed charges, its success rate and
  the carried Potions of Speed on the recorded board): ``haste_sustain.uses`` counts a dose exactly
  when ``speed_dose.key`` has one, so ``sustained`` (the row) never holds on doses the upkeep cannot
  take.
- ``UpkeepVocabularyTest``: every ``WALK`` row and every attack of the registry that is not an
  escape, a walking retreat or a quest plan's step takes the dose; no escape row does; and every
  reason recorded on the 50F+ floors of tests/fixtures is either taken by the dose or named by one
  of the classes below, so a new walk that keeps its board must be named here.

DECLARED CONSTRUCTED: the replay is a fresh production policy primed with the landing board, with
the absorbed-power lists of the capture's town-arrival policy (4014198); each decision is completed
with the live key.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import glob
import io
import json
import lzma
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import escape_count, haste_sustain, reasons, speed_dose
from hengbot.model import SV_POTION_SPEED, TVAL_POTION, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
DIRECTORY = FIXTURES / "n1c-230-landing-death-1204"
DOSE_REASON = haste_sustain.REASON + ":absorbed-power"
SPEED_CAST = "mAw"
FIRST_AWAKE_WALK = 4017524
LEAVE_WALK = "stuck:deep-walk"


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def _old_takes_place_of(reason, key=None):
    """The upkeep before 2026-12-04: the prefixes alone (the revert)."""
    return (reason or "").startswith(haste_sustain.ORDINARY_PREFIXES)


class _Floor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def policy(self, first=None):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(first or self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        return policy

    def replay(self, last=None):
        """[(turn, recorded reason, recorded key, reason, key, an awake hostile known)]."""
        policy = self.policy()
        out, previous = [], None
        for count, raw in enumerate(self.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            live_reason, live_key = self.live[board.turn]
            out.append((board.turn, live_reason, live_key, policy.last_reason, key,
                        haste_sustain._awake_hostile(board)))
            if last is not None and board.turn >= last:
                break
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return out


class LeaveWalkTakesTheDoseTest(_Floor):
    def test_the_first_leave_walk_beside_an_awake_hostile_is_the_dose(self):
        turn, live_reason, live_key, reason, key, awake = self.replay(FIRST_AWAKE_WALK)[-1]
        self.assertEqual((turn, live_reason, live_key), (FIRST_AWAKE_WALK, LEAVE_WALK, "7"))
        self.assertTrue(awake)
        self.assertEqual((reason, key), (DOSE_REASON, SPEED_CAST))

    def test_revert_walks_on_unhasted(self):
        with mock.patch.object(haste_sustain, "takes_place_of", _old_takes_place_of):
            _turn, _live_reason, _live_key, reason, key, _awake = self.replay(FIRST_AWAKE_WALK)[-1]
        self.assertEqual((reason, key), (LEAVE_WALK, "7"))

    def test_escapes_keep_their_boards_and_every_awake_walk_is_the_dose(self):
        # The floor's escapes held at the recorded count (0: none joined it then), so the floor's
        # later walks still ask the upkeep; with the count's 2026-12-04 answer the second
        # teleport (4017536) starts the return instead (test_n1c_230_escape_count_1204_recorded).
        with mock.patch.object(escape_count, "_emergency", lambda _reason: False):
            rows = self.replay()
        self.assertEqual(len(rows), 32)
        doses = []
        for turn, live_reason, live_key, reason, key, awake in rows:
            if live_reason == LEAVE_WALK and awake:
                doses.append(turn)
                self.assertEqual((reason, key), (DOSE_REASON, SPEED_CAST), turn)
            else:
                # The landing's escapes, the *Destruction* casts, their cures, the Recall and the
                # leave walks with every known hostile asleep: as recorded.
                self.assertEqual((reason, key), (live_reason, live_key), turn)
        self.assertEqual(doses, [4017524, 4017578, 4017588, 4017633, 4017644, 4017652, 4017663, 4017708])


class DoseClaimIsTheActPropertyTest(_Floor):
    """The row's dose count and the upkeep's dose come from one answer."""

    def board(self, potions):
        raw = copy.deepcopy(next(board for board in self.boards if board["turn"] == FIRST_AWAKE_WALK))
        if potions:
            potion = dict(copy.deepcopy(raw["inventory"][0]), sval=SV_POTION_SPEED, tval=TVAL_POTION,
                          count=potions, name="スピードの薬")
            raw["inventory"].append(potion)
        return raw

    def test_uses_counts_a_dose_exactly_when_the_dose_is_there(self):
        rng = random.Random(1204230)
        policy = self.policy()
        boards = {potions: parse_snapshot(self.board(potions), self.monrace) for potions in range(4)}
        mismatches = []
        for _ in range(2000):
            charges, success, potions = rng.randint(0, 40), rng.randint(40, 99), rng.randint(0, 3)
            staff = [dict(row, current=charges, success=success, fail=100 - success)
                     if row["name"] == "スピード" else row for row in self.lists["staff"][1]]
            policy._me_device_lists = dict(policy._me_device_lists, staff=(FIRST_AWAKE_WALK, tuple(staff)))
            setattr(policy, speed_dose.MEMORY, None)
            board = policy.with_known_skill_exp(boards[potions])
            uses = haste_sustain.uses(policy, board)
            dose = speed_dose.key(policy, board, haste_sustain.REASON)
            if (uses > 0) != (dose is not None) or (haste_sustain.sustained(policy, board) and dose is None):
                mismatches.append((charges, success, potions, uses, dose))
        self.assertEqual(mismatches, [])


# The classes of a recorded 50F+ reason that keeps its board (every other one takes the dose):
# the test names them so a new walk cannot keep its board unnoticed.
KEEPS = (
    ("escape or walking retreat", lambda r: reasons.survival(r) or reasons.is_survival(r)),
    ("relocation, *Destruction*, Recall", lambda r: getattr(reasons.lookup(r), "kind", None)
     in (reasons.EMERGENCY, reasons.RELOCATING, reasons.EXCLUDED)),
    ("planned return, town, store", lambda r: getattr(reasons.lookup(r), "kind", None) == reasons.NOT_ESCAPE
     and not r.startswith("destruction-loot:")),
    ("heal, cure, stat potion, food", lambda r: any(word in r for word in ("heal", "cure", "restore:", "survival:"))),
    ("the haste itself", lambda r: "speed" in r or r.startswith(haste_sustain.REASON)),
    ("a detection or a power's upkeep", lambda r: r.startswith(
        ("me-power:", "realm-spell:", "deep-detection-rod:", "periodic:", "magic-eater:"))),
    # A quest plan's or a hold's reason read by its name alone (no key) keeps its board.  Their idle
    # key itself takes the dose since owner 2026-12-10 「どの理由でも」 (reasons.WAIT_ROWS, read with the
    # composed key, tests/test_maint_1210_wait_registry.py), which replaced the coordinator's
    # 2026-12-04 choke-hold exception; detected:prepare-choke is a step, not a wait.
    ("a quest or hold plan", lambda r: r.startswith((haste_sustain.QUEST_PREFIX, "anaguma:"))
     or r in {"detected:hold-choke", "detected:prepare-choke"}),
    # Owner 2026-11-17 「価値の高い品は先に拾ってから撃つ」: the fetch before a planned *Destruction* is
    # walked to its end (owner 2026-11-18 Q3), not interrupted.
    ("the loot before a planned *Destruction*", lambda r: r.startswith("destruction-loot:")),
    ("bookkeeping", lambda r: r in {"identify:dungeon-equipment", "trigger-autodestroy", "loop-detected",
                                     "nav:break-oscillation"}),
)


class UpkeepVocabularyTest(unittest.TestCase):
    def test_every_registry_walk_and_attack_takes_the_dose(self):
        missed = [row.pattern for row in reasons.ROWS
                  if (row.kind == reasons.WALK or reasons.strikes(row.pattern.replace("*", "x")))
                  and not (reasons.survival(row.pattern) or reasons.is_survival(row.pattern)
                           or row.pattern.startswith(haste_sustain.QUEST_PREFIX))
                  and not haste_sustain.takes_place_of(row.pattern.replace("*", "x"))]
        self.assertEqual(missed, [])

    def test_no_escape_takes_the_dose(self):
        taken = [row.pattern for row in reasons.ROWS
                 if row.kind in (reasons.EMERGENCY, reasons.RELOCATING, reasons.EXCLUDED)
                 and haste_sustain.takes_place_of(row.pattern.replace("*", "x"))]
        self.assertEqual(taken, [])

    def test_leave_walk_and_stone_to_mud_take_the_dose(self):
        for reason in (LEAVE_WALK, "stuck:deep-stone-to-mud", "stuck:deep-stone-to-mud:absorbed-power"):
            self.assertTrue(haste_sustain.takes_place_of(reason), reason)
        # A stat potion is a cure, not a rest (the bare prefix read it as ``rest``).
        self.assertFalse(haste_sustain.takes_place_of("restore:quaff-wis"))

    def test_every_recorded_deep_reason_is_dosed_or_named(self):
        recorded = set()
        for path in glob.glob(str(FIXTURES / "*" / "live-decisions.json.xz")):
            for row in json.loads(lzma.decompress(Path(path).read_bytes())):
                if isinstance(row, list) and len(row) >= 2 and isinstance(row[1], str):
                    recorded.add(row[1])
        unnamed = sorted(reason for reason in recorded
                         if not haste_sustain.takes_place_of(reason)
                         and not any(test(reason) for _name, test in KEEPS))
        self.assertEqual(unnamed, [])


if __name__ == "__main__":
    unittest.main()
