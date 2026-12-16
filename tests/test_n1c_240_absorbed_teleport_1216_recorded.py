"""n1-c life-240: the sighted Magic-Eater casts its absorbed Teleportation where a rung would read
the Teleportation scroll it no longer has (coordinator 2026-12-16, relocation_means).

Recorded (tests/extract_n1c_240_absorbed_teleport_1216_fixture.py,
``n1c-240-absorbed-teleport-1216``): n1-c life-240 (Zombie Magic-Eater, class 16, Lv33, HP 518,
speed +2), Angband 48F, 2026-12-16 21:17:12-15, decisions 20327-20341.  ``sensed-t1:teleport``
read the last two Scrolls of Teleportation (1865880, 1865889); the second landed at (60,39) among
about 19 hostiles.  With no scroll left the live answers were Teleport Away (1865899, 1865923,
1865942, 1865952, 1865961), a Detect Evil, a heal (1865913) and a Heroism potion (1865933); the
character died after 1865961.  The death dump lists the absorbed Staff of Teleportation at 8
(``テレポート ( 8)``) and no decision of the life's logs cast it.

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``): the boards carry none and the capture's
  policy-state.json holds no list.  Two rows are built from the death dump: the staff's
  テレポート at 8 of 8 (no cast of it in the life's logs) and the wand's テレポート・アウェイ at
  37 of 37, each with the success the game's formula gives on the board
  (me_power_success.success_percent at the BaseitemDefinitions level).  ``_me_staff_sequence``'s
  absorption record is the capture's policy-state.json;
* the skill experience is primed as tests/test_teleport_follower_pack_1112_recorded.py does;
* the 即死 test gives the landing board one Teleportation scroll back; the 50F+ test sets the
  recorded first-read board's depth to 55 and puts its hostiles to sleep (off the 即死 board).
  (a), (b), (c) and the character without the power run on the recorded boards unchanged.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import unittest
from pathlib import Path

from hengbot import deep_teleport, me_absorbed_substitutes, me_power_success, me_staff_sequence
from hengbot.dungeon_knowledge import load_dungeon_knowledge
from hengbot.model import SV_SCROLL_TELEPORT, TVAL_SCROLL, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy
from tests.support.recorded import EDIT, skill

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-240-absorbed-teleport-1216" / "boards.json.xz"
# The capture's policy-state.json, _me_staff_sequence.absorbed.
ABSORBED = {"staff:10": 48, "staff:12": 39, "staff:13": 23, "staff:15": 14, "staff:22": 8,
            "staff:5": 49, "staff:8": 50, "staff:9": 16, "wand:20": 8, "wand:27": 5, "wand:3": 12,
            "wand:6": 12}
FIRST_READ = 1865880       # decision 20332: sensed-t1:teleport, rf
SECOND_READ = 1865889      # decision 20333: sensed-t1:teleport, rf (the last scroll)
LANDED = (1865899, 1865913, 1865923, 1865933, 1865942, 1865952, 1865961)   # decisions 20334-20341
TELEPORTATION_LEVEL = 20   # BaseitemDefinitions: Staff of Teleportation
TELEPORT_AWAY_LEVEL = 20   # BaseitemDefinitions: Wand of Teleport Other
CAST = me_absorbed_substitutes.POWERS[me_absorbed_substitutes.TELEPORTATION].key


def _lists(policy, snapshot, *, teleportation=True):
    rows = {"staff": [], "wand": []}
    if teleportation:
        rows["staff"].append(_row(policy, snapshot, "staff", "テレポート", 8, TELEPORTATION_LEVEL))
    rows["wand"].append(_row(policy, snapshot, "wand", "テレポート・アウェイ", 37, TELEPORT_AWAY_LEVEL))
    return {kind: (snapshot.turn, tuple(found)) for kind, found in rows.items() if found}


def _row(policy, snapshot, kind, name, count, level):
    success = me_power_success.success_percent(policy, snapshot, kind, level, stun=0)
    return {"name": name, "fail": 100 - success, "success": success, "current": count, "max": count}


class AbsorbedTeleport240Test(unittest.TestCase):
    payload = None

    @classmethod
    def setUpClass(cls):
        if cls.payload is None:
            cls.payload = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))
        cls.races = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.dungeons = load_dungeon_knowledge(EDIT / "DungeonDefinitions.jsonc")
        cls.live = {row["turn"]: row for row in cls.payload["decisions"]}

    def replay(self, until, change=None, *, teleportation=True):
        """Every recorded board up to game turn ``until`` (``change`` applied to the last), one
        fresh policy; (key, reason, snapshot, policy) of the last."""
        boards = [raw for raw in self.payload["boards"] if raw["turn"] <= until]
        policy = HengbotPolicy(monrace_knowledge=dict(self.races), dungeon_knowledge=dict(self.dungeons))
        policy.prime(parse_snapshot(copy.deepcopy(boards[0]), self.races))
        me_staff_sequence.state(policy).absorbed = dict(ABSORBED)
        answer = None
        for raw in boards:
            raw = copy.deepcopy(raw)
            if change is not None and raw["turn"] == until:
                change(raw)
            skill(policy, raw)
            snapshot = parse_snapshot(copy.deepcopy(raw), self.races)
            policy._me_device_lists = _lists(policy, snapshot, teleportation=teleportation)
            key = policy.choose_key(snapshot)
            if key:
                policy.confirm_key_posted(key)
            answer = (str(key), policy.last_reason, snapshot, policy)
        return answer

    # the record ---------------------------------------------------------------------------
    def test_the_record(self):
        self.assertEqual(self.live[FIRST_READ]["reason"], "sensed-t1:teleport")
        self.assertEqual(self.live[SECOND_READ]["key"], "rf")
        landing = next(raw for raw in self.payload["boards"] if raw["turn"] == LANDED[0])
        board = parse_snapshot(copy.deepcopy(landing), self.races)
        self.assertEqual(board.dungeon_level, 48)
        self.assertEqual(board.player.class_id, 16)
        self.assertFalse(any(item.is_teleport_scroll for item in board.inventory))
        self.assertGreaterEqual(sum(monster.hostile for monster in (*board.visible_monsters, *board.detected_monsters)), 15)
        self.assertTrue(all("teleport-away" in self.live[turn]["reason"] or turn in (1865907, 1865913, 1865933)
                            for turn in LANDED))

    # (a) and (c): the recorded landing boards ----------------------------------------------
    def test_landing_casts_the_absorbed_teleportation(self):
        """On the landing board (decision 20334, no Teleportation scroll left, about 19 hostiles,
        predicted lethal) the leave casts the absorbed Teleportation before any Teleport Away or
        heal.  Unfixed: ``me-power:unbeatable-in-range:teleport-away`` (``mBd@63,37``)."""
        key, reason, _snapshot, _policy = self.replay(LANDED[0])
        self.assertEqual(key, CAST, reason)
        self.assertTrue(reason.endswith(me_absorbed_substitutes.CAST_SUFFIX), reason)

    def test_without_the_power_the_landing_is_unchanged(self):
        """A character without the absorbed Teleportation answers the landing as live did."""
        key, reason, _snapshot, _policy = self.replay(LANDED[0], teleportation=False)
        self.assertEqual(reason, self.live[LANDED[0]]["reason"])
        self.assertTrue(key.startswith("mBd"), key)

    # (b) ----------------------------------------------------------------------------------
    def test_calm_departure_casts_before_the_scroll(self):
        """The two recorded sensed-T1 reads (decisions 20332, 20333): no awake hostile could hurt
        the player before its next turn, so the reliable absorbed power is cast and the scroll is
        kept.  Unfixed: ``rf`` (the scroll) on both."""
        from hengbot import relocation_means
        for turn in (FIRST_READ, SECOND_READ):
            key, reason, snapshot, policy = self.replay(turn)
            self.assertFalse(relocation_means.departure_urgent(policy, snapshot), turn)
            self.assertTrue(relocation_means.absorbed_reliable(policy, snapshot), turn)
            self.assertEqual((key, reason), (CAST, "sensed-t1:teleport" + me_absorbed_substitutes.CAST_SUFFIX), turn)
            self.assertTrue(any(item.is_teleport_scroll for item in snapshot.inventory), turn)

    # 即死: the scroll first ------------------------------------------------------------------
    def test_instant_death_reads_the_scroll_first(self):
        """The landing board with one Teleportation scroll given back: urgent (predicted lethal), the
        scroll is read before the absorbed power (owner 2026-11-08: the surer means first)."""
        from hengbot import relocation_means

        # The Teleportation stack of the recorded second-read board, one scroll of it.
        second = next(raw for raw in self.payload["boards"] if raw["turn"] == SECOND_READ)
        carried = next(item for item in second["inventory"]
                       if item["tval"] == TVAL_SCROLL and item["sval"] == SV_SCROLL_TELEPORT)

        def scroll(raw):
            last = max(item["slot"] for item in raw["inventory"])
            raw["inventory"].append({**copy.deepcopy(carried), "count": 1, "slot": chr(ord(last) + 1)})

        key, reason, snapshot, policy = self.replay(LANDED[0], scroll)
        self.assertTrue(relocation_means.departure_urgent(policy, snapshot))
        self.assertEqual(reason, "emergency:teleport")
        self.assertTrue(key.startswith("r"), key)

    # 50F+ ---------------------------------------------------------------------------------
    def test_deep_rule_refuses_the_cast_as_the_scroll(self):
        """The first-read board at 55F with every hostile asleep (off the 即死 board): the 50F+ rule
        refuses the self-teleport, and the absorbed power is not cast in its place either."""
        from hengbot import relocation_means

        def deep_and_calm(raw):
            # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the depth set to 55 and the hostiles put to sleep (module docstring)
            raw["floor"]["level"] = 55
            for monster in (*raw.get("visible_monsters", ()), *raw.get("detected_monsters", ())):
                monster["asleep"] = True

        key, reason, snapshot, policy = self.replay(FIRST_READ, deep_and_calm)
        self.assertEqual(snapshot.dungeon_level, 55)
        self.assertFalse(deep_teleport.allows(policy, snapshot))
        self.assertNotEqual(key, CAST, reason)
        power = relocation_means.absorbed_teleportation(policy, snapshot)
        if power is not None:
            self.assertNotEqual(policy._read_key(snapshot, power), CAST)


if __name__ == "__main__":
    unittest.main()
