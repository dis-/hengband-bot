"""n1-c life-224's death on Angband 95F: the fetch before *Destruction* bounded by danger, and the
telepathy-blind sleeper the remembered approach dropped (supervisor 2026-11-28).

destruction_loot ``worsened`` (the danger bound: a hostile shown awake that was not, the haste of
the walk's beginning ended, an unseen actor) and destruction_use ``unsensed_sleeper`` with
threat_tiers ``remembered_approach_key`` (a lost EMPTY_MIND / WEIRD_MIND sleeper held at its
detected cell for the use).

Recorded (tests/extract_n1c_224_loot_danger_1128_fixture.py), n1-c life-224 (zombie Magic-Eater
CL47, HP 998, permanent +26):

* turn 9050716 at (51,63): the absorbed detection showed 巨大戦艦『グレート・シング』 (race 1345,
  EMPTY_MIND) asleep at (35,60); the approach walked to (48,60), 13 off, and on 9050725 dropped
  it (live 'explore' '9').
* turn 9050827 at (29,77): the use on the sensed hound pack was due and the fetch began ('1'); on
  9050830 a ジュリアンのヘルハウンド came awake into the telepathy at (49,76) and live walked on
  ('4'), 37 decisions in all, until the unseen Great Thing's mana bolt (280) and rocket killed
  the player on 9050926.
* 9050864 「動きの素早さがなくなったようだ。」 (the haste ended), 9050916 「それIS APPROACHING FAST.」,
  9050926 「何かが魔力の矢の呪文を唱えた。」.

The boards are replayed as recorded through ``choose_key``, one decision a turn, each decision
completed as the executor would (as tests/test_loot_before_destruction_1128_recorded.py).

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``) are those of the life's town-arrival checkpoint
  20261128-211050 (turn 9002081; the snapshot log does not carry them);
* ``replay`` with ``held_sleeper=False``: the prefix is decided without the held sleeper
  (destruction_use ``unsensed_sleeper`` False), so the boards after 9050725 are the ones live saw
  (with it the use is made on 9050725 and the later boards are no longer live's);
* ``fetch_rules_asked``: deep_t1_verdict's refusal of the fetch let through, the approach let
  walk under a committed leave and choose its subject afresh on each board (2026-12-01);
* the ``test_c`` cases set the danger bound's baseline (``MEMORY`` "baseline") on the board they
  ask, so that one signal alone differs.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import deep_t1_verdict, destruction_loot, destruction_use, haste_read, hunt_target, threat_tiers
from hengbot.model import Position, game_distance, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-224-loot-danger-1128"
DESTRUCTION_KEY = "mA3"
GREAT_THING = 1345
GREAT_THING_CELL = Position(35, 60)


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1c224LootDanger1128RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-95f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, asked, *, held_sleeper=True):
        """Replay the floor to the board before ``asked``: (policy, the asked raw board with the
        executor's completion, the (turn, reason, key) decided before)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        start = parse_snapshot(copy.deepcopy(self.boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous, seen = [], None, set()
        for raw in self.boards:
            if raw["turn"] in seen:
                continue
            seen.add(raw["turn"])
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = len(seen)
                raw["_completed_operation_owner"] = previous
            if raw["turn"] == asked:
                return policy, raw, decided
            with contextlib.ExitStack() as stack:
                if not held_sleeper:
                    # DECLARED CONSTRUCTED (module docstring): the prefix as live decided it.
                    stack.enter_context(mock.patch.object(
                        destruction_use, "unsensed_sleeper", return_value=False))
                key = self.decide(policy, raw)[1]
            decided.append((raw["turn"], policy.last_reason, key))
            previous = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def board(self, policy, raw):
        return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))

    def decide(self, policy, raw):
        board = self.board(policy, raw)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return board, key, policy.last_reason

    def fetch_rules_asked(self):
        """DECLARED CONSTRUCTED: deep_t1_verdict (coordinator 2026-12-01) lets destruction_loot be
        asked on this floor, so that its own rules are what these tests ask (with the verdict the
        T1s that can act refuse every fetch first: tests/test_deep_t1_verdict_1201_recorded)."""
        patcher = mock.patch.object(deep_t1_verdict, "loot_first", lambda *args: True)
        patcher.start()
        self.addCleanup(patcher.stop)
        # And the approach walks as live did under a committed leave (2026-12-01, n1-b life-424
        # 66F: no approach walks against the verdict's leave, threat_tiers ``_verdict_leaves``).
        patcher = mock.patch.object(threat_tiers, "_verdict_leaves", lambda *args: False)
        patcher.start()
        self.addCleanup(patcher.stop)
        # And the approach chooses its subject on each board as live did (2026-12-01, n1-b life-424
        # 81F: the approach keeps one subject for the floor visit, deep_t1_verdict
        # ``approach_commit``).
        for name, value in (("approach_commit", lambda *args: None),
                            ("set_approach_commit", lambda *args: None)):
            patcher = mock.patch.object(deep_t1_verdict, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_a_the_awake_pack_makes_the_use_where_it_is_due(self):
        # Supervisor 2026-11-29 (destruction_loot ``target_closes``): the use on the awake sensed
        # hound pack is made on the board it is due, with no fetch to begin (live walked 37
        # decisions there; the next test asks the danger line of that walk).
        self.fetch_rules_asked()
        policy, raw, decided = self.replay(9050827, held_sleeper=False)
        board, key, reason = self.decide(policy, raw)
        self.assertEqual(self.live[9050827], (destruction_loot.FETCH_REASON, "1"))
        self.assertEqual((reason, key), ("emergency:destruction:absorbed-power", DESTRUCTION_KEY))
        self.assertEqual(destruction_loot.declined(policy, board), destruction_loot.AWAKE_TARGET_CAUSE)
        with mock.patch.object(destruction_loot, "target_closes", return_value=False):
            policy, raw, decided = self.replay(9050827, held_sleeper=False)
            board, key, reason = self.decide(policy, raw)
        self.assertEqual((reason, key), (destruction_loot.FETCH_REASON, "1"))

    def test_a_a_hostile_waking_ends_the_fetch_before_the_destruction(self):
        # DECLARED CONSTRUCTED (module docstring): the walk the awake-target rule now refuses
        # (``test_a_the_awake_pack_...``), let through so that the danger line alone is asked.
        self.fetch_rules_asked()
        patcher = mock.patch.object(destruction_loot, "target_closes", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)
        policy, raw, decided = self.replay(9050830, held_sleeper=False)
        # The prefix is live's from the second approach on (9050815-9050827).
        for turn, reason, key in decided:
            if turn >= 9050815:
                self.assertEqual((reason, key), self.live[turn], turn)
        self.assertEqual(decided[-1][1:], (destruction_loot.FETCH_REASON, "1"))
        began = self.board(policy, next(r for r in self.boards if r["turn"] == 9050827))
        before = self.board(policy, raw)
        baseline = destruction_loot._awake_shown(began)
        self.assertEqual(len(baseline), 13)
        new = [(m.name, m.position) for m in before.detected_monsters
               if (m.index, m.race_id) in destruction_loot._awake_shown(before) - baseline]
        self.assertEqual(new, [("ジュリアンのヘルハウンド", Position(49, 76))])

        board, key, reason = self.decide(policy, raw)
        # Recorded: ('destruction-loot:fetch', '4'), the walk away from the use's cell.
        self.assertEqual(self.live[9050830], (destruction_loot.FETCH_REASON, "4"))
        self.assertFalse(reason.startswith("destruction-loot:"), reason)
        self.assertEqual(destruction_loot.declined(policy, board), destruction_loot.WORSENED_CAUSE)
        # The approach steps back to (29,77), where the use was due on 9050827.
        self.assertEqual((reason, key), ("sensed-t1:approach-destruction", "9"))

    def test_b_the_telepathy_blind_sleeper_in_reach_is_destroyed(self):
        policy, raw, decided = self.replay(9050725)
        self.assertEqual(decided[-1][1:], ("sensed-t1:approach-destruction", "7"))
        board = self.board(policy, raw)
        self.assertNotIn(GREAT_THING, [m.race_id for m in (*board.visible_monsters, *board.detected_monsters)])
        self.assertTrue(hunt_target.telepathy_unsensed(policy, GREAT_THING))
        self.assertEqual(game_distance(board.player.position, GREAT_THING_CELL), destruction_use.GUARANTEED_RADIUS)

        board, key, reason = self.decide(policy, raw)
        # Recorded: ('explore', '9'): the approach dropped it, the player died to it on 9050926.
        self.assertEqual(self.live[9050725], ("explore", "9"))
        self.assertEqual((key, reason), (DESTRUCTION_KEY, "emergency:destruction:absorbed-power"))

    def _bound(self, asked, *, hasted):
        policy, raw, _decided = self.replay(asked, held_sleeper=False)
        board = self.board(policy, raw)
        haste_read.observe(policy, board)
        memory = destruction_loot._memory(policy, board)
        # DECLARED CONSTRUCTED (module docstring): the baseline of this very board.
        memory["baseline"] = (destruction_loot._awake_shown(board), hasted)
        memory["fetch"] = board.player.position
        memory["withheld"] = False
        return policy, board

    def test_c_the_haste_ending_is_worse(self):
        policy, board = self._bound(9050864, hasted=True)
        self.assertIn("動きの素早さがなくなったようだ。", board.messages)
        self.assertFalse(haste_read.hasted(policy, board))
        self.assertTrue(destruction_loot.worsened(policy, board))
        policy, board = self._bound(9050860, hasted=True)
        self.assertTrue(haste_read.hasted(policy, board))
        self.assertFalse(destruction_loot.worsened(policy, board))

    def test_c_an_unseen_speaker_and_an_unseen_caster_are_worse(self):
        for turn, line in ((9050916, "それIS APPROACHING FAST."), (9050926, "何かが魔力の矢の呪文を唱えた。")):
            policy, board = self._bound(turn, hasted=False)
            self.assertIn(line, board.messages)
            self.assertTrue(destruction_loot.worsened(policy, board), turn)
        policy, board = self._bound(9050920, hasted=False)
        self.assertFalse(destruction_loot.worsened(policy, board))


if __name__ == "__main__":
    unittest.main()
