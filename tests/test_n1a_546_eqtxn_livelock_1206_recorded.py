"""An unstarted equipment session yields to the *Destruction* means gained before it moves anything.

n1-a life-546 (Amberite Rogue Lv50, bot-4b7795c59) stopped at the Home 2026-12-06 04:56:59 with
``livelock-exhausted``.  The visit (town arrival turn 13574761) planned its equipment session
(target 1911488175095f88: withdraw the ★ロング・ボウ『ベレグ』 (x4) and wear it in the empty bow
slot) on row 91 with the *破壊*の杖 empty: the search's 50F+ *Destruction* means were none and its
band was 49.  The session waited behind the Tower of Sorcery's recharge-all (row 179, the staff to
5 charges): the means were gained (equipment_target ``destruction-means-gained``), but the
unstarted session yielded only to a gained or identified candidate (policy_equipment
``_unstarted_session_yields``), so it withdrew the bow (row 187 ``pt``) and wore it (row 190
``ws``).  Only its completion let the search run (row 191, band 91): that target took the bow off
and put it back (rows 195-196 ``tc``/``ds``) to withdraw the ★管子のヘヴィ・クロスボウ.  Its
withdrawal (row 203) met the board of the first one -- the Home, the same pack and equipment --
and the town arbiter retired the equipment owner as a recurrence; the Escape it posted repeated
row 197's and the no-progress guard answered livelock:exhausted (row 204).

The unstarted session now yields to every named event of the visit's target, the context's too:
the search runs after the recharge and the first withdrawal is the band-91 target's crossbow.

1. Recorded: rows 0-186 replay the recorded keys through the public ``choose_key`` and match key
   and reason; row 187's board is decided with the rule (the recorded ``pt`` was the bow's).
2. The visit from row 182 on, simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the
   stores' observable effects only; the Home shelf is the row-44 Home list, the last one before
   row 182, and no Home operation came between them) to the end of this town's work, the Black
   Market tour's walk to the next town (36 decisions): the band-91 target's three swaps (bow,
   amulet, body armour) each worn after its withdrawal, the bow never withdrawn, no stop.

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
import json
import lzma
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import equipment_target, finale_style
from replay_town_arrival import cli_driver
from support.town_arrival_fixture import load
from support.town_visit_sim import TownVisit, UnknownKey, post

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-eqtxn-livelock-1206"
WITHDRAW_ROW = 187          # rows 0-186 match the journal
SIM_START = 182             # the recorded travel-home of the session
HOME_LIST_ROW = 44          # the board holding the last Home list answer before SIM_START
RECHARGE_ROW = 179
LONG_BOW = "74bcf9b72e3f43a6"        # ★ロング・ボウ『ベレグ』, the band-49 target's bow
HEAVY_CROSSBOW = "282af5dc96680d61"  # ★管子のヘヴィ・クロスボウ, the band-91 target's
STAFF = (55, 29)                     # *破壊*の杖
LIMIT = 120
# The visit's own town work ends in the Black Market tour (cross_town ``bm-tour``): its walk to the
# next town is the key the simulator does not answer.
DEPARTURE = "town:cross-town-bm-tour:travel-1"
TARGET_SLOTS = ("main_hand", "sub_hand", "bow", "main_ring", "sub_ring", "neck", "light", "body",
                "outer", "head", "arms", "feet")
STOPPING = ("livelock", "halt", "stage-deadline", "town:blocked", "town:stop", "deadline")


def _fresh_dump(policy):
    dump = Path(policy._character_dump_path)
    dump.write_bytes(dump.read_bytes())
    now = time.time_ns()
    os.utime(dump, ns=(now, now))


def replay(rows):
    """(policy, journal, steps, driver, scratch holder) with ``rows`` journal rows replayed."""
    holder = TemporaryDirectory()
    scratch = Path(holder.name)
    driver = cli_driver(scratch)
    policy, journal, steps = load(FIXTURE, scratch, driver=driver)
    for row, supply in steps[:rows]:
        board = supply()
        if not row["reason"].startswith("periodic:"):
            policy._periodic_save_requested = policy._periodic_dump_requested = False
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        assert (key, policy.last_reason) == (row["key"], row["reason"]), (
            row["row"], key, policy.last_reason)
        if row["key"].startswith("Cf"):
            _fresh_dump(policy)
        post(policy, row["key"])
    return policy, journal, steps, driver, holder


class N1a546EquipmentTransactionLivelockTest(unittest.TestCase):
    def _cleanup(self, policy, holder):
        self.addCleanup(holder.cleanup)
        self.addCleanup(lambda: policy._home_disposal.history_path.unlink(missing_ok=True))

    def test_the_first_withdrawal_is_the_redecided_targets(self):
        policy, journal, steps, driver, holder = replay(WITHDRAW_ROW)
        self._cleanup(policy, holder)
        # The premise: no melee finale, the staff charged by the recharge before the session moved.
        self.assertNotIn(finale_style.MELEE, finale_style.ACTIVE_STYLES)
        self.assertEqual(journal[RECHARGE_ROW]["reason"], "town:wand-recharge:recharge-all")
        self.assertEqual(steps[WITHDRAW_ROW][0]["key"], "pt")  # the recorded bow withdrawal
        board = steps[WITHDRAW_ROW][1]()
        self.assertTrue(any(item.tval == STAFF[0] and item.sval == STAFF[1] and item.charges > 0
                            for item in board.inventory))
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, board, policy.choose_key(board))
        # The rule: the session yielded to the means; the search's target withdraws the crossbow.
        self.assertEqual(policy.last_reason, "equipment-transaction:withdraw")
        self.assertNotEqual(key, "pt")
        withdrawal = policy._home_atomic_withdraw_telemetry
        self.assertEqual(withdrawal["transaction_target_identity"], HEAVY_CROSSBOW)
        held = equipment_target.visit_target(policy, policy._town_visit_epoch)
        self.assertEqual(held.context[-1], (False, True))  # the staff's means, gained
        self.assertNotIn(LONG_BOW, repr(held.result.best.loadout.item_ids))

    def test_the_visit_wears_the_target_and_departs(self):
        policy, journal, steps, driver, holder = replay(SIM_START)
        self._cleanup(policy, holder)
        steps[SIM_START][1]()
        raw = json.loads(journal[SIM_START]["line"])
        answer = next(json.loads(line) for line in journal[HOME_LIST_ROW]["inputs"]
                      if json.loads(line).get("type") == "knowledge")
        pages = json.loads(lzma.decompress((FIXTURE / "pages.json.xz").read_bytes()))
        visit = TownVisit(policy, raw, pages=pages, shelf=answer["knowledge"]["items"],
                          home_answer=answer, driver=driver, scratch=Path(holder.name))
        with self.assertRaises(UnknownKey):
            visit.run(LIMIT)  # the other town's walk is the one key the simulator does not answer
        reasons = [reason for _key, reason in visit.rows]
        self.assertEqual(reasons[-1], DEPARTURE, reasons)
        self.assertFalse([reason for reason in reasons
                          if any(word in (reason or "") for word in STOPPING)])
        self.assertEqual(visit.refusals, [])
        moved = [(kind, name) for kind, name, *_rest in visit.events]
        self.assertEqual([kind for kind, _name in moved],
                         ["withdraw", "wield", "takeoff", "deposit"] * 2 + ["withdraw", "wield"])
        self.assertIn("ヘヴィ・クロスボウ", moved[0][1])
        self.assertFalse([name for _kind, name in moved if "ロング・ボウ" in name])
        # Every slot the target emptied holds its replacement: nothing is left off.
        worn = {item["slot"]: item["name"] for item in visit.raw["equipment"]}
        self.assertEqual(sorted(worn), sorted(TARGET_SLOTS))
        self.assertIn("ヘヴィ・クロスボウ", worn["bow"])
        self.assertIn("テレパシーのアミュレット", worn["neck"])

if __name__ == "__main__":
    unittest.main()
