"""n1-e life-004: knocked out by a stun it never cured, Angband 90F (2026-12-08 16:58).

n1-e life-004 (Zombie Magic-Eater CL44, HP 970, bot-4121f48f9) stood in the corridor below the
cell of モアイの総大将『ヴァイフ』 (race 1162: UNIQUE, NEVER_MOVE, S_KIN; known by telepathy only),
whose summoned プチモアイ (race 1159, BR_PLAS) breathed plasma on it.  Without sound resistance
each plasma breath adds stun (effect-player-resist-hurt.cpp:154-156): SLIGHT from 4896179, NORMAL
from 4896215, HARD from 4896250, UNCONSCIOUS from 4896296.  It meleed and shot the summons for 35
decisions with ten Cure Critical Wounds carried, read Recall at HP 497, was knocked out (stun
> 200, timed-effect/player-stun.cpp:7-8, core/player-processor.cpp:310-316) and killed.  No rule
treated the stun (status_cure ``treats``: blindness, confusion, cuts).

The fix (supervisor 2026-12-08, status_cure ``stun_cure_due``): the stun is cured before any
attack, exploration or loot at HARD or worse, and at NORMAL when it rose on this board (the rank
message, ``STUN_RISEN``) or a hostile in view stuns an unresisting player; the absorbed Curing or
Healing first when one is reliable under the stun, else the cheapest carried potion that ends it
(``STUN_CURE_POTIONS``), else (no such potion) the surest absorbed one.  On the 即死 board the
emergency ladder keeps its order (policy_combat ``cut_alone``, as for a cut).

Recorded (tests/fixtures/n1e-004-stun-1208.json.xz, see tests/extract_n1e_004_stun_1208_fixture.py):
the 36 boards 4896167-4896305 and their decision rows.  Each board is decided by ``choose_key``,
the live key is posted (the next board is the one the live key led to) and the live reason is
the completed operation's owner.  On main every one of the 36 boards gives the live key.

DECLARED RECONSTRUCTED: the absorbed power lists are not in the capture; the staff and wand rows
come from the policy-state's absorption record (``_me_staff_sequence.absorbed``), each with its
charges, the fail rate left to the game's formula (me_power_success); no rod row.  The floor's
me_powers memory is the policy-state's ``_me_power_floor``.  CONSTRUCTED (each named in its test):
a sound resistance, a pack without Cure Critical Wounds and Healing, an absorbed Staff of Curing,
and a lowered HP for the 即死 board.
"""
import tests  # noqa: F401 -- isolate live runtime files

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import me_absorbed_substitutes, me_capability, me_powers, status_cure
from hengbot.me_device_attacks import observe_lists
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import Position, SV_POTION_CURE_CRITICAL, SV_POTION_CURING, SV_POTION_HEALING, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-004-stun-1208.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
LIVE = {turn: (key, reason) for turn, key, reason in DATA["decisions"]}
NORMAL_RISEN = 4896215   # NORMAL, 「意識がもうろうとしてきた。」 on the board
NORMAL_HELD = 4896218    # NORMAL, no rank message, プチモアイ (BR_PLAS) in view
HARD = 4896250
UNCONSCIOUS = 4896296
CURE_CRITICAL = "qd"     # 致命傷の治癒の薬 is the pack's 'd'


def _lists(extra_staff=()):
    """DECLARED RECONSTRUCTED: the lists from the absorption record."""
    rows = {"staff": [], "wand": [], "rod": []}
    for key, count in DATA["absorbed"].items():
        kind, sval = key.split(":")
        rows[kind].append({"name": me_capability.names(kind, int(sval))[0], "current": count, "max": count})
    for sval, count in extra_staff:
        rows["staff"].append({"name": me_capability.names("staff", sval)[0], "current": count, "max": count})
    return rows


def _memory(start):
    state = DATA["me_power_floor"]
    memory = me_powers.FloorMemory(tuple(state["floor"]), state["turn"], [
        me_powers.Use(tuple(use["served"]), tuple(use["used"]), use["trigger"], Position(*use["position"]),
                      use["turn"], use["reason"], use["key"], None, use["map_forgotten"])
        for use in state["uses"] if use["turn"] < start])
    for failed in state["failed"]:
        used, trigger, position = failed["key"]
        memory.failed[(tuple(used), trigger, Position(*position))] = failed["count"]
    return memory


