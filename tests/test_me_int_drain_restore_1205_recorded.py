"""n1-d life-001 (2026-12-05): a Magic-Eater went back to Angband 30F with the INT drained.

The chain (Zombie Magic-Eater Lv31, HP 503, build bot-5cb8dbfd4):

 * 2131635-2131661 (Angband 30F): a マインド・フレイヤー's gaze drained the INT 12 -> 6 (stat index
   9 -> 3).  At index 3 adj_mag_fail is 99 (player-status-table.cpp), so every absorbed power was
   at the cap of 95% failure (cmd-item/cmd-magiceat.cpp:482-496): the attack wands, the absorbed
   Teleportation and Teleport Away, and *Destruction*.
 * Town visit 2 (2139543-2141060, this fixture): the Alchemist's page (2139580) and the Black
   Market's (2141029) showed no 知能復活の薬; the visit read the Recall (``town:recall-to-angband``,
   2141039) and the character landed on 30F (2141371) with the INT still drained.  The towns 0
   to 3 had been visited; a drained stat was no departure leaf, so nothing started the
   cross-town trip (cross-town shopping already listed ``stat-restore:int``).

Now (casting_stat_drain): the departure leaf ``casting_stat_restored`` holds the departure while the
drained INT leaves the absorbed offence or escape below me_capability.RELIABLE_MIN_SUCCESS that the
undrained INT would reach; its rescues are the untried suppliers and the cross-town trip.  In the
dungeon, the same answer with no Restore Intelligence carried starts the ordinary return, unless the
town was left in that state less than the shops' restock interval ago.

Recorded: tests/fixtures/me-int-drain-restore-1205 (tests/extract_me_int_drain_restore_1205_fixture.py):
every town board (the player and store boards) of visit 2 and its recorded decisions; the policy is
the same process's town-arrival checkpoint already frozen as
tests/fixtures/n1d-001-detect-recast-1205/policy.pkl.xz, whose 30F boards the dungeon cases read.

DECLARED CONSTRUCTED:
 * ``TownVisitTest`` decides the recorded boards in order from the arrival checkpoint; the decisions
   differ from the recording, so the boards are not the game's answers to them (each board is what
   the game showed at that turn).  Only the board of the recorded Recall read (2141039) is asserted
   on, and the boards before it are checked against the departure contract.
 * ``DungeonReturnTest`` sets ``casting_stat_drain.LEFT_UNRESTORED`` (none: a town left in another
   state; one restock interval old) and adds one aware 知能復活の薬 to the recorded landing board's
   pack (the slots relettered).
 * ``CastSiteTest`` rewrites every displayed row to 5% failure (as test_n1d_001_detect_recast_1205's
   ``RestoredIntTest`` does).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import ast
import copy
import json
import lzma
import unittest
from pathlib import Path

import test_n1d_001_detect_recast_1205_recorded as floor_case
from hengbot import (casting_stat_drain, departure_leaf_classes, me_absorbed_substitutes, me_capability,
                     me_power_success)
from hengbot.latch_onset_capture import restore_checkpoint_bytes
from hengbot.model import (STORE_ALCHEMIST, STORE_BLACK, SV_POTION_RESTORE_INT, SV_STAFF_DETECT_EVIL, TVAL_POTION,
                           parse_snapshot)
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "me-int-drain-restore-1205"
POLICY = Path(__file__).with_name("fixtures") / "n1d-001-detect-recast-1205" / "policy.pkl.xz"
CASE = json.loads(lzma.decompress((FIXTURE / "boards.json.xz").read_bytes()).decode("utf-8", "surrogateescape"))
RECALL_READ_TURN = 2141039
ALCHEMIST_PAGE_TURN = 2139580
BLACK_MARKET_PAGE_TURN = 2141029
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"


def _arrival() -> HengbotPolicy:
    return restore_checkpoint_bytes(HengbotPolicy, lzma.decompress(POLICY.read_bytes()))


def _decide(deciding, raw):
    snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
    key = str(deciding.choose_key(snapshot))
    deciding.confirm_key_posted(key)
    return snapshot, key, deciding.last_reason


def _departs(reason) -> bool:
    """A decision that leaves the town for the dungeon (the Recall, a walk-in)."""
    return (reason or "").startswith(("town:recall-to-", "descend", "town:descend", "town:repetition-depart"))


def _page(turn, store_type):
    raw = next(raw for raw in CASE["boards"] if raw["turn"] == turn and raw.get("store")
               and raw["store"].get("store_type") == store_type)
    return raw["store"]


class TheRecordingTest(unittest.TestCase):

    def test_the_visit_read_the_recall_with_the_int_drained(self):
        recorded = {row["turn"]: row["reason"] for row in CASE["recorded"]}
        self.assertEqual(recorded[RECALL_READ_TURN], "town:recall-to-angband")
        raw = next(raw for raw in CASE["boards"] if raw["turn"] == RECALL_READ_TURN)
        intelligence = raw["player"]["stats"]["int"]
        self.assertEqual((intelligence["index"], intelligence["use"], intelligence["top"], intelligence["drained"]),
                         (3, 6, 12, True))
        self.assertEqual(sorted(raw["progress"]["visited_town_ids"]), [0, 1, 2, 3])

    def test_no_supplier_page_of_the_visit_had_restore_intelligence(self):
        for turn, store_type in ((ALCHEMIST_PAGE_TURN, STORE_ALCHEMIST), (BLACK_MARKET_PAGE_TURN, STORE_BLACK)):
            items = _page(turn, store_type)["items"]
            self.assertTrue(items, (turn, store_type))
            self.assertFalse([item for item in items
                              if item.get("tval") == TVAL_POTION and item.get("sval") == SV_POTION_RESTORE_INT],
                             (turn, store_type))

    def test_every_absorbed_power_read_five_percent_and_the_undrained_int_reaches_the_line(self):
        """The game's rates at the INT index 3 and at the undrained 12 (index 9)."""
        deciding = floor_case._policy()
        snapshot = parse_snapshot(floor_case.board_at(floor_case.LANDING, floor_case.LANDED_TURN),
                                  deciding._monrace_knowledge)
        player = snapshot.player
        undrained = casting_stat_drain._undrained_index(player)
        self.assertEqual(undrained, 9)
        flags = me_power_success.worn_flags(snapshot)
        rates = {}
        for category, rows in casting_stat_drain._held(deciding).items():
            for kind, level, row in rows:
                now = me_power_success.success_percent(deciding, snapshot, kind, level, row=row, stun=0)
                then = 100 - me_power_success.fail_percent_at_index(
                    kind, level, player.level, undrained, personality_id=player.personality_id, flags=flags)
                rates.setdefault(category, []).append((level, now, then))
        self.assertEqual(sorted(rates["escape"]), [(20, 5, 88), (20, 5, 88), (50, 5, 57)])
        self.assertTrue(rates["attack"])
        self.assertEqual({(now, then) for _level, now, then in rates["attack"]}, {(5, 88)})
        self.assertTrue(casting_stat_drain.unreliable(deciding, snapshot))


