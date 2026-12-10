"""The one wait table (reasons.WAIT_ROWS) and the haste dose in place of every pure wait.

Owner 2026-12-10 (verbatim option chosen): 「待つだけの手は全部置き換える — 送るキーが「その場で待つ」
だけの手なら、どの理由でも加速が切れている時は加速の掛け直しを先にします。テレポートや薬などの実際の
逃げ・回復・治療の手は今までどおり残します。待ちの理由を1つの表にまとめ、そこで切り替えます。」
Before it only ``emergency:wait`` (2026-12-09, n1-d life-006) took the dose; ``flee:wait``,
``status-threat:wait``, ``return:wait`` and ``combat:disengage-wait`` kept their boards because their
names fall in the escape families.

DECLARED: the decision path pins run the public upkeep (``haste_sustain.after_ladder``, the call
policy.choose_key makes after the ladder) on a REAL captured board: n1-d life-006's Angband 90F board
3482967 (tests/fixtures/n1d-006-90f-teleport-death-1209: the awake 『タラスク』 sensed, the haste
ended, absorbed Speed 43 charges), reached by replaying the visit's boards as its recorded test does.
The reason and the key are CONSTRUCTED on that board: no capture in tests/fixtures holds a board
decided as flee:wait, status-threat:wait, return:wait or combat:disengage-wait (grep of every
live-decisions.json.xz, 2026-12-10: only emergency:wait, n1b-429 and n1d-006).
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

from hengbot import haste_sustain, reasons, speed_dose
import wait_registry_lint
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import REST_MACRO, WAIT_KEY
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1d-006-90f-teleport-death-1209"
WAIT1 = 3482967
DOSE_KEY = "mAw"
PINNED_WAITS = ("flee:wait", "status-threat:wait", "return:wait", "combat:disengage-wait")
# Real escape, heal and cure keys a ladder sends (the board's Teleportation read is 'rf', n1-d
# life-006 3482985), each tried under every pinned wait's name: the key decides, not the name.
NOT_IDLE_KEYS = ("rf", "qa", REST_MACRO, WAIT_KEY + "y")
OLD_IDLE_WAITS = frozenset({"emergency:wait"})


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class WaitTableTest(unittest.TestCase):
    def test_idle_key_is_the_wait_key(self):
        self.assertEqual(reasons.IDLE_KEY, WAIT_KEY)

    def test_idle_waits_are_the_table_rows_that_the_dose_replaces(self):
        self.assertEqual(haste_sustain.IDLE_WAITS,
                         frozenset(row.pattern for row in reasons.WAIT_ROWS if row.haste_dose_replaces))
        for reason in PINNED_WAITS + ("emergency:wait", "threat:wait", "return:wait-recall"):
            row = reasons.wait_row(reason)
            self.assertIsNotNone(row, reason)
            self.assertTrue(row.idle and row.haste_dose_replaces, reason)

    def test_every_pure_wait_row_is_replaced_and_no_other(self):
        for row in reasons.WAIT_ROWS:
            self.assertEqual(row.haste_dose_replaces, row.idle, row.pattern)
            self.assertEqual(row.idle, row.family not in reasons.NOT_IDLE_FAMILIES, row.pattern)

    def test_stationary_wait_rows_are_in_the_wait_table(self):
        # Cross-check of reasons.STATIONARY_ROWS: every hold/exempt row named as a wait or a hold
        # is a wait row, or is sent off a dungeon floor.
        missing = [row.reason for row in reasons.STATIONARY_ROWS
                   if row.match in (reasons.HOLD, reasons.EXEMPT)
                   and any(word in row.reason for word in ("wait", "hold", "stay"))
                   and reasons.wait_row(row.reason) is None and not reasons.surface_wait(row.reason)]
        self.assertEqual(missing, [])

    def test_the_composed_key_decides(self):
        for reason in PINNED_WAITS:
            self.assertTrue(haste_sustain.takes_place_of(reason, WAIT_KEY), reason)
            for key in NOT_IDLE_KEYS:
                self.assertFalse(haste_sustain.takes_place_of(reason, key), (reason, key))
            # No key known: the name's other rows answer (an escape family keeps its board).
            self.assertFalse(haste_sustain.takes_place_of(reason), reason)
        # The awaits and the designed stops send the idle key but are no waits.
        for reason in ("emergency:await-consumable-confirmation", "return:await-recall-confirmation",
                       "quest:blocked:exit", "livelock:exhausted", "combat:fruitless"):
            self.assertFalse(haste_sustain.takes_place_of(reason, WAIT_KEY), reason)
        # Escapes keep their boards (owner 2026-11-27, unchanged).
        for reason in ("emergency:teleport", "flee:scroll", "status-threat:scroll", "emergency:recall"):
            self.assertFalse(haste_sustain.takes_place_of(reason, "rf"), reason)

    def test_revert_old_idle_waits_keeps_the_pinned_waits(self):
        with mock.patch.object(haste_sustain, "IDLE_WAITS", OLD_IDLE_WAITS):
            for reason in PINNED_WAITS:
                self.assertFalse(haste_sustain.takes_place_of(reason, WAIT_KEY), reason)


class WaitRegistryLintTest(unittest.TestCase):
    def test_a_wait_without_a_row_fails_and_surface_and_unresolved_are_counted(self):
        sites = [("ladder_combat", 10, "key", "wait", frozenset({"flee:wait"})),
                 ("policy_new", 20, "key", "wait", frozenset({"new-rung:wait"})),
                 ("policy_town", 30, "key", "wait", frozenset({"town:unsafe-recall-fallback"})),
                 ("policy", 40, "key", "wait", frozenset()),
                 ("policy", 50, "key", "rest", frozenset({"new-rung:rest"}))]
        findings, surface, unresolved, _used = wait_registry_lint.site_census(sites)
        self.assertEqual(len(findings), 1)
        self.assertIn("'new-rung:wait'", findings[0])
        self.assertEqual((sum(surface.values()), sum(unresolved.values())), (1, 1))

    def test_the_table_checks(self):
        good = reasons.Wait("x:wait", reasons.HOLD_WAIT, True, True, ("policy",), "a rule")
        self.assertEqual(wait_registry_lint.table_findings([good]), [])
        bad = [good._replace(haste_dose_replaces=False), good._replace(pattern="town:x", rule=" "),
               good._replace(pattern="y:wait", producers=("no_such_module",)),
               good._replace(pattern="z:wait", family="nap")]
        self.assertEqual(len(wait_registry_lint.table_findings(bad)), 5)

    def test_repository(self):
        import stationary_reason_lint
        findings, _surface, _unresolved, _used = wait_registry_lint.site_census(stationary_reason_lint.sites())
        self.assertEqual(findings + wait_registry_lint.table_findings(), [])


class WaitDoseOnTheRecordedBoardTest(unittest.TestCase):
    """The public upkeep on n1-d life-006's real 90F board (module docstring)."""

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.directory = TemporaryDirectory()
        cls.policy = _policy(Path(cls.directory.name), cls.monrace)
        start = parse_snapshot(copy.deepcopy(cls.boards[0]), cls.monrace)
        cls.policy.prime(start)
        cls.policy._skill_exp_cache = (0, 0, start.player.level, cls.policy._town_visit_epoch)
        cls.policy._me_device_lists = {kind: (start.turn, tuple(found))
                                       for kind, (_turn, found) in cls.lists.items()}
        previous = None
        for count, raw in enumerate(cls.boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            if raw["turn"] == WAIT1:
                cls.raw = raw
                break
            board = cls.policy.with_known_skill_exp(parse_snapshot(raw, cls.monrace))
            with contextlib.redirect_stdout(io.StringIO()):
                cls.policy.choose_key(board)
            live_reason, live_key = cls.live[board.turn]
            cls.policy.confirm_key_posted(live_key)
            previous = live_reason

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def board(self, **change):
        raw = copy.deepcopy(self.raw)
        if change.get("asleep"):
            for monster in (*raw.get("detected_monsters", []), *raw.get("visible_monsters", [])):
                monster["asleep"] = True
        if "level" in change:
            raw["floor"]["level"] = change["level"]
        return self.policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))

    def upkeep(self, reason, key, board=None):
        setattr(self.policy, haste_sustain.MEMORY, None)
        setattr(self.policy, speed_dose.MEMORY, None)
        self.policy.last_reason = reason
        return haste_sustain.after_ladder(self.policy, board or self.board(), key)

    def test_the_board_is_the_recorded_wait(self):
        self.assertEqual(self.live[WAIT1], ("emergency:wait", WAIT_KEY))
        self.assertEqual(self.raw["floor"]["level"], 90)
        self.assertEqual(self.upkeep("emergency:wait", WAIT_KEY), DOSE_KEY)

    def test_each_pinned_wait_with_the_idle_key_takes_the_dose(self):
        for reason in PINNED_WAITS:
            self.assertEqual(self.upkeep(reason, WAIT_KEY), DOSE_KEY, reason)
            self.assertTrue(self.policy.last_reason.startswith(haste_sustain.REASON), reason)

    def test_a_real_escape_heal_or_cure_key_keeps_its_board(self):
        for reason in PINNED_WAITS:
            for key in NOT_IDLE_KEYS:
                self.assertEqual(self.upkeep(reason, key), key, (reason, key))
        for reason, key in (("emergency:teleport", "rf"), ("flee:scroll", "rf")):
            self.assertEqual(self.upkeep(reason, key), key, reason)

    def test_the_dosing_conditions_still_gate_the_wait(self):
        for reason in PINNED_WAITS:
            # No awake hostile seen or sensed.
            self.assertEqual(self.upkeep(reason, WAIT_KEY, self.board(asleep=True)), WAIT_KEY, reason)
            # Off the 70-90F row (69F: the dose is not what admits the character).
            self.assertEqual(self.upkeep(reason, WAIT_KEY, self.board(level=69)), WAIT_KEY, reason)

    def test_revert_the_owner_answer_keeps_the_waits(self):
        with mock.patch.object(haste_sustain, "IDLE_WAITS", OLD_IDLE_WAITS):
            for reason in PINNED_WAITS:
                self.assertEqual(self.upkeep(reason, WAIT_KEY), WAIT_KEY, reason)

    def test_revert_the_key_check_would_replace_an_escape(self):
        # Reading the name alone (the switch without the composed key) would replace the escape.
        with mock.patch.object(reasons, "replaces_idle_key",
                               lambda reason, key, patterns: reasons.wait_row(reason) is not None
                               and reasons.wait_row(reason).pattern in patterns):
            self.assertEqual(self.upkeep("flee:wait", "rf"), DOSE_KEY)


if __name__ == "__main__":
    unittest.main()
