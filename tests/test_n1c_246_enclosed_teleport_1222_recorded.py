"""n1-c life-246 (2026-12-22 00:38:02-12): the absorbed Teleportation cast on a count shown once.

n1-c life-246 (Zombie Magic-Eater Lv33, HP 657 full, Angband 38F, random quest 45) stopped with
``stuck-prompt:stuck:enclosed-teleport``.  The walled-off quest search's ladder (retreat_enclosure
``walled_off_key`` -> ``_leave_key``, 13 Teleportation scrolls above the quest floor's reserve 5) read
"Teleportation", and relocation_means put the absorbed Staff of Teleportation in the scroll's place
(no hostile could hurt the player that turn, 94% success).  Its count was read from the staff list the
game showed at turn 2408974 (テレポート 12/12), and nothing reads a list again after a cast: the bot sent
``mAe`` 14 times, 12 landings (the position jumps across the floor) and one
「呪文をうまく唱えられなかった！」, and the 14th pick found the power empty.  cmd-magiceat.cpp:409-412
prints 「その魔法は使用回数が切れている。」, erases it and asks again, so 「どの魔力を使いますか？」 stayed
open (the stop's screen shows テレポート 0/12).  The cast went out under the bare reason, written over
the cast suffix after the cast, so me_device_attacks_input, which closes that prompt with ESC when the
list shows the power empty, did not own it.

Now a composed cast marks the staff list stale (relocation_means ``cast_sent``), a stale list is no
means, the next board's head browses ``bA`` (me_powers_refresh ``resume_read_key``, no game time), and
the cast keeps the ``:absorbed-power`` owner.

Recorded: tests/fixtures/n1c-246-enclosed-teleport-1222 (tests/extract_n1c_246_enclosed_teleport_1222_fixture.py):
the 14 ``mAe`` boards, every decision of the capture, the checkpoint's shown device lists, the screen
at the stop.

DECLARED CONSTRUCTED: a fresh production policy (tests.support.recorded ``_policy``) is given the
checkpoint's device lists and ``_me_power_resume_reads`` (cli.py sets it for every process).  The
ladder's rung is asked directly (retreat_enclosure ``_leave_key``, the walled-off ladder's teleport
rung): the floor's retreat vetoes that put the search on that ladder are not in the checkpoint.  The
answer to each browse is hand-given: the staff list the game would show, the checkpoint's rows with
テレポート's current count = 12 - the landings so far (a landing: the next decision stands more than 3
cells away), which ends at the stop screen's 0/12.  The revert-proof puts the old lines back
(``_old_read_teleport``: the reason written after the read; ``cast_sent`` a no-op; the stale check
off).
"""
from __future__ import annotations

import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import json
import lzma
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from hengbot import me_device_attacks, me_powers_refresh, relocation_means, retreat_enclosure
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-246-enclosed-teleport-1222" / "case.json.xz"
CASE = json.loads(lzma.decompress(FIXTURE.read_bytes()).decode("utf-8", "surrogateescape"))
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
KEY = "mAe"
TELEPORT_ROW = "テレポート"
DIRECTORIES = []


def _cast_rows():
    """(board, landed) of each ``mAe`` decision in order: landed when the next decision stands
    more than 3 cells away (a walk moves one)."""
    decisions = CASE["decisions"]
    boards = {raw["turn"]: raw for raw in CASE["boards"]}
    rows = []
    for index, row in enumerate(decisions):
        if row["key"] != KEY:
            continue
        after = decisions[index + 1]["position"] if index + 1 < len(decisions) else None
        landed = after is not None and max(abs(after[0] - row["position"][0]),
                                           abs(after[1] - row["position"][1])) > 3
        rows.append((boards[row["turn"]], landed))
    return rows


def _shown(rows, current):
    """The checkpoint's staff rows with テレポート's current count ``current``."""
    return [dict(row, current=current) if row["name"] == TELEPORT_ROW else dict(row) for row in rows]


def _old_read_teleport(policy, snapshot):
    """The removed lines: the reason written over the cast's after the read, no stale mark."""
    from hengbot import deep_teleport
    if deep_teleport.movement_refused(policy, snapshot):
        return None
    scroll = policy._escape_scroll(snapshot, teleport_only=True)
    if (instead := deep_teleport.scroll_substitute(policy, snapshot, scroll)) is not None:
        return instead
    key = policy._read_key(snapshot, scroll) if scroll is not None else None
    if key is not None:
        setattr(policy, retreat_enclosure._READ, (snapshot.floor_key, snapshot.turn))
        policy.last_reason = retreat_enclosure.TELEPORT_REASON
    return key


