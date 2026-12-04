"""deep_exposure on a recorded Angband 80F sequence: the keys are the same with the record on, and
the counters are the boards' (record only; supervisor 2026-12-04, speed-causation-1204 7.3).

Recorded: tests/fixtures/n1c-216-death-1118.jsonl.gz (n1-c life-216, the Magic-Eater Lv50,
Angband 80F, 2026-11-18 13:36, killed while Recall counted down by an unseen はぐれメタル; see
tests/test_n1c_216_death_1118_recorded.py), the 23 live boards 7228502-7228558 replayed by one
fresh policy through the public ``choose_key`` as that test does.  The recording run adds what
cli adds after each decision: the decision facts in their observer scope
(``_capture_decision_facts``, where deep_exposure ``board_facts`` reads the 50F+ teleport's
reading) and the life's records (``_record_life``).

Hand-counted from the boards (HP / maximum 996, speed field 139 in yellow = +29 hasted, so +19
permanent, level 50):

- 23 decisions, 7228558 - 7228502 = 56 game turns, all in 70-80 bucket ``s10-24|h1|L47+``.
- The big hits (30% of 996 = 298.8): 630 -> 261 at 7228545 (369) only; 761 -> 555 (206) and
  361 -> 133 (228) are under it.
- The 即死 boards of the 50F+ teleport (the summed p95 with a line of fire, with the observed
  unseen loss, reaches the HP): 7228545 (HP 261) and every board after it, 6; the
  docstring of the 216 test names 261 and 133.
- The escapes: ``emergency:teleport`` ('rd') on the 8 boards from 7228538 (HP 555) on, each a
  distinct board, so 8 teleports.
- No arrival (the replay starts on the floor).  The death after the last board: band 70-80,
  the bucket above.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import copy
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

from hengbot import cli, deep_exposure, life_records
from hengbot.baseitem_knowledge import load_baseitem_costs
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import HengbotPolicy

FIXTURE = Path(__file__).with_name("fixtures") / "n1c-216-death-1118.jsonl.gz"
EDIT = Path(r"C:\hengband\lib\edit")
BAND, BUCKET = "70-80", "s10-24|h1|L47+"
INSTANT_DEATH_TURNS = [7228545, 7228548, 7228551, 7228554, 7228557, 7228558]
TELEPORT_TURNS = [7228538, 7228541, *INSTANT_DEATH_TURNS]


class RecordedExposureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
            cls.boards = [json.loads(line) for line in stream]
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.costs = load_baseitem_costs(EDIT / "BaseitemDefinitions.jsonc")
        cls.plain = cls.replay(record=False)
        cls.scratch = TemporaryDirectory()
        cls.recorded = cls.replay(record=True)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    @classmethod
    def replay(cls, *, record):
        """[(turn, key, reason, board facts)] of the boards; with ``record`` the life's records
        are written under ``cls.scratch`` and the death is recorded after the last board."""
        policy = HengbotPolicy(monrace_knowledge=cls.monrace, baseitem_costs=cls.costs)
        policy._skill_exp_request_key = lambda snapshot: None
        if record:
            policy._life_summary_path = Path(cls.scratch.name) / life_records.SUMMARY_FILE
            life_records.restore(policy)
        rows = []
        snapshot = None
        with mock.patch.object(HengbotPolicy, "_missing_required_abilities",
                               lambda self, *args, **kwargs: frozenset()):
            for raw in cls.boards:
                snapshot = parse_snapshot(copy.deepcopy(raw), cls.monrace)
                key = policy.choose_key(snapshot)
                reason = policy.last_reason
                board_facts = None
                if record:
                    facts = cli._capture_decision_facts(snapshot, policy)
                    board_facts = facts[deep_exposure.FACTS]
                    cli._record_life(policy, snapshot, key, reason, facts)
                rows.append((snapshot.turn, key, reason, board_facts))
                if key:
                    policy.confirm_key_posted(key)
            if record:
                cli._record_life_end(policy, snapshot, "death")
        return rows

    def stored(self):
        path = Path(self.scratch.name) / life_records.SUMMARY_FILE
        return json.loads(path.read_text(encoding="utf-8"))["deep_exposure"]

    def test_the_keys_are_the_same_with_the_record(self):
        self.assertEqual(len(self.plain), 23)
        self.assertEqual([(turn, key.encode("utf-8") if key else key, reason)
                          for turn, key, reason, _facts in self.plain],
                         [(turn, key.encode("utf-8") if key else key, reason)
                          for turn, key, reason, _facts in self.recorded])

    def test_the_counters_are_the_hand_counted(self):
        stored = self.stored()
        self.assertEqual(list(stored["rows"]), [BAND])
        self.assertEqual(list(stored["rows"][BAND]), [BUCKET])
        row = stored["rows"][BAND][BUCKET]
        self.assertEqual(row, {"game_turns": 56, "decisions": 23, "instant_death": 6, "big_hits": 1,
                               "arrivals": 0, "arrivals_exposed": 0, "escapes": {"teleport": 8}})
        self.assertEqual(stored["first_entry"][BAND],
                         {"turn": 7228502, "level": 50, "max_hp": 996, "speed_plus": 19})
        self.assertEqual(stored["deaths"], [{
            "band": BAND, "bucket": BUCKET, "depth": 80, "turn": 7228558, "level": 50,
            "max_hp": 996, "speed_plus": 19, "hasted": True}])

    def test_the_boards_behind_the_counts(self):
        instant = [turn for turn, _key, _reason, facts in self.recorded
                   if (facts or {}).get("instant_death")]
        self.assertEqual(instant, INSTANT_DEATH_TURNS)
        teleports = [turn for turn, key, reason, _facts in self.recorded
                     if reason == "emergency:teleport"]
        self.assertEqual(teleports, TELEPORT_TURNS)
        hp = [raw["player"]["hp"] for raw in self.boards]
        big = [self.boards[index + 1]["turn"] for index, (before, after) in enumerate(zip(hp, hp[1:]))
               if (before - after) * 100 >= 30 * 996]
        self.assertEqual(big, [7228545])


if __name__ == "__main__":
    unittest.main()
