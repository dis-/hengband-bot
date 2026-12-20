"""n1-b life-461, Angband 88F, 2026-12-19 17:03:11 (turns 4847026-4847365): five wall-digging
sounds, then 『破壊スル者』 killed the character from full HP in one player turn.

Coordinator 2026-12-19: on 50F+ a board whose new lines have the wall-digging sound
(monster-move.cpp:306-311 「ギシギシいう音が聞こえる。」, repeats read through game_messages) while no
awake hostile is in view or sensed asks for the full detection before the next step, and the haste
upkeep reads the sound within threat_projection's pressure window as a sensed awake hostile
(owner 2026-11-24 「探索中の加速は今のまま（戦闘時だけ）」: a wall-digger closing in unseen is a combat
warning).  Race 855 (level 94, speed +20, KILL_WALL, EMPTY_MIND, not EVIL) was on no board.

DECLARED REPLAY: the capture's boards (tests/extract_digging_sound_1219_fixture.py) are primed in
order into a fresh production policy (tests.support.recorded ``_policy``), each also given to
wall_digger_sound ``observe`` (choose_key's own observer; ``prime`` does not run it); the boards are
not decided open loop (a cast the record did not make would land falsely).  The asked board is
decided by a copy of that policy through ``choose_key`` (the haste rows through
haste_sustain ``after_ladder``, the upkeep's real entry, with the live decision ``explore``).
Given from the live record, not replayed: the Magic-Eater's shown device lists (``_me_device_lists``
of the capture's policy-state, a checkpoint of about 4846767), the absorbed powers' landed uses before
the asked board (``_me_power_floor`` of the same checkpoint, the last all-monster detection landed at
4846653 on (28,34), and the decision log's Detect Evil of 4846856, ``LIVE_REDETECT``) and the rod
wait's give-up of 4845952 (bot-stderr.log, ``GIVEN_UP_TURN``).  Given by hand: the absorbed rod
charging (``ROD_CHARGING``, derived there; the checkpointed list still shows it ready, which
``test_rod_ready_casts`` asks), and the detection landed on the first sound board (``_landed_at``).
The revert patches the sound's three readers to main's answer (no sound).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run
# DECLARED CONSTRUCTED (2026-12-20): the max HP row of 80F+ and the level row of 45-49F taken as met
# for the recorded boards (tests/support/growth_rows.py); the boards themselves are unchanged.
from tests.support.growth_rows import setUpModule, tearDownModule  # noqa: F401,E402

import contextlib
import copy
import io
import json
import lzma
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from hengbot import deep_detection_rod, haste_sustain, me_powers, wall_digger_sound
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "digging-sound-1219" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
# The player-turn boards (the capture also holds one absorbed-power list screen, not a board).
BOARDS = [raw for raw in CASE["boards"] if raw.get("type") == "player_turn"]
FIRST_SOUND = 4847026          # 「ギシギシいう音が聞こえる。」
SECOND_SOUND = 4847089
MARKED_SOUND = 4847156         # 「ギシギシいう音が聞こえる。 <x2>」, unhasted (speed +0 since 4847081)
AFTER_FIRST = 4847073          # no sound
OUT_OF_WINDOW = 4847334        # 103 game turns after the sound of 4847231 (window 100 at +0)
DIGGER_CAST = "me-power:" + wall_digger_sound.DETECT_TRIGGER + ":detect-all"


def _index(turn):
    return next(index for index, raw in enumerate(BOARDS) if raw["turn"] == turn)


def _uses(floor, before):
    """The live floor memory's uses landed before game turn ``before``: the checkpointed record
    (``_me_power_floor``, written at 4846767) and the Detect Evil the decision log shows landing
    after it (``LIVE_REDETECT``)."""
    memory = CASE["me_power_floor"]
    uses = [me_powers.Use(served=tuple(use["served"]), used=tuple(use["used"]), trigger=use["trigger"],
                          position=Position(y=use["position"][0], x=use["position"][1]),
                          turn=use["turn"], reason=use["reason"], key=use["key"])
            for use in memory["uses"] if use["turn"] < before]
    uses.extend(use for use in (LIVE_REDETECT,) if use.turn < before)
    return me_powers.FloorMemory(floor=floor, turn=uses[0].turn, uses=uses)


# The decision log at 4846856: ``me-power:deep-explore-redetect:detect-all:powerful`` then, the same
# game turn, ``me-power:deep-explore-redetect:detect-evil`` 'mAp' from (37,57), which landed
# (4846860 「邪悪なる生物の存在を感じとった！」).  The checkpoint above was written before it.
LIVE_REDETECT = me_powers.Use(served=("staff", 15), used=("staff", 15), trigger="deep-explore-redetect",
                              position=Position(y=37, x=57), turn=4846856,
                              reason="me-power:deep-explore-redetect:detect-evil", key="mAp")
# The absorbed Rod of Detection (1 rod) cast at 4846653 charges 1 of 1 on every asked board: the
# 4846856 cast of it fell back to Detect Evil, and rod_recharge ``absorbed_ready_ticks`` gives a
# single rod 1584 / ((30 + adj_mag_mana) * 11 // 30) ticks unrested: at least 72 (720 game turns, at
# the highest INT), past the
# death at 4847365.  The checkpointed list (shown at 4846665) still shows it ready: set by hand.
ROD_CHARGING = 1
# The live give-up (bot-stderr.log: ``<deep-detection-rod:wait-given-up> turn 4845952 at (35,19): 3
# rests in a row ended by the game``), which nothing after it reset (the 4846653 cast was the
# safe-now layer's, not this rung's).
GIVEN_UP_TURN = 4845952


def _lists(rod_charging):
    lists = copy.deepcopy(CASE["me_device_lists"])
    for row in lists["rod"][1]:
        if row["name"] == "全感知":
            row["charging"] = rod_charging
    return {kind: (entry[0], entry[1]) for kind, entry in lists.items()}


def _reverted():
    return (mock.patch.object(me_powers, "digger_detection_due", return_value=False),
            mock.patch.object(deep_detection_rod, "_digger_undetected", return_value=False),
            mock.patch.object(wall_digger_sound, "pressing", return_value=False))


def primed(turn, *, extra_uses=(), rod_charging=ROD_CHARGING, edit=None):
    """(policy, snapshot) of the board of ``turn``: every board before it primed (module docstring)."""
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    stop = _index(turn)
    snapshot = None
    for index, raw in enumerate(BOARDS[:stop + 1]):
        raw = copy.deepcopy(raw)
        if index == stop and edit is not None:
            edit(raw)
        parsed = parse_snapshot(raw, MONRACE)
        if index == 0:
            policy._skill_exp_cache = (0, 0, parsed.player.level, policy._town_visit_epoch)
        snapshot = policy._with_grid_memory(policy.with_known_skill_exp(parsed))
        policy._begin_map_predicate_cache(snapshot)
        if index < stop:
            policy.prime(snapshot)
            wall_digger_sound.observe(policy, snapshot)
    memory = _uses(snapshot.floor_key, turn)
    memory.uses.extend(extra_uses)
    setattr(policy, me_powers.MEMORY, memory)
    policy._me_device_lists = _lists(rod_charging)
    setattr(policy, deep_detection_rod.MEMORY, {
        "floor": snapshot.floor_key, "pending": None, "failed": {}, "wait": None,
        "given_up": True, "given_up_turn": GIVEN_UP_TURN, "rest": None})
    return policy, snapshot


def decide(turn, *, revert=False, patches=(), **kwargs):
    """(reason, key) the board of ``turn`` is decided with."""
    with contextlib.ExitStack() as stack:
        for patch in (*(_reverted() if revert else ()), *patches):
            stack.enter_context(patch)
        policy, snapshot = primed(turn, **kwargs)
        probe = copy.deepcopy(policy)
        probe._begin_map_predicate_cache(snapshot)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            key = probe.choose_key(snapshot)
        return probe.last_reason, key


def haste(turn, *, revert=False):
    """(reason, key) of the haste upkeep on the board of ``turn`` in place of the live ``explore``."""
    with contextlib.ExitStack() as stack:
        if revert:
            for patch in _reverted():
                stack.enter_context(patch)
        policy, snapshot = primed(turn)
        wall_digger_sound.observe(policy, snapshot)
        policy.last_reason = "explore"
        key = haste_sustain.after_ladder(policy, snapshot, "4")
        return policy.last_reason, key


def _landed_at(turn):
    """The full detection the fix asks on the board of ``turn``, landed (given by hand: the record
    has no such cast)."""
    raw = BOARDS[_index(turn)]
    snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
    return me_powers.Use(served=("rod", 6), used=("rod", 6), trigger=wall_digger_sound.DETECT_TRIGGER,
                         position=snapshot.player.position, turn=turn, reason=DIGGER_CAST, key="UCg")


def _digger_reason(reason) -> bool:
    return any(name in (reason or "") for name in wall_digger_sound.REASONS)


DIRECTORIES = []
WAIT = (wall_digger_sound.WAIT_REASON, "R10\r")


class DiggingSound1219RecordedTest(unittest.TestCase):
    def test_the_record(self):
        sounds = [(raw["turn"], line) for raw in BOARDS for line in raw.get("messages") or ()
                  if line.startswith("ギシギシいう音が聞こえる。")]
        self.assertEqual([turn for turn, _line in sounds],
                         [4847026, 4847089, 4847156, 4847231, 4847346], sounds)
        self.assertEqual(sounds[2][1], "ギシギシいう音が聞こえる。 <x2>")
        live = {turn: reason for turn, reason, _key in CASE["decisions"]}
        self.assertEqual(live[FIRST_SOUND], "trigger-autodestroy")
        self.assertEqual(live[MARKED_SOUND], "explore")

    def test_first_sound_waits_for_the_rod(self):
        self.assertEqual(decide(FIRST_SOUND), WAIT)

    def test_first_sound_revert_walks_on(self):
        reason, key = decide(FIRST_SOUND, revert=True)
        self.assertFalse(_digger_reason(reason), (reason, key))
        self.assertNotEqual(key, "R10\r")

    def test_the_old_give_up_would_hold(self):
        # Without the re-open the 4845952 give-up holds and the board walks on (main's answer).
        held = mock.patch.object(deep_detection_rod, "_reopened_by_sound", return_value=False)
        reason, key = decide(FIRST_SOUND, patches=(held,))
        self.assertNotEqual((reason, key), WAIT)

    def test_rod_ready_casts(self):
        # The rod set ready by hand (the checkpointed list's reading): the absorbed rod is cast.
        reason, key = decide(FIRST_SOUND, rod_charging=0)
        self.assertTrue(reason.startswith(DIGGER_CAST), (reason, key))
        reason, key = decide(FIRST_SOUND, rod_charging=0, revert=True)
        self.assertFalse(_digger_reason(reason), (reason, key))

    def test_detected_then_walks_and_the_next_sound_asks_again(self):
        landed = _landed_at(FIRST_SOUND)
        reason, key = decide(AFTER_FIRST, extra_uses=(landed,))
        self.assertFalse(_digger_reason(reason), (reason, key))
        self.assertEqual(decide(SECOND_SOUND, extra_uses=(landed,)), WAIT)
        reason, key = decide(SECOND_SOUND, extra_uses=(landed,), revert=True)
        self.assertFalse(_digger_reason(reason), (reason, key))

    def test_marked_sound_renews_the_haste(self):
        reason, key = haste(MARKED_SOUND)
        self.assertEqual(reason, wall_digger_sound.HASTE_REASON + ":absorbed-power")
        self.assertNotEqual(key, "4")
        self.assertEqual(haste(MARKED_SOUND, revert=True)[1], "4")

    def test_out_of_the_window_no_haste(self):
        self.assertEqual(haste(OUT_OF_WINDOW)[1], "4")

    def test_above_50f_unchanged(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the asked board's level set to 49 (and every
        # board before it read on 88F); the sound memory is the 50F+ floors' only.
        def shallow(raw):
            raw["floor"]["level"] = 49
        self.assertEqual(decide(FIRST_SOUND, edit=shallow), decide(FIRST_SOUND, edit=shallow, revert=True))

    def test_awake_hostile_shown_unchanged(self):
        # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the detected フローティング・アイ set awake.
        def awake(raw):
            for index in range(len(raw["detected_monsters"])):
                raw["detected_monsters"][index]["asleep"] = False
        self.assertEqual(decide(FIRST_SOUND, edit=awake), decide(FIRST_SOUND, edit=awake, revert=True))


if __name__ == "__main__":
    unittest.main()
