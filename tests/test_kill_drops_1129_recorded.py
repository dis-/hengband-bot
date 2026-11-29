"""The drops of the bot's own kills before a non-urgent *Destruction* and before a planned exit
(supervisor 2026-11-29, kill_drops).

Owner 2026-11-29 (verbatim): 「今のbotの特性からすると床落ちアイテムの回収よりは敵を倒すほうが得意で、
どちらもあまり効率が良くない。効率化のためにはどちらかを良くする改良が必要である。」  kill_drops (the
kill drops of the floor), destruction_loot (the kept kill drops join the fetch's valuables, within
its bound and danger line) and hunt_items ``walk_key`` (the kept kill drops after the hunt piles,
the pack not full, before a planned exit).

Recorded (tests/extract_kill_drops_1129_fixture.py):

* ``c225-94f``: n1-c life-225 (Magic-Eater CL46), Angband 94F, turns 8406640-8407220.  On
  8407154 the rocket's victim 「…は死んだ。」 (race 1024) dropped a Staff of Speed at (25,40) and a
  book at (26,39); a shield at (26,40) came into view on 8407172.  The fetch before the use on the
  sensed T1 walked to the staff (a power at its cap, which the loot owner does not take), and on
  8407172 at (25,40) the absorbed *Destruction* ('mA3', declined "no-valuable") erased the book
  and the shield 1 off.
* ``b423-48f``: n1-b life-423, Angband 48F, turns 5485291-5485753: the emergency ladder's
  *Destruction* (policy_combat ``_emergency_item``) with eleven hostiles in view, the drops of the
  kills of 5485700 within 7.
* ``c225-95f``: n1-c life-225, Angband 95F, turns 9070710-9071082: the dragons' kills, their
  loot walked to until the pack was full (23), then the pack-full Recall ('rj') with the kept drops
  1-3 off.

The boards are replayed as recorded through ``choose_key``, one decision a turn, each decision
completed as the executor would (as tests/test_loot_before_destruction_1128_recorded.py).

DECLARED CONSTRUCTED:
* the absorbed-power lists (``_me_device_lists``) are those of the lives' newest town-arrival
  checkpoints when copied (n1-c life-225 turn 9258071, n1-b life-423 turn 8510855; the snapshot log
  does not carry them), so some prefix boards choose another power than live did; the boards of
  the scenes asked are live's (asserted);
* ``replay`` with ``before=True``: the boards before the one asked are decided without the kept
  kill drops (kill_drops ``kept_piles`` empty), so the policy's memory is the one live had;
* ``test_a_a_worse_floor_...``: the danger line's baseline (destruction_loot ``MEMORY``
  "baseline") is set on the board asked with the haste the walk began with, and the haste read
  ended, so that one signal alone differs (as tests/test_n1c_224_loot_danger_1128_recorded.py);
* ``test_c_..._a_free_slot``: one pack item (the Staff of Sleep Monster, slot p) is taken off the
  board asked and the pack-full return latched there (return_start ``start``): the pack-full return
  whose pack had room again by the time its Recall was due.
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

from hengbot import destruction_loot, destruction_use, haste_read, kill_drops, return_start
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "kill-drops-1129"
DESTRUCTION_KEY = "mA3"
STAFF, BOOK, SHIELD = Position(25, 40), Position(26, 39), Position(26, 40)
LIVES = {"c225-94f": "n1c-225", "c225-95f": "n1c-225", "b423-48f": "n1b-423"}


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class KillDrops1129RecordedTest(unittest.TestCase):

    def setUp(self):
        # DECLARED CONSTRUCTED (supervisor 2026-11-29, destruction_loot ``target_closes``): the
        # walks these scenes ask are the ones a sleeping target allows; their targets were awake
        # within reach of the player's cell, which now makes the use at once
        # (tests/test_no_loot_walk_awake_t1_1129_recorded.py asks that).
        patcher = mock.patch.object(destruction_loot, "target_closes", return_value=False)
        patcher.start()
        self.addCleanup(patcher.stop)

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = {floor: [json.loads(line) for line in _xz(f"boards-{floor}.jsonl.xz").splitlines()
                              if line.strip()] for floor in LIVES}
        cls.live = {}
        for floor in LIVES:
            rows = {}
            for turn, reason, key in json.loads(_xz(f"live-{floor}.json.xz")):
                rows.setdefault(turn, (reason, key))
            cls.live[floor] = rows
        cls.lists = {life: json.loads(_xz(f"me-device-lists-{life}.json.xz")) for life in set(LIVES.values())}

    def replay(self, floor, asked, *, before=False):
        """Replay ``floor`` to the board before ``asked``: (policy, the asked raw board with the
        executor's completion, the (turn, reason, key) decided before)."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        boards = self.boards[floor]
        start = parse_snapshot(copy.deepcopy(boards[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists[LIVES[floor]].items()}
        decided, previous, seen = [], None, set()
        for raw in boards:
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
                if before:
                    # DECLARED CONSTRUCTED (module docstring): the prefix decided as before.
                    stack.enter_context(mock.patch.object(kill_drops, "kept_piles", return_value=frozenset()))
                key = self.decide(policy, raw)[1]
            decided.append((raw["turn"], policy.last_reason, key))
            previous = policy.last_reason if key else None
            if key:
                policy.confirm_key_posted(key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def board(self, policy, raw):
        return policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))

    def decide(self, policy, raw, *, revert=False):
        board = self.board(policy, raw)
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            if revert:
                stack.enter_context(mock.patch.object(kill_drops, "kept_piles", return_value=frozenset()))
            key = policy.choose_key(board)
        return board, key, policy.last_reason

    def _cast_scene(self):
        policy, raw, decided = self.replay("c225-94f", 8407172, before=True)
        # The scene is live's: the kill (8407154), the approach and the fetch to the staff.
        for turn, reason, key in decided:
            if turn >= 8407154:
                self.assertEqual((reason, key), self.live["c225-94f"][turn], turn)
        self.assertEqual(self.live["c225-94f"][8407172], ("emergency:destruction:absorbed-power", DESTRUCTION_KEY))
        return policy, raw

    def test_a_the_kept_kill_drops_in_the_circle_are_fetched_before_the_use(self):
        policy, raw = self._cast_scene()
        board, key, reason = self.decide(policy, raw)
        self.assertEqual((reason, key), (destruction_loot.FETCH_REASON, "1"))  # to the book (26,39)
        # The board observed: the staff is a power at its cap the loot owner leaves; the book and
        # the shield it keeps, both in the circle of the use due.
        self.assertEqual(kill_drops.piles(policy, board), {STAFF, BOOK, SHIELD})
        self.assertEqual(kill_drops.kept_piles(policy, board), {BOOK, SHIELD})
        self.assertTrue(all(destruction_use.in_worst_radius(board, position) for position in (BOOK, SHIELD)))

    def test_a_reverted_the_use_erases_them(self):
        policy, raw = self._cast_scene()
        board, key, reason = self.decide(policy, raw, revert=True)
        self.assertEqual((reason, key), ("emergency:destruction:absorbed-power", DESTRUCTION_KEY))
        self.assertEqual(destruction_loot.declined(policy, board), "no-valuable")

    def test_a_a_worse_floor_makes_the_use_at_once(self):
        policy, raw = self._cast_scene()
        board = self.board(policy, raw)
        memory = destruction_loot._memory(policy, board)
        self.assertIsNotNone(memory["fetch"])
        # DECLARED CONSTRUCTED (module docstring): the walk began hasted, the haste read ended.
        memory["baseline"] = (destruction_loot._awake_shown(board), True)
        with mock.patch.object(haste_read, "hasted", return_value=False):
            board, key, reason = self.decide(policy, raw)
        self.assertEqual((reason, key), ("emergency:destruction:absorbed-power", DESTRUCTION_KEY))
        self.assertEqual(destruction_loot.declined(policy, board), destruction_loot.WORSENED_CAUSE)

    def test_b_the_urgent_use_is_made_at_once(self):
        policy, raw, _decided = self.replay("b423-48f", 5485753)
        board, key, reason = self.decide(policy, raw)
        kept = kill_drops.kept_piles(policy, board)
        self.assertTrue(kept)
        self.assertTrue(any(destruction_use.in_worst_radius(board, position) for position in kept))
        self.assertEqual((reason, key), self.live["b423-48f"][5485753])
        self.assertEqual(key, DESTRUCTION_KEY)
        report = destruction_use.use_report(policy)
        self.assertEqual(report["rung"], "policy_combat._emergency_item")
        self.assertNotIn("loot", report)  # the immediate-survival use never asks the fetch

    def test_c_the_pack_full_recall_leaves_them_unchanged(self):
        policy, raw, _decided = self.replay("c225-95f", 9070985)
        board, key, reason = self.decide(policy, raw)
        self.assertEqual((reason, key), ("return:recall", "rj"))
        self.assertEqual(len(board.inventory), 23)
        self.assertEqual(kill_drops.kept_piles(policy, board),
                         {Position(6, 2), Position(6, 5), Position(6, 6), Position(6, 8), Position(7, 4)})

    def test_c_a_planned_return_with_a_free_slot_fetches_them_first(self):
        for revert in (False, True):
            policy, raw, _decided = self.replay("c225-95f", 9070985)
            # DECLARED CONSTRUCTED (module docstring): one slot free, the pack-full return latched.
            raw["inventory"] = [item for item in raw["inventory"] if item.get("slot") != "p"]
            return_start.start(policy, "pack-full")
            board, key, reason = self.decide(policy, raw, revert=revert)
            if revert:
                self.assertEqual((reason, key), ("return:recall", "rj"))
            else:
                # West to the kept drop at (6,6), 1 off (the nearest with (6,8)).
                self.assertEqual((reason, key), ("return:seek-loot", "4"))

    def test_the_kill_lines_name_the_dead(self):
        self.assertEqual(kill_drops._kill_line_name("レッド・ドラゴンは死んだ。"), "レッド・ドラゴン")
        self.assertEqual(kill_drops._kill_line_name("せっかくだからオークを葬り去った。 <x2>"), "オーク")
        self.assertEqual(kill_drops._kill_line_name("You have slain the cave orc."), "the cave orc")
        self.assertIsNone(kill_drops._kill_line_name("オークは恐怖して逃げ出した！"))


if __name__ == "__main__":
    unittest.main()
