"""The rest's absorbed heal does the job in a bounded number of casts (n1-b life-427, 1204).

Recorded (Angband 94F, the Klackon Magic-Eater Lv47, HP 731; extract_n1b_427_cl_spam_1204_fixture.py).
Awake strong monsters known only by telepathy made the ESP-threat tier strong without a feasible
fight, so the rest the HP wanted was refused (policy_combat ``_esp_threat_rest_key``: they would
interrupt every rest), and the owner's 2026-11-22 「休息が難しいときに取り込んだ回復の力を使うことは許可
する」 cast an absorbed heal in its place (status_cure ``absorbed_heal_key``).  It chose the cheapest
power whose charges covered the 203 HP short of the rest's target: the Cure Light Wounds (57
charges, 98%, 9 HP a cast).  Recorded: 'mAq' 19 times (HP 455 -> 651), a カオス・ハウンド's breath
(detection only) took 114, 'mAq' 13 more times, and the loop detector stopped the bot at 11930041.
The staff's Healing (300 a cast, 5 charges, 83%) was never cast.

Supervisor 2026-12-04 (healing-cl-spam-1204): a power is the answer only when it does the job, in
at most ``ABSORBED_HEAL_MAX_CASTS`` casts and each restoring more than the hit the board took; else
the next power, else the caller's leave.

- 11929960 (HP 455/731): the staff's Healing, once, not 19 casts of the Cure Light Wounds.
- 11930008 (HP 537/731, after the breath's 114): 194 short, 22 casts of the Cure Light Wounds; the
  Healing.  A cast that heals less than the hit its board took is no answer either (``_closes``).
- Constructed: with the Healing's charges spent the leave answers, never the Cure Light Wounds;
  30 HP short (four casts) the Cure Light Wounds still tops up.

The replays settle each power cast as the executor does (the previous decision's reason as the
completed operation's owner).  DECLARED RECONSTRUCTED: the power lists are the town-arrival
checkpoint's of 06:15 (Cure Light Wounds 57/57, Healing 5/5), shown before the first board; the
floor's me_powers memory is the policy-state's of 11929869 with the two later uses of the decision
rows (11929951 detect-all, 11929957 map-area), so the floor is not read as new.

The property test (``AbsorbedHealBoundPropertyTest``, 2,000 seeded draws each): for any max HP, HP, charges and hit, the
casts on an unchanged board (each restoring its heal, nothing hitting) repeat one key at most
``ABSORBED_HEAL_MAX_CASTS`` times; the same for healing_reserve ``answer``'s Healing casts up to any
line its callers heal to.
"""
import tests  # noqa: F401 -- isolate live runtime files
# DECLARED CONSTRUCTED (2026-12-20): the max HP row of 80F+ and the level row of 45-49F taken as met
# for the recorded boards (tests/support/growth_rows.py); the boards themselves are unchanged.
from tests.support.growth_rows import setUpModule, tearDownModule  # noqa: F401,E402

import copy
import gzip
import json
from math import ceil
import random
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import healing_reserve, me_absorbed_substitutes, me_capability, me_powers, status_cure
from hengbot.me_device_attacks import observe_lists
from hengbot.model import (
    Position, SV_POTION_HEALING, SV_POTION_STAR_HEALING, SV_ROD_HEALING, SV_STAFF_HEALING, TVAL_POTION,
    parse_snapshot,
)
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy_constants import REST_TARGET_HP_RATIO
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
BOARDS = FIXTURES / "n1b-427-cl-spam-1204.jsonl.gz"
CONTEXT = FIXTURES / "n1b-427-cl-spam-context-1204.json"
HEAL_REASON = "esp-threat:heal:absorbed-power"
CURE_LIGHT = "mAq"
HEALING = "mAs"
FIRST, BREATH_STEP, AFTER_BREATH = 11929960, 11930005, 11930008


def _boards():
    with gzip.open(BOARDS, "rt", encoding="utf-8") as stream:
        return {board["turn"]: board for board in map(json.loads, stream)}


def _use(served, trigger, position, turn, reason, key, map_forgotten=False):
    return me_powers.Use(tuple(served), tuple(served), trigger, Position(*position), turn, reason, key,
                         None, map_forgotten)


class ClSpamRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = _boards()
        cls.context = json.loads(CONTEXT.read_text(encoding="utf-8"))

    def lists(self, healing=None):
        lists = copy.deepcopy({kind: rows for kind, (_turn, rows) in self.context["lists"].items()})
        for row in lists["staff"]:
            if row["name"] == "体力回復" and healing is not None:
                row["current"] = healing
        return lists

    def memory(self, start):
        state = self.context["me_power_floor"]
        memory = me_powers.FloorMemory(tuple(state["floor"]), start, [
            _use(use["served"], use["trigger"], use["position"], use["turn"], use["reason"], use["key"],
                 use["map_forgotten"]) for use in state["uses"] if use["turn"] < start])
        triggers = {"me-power:deep-explore-redetect:detect-all": (("rod", 6), "deep-explore-redetect"),
                    "me-power:after-destruction:map-area": (("staff", 9), "after-destruction")}
        for use in self.context["later_uses"]:
            if use["turn"] < start:
                served, trigger = triggers[use["reason"]]
                memory.uses.append(_use(served, trigger, use["position"], use["turn"], use["reason"],
                                        use["key"]))
        for failed in state["failed"]:
            used, trigger, position = failed["key"]
            memory.failed[(tuple(used), trigger, Position(*position))] = failed["count"]
        return memory

    def drive(self, turns, *, lists=None, hp=None):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        raws = [copy.deepcopy(self.boards[turn]) for turn in turns]
        if hp is not None:
            raws[-1]["player"]["hp"] = hp
        first = parse_snapshot(copy.deepcopy(raws[0]), self.monrace)
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        lists = lists or self.lists()
        for kind in ("staff", "wand", "rod"):
            listed = dict(copy.deepcopy(raws[0]), turn=raws[0]["turn"] - 1,
                          _magic_eater_power_list={"kind": kind, "rows": lists[kind]})
            observe_lists(policy, parse_snapshot(listed, self.monrace))
        setattr(policy, me_powers.MEMORY, self.memory(first.turn))
        recorded = self.context["recorded"]
        previous = key = board = None
        for count, raw in enumerate(raws):
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            board = policy.with_known_skill_exp(parse_snapshot(raw, self.monrace))
            key = policy.choose_key(board)
            if raw is raws[-1]:
                break
            live_reason, live_key = recorded[str(board.turn)][-1]
            policy.confirm_key_posted(live_key)
            previous = live_reason
        return policy, board, key

    def test_the_healing_not_nineteen_cure_light_wounds(self):
        policy, board, key = self.drive([FIRST])
        self.assertEqual((board.player.hp, board.player.max_hp), (455, 731))
        # Recorded: 'mAq' (the Cure Light Wounds), the first of 19.
        self.assertEqual(self.context["recorded"][str(FIRST)][-1], [HEAL_REASON, CURE_LIGHT])
        self.assertEqual((key, policy.last_reason), (HEALING, HEAL_REASON))
        self.assertEqual(policy._esp_threat_assessment["action"], "leave:heal")

    def test_after_the_breath_the_healing(self):
        policy, board, key = self.drive([BREATH_STEP, AFTER_BREATH])
        self.assertEqual(board.turn, AFTER_BREATH)
        self.assertEqual((board.player.hp, board.player.max_hp), (537, 731))
        # Recorded: 'mAq' again, 13 more times.
        self.assertEqual(self.context["recorded"][str(AFTER_BREATH)][-1], [HEAL_REASON, CURE_LIGHT])
        self.assertEqual((key, policy.last_reason), (HEALING, HEAL_REASON))

    def test_a_cast_healing_less_than_the_hit_is_no_answer(self):
        # The board's hit (the breath's 114) outweighs a Cure Light Wounds (9) even 7 HP short.
        self.assertFalse(status_cure._closes(9, 57, 7, 114))
        self.assertTrue(status_cure._closes(300, 5, 203, 114))

    def test_with_the_healing_spent_the_leave_answers(self):
        # Constructed: the staff's Healing has no charge left.
        policy, _, key = self.drive([FIRST], lists=self.lists(healing=0))
        self.assertNotEqual(key, CURE_LIGHT)
        self.assertFalse(policy.last_reason.startswith("esp-threat:heal"), policy.last_reason)

    def test_a_small_top_up_is_still_the_cure_light_wounds(self):
        # Constructed: 30 HP short of the rest's target, four casts.
        target = ceil(REST_TARGET_HP_RATIO * 731)
        policy, _, key = self.drive([FIRST], hp=target - 30)
        self.assertEqual((key, policy.last_reason), (CURE_LIGHT, HEAL_REASON))


POWERS = tuple(ident for ident, _heal in status_cure.ABSORBED_HEALS)
HEALS = dict(status_cure.ABSORBED_HEALS)


