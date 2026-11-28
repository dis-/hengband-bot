"""The depth table's shard row (supervisor 2026-11-28; owner 2026-11-28 「特に理由がなければ80Fのゲートに
破片耐性をつけるとよいだろう。理由があれば変えて良い」): a town visit of a character bound past the row
without shard resistance wears the Home piece that gives it.

Recorded (tests/extract_n1c_224_shard_gate_1128_fixture.py): n1-c life-224's town-arrival
checkpoint of 2026-11-28 21:10:50 (zombie Magic-Eater CL47, permanent +26, Angband recall depth
95F), the visit that went on to the 95F floor it died on.  It wore ☆鋲付硬革よろい『魔力の虹結晶』
(+3 speed) with no shard resistance; the Home held ★革製スケイル・メイル『サルケットス』 {r酸破劣恐} and
★ハーゲンのスピア (+3 speed).  Rows 0-13 replay as recorded (the visit's identify, absorb, tower
and the deposits of its equipment transaction); on row 14 live travelled to the tower
('me-staff:travel-morivant').
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-224-shard-gate-1128"
ASKED = 14
SARKETTUS = "★革製スケイル・メイル『サルケットス』"


class N1c224ShardGate1128RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        policy, recorded, steps = load(FIXTURE, Path(scratch.name))
        cls.mismatches, cls.decided = [], None
        for row, supply in steps:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            entry = recorded[row["row"]]
            if row["row"] == ASKED:
                cls.decided = (board, key, policy.last_reason, (entry["key"], entry["reason"]))
                break
            if (key, policy.last_reason) != (entry["key"], entry["reason"]):
                cls.mismatches.append((row["row"], key, policy.last_reason))
            if key:
                policy.confirm_key_posted(key)
        cls.policy = policy

    def test_the_visit_goes_home_to_wear_the_shard_piece(self):
        self.assertEqual(self.mismatches, [])
        board, key, reason, live = self.decided
        self.assertEqual(live, ("\x1b`n777778888.", "me-staff:travel-morivant"))
        self.assertTrue(reason.startswith("equipment-transaction:"), reason)
        self.assertIsNotNone(key)
        self.assertIn("resist_shard", self.policy._missing_required_abilities(board, 95))
        # Owned (Home counted) the 95F row is met, its +25 included.
        self.assertEqual(self.policy._missing_required_abilities(board, 95, owned=True), frozenset())
        session = self.policy._equipment_transaction_session
        withdrawn = [action.item_id for action in session.plan.actions
                     if action.kind == "withdraw"]
        equipped = [action for action in session.plan.actions
                    if action.kind == "equip" and action.target_slot == "body"]
        self.assertEqual(len(equipped), 1)
        self.assertIn(equipped[0].item_id, withdrawn)
        # The search's chosen set (the loadout report this replay wrote): the Home's Sarkettus on
        # the body, shard resistance covered, the permanent speed still +26.
        report = json.loads(Path(self.policy._loadout_report_path).read_text(
            encoding="utf-8").splitlines()[-1])
        chosen = report["candidates"][0]
        self.assertEqual(chosen["slots"]["body"]["id"], equipped[0].item_id)
        self.assertTrue(chosen["slots"]["body"]["name"].startswith(SARKETTUS))
        self.assertIn("resist_shard", chosen["score"]["resist_coverage"])
        self.assertGreaterEqual(chosen["score"]["speed"], 25)


if __name__ == "__main__":
    unittest.main()