class TownVisitTest(unittest.TestCase):
    """Visit 2 decided from its arrival checkpoint."""

    @classmethod
    def setUpClass(cls):
        deciding = _arrival()
        cls.decided = []
        for raw in CASE["boards"]:
            if raw["turn"] > RECALL_READ_TURN:
                break
            snapshot, key, reason = _decide(deciding, raw)
            cls.decided.append((raw["turn"], key, reason, casting_stat_drain.unreliable(deciding, snapshot),
                                casting_stat_drain.LEAF in departure_leaf_classes.waived_for_visit(deciding)))

    def test_the_recall_board_starts_the_cross_town_trip(self):
        at_read = [(key, reason) for turn, key, reason, _unreliable, _waived in self.decided
                   if turn == RECALL_READ_TURN]
        self.assertTrue(at_read)
        for key, reason in at_read:
            self.assertTrue(reason.startswith("town:cross-town-shopping:"), (key, reason))

    def test_the_departure_contract(self):
        """Never a departure while the drained INT leaves the powers unreliable, unless the town
        end recorded the leaf waived (no supplier, no town left to try)."""
        for turn, key, reason, unreliable, waived in self.decided:
            self.assertFalse(_departs(reason) and unreliable and not waived, (turn, key, reason))


class DungeonReturnTest(unittest.TestCase):
    """The recorded 30F landing (2141371) after the visit that departed drained."""

    @staticmethod
    def decide(left="recorded", potion=False):
        deciding = floor_case._policy()
        if left != "recorded":
            setattr(deciding, casting_stat_drain.LEFT_UNRESTORED, left)
        raw = floor_case.board_at(floor_case.LANDING, floor_case.LANDED_TURN)
        if potion:
            item = copy.deepcopy(raw["inventory"][0])
            item.update(name="知能復活の薬", tval=TVAL_POTION, sval=SV_POTION_RESTORE_INT, count=1,
                        charges=0, pval=0, known_flags=[])
            raw["inventory"].insert(3, item)
            for index, row in enumerate(raw["inventory"]):
                row["slot"] = chr(ord("a") + index)
        _snapshot, key, reason = floor_case.decide(deciding, raw)
        return deciding, key, reason

    def test_the_town_left_drained_waits_for_the_restock(self):
        deciding, key, reason = self.decide()
        self.assertEqual(getattr(deciding, casting_stat_drain.LEFT_UNRESTORED), {"turn": 2141060})
        self.assertEqual((key, reason), ("7", "explore"))

    def test_otherwise_the_ordinary_return_starts(self):
        for left in (None, {"turn": floor_case.LANDED_TURN - 10000}):
            deciding, key, reason = self.decide(left)
            self.assertEqual((key, reason), ("rf", "return:recall"), left)
            self.assertEqual(deciding._last_return_trigger, casting_stat_drain.RETURN_TRIGGER)

    def test_a_carried_potion_is_quaffed(self):
        _deciding, key, reason = self.decide(None, potion=True)
        self.assertEqual((key, reason), ("qd", "restore:quaff-int"))


