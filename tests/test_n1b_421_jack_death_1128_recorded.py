"""n1-b life-421's death on Angband 49F to 『影のジャック』 (supervisor 2026-11-28).

n1-b life-421 (Klackon Magic-Eater CL36, HP 578, speed +3, no telepathy, no resistance to
blindness or darkness) met every row of the depth table at 49F and recalled there.  『影のジャック』
(race 670: L42, speed +40, 1_IN_3 BLIND / HEAL / BA_DARK / HASTE / CONF, MonraceDefinitions.jsonc)
hit it with darkness storms (BA_DARK 50+4*42+10d10, mspell-damage-calculator.cpp:216-219; halved
when cast beside the player, effect-player.cpp:209) that blinded it (effect-player-resist-hurt.cpp:
447-453); blind, no scroll is read (cmd-read.cpp:37).

Three answers, each asked here on the recorded boards through ``choose_key``:

* (a) no 40F gate (owner 2026-11-29 「…一部の強敵に合わせてゲートを作ると全体の進行が遅れるので天秤に
  かけること。」): a character with no blindness protection and no blind-usable teleport carries one
  Staff of Teleportation from 40F (blind_teleport_staff): the Magic shop's shelved staff of the
  visit (row 39, 3,546 gold) is the page's purchase, a Home one is taken out, and with none seen
  the departure is live's ('rja', row 364): no stop.
* (b1) the absorbed Teleportation of the first storm (5963682, ``emergency:teleport:absorbed-power``,
  the storm's damage its proof of a line of fire) counts toward the two-escape return (owner
  2026-11-09 「全部の逃げを数える」): the observation of 5963691 read the previous decision's label
  after me_powers.drop_standing_label had dropped it, so no absorbed-power escape was counted.
* (b2) blind at HP 181 after two unseen storms of 132 (5968378), the absorbed Teleportation (97%)
  is cast before the Healing potion (owner 2026-10-03 「巻物を読めなくする攻撃（盲目・混乱）を避ける
  ための緊急脱出の時は、回復量に関係なくテレポートを先に読む」; live drank it and died to the next storms).

  Supervisor 2026-12-03 (n1-c life-228, tests/test_unseen_pressure_1203_recorded.py): an unseen
  hit of a fifth of the maximum HP is answered by *Destruction* first, the self-teleport without
  one (recall_wait_teleport ``big_hit_key``), so the storms of (b1) and (b2) cast the absorbed
  *Destruction* (``UNSEEN_ESCAPE``); the replay posts the live keys, so none of them lands, and
  the next ask reads the *Destruction* not taken (destruction_use ``_falls_back``) and answers with
  the absorbed Teleportation.  (b1)'s count is asked of the live teleport: DECLARED CONSTRUCTED, the
  replay with no *Destruction* offered (destruction_use ``key`` None), whose answer is live's key.

Recorded (tests/extract_n1b_421_jack_death_1128_fixture.py): the 49F boards of two windows, the
live decisions, the absorbed-power lists of the town-arrival checkpoint, the town visit's rows 0-39
from the arrival checkpoint and its rows 360-364 with the policy of row 360.

DECLARED CONSTRUCTED:
* the absorbed-power lists are those of the town-arrival checkpoint (turn 5945741; the snapshot log
  does not carry them);
* the 49F windows are replayed from a fresh production policy primed with their first board
  (partial state: the window's memories only), each decision completed with the live key;
* the town's row-360 policy is the arrival checkpoint replayed through rows 0-359 following the live
  keys on main 482cacd58 (``town-360.ckpt``);
* (a): the character's absorbed Teleportation is left out (``blind_teleport_staff.absorbed`` False:
  n1-b 421 had one, so the rule did not apply to it); a Home Staff of Teleportation (the pack's first row
  made one, the shelf's name), and the page read as a warrior (class 0) with and without it carried (the
  withdrawal and the retention).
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

from dataclasses import replace
from unittest import mock

from hengbot import blind_teleport_staff, destruction_use, fundraising_route
from hengbot.model import STORE_MAGIC, SV_STAFF_TELEPORTATION, TVAL_STAFF, parse_snapshot
from hengbot.monrace_knowledge import load_monrace_knowledge
from hengbot.policy import staged_prompt_chain_matches
from support.town_arrival_fixture import load
from tests.support.recorded import EDIT, _policy

FIXTURE = Path(__file__).with_name("fixtures") / "n1b-421-jack-death-1128"
JACK = 670
FIRST_STORM, AFTER_FIRST_STORM = 5963682, 5963691
LAST_STORM, DEATH_BOARD = 5968370, 5968378
TELEPORT_KEY, TELEPORT_REASON = "mAe", "emergency:teleport:absorbed-power"
UNSEEN_ESCAPE = ("emergency:destruction:recall-wait-unseen:absorbed-power", "mA3")
TOWN_FIRST, TOWN_DEPARTURE = 360, 364
# The arrival visit's row of the Magic shop's page shelving a Staff of Teleportation.
SHELF_ROW = 39


def _xz(name):
    return lzma.decompress((FIXTURE / name).read_bytes()).decode("utf-8")


class N1b421JackDeath1128RecordedTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.monrace = load_monrace_knowledge(EDIT / "MonraceDefinitions.jsonc")
        cls.boards = [json.loads(line) for line in _xz("boards-49f.jsonl.xz").splitlines() if line.strip()]
        cls.live = {turn: (reason, key) for turn, reason, key in json.loads(_xz("live-decisions.json.xz"))}
        cls.lists = json.loads(_xz("me-device-lists.json.xz"))

    def replay(self, first, asked):
        """Replay the window from ``first`` to the board before ``asked``, each decision completed
        with the live key: (policy, the asked raw board, [(turn, reason, key)])."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        policy = _policy(Path(directory.name), self.monrace)
        window = [raw for raw in self.boards if first <= raw["turn"] <= asked]
        start = parse_snapshot(copy.deepcopy(window[0]), self.monrace)
        policy.prime(start)
        policy._skill_exp_cache = (0, 0, start.player.level, policy._town_visit_epoch)
        # DECLARED CONSTRUCTED (module docstring): the absorbed-power lists.
        policy._me_device_lists = {kind: (start.turn, tuple(rows))
                                   for kind, (_turn, rows) in self.lists.items()}
        decided, previous = [], None
        for count, raw in enumerate(window):
            raw = copy.deepcopy(raw)
            if previous is not None:
                raw["_completed_operation_sequence"] = count
                raw["_completed_operation_owner"] = previous
            if raw["turn"] == asked:
                return policy, raw, decided
            _board, key, reason = self.decide(policy, raw)
            decided.append((raw["turn"], reason, key))
            live_reason, live_key = self.live[raw["turn"]]
            previous = live_reason if live_key else None
            if live_key:
                policy.confirm_key_posted(live_key)
        raise AssertionError(f"board {asked} is not in the fixture")

    def decide(self, policy, raw):
        board = policy.with_known_skill_exp(parse_snapshot(copy.deepcopy(raw), self.monrace))
        with contextlib.redirect_stdout(io.StringIO()):
            key = policy.choose_key(board)
        return board, key, policy.last_reason

    def test_b1_the_absorbed_teleport_from_the_unseen_storm_is_counted(self):
        policy, raw, decided = self.replay(5963540, AFTER_FIRST_STORM)
        # 『影のジャック』 was seen at 5 cells on 5963557 and the scroll read (as live); the projection
        # path from it to the player crossed known walls, so that read is not counted (owner
        # 2026-11-14 「射線が通っている場合のみ」).
        self.assertIn(JACK, [m["race_id"] for m in next(
            r for r in self.boards if r["turn"] == 5963557)["visible_monsters"]])
        self.assertEqual(dict((t, (r, k)) for t, r, k in decided)[5963557],
                         ("emergency:teleport", "rj"))
        self.assertEqual(dict((t, (r, k)) for t, r, k in decided)[FIRST_STORM],
                         UNSEEN_ESCAPE)
        self.assertIn("何かが暗黒の嵐の呪文を念じた。", next(
            r for r in self.boards if r["turn"] == FIRST_STORM)["messages"])
        with mock.patch.object(destruction_use, "key", lambda *_args, **_kwargs: None):
            policy, raw, decided = self.replay(5963540, AFTER_FIRST_STORM)
            self.assertEqual(dict((t, (r, k)) for t, r, k in decided)[FIRST_STORM],
                             (TELEPORT_REASON, TELEPORT_KEY))
            self.decide(policy, raw)
        # Live (and main): 0, the absorbed-power label dropped before the observation read it.
        self.assertEqual(policy._dive_emergencies, 1)

    def test_b2_blind_at_181_the_absorbed_teleport_goes_before_the_heal(self):
        policy, raw, decided = self.replay(5968200, DEATH_BOARD)
        self.assertEqual(dict((t, (r, k)) for t, r, k in decided)[LAST_STORM],
                         UNSEEN_ESCAPE)
        board, key, reason = self.decide(policy, raw)
        self.assertTrue(board.player.blind)
        self.assertEqual(board.player.hp, 181)
        self.assertEqual(policy._last_damage_amount, 264)
        # Recorded: ('item:heal', 'qh'); the next two storms killed the player.
        self.assertEqual(self.live[DEATH_BOARD], ("item:heal", "qh"))
        # The storm's *Destruction* was not taken (live's key posted): the absorbed Teleportation.
        self.assertEqual((reason, key), (TELEPORT_REASON, TELEPORT_KEY))

    def town(self, name, rows):
        """``name``'s town rows decided through ``choose_key`` up to row ``rows`` (excluded), each
        completed with the live key: (policy, [(row, reason, key)], the remaining steps)."""
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        policy, recorded, steps = load(FIXTURE / name, Path(scratch.name))
        self.addCleanup(policy._home_disposal.history_path.unlink, missing_ok=True)
        chosen = []
        for row, supply in steps[:rows]:
            board = supply()
            with contextlib.redirect_stdout(io.StringIO()):
                key = policy.choose_key(board)
            chosen.append((row["row"], policy.last_reason, key))
            if row["key"]:
                policy.confirm_key_posted(row["key"])
                chain = policy.peek_staged_prompt_chain()
                if chain is not None and staged_prompt_chain_matches(chain, row["key"]):
                    policy.commit_staged_prompt_chain({"outcome": "released", "posted": row["key"]})
        return policy, chosen, steps[rows:]

    def test_a_the_magic_shops_staff_is_bought_and_a_home_one_taken_out(self):
        with mock.patch.object(blind_teleport_staff, "absorbed", return_value=False):
            policy, _chosen, rest = self.town("arrival", SHELF_ROW)
            recorded, supply = rest[0]
            page = supply()
            self.assertEqual(page.store.store_type, STORE_MAGIC)
            shelved = [item for item in page.store.items if blind_teleport_staff.is_staff(item)]
            self.assertEqual([item.price for item in shelved], [3546])
            self.assertGreaterEqual(fundraising_route.recall_depth(page), blind_teleport_staff.BLINDING_DEPTH)
            self.assertFalse(blind_teleport_staff.protected(page))
            self.assertTrue(blind_teleport_staff.purchase_wanted(policy, page))
            with contextlib.redirect_stdout(io.StringIO()):
                policy.choose_key(page)
                ware = policy._next_purchase(page)
            self.assertTrue(blind_teleport_staff.is_staff(ware))
            self.assertIn("priority-ware:blind-staff",
                          [match.rung_id for match in policy._matching_live_purchase_rungs(page, ware)])
            # A Home staff with none carried is taken out instead of bought.
            staff = replace(page.inventory[0], tval=TVAL_STAFF, sval=SV_STAFF_TELEPORTATION,
                            name=shelved[0].name, charges=6, pval=6, aware=True, known=True,
                            count=1, slot=chr(ord("a") + len(page.inventory)))
            home = replace(staff)
            policy._home_knowledge_items = (*policy._home_knowledge_items, home)
            self.assertFalse(blind_teleport_staff.purchase_wanted(policy, page))
            # Read as a warrior (class 0): the Magic-Eater's staff sequence takes a Home staff out
            # to absorb it whatever this rule says.
            warrior = replace(page, player=replace(page.player, class_id=0))
            self.assertEqual(policy._procurement_missing_amount(warrior, home), 1)
            kept = staff
            carrying = replace(warrior, inventory=(*warrior.inventory, kept))
            self.assertEqual(policy._procurement_missing_amount(carrying, home), 0)
            self.assertEqual(policy._retention_reservation_detail(carrying, kept),
                             (1, blind_teleport_staff.RETENTION_BRANCH))
        # Recorded (the absorbed Teleportation held): nothing wanted.
        self.assertFalse(blind_teleport_staff.applies(policy, page))

    def test_a_with_no_staff_seen_the_departure_is_lives(self):
        with mock.patch.object(blind_teleport_staff, "absorbed", return_value=False):
            policy, chosen, _rest = self.town("town", TOWN_DEPARTURE - TOWN_FIRST + 1)
        self.assertEqual(chosen[-1], (TOWN_DEPARTURE - TOWN_FIRST, "town:recall-to-angband", "rja"))


if __name__ == "__main__":
    unittest.main()
