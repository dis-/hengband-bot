"""An unbeatable caster off every 8-way line is sent away, not shot nor walked from (n1-b life-454, 1213).

Recorded (Mountain 30F; the Mind Flayer Magic-Eater Lv34, max HP 365; build bot-2cf042dd4;
tests/extract_n1b_454_beholder_death_1213_fixture.py):

- 13440042 (HP 361): 'sensed-t1:teleport' 'rh' from 腐敗ビホルダー (race 1184: level 57, 27d100
  FORCE_MAXHP, RES_TELE, BO_MANA 50+1d199, CAUSE_4, BRAIN_SMASH); the landing was in its fire.
- 13440046: Word of Recall read ('ri'); 3 Teleportation scrolls were left.
- 13440050/054/060/077 (HP 361-315, the beholder 4-5 off at (32,136), (32,135), (33,132)):
  'ranged:magic-eater-powerful' 'UB4@..' -- the Powerful Wand of Striking (39% success; two
  「呪文をうまく唱えられなかった！」) at a 2700-HP T1 (the tiers' free_turns 37).
- 13440063/081/086 (HP 314, 301, 301; the 3-turn prediction 321 and 311 at or above the HP):
  'emergency:seek-upstairs'.  It died before the board after 13440086, whose next-action p95 read
  300 against HP 301.
- 13440065 (the beholder out of view): 'me-power:unbeatable-in-range:teleport-away' 'mBd9' at the
  summoned ミイラ (race 390), which read T1 only from the group's held reading (raw T3).

Why: with Recall counting down and 3 scrolls (recall_wait_teleport ``FEW_SCROLLS``, owner
2026-11-15 「残り少なければ即死だけ」) no self-teleport was offered off the 即死 board, so the
sensed T1 leave had no answer, the emergency ladder walked, and the absorbed Teleport Away (wand,
95% success) -- the owner's 2026-11-01 answer to an unbeatable monster in range -- never asked,
because the THREAT occasion aimed by straight lines only and the beholder stood on none.

Now (1) the THREAT occasion aims at the cell when no direction reaches (me_powers ``Context.aim``,
SENSED_THREAT's ``beam_cell``); (2) the emergency ladder asks that Teleport Away before its walk
and wait when no self-teleport nor Recall is read (policy_combat ``_emergency_item``); (3) a monster
held at the leave only by the engagement's decided side but T3 on its own is no THREAT target;
(4) the 12-07 「耐える敵には巻物を先に」 (``_resisted_scroll_first``) holds also where the tiers'
reading is past the cost cap (13440046: the Recall is read as live, not the beam).

DECLARED CONSTRUCTED: a fresh production policy primed with the board ``PRIME`` (the replay matches
the live decisions from 13440042 on), with the absorbed-power lists of the capture's town arrival;
each decision is completed with the live key, and the next board carries the live reason.  The
beatable case puts ミイラ (race 390) in the beholder's place on 13440050; the non-resisting case
takes RES_TELE off race 1184; the sure-resist case adds UNIQUE to it.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import dataclasses
import io
import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from hengbot import teleport_follower
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

DIRECTORY = Path(__file__).with_name("fixtures") / "n1b-454-beholder-death-1213"
PRIME = 13440030
SENSED_TELEPORT, RECALL, FIRST_SHOT, SECOND_SHOT, THIRD_SHOT = 13440042, 13440046, 13440050, 13440054, 13440060
FIRST_WALK, MUMMY_AWAY, LATE_SHOT, SECOND_WALK, LAST = 13440063, 13440065, 13440077, 13440081, 13440086
BEHOLDER, MUMMY = 1184, 390
AWAY = "me-power:unbeatable-in-range:teleport-away"
SHOTS = (FIRST_SHOT, SECOND_SHOT, THIRD_SHOT, LATE_SHOT)
WALKS = (FIRST_WALK, SECOND_WALK, LAST)


def _xz(name):
    return lzma.decompress((DIRECTORY / name).read_bytes()).decode("utf-8")


class BeholderDeathRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))
        cls.decided = cls.replay(cls)[0]

    def replay(self, *, board=None, monrace=None, last=LAST, keep=None):
        """({turn: (reason, key)}, {turn: (policy, snapshot)} for ``keep``) from ``PRIME`` to
        ``last``; ``board`` edits a raw board before it is read, ``monrace`` the race knowledge.
        ``keep``: the turn whose policy is handed back right after its decision."""
        directory = TemporaryDirectory()
        knowledge = dict(self.monrace)
        if monrace is not None:
            monrace(knowledge)
        policy = _policy(Path(directory.name), knowledge)
        boards = [raw for raw in self.boards if PRIME <= raw["turn"] <= last]
        start = parse_snapshot(copy.deepcopy(boards[0]), knowledge)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        policy._me_device_lists = {kind: (start.turn, tuple(found)) for kind, (_turn, found) in self.lists.items()}
        decided, kept, previous = {}, {}, None
        for count, raw in enumerate(boards):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            if board is not None:
                board(raw)
            snapshot = policy.with_known_skill_exp(parse_snapshot(raw, knowledge))
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(snapshot)
            decided[snapshot.turn] = (policy.last_reason, key)
            if snapshot.turn == keep:
                kept[snapshot.turn] = (policy, snapshot, directory)
                return decided, kept
            live_reason, live_key = self.live[snapshot.turn]
            policy.confirm_key_posted(live_key)
            previous = live_reason
        directory.cleanup()
        return decided, kept

    def test_the_record(self):
        self.assertEqual(self.live[SENSED_TELEPORT], ("sensed-t1:teleport", "rh"))
        self.assertEqual(self.live[RECALL], ("return:recall", "ri"))
        for turn in SHOTS:
            self.assertEqual(self.live[turn][0], "ranged:magic-eater-powerful", turn)
            self.assertTrue(self.live[turn][1].startswith("UB4@"), turn)
        for turn in WALKS:
            self.assertEqual(self.live[turn][0], "emergency:seek-upstairs", turn)
        self.assertEqual(self.live[MUMMY_AWAY], (AWAY, "mBd9"))
        by_turn = {raw["turn"]: raw for raw in self.boards}
        self.assertEqual(by_turn[LAST]["player"]["hp"], 301)
        self.assertIn("ミイラが消え去った！", by_turn[13440069]["messages"])
        wands = {row["name"]: row for row in self.lists["wand"][1]}
        self.assertEqual(wands["テレポート・アウェイ"]["success"], 95)
        self.assertEqual(wands["衝撃"]["success"], 39)  # 'UB4': the Wand of Striking, sval 30
        self.assertIn("RES_TELE", self.monrace[BEHOLDER].flags)
        self.assertIn("IM_ELEC", self.monrace[BEHOLDER].flags)

    def test_the_replay_matches_the_live_teleport_and_recall(self):
        self.assertEqual(self.decided[SENSED_TELEPORT], self.live[SENSED_TELEPORT])
        # The live 'return:recall' and the replay's sensed leave read the same Recall: the beam is
        # not cast before it while a Teleportation scroll could be read (``_resisted_scroll_first``).
        self.assertEqual(self.decided[RECALL], ("sensed-t1:recall", "ri"))

    def test_the_unbeatable_caster_off_the_lines_is_sent_away_not_shot(self):
        for turn in SHOTS:
            reason, key = self.decided[turn]
            self.assertEqual(reason, AWAY, turn)
            self.assertTrue(key.startswith("mBd@"), (turn, key))
        self.assertEqual(self.decided[FIRST_SHOT], (AWAY, "mBd@32,136"))

    def test_the_emergency_ladder_sends_it_away_before_the_walk(self):
        for turn in WALKS:
            reason, key = self.decided[turn]
            self.assertEqual(reason, AWAY, turn)
            self.assertTrue(key.startswith("mBd@"), (turn, key))

    def test_the_held_bystander_is_not_sent_away(self):
        self.assertNotEqual(self.decided[MUMMY_AWAY][0], AWAY)

    def test_a_beatable_target_in_its_place_is_still_shot(self):
        def weak(raw):
            if raw["turn"] == FIRST_SHOT:
                for monster in (*(raw.get("visible_monsters") or ()), *(raw.get("detected_monsters") or ())):
                    if monster.get("race_id") == BEHOLDER:
                        monster["race_id"] = MUMMY

        decided, _ = self.replay(board=weak, last=FIRST_SHOT)
        self.assertTrue(decided[FIRST_SHOT][0].startswith("ranged:"), decided[FIRST_SHOT])

    def test_a_target_that_does_not_resist_is_sent_away_at_once(self):
        def no_res_tele(knowledge):
            race = knowledge[BEHOLDER]
            knowledge[BEHOLDER] = dataclasses.replace(race, flags=race.flags - {"RES_TELE"})

        decided, _ = self.replay(monrace=no_res_tele, last=FIRST_SHOT)
        # The readable scroll is no reason to hold the beam back from a monster it surely moves.
        self.assertEqual(decided[RECALL][0], AWAY)
        self.assertEqual(decided[FIRST_SHOT], (AWAY, "mBd@32,136"))

    def test_a_sure_resister_is_no_target_of_any_teleport_away(self):
        def unique(knowledge):
            race = knowledge[BEHOLDER]
            knowledge[BEHOLDER] = dataclasses.replace(race, flags=race.flags | {"UNIQUE"})

        decided, kept = self.replay(monrace=unique, last=FIRST_SHOT, keep=FIRST_SHOT)
        self.assertNotEqual(decided[FIRST_SHOT][0], AWAY)
        policy, snapshot, directory = kept[FIRST_SHOT]
        self.addCleanup(directory.cleanup)
        beholder = next(monster for monster in snapshot.visible_monsters if monster.race_id == BEHOLDER)
        self.assertIsNone(teleport_follower.away_key(policy, snapshot, [beholder]))

    def test_a_partial_resister_is_still_a_target_of_the_shared_teleport_away(self):
        _decided, kept = self.replay(last=FIRST_SHOT, keep=FIRST_SHOT)
        policy, snapshot, directory = kept[FIRST_SHOT]
        self.addCleanup(directory.cleanup)
        beholder = next(monster for monster in snapshot.visible_monsters if monster.race_id == BEHOLDER)
        self.assertIsNotNone(teleport_follower.away_key(policy, snapshot, [beholder]))


if __name__ == "__main__":
    unittest.main()