class CastSiteTest(unittest.TestCase):
    """The non-targeted absorbed casts read me_powers ``settles`` (one answer)."""

    def test_cast_key_refuses_an_unreliable_utility_power(self):
        drained = floor_case._policy()
        restored = floor_case.RestoredIntTest.restored()
        raw = floor_case.board_at(floor_case.LANDING, floor_case.LANDED_TURN)
        held = [ident for ident in me_absorbed_substitutes.DETECTION
                if me_capability.observed_row(drained, *ident) is not None]
        self.assertEqual(held, [("staff", SV_STAFF_DETECT_EVIL)])
        for ident in held:
            power = me_absorbed_substitutes.POWERS[ident]
            for deciding, expected in ((drained, False), (restored, True)):
                snapshot = parse_snapshot(copy.deepcopy(raw), deciding._monrace_knowledge)
                key = me_absorbed_substitutes.cast_key(deciding, snapshot, power)
                self.assertEqual(key is not None, expected, (ident, key))

    def test_every_cast_key_composer_is_classified(self):
        """An ``m`` + kind + power key is composed only at the sites below; a new one is classified
        here (what answers its success) before it is added."""
        letters = {"KIND_LETTER", "POWER_LETTER", "encode_letter"}
        found = set()

        def names(node):
            return ({n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                    | {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)})

        def visit(path, node, owner):
            for child in ast.iter_child_nodes(node):
                inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else owner
                if isinstance(child, ast.BinOp) and isinstance(child.op, ast.Add):
                    left = child.left
                    while isinstance(left, ast.BinOp):
                        left = left.left
                    if (isinstance(left, ast.Constant) and isinstance(left.value, str)
                            and left.value[:1] == "m" and len(left.value) <= 2 and names(child) & letters):
                        found.add((path.name, inner))
                visit(path, child, inner)

        for path in sorted(SRC.glob("*.py")):
            visit(path, ast.parse(path.read_text(encoding="utf-8")), "<module>")
        self.assertEqual(found, {
            # The arena's heal and Speed: a recovery and the Speed keep their own gates.
            ("arena.py", "_power_key"),
            # Targeted attacks, scored with their success (me_device_attacks.scored).
            ("me_device_attacks.py", "_prefix"),
            # Power.key: read by me_powers.power_key (``settles``) and
            # me_absorbed_substitutes.cast_key (``settles`` for a utility row).
            ("me_powers.py", "key"),
            # The absorbed Identify: identify_power_reliable, the same RELIABLE_MIN_SUCCESS line.
            ("me_staff_sequence.py", "<module>"),
            ("me_staff_sequence.py", "power_key"),
        })

    def test_power_key_is_read_only_through_the_two_answers(self):
        readers = set()
        for path in sorted(SRC.glob("*.py")):
            if path.name == "me_powers.py":
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if (isinstance(node, ast.Attribute) and node.attr == "key" and isinstance(node.value, ast.Name)
                        and node.value.id == "power"):
                    readers.add(path.name)
        self.assertEqual(readers, {"me_absorbed_substitutes.py"})


if __name__ == "__main__":
    unittest.main()
