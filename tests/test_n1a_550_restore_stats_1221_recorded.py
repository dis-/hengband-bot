"""A drained stat of any class holds the departure until its Restore potion is bought (2026-12-21).

Owner 2026-12-21 02:30 「n1-a 下がった能力値を直さずダンジョンに潜った」 and 「呪文に使う能力値も戻ってない」.
n1-a life-550 (Amberite Chaos-Warrior Lv49, build of 2026-12-21) stood in the town with all six
stats drained (bot-json-output ``drained``: stat_cur < stat_max): the sheet's base (``max``) INT
18/130 was shown as 16, CON 18/120 as 18/129 against 18/190 undrained (max HP 797; 1007 on
2026-12-20).  At the Alchemist (turn 13530722, 27,894 gold) the shelf held Restore STR, INT, DEX,
CON and CHR at 435 (326 discounted) and the visit left without one (``shop:observe-and-leave``);
the visit departed at 13533012 (``town:repetition-depart:recall``).  The departure leaf
``casting_stat_restored`` read only a Magic-Eater's absorbed powers (casting_stat_drain
``applies``), so it was met for this class whatever was drained.

Now (casting_stat_drain ``departure_ready``): for every class the leaf holds while a drained stat
has no carried Restore potion (policy_shop ``_needs_stat_restore``); its rescues stay the untried
suppliers and the cross-town trip, else the town end departs with it recorded.

Recorded (tests/fixtures/n1a-550-restore-stats-1221.json.xz, from the state tail named in its
``source``): the Alchemist's page and the departure board, decided in order on ONE production
policy.  Nothing is constructed; the policy starts fresh (the capture has no town-arrival
checkpoint), and the skill list it would ask for (~f) is given as known; both declared here.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import casting_stat_drain
from hengbot.model import STORE_ALCHEMIST, TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-restore-stats-1221.json.xz"
ALCHEMIST_TURN = 13530722
DEPART_TURN = 13533012


class RestoreStats1221RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        with lzma.open(FIXTURE, "rt", encoding="utf-8") as stream:
            record = json.load(stream)
        cls.policy = policy = _policy(Path(scratch.name), load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc"))
        cls.boards = [parse_snapshot(raw, policy._monrace_knowledge) for raw in record["boards"]]
        # DECLARED BY HAND: the skill list the fresh policy would ask for with ~f is known.
        policy._skill_exp_cache = (0, 0, cls.boards[0].player.level, policy._town_visit_epoch)
        cls.boards = [policy.with_known_skill_exp(board) for board in cls.boards]
        cls.decisions = []
        for board in cls.boards:
            ready = casting_stat_drain.departure_ready(policy, board)
            # DECLARED: the page's pick is read from the selector the in-store buy composes
            # (policy_shop ``_next_purchase``); the fresh policy holds no store visit, so its
            # choose_key on the page continues out of the observed shop.
            pick = policy._next_purchase(board) if board.store is not None else None
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            policy.confirm_key_posted(key)
            cls.decisions.append((board, ready, key, policy.last_reason, pick))

    def test_record(self):
        alchemist, depart = self.boards
        self.assertEqual((alchemist.turn, alchemist.store.store_type), (ALCHEMIST_TURN, STORE_ALCHEMIST))
        self.assertEqual(depart.turn, DEPART_TURN)
        self.assertEqual(set(depart.player.drained_stats), set(RESTORE_POTION_SVAL_BY_STAT))
        self.assertGreater(depart.player.gold, 26000)
        on_shelf = {item.sval for item in alchemist.store.items if item.tval == TVAL_POTION}
        self.assertLessEqual({RESTORE_POTION_SVAL_BY_STAT[s] for s in ("str", "int", "dex", "con", "chr")},
                             on_shelf)

    def test_the_alchemist_sells_a_drained_stats_restore(self):
        _board, ready, _key, _reason, pick = self.decisions[0]
        # Live: shop:observe-and-leave with the five Restore potions on the shelf and 27,894 gold.
        self.assertFalse(ready)
        # Live: every Restore refused full-pack-nonstacking (4 free slots, the reserve 4).
        self.assertIsNotNone(pick)
        self.assertEqual((pick.tval, pick.sval), (TVAL_POTION, RESTORE_POTION_SVAL_BY_STAT["str"]))

    def test_the_drained_character_does_not_depart(self):
        _board, ready, key, reason, _pick = self.decisions[1]
        # Live: town:repetition-depart:recall with the leaf met.
        self.assertFalse(ready)
        self.assertFalse((reason or "").startswith(("town:repetition-depart", "town:recall-to-")), (key, reason))


if __name__ == "__main__":
    unittest.main()