def drive(*, until=None, edit=None, extra_staff=()):
    """[(turn, stun rank, key, reason)] of every board up to ``until``; ``edit(raw)`` changes each
    raw board before it is parsed (the constructed tests)."""
    directory = TemporaryDirectory()
    try:
        policy = _policy(Path(directory.name), MONRACE)
        raws = [copy.deepcopy(board) for board in DATA["boards"]
                if until is None or board["turn"] <= until]
        if edit is not None:
            for raw in raws:
                edit(raw)
        first = parse_snapshot(copy.deepcopy(raws[0]), MONRACE)
        policy._skill_exp_cache = (0, 0, first.player.level, policy._town_visit_epoch)
        policy.prime(first)
        policy._me_staff_sequence = MeStaffSequence(absorbed=dict(DATA["absorbed"]), powers_read=True)
        lists = _lists(extra_staff)
        for kind in ("staff", "wand", "rod"):
            listed = dict(copy.deepcopy(raws[0]), turn=raws[0]["turn"] - 1,
                          _magic_eater_power_list={"kind": kind, "rows": lists[kind]})
            observe_lists(policy, parse_snapshot(listed, MONRACE))
        setattr(policy, me_powers.MEMORY, _memory(first.turn))
        rows, owner = [], None
        for raw in raws:
            if owner:
                raw["_completed_operation_owner"] = owner
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            rows.append((board.turn, board.player.stun_rank, key, policy.last_reason))
            live_key, owner = LIVE[board.turn]
            if live_key:
                policy.confirm_key_posted(live_key)
        return rows
    finally:
        directory.cleanup()


class StunCureRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = drive()

    def test_the_boards_before_the_normal_stun_keep_the_live_keys(self):
        before = [row for row in self.rows if row[0] < NORMAL_RISEN]
        self.assertEqual(len(before), 11)
        self.assertEqual([(turn, key) for turn, _rank, key, _ in before],
                         [(turn, LIVE[turn][0]) for turn, *_ in before])
        # SLIGHT is not cured (4896179 and 4896189-4896213 meleed as recorded).
        self.assertTrue(any(rank == 1 for _turn, rank, *_ in before))

    def test_the_first_normal_board_drinks_cure_critical_wounds(self):
        # Recorded: 'fq9' ranged:fire, then 34 more decisions of fight with the cure carried.
        row = next(row for row in self.rows if row[0] == NORMAL_RISEN)
        self.assertEqual(LIVE[NORMAL_RISEN], ("fq9", "ranged:fire"))
        self.assertEqual(row, (NORMAL_RISEN, 2, CURE_CRITICAL, "item:cure-critical"))

    def test_every_stunned_board_after_it_is_cured_never_fought(self):
        # The live key is posted, so the next boards stay stunned: each of them is cured.
        after = [row for row in self.rows if row[0] >= NORMAL_RISEN]
        self.assertEqual(len(after), 25)
        for turn, rank, key, reason in after:
            self.assertGreaterEqual(rank, 2, turn)
            self.assertEqual((key, reason), (CURE_CRITICAL, "item:cure-critical"), turn)

    def test_a_normal_stun_without_the_rank_message_is_cured_for_the_breather_in_view(self):
        row = next(row for row in self.rows if row[0] == NORMAL_HELD)
        board = next(board for board in DATA["boards"] if board["turn"] == NORMAL_HELD)
        self.assertFalse(set(board["messages"]) & status_cure.STUN_RISEN)
        self.assertEqual(LIVE[NORMAL_HELD], ("fq9", "ranged:fire"))
        self.assertEqual(row[2:], (CURE_CRITICAL, "item:cure-critical"))


def _resist_sound(raw):
    raw["player"]["ability_sources"]["resist_sound"]["equipment"] = True


