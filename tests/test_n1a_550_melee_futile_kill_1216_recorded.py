"""n1-a life-550: eight one-blow kills were read as melee that does nothing (2026-12-16).

Owner 2026-12-16: 「集団の敵の評価がおかしく過剰に逃げを出しているように見える」.

Recorded (tests/extract_n1a_550_melee_futile_kill_1216_fixture.py,
``n1a-550-melee-futile-kill-1216``): n1-a life-550 (Amberite Chaos Warrior Lv34, HP 694/694,
★リンギル, four blows), the Orc cave 23F.  At turns 4720769, 778, 783, 787, 792, 797, 801 and 804
it killed eight イウォーク with one blow each (「イウォークを攻撃した。」「イウォークを葬り去った。」)
while other unhurt イウォーク stood in sight.  melee_effect's own kill list lacked 「…を葬り去った。」
(monster-damage.cpp:281-283), and it read the struck monster as any visible monster of the name,
so the eight kills counted as eight landed blows that did no damage: FUTILE_LANDED, and
attack_expectation ``blows_cannot_hurt`` made melee zero for the rest of the process.  From then
on the sleeping packs were judged from contact on the crossbow alone and left at full HP: 4742453
(7 ウルク), 4746663 (9 ブラック・オーガ), 4757692 (10 オグリロン), 4757852 (ウルク), 4760677
(ブラック・オーク and オーガ), 4770061 (洞窟オーク), every one 'flee'.

Fix: melee_effect reads kills through game_messages ``killed`` (every kill line), and counts a
blow only when the struck monster is the one visible monster of that name beside the player on
the board before and this one.

Pins: (a) the eight kill boards, decided in order, leave the record not futile; (b) each flee
scene, decided in order from its boards before with the record (a) left, is no longer 'flee'; (c)
the n1-c life-238 fight (one mercenary, 44 landed blows) still crosses FUTILE_LANDED;
(d) a blow with several same-name monsters beside the player is not counted; (e) the kill lines
of game_messages ``killed``.

DECLARED RECONSTRUCTED: fresh production policies primed with each window's first board (the
capture holds no restorable checkpoint; the life's skill list and Home list are taken as read,
as the n1-c life-238 test does).  The record of (a) is carried into (b)'s policies as the life
carried it (one process from the kills to the scenes).
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from hengbot import game_messages, kill_drops, melee_effect
from hengbot.model import parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from tests.support.recorded import EDIT, _policy

FIXTURES = Path(__file__).with_name("fixtures")
FIXTURE = FIXTURES / "n1a-550-melee-futile-kill-1216" / "boards.jsonl.xz"
KILLS = (4720769, 4720778, 4720783, 4720787, 4720792, 4720797, 4720801, 4720804)
KILLS_FROM, KILLS_TO = 4720740, 4720811
SCENES = (4742453, 4746663, 4757692, 4757852, 4760677, 4770061)
SPAN = 60
EWOK = "イウォーク"
MONRACE = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
BOARDS = [json.loads(line) for line in
          lzma.decompress(FIXTURE.read_bytes()).decode("utf-8").splitlines() if line]


def _board(raw):
    return parse_snapshot(copy.deepcopy(raw), MONRACE)


def _window(low, high):
    return [raw for raw in BOARDS if low <= raw["turn"] <= high]


class MeleeFutileKill550Test(unittest.TestCase):
    def policy(self, first):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        policy = _policy(Path(holder.name), dict(MONRACE))
        board = _board(first)
        policy.prime(board)
        # The life had read its skill list and Home list long before these boards.
        policy._skill_exp_cache = (0, 0, board.player.level, policy._town_visit_epoch)
        policy._me_power_resume_reads = False
        policy._equipment_catalog.complete_home_scan(())
        return policy

    @staticmethod
    def decide(policy, board):
        board = policy.with_known_skill_exp(board)
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        if key:
            policy.confirm_key_posted(key)
        return key, policy.last_reason

    def kills_replayed(self):
        window = _window(KILLS_FROM, KILLS_TO)
        policy = self.policy(window[0])
        for raw in window:
            self.decide(policy, _board(raw))
        return policy, _board(window[-1])

    # the record ------------------------------------------------------------------------------
    def test_the_record(self):
        for turn in KILLS:
            raw = next(raw for raw in BOARDS if raw["turn"] == turn)
            self.assertIn(f"{EWOK}を攻撃した。", raw["messages"], turn)
            self.assertIn(f"{EWOK}を葬り去った。", raw["messages"], turn)
        others = next(raw for raw in BOARDS if raw["turn"] == KILLS[1])["visible_monsters"]
        self.assertGreaterEqual(sum(monster["name"] == EWOK for monster in others), 7)
        for scene in SCENES:
            board = _board(next(raw for raw in BOARDS if raw["turn"] == scene))
            self.assertEqual((board.player.hp, board.player.max_hp), (694, 694), scene)

    # (a) -------------------------------------------------------------------------------------
    def test_eight_kills_leave_melee_measured(self):
        policy, board = self.kills_replayed()
        # Unfixed: the eight kills were eight futile blows, futile() True.
        self.assertFalse(melee_effect.futile(policy, board))
        self.assertEqual(getattr(policy, melee_effect.RECORD)[1], 0)

    # (b) -------------------------------------------------------------------------------------
    def test_flee_scenes_after_the_kills_are_not_flee(self):
        kills_policy, kills_board = self.kills_replayed()
        record = getattr(kills_policy, melee_effect.RECORD)[:2]
        answers = {}
        for scene in SCENES:
            window = _window(scene - SPAN, scene)
            policy = self.policy(window[0])
            self.assertEqual(melee_effect._weapons(_board(window[-1])),
                             melee_effect._weapons(kills_board))
            setattr(policy, melee_effect.RECORD, record)
            for raw in window:
                answer = self.decide(policy, _board(raw))
            answers[scene] = answer
        # Unfixed: ('9', 'flee'), ('9', 'flee'), ('2', 'flee'), ('9', 'flee'), ('4', 'flee'),
        # ('8', 'flee').
        self.assertFalse([scene for scene, (_, reason) in answers.items() if reason == "flee"],
                         answers)
        print("n1a-550 (b):", answers)

    # (c) -------------------------------------------------------------------------------------
    def test_life_238_fight_still_becomes_futile(self):
        fixture = FIXTURES / "n1c-238-town-death-1214" / "responses.json.xz"
        responses = json.loads(lzma.decompress(fixture.read_bytes()).decode("utf-8"))
        boards = sorted((raw for raw in responses if raw.get("type") == "player_turn"),
                        key=lambda raw: raw["turn"])
        policy = SimpleNamespace(_monrace_knowledge=MONRACE)
        crossed = None
        for raw in boards:
            if 89312 <= raw["turn"] < 89554:  # the first blow to the low-HP board
                board = _board(raw)
                melee_effect.observe(policy, board)
                if crossed is None and melee_effect.futile(policy, board):
                    crossed = (raw["turn"], board.player.hp)
        self.assertIsNotNone(crossed)
        self.assertGreaterEqual(crossed[1], 100)

    # (d) -------------------------------------------------------------------------------------
    def test_blow_into_a_pack_is_not_counted(self):
        # DECLARED CONSTRUCTED (a recorded board mutated): the kill line of board 4720778 is removed, so
        # its one landed blow left every visible イウォーク unhurt; three stood beside the player
        # on the board before (4720776: #63, #66, #67).
        before = next(raw for raw in BOARDS if raw["turn"] == 4720776)
        blow = copy.deepcopy(next(raw for raw in BOARDS if raw["turn"] == 4720778))
        blow["messages"] = [line for line in blow["messages"] if line != f"{EWOK}を葬り去った。"]
        policy = SimpleNamespace(_monrace_knowledge=MONRACE)
        melee_effect.observe(policy, _board(before))
        melee_effect.observe(policy, _board(blow))
        # Unfixed: the blow was read from the unhurt neighbours, count 1.
        self.assertEqual(getattr(policy, melee_effect.RECORD)[1], 0)

    # (e) -------------------------------------------------------------------------------------
    def test_kill_lines(self):
        killed = game_messages.killed
        self.assertEqual(killed("イウォークを葬り去った。"), ("イウォーク", 1))
        self.assertEqual(killed("せっかくだからイウォークを葬り去った。 <x2>"), ("イウォーク", 2))
        self.assertEqual(killed("ガス・スポアは爆発して粉々になった。"), ("ガス・スポア", 1))
        self.assertEqual(killed("クリーパーは爆発して死んだ。"), ("クリーパー", 1))
        self.assertEqual(killed("Because it's time, you have slain the Ewok."), ("Ewok", 1))
        self.assertEqual(killed("The Ewok explodes and dies."), ("Ewok", 1))
        self.assertIsNone(killed("イウォークを攻撃した。"))
        # kill_drops asks the same parser (the article is dropped as in q2_kill_credit).
        self.assertEqual(kill_drops._kill_line_name("You have slain the cave orc."), "cave orc")
        self.assertEqual(kill_drops._kill_line_name("ガス・スポアは爆発して粉々になった。"), "ガス・スポア")


if __name__ == "__main__":
    unittest.main()
