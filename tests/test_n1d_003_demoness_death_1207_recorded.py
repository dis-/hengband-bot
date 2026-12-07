"""n1-d life-003 on Orc cave 19F (2026-12-07 17:16): the absorbed Teleport Away cast beside a faster
confuser in place of the Teleportation scroll; it failed and the confusion never let go.

The chain (Zombie Magic-Eater CL16, HP 214, speed +0, no resist_conf; 14 Teleportation scrolls, 10
Cure Critical Wounds, 2 Healing, 3 Speed): on 667820 a <スラーネッシュ>の女悪魔 (race 319: level 18,
speed +10, two CLAW CONFUSE 3d5 blows, MonraceDefinitions.jsonc) slept two cells off and the bot shot
it (``ranged:magic-eater-powerful``).  On 667825 it stood beside the player, awake, at HP 204: the
confuser leave (owner 2026-11-14 「混乱する前に離れるだけ」, confuser_contact) would have read
Teleportation, but me_powers' THREAT rung, above it in the emergency layer, cast the absorbed Teleport
Away (84%, ``me-power:unbeatable-in-range:teleport-away``).  The cast failed and her claws confused the
player; confused, nothing is read (cmd-read.cpp:37) and nothing cast (cmd-magiceat.cpp:469).  Every
cure after it was undone by her next claws (she acts twice to the player's once): ten Cure Critical
Wounds and two Healing went from 667833 to 667948, then the fight, a fire bolt from out of view (HP 50
-> 7) and the melee at HP 22 that ended it.

Now: the THREAT power gives way on a confuser the leave takes (confuser_contact ``leaves``, owner
2026-11-12 「09-18 の決まりの巻物の手当てを今までどおり先にし、テレポート・アウェイはその後。」), so
667825 reads the scroll.

Recorded: tests/fixtures/n1d-003-demoness-death-1207.jsonl.gz
(tests/extract_n1d_003_demoness_death_1207_fixture.py): the floor's boards 667451-667825, the
decisions of the whole floor and the absorbed-device lists of the town-arrival checkpoint.  Replayed
open-loop through ``HengbotPolicy.choose_key`` with a fresh policy primed on the arrival board.

DECLARED CONSTRUCTED (``test_without_a_teleport_the_power_still_answers``): the 667825 board with the
Teleportation scrolls taken out of the pack.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import gzip
import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import confuser_contact
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-003-demoness-death-1207.jsonl.gz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DEMONESS = 319
SHOT_TURN, BESIDE_TURN, DEATH_TURN = 667820, 667825, 668237
TELEPORT_AWAY = "me-power:unbeatable-in-range:teleport-away"
SV_SCROLL_TELEPORT, TVAL_SCROLL = 9, 70


def _load():
    lists, recorded, boards, previous = None, [], [], None
    with gzip.open(FIXTURE, "rt", encoding="utf-8", errors="surrogateescape") as stream:
        for line in stream:
            row = json.loads(line)
            if row["type"] == "me_device_lists":
                lists = row["lists"]
            elif row["type"] == "recorded":
                recorded.append(row)
            else:
                same = row.pop("_same", ())
                row = {**{key: previous[key] for key in same}, **row}
                previous = row
                boards.append(row)
    return lists, recorded, boards


LISTS, RECORDED, BOARDS = _load()


def drive(raws):
    """(turn, key, reason) of each board."""
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), MONRACE)
        first = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raws[0]), MONRACE))
        policy.prime(first)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (first.turn, tuple(rows)) for kind, rows in LISTS.items()}
        decided, owner = [], None
        for raw in raws:
            raw = copy.deepcopy(raw)
            if owner:
                raw["_completed_operation_owner"] = owner
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            decided.append((board.turn, key, policy.last_reason))
            owner = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        return decided
    finally:
        directory.cleanup()


def _without_teleport_scrolls(raw):
    raw = copy.deepcopy(raw)
    raw["inventory"] = [item for item in raw["inventory"]
                        if not (item["tval"] == TVAL_SCROLL and item["sval"] == SV_SCROLL_TELEPORT)]
    return raw


class N1d003DemonessDeathTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = drive(BOARDS)
        cls.by_turn = {turn: (key, reason) for turn, key, reason in cls.rows}

    def test_the_recording(self):
        recorded = {row["turn"]: row for row in RECORDED}
        self.assertEqual((recorded[BESIDE_TURN]["reason"], recorded[BESIDE_TURN]["key"]),
                         (TELEPORT_AWAY, "mBd8"))
        self.assertFalse(recorded[BESIDE_TURN]["confused"])
        # Confused on every decision after the failed cast, to the death.
        after = [row for row in RECORDED if row["turn"] > BESIDE_TURN]
        self.assertTrue(all(row["confused"] for row in after))
        self.assertEqual(after[-1]["turn"], DEATH_TURN)
        cures = [row for row in after if row["key"] in ("qd", "qe")]
        self.assertEqual(len(cures), 12)  # 10 Cure Critical Wounds and 2 Healing, all undone
        beside = BOARDS[-1]
        self.assertEqual(beside["turn"], BESIDE_TURN)
        demoness = [monster for monster in beside["visible_monsters"] if monster["race_id"] == DEMONESS]
        self.assertEqual(len(demoness), 1)
        self.assertFalse(demoness[0]["asleep"])
        self.assertFalse(beside["player"]["status"]["confused"])
        self.assertTrue(any(item["tval"] == TVAL_SCROLL and item["sval"] == SV_SCROLL_TELEPORT
                            and item["count"] == 14 for item in beside["inventory"]))

    def test_the_sleeping_demoness_is_not_shot(self):
        # The demoness slept two cells off: no leave is asked, and since the supervisor's
        # 2026-12-07 follow-up she is not shot awake either (confuser_contact
        # sleeper_not_to_wake; tests/test_n1d_003_confuser_followup_1207_recorded.py).
        self.assertEqual(self.by_turn[SHOT_TURN], ("3", "threat:reposition"))

    def test_beside_the_awake_confuser_the_scroll_is_read(self):
        key, reason = self.by_turn[BESIDE_TURN]
        self.assertEqual(reason, confuser_contact.REASON)
        self.assertTrue(key.startswith("r"), key)
        self.assertEqual([row for row in self.rows if row[2] == TELEPORT_AWAY], [])

    def test_without_a_teleport_the_power_still_answers(self):
        rows = drive(BOARDS[:-1] + [_without_teleport_scrolls(BOARDS[-1])])
        self.assertEqual(rows[-1][1:], ("mBd8", TELEPORT_AWAY))


if __name__ == "__main__":
    unittest.main()
