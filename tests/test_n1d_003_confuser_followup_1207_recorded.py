"""n1-d life-003 follow-up (Orc cave 19F, 2026-12-07): the sleeping confuser is not shot awake, and the
confusion cure undone twice by a faster confuser beside the player gives way to the fight.

Supervisor decisions of 2026-12-07 (refining owner 2026-11-14 「混乱する前に離れるだけ」/「混乱した後は
今のまま（治療の薬→尽きたら戦う）」 under the owner's 2026-12-02 freedom for in-game specs):

1. Without resist_conf, a SLEEPING monster with a confusing blow, faster than the player, that once
   awake would land its blow before the player's next action (confuser_contact
   ``sleeper_not_to_wake``, the race test ``outpacing_confuser`` shared with the awake leave) is not
   shot (policy ``_sleeper_not_to_wake``).  667820: the <スラーネッシュ>の女悪魔 (race 319, speed +10,
   two CLAW CONFUSE) slept two cells off; the Powerful Activation woke her.  Now the board steps away
   (``threat:reposition``) and drinks no Speed dose for the sleeper (``_flee_sustain_key`` does not count
   a sleeper left asleep).
2. A cure undone twice on the floor by a faster confuser beside the player (status_cure
   ``confusion_cure_futile``) is not drunk again: that confuser is struck
   (``confused:fight-through``), as the 11-14 rule fights once the cures are spent.  The low-HP heal
   and the 即死 board's Speed dose and HP recovery potion stay before it; the fight, an attack against
   a fear caster, drinks the owner's 2026-11-11 Heroism first.  667833-667948: ten Cure Critical
   Wounds and two Healing were drunk, each undone by her next claws; now four (two cures, two
   low-HP heals) and two Heroism.

Recorded: tests/fixtures/n1d-003-confuser-followup-1207.jsonl.gz
(tests/extract_n1d_003_confuser_followup_1207_fixture.py): the floor's boards 667451-667981, its
decisions and the absorbed-device lists of the town-arrival checkpoint.  Replayed open-loop through
``HengbotPolicy.choose_key`` with a fresh policy primed on the arrival board: the boards after 667820
are the recorded ones (the demoness awake beside the player, the player confused from 667833 on),
whatever this replay answered before them.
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

from hengbot import confuser_contact, heroism_potion, status_cure
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-003-confuser-followup-1207.jsonl.gz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DEMONESS = 319
SHOT_TURN, BESIDE_TURN = 667820, 667825
CHAIN = (667833, 667948)
CURE_REASONS = frozenset({"item:cure-critical", "emergency:cure-critical",
                          "item:cure-status-healing", "emergency:cure-status-healing"})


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


def drive(raws, *, before=None):
    """(turn, key, reason, extra) of each board; ``before(policy, board)`` gives ``extra``."""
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
            extra = before(policy, board) if before is not None else None
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            decided.append((board.turn, key, policy.last_reason, extra))
            owner = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        return decided
    finally:
        directory.cleanup()


def _demoness_sleeper(policy, board):
    """sleeper_not_to_wake of the demoness on the board, else None (not in view)."""
    demoness = [monster for monster in board.visible_monsters if monster.race_id == DEMONESS]
    return confuser_contact.sleeper_not_to_wake(policy, board, demoness[0]) if demoness else None


def _quaffs(rows):
    return [row for row in rows if CHAIN[0] <= row[0] <= CHAIN[1] and row[1] and row[1].startswith("q")]


class N1d003ConfuserFollowupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = drive(BOARDS, before=_demoness_sleeper)
        cls.by_turn = {row[0]: row for row in cls.rows}

    def test_the_recording(self):
        recorded = {row["turn"]: row for row in RECORDED}
        self.assertEqual(recorded[SHOT_TURN]["reason"], "ranged:magic-eater-powerful")
        shot = next(board for board in BOARDS if board["turn"] == SHOT_TURN)
        demoness = [monster for monster in shot["visible_monsters"] if monster["race_id"] == DEMONESS]
        self.assertTrue(demoness[0]["asleep"])
        chain = [row for row in RECORDED if CHAIN[0] <= row["turn"] <= CHAIN[1]]
        self.assertTrue(all(row["confused"] for row in chain))
        self.assertEqual(len([row for row in chain if row["key"] in ("qd", "qe")]), 12)

    def test_the_sleeping_confuser_is_not_shot(self):
        turn, key, reason, sleeper = self.by_turn[SHOT_TURN]
        self.assertTrue(sleeper)
        self.assertEqual((key, reason), ("3", "threat:reposition"))  # a step away, no Speed dose
        # Awake beside the player (667825) it is no sleeper: the leave answers (unchanged).
        self.assertFalse(self.by_turn[BESIDE_TURN][3])
        self.assertEqual(self.by_turn[BESIDE_TURN][2], confuser_contact.REASON)

    def test_two_undone_cures_then_the_fight(self):
        chain = [row for row in self.rows if CHAIN[0] <= row[0] <= CHAIN[1]]
        cures = [row[0] for row in chain if row[2] in {"item:cure-critical", "emergency:cure-critical"}]
        self.assertEqual(cures, [667833, 667842])
        fights = [row[0] for row in chain if row[2] == status_cure.CONFUSION_FIGHT_REASON]
        self.assertEqual(fights, [667850, 667886, 667898, 667906, 667915, 667926])
        self.assertTrue(all(row[1] == "8" for row in chain if row[2] == status_cure.CONFUSION_FIGHT_REASON))
        # The fight is an attack of the registry against a T2 fear caster (SCARE): the owner's
        # 2026-11-11 Heroism is drunk before it while not hero (heroism_potion.fight_filter).
        heroism = [row[0] for row in chain if row[2] == heroism_potion.FEAR_CASTER_REASON]
        self.assertEqual(heroism, [667859, 667937])
        # Below the low-HP line the heal-first potion stays (667871 HP 89, 667948 HP 103 of 214).
        cures = [row[0] for row in _quaffs(self.rows) if row[2] in CURE_REASONS]
        self.assertEqual(cures, [667833, 667842, 667871, 667948])  # 4 of the recorded 12


if __name__ == "__main__":
    unittest.main()
