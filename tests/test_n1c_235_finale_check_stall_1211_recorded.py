"""The finale preparation's check step asks for the calibration its search needs (n1-c life-235,
2026-12-11).

Recorded (tests/extract_n1c_235_finale_check_stall_1211_fixture.py,
``n1c-235-finale-check-stall-1211``): the town-arrival checkpoint of 23:04:59 (turn 5637481,
Zombie Magic-Eater Lv50, back from the expedition's 99F with Oberon killed) and its 168 journal
rows.  The character came home with the timed resistances of the Potions of Resistance on the
board (``resist_acid``, ``resist_elec``, ``resist_fire``, ``resist_pois``): the calibration had
been refused as ``unknown-timed-effect`` on 99F and the cadence's dump of row 1 was refused the
same way.  The visit bought its supplies on the Black Markets' circuit; on row 106 every supply
was owned (pack and Home) and the preparation phase entered ``home`` and ``check``.  The check
step ends on the read-only search over the owned gear (finale_prep ``check_done``, run where
policy_equipment's search runs), but without a calibration policy_equipment answers
``calibration-required`` and runs no search; the resistances had run out by row 58, yet nothing
asked for the dump again (the cadence's next one is 1800 s away).  The town held
``town:finale-hold:phase`` from row 120 until town:cycle-break and town:blocked:repetition (rows
166-167), the Restore Mana (0 of 46 carried) and the *Healing* (0 of 15) still at Home.

Fix: the check step asks the calibration's owner (finale_prep ``_check_calibration``,
policy_calibration ``_calibration_acquisition``): the dump is requested when no dump is on the way
and the board's timed effects are ones the sheet reads; a calibration no dump can give stops the
phase by name.  Replayed, rows 0-118 decide as recorded and row 119 posts the character dump in
place of the step off the entrance.

DECLARED CONSTRUCTED:
* the dump's answer: the replay has no game to write the sheet, so the calibration recorded at the
  arrival (the same session's, observed at turn 5633708 on the previous visit, Lv50; its stats and
  maximum HP match the board of row 119) is adopted when row 119's dump is posted;
* past row 119 the visit is simulated (tests/support/town_visit_sim, with the live CLI's rewrites):
  the board of row 119, the Home list the visit read at row 46 (no Home deposit or take after it
  in the recording), the stores' pages the recording showed;
* the searches' time caps are lowered (warrior_optimization ``CLOSURE_TIME_CAP_SECONDS``,
  ``FINALE_SEARCH_SECONDS``) so the test runs in minutes.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_finale, finale_prep, warrior_optimization
from hengbot.policy_calibration import CalibrationMixin
from hengbot.policy_constants import CHARACTER_DUMP_MACRO
from hengbot.town_arrival_checkpoint import SIDECAR_DIRECTORY
from replay_town_arrival import adopt_calibration, cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-235-finale-check-stall-1211"
ROWS = 168
CHECK_ROW = 106        # the phase entered home and check (logged at decision 89092)
DUMP_ROW = 119         # the recorded entrance step-off; the fixed replay's character dump
HOME_ANSWER_ROW = 46   # the visit's last Home list (``~9`` of row 45)
STOP = "town:blocked:repetition"
CAPS = (("CLOSURE_TIME_CAP_SECONDS", 6.0), ("FINALE_SEARCH_SECONDS", 2.0))


def replay(root: Path):
    """Decide the recorded boards until the first decision that differs (the recorded key posted
    while they agree); the dump of the check step answered with the recorded calibration.

    (policy, driver, journal, rows, posted): ``rows`` are (recorded reason, recorded key, reason,
    key, phase step) per decision; ``posted`` the differing decision's key (None: none differed).
    """
    driver = cli_driver(root)
    policy, journal, steps = load(FIXTURE, root, adopt_recorded_calibration=False, driver=driver)
    rows = []
    for recorded, supply in steps:
        board = supply()
        with contextlib.redirect_stdout(io.StringIO()):
            chosen = policy.choose_key(board)
            key = driver(policy, board, chosen)
        rows.append((recorded["reason"], recorded["key"], policy.last_reason, chosen,
                     finale_prep.phase(policy).step))
        if (policy.last_reason, chosen) != (recorded["reason"], recorded["key"]):
            return policy, driver, journal, rows, key
        post(policy, key)
    return policy, driver, journal, rows, None


def answer_dump(policy, root: Path) -> None:
    """The character dump answered (DECLARED: the calibration recorded at the arrival)."""
    adopt_calibration(policy, root / "town-arrival" / SIDECAR_DIRECTORY
                      / "_character_calibration_path", root / "runtime")
    policy._calibration_dump_pending = None


def home_answer(journal, row):
    for line in journal[row]["inputs"]:
        answer = json.loads(line) if isinstance(line, str) else line
        if isinstance(answer, dict) and "knowledge" in answer:
            return answer
    raise AssertionError(row)


def store_pages(journal, until):
    pages = {}
    for entry in journal[:until]:
        raw = json.loads(entry["line"]) if entry["line"] is not None else None
        if raw and raw.get("store"):
            pages[raw["store"]["store_type"]] = raw["store"]
    return pages


class FinaleCheckCalibration235Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        cls.patchers = [mock.patch.object(warrior_optimization, name, value) for name, value in CAPS]
        for patcher in cls.patchers:
            patcher.start()
        (cls.policy, driver, cls.journal, cls.rows, cls.posted) = replay(cls.root)
        cls.drivers = (driver,)

    @classmethod
    def tearDownClass(cls):
        cls.policy._home_disposal.history_path.unlink(missing_ok=True)
        for patcher in cls.patchers:
            patcher.stop()
        cls._tmp.cleanup()

    def test_recorded_rows_until_the_dump(self):
        self.assertEqual(len(self.rows), DUMP_ROW + 1)
        for index, (recorded_reason, recorded_key, reason, key, _step) in enumerate(self.rows[:-1]):
            self.assertEqual((reason, key), (recorded_reason, recorded_key), index)
        self.assertEqual([row[4] for row in self.rows[CHECK_ROW - 1:CHECK_ROW + 1]],
                         [finale_prep.IDLE, finale_prep.CHECK])
        recorded_reason, recorded_key, reason, key, step = self.rows[DUMP_ROW]
        self.assertEqual(recorded_reason, "town:entrance-step-off:town:finale-hold:phase")
        self.assertEqual((reason, key, step),
                         ("periodic:character-dump", CHARACTER_DUMP_MACRO, finale_prep.CHECK))

    def visit(self, limit=400):
        """Answer the dump and simulate the visit from row 119's board on."""
        policy, driver = self.policy, self.drivers[0]
        post(policy, self.posted)
        answer_dump(policy, self.root)
        raw = json.loads(self.journal[DUMP_ROW]["line"])
        answer = home_answer(self.journal, HOME_ANSWER_ROW)
        town = TownVisit(policy, raw, pages=store_pages(self.journal, DUMP_ROW), shelf=copy.deepcopy(
            answer["knowledge"]["items"]), home_answer=answer, driver=driver, scratch=self.root)
        steps, board, error = [], None, None
        for _ in range(limit):
            board, key = town.decide()
            steps.append(finale_prep.phase(policy).step)
            if town.raw["player"]["recalling"] or (policy.last_reason or "").startswith("town:blocked:"):
                break
            if not key:
                continue
            try:
                following = town.reply(key)
            except UnknownKey as exc:
                error = exc
                break
            post(policy, key)
            town.raw = following
            if key.startswith("~9"):
                town.consume_home_answer()
        return town, board, steps, error

    def test_visit_carries_the_supplies_and_leaves_for_the_finale(self):
        town, board, steps, error = self.visit()
        reasons = [reason for _key, reason in town.rows]
        self.assertIsNone(error, reasons[-12:])
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked:")],
                         reasons[-12:])
        self.assertNotIn("town:finale-hold:phase", reasons[:3])
        held = finale_prep.phase(self.policy)
        self.assertIsNone(held.stopped, held.log)
        logged = [step for _sequence, step, _note in held.log]
        for step in (finale_prep.CHECK, finale_prep.AMMO, finale_prep.SUPPLIES, finale_prep.LOADOUT,
                     finale_prep.SWAP, finale_prep.RECALL):
            self.assertIn(step, logged, held.log)
        self.assertTrue(held.lifted)
        self.assertTrue(town.raw["player"]["recalling"], reasons[-12:])
        carried = angband_finale.supply_rows(
            self.policy, board, lambda kind: angband_finale.carried(board, kind))
        self.assertTrue(angband_finale.ready(carried), carried)


