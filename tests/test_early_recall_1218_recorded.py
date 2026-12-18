"""n1-b life-460's early Recall at Angband 80-90F (2026-12-18).

Owner 2026-12-18 (verbatim): 「n1-bの動きをしばらく見ていたが、帰還があまりにも早くないか？」, and on the
Sky Drake 21 cells off: 「21マス先のスカイドレイクはまさに強力発動破壊で排除して探索を続ける例ではないか？」.
Owner 2026-12-14: 「80F以降探索の効率化を進める必要がある。安全を損なわないことが前提だが、無駄な移動を
省き、報酬の良いモンスターを可能な限り倒し、アイテムの回収率を高めなければならない。」

Measured (the coordinator, 2026-12-18): 9 of n1-b's last 13 dives lasted under a minute;
``stuck:deep-recall`` ended 22/115, 7/54 and 5/13 of its 80F+ floors on the last three builds; the
median HP at those reads was 96%; 15 of the 24 reads were ``leave-no-safe-approach`` whose
threatening T1 was remembered, not shown, its casts of one player turn reaching the HP, the
telepathy proving it 21 or more off.

The causes (deep_t1_verdict ``threatens_now`` / ``_lethal_reach``, destruction_use
``walk_step`` / ``approach_cell``): a lethal caster threatened at any distance, and the walk to a
use went to the sure radius 13 only, never to the powered circle's 18, so the verdict fell to
``LEAVE``.

DECLARED REPLAY: each floor visit (tests/fixtures/early-recall-1218, tests/extract_early_recall_1218_fixture.py)
is given to a fresh production policy (tests.support.recorded ``_policy``) in order
(``_with_grid_memory``, ``prime`` and the live per-decision observer of the 50F+ T1s,
t1_spell_range ``refresh_zone``); no board is changed.  Not replayed: the absorbed power list (a
separate record of the stream), so the absorbed *Destruction* the live bot held and cast through
Powerful Activation on these floors (its arrival lines: ``emergency:destruction:powered`` ``UA3``)
is patched in as a ready charge (``MEANS``).  The revert patches the two readings back to main's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import deep_t1_verdict, destruction_use, t1_spell_range
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "early-recall-1218"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The boards of a visit asked (the last ones, up to the Recall's).
TAIL = 12


def _case(recall_turn):
    return json.loads(lzma.decompress((DIRECTORY / f"{recall_turn}.json.xz").read_bytes())
                      .decode("utf-8", "surrogateescape"))


def _means():
    """The absorbed *Destruction* the live bot held, a charge ready (the power list is not replayed)."""
    return (mock.patch.object(destruction_use, "holds_means", return_value=True),
            mock.patch.object(destruction_use, "_absorbed_key", return_value="mXa"))


def _main_lethal(policy, snapshot, monster, nearest, actions):
    """main's reading: a caster whose casts of one player turn reach the HP threatens anywhere."""
    return t1_spell_range.cast_sum(policy, snapshot, monster) >= snapshot.player.hp


def _main_approach_cell(snapshot, subject, spared, *, centre=None, powered=False):
    """main's walk: the sure radius 13 only."""
    return destruction_use.use_cell(snapshot, subject, spared, centre=centre)


def _reverted():
    return (mock.patch.object(deep_t1_verdict, "_lethal_reach", side_effect=_main_lethal),
            mock.patch.object(destruction_use, "approach_cell", side_effect=_main_approach_cell))


