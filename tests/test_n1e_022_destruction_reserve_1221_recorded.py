"""n1-e life-022 (Magic-Eater Lv40): Angband 79F explored on the last 5 absorbed *Destruction* (2026-12-21).

The staff list the bot read on 79F (turn 3051707) showed *破壊* 5 of 15; the bot kept exploring,
spent them to 0 and read Word of Recall only then (02:16, owner 2026-11-14 「手段が尽きた時点で
帰還」), with nothing left for the countdown.  Supervisor 2026-12-21 (destruction-reserve-recall-
1221): with 6 uses or fewer left, fallen during the trip, the town return starts at once
(destruction_reserve, trigger ``destruction-reserve``); the descent is off and the escapes stay.

Recorded (tests/extract_n1e_022_destruction_reserve_1221_fixture.py): the first 8 boards of 79F
before the Recall, their live decisions, the staff list of the policy at the stop; replayed in
order on one policy.

DECLARED HAND-GIVEN: the trip's highest count (destruction_reserve ``MEMORY`` ``peak``) is 15, the
list's max -- the inn refills the absorbed power to it before a 50F+ dive; the capture starts on
79F, after the town.  The staff list is put on the policy as the live process had it (the boards'
log keeps no device list).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import io
import json
import lzma
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import destruction_means, destruction_reserve
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-022-destruction-reserve-1221.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
TRIP_PEAK = 15   # DECLARED HAND-GIVEN (module docstring)
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8"))


def board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


class N1e022DestructionReserveTest(unittest.TestCase):
    def replay(self, peak):
        policy = _policy(Path(self.enterContext(TemporaryDirectory())), MONRACE)
        first = board(DATA["boards"][0])
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        with redirect_stdout(io.StringIO()):
            policy.prime(first)
        turn, rows = DATA["staff_list"]
        policy._me_device_lists = {"staff": (turn, tuple(dict(row) for row in rows))}
        if peak is not None:
            setattr(policy, destruction_reserve.MEMORY, {"peak": peak, "fired": None})
        out = []
        for raw in DATA["boards"]:
            snapshot = policy.with_known_skill_exp(board(raw))
            with redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            # The town-return chooser the return rung asks (the replay's boards do not follow the
            # replayed keys, so the rung above it -- the new floor's detection -- answers each one).
            due = policy._should_start_town_return(snapshot)
            out.append((raw["turn"], key, policy.last_reason,
                        policy._last_return_trigger if due else None, due))
        return policy, snapshot, out

    def test_the_recorded_floor(self):
        self.assertEqual(len(DATA["boards"]), 8)
        self.assertEqual({(raw["floor"]["dungeon_id"], raw["floor"]["level"]) for raw in DATA["boards"]},
                         {(1, 79)})
        row = next(row for row in DATA["staff_list"][1] if row["name"] == "*破壊*")
        self.assertEqual((row["current"], row["max"], row["success"]), (5, 15, 90))
        # Live (before): no Recall read and no return on these boards.
        self.assertFalse([d for d in DATA["decisions"] if "recall" in (d["reason"] or "")])

    def test_the_reserve_starts_the_return(self):
        policy, snapshot, rows = self.replay(TRIP_PEAK)
        self.assertEqual(destruction_means.owned_uses(policy, snapshot), 5)
        self.assertEqual([row[3] for row in rows], [destruction_reserve.RETURN_TRIGGER] * 8, rows)
        self.assertNotIn(">", [row[1] for row in rows], rows)
        self.assertEqual(getattr(policy, destruction_reserve.MEMORY)["fired"], [1, 79, 5])
        # The return rung latches the return; the latch refuses every descent.
        with redirect_stdout(io.StringIO()):
            policy._return_to_town_key(snapshot, policy._physical_hostiles(snapshot))
        self.assertTrue(policy._returning_to_town)
        self.assertEqual(policy._last_return_trigger, destruction_reserve.RETURN_TRIGGER)
        self.assertTrue(policy._descent_is_blocked(snapshot))
        self.assertEqual(policy._descent_refusal_reason, "returning-to-town")

    def test_the_finale_floors_are_exempt(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the last 79F board's floor level set to 99/100
        policy, _snapshot, _rows = self.replay(TRIP_PEAK)
        for level in (99, 100):
            raw = copy.deepcopy(DATA["boards"][-1])
            raw["floor"]["level"] = level
            snapshot = policy.with_known_skill_exp(board(raw))
            self.assertFalse(destruction_reserve.applies_here(policy, snapshot), level)
            self.assertFalse(destruction_reserve.low(policy, snapshot), level)

    def test_a_destruction_spell_character_is_exempt(self):
        from unittest import mock

        from hengbot import realm_spells

        policy, snapshot, _rows = self.replay(TRIP_PEAK)
        self.assertTrue(destruction_reserve.low(policy, snapshot))
        with mock.patch.object(realm_spells, "destruction_spell", return_value=object()):
            self.assertFalse(destruction_reserve.low(policy, snapshot))

    def test_a_trip_that_began_at_five_does_not_fire(self):
        # The loop guard: the first board seeds the trip's highest count (5), not above the reserve.
        policy, _snapshot, rows = self.replay(None)
        self.assertEqual(getattr(policy, destruction_reserve.MEMORY)["peak"], 5)
        self.assertEqual([row[3] for row in rows], [None] * 8, rows)


if __name__ == "__main__":
    unittest.main()
