"""A guardian bounce with no alternate landing departs to the Yeek cave (n1-b life-435, recorded).

n1-b life-435 (Mindflayer Magic-Eater CL27, HP 270, 4045 gold, build bot-1e7fa7054) explored the
Labyrinth (lib/edit/DungeonDefinitions.jsonc id 4, depth 10-18, guardian 迷宮のミノタウロス on 18F)
from its 17F landing.  At turn 4038045 a trap door on 17F dropped it onto 18F (「落とし戸に落ちた」),
which raised the Labyrinth's saved recall depth to 18.  Its kit could not pass the guardian, so it
recalled at once (``guardian-kit-insufficient``; read since 2026-12-13 with the duel's ranged order,
the kit passes it: test_no_landing_but_the_yeek_cave).  In town every Word of Recall would land on 18F
again; the guardian valve found no alternate landing (Angband shut before Q2, the Forest excluded,
the Orc cave 21, the Castle 20, the Mountain 25 and R'lyeh 80 short of free action or more, the
Chameleon cave never, the Yeek cave reserved) and no rumor, so the visit stopped on
``town:blocked:guardian-bounce-no-alternate`` (21:39:07); the runner restarted it twice, the
stop came back each time and the third retired the character.

Supervisor 2026-12-07: the town never halts there (owner 2026-11-30 「足りなければ出発（止まらない）」);
the switch's last answers are the Yeek cave, else the mining set (guardian_bounce_fallback).  For
this board the Yeek cave: its 13F landing is its own guardian floor and the kit beats that guardian
(the conquest the character had committed to).

Recorded: tests/fixtures/n1b-435-guardian-bounce-1207.json.xz
(tests/extract_n1b_435_guardian_bounce_1207_fixture.py): the visit's boards, the trap door, the
decisions and the checkpoint fields.  The capture has no town-arrival checkpoint, so the policy is a
fresh one primed on the arrival board, DECLARED RECONSTRUCTED from the stop row and the checkpoint:
the target and the held alternate (the Labyrinth, ``over_extension``; its reason
``deepest_destination``, the lease end that took the Labyrinth's then 17F landing), the
over-extended depth, the return trigger and the committed conquest; DECLARED CONSTRUCTED: the
skill list, an empty Home and the worn loadout as the optimizer's answer, the absorbed staffs (a
Speed staff only).  The visit's recorded rows replay with their recorded keys (the travel to the
Alchemist, the two purchases, the leave, the launcher enchantment); from the next board the visit
is simulated (tests/support/town_visit_sim.py, DECLARED CONSTRUCTED: the stores' observable effects
only, the Alchemist's recorded page, the other stores empty) until a Word of Recall is read.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import guardian_bounce_fallback
from hengbot.model import DUNGEON_YEEK_CAVE, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from policy_fixtures import set_completed_equipment_optimization
from replay_town_arrival import cli_driver
from support.town_visit_sim import TownVisit, post
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-435-guardian-bounce-1207.json.xz"
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
LABYRINTH, GUARDIAN_FLOOR, MINOTAUR = 4, 18, 1034
STOP = "town:blocked:guardian-bounce-no-alternate"
REPLAYED = ((103, 59188), (105, 59189), (106, 59190), (107, 59191), (108, 59192))
DEVICES = (("staff", (("スピード", 10, 10),)), ("wand", ()), ("rod", ()))


def board(index):
    return parse_snapshot(copy.deepcopy(DATA["boards"][str(index)]), MONRACE)


def arrival_policy(test):
    holder = TemporaryDirectory()
    test.addCleanup(holder.cleanup)
    scratch = Path(holder.name)
    policy = _policy(scratch, MONRACE)
    first = board(101)
    policy.prime(first)
    # DECLARED CONSTRUCTED: the skill list, an empty Home, the worn loadout as the optimizer's
    # answer and the absorbed staffs.
    policy.consume_home_knowledge(())
    policy.consume_skill_knowledge({"player": {"level": first.player.level},
                                    "knowledge": {"skills": [{"id": 1, "exp": 0},
                                                             {"id": 3, "exp": 0}]}})
    set_completed_equipment_optimization(policy)
    policy._me_device_lists = {
        kind: (first.turn, tuple({"name": name, "current": current, "max": count, "fail": 5,
                                  "success": 95} for name, current, count in table))
        for kind, table in DEVICES}
    policy._in_store_ops_enabled = True
    # DECLARED RECONSTRUCTED from the stop row's over_extension and the checkpoint.
    over = DATA["over_extension"]
    policy._target_dungeon_id = over["target_dungeon_id"]
    policy._alternate_dungeon = over["alternate_dungeon_id"]
    policy._alternate_dungeon_reason = "deepest_destination"
    policy._last_overextended_depth = over["last_overextended_depth"]
    policy._last_return_trigger = DATA["checkpoint"]["_last_return_trigger"]
    policy._conquest_committed = DATA["checkpoint"]["_conquest_committed"]
    return policy, scratch


def visit(test):
    """(policy, the simulated visit's rows, whether a recall was read)."""
    policy, scratch = arrival_policy(test)
    driver = cli_driver(scratch)
    recorded = {row[0]: row for row in DATA["decisions"]}
    for index, sequence in REPLAYED:
        snapshot = policy.with_known_skill_exp(board(index))
        policy.observe_store_screen(snapshot.store is not None)
        driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            key = driver(policy, snapshot, policy.choose_key(snapshot))
        test.assertEqual((key, policy.last_reason), tuple(recorded[sequence][2:]), sequence)
        post(policy, key)
    simulated = TownVisit(policy, DATA["boards"]["109"], pages={4: DATA["boards"]["105"]["store"]},
                          shelf=[], home_answer=None, driver=driver, scratch=scratch)
    return policy, simulated.rows, simulated.run(120)


class N1b435GuardianBounceRecordedTest(unittest.TestCase):
    def test_the_recording(self):
        trap = DATA["trap_door"]
        self.assertEqual((trap["floor"]["dungeon_id"], trap["floor"]["level"]),
                         (LABYRINTH, GUARDIAN_FLOOR))
        self.assertTrue(any("落とし戸" in message for message in trap["messages"]))
        self.assertEqual(DATA["decisions"][0][3], "return:recall")
        self.assertEqual(DATA["decisions"][-1][2:], ["7", STOP])
        over = DATA["over_extension"]
        self.assertEqual((over["target_dungeon_id"], over["alternate_dungeon_id"],
                          over["last_overextended_depth"], over["alternate_target_depth"],
                          over["last_return_trigger"]),
                         (LABYRINTH, LABYRINTH, GUARDIAN_FLOOR, None, "guardian-kit-insufficient"))
        self.assertEqual(DATA["departure_failed"], ["recall_landing_not_guardian_blocked"])

    def test_no_landing_but_the_yeek_cave(self):
        policy, _scratch = arrival_policy(self)
        stop = board(109)
        info = policy._dungeon_knowledge[LABYRINTH]
        self.assertEqual((info.max_depth, info.guardian_id), (GUARDIAN_FLOOR, MINOTAUR))
        self.assertEqual(stop.dungeon_recall_depths[LABYRINTH], GUARDIAN_FLOOR)
        # Since 2026-12-13 (n1-b life-454) the guardian duel reads each action as the stronger of
        # the main hand and the adjacent chooser's answer (policy_quest ``_guardian_fight_viable``):
        # the blows at the Minotaur's AC 25 deal 35.6 an action (18.0 at the reference AC), and
        # with the absorbed Speed staff the projection clears it, so the live bounce's reading
        # (``guardian-kit-insufficient``) no longer holds for this kit.  The valve's answers below
        # are asked of the bounce as it was recorded.
        self.assertFalse(policy._guardian_floor_blocked(stop, LABYRINTH, GUARDIAN_FLOOR))
        self.assertIsNone(policy._pick_alternate_dungeon(stop, guardian_bounced_dungeon=LABYRINTH))
        self.assertEqual(policy._pick_alternate_dungeon(
            stop, guardian_bounced_dungeon=LABYRINTH, allow_yeek_cave=True), DUNGEON_YEEK_CAVE)
        yeek = stop.dungeon_recall_depths[DUNGEON_YEEK_CAVE]
        self.assertEqual(yeek, policy._dungeon_knowledge[DUNGEON_YEEK_CAVE].max_depth)
        self.assertFalse(policy._recall_landing_guardian_blocked(stop, DUNGEON_YEEK_CAVE, yeek))

    def test_the_visit_recalls_to_the_yeek_cave(self):
        policy, rows, recalled = visit(self)
        reasons = [reason for _key, reason in rows]
        # Unfixed: no recall; the visit repeats town:blocked:guardian-bounce-no-alternate.
        self.assertTrue(recalled, rows)
        self.assertFalse([reason for reason in reasons if reason.startswith("town:blocked")])
        self.assertIn("town:entrance-step-off:town:unsafe-recall-fallback", reasons)
        self.assertEqual(rows[-2][1], "town:recall-to-yeek-cave")
        self.assertEqual((policy._target_dungeon_id, policy._alternate_dungeon,
                          policy._alternate_dungeon_reason),
                         (DUNGEON_YEEK_CAVE, DUNGEON_YEEK_CAVE, "guardian_valve"))
        self.assertTrue(guardian_bounce_fallback.holds_yeek(policy))


if __name__ == "__main__":
    unittest.main()