def replay(recall_turn, *, revert=False, tail=TAIL):
    """[(board, verdict report, reason, key)] of the visit's last ``tail`` boards: each asked of a
    copy of the policy primed with every board before it."""
    case = _case(recall_turn)
    boards = case["boards"]
    directory = tempfile.TemporaryDirectory()
    rows = []
    with contextlib.ExitStack() as stack:
        for patch in (*_means(), *(_reverted() if revert else ())):
            stack.enter_context(patch)
        policy = _policy(Path(directory.name), MONRACE)
        for index, raw in enumerate(boards):
            parsed = parse_snapshot(copy.deepcopy(raw), MONRACE)
            if index == 0:
                policy._skill_exp_cache = (0, 0, parsed.player.level, policy._town_visit_epoch)
            snapshot = policy._with_grid_memory(policy.with_known_skill_exp(parsed))
            policy._begin_map_predicate_cache(snapshot)
            if index >= len(boards) - tail:
                probe = copy.deepcopy(policy)
                probe._begin_map_predicate_cache(snapshot)
                probe.prime(snapshot)
                with contextlib.redirect_stdout(io.StringIO()):
                    key = probe.choose_key(snapshot)
                rows.append((snapshot, deep_t1_verdict.report(probe, snapshot), probe.last_reason, key))
            policy.prime(snapshot)
            t1_spell_range.refresh_zone(policy, snapshot)
    directory.cleanup()
    return case, rows




# The Sky Drake dive (2026-12-18 03:33:46, the coordinator's example): スカイ・ドレイク (race 793,
# speed +20 as the player's, two actions, breaths p95 544: 1088 against HP 747-755) remembered,
# the telepathy proving it 21 or more off; live Stone to Mud nine times, then Recall.
SKY_DRAKE = 4135325
# 『死神ももえ』 (race 1336, speed +80, 1152 a player turn against HP 762-766), 36 off on the first
# board after the detection, then remembered; live walked to the stairs and read Recall.
MOMOE = 4131507
LEAVE_REASONS = ("stuck:deep-walk", "stuck:deep-stone-to-mud", "stuck:deep-recall")


class EarlyRecall1218RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {(turn, revert): replay(turn, revert=revert)[1]
                    for turn in (SKY_DRAKE, MOMOE) for revert in (False, True)}

    def test_sky_drake_beyond_its_reach_explores_on(self):
        """Every board of the tail: PENDING and the explore (main: the leave's walk and Recall)."""
        for snapshot, report, reason, _key in self.rows[(SKY_DRAKE, False)]:
            self.assertNotEqual(report.get("kind"), deep_t1_verdict.LEAVE, snapshot.turn)
            self.assertNotIn(reason, LEAVE_REASONS, snapshot.turn)
        last = self.rows[(SKY_DRAKE, False)][-1]
        self.assertEqual(last[1]["kind"], deep_t1_verdict.PENDING)
        row = last[1]["t1s"][0]
        self.assertEqual((row["race"], row["bound"], row["nearest"]), (793, deep_t1_verdict.TELEPATHY, 21))
        self.assertGreaterEqual(row["casts"], last[0].player.hp)

    def test_sky_drake_revert_leaves(self):
        last = self.rows[(SKY_DRAKE, True)][-1]
        self.assertEqual(last[1]["reason"], deep_t1_verdict.PREFIX + "leave-no-safe-approach")
        self.assertIn(last[2], LEAVE_REASONS)

    def test_momoe_far_explores_then_leaves_within_its_reach(self):
        """36-24 off (its two spare actions of four: 18 + 2 x 3 = 24) PENDING; at 22 the leave
        and the use as before."""
        rows = [row for row in self.rows[(MOMOE, False)] if row[1].get("t1s")]
        kinds = [(row[1]["t1s"][0]["nearest"], row[1]["kind"]) for row in rows]
        far = [kind for nearest, kind in kinds if nearest > 24]
        near = [kind for nearest, kind in kinds if nearest <= 22]
        self.assertTrue(far and near)
        self.assertEqual(set(far), {deep_t1_verdict.PENDING})
        self.assertEqual(set(near), {deep_t1_verdict.LEAVE})

    def test_momoe_revert_leaves_at_36(self):
        rows = [row for row in self.rows[(MOMOE, True)] if row[1].get("t1s")]
        self.assertEqual({row[1]["kind"] for row in rows}, {deep_t1_verdict.LEAVE})


if __name__ == "__main__":
    unittest.main()
