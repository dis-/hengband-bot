"""n1-b life-427 (2026-12-03 12:33:55, loop-detected): a refused '<' on the surface sent again.

The Klackon Magic-Eater (Lv42, bot-7f5381c42, ordinary food) came back from dungeon 2 13F by
Recall onto a wilderness tile and walked the global map toward town.  Each global-map step
digests 132 player turns; the walk went on while hungry (turn 10634430, 「お腹が空いてきた。」),
and on becoming weak (10635401, 「お腹が空いて倒れそうだ。」) the game dropped the player onto a
local map (digestion-processor.cpp:202).  There '<' is refused without a turn while food is
below PY_FOOD_WEAK (input-key-processor.cpp:331, 「その前に食事をとらないと。」).  The wilderness
survival rung read only the monster refusal (wild.cpp:693), so it sent '<' twelve times on the
same turn with 24 Jerky and 6 Elvish Waybread in the pack, and the loop detector stopped the bot.
The starvation gate that eats (``_survival_gate_key#2``, the safe-now layer) sits below the
global-map layer and the pre-combat wilderness rung, so it never had those boards.

The fix: wilderness_exit.refusal is the one answer to "why is '<' refused here", and
wilderness_exit.meal_key eats on the surface before '<' and before each global-map step (to full,
supervisor 2026-12-03), with the meal's bite (meal.choose: the strongest food that cannot pass
the gorged line).  The Zul trip's '<', global walk and ambush map ask the same functions.

Fixture: tests/fixtures/n1b-427-wild-global-loop-1203.json.gz
(tests/extract_n1b_427_wild_global_loop_1203_fixture.py): the 7 boards from the Recall's arrival
to the first refusal, unchanged, and the decision-log rows through the stop.  Every decision goes
through the public choose_key.  The property cases are DECLARED CONSTRUCTED from the recorded
boards (messages, food state and food items changed as each case says).
"""
import tests  # noqa: F401 -- isolate live runtime files

import copy
import gzip
import itertools
import json
import pickle
import re
import unittest
from pathlib import Path

from hengbot import wilderness_exit
from hengbot.model import parse_snapshot
from hengbot.policy_constants import UP_STAIRS_KEY
from tests.test_town_decision_speed_caches import build_policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-427-wild-global-loop-1203.json.gz"
TVAL_FOOD = 80
JERKY, WAYBREAD = "Ea", "Eb"  # the pack's a) 乾し肉 and b) エルフの行糧
HUNGRY_STATES = ("hungry", "weak", "fainting")
EAT_REASON = "wilderness:eat"
# The game's refusals of '<' on the surface, written out here so the property needs nothing of
# the fix (GameSourceTableTest checks wilderness_exit.REFUSAL_MESSAGES against the source).
REFUSALS = {
    "ambush": "襲撃から逃げるにはマップの端まで移動しなければならない。",
    "hunger": "その前に食事をとらないと。",
    "monsters": "敵がすぐ近くにいるときは広域マップに入れない！",
}


def _source() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / "src" / "io" / "input-key-processor.cpp").is_file():
            return parent / "src"
    return None


SOURCE = _source()


def decide(policy, raw):
    policy.consume_skill_knowledge({
        "player": {"level": raw["player"]["level"]},
        "knowledge": {"skills": [{"id": 1, "exp": 0}, {"id": 3, "exp": 0}]},
    })
    return str(policy.choose_key(parse_snapshot(raw, policy._monrace_knowledge)))


def load_boards():
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as stream:
        return json.load(stream)


_PRIMED = None


def primed_policy(first):
    """A policy that has decided the arrival board (built once, copied per case)."""
    global _PRIMED
    if _PRIMED is None:
        policy = build_policy()
        policy.prime(parse_snapshot(first, policy._monrace_knowledge))
        decide(policy, first)
        _PRIMED = pickle.dumps(policy)
    return pickle.loads(_PRIMED)


def without_food(board):
    board["inventory"] = [item for item in board["inventory"] if item["tval"] != TVAL_FOOD]
    return board


class RecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = load_boards()

    def boards(self):
        return [copy.deepcopy(board) for board in self.case["boards"]]

    def walk(self, boards):
        policy = build_policy()
        policy.prime(parse_snapshot(boards[0], policy._monrace_knowledge))
        return [(decide(policy, board), policy.last_reason) for board in boards]

    def test_recorded_rows(self):
        rows = [(row["r"], row["k"]) for row in self.case["decisions"]]
        self.assertEqual(rows[0], ("wilderness:enter-global", "<"))
        self.assertEqual([row[0] for row in rows[1:4]], ["wilderness:global-travel"] * 3)
        self.assertEqual(rows[4:16], [("wilderness:enter-global", "<")] * 12)
        self.assertEqual(rows[16], ("loop-detected", ""))
        boards = self.boards()
        self.assertEqual([board["player"]["food_state"] for board in boards],
                         ["normal", "normal", "normal", "hungry", "hungry", "weak", "weak"])
        self.assertTrue(boards[-1]["messages"][-1].startswith("その前に食事をとらないと"))
        self.assertEqual(boards[-1]["turn"], boards[-2]["turn"])  # refused without a turn
        names = [item["name"] for item in boards[-1]["inventory"][:2]]
        self.assertEqual(names, ["乾し肉", "エルフの行糧"])

    def test_the_surface_eats_before_the_trip_and_the_refusal_is_answered_by_the_meal(self):
        decided = self.walk(self.boards())
        # Normal before '<' and on the global map: on to full, the strongest bite that cannot
        # pass the gorged line from "normal" (food < 10000: at most 5000, so Jerky, not Waybread).
        self.assertEqual(decided[0], (JERKY, EAT_REASON))
        self.assertEqual(decided[2], (JERKY, EAT_REASON))
        # Hungry on the global map (the live bot stepped on): the Waybread before the next step.
        self.assertEqual(decided[3], (WAYBREAD, EAT_REASON))
        # Weak on the local map, and the refusal board itself: the meal, not '<' again.
        self.assertEqual(decided[5], (WAYBREAD, EAT_REASON))
        self.assertEqual(decided[6], (WAYBREAD, EAT_REASON))

    def test_without_food_the_refused_board_does_not_press_up_again(self):
        decided = self.walk([without_food(board) for board in self.boards()])
        self.assertNotEqual(decided[6][0], UP_STAIRS_KEY)


class DungeonMealRecordedTest(unittest.TestCase):
    """Angband 76F, turn 10602005: hungry with b) 4 Jerky, c) 1 Ration, d) 7 Waybread.

    Recorded: survival:eat 'Eb' (one Jerky, the pack's first food), then normal at 10602009 and
    nothing more until the next 「お腹が空いてきた。」 about 1800 game turns later.  The meal
    (supervisor 2026-12-03): the Waybread from hungry; after the recorded Jerky (1500 eaten of the
    meal's 7500, the board normal) the meal goes on with the strongest bite that cannot pass the
    gorged line from "normal": the Ration.
    """

    # A fresh policy has none of the live one's floor state (on these boards it reads Recall for
    # the 50F+ means it cannot see), so the starvation gate itself is asked, after the meal's
    # per-decision observation, as choose_key asks them (policy.choose_key, ladder_safe_now).

    def gate(self, policy, raw):
        snapshot = parse_snapshot(raw, policy._monrace_knowledge)
        try:
            from hengbot import meal
        except ImportError:  # the tree before the fix: the gate alone
            pass
        else:
            meal.observe(policy, snapshot)
        return policy._survival_gate_key(snapshot, [])

    def test_meal(self):
        before, hungry, after = copy.deepcopy(load_boards()["dungeon"])
        self.assertEqual((hungry["player"]["food_state"], after["player"]["food_state"]),
                         ("hungry", "normal"))
        policy = build_policy()
        policy.prime(parse_snapshot(before, policy._monrace_knowledge))
        self.assertIsNone(self.gate(policy, before))
        self.assertEqual(self.gate(policy, hungry), "Ed")
        self.assertEqual(self.gate(policy, after), "Ec")
        self.assertEqual(policy.last_reason, "survival:eat")


@unittest.skipIf(SOURCE is None, "the Hengband source tree is not beside the bot")
class GameSourceTableTest(unittest.TestCase):
    """Every refusal of the surface '<' in the game source is in wilderness_exit.REFUSAL_MESSAGES."""

    # Not refusals the bot can meet: the birth options lite_town / vanilla_town are off in its
    # games (vanilla_town returns before any message), and the pet question is a prompt the bot
    # never reaches (it keeps no pets).
    NOT_REACHED = {"荒野なんてない。", "ペットを置いて広域マップに入りますか？"}

    @staticmethod
    def messages(text):
        return re.findall(r'_\("([^"]+)",\s*"([^"]+)"\)', text)

    def test_table_matches_the_source(self):
        keys = (SOURCE / "io" / "input-key-processor.cpp").read_text(encoding="utf-8")
        start = keys.index("case '<': {")
        up_case = keys[start:keys.index("case '>': {", start)]
        wild = (SOURCE / "floor" / "wild.cpp").read_text(encoding="utf-8")
        start = wild.index("bool change_wild_mode(")
        change = wild[start:wild.index("world.set_wild_mode(true);", start)]
        found = {pair for pair in self.messages(up_case) + self.messages(change)
                 if pair[0] not in self.NOT_REACHED}
        table = {tuple(pair) for pair in wilderness_exit.REFUSAL_MESSAGES.values()}
        self.assertEqual(found, table)
        self.assertEqual({pair[0] for pair in found}, set(REFUSALS.values()))

    def test_food_bands_match_the_source(self):
        from hengbot import meal
        header = (SOURCE / "player" / "digestion-processor.h").read_text(encoding="utf-8")
        for name in ("PY_FOOD_MAX", "PY_FOOD_FULL", "PY_FOOD_ALERT", "PY_FOOD_WEAK", "PY_FOOD_FAINT"):
            value = int(re.search(rf"{name} = (\d+);", header).group(1))
            self.assertEqual(getattr(meal, name), value, name)


