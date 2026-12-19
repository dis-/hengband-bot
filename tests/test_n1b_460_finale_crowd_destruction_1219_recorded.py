"""The 99F/100F battle answers its own teleport's triggers off the 即死 board with the ordinary
*Destruction* on the others where the battle may blast, and its recovery after an escape heals to
the full HP with a Potion of Healing when the absorbed Healing is charging (n1-b life-460,
Angband 99F, 2026-12-19).

n1-b life-460 (Golem Magic-Eater, Lv47, max HP 1020) died on 99F 2.5 minutes after arriving:
every teleport landed in a crowd.  The teleports on a summon with nothing lethal in a line of
fire (5774219, 5774255, 5774285) now blast the others instead (owner 2026-11-14 「当てはまらない
時は破壊または近寄って破壊を試みる」, confirmed for 99F/100F 2026-12-19); the teleports on the 即死
board (deep_teleport ``instant_death_in_fire``: 5774198, 5774224, 5774258, 5774293) stay, and so
does the one with Oberon shown 6 cells away (5774227, ``_clear_key`` refuses within telepathy's
reach).  Between 5774263 and 5774285 it walked on at 823-835 of 1020 HP: the Rod of Healing
(max 1) was charging and a deficit under a potion's 300 took the absorbed Healing only.

Fixture finale-crowd-n1b-460-1219 (tests/extract_n1b_460_finale_crowd_1219_fixture.py): the 59
boards the stop capture's state ring kept (5774133-5774293), the capture's policy-state values
(``_me_device_lists``, ``_me_staff_sequence.absorbed``) and the live decisions on those boards,
replayed open-loop (tests/support/finale_416: each board is the recorded one whatever key was
sent).  The device lists are the capture's, unchanged (``test_the_record`` shows them equal to
the live values); the finale expedition mark is finale_416's (DECLARED RECONSTRUCTED there).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import json
import unittest
from unittest import mock

from hengbot import angband_finale_battle as battle
from hengbot import destruction_use, me_staff_sequence
from hengbot.model import SV_SCROLL_STAR_DESTRUCTION, SV_SCROLL_TELEPORT, TVAL_SCROLL
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support import finale_416
from tests.support.recorded import EDIT

FIXTURE = "finale-crowd-n1b-460-1219.jsonl.gz"
# Live teleports on a summon off the 即死 board, Oberon not shown: now the blast.
BLASTED = (5774219, 5774255)
CALM_SUMMON = 5774285      # 05:05:08: the same, after the 5774258 landing (replayed from 5774261)
# Live teleports on the 即死 board (the in-fire p95 at or over the HP): still the teleport.
LETHAL = (5774198, 5774224, 5774258, 5774293)
TARGET_NEAR = 5774227      # Oberon shown 6 cells away: still the teleport
STAR_HEALED = 5774289      # live: angband-finale:star-healing (qe), HP 364
WALKED = (5774263, 5774285)  # live: detect, clear, melt, approach at 823-835/1020 HP
ESCAPE = "emergency:destruction" + battle.ESCAPE_SUFFIX
SURE = "emergency:destruction" + battle.SURE_SUFFIX
# The 即死 boards' replays start at the landing before them (an earlier blast's unflashed
# open-loop use would leave the ask to destruction_use ``_falls_back``).
LETHAL_FROM = {5774198: 5774198, 5774224: 5774224, 5774258: 5774258}
TARGET_INSIDE = 5774258  # 即死, Oberon shown 14 cells away (inside the worst radius 17)
# The 即死 board after the staff list (5774210): the absorbed *Destruction* row shown (31 of 55,
# success 99).  On 5774198 the replay has no row yet (the capture kept the last list only).
LISTED_LETHAL = 5774224
OBERON = 860
# Oberon moved 19 cells from the player (game distance): beyond the worst radius 17, inside
# telepathy's 20 (the battle's own blast, ``_clear_key``, still refuses there).
FAR = {TARGET_NEAR: (12, 26), TARGET_INSIDE: (23, 31)}
DESTRUCTION = "*破壊*"
ROD_HEALING = "体力回復"


def header() -> dict:
    with gzip.open(finale_416.FIXTURES / FIXTURE, "rt", encoding="utf-8") as stream:
        return json.loads(stream.readline())


def live_lists(saved: dict, *, destruction: bool = True) -> dict:
    lists = {}
    for kind, (turn, rows) in saved["_me_device_lists"].items():
        kept = tuple(dict(row) for row in rows if destruction or row["name"] != DESTRUCTION)
        lists[kind] = (turn, kept)
    return lists


def with_scrolls(raw, *, count: int = 5, **status) -> list:
    """DECLARED CONSTRUCTED: the boards with ``count`` Scrolls of *Destruction* in the next pack
    letter (a copy of the Teleportation stack's row, its sval and name changed) and the player's
    ``status`` flags set (blind, confused, stunned)."""
    rows = copy.deepcopy(raw)
    for row in rows:
        pack = row["inventory"]
        teleport = next(item for item in pack
                        if (item["tval"], item["sval"]) == (TVAL_SCROLL, SV_SCROLL_TELEPORT))
        pack.append(dict(teleport, sval=SV_SCROLL_STAR_DESTRUCTION, name="*破壊*の巻物",
                         count=count, slot=chr(ord(max(item["slot"] for item in pack)) + 1)))
        row["player"]["status"].update(status)
    return rows


def with_target_at(raw, cell) -> list:
    """DECLARED CONSTRUCTED: the boards with Oberon's shown position moved to ``cell``."""
    rows = copy.deepcopy(raw)
    for row in rows:
        for monster in (*row.get("visible_monsters", ()), *row.get("detected_monsters", ())):
            if monster.get("race_id") == OBERON:
                monster["y"], monster["x"] = cell
    return rows


def replay(raw, saved, *, destruction: bool = True) -> list:
    monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")

    def prepare(policy, _board):
        policy._me_device_lists = live_lists(saved, destruction=destruction)
        me_staff_sequence.state(policy).absorbed = dict(saved["absorbed"])
    return finale_416.drive(raw, monrace, prepare=prepare)


def at(rows, turn):
    return [row for row in rows if row[0] == turn][-1]


class N1b460FinaleCrowdDestruction1219RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved = header()
        cls.raw = finale_416.boards(FIXTURE)
        cls.live = {turn: (reason, key) for turn, reason, key in cls.saved["decisions"]}
        cls.rows = replay(cls.raw, cls.saved)
        cls.bare = replay(cls.raw, cls.saved, destruction=False)

    def test_the_record(self):
        self.assertEqual((self.raw[0]["turn"], self.raw[-1]["turn"]), (5774133, 5774293))
        for turn in (*BLASTED, CALM_SUMMON, *LETHAL, TARGET_NEAR):
            self.assertEqual(self.live[turn], (battle.TELEPORT_REASON, "rk"), turn)
        self.assertEqual(self.live[STAR_HEALED], (battle.STAR_HEAL_REASON, "qe"))
        # The live device lists (policy-state.json, 05:04:36): the absorbed *Destruction* at 31
        # of 55 (staff list 5774210), the Rod of Healing (max 1) charging (rod list 5774204).
        staff_turn, staffs = self.saved["_me_device_lists"]["staff"]
        destruction = next(row for row in staffs if row["name"] == DESTRUCTION)
        self.assertEqual((staff_turn, destruction["current"], destruction["max"],
                          destruction["success"]), (5774210, 31, 55, 99))
        rod_turn, rods = self.saved["_me_device_lists"]["rod"]
        healing = next(row for row in rods if row["name"] == ROD_HEALING)
        self.assertEqual((rod_turn, healing["charging"], healing["max"]), (5774204, 1, 1))
        # Live, the battle cast the absorbed *Destruction* three times after that list: 28 left.
        casts = [turn for turn, reason, _key in self.saved["decisions"]
                 if turn > staff_turn and reason.startswith("emergency:destruction")]
        self.assertEqual(casts, [5774234, 5774241, 5774263])

    def test_a_calm_summon_blasts_instead_of_teleporting(self):
        """(a) The summon off the 即死 board, Oberon not shown: the absorbed *Destruction* where
        live read Teleportation (main: angband-finale:teleport)."""
        for turn in BLASTED:
            row = at(self.rows, turn)
            self.assertEqual((row[2], row[3]), ("mA3", ESCAPE + ":absorbed-power"), row)
            self.assertEqual(row[4], battle.RECOVER, row)
        # 05:05:08 replayed from the 5774258 landing on (the open-loop replay's earlier unflashed
        # cast would leave this ask to the fallback of destruction_use ``_falls_back``).
        rows = replay([row for row in self.raw if row["turn"] >= 5774261], self.saved)
        row = at(rows, CALM_SUMMON)
        self.assertEqual((row[2], row[3]), ("mA3", ESCAPE + ":absorbed-power"), row)

    def test_the_lethal_boards_still_teleport(self):
        """(b) The 即死 board (in-fire p95 4404, 3152, 7777, 4349 against HP 824, 842, 516, 572):
        the teleport as live."""
        for turn in LETHAL:
            self.assertEqual(at(self.rows, turn)[3], battle.TELEPORT_REASON, turn)

    def test_the_target_near_still_teleports(self):
        """(c) Oberon shown within telepathy's reach (6 cells): no blast, the teleport as live."""
        self.assertEqual(at(self.rows, TARGET_NEAR)[3], battle.TELEPORT_REASON)
        self.assertEqual(at(self.rows, STAR_HEALED)[3], battle.STAR_HEAL_REASON)

    def test_without_destruction_the_order_stands(self):
        """(d) DECLARED CONSTRUCTED: the lists without the absorbed *Destruction* row (no staff of
        it carried): every recorded teleport answers as live did."""
        for turn in (*BLASTED, *LETHAL, TARGET_NEAR):
            self.assertEqual(at(self.bare, turn)[3], battle.TELEPORT_REASON, turn)
        self.assertNotIn(True, [(row[3] or "").startswith(ESCAPE) for row in self.bare])

    def test_the_recovery_heals_to_full(self):
        """After the 5774258 teleport (live: detect, clear, melt and approach at 823-835 of 1020
        with the Rod of Healing charging): a Potion of Healing before the battle goes on."""
        walked = [row for row in self.rows if WALKED[0] <= row[0] < WALKED[1]]
        self.assertTrue(walked)
        self.assertEqual({row[3] for row in walked}, {battle.HEAL_REASON}, walked)

    def test_off_the_finale_floor_unchanged(self):
        """DECLARED CONSTRUCTED: the 5774219 board on Angband 98F: the battle does not apply, so
        the new rung is never asked (the answer equals the one with the rung removed)."""
        moved = copy.deepcopy(next(row for row in self.raw if row["turn"] == BLASTED[0]))
        moved["floor"]["level"] = 98
        with_rung = replay([moved], self.saved)
        with mock.patch.object(battle, "_escape_destruction_key", return_value=None):
            without = replay([moved], self.saved)
        self.assertEqual(with_rung[-1][2:4], without[-1][2:4])
        self.assertFalse((with_rung[-1][3] or "").startswith(ESCAPE), with_rung[-1])



class N1b460FinaleSureDestruction1219RecordedTest(unittest.TestCase):
    """Owner 2026-12-19 (verbatim) 「破壊の巻物を決戦に持ち込み、「標的が破壊の円の外にいて即死のときテレ
    ポートよりも成功率100%の破壊を優先する」決まりを追加」 and (verbatim) 「ほとんど正しい解釈だが、取り込ん
    だ破壊が成功率100%の場合だけ違う」: on the 即死 boards with Oberon not shown, a *Destruction* that
    cannot fail goes before the teleport.  Live, life-460 carried no Scroll of *Destruction* and
    its absorbed one showed success 99 (``test_the_record``): the teleport, as live
    (``N1b460FinaleCrowdDestruction1219RecordedTest.test_the_lethal_boards_still_teleport``)."""

    @classmethod
    def setUpClass(cls):
        cls.saved = header()
        cls.raw = finale_416.boards(FIXTURE)

    def lethal(self, turn, *, scrolls=False, success=None, **status):
        """The 即死 board's answer; ``success``: DECLARED, the existing failure owner's answer for
        the absorbed *Destruction* (destruction_use ``absorbed_success``; the game's rate for
        life-460's INT and level is 99, me_power_success ``fail_percent``)."""
        raw = [row for row in self.raw if LETHAL_FROM[turn] <= row["turn"] <= turn]
        if scrolls:
            raw = with_scrolls(raw, **status)
        if success is None:
            return at(replay(raw, self.saved), turn)
        real = destruction_use.absorbed_success

        def shown(policy, snapshot, ident):
            return success if tuple(ident) == destruction_use.POWER else real(policy, snapshot, ident)
        with mock.patch.object(destruction_use, "absorbed_success", side_effect=shown):
            return at(replay(raw, self.saved), turn)

    def test_a_scroll_reads_before_the_teleport(self):
        for turn in (5774198, 5774224):
            row = self.lethal(turn, scrolls=True)
            self.assertEqual(row[3], SURE, row)
            self.assertTrue(row[2].startswith("r"), row)
            self.assertEqual(row[4], battle.RECOVER, row)

    def test_the_absorbed_power_at_100_goes_first(self):
        for scrolls in (False, True):
            row = self.lethal(LISTED_LETHAL, scrolls=scrolls, success=100)
            self.assertEqual((row[2], row[3]), ("mA3", SURE + ":absorbed-power"), row)

    def test_the_absorbed_power_below_100_with_a_scroll_reads_the_scroll(self):
        row = self.lethal(LISTED_LETHAL, scrolls=True)
        self.assertEqual(row[3], SURE, row)
        self.assertTrue(row[2].startswith("r"), row)

    def test_a_scroll_not_readable_is_not_read(self):
        for status in ({"blind": True}, {"confused": True}, {"stunned": True}):
            row = self.lethal(LISTED_LETHAL, scrolls=True, **status)
            self.assertFalse((row[3] or "").startswith(SURE), (status, row))

    def test_the_target_inside_the_circle_keeps_the_teleport(self):
        row = self.lethal(TARGET_INSIDE, scrolls=True, success=100)
        self.assertEqual(row[3], battle.TELEPORT_REASON, row)
        self.assertEqual(row[6], (14, 2), row)



class N1b460FinaleTargetOutsideCircle1219RecordedTest(unittest.TestCase):
    """Owner 2026-11-20 「対象が破壊範囲内にいないとき」 and 2026-12-19 「標的が破壊の円の外にいて」: the
    escape's blast asks the target outside the circle (destruction_use ``WORST_RADIUS`` 17), not
    the target unseen.  Shown at 6, 14 and 17 (5774227, 5774258, 5774293) the teleport stays as
    live (the first class's tests); shown at 19 the blast fires."""

    @classmethod
    def setUpClass(cls):
        cls.saved = header()
        cls.raw = finale_416.boards(FIXTURE)

    def moved(self, turn, *, scrolls=False):
        raw = with_target_at([row for row in self.raw if row["turn"] == turn], FAR[turn])
        if scrolls:
            raw = with_scrolls(raw)
        rows = replay(raw, self.saved)
        self.assertEqual(at(rows, turn)[6], FAR[turn])
        return at(rows, turn)

    def test_off_the_lethal_board_any_usable_means_blasts(self):
        row = self.moved(TARGET_NEAR)
        self.assertEqual((row[2], row[3]), ("mA3", ESCAPE + ":absorbed-power"), row)

    def test_on_the_lethal_board_only_a_sure_means_blasts(self):
        self.assertEqual(self.moved(TARGET_INSIDE)[3], battle.TELEPORT_REASON)
        row = self.moved(TARGET_INSIDE, scrolls=True)
        self.assertEqual(row[3], SURE, row)


if __name__ == "__main__":
    unittest.main()
