"""The Q34 stop of n1-b life-453 (2026-12-11 05:09:43, build bot-12ab94126).

Recorded: the capture's town-arrival checkpoint (the birth board), its journal and sidecars, and
the Q34 floor's boards from the snapshot ring (tests/extract_n1b_453_q34_1211_fixture.py).  Every
board goes through the public ``choose_key`` on the one restored policy.

Mindflayer Magic-Eater CL6, HP 67/86, on QUEST_34's last throwing stand [9,9]: the second death
sword (race 107, NEVER_MOVE, IM_FIRE, lib/edit/MonraceDefinitions.jsonc) at [11,9], wounded.  The
17 absorbed Magic Missile uses were spent (7 on the cloaker, 7 on the first death sword, 3 on
this one); the 20 torches were thrown at it (one hit in some 30 throws, the stand's rolled-back
torches taken again), the last broke at turn 1954.  The stand then had nothing to fire: the plan's
'mBp2' was answered empty (cmd-magiceat.cpp:409-412 「その魔法は使用回数が切れている。」, erased
at once), and the board fell through to the survey's quest:blocked:fixed-target-not-visible
beside the visible sword, three times in 18 seconds.  The 「その種類の魔法は覚えていない！」 of the
restarts is the game's answer to the periodic read's staff and rod pages (no staff, no rod
absorbed), shown on the next row; it is not the missile's.

DECLARED CONSTRUCTED replies are named where they appear: the input executor's read of the
power list after 'mBp2' (``_magic_eater_wand_charges``, input_executor.py) is not in the ring.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import base64
import copy
import gzip
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import quest_sweep_end
from hengbot.magic_eater import MISSILE_REASON
from hengbot.model import parse_snapshot
from hengbot.q34_recharge import REST_KEY
from hengbot.quest_absorbed_attack import RECHARGE_REST_LIMIT
from hengbot.town_arrival_checkpoint import (
    JOURNAL_FILE, POLICY_FILE, SIDECAR_DIRECTORY, SIDECAR_MANIFEST,
)
from replay_town_arrival import adopt_calibration, cli_driver, live_decisions, restore
from town_work_corpus import replay_window

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-453-q34-1211"
RECORDED_STOP = "quest:blocked:fixed-target-not-visible"
STOP_TURN = 1954


class N1b453Q34RecordedTest(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)

    def load(self):
        self.loads = getattr(self, "loads", 0) + 1
        root = self.scratch / f"q34-{self.loads}"
        visit = root / "town-arrival"
        (visit / SIDECAR_DIRECTORY).mkdir(parents=True)
        (visit / POLICY_FILE).write_bytes(lzma.decompress((FIXTURE / "policy.pkl.xz").read_bytes()))
        (visit / JOURNAL_FILE).write_bytes(gzip.compress(
            lzma.decompress((FIXTURE / "journal.jsonl.xz").read_bytes())))
        sidecars = json.loads(lzma.decompress((FIXTURE / "sidecars.json.xz").read_bytes()))
        (visit / SIDECAR_MANIFEST).write_text(
            json.dumps(sidecars["manifest"], ensure_ascii=False), encoding="utf-8")
        for role, data in sidecars["files"].items():
            (visit / SIDECAR_DIRECTORY / role).write_bytes(base64.b64decode(data))
        runtime = root / "runtime"
        runtime.mkdir()
        policy = restore(visit, runtime)
        calibration = visit / SIDECAR_DIRECTORY / "_character_calibration_path"
        if calibration.exists():
            adopt_calibration(policy, calibration, runtime)
        driver = cli_driver(root)
        return policy, driver, list(live_decisions(policy, visit, runtime, driver))

    @staticmethod
    def floor():
        text = lzma.decompress((FIXTURE / "floor.jsonl.xz").read_bytes()).decode("utf-8")
        return [json.loads(line) for line in text.splitlines() if line]

    def replay_town(self, policy, driver, steps):
        result = replay_window("n1b-453", policy, iter(steps), driver)
        self.assertIsNone(result.first_divergence)
        self.assertEqual(result.matched_rows, len(steps))

    @staticmethod
    def board(policy, raw):
        return parse_snapshot(copy.deepcopy(raw), policy._monrace_knowledge)

    def at_the_stop(self):
        """The restored policy driven by every recorded floor board but the last, and that last
        board as the 'mBp2' answer left it."""
        policy, driver, steps = self.load()
        self.replay_town(policy, driver, steps)
        rows = self.floor()
        last = max(index for index, raw in enumerate(rows) if raw["type"] == "player_turn")
        for raw in rows[:last]:
            if raw["type"] == "knowledge":
                policy.consume_skill_knowledge(raw)
                continue
            key = policy.choose_key(self.board(policy, raw))
            if key:
                policy.confirm_key_posted(key)
        self.assertEqual((key, policy.last_reason), ("mBp2", MISSILE_REASON))
        # DECLARED CONSTRUCTED: the executor's read of the power list after 'mBp2'
        # (magic_eater_input ``closes_refused_prompt``: the Magic Missile row shown with no use),
        # posted on the board as ``_magic_eater_wand_charges`` (input_executor.py).
        raw = copy.deepcopy(rows[last])
        raw["_magic_eater_wand_charges"] = 0
        return policy, raw

    def test_q34_stand_out_of_torches_and_charges_rests(self):
        policy, raw = self.at_the_stop()
        board = self.board(policy, raw)
        self.assertEqual(raw["turn"], STOP_TURN)
        self.assertFalse(any(item.is_torch for item in board.inventory))
        self.assertLess(board.player.hp, board.player.max_hp)
        sword = next(monster for monster in board.visible_monsters if monster.race_id == 107)
        self.assertEqual((sword.position.y, sword.position.x), (11, 9))

        key = policy.choose_key(board)

        self.assertNotEqual(policy.last_reason, RECORDED_STOP)
        self.assertEqual((key, policy.last_reason), (REST_KEY, MISSILE_REASON))

    def test_q34_stand_fires_again_after_the_rest(self):
        policy, raw = self.at_the_stop()
        key = policy.choose_key(self.board(policy, raw))
        self.assertEqual(key, REST_KEY)
        policy.confirm_key_posted(key)
        # DECLARED CONSTRUCTED: the rest's board, 100 player turns on (normal speed), HP back,
        # no power list read on it.
        after = copy.deepcopy(raw)
        after.pop("_magic_eater_wand_charges")
        after["turn"] += 1000
        after["messages"] = []
        after["player"]["hp"] = after["player"]["max_hp"]

        # The rest made the wand list stale (me_device_attacks ``mark_stale``): it is read first.
        key = policy.choose_key(self.board(policy, after))
        self.assertEqual((key, policy.last_reason), ("bB", "periodic:magic-eater-powers"))
        policy.confirm_key_posted(key)
        # DECLARED CONSTRUCTED: the read's answer, the recorded wand list with two uses back
        # (regenmagic at count 17: some 2.2 uses a rest of 100 turns).
        turn, rows = policy._me_device_lists["wand"]
        listed = [dict(row, current=2) if row["name"] == "マジック・ミサイル" else dict(row)
                  for row in rows]
        self.assertEqual(sum(row["name"] == "マジック・ミサイル" for row in listed), 1)
        read = copy.deepcopy(after)
        read["_magic_eater_power_list"] = {"kind": "wand", "rows": listed}

        key = policy.choose_key(self.board(policy, read))

        self.assertEqual((key, policy.last_reason), ("mBp2", MISSILE_REASON))

    def test_q34_stand_gives_the_quest_up_once_the_counted_rests_are_spent(self):
        policy, raw = self.at_the_stop()
        board = self.board(policy, raw)
        policy._final_target_recharge_rests = {board.floor_key: RECHARGE_REST_LIMIT}

        key = policy.choose_key(board)

        self.assertNotEqual(policy.last_reason, RECORDED_STOP)
        self.assertIn(policy.last_reason, {quest_sweep_end.GIVE_UP_RECALL_REASON,
                                           quest_sweep_end.GIVE_UP_STAIRS_REASON,
                                           quest_sweep_end.GIVE_UP_WALK_REASON})
        self.assertTrue(key)


if __name__ == "__main__":
    unittest.main()
