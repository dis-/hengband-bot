"""n1-e life-006: a blind landing spent three utility powers before it looked for monsters.

n1-e life-006 (Zombie Magic-Eater CL31, HP 457, bot-7f18df9a8) fought trolls on the Mountain 42F and
read Teleportation at HP 236 (1556545, ``flee:scroll``).  On the landing (43,102), with nothing in
view, it cast the absorbed Detect Traps (``left-detected-trap-area``), Magic Mapping
(``stairs-needed-and-unknown``) and Light (``dark-room``, 「何かが聞こえた。」) and only then Detect
Evil, for the rest (``before-rest``).  The next board (1556598) was HP 15: a flock of 大鷲 and
風早彦『グワイヒア』 had grabbed and dropped it among an undead group; it teleported, read Recall,
rested and died to a bat.  The floor's last monster detection was the arrival's (1554681 at
(31,102), 1875 game turns before the landing).

The fix (me_powers ``undetected-before-utility``): a floor-occasion utility power (traps, map,
light) is not cast on a cell no fresh monster detection of the floor covers (``redetect_due``: every
landed one at least its radius away, or the latest HUNT_REDETECT_GAME_TURNS old); the monster
detection row is due first.

Recorded (tests/fixtures/n1e-006-landing-detect-1209.json.xz, see
tests/extract_n1e_006_landing_detect_1209_fixture.py): the boards 1556521-1556619 and their decision
rows.  Each board is decided by ``choose_key``, the live key is posted and the live reason is the
completed operation's owner.

DECLARED RECONSTRUCTED: the absorbed power lists are not in the capture; the staff and wand rows
come from the policy-state's absorption record (``_me_staff_sequence.absorbed``), each with its
charges, the fail rate left to the game's formula (me_power_success); no rod row.  The floor's
me_powers memory is the policy-state's ``_me_power_floor`` (its uses end at 1555842).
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

from hengbot import me_capability, me_powers
from hengbot.me_device_attacks import observe_lists
from hengbot.me_staff_sequence import MeStaffSequence
from hengbot.model import Position, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1e-006-landing-detect-1209.json.xz"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
DATA = json.loads(lzma.decompress(FIXTURE.read_bytes()))
LIVE = {turn: (key, reason) for turn, key, reason in DATA["decisions"]}
ESCAPE = 1556545     # flee:scroll 're'
LANDING = 1556556    # the first landing board
LANDINGS = (1556556, 1556563, 1556574, 1556586)
DETECT_EVIL = "mAp"


def _lists():
    """DECLARED RECONSTRUCTED: the lists from the absorption record."""
    rows = {"staff": [], "wand": [], "rod": []}
    for key, count in DATA["absorbed"].items():
        kind, sval = key.split(":")
        rows[kind].append({"name": me_capability.names(kind, int(sval))[0], "current": count, "max": count})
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


def drive(*, until=None, edit=None, live_keys=True, extra_uses=()):
    """[(turn, key, reason)] of every board up to ``until``; ``edit(raw)`` changes each raw board
    before it is parsed; ``extra_uses`` are added to the floor's me_powers memory.  ``live_keys``: the live key is posted after each board (else the key the
    replay chose, so its effect on the floor memory is settled by the next board)."""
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
        lists = _lists()
        for kind in ("staff", "wand", "rod"):
            listed = dict(copy.deepcopy(raws[0]), turn=raws[0]["turn"] - 1,
                          _magic_eater_power_list={"kind": kind, "rows": lists[kind]})
            observe_lists(policy, parse_snapshot(listed, MONRACE))
        memory = _memory(first.turn)
        memory.uses.extend(extra_uses)
        setattr(policy, me_powers.MEMORY, memory)
        rows, owner = [], None
        for raw in raws:
            if owner:
                raw["_completed_operation_owner"] = owner
            board = policy.with_known_skill_exp(parse_snapshot(raw, MONRACE))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                key = policy.choose_key(board)
            rows.append((board.turn, key, policy.last_reason))
            live_key, live_owner = LIVE[board.turn]
            posted, owner = (live_key, live_owner) if live_keys else (key, policy.last_reason)
            if posted:
                policy.confirm_key_posted(posted)
        return rows
    finally:
        directory.cleanup()


class LandingDetectRecordedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.live = drive()
        cls.own = drive(live_keys=False)

    def test_the_fight_and_the_escape_keep_the_live_keys(self):
        before = [row for row in self.live if row[0] <= ESCAPE]
        self.assertEqual(len(before), 4)
        self.assertEqual([(turn, key, reason) for turn, key, reason in before],
                         [(turn, *LIVE[turn]) for turn, *_ in before])

    def test_the_floor_s_old_detection_near_the_landing_does_not_cover_it(self):
        # The arrival's Detect Evil at (31,102), 12 cells from the landing, 1875 game turns before;
        # the newer ones (1555735-1555833) stand 90+ cells away.
        landing = next(board for board in DATA["boards"] if board["turn"] == LANDING)
        here = Position(landing["player"]["y"], landing["player"]["x"])
        self.assertEqual(here, Position(43, 102))
        casts = [use for use in _memory(LANDING).uses if use.reason.endswith(":detect-evil")]
        near = [use for use in casts if max(abs(use.position.y - here.y), abs(use.position.x - here.x)) < 30]
        self.assertEqual([(use.position, use.turn) for use in near], [(Position(31, 102), 1554681)])
        self.assertGreaterEqual(LANDING - near[0].turn, me_powers.HUNT_REDETECT_GAME_TURNS)

    def test_the_landing_detects_monsters_before_traps_map_and_light(self):
        # Recorded: Detect Traps, Magic Mapping, Light, then Detect Evil for the rest.
        self.assertEqual([LIVE[turn] for turn in LANDINGS], [
            ("mAm", "me-power:left-detected-trap-area:detect-traps"),
            ("mAj", "me-power:stairs-needed-and-unknown:map-area"),
            ("mAi", "me-power:dark-room:lite-area"),
            (DETECT_EVIL, "me-power:before-rest:detect-evil")])
        row = next(row for row in self.live if row[0] == LANDING)
        self.assertEqual(row, (LANDING, DETECT_EVIL, "me-power:undetected-before-utility:detect-evil"))

    def test_after_the_detection_lands_the_utility_casts_follow(self):
        # The replay's own keys posted: the detection lands at (43,102) and covers the cell, so the
        # trap detection and the map follow (the room the live Light lit is no longer dark).
        by_turn = {turn: (key, reason) for turn, key, reason in self.own}
        self.assertEqual(by_turn[LANDING], (DETECT_EVIL, "me-power:undetected-before-utility:detect-evil"))
        self.assertEqual(by_turn[1556563], ("mAm", "me-power:left-detected-trap-area:detect-traps"))
        self.assertEqual(by_turn[1556574], ("mAj", "me-power:stairs-needed-and-unknown:map-area"))
        reasons = [reason for _turn, _key, reason in self.own]
        self.assertFalse(any(reason.endswith(":lite-area") for reason in reasons[:reasons.index(by_turn[LANDING][1])]))

    def test_the_flock_board_still_teleports(self):
        row = next(row for row in self.live if row[0] == 1556598)
        self.assertEqual(row[1:], LIVE[1556598])


class LandingDetectConstructedTest(unittest.TestCase):
    def test_a_fresh_detection_covering_the_landing_is_not_repeated(self):
        # CONSTRUCTED: a Detect Evil landed on the landing cell 11 game turns before the board.
        fresh = me_powers.Use(("staff", 15), ("staff", 15), "new-floor", Position(43, 102), LANDING - 11,
                              "me-power:new-floor:detect-evil", DETECT_EVIL)
        rows = drive(until=LANDING, extra_uses=(fresh,))
        self.assertEqual(rows[-1], (LANDING, *LIVE[LANDING]))

    def test_an_old_detection_on_the_landing_cell_is_cast_again(self):
        # CONSTRUCTED: the same cast HUNT_REDETECT_GAME_TURNS old no longer covers the cell.
        old = me_powers.Use(("staff", 15), ("staff", 15), "new-floor", Position(43, 102),
                            LANDING - me_powers.HUNT_REDETECT_GAME_TURNS,
                            "me-power:new-floor:detect-evil", DETECT_EVIL)
        rows = drive(until=LANDING, extra_uses=(old,))
        self.assertEqual(rows[-1], (LANDING, DETECT_EVIL, "me-power:undetected-before-utility:detect-evil"))


if __name__ == "__main__":
    unittest.main()