def _curing_only(raw):
    """CONSTRUCTED: the Cure Critical Wounds stack is a Potion of Curing, no Healing carried."""
    inventory = []
    for item in raw["inventory"]:
        if item.get("tval") == 75 and item.get("sval") == SV_POTION_CURE_CRITICAL:
            item = dict(item, sval=SV_POTION_CURING, name="治癒の薬")
        elif item.get("tval") == 75 and item.get("sval") == SV_POTION_HEALING:
            continue
        inventory.append(item)
    raw["inventory"] = inventory


class StunCureConstructedTest(unittest.TestCase):
    def test_the_rank_message_alone_makes_a_normal_stun_due(self):
        # CONSTRUCTED: sound resistance worn, so no hostile in view stuns; the board's own 「意識が
        # もうろうとしてきた。」 still says the stun rose.
        rows = drive(until=NORMAL_HELD, edit=_resist_sound)
        by_turn = {turn: (key, reason) for turn, _rank, key, reason in rows}
        self.assertEqual(by_turn[NORMAL_RISEN], (CURE_CRITICAL, "item:cure-critical"))
        # The next NORMAL board shows no rank message and the breath no longer stuns: no cure.
        self.assertNotEqual(by_turn[NORMAL_HELD][0], CURE_CRITICAL)

    def test_without_cure_critical_wounds_or_healing_the_curing_potion_ends_the_stun(self):
        rows = drive(until=HARD, edit=_curing_only)
        turn, rank, key, reason = rows[-1]
        self.assertEqual((turn, rank), (HARD, 3))
        self.assertEqual(key[0], "q")
        board = next(board for board in DATA["boards"] if board["turn"] == HARD)
        _curing_only(board := copy.deepcopy(board))
        letter = "abcdefghijklmnopqrstuvw"[next(index for index, item in enumerate(board["inventory"])
                                              if item.get("sval") == SV_POTION_CURING and item.get("tval") == 75)]
        self.assertEqual(key, "q" + letter)

    def test_an_absorbed_curing_staff_under_the_bar_gives_way_to_the_potion(self):
        # CONSTRUCTED: a Staff of Curing (sv-staff-types.h 17) absorbed with 10 charges: 96%
        # unstunned, 76% at NORMAL (the stun's penalty 20), under the owner's 80%.
        rows = drive(until=NORMAL_RISEN, extra_staff=((17, 10),))
        self.assertEqual(rows[-1], (NORMAL_RISEN, 2, CURE_CRITICAL, "item:cure-critical"))

    def test_with_no_curing_potion_the_absorbed_curing_staff_is_cast(self):
        # CONSTRUCTED: the same staff, and neither Cure Critical Wounds nor Healing carried.
        def no_potion(raw):
            raw["inventory"] = [item for item in raw["inventory"] if not (
                item.get("tval") == 75 and item.get("sval") in (SV_POTION_CURE_CRITICAL, SV_POTION_HEALING))]
        rows = drive(until=NORMAL_RISEN, edit=no_potion, extra_staff=((17, 10),))
        turn, _rank, key, reason = rows[-1]
        self.assertEqual(turn, NORMAL_RISEN)
        self.assertEqual((key, reason), (me_absorbed_substitutes.POWERS[("staff", 17)].key,
                                         "item:cure-stun:absorbed-power"))

    def test_on_the_instant_death_board_the_emergency_ladder_keeps_its_order(self):
        # CONSTRUCTED: HP 120 on the UNCONSCIOUS board (its next action's p95 is above it).  The
        # stun's cure does not step in front of the 即死 ladder (policy_combat ``cut_alone``): the
        # ladder answers as it did before the stun was treated, here the low-HP heal (owner
        # 2026-10-03, heal-vs-teleport) with the Healing potion ('e').
        def low(raw):
            if raw["turn"] == UNCONSCIOUS:
                raw["player"]["hp"] = 120
        rows = drive(until=UNCONSCIOUS, edit=low)
        self.assertEqual(rows[-1], (UNCONSCIOUS, 4, "qe", "emergency:heal"))


if __name__ == "__main__":
    unittest.main()
