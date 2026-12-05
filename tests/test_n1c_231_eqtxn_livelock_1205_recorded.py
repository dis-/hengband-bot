"""No ordinary equipment swap starts in the 99F/100F preparation phase's supplies step.

n1-c life-231 (Zombie Magic-Eater Lv50, bot-a853b568c) stopped at the Home 2026-12-05 21:47:35
with ``livelock-exhausted``.  The visit (town arrival turn 6108832) began with the previous
visit's finale swap session still in flight: it withdrew the 強力射のロング・ボウ (x4) at the
Outpost Home (row 10, ``pE``).  The preparation phase then entered again (home, check), and the
check step's decision also ran the worn loadout's search in the ordinary order (row 32): it
chose the worn set, so its transaction deposits the long bow and the newly identified
焼棄のグレート・ソード.  The phase was in its ammunition and supplies steps, which
``finale_prep.holds_swap`` did not list, so that swap started (row 33 travel-home, rows 34-37
``dq`` twice).  The supplies step then went on to the loadout step, whose search in the
finale's rank chose the long bow again (``12 pieces``), and the swap step took it out
(row 44 ``pF``).  The second ``ESC`` out of the Home (row 45) met the board of the first one
(row 35: the Home, the same pack and equipment, 5 game turns over 10 decisions), and the
no-progress guard (policy_helpers ``_refuse_no_progress_cycle``) answered livelock:exhausted.

Every step before the swap step now holds the swap (finale_prep ``BEFORE_SWAP``): the swap step's
own search decides what is worn and carried.

Recorded: that visit's town-arrival checkpoint and its whole journal
(tests/extract_n1c_231_eqtxn_livelock_1205_fixture.py); rows 0-32 replay the recorded keys
through the public ``choose_key`` and match key and reason; row 33's board is decided with the
rule (the recorded travel-home was the swap's).

DECLARED CONSTRUCTED:
* the periodic save and character dump are taken only on the rows that took them (their timer
  latches cleared on the others): the CLI's wall-clock timers raised them earlier than the
  filler accepted them in the live run;
* after a recorded character dump the arrival's dump file is written again (a new mtime, the
  same content): the replay cannot answer the dump with the game's new file, and without it the
  calibration is rejected as ``stale-dump-file`` (the same process's constants).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import finale_prep, finale_style
from hengbot.policy import staged_prompt_chain_matches
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-231-eqtxn-livelock-1205"
FAITHFUL_ROWS = 33            # rows 0-32 match the journal
LONG_BOW = "a2922d865f69751b"  # 強力射のロング・ボウ (x4) (+6,+12), withdrawn on row 10


class N1c231EquipmentTransactionLivelockTest(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.driver = cli_driver(Path(self.scratch.name))
        self.policy, _journal, self.steps = load(FIXTURE, Path(self.scratch.name),
                                                 driver=self.driver)

    def tearDown(self):
        self.policy._home_disposal.history_path.unlink(missing_ok=True)
        self.scratch.cleanup()

    def _fresh_dump(self):
        dump = Path(self.policy._character_dump_path)
        dump.write_bytes(dump.read_bytes())
        now = time.time_ns()
        os.utime(dump, ns=(now, now))

    def test_the_supplies_step_starts_no_swap(self):
        policy = self.policy
        for recorded, supply in self.steps:
            board = supply()
            if not recorded["reason"].startswith("periodic:"):
                policy._periodic_save_requested = policy._periodic_dump_requested = False
            with contextlib.redirect_stdout(io.StringIO()):
                key = self.driver(policy, board, policy.choose_key(board))
            if recorded["row"] == FAITHFUL_ROWS:
                break
            self.assertEqual((key, policy.last_reason), (recorded["key"], recorded["reason"]),
                             recorded["row"])
            if recorded["key"].startswith("Cf"):
                self._fresh_dump()
            if recorded["key"]:
                policy.confirm_key_posted(recorded["key"])
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, recorded["key"]):
                    policy.commit_staged_prompt_chain({"outcome": "released",
                                                       "posted": recorded["key"]})
        # The premise: a Magic-Eater (no melee finale), the phase in its supplies step, the long
        # bow the stale session withdrew in the pack, and the recorded decision the ordinary swap.
        self.assertEqual(finale_style.finale_style(board), finale_style.DEVICE)
        held = finale_prep.phase(policy)
        self.assertEqual([step for _sequence, step, _note in held.log],
                         [finale_prep.HOME, finale_prep.CHECK, finale_prep.AMMO,
                          finale_prep.SUPPLIES])
        self.assertTrue(any(LONG_BOW in owned.id and owned.origin == "pack"
                            for owned in policy._equipment_catalog.items))
        self.assertEqual(recorded["reason"], "equipment-transaction:travel-home")
        # The rule: the supplies step holds the swap; no deposit of the long bow is composed.
        self.assertFalse(policy.last_reason.startswith(("equipment-transaction:", "town:blocked",
                                                        "livelock:")), (key, policy.last_reason))
        self.assertIsNone(policy._equipment_transaction_session)
        self.assertTrue(finale_prep.holds_swap(policy))
        self.assertTrue(key)


if __name__ == "__main__":
    unittest.main()
