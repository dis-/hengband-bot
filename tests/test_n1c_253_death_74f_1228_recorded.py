"""The supply fight's plan does not count the Healing the reserve holds back (n1-c life-253, 1228).

Recorded (鉄獄 74F, a Zombie Magic-Eater Lv40, max HP 746, 10 Healing of the finale's 30;
tests/extract_n1c_253_death_74f_1228_fixture.py): 『サウロンのロ』 (race 1286, BA_MANA 292-382) came
into view at 3064535, HP 584.

- 3064535, 3064539: 'ranged:magic-eater-powerful'; 3064543 (HP 549): 'melee' beside it, the absorbed
  *Destruction* at 90% unused; its mana storm; 3064547 (HP 223): the 即死 board's Teleportation, into
  the チロン・ローカスト that killed the character.
- The tier was T2 ("the supplies win") on the strength of four Healing, which the reserve
  (healing_reserve ``withheld``, 2026-12-03) does not let an ordinary fight drink.  Without them no
  supply wins: T1, whose answer was already *Destruction*.

DECLARED CONSTRUCTED: a fresh production policy primed with the capture's first board of the floor,
with the absorbed-power lists and the floor's power uses of the capture's policy state (turn
3063933); each decision is completed with the live key, and the next board carries the live reason as
the completed operation's owner.  The Home's counts are not in the capture (none counted).
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest import mock

from hengbot import healing_reserve, me_powers, threat_tiers
from hengbot.model import (SV_POTION_HEALING, TVAL_POTION, InventoryItem, Position,
                           parse_snapshot)
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1c-253-death-74f-1228"
HEALING = (TVAL_POTION, SV_POTION_HEALING)
SENSED, SIGHTED, FAILED, MELEE = 3064469, 3064535, 3064539, 3064543
# The T1 answers of the rules before this fix: *Destruction*, and the absorbed Teleport Away.
REMOVALS = ("emergency:destruction", "me-power:unbeatable-in-range:")


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


def every_carried(policy, snapshot, sval):
    """The count before the fix: every carried potion, held back or not."""
    return policy._exact_potion_count(snapshot, sval)


class N1c253Death74fRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = json.loads(_xz("live-decisions.json.xz"))
        cls.powers = json.loads(_xz("me-powers.json.xz"))

    def floor_uses(self):
        """The floor's power uses before the first board, as the recorded policy state holds them."""
        recorded = self.powers["_me_power_floor"]
        memory = me_powers.FloorMemory(tuple(recorded["floor"]), recorded["turn"])
        memory.uses = [me_powers.Use(tuple(use["served"]), tuple(use["used"]), use["trigger"],
                                     Position(*use["position"]), use["turn"], use["reason"], use["key"])
                       for use in recorded["uses"]]
        return memory

    def replay(self, last, fixed_from=0):
        """{turn: (reason, key, assessment)} of the capture up to the turn ``last``, the plan as before
        the fix until the turn ``fixed_from`` (so the policy reaches it as the live one did), the policy
        and the board of ``last``."""
        with TemporaryDirectory() as directory:
            policy = _policy(Path(directory), self.monrace)
            start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
            policy.prime(start)
            policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
            policy._me_device_lists = {kind: (start.turn, tuple(dict(row) for row in found))
                                       for kind, (_turn, found) in self.powers["_me_device_lists"].items()}
            setattr(policy, me_powers.MEMORY, self.floor_uses())
            decided, previous = {}, None
            for count, (raw, (_sequence, turn, reason, live_key)) in enumerate(zip(self.boards, self.live)):
                if turn > last:
                    break
                # TEST_FAKERY_LINT_ALLOW: recorded-mutated: only the client's completed-operation fields (the live reason of the board before) are added; the game board is as recorded
                raw = copy.deepcopy(raw)
                if previous is not None:
                    raw["_completed_operation_sequence"] = count
                    raw["_completed_operation_owner"] = previous
                count_as = healing_reserve.drinkable if turn >= fixed_from else every_carried
                board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
                with mock.patch.object(healing_reserve, "drinkable", count_as):
                    with contextlib.redirect_stdout(io.StringIO()):
                        key = policy.choose_key(board)
                    hostiles = threat_tiers.engagement(policy, board)
                    assessed = threat_tiers.assess(policy, board, hostiles) if hostiles else None
                decided[turn] = (policy.last_reason, key, assessed)
                policy.confirm_key_posted(live_key)
                previous = reason
            return decided, policy, board

    def test_the_record(self):
        live = {turn: (reason, key) for _sequence, turn, reason, key in self.live}
        self.assertEqual(live[MELEE], ("melee", "9"))
        self.assertEqual([live[turn] for turn in (SIGHTED, FAILED)],
                         [("ranged:magic-eater-powerful", "UB39")] * 2)

    def test_the_reserve_holds_every_healing(self):
        _decided, policy, board = self.replay(MELEE)
        self.assertEqual(policy._exact_potion_count(board, SV_POTION_HEALING), 10)
        self.assertEqual(healing_reserve.gate(policy, board, HEALING), 30)
        self.assertEqual(healing_reserve.drinkable(policy, board, SV_POTION_HEALING), 0)

    def test_the_unwinnable_unique_is_removed_not_fought(self):
        """Each board reached as live reached it: T1, answered by its existing removals."""
        for turn in (SENSED, SIGHTED, FAILED, MELEE):
            decided, _policy_after, _board = self.replay(turn, fixed_from=turn)
            reason, key, assessed = decided[turn]
            with self.subTest(turn=turn, action=(reason, key)):
                self.assertTrue(reason.startswith(REMOVALS), (reason, key))
                if turn != SENSED:  # the sensed one is read from contact, not by the engagement
                    self.assertEqual(assessed.tier, threat_tiers.T1)

    def test_revert_fights_on(self):
        decided, _policy_after, _board = self.replay(MELEE, fixed_from=MELEE + 1)
        live = {turn: (reason, key) for _sequence, turn, reason, key in self.live}
        self.assertFalse(decided[SENSED][0].startswith(REMOVALS), decided[SENSED][:2])
        for turn in (SIGHTED, FAILED, MELEE):
            with self.subTest(turn=turn):
                self.assertEqual(decided[turn][:2], live[turn])
                self.assertEqual(decided[turn][2].tier, threat_tiers.T2)


class DrinkableTest(unittest.TestCase):
    """CONSTRUCTED counts: the potions above the gate's count are drunk one after another."""

    def count(self, carried, stock, target, holds=True):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the arithmetic of the count alone, on a constructed potion; the recorded boards are the class above
        potion = InventoryItem(slot="a", name="p", tval=TVAL_POTION, sval=SV_POTION_HEALING,
                               count=carried, aware=True, known=True)
        policy = SimpleNamespace(_exact_potion_count=lambda _snapshot, _sval: carried,
                                 _find_exact_potion=lambda _snapshot, _sval: potion)
        with mock.patch.multiple(healing_reserve, gate=lambda *_: target, owned=lambda *_: stock,
                                 prefer_cheaper=lambda *_: holds):
            return healing_reserve.drinkable(policy, None, SV_POTION_HEALING)

    def test_the_count(self):
        for case, expected in (((10, 10, 30), 0), ((10, 33, 30), 3), ((10, 45, 30), 10),
                               ((10, 10, 0), 10), ((10, 10, 30, False), 10), ((0, 5, 30), 0)):
            with self.subTest(case=case):
                self.assertEqual(self.count(*case), expected)


if __name__ == "__main__":
    unittest.main()
