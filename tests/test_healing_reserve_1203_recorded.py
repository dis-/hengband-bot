"""The Healing-family potions: the cheaper means first always, and the reserve a gate ahead counts
not drunk by an ordinary heal or cure while the stock owned is at or below the count
(healing_reserve, supervisor 2026-12-03).

Owner 2026-12-03 (verbatim): 「n1-cのプレイタイムを考えると体力回復の在庫がないのは解決するべき問題で
ある」.  n1-c life-228 (zombie Magic-Eater Lv50, Angband 82-95F, 1-3 of the finale's 30 Healing
owned, build bot-7f5381c42 era) drank its Healing on these boards with the absorbed staff of Healing
(12/12, 86%), the rod of Healing (97%) and the absorbed Cure Light Wounds unused and no instant
death:

  84F 41354660  HP 569/990, none in view item:heal                (the low-HP walk gate)  before the
  87F 41403555  HP 655/990, none in view item:heal                                        95F
  86F 41406288  blind                    item:cure-status-healing (own *Destruction*)     preparation
  82F 41708307  HP 663/990               item:heal
  95F 42020309  HP 687/990, 8 in view    item:heal                (the emergency ladder's heal-first)
  93F 42033493  HP 430/915, blind        item:cure-status-healing
  89F 42173771  HP 616/990, blind        item:cure-status-healing
  94F 42302160  HP 615/953, blind        item:cure-status-healing

Each now casts the absorbed Healing (``reserve:absorbed-heal``, rule (a)).  Without an absorbed
Healing the 50F+ reserve (rule (b)) still keeps the potion before the preparation: 84F 41354660
reads Recall, 82F 41708307 casts the absorbed *Destruction*.

Recorded: tests/fixtures/n1c-228-healing-reserve-1203 (tests/extract_n1c_228_healing_reserve_1203_fixture.py).

DECLARED CONSTRUCTED: each quaff is replayed from a fresh production policy primed with the first
of the last six boards on its floor, each decision completed with the live key (the boards are
live's); the revert patches ``healing_reserve.prefer_cheaper`` to False (both rules off: the rules
before the reserve), or for rule (b) alone ``withheld`` to False with no absorbed Healing.
The property tests below are constructed.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import itertools
import json
import lzma
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import mock

from hengbot import healing_reserve
from hengbot.model import (
    SV_POTION_CURE_CRITICAL,
    SV_POTION_HEALING,
    SV_POTION_STAR_HEALING,
    TVAL_POTION,
    parse_snapshot,
)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-228-healing-reserve-1203"
SRC = Path(__file__).resolve().parents[1] / "src" / "hengbot"
BEFORE_PREPARATION = (41354660, 41403555, 41406288, 41708307)
PREPARING = (42020309, 42033493, 42173771, 42302160)
QUAFFS = BEFORE_PREPARATION + PREPARING
WINDOW = 6
LIVE_REASONS = ("item:heal", "item:cure-status-healing")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class HealingReserve1203RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, quaff, *, revert=False, patches=()):
        """(reason, key) of the quaff board; ``patches`` (name, value) of healing_reserve."""
        level = next(board for board in self.boards if board["turn"] == quaff)["floor"]["level"]
        boards = [board for board in self.boards if board["turn"] <= quaff][-WINDOW:]
        boards = [board for board in boards if board["floor"]["level"] == level]
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with contextlib.ExitStack() as stack:
            if revert:
                patches = (*patches, ("prefer_cheaper", lambda *args, **kwargs: False))
            for name, value in patches:
                stack.enter_context(mock.patch.object(healing_reserve, name, value))
            policy = _policy(Path(directory.name), self.monrace)
            start = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(rows)) for kind, (_turn, rows) in self.lists.items()}
            previous = None
            for count, raw in enumerate(boards):
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with contextlib.redirect_stdout(io.StringIO()):
                    key = policy.choose_key(board)
                if raw["turn"] == quaff:
                    return policy.last_reason, key
                live_reason, live_key = self.live[raw["turn"]]
                previous = live_reason if live_key else None
                if live_key:
                    policy.confirm_key_posted(live_key)
        raise AssertionError("quaff board not reached")

    def test_the_record(self):
        for quaff in QUAFFS:
            reason, key = self.live[quaff]
            self.assertIn(reason, LIVE_REASONS)
            self.assertTrue(key.startswith("q"))

    def assert_absorbed(self, quaff):
        reason, key = self.replay(quaff)
        self.assertTrue(reason.startswith(healing_reserve.ABSORBED_HEAL_REASON), reason)
        self.assertTrue(key.startswith("m"), key)
        self.assertEqual(self.replay(quaff, revert=True), self.live[quaff])

    def test_the_low_hp_walk_heal_casts_the_absorbed_healing_before_the_preparation(self):
        for quaff in (41354660, 41403555, 41708307):
            with self.subTest(quaff=quaff):
                self.assert_absorbed(quaff)

    def test_emergency_heal_first_casts_the_absorbed_healing(self):
        self.assert_absorbed(42020309)

    def test_blindness_cure_casts_the_absorbed_healing(self):
        for quaff in (41406288, 42033493, 42173771, 42302160):
            with self.subTest(quaff=quaff):
                self.assert_absorbed(quaff)

    def test_the_50f_reserve_keeps_the_potion_without_an_absorbed_healing(self):
        """Rule (b) before the 95F preparation (the 50F+ floor): no absorbed Healing castable, the
        walk gate's heal goes on as without a potion; with ``withheld`` off it drinks as live.

        41354660 read the Recall until 2026-12-27.  Its window's first board (41354621: hounds sensed
        only, no damage predicted) lets the planned walk go on since (DECISIONS 2026-12-27, n1-d
        life-025), so the *Destruction* and the Recall that take turns after it fall one board later."""
        none = ("absorbed_heal_key", lambda *args, **kwargs: None)
        for quaff, answer in ((41354660, "mA3"), (41708307, "mA3")):
            with self.subTest(quaff=quaff):
                self.assertEqual(self.replay(quaff, patches=(none,))[1], answer)
                self.assertEqual(self.replay(quaff, patches=(none, ("withheld", lambda *args, **kwargs: False))),
                                 self.live[quaff])


HEALING = SimpleNamespace(tval=TVAL_POTION, sval=SV_POTION_HEALING, aware=True)
STAR = SimpleNamespace(tval=TVAL_POTION, sval=SV_POTION_STAR_HEALING, aware=True)
CCW = SimpleNamespace(tval=TVAL_POTION, sval=SV_POTION_CURE_CRITICAL, aware=True)


class HealingReservePropertyTest(unittest.TestCase):
    """CONSTRUCTED: ``answer`` is the one call: ``prefer_cheaper`` (rule (a)), then ``withheld``
    (rule (b), read from ``gate`` and ``owned``)."""

    def withheld(self, item, *, gate, owned, instant, quest):
        with mock.patch.object(healing_reserve, "gate", return_value=gate), \
                mock.patch.object(healing_reserve, "owned", return_value=owned), \
                mock.patch.object(healing_reserve, "_on_quest_floor", return_value=quest), \
                mock.patch("hengbot.threat_tiers.instant_death",
                           return_value=SimpleNamespace(holds=instant)):
            return healing_reserve.withheld(mock.Mock(), mock.Mock(), item)

    def test_a_short_reserve_is_withheld_unless_the_instant_death_holds(self):
        for item, gate, owned, instant, quest in itertools.product(
                (HEALING, STAR), (0, 10, 15, 30), (0, 1, 10, 15, 29, 30, 31), (False, True), (False, True)):
            with self.subTest(item=item.sval, gate=gate, owned=owned, instant=instant, quest=quest):
                self.assertEqual(
                    self.withheld(item, gate=gate, owned=owned, instant=instant, quest=quest),
                    gate > 0 and owned <= gate and not instant and not quest)

    def test_other_kinds_and_unaware_ones_are_not_the_reserve(self):
        unaware = SimpleNamespace(tval=TVAL_POTION, sval=SV_POTION_HEALING, aware=False)
        for item in (CCW, unaware, None):
            self.assertFalse(self.withheld(item, gate=30, owned=0, instant=False, quest=False))

    def test_the_cheaper_means_are_asked_first_at_any_depth(self):
        """Rule (a): no count -- a Healing-family unit, off a quest floor, no instant death."""
        for item, instant, quest in itertools.product((HEALING, STAR, CCW, None), (False, True), (False, True)):
            with self.subTest(item=getattr(item, "sval", None), instant=instant, quest=quest),                     mock.patch.object(healing_reserve, "_on_quest_floor", return_value=quest),                     mock.patch("hengbot.threat_tiers.instant_death",
                               return_value=SimpleNamespace(holds=instant)):
                self.assertEqual(healing_reserve.prefer_cheaper(mock.Mock(), mock.Mock(), item),
                                 item in (HEALING, STAR) and not instant and not quest)

    def test_the_answer_casts_first_then_keeps_the_reserve(self):
        for cheaper, cast, held in itertools.product((False, True), (None, "mAs"), (False, True)):
            with self.subTest(cheaper=cheaper, cast=cast, held=held),                     mock.patch.object(healing_reserve, "prefer_cheaper", return_value=cheaper),                     mock.patch.object(healing_reserve, "absorbed_heal_key", return_value=cast),                     mock.patch.object(healing_reserve, "withheld", return_value=held):
                expected = ((None, HEALING) if not cheaper else (cast, None) if cast
                            else (None, None if held else HEALING))
                self.assertEqual(healing_reserve.answer(mock.Mock(), mock.Mock(), HEALING), expected)

    def test_the_gate_is_the_finale_at_50f_or_preparing_until_won_and_the_quests_heal_line(self):
        kind = (TVAL_POTION, SV_POTION_HEALING)
        finale = healing_reserve.angband_finale
        for me, won, preparing, town, depth, quest in itertools.product(
                (False, True), (False, True), (False, True), (False, True), (30, 49, 50, 84), (0, 10, 40)):
            snapshot = SimpleNamespace(in_town=town, dungeon_level=depth, floor_key=(1, depth, 0))
            with self.subTest(me=me, won=won, preparing=preparing, town=town, depth=depth, quest=quest),                     mock.patch.object(healing_reserve.finale_style, "device", return_value=me),                     mock.patch.object(healing_reserve, "finale_won", return_value=won),                     mock.patch.object(finale, "preparing", return_value=preparing),                     mock.patch.object(finale, "covered_counts", return_value={kind: 30}),                     mock.patch.object(healing_reserve, "_quest_gate", return_value=quest):
                reserve = me and not won and (preparing or (not town and depth >= 50))
                self.assertEqual(healing_reserve.gate(mock.Mock(), snapshot, kind),
                                 max(30 if reserve else 0, quest))

    def test_the_black_market_ranks_the_shortest_finale_supply_first(self):
        """life-228's 14:38 arrival: 1 of the 30 Healing and 68 of the 84 Restore Mana owned (the
        pack's count was 1 and 0, which put the Restore Mana first)."""
        finale = healing_reserve.angband_finale
        healing, mana = finale.HEALING, finale.RESTORE_MANA
        owned = {healing: 1, mana: 68}
        with mock.patch.object(finale, "preparing", return_value=True), \
                mock.patch.object(finale, "restore_mana_carry", return_value=84), \
                mock.patch.object(finale, "owned", side_effect=lambda _p, _s, kind: owned.get(kind, 0)):
            shares = {kind: finale.owned_share(mock.Mock(), mock.Mock(), kind) for kind in owned}
            self.assertLess(shares[healing], shares[mana])
            self.assertEqual(finale.owned_share(mock.Mock(), mock.Mock(), (TVAL_POTION, SV_POTION_CURE_CRITICAL)), 1.0)
        with mock.patch.object(finale, "preparing", return_value=False):
            self.assertEqual(finale.owned_share(mock.Mock(), mock.Mock(), healing), 1.0)

    def test_every_ordinary_healing_quaff_asks_the_reserve(self):
        """Machine check: each rule that drinks a heal potion as ``item:heal`` asks ``answer``
        (or the reserve's flag) in the lines that choose the potion, and the status cure asks it."""
        sites = 0
        for name in ("policy.py", "policy_combat.py", "status_cure.py"):
            lines = (SRC / name).read_text(encoding="utf-8").splitlines()
            for number, line in enumerate(lines):
                if re.search(r'last_reason = "item:heal"', line):
                    sites += 1
                    before = "\n".join(lines[max(0, number - 14):number])
                    self.assertIn("healing_reserve", before, f"{name}:{number + 1}")
        self.assertGreaterEqual(sites, 6)
        source = (SRC / "status_cure.py").read_text(encoding="utf-8")
        body = source[source.index("def status_cure_key("):source.index("def ", source.index("def status_cure_key(") + 4)]
        self.assertIn("healing_reserve.prefer_cheaper", body)
        self.assertIn("healing_reserve.withheld", body)


if __name__ == "__main__":
    unittest.main()
