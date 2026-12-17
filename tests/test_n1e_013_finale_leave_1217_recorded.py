"""The finale's leave starts with teleports in hand, and while its recall counts down the battle
neither walks to the target nor shoots it (n1-e life-013, Angband 100F, 2026-12-17 11:04, death).

n1-e life-013 (Zombie Magic-Eater, Lv50, max HP 1128, speed +26) fought the Serpent of Chaos for
5465 player turns.  Its last teleport (the absorbed Staff of Teleportation) was at turn 5216498
(too-close); on 5216504 ``teleports_out`` held (no scroll, no staff charge) and Word of Recall was
read (recall_why teleports-out).  The battle then walked toward the Serpent's last-seen cell
(approach, stand-walk), at (42,45) waited on the refused step of Excalibur's warning, and from
5216544 fired Rockets and drank *Healing* beside the Serpent and its summons until it died at
5216592, 88 game turns after the read (Word of Recall takes 150-350 game turns).

Now (coordinator 2026-12-17, finale-leave-reserve-1217): ``teleports_out`` holds while
``LEAVE_TELEPORT_RESERVE`` teleports are left, and while the leave's recall counts down
(``leaving``) the battle answers ``_leave_key``: no approach, stand, melt or Rocket.

Fixture finale-leave-n1e-013-1217 (tests/extract_n1e_013_finale_leave_1217_fixture.py): the 82
boards the state ring kept, 5216423-5216592, replayed open-loop (tests/support/finale_416).
DECLARED RECONSTRUCTED: the device lists (finale_416 ``LISTS``) with the absorbed Staff of
Teleportation at the charges the decisions show: 0 from the read on (recall_why teleports-out,
no scroll in the pack), 2 before the cast of 5216449 (the casts of 5216449 and 5216498, and no
Restore Mana between them and the read).  DECLARED CONSTRUCTED: the battle's phase is BATTLE on
the first board (the ring does not keep the floor's earlier boards, where the arrival sweep
ended), and for the comparison the staff at 8 charges, one over the reserve.
"""
import tests  # noqa: F401 -- isolate live runtime files

import unittest
from unittest import mock

from hengbot import angband_finale_battle as battle
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-leave-n1e-013-1217.jsonl.gz"
READ = 5216504          # the recorded Word of Recall
DEATH = 5216592
BEFORE_CASTS = 5216446  # the last board before the staff's cast of 5216449
TELEPORTATION_SVAL = 4
# What the battle does toward the target: none of these while the leave's recall counts down.
TOWARD = (battle.APPROACH_REASON, battle.STAND_WALK_REASON, battle.MELT_REASON,
          battle.OUTFLANK_REASON, battle.STALEMATE_WALK_REASON, "ranged:magic-eater-powerful")


def staff(teleport_charges: int) -> dict:
    rows = tuple((sval, teleport_charges if sval == TELEPORTATION_SVAL else count)
                 for sval, count in finale_416.LISTS["staff"])
    return {"staff": rows}


def prepare(policy, board):
    held = battle.battle(policy, board)
    if held.phase == battle.SWEEP:
        held.phase = battle.BATTLE  # DECLARED CONSTRUCTED: the sweep ended before the ring


def replay(raw, teleport_charges: int) -> list:
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
    with mock.patch.dict(finale_416.LISTS, staff(teleport_charges)):
        return finale_416.drive(raw, monrace, prepare=prepare)


class N1e013FinaleLeave1217RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = finale_416.boards(FIXTURE)
        cls.recalling = {row["turn"] for row in cls.raw if row["player"].get("recalling")}
        cls.leave = replay(cls.raw, 0)

    def test_the_record(self):
        self.assertEqual(self.raw[0]["turn"], 5216423)
        self.assertEqual(self.raw[-1]["turn"], DEATH)
        self.assertEqual(min(self.recalling), 5216507)

    def test_no_walk_or_shot_toward_the_target_while_leaving(self):
        """On every board of the recall's countdown the answer is not a walk, melt or Rocket
        toward the Serpent (main: approach, stand-walk and Rockets as recorded)."""
        rows = [row for row in self.leave if row[0] in self.recalling]
        toward = [row for row in rows if (row[3] or "").startswith(TOWARD)
                  or str(row[2] or "").startswith("UB3")]
        self.assertEqual(toward, [], toward[:10])
        self.assertEqual(len(rows), 37)  # the recalling boards the replay reached
        reasons = {row[3] for row in rows}
        self.assertTrue(reasons & {battle.HOLD_REASON, battle.OUT_OF_LINE_REASON}
                        or any((reason or "").startswith("emergency:destruction")
                               for reason in reasons), sorted(map(str, reasons)))

    def test_the_leave_starts_with_the_reserve(self):
        """Two staff charges left (reconstructed, no scroll): the recall is read on the first
        board, where main fought on; eight (one over the reserve): the fight goes on."""
        early = [row for row in self.raw if row["turn"] <= BEFORE_CASTS]
        kept = replay(early, 2)
        self.assertEqual(kept[0][3], battle.RECALL_REASON, kept[:3])
        plenty = replay(early, 8)
        self.assertNotIn(battle.RECALL_REASON, {row[3] for row in plenty}, plenty[:5])
        self.assertEqual(battle.LEAVE_TELEPORT_RESERVE, 7)


if __name__ == "__main__":
    unittest.main()