class FinaleCheckRevert235Test(unittest.TestCase):
    """Revert proof, one pin per production hunk: each reverted, the 168 rows replay to the stop."""

    def replay_reverted(self, *patches):
        with TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            for name, value in CAPS:
                stack.enter_context(mock.patch.object(warrior_optimization, name, value))
            for patch in patches:
                stack.enter_context(patch)
            policy, _driver, _journal, rows, _posted = replay(Path(tmp))
            policy._home_disposal.history_path.unlink(missing_ok=True)
        return rows

    def assert_replays_to_the_stop(self, rows):
        self.assertEqual(len(rows), ROWS)
        for index, (recorded_reason, recorded_key, reason, key, _step) in enumerate(rows):
            self.assertEqual((reason, key), (recorded_reason, recorded_key), index)
        self.assertEqual(rows[-1][2], STOP)

    def test_without_the_check_steps_ask(self):
        # finale_prep town_key's check branch (``_check_calibration``) reverted.
        self.assert_replays_to_the_stop(self.replay_reverted(
            mock.patch.object(finale_prep, "_check_calibration", lambda policy, snapshot, held: None)))

    def test_without_the_calibration_request(self):
        # policy_calibration ``_calibration_acquisition`` reverted to "nothing to do".
        self.assert_replays_to_the_stop(self.replay_reverted(
            mock.patch.object(CalibrationMixin, "_calibration_acquisition",
                              lambda self, snapshot: None)))


