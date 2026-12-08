"""The Angband-unlock rumor does not wait for the departure's supplies (n1-e life-006, recorded).

n1-e life-006 (Mind Flayer Magic-Eater Lv24, build bot-8d51ddbc3) stopped in the Outpost on
2026-12-08 22:14:02 (turn 1069107) under town:blocked:repetition.  The visit came up from a mining
fundraise (``fundraise:ascend``) with 穴掘りのドワーフのつるはし and シャベル in the hands and the
(防衛者)ブロード・スピア in the pack (retention ``slot-lending:hands-return``), bought its supplies,
and after the Black Market's 魔力復活の薬 sent ``town:entrance-step-off:town:rumor-wait-supplies``
and then ``town:rumor-wait-supplies`` ('5') 45 times, ``town:cycle-break`` and the halt.

Q14 rewarded leaves the Angband-unlock rumor pending; its branch (policy_town
``_town_special_key``) waited ('5') while ``_town_departure_ready`` was False.  The false leaf was
``equipment_departure_ready``: the wait rows record the visit's swap with 5 actions and no
session.  The mining run's return lent the hands (mining_loadout ``hands_lent``:
``_mining_hands_returned`` True), which holds the swap (``_equipment_swap_held``) and the town
re-arm, and the lending ends only when an ordinary departure asks for the weapon
(``departure_asks_weapon``: the recall departure's ``_combat_weapon_ready``, the walk-in, the town
end).  Every owner above the rumor had declined the board, so the wait had no producer: no
procurement requirement was open and no owner ever reached a departure question.

Fix: the rumor branch no longer waits.  With the departure unready it yields to the departure
below it in the same rung (its gate, its rescues, the town end); the rumor is read on the board
where the departure is ready.

Recorded: tests/fixtures/n1e-006-rumor-wait-1208.json.xz
(tests/extract_n1e_006_rumor_wait_1208_fixture.py).  The capture has no town-arrival checkpoint: a
fresh policy is primed on the Black Market page after the purchase (state row 66), takes the
recorded skill list and is driven through ``choose_key`` over the recorded boards 66-69.
DECLARED RECONSTRUCTED from policy-state.json: the staff sequence's absorption record, this
visit's purchase record (the 魔力復活の薬 stays carried, not a Home deposit), the run's return mark
``_mining_hands_returned`` True, the Home knowledge as current with its scan complete (the wait
rows record both).  DECLARED CONSTRUCTED: the equipment leaf.  The capture holds neither the
character calibration nor the Home pages the visit's search read (a fresh policy answers
``calibration-required`` and plans no swap), so ``_equipment_departure_ready`` answers False while
the hands are lent -- the recorded 5-action swap the lending held -- and its own answer once the
lending has ended.

Revert (checked): with the wait restored the drive answers, as recorded,
``town:entrance-step-off:town:rumor-wait-supplies`` on board 67 and ``town:rumor-wait-supplies``
('5') on 68 and 69 with the hands still lent, and ``test_the_departure_ends_the_lending`` fails.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import hengbot.policy  # noqa: F401 -- import order (circular import when run alone)
from hengbot import me_staff_sequence, mining_loadout
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-006-rumor-wait-1208.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
SKILLS, BM_PAGE, STEP_OFF, FIRST_WAIT, SECOND_WAIT, STOP = 44, 66, 67, 68, 69, 114
WAIT = "town:rumor-wait-supplies"
SPEAR = "(防衛者)ブロード・スピア"


def _raw(index):
    return copy.deepcopy(DATA["boards"][str(index)])


def _board(index):
    return parse_snapshot(_raw(index), MONRACE)


def _quiet(call, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return call(*args)


def _fresh_policy(test):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    policy = _policy(Path(holder.name), MONRACE)
    first = _board(BM_PAGE)
    policy.prime(first)
    checkpoint = DATA["checkpoint"]
    # DECLARED RECONSTRUCTED (policy-state.json): the absorption record, this visit's purchases,
    # the run's return mark, the Home knowledge.
    record = me_staff_sequence.state(policy)
    record.absorbed = dict(checkpoint["absorbed"])
    record.powers_read = True
    for signature, quantity in checkpoint["purchase_record"]:
        policy._town_visit_purchases.add(tuple(signature))
        policy._town_visit_purchase_quantities[tuple(signature)] = quantity
    policy._mining_hands_returned = checkpoint["mining_hands_returned"]
    policy._home_knowledge_current = True
    policy._equipment_catalog.home_scan_complete = True
    policy._in_store_ops_enabled = True
    # DECLARED CONSTRUCTED: the equipment leaf (the recorded 5-action swap the lending held).
    own_answer = policy._equipment_departure_ready

    def equipment_departure_ready(snapshot, **kwargs):
        if mining_loadout.hands_lent(policy, snapshot):
            return False
        return own_answer(snapshot, **kwargs)

    policy._equipment_departure_ready = equipment_departure_ready
    key = _quiet(policy.choose_key, first)
    assert key == "~f\x1b", key
    policy.confirm_key_posted(key)
    policy.consume_skill_knowledge(_raw(SKILLS))
    return policy


def _drive(policy, indexes):
    rows = []
    for index in indexes:
        board = _board(index)
        key = _quiet(policy.choose_key, board)
        rows.append((index, key, policy.last_reason, mining_loadout.hands_lent(policy, board)))
        if key:
            policy.confirm_key_posted(key)
    return rows


class RecordingTest(unittest.TestCase):
    def test_the_recorded_waits(self):
        decisions = DATA["decisions"]
        reasons = [row[3] for row in decisions]
        self.assertEqual(reasons[-1], "town:blocked:repetition")
        self.assertEqual(reasons[-2], "town:cycle-break")
        self.assertEqual(reasons.count(WAIT), 45)
        self.assertEqual(reasons.count(f"town:entrance-step-off:{WAIT}"), 1)
        self.assertTrue(all(row[2] == "5" for row in decisions if row[3] == WAIT))
        # The wait rows: the visit's swap planned and never started, no requirement open.
        telemetry = DATA["telemetry"]
        self.assertEqual(telemetry["transaction_actions"], 5)
        self.assertEqual(telemetry["equipment_transaction"]["entry_blocker"], "no-session")
        self.assertEqual(telemetry["procurement_requirements"], [])
        self.assertEqual(telemetry["arbiter"]["owner"], "rumor")
        self.assertEqual([row["branch"] for row in telemetry["hands_reservations"]],
                         ["slot-lending:hands-return"])
        self.assertIsNone(DATA["checkpoint"]["fundraising_mode"])
        self.assertIs(DATA["checkpoint"]["mining_hands_returned"], True)
        stop = _board(STOP)
        hands = {item.slot: item for item in stop.equipment if item.slot in ("main_hand", "sub_hand")}
        self.assertTrue(all(item.is_digging_tool for item in hands.values()), hands)
        self.assertTrue(any(item.name.startswith(SPEAR) for item in stop.inventory))
        self.assertFalse(stop.angband_recall_unlocked)


class FixedDriveTest(unittest.TestCase):
    def test_the_departure_ends_the_lending(self):
        policy = _fresh_policy(self)
        self.assertTrue(policy._rumor_unlock_pending)
        rows = _drive(policy, (BM_PAGE, STEP_OFF, FIRST_WAIT, SECOND_WAIT))
        reasons = [reason for _index, _key, reason, _lent in rows]
        # Unfixed: town:entrance-step-off:town:rumor-wait-supplies, then '5' with the hands lent.
        self.assertFalse([reason for reason in reasons if "rumor-wait" in reason], rows)
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")], rows)
        # The departure's question on the step-off board ended the lending ...
        step_off = rows[1]
        self.assertFalse(step_off[3], rows)
        # ... and the hands' owner answers on the next board: the spear goes to the main hand.
        _index, key, reason, lent = rows[2]
        self.assertEqual(reason, "town:restore-combat-weapon", rows)
        self.assertFalse(lent)
        spear = next(item for item in _board(FIRST_WAIT).inventory if item.name.startswith(SPEAR))
        self.assertTrue(key.startswith(f"w{spear.slot}"), key)


if __name__ == "__main__":
    unittest.main()