class _Board:
    """The fields absorbed_heal_key reads: an unchanged board but the HP."""

    def __init__(self, hp, max_hp):
        self.player = type("Player", (), {"hp": hp, "max_hp": max_hp})()


class AbsorbedHealBoundPropertyTest(unittest.TestCase):
    """For any caller's HP deficit, a run of one heal key on an unchanged board is bounded."""

    def run_casts(self, cast_once, hp, max_hp, line):
        keys = []
        while hp < line and len(keys) <= 100:
            key, heal = cast_once(hp)
            if key is None:
                break
            keys.append(key)
            hp = min(max_hp, hp + heal)
        longest = run = 0
        for index, key in enumerate(keys):
            run = run + 1 if index and keys[index - 1] == key else 1
            longest = max(longest, run)
        return longest, keys

    def test_status_cure_absorbed_heal_key(self):
        draw = random.Random(1204)
        for _ in range(2000):
            max_hp = draw.randint(50, 1300)
            with self.subTest(max_hp=max_hp):
                self.check_status_cure(
                    max_hp, draw.randint(1, max_hp), tuple(draw.randint(0, 99) for _ in POWERS),
                    tuple(draw.random() < 0.8 for _ in POWERS), draw.choice((0, 0, draw.randint(1, 400))))

    def check_status_cure(self, max_hp, hp, charges, reliable, hit):
        left = dict(zip(POWERS, charges))
        sure = dict(zip(POWERS, reliable))
        incoming = [hit]  # the hit the first board took; nothing hits the unchanged board after it
        policy = mock.Mock()
        policy._attributable_observed_loss = lambda _snapshot: incoming[0]

        def cast(_policy, _snapshot, ident, reason, **_kw):
            return None if left[ident] <= 0 else "m" + repr(ident)

        def cast_once(hp):
            with mock.patch.object(me_capability, "has", lambda _p, _s, *ident: True), \
                    mock.patch.object(me_capability, "reliable", lambda _p, _s, ident: sure[ident]), \
                    mock.patch.object(me_capability, "charges", lambda _p, _s, *ident: left[ident]), \
                    mock.patch.object(me_absorbed_substitutes, "cast", cast):
                key = status_cure.absorbed_heal_key(policy, _Board(hp, max_hp), HEAL_REASON)
            if key is None:
                return None, 0
            ident = next(ident for ident in POWERS if "m" + repr(ident) == key)
            left[ident] -= 1
            incoming[0] = 0
            return key, HEALS[ident]

        longest, keys = self.run_casts(cast_once, hp, max_hp, ceil(REST_TARGET_HP_RATIO * max_hp))
        self.assertLessEqual(longest, status_cure.ABSORBED_HEAL_MAX_CASTS, keys)

    def test_healing_reserve_answer(self):
        draw = random.Random(1203)
        for _ in range(2000):
            max_hp = draw.randint(50, 1200)
            line = draw.randint(1, max_hp)
            with self.subTest(max_hp=max_hp, line=line):
                self.check_healing_reserve(max_hp, draw.randint(0, line), line, draw.random() < 0.5,
                                           draw.random() < 0.5)

    def check_healing_reserve(self, max_hp, hp, line, star, staff):
        # Any caller of answer: it asks while its HP is under its own line (at most the max HP);
        # the cast is the staff's or the rod's Healing (me_capability ``cast_rows``).
        item = mock.Mock(tval=TVAL_POTION, sval=SV_POTION_STAR_HEALING if star else SV_POTION_HEALING,
                         aware=True)
        ident = ("staff", SV_STAFF_HEALING) if staff else ("rod", SV_ROD_HEALING)
        row = mock.Mock(power=ident)

        def cast_once(_hp):
            with mock.patch.object(healing_reserve, "prefer_cheaper", lambda *_: True), \
                    mock.patch.object(me_capability, "cast_rows", lambda *_: iter([row])), \
                    mock.patch.object(me_absorbed_substitutes, "cast",
                                      lambda _p, _s, power, _r, **_k: "m" + repr(power)):
                key, potion = healing_reserve.answer(mock.Mock(), mock.Mock(), item)
            self.assertIsNone(potion)
            return key, HEALS[ident]

        longest, keys = self.run_casts(cast_once, hp, max_hp, line)
        self.assertLessEqual(longest, status_cure.ABSORBED_HEAL_MAX_CASTS, keys)


if __name__ == "__main__":
    unittest.main()
