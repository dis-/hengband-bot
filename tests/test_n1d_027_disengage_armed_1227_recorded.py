"""The fruitless-combat arming keeps the reason of the key already chosen.

n1-d life-027 (Zombie Magic-Eater Lv40), build bot-924bcc91c, 2026-12-27 19:14:38, dungeon 14 47F:
the 301st decision of a fight without a kill (one Water Hound, the absorbed powers at it) chose
``UBp@10,119``, a Powerful Activation, under ``ranged:magic-eater-powerful``.  The observer after the
decision (policy_combat ``_update_combat_outcome``) armed the fruitless disengage and wrote
``combat:disengage-armed`` over that reason.  The menu executor compiles the key only for its own
reason (me_powerful_activation_input ``compile_powerful``), so the characters went out as they are:
``U``, then ``B`` as the power's label, and a capital label asks first (cmd-racial.cpp
``ask_invoke_racial_power``: 「強力発動を使いますか？ [y/n]」).  Nobody owned that question: the bot
stopped (``stuck-prompt:combat:disengage-armed``).

Now the arming is the trigger of the return it starts; the decision keeps its producer's reason.

Recorded: the policy of the last town arrival (19:13:02), the last boards and power lists before the
stop, each decided by the public ``choose_key``, and for the stop's board the absorbed device lists the
live policy held then (the capture's ``policy-state.json``: the fight's charges are not in the arrival).

DECLARED CONSTRUCTED: the combat window's older outcomes (the fight's decisions before the kept
boards) repeat the first kept board's.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot.cli import _consume_response_sequence
from hengbot.me_device_attacks import POWERFUL_REASON
from hengbot.me_menu_uses import compile_menu_key
from hengbot.model import parse_snapshot
from hengbot.policy_constants import COMBAT_OUTCOME_WINDOW
from support.town_arrival_fixture import load

FIXTURE = Path(__file__).with_name("fixtures") / "n1d-027-disengage-armed-1227"
FIGHT = json.loads(lzma.decompress((FIXTURE / "fight.json.xz").read_bytes()))
LIVE_REASON = "combat:disengage-armed"


# DECLARED CONSTRUCTED: the combat window's older outcomes repeat the first kept board's.
def replay(scratch: Path):
    """(policy, [(turn, key, reason)]) of the kept boards; the last one is the stop's."""
    policy, _journal, _rows = load(FIXTURE, scratch)
    decided, pending = [], []
    boards = sum(json.loads(line)["type"] == "player_turn" for line in FIGHT["lines"])
    for line in FIGHT["lines"]:
        raw = json.loads(line)
        if raw["type"] != "player_turn":
            pending.append(line)
            continue
        _consume_response_sequence(
            pending, policy, lambda _key: True, policy._monrace_knowledge,
            parse_snapshots=False, knowledge_ledger_path=scratch / "knowledge.jsonl")
        pending = []
        if len(decided) == boards - 1:
            policy._me_device_lists = {
                kind: (turn, tuple(rows)) for kind, (turn, rows) in FIGHT["device_lists"].items()}
            window = policy._combat_outcomes
            window.extendleft([window[0]] * (COMBAT_OUTCOME_WINDOW - len(window)))
        key = policy.choose_key(parse_snapshot(raw, policy._monrace_knowledge))
        decided.append((raw["turn"], str(key), policy.last_reason))
        policy.confirm_key_posted(key)
    return policy, decided


class DisengageArmedReasonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.policy, cls.decided = replay(Path(cls.scratch.name))
        cls.live = FIGHT["decisions"][-1]

    def test_the_stop_decision_keeps_its_producers_reason(self):
        turn, key, reason = self.decided[-1]
        self.assertEqual((turn, key), (self.live["turn"], self.live["key"]))
        self.assertEqual(self.live["reason"], LIVE_REASON)
        self.assertEqual(reason, POWERFUL_REASON)

    def test_the_disengage_is_armed_and_named_by_its_return(self):
        self.assertEqual(self.policy._fruitless_disengage_floor, (14, 47, 0))
        self.assertTrue(self.policy._returning_to_town)
        self.assertEqual(self.policy._last_return_trigger, LIVE_REASON)

    def test_the_executor_walks_the_menu_only_under_that_reason(self):
        _turn, key, reason = self.decided[-1]
        prefix, steps = compile_menu_key(key, reason)
        self.assertEqual((prefix, steps[0].goal), ("U", (10, 119)))
        # Under the live label the key is no menu's: its characters are sent as they are.
        self.assertIsNone(compile_menu_key(key, LIVE_REASON))


if __name__ == "__main__":
    unittest.main()