class CalibrationAcquisitionTest(unittest.TestCase):
    """The answers no recorded row reaches: the named stop and the timed effect's wait."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = TemporaryDirectory()
        cls.root = Path(cls._tmp.name)
        cls.driver = cli_driver(cls.root)
        cls.policy, cls.journal, _steps = load(FIXTURE, cls.root, adopt_recorded_calibration=False,
                                               driver=cls.driver)

    @classmethod
    def tearDownClass(cls):
        cls.policy._home_disposal.history_path.unlink(missing_ok=True)
        cls._tmp.cleanup()

    def board(self, row, status_bar=None):
        from hengbot.model import parse_snapshot
        raw = json.loads(self.journal[row]["line"])
        if status_bar is not None:
            raw["player"]["status_bar"] = status_bar
        return parse_snapshot(raw, self.policy._monrace_knowledge)

    def fresh(self):
        policy = copy.deepcopy(self.policy)
        policy._character_calibration = None
        policy._periodic_dump_requested = False
        policy._calibration_dump_pending = None
        policy._calibration_dump_response = None
        return policy

    def test_requests_the_dump_on_a_readable_board(self):
        policy = self.fresh()
        self.assertIsNone(policy._calibration_acquisition(self.board(DUMP_ROW)))
        self.assertTrue(policy._periodic_dump_requested)
        # Once requested, nothing more until it is answered.
        self.assertIsNone(policy._calibration_acquisition(self.board(DUMP_ROW)))

    def test_waits_while_the_sheet_cannot_read_a_timed_effect(self):
        policy = self.fresh()
        board = self.board(1)  # the arrival's board: the four timed resistances
        self.assertEqual(policy._calibration_acquisition(board),
                         "timed-effect:resist_acid,resist_elec,resist_fire,resist_pois")
        self.assertFalse(policy._periodic_dump_requested)

    def test_no_dump_file_stops_the_check_step_by_name(self):
        policy = self.fresh()
        policy._character_dump_path = None
        held = finale_prep.phase(policy)
        held.step, held.since, held.stopped = finale_prep.CHECK, policy._decision_sequence, None
        finale_prep._check_calibration(policy, self.board(DUMP_ROW), held)
        self.assertEqual(held.step, finale_prep.STOPPED)
        self.assertEqual(held.stopped, "check:calibration-unacquirable:no-dump-file")


if __name__ == "__main__":
    unittest.main()