class SurfaceClassPropertyTest(unittest.TestCase):
    """The class, on the real choose_key (DECLARED CONSTRUCTED boards, see the module note).

    1. No refused '<' is sent again unchanged: for every refusal message, food state and pack,
       the refusal board and its repeat (「… <x2>」) never answer '<'.
    2. Hungry or worse with food carried, every surface board (the local map with or without a
       refusal, the global map) answers an eat key, and the bite is the Waybread.
    3. A refusal that only leaving the tile lifts (the ambush, the unseen monster) keeps '<'
       unsent on the boards after the answer too, whatever the answer was (n1-c life-231).
    """

    @classmethod
    def setUpClass(cls):
        cls.boards = load_boards()["boards"]

    def test_no_refused_up_is_sent_again(self):
        refused = self.boards[-1]
        cases = itertools.product(sorted(REFUSALS),
                                  ("normal",) + HUNGRY_STATES, (True, False))
        for kind, food_state, edible in cases:
            with self.subTest(kind=kind, food_state=food_state, edible=edible):
                policy = primed_policy(self.boards[0])
                board = copy.deepcopy(refused)
                board["player"]["food_state"] = food_state
                if not edible:
                    without_food(board)
                message = REFUSALS[kind]
                for repeat in range(2):
                    board["messages"] = [message if not repeat else f"{message} <x2>"]
                    key = decide(policy, board)
                    self.assertNotEqual(key, UP_STAIRS_KEY, (repeat, policy.last_reason))

    def test_refused_up_is_not_sent_after_the_answer(self):
        """The board after the bot's answer to a refusal (same square, no message, game time on).

        The ambush flag and an unseen monster outlast any wait; only the border step (a new tile)
        lifts them, so '<' stays unsent on the tile (n1-c life-231, 2026-12-05: each refusal was
        answered with a wait and the next board with '<' again, 35 times;
        tests/test_n1c_231_wilderness_global_1205_recorded.py).  DECLARED CONSTRUCTED from the
        recorded refusal boards: the message, the turn, and for the n1-c 231 mountain tile
        without levitation (no heading open: the blocked wait) the levitation sources.
        """
        from tests import test_n1c_231_wilderness_global_1205_recorded as n1c_231
        n1c_boards = n1c_231.load_case()["boards"][:n1c_231.REFUSED + 1]
        tiles = {
            "n1b-427 grass": (self.boards[:1], self.boards[-1]),
            "n1c-231 mountain": (n1c_boards[:-1], n1c_boards[-1]),
            "n1c-231 mountain, no levitation": (
                [n1c_231.without_levitation(copy.deepcopy(board)) for board in n1c_boards[:-1]],
                n1c_231.without_levitation(copy.deepcopy(n1c_boards[-1]))),
        }
        for (tile, (before, refused)), kind in itertools.product(tiles.items(),
                                                                ("ambush", "monsters")):
            with self.subTest(tile=tile, kind=kind):
                policy = build_policy()
                policy.prime(parse_snapshot(before[0], policy._monrace_knowledge))
                for earlier in before:
                    decide(policy, copy.deepcopy(earlier))
                board = copy.deepcopy(refused)
                board["player"]["food_state"] = "normal"
                board["messages"] = [REFUSALS[kind]]
                answers = [decide(policy, board)]
                for step in range(1, 4):
                    later = copy.deepcopy(board)
                    later["messages"] = []
                    later["turn"] = board["turn"] + 3 * step
                    answers.append(decide(policy, later))
                    self.assertNotEqual(answers[-1], UP_STAIRS_KEY, (answers, policy.last_reason))

    def test_hungry_surface_boards_eat(self):
        local, global_map = self.boards[-1], self.boards[3]
        messages = [[]] + [[line] for line in REFUSALS.values()]
        cases = [(local, state, lines) for state in HUNGRY_STATES for lines in messages]
        cases += [(global_map, state, []) for state in HUNGRY_STATES]
        for base, state, lines in cases:
            with self.subTest(width=base["floor"]["width"], state=state, messages=lines):
                policy = primed_policy(self.boards[0])
                board = copy.deepcopy(base)
                board["player"]["food_state"] = state
                board["messages"] = lines
                self.assertEqual(decide(policy, board), WAYBREAD, policy.last_reason)


if __name__ == "__main__":
    unittest.main()