def _run(*, old=False, reads=True):
    """(head key, rung key, reason) on each ``mAe`` board, the hand-given browse answered.
    ``reads`` False: no browse is answered (the head's read refused), the counted casts alone."""
    # TEST_FAKERY_LINT_ALLOW: recorded-mutated: the staff list the game shows for each browse (hand-given count)
    directory = tempfile.TemporaryDirectory()
    DIRECTORIES.append(directory)
    policy = _policy(Path(directory.name), MONRACE)
    policy._me_power_resume_reads = reads
    policy._me_device_lists = {kind: (entry[0], tuple(entry[1]))
                               for kind, entry in CASE["me_device_lists"].items()}
    staff_rows = CASE["me_device_lists"]["staff"][1]
    landings, answers = 0, []
    patches = [mock.patch.object(retreat_enclosure, "_read_teleport", _old_read_teleport),
               mock.patch.object(relocation_means, "cast_sent", lambda policy: None)] if old else []
    for patch in patches:
        patch.start()
    try:
        for raw, landed in _cast_rows():
            snapshot = parse_snapshot(copy.deepcopy(raw), MONRACE)
            if not answers:
                policy._skill_exp_cache = (0, 0, snapshot.player.level, policy._town_visit_epoch)
            snapshot = policy._with_grid_memory(policy.with_known_skill_exp(snapshot))
            head = me_powers_refresh.resume_read_key(policy, snapshot)
            if head is not None:
                # The game's answer to the browse: the list with the count left (hand-given).
                listed = {"kind": "staff", "rows": _shown(staff_rows, 12 - landings)}
                me_device_attacks.observe_lists(policy, replace(snapshot, magic_eater_power_list=listed))
            key = retreat_enclosure._leave_key(policy, snapshot)
            answers.append((head, key, policy.last_reason))
            landings += landed
    finally:
        for patch in patches:
            patch.stop()
    return answers


def tearDownModule():
    for directory in DIRECTORIES:
        directory.cleanup()


class TheRecord(unittest.TestCase):
    def test_twelve_landings_then_the_open_prompt(self):
        rows = _cast_rows()
        self.assertEqual(len(rows), 14)
        self.assertEqual(sum(landed for _raw, landed in rows), 12)
        self.assertFalse(rows[-1][1])  # the stop: the 14th pick
        listed = dict(row for row in ((r["name"], r) for r in CASE["me_device_lists"]["staff"][1]))
        self.assertEqual((listed[TELEPORT_ROW]["current"], CASE["me_device_lists"]["staff"][0]), (12, 2408974))
        screen = CASE["stop_screen"]
        self.assertEqual(screen["input_context"]["prompt"], "('*'で一覧, ESCで中断) どの魔力を使いますか？")
        self.assertTrue(any(line.startswith("e) テレポート") and "0/12" in line for line in screen["lines"]))


class OldCode(unittest.TestCase):
    def test_casts_on_the_stale_count_under_the_bare_reason(self):
        answers = _run(old=True)
        self.assertEqual({head for head, _key, _reason in answers}, {None})
        self.assertEqual([key for _head, key, _reason in answers], [KEY] * 14)
        self.assertEqual(answers[-1][2], retreat_enclosure.TELEPORT_REASON)


class FreshRead(unittest.TestCase):
    def test_each_cast_reads_the_list_first_and_the_scroll_follows_the_last_charge(self):
        answers = _run()
        # The first board's list is the checkpoint's own; every later board reads it again first.
        self.assertIsNone(answers[0][0])
        self.assertEqual({head for head, _key, _reason in answers[1:]}, {"bA"})
        self.assertEqual([key for _head, key, _reason in answers[:-1]], [KEY] * 13)
        for _head, _key, reason in answers[:-1]:
            self.assertEqual(reason, retreat_enclosure.TELEPORT_REASON + ":absorbed-power")
        # The stop's board: the fresh list shows 0/12, the Teleportation scroll is read instead.
        _head, key, reason = answers[-1]
        self.assertNotEqual(key, KEY)
        self.assertIsNotNone(key)
        self.assertTrue(key.startswith("r"), key)
        self.assertEqual(reason, retreat_enclosure.TELEPORT_REASON)

    def test_with_no_read_the_counted_casts_end_at_the_shown_twelve(self):
        answers = _run(reads=False)
        self.assertEqual({head for head, _key, _reason in answers}, {None})
        keys = [key for _head, key, _reason in answers]
        self.assertEqual(keys[:12], [KEY] * 12)
        for key in keys[12:]:
            self.assertTrue(key.startswith("r"), key)


if __name__ == "__main__":
    unittest.main()
