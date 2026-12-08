"""n1-b life-439 and life-440: killed by giant white mice while walking out of Yeek cave 1F (2026-12-08).

Both lives (Mindflayer Magic-Eater Lv7 HP 98 and Lv8 HP 104, bot-e47a19060) met the breeding giant
white mice (race 27: 1d3 HP, AC 4, BITE 1d5, RAND_50, MULTIPLY) during the opening fundraise's
mining on Yeek cave 1F.  The breeder choke ended at high HP (``breeder-choke-attempt-ended``: life
439 at HP 82, life 440 at HP 99) and declared the walk-out to the up-stair (return:seek-upstairs),
but neither walked it:

- life 440, turn 24557, HP 100/104, five steps from the up-stair (27,67) on an open route: nine
  mice came into view, four of them could come beside the route, so the walk-out's race
  (walkout_stairs) refused it and the flee step walked '1' away.  A mouse then stood in the only
  opening to the stair's room and the character stood beside the swarm for 40 player turns,
  fighting whichever mouse was beside it (flee:cornered-attack, emergency:cornered-attack), to its
  death.  The walk-out's bump of a weak blocker (``_blocking_escape_melee_key``) never answered:
  its easy-kill test read the short sword against AC 100 (0.2 damage an action, so 15 actions for
  a 3-HP mouse) instead of the mouse's AC 4 (3.6).
- every player turn of both fights first sent the absorbed Magic Missile ('mBp<dir>',
  quest-strategy:ranged-fire:magic-eater): the power list showed it empty, no game time passed,
  and the same turn's next decision fought (the per-turn empty note, ``_me_missile_empty_turn``).

The fixes: breeders that would come beside the walk-out's route do not refuse it while their p95
over the route's turns is below the HP (walkout_stairs ``_breeders_walked_past``); the open route
is read before a blocker is bumped (ladder_combat); the blocker's easy-kill test reads melee's one
answer against the blocker (attack_expectation ``melee``); and a missile the list showed empty is
not asked for again until a use is certain to be back (me_ranged_first ``missile_regaining``,
rod_recharge's regenmagic figures).

Recorded (tests/fixtures/n1b-439-breeder-walkout-1208.json.xz, see
tests/extract_n1b_439_breeder_walkout_1208_fixture.py): the 132 (life 439) and 117 (life 440)
boards with a decision row.  Each board is decided by ``choose_key``, the live key is posted (the
next board is the one the live key led to) and the live reason is the completed operation's owner.

DECLARED RECONSTRUCTED: the boards do not carry the executor's report of the refused missile.  The
board after an 'mBp' decision on the same game turn (the live pairs) is given the menu walk's
report: ``_magic_eater_wand_charges`` 0 and the wand list with the missile at 0 uses of
``COUNT`` (the birth wand's least, 9: BaseitemDefinitions.jsonc pval 17, apply-magic-others.cpp
pval/2 + 1d((pval+1)/2); the capture does not hold the absorbed count).  CONSTRUCTED (named in its
test): a count of 99, whose use comes back within the capture.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_capability, me_ranged_first, rod_recharge, threat_projection
from hengbot.magic_eater_devices import SV_WAND_MAGIC_MISSILE
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-439-breeder-walkout-1208.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MISSILE_NAME = me_capability.names("wand", SV_WAND_MAGIC_MISSILE)[0]
COUNT = 9
MISSILE = "quest-strategy:ranged-fire:magic-eater"
SWARM_IN_VIEW = 24557          # life 440: nine mice in view, five steps from the up-stair
CORNERED_FIRST = 24644         # life 440: beside the swarm at (26,59), HP 91, the opening shut


def drive(life, *, count=COUNT, first_refusal_only=False):
    """[(index, turn, key, reason, missile regaining, projection's missile ready)] of every board.

    ``first_refusal_only``: only the first live refusal reports the list (the constructed test)."""
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), MONRACE)
        boards, decisions = DATA[life]["boards"], DATA[life]["decisions"]
        first = parse_snapshot(copy.deepcopy(boards[0]), MONRACE)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy.prime(first)
        rows, previous, reported = [], None, False
        for index, (raw, (turn, live_key, live_reason)) in enumerate(zip(boards, decisions)):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_owner"] = previous[2]
                if (previous[0] == turn and previous[1].startswith("mBp")
                        and not (first_refusal_only and reported)):
                    reported = True
                    raw["_magic_eater_wand_charges"] = 0
                    raw["_magic_eater_power_list"] = {"kind": "wand", "rows": [
                        {"name": MISSILE_NAME, "current": 0, "max": count}]}
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            rows.append((index, turn, key, policy.last_reason,
                         me_ranged_first.missile_regaining(policy, board),
                         threat_projection._missile_ready(policy, board)))
            if live_key:
                policy.confirm_key_posted(live_key)
            previous = (turn, live_key, live_reason)
        return rows
    finally:
        directory.cleanup()


def _live(life, index):
    return tuple(DATA[life]["decisions"][index])


class Life440WalkOutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = drive("440")

    def test_the_swarm_in_view_walks_on_to_the_up_stair(self):
        # Recorded: '1' flee, away from the stair; the route (25,62)->(24,63)->...->(27,67) was open.
        index, turn, key, reason, *_ = next(row for row in self.rows if row[1] == SWARM_IN_VIEW)
        self.assertEqual(_live("440", index), (SWARM_IN_VIEW, "1", "flee"))
        self.assertEqual((key, reason), ("9", "flee:seek-upstairs"))

    def test_the_boards_before_the_swarm_keep_the_live_walk(self):
        before = [row for row in self.rows if 24523 <= row[1] < SWARM_IN_VIEW]
        self.assertEqual(len(before), 3)
        for index, turn, key, reason, *_ in before:
            self.assertEqual((turn, key, reason), _live("440", index))

    def test_cornered_beside_the_swarm_the_walk_out_bumps_toward_the_stair(self):
        # Recorded: flee:cornered-attack at whichever mouse; the walk-out's blocker bump now
        # answers (the mice are weak blockers at their own AC 4).
        cornered = [row for row in self.rows if CORNERED_FIRST <= row[1] <= 24789]
        self.assertEqual(len(cornered), 30)
        for index, turn, key, reason, *_ in cornered:
            self.assertIn(_live("440", index)[2], {"flee:cornered-attack", MISSILE, "melee"}, turn)
            self.assertEqual(reason, "combat:disengage-clear-path", turn)

    def test_no_missile_is_asked_for_after_the_list_showed_it_empty(self):
        # Recorded: 'mBp1' at 24349 answered empty; from then on every player turn sent 'mBp' first.
        empty = 24349
        after = [row for row in self.rows if row[1] > empty]
        self.assertTrue(any(_live("440", index)[2] == MISSILE for index, *_ in after))
        for index, turn, key, reason, regaining, ready in after:
            self.assertNotEqual(reason, MISSILE, turn)
            self.assertTrue(regaining, turn)
            self.assertFalse(ready, turn)


class Life439MissileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = drive("439")

    def test_every_missile_pair_becomes_the_fight_alone(self):
        # Recorded: the 'mBp' decisions among these boards, each followed on the same turn by the
        # fight; now the first board of each pair answers what the second board answers.
        decisions = DATA["439"]["decisions"]
        pairs = [index for index in range(1, len(decisions) - 1)
                 if decisions[index][2] == MISSILE and decisions[index + 1][0] == decisions[index][0]]
        self.assertGreaterEqual(len(pairs), 40)
        by_index = {row[0]: row for row in self.rows}
        for index in pairs:
            if index < 3:
                continue  # before the first refusal the capture holds
            first, second = by_index[index], by_index[index + 1]
            self.assertNotEqual(first[3], MISSILE, first[1])
            self.assertEqual(first[2:4], second[2:4], first[1])

    def test_a_use_back_within_the_capture_asks_for_the_missile_again(self):
        # CONSTRUCTED: an absorbed count of 99: a use is back 170 game turns after the empty list
        # (rod_recharge at INT index 19, unrested), so the missile is asked for again then.
        rows = drive("439", count=99, first_refusal_only=True)
        ticks = rod_recharge.absorbed_refill_ticks(99, 1, 19, rod_recharge.PY_REGEN_NORMAL)
        window = rod_recharge.game_turns(ticks)
        self.assertEqual(window, 170)
        empty = DATA["439"]["decisions"][2][0]
        self.assertEqual(empty, 108231)
        within = [row for row in rows if empty < row[1] < empty + window]
        later = [row for row in rows if row[1] >= empty + window]
        self.assertTrue(within and later)
        self.assertTrue(all(row[4] for row in within))
        self.assertTrue(any(row[3] == MISSILE for row in later))


if __name__ == "__main__":
    unittest.main()
