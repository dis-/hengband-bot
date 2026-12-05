"""The melee battle on Angband 99F/100F (melee_finale_battle, supervisor 2026-12-05 stage S4).

Owner 2026-12-05 (verbatim), the two lines the loop is written for:
「n1-a の戦い方について。仙術の魔法で召喚された敵に対応できないケースは非常に多いが、その場合どう立ち回る
つもりか。基本的にはテレポートで離脱しなければならないはずである。」 and 「寄り直す間はうまく壁を挟んで
召喚や攻撃魔法を受けないようにしなければならない」.  The coordinator's additions of the same day: a
QUESTOR inside *Destruction* is healed to full and teleported (spells-floor.cpp destroy_area), so no
*Destruction* once the fight started unless the target is shown beyond the worst radius + 2; and the
STR/DEX restore against the Serpent's BITE LOSE_ALL.

Recorded: n1-a life-546 (tests/fixtures/n1a-546-melee-finale-1205: Rogue Lv50, Sorcery, HP 1129,
5+5 blows, its pack, equipment and spell lists -- Banishment 'untried' at 32% failure) and the
floor of n1-b life-411's Angband 99F arrival board (tests/fixtures/n1b-411-angband-cap-1119: the
grids, the depth and Oberon's quest 8 TAKEN).

DECLARED CONSTRUCTED:
* the board: the 99F floor's grids, depth and quests with n1-a's player (at the 99F board's
  position), pack and equipment; the cells around the player opened in a box, walls where a test
  names them; the monsters a test names (Oberon, race 860, from the recorded 99F row with the
  knowledge's HP; summoned ones as copies of it with another race);
* the melee style played: finale_style ``ACTIVE_STYLES`` patched to include MELEE for each test
  (production keeps DEVICE only), and finale_prep's lifted mark;
* the pack: *Healing* (20) and *Destruction* scrolls (3) added from the recorded Healing row, the
  Mushrooms of Restoring and Restore Strength potions where a test names them;
* the floor's first board (no target, decided 10 game turns earlier, its sweep use then
  forgotten) before each test's own board;
* the haste shown (the speed field yellow) and Heroism on the status bar unless a test says not;
* the Banishment row's failure for the positive pin (the recorded row reads 68% success);
* the target's HP (hurt), the HP of the player, the stat drain (top above use), the game turn
  advanced for the wait bound, the phase (RECOVER) and last-seen cell after an escape.
"""
import tests  # noqa: F401 -- isolate runtime files for a bare-module run

import contextlib
import copy
import io
import json
import lzma
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from hengbot import angband_finale_battle as device, destruction_use, finale_prep, finale_style
from hengbot import line_of_fire, melee_finale_battle as melee, realm_spells, stationary_bounds
from hengbot.model import (
    SV_POTION_RESTORE_STR, SV_POTION_STAR_HEALING, SV_SCROLL_STAR_DESTRUCTION, TVAL_FOOD,
    TVAL_POTION, TVAL_SCROLL, GridState, Position, game_distance, parse_snapshot,
)
from hengbot.policy_constants import DIRECTION_KEYS, MONSTER_SPELL_MAX_RANGE, WAIT_KEY
from support.town_arrival_fixture import load

N1A = Path(__file__).with_name("fixtures") / "n1a-546-melee-finale-1205"
FLOOR = Path(__file__).with_name("fixtures") / "n1b-411-angband-cap-1119"
OBERON = 860
SUMMON_LINE = "オベロンがアンバーの王族を召喚した！"
PLAYED = frozenset({finale_style.DEVICE, finale_style.MELEE})
STEP_OF = {key: delta for delta, key in DIRECTION_KEYS.items()}


def decide(policy, board):
    """One decision through the policy's entry (the board observed, then the ladder)."""
    with contextlib.redirect_stdout(io.StringIO()):
        key = policy.choose_key(board)
    return key, policy.last_reason


class MeleeFinaleBattleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = TemporaryDirectory()
        cls.base, _journal, steps = load(N1A, Path(cls.scratch.name))
        cls.town = cls.base._with_cached_skill_exp(steps[0][1]())
        raw = json.loads(lzma.decompress((FLOOR / "angband-99f-board.json.xz").read_bytes()))
        raw["player"]["food_state"] = "full"
        cls.floor = parse_snapshot(raw, cls.base._monrace_knowledge)

    @classmethod
    def tearDownClass(cls):
        cls.base._home_disposal.history_path.unlink(missing_ok=True)
        cls.scratch.cleanup()

    def setUp(self):
        patcher = mock.patch.object(finale_style, "ACTIVE_STYLES", PLAYED)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.policy = copy.deepcopy(self.base)
        finale_prep.phase(self.policy).lifted = True
        self.here = self.floor.player.position
        self.turn = self.floor.turn

    # -- the constructed boards ----------------------------------------------------------

    def at(self, dy, dx):
        return Position(self.here.y + dy, self.here.x + dx)

    def monster(self, race, cell, index, *, hp=None):
        template = self.floor.visible_monsters[1]
        knowledge = self.policy._monrace_knowledge.get(race)
        full = getattr(knowledge, "max_hp", 10000)
        name = "オベロン" if race == OBERON else getattr(knowledge, "name", template.name)
        return replace(template, index=index, race_id=race, position=cell, asleep=False,
                       hp=full if hp is None else hp, max_hp=full, name=name,
                       distance=game_distance(self.here, cell))

    def item(self, slot, tval, sval, count, name):
        healing = next(item for item in self.town.inventory if (item.tval, item.sval) == (75, 37))
        return replace(healing, slot=slot, tval=tval, sval=sval, count=count, name=name)

    def board(self, *, oberon=None, oberon_hp=None, others=(), sensed=(), box=6, walls=(), hp=None,
              hasted=True, hero=True, star=20, scrolls=3, pack=(), messages=(), drained=None,
              turn=0, blows=None):
        grids = dict(self.floor.grids)
        for dy in range(-box, box + 1):
            for dx in range(-box, box + 1):
                cell = self.at(dy, dx)
                base = grids.get(cell) or GridState(cell, True, True, False, False, False, False, False)
                grids[cell] = replace(base, known=True, passable=True, wall=False, can_dig=False,
                                      permanent=False, is_closed_door=False, is_door=False,
                                      trap=False, marked=True, in_view=True, lit=True,
                                      has_up_stairs=False, has_down_stairs=False, allows_los=True)
        for cell in walls:
            base = grids.get(cell) or GridState(cell, True, False, True, False, False, False, False)
            grids[cell] = replace(base, known=True, passable=False, wall=True, can_dig=True,
                                  permanent=False, in_view=True, allows_los=False)
        monsters = []
        if oberon is not None:
            monsters.append(self.monster(OBERON, oberon, 900, hp=oberon_hp))
        monsters += [self.monster(race, cell, 901 + n) for n, (race, cell) in enumerate(others)]
        detected = [self.monster(race, cell, 950 + n) for n, (race, cell) in enumerate(sensed)]
        player = replace(self.town.player, position=self.here)
        if hp is not None:
            player = replace(player, hp=hp)
        if hasted:
            player = replace(player, speed_display=(player.speed + 10, "+36", "yellow", False))
        player = replace(player, status_bar=("heroism",) if hero else ())
        if drained is not None:
            stat, points = drained
            index = ("str", "int", "wis", "dex", "con", "chr").index(stat)
            use = list(player.stat_use)
            use[index] -= points
            player = replace(player, stat_use=tuple(use), drained_stats=(stat,))
        if blows is not None:
            player = replace(player, main_hand_blows=blows[0], sub_hand_blows=blows[1])
        inventory = list(self.town.inventory)
        if star:
            inventory.append(self.item("x", TVAL_POTION, SV_POTION_STAR_HEALING, star, "*体力回復*の薬"))
        if scrolls:
            inventory.append(self.item("y", TVAL_SCROLL, SV_SCROLL_STAR_DESTRUCTION, scrolls,
                                       "*破壊*の巻物"))
        for slot, kind in pack:
            if kind == "mushroom":
                inventory.append(self.item(slot, TVAL_FOOD, 19, 3, "復活のキノコ"))
            elif kind == "restore-str":
                inventory.append(self.item(slot, TVAL_POTION, SV_POTION_RESTORE_STR, 3, "腕力復活の薬"))
        return replace(self.floor, grids=grids, visible_monsters=monsters, detected_monsters=detected,
                       player=player, inventory=inventory, equipment=self.town.equipment,
                       messages=tuple(messages), turn=self.turn + turn)

    def held(self, board):
        return device.battle(self.policy, board)

    def in_battle(self, board=None):
        """Past the arrival sweep (the device's, its own tests): the floor's first board decided
        (the floor change forgets the battle's memory, floor_visit_memory), then the phase."""
        decide(self.policy, self.board(scrolls=0, hasted=False, turn=-10))
        # DECLARED CONSTRUCTED: that board's sweep use forgotten (as if it landed).
        setattr(self.policy, destruction_use.MEMORY, None)
        self.held(board or self.floor).phase = device.BATTLE

    def slot_of(self, board, tval, sval):
        return next(item.slot for item in board.inventory if (item.tval, item.sval) == (tval, sval))

    # -- (c) 「*体力回復* が 800 未満で」: adjacent below 800, *Healing* ------------------------------

    def test_c_below_800_adjacent_drinks_star_healing(self):
        self.in_battle()
        board = self.board(oberon=self.at(0, 1), hp=799)
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, melee.STAR_HEAL_REASON)
        self.assertIn(self.slot_of(board, TVAL_POTION, SV_POTION_STAR_HEALING), key)
        self.setUp()
        self.in_battle()
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), hp=800))
        self.assertEqual(reason, melee.STRIKE_REASON)

    def test_adjacent_buffs_then_strikes(self):
        self.in_battle()
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), hasted=False))
        self.assertEqual(reason, melee.HASTE_REASON)
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), hero=False))
        self.assertEqual(reason, melee.HERO_REASON)
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1)))
        self.assertEqual(reason, melee.STRIKE_REASON)

    # -- (a) the owner's 「基本的にはテレポートで離脱」: a summon, the Teleportation scroll ---------------

    def test_a_summon_reads_teleportation_at_full_hp(self):
        self.in_battle()
        board = self.board(oberon=self.at(0, 1), others=[(544, self.at(2, 2))], messages=(SUMMON_LINE,))
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, device.TELEPORT_REASON)
        self.assertEqual(key, "r" + self.slot_of(board, TVAL_SCROLL, 9))
        held = self.held(board)
        self.assertEqual((held.phase, held.melee.escape), (device.RECOVER, "summon"))

    # -- (b) Banishment only when all three hold ----------------------------------------------------

    def reliable_banishment(self):
        """DECLARED CONSTRUCTED: the Banishment row at 5% failure (recorded 32%)."""
        listing = realm_spells.listing(self.policy, melee.BANISHMENT // realm_spells.SPELLS_PER_BOOK)
        listing["rows"][melee.BANISHMENT] = dict(listing["rows"][melee.BANISHMENT], fail=5,
                                                 status="available")

    def summoned_board(self, **kwargs):
        return self.board(oberon=self.at(0, 1), messages=(SUMMON_LINE,), **kwargs)

    def test_b_banishment_when_all_three_hold(self):
        self.in_battle()
        self.reliable_banishment()
        board = self.summoned_board(others=[(544, self.at(2, 2))])
        self.assertGreaterEqual(realm_spells.success(self.policy, board, melee.BANISHMENT),
                                realm_spells.RELIABLE_MIN_SUCCESS)
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, melee.BANISH_REASON)
        self.assertTrue(key.startswith("m"), key)

    def test_b_no_banishment_with_a_res_tele_summon(self):
        self.in_battle()
        self.reliable_banishment()
        res_tele = next(race for race, knowledge in sorted(self.policy._monrace_knowledge.items())
                        if race not in (OBERON, 862) and "RES_TELE" in getattr(knowledge, "flags", ()))
        key, reason = decide(self.policy, self.summoned_board(others=[(544, self.at(2, 2)),
                                                                     (res_tele, self.at(-2, 2))]))
        self.assertEqual(reason, device.TELEPORT_REASON)

    def test_b_no_banishment_with_a_merely_sensed_monster(self):
        self.in_battle()
        self.reliable_banishment()
        key, reason = decide(self.policy, self.summoned_board(others=[(544, self.at(2, 2))],
                                                              sensed=[(544, self.at(-12, 0))]))
        self.assertEqual(reason, device.TELEPORT_REASON)

    def test_b_no_banishment_below_the_reliability_line(self):
        """The recorded row: 68% success (32% failure), under RELIABLE_MIN_SUCCESS."""
        self.in_battle()
        board = self.summoned_board(others=[(544, self.at(2, 2))])
        self.assertLess(realm_spells.success(self.policy, board, melee.BANISHMENT) or 0,
                        realm_spells.RELIABLE_MIN_SUCCESS)
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, device.TELEPORT_REASON)

    # -- (d) after an escape the heal is drunk only in a covered cell ----------------------------------

    def escaped(self, oberon):
        """The teleport on a summon, Oberon seen at ``oberon`` (the last-seen cell)."""
        self.in_battle()
        decide(self.policy, self.board(oberon=oberon, messages=(SUMMON_LINE,), others=[(544, self.at(3, 3))]))
        self.assertEqual(self.held(self.floor).phase, device.RECOVER)

    def wall_column(self, dx, rows=range(-6, 7)):
        return [self.at(dy, dx) for dy in rows]

    def test_d_heals_only_in_a_covered_cell(self):
        # A wall at dx=3 with a gap at dy=0: the player's cell sees the last-seen cell through it.
        walls = [cell for cell in self.wall_column(3) if cell != self.at(0, 3)]
        self.escaped(self.at(0, 6))
        exposed = self.board(walls=walls, hp=700 + 100)
        source = melee._Source(self.at(0, 6))
        self.assertFalse(melee.covered(self.policy, exposed, source, self.here))
        key, reason = decide(self.policy, exposed)
        self.assertEqual(reason, melee.COVER_STEP_REASON)
        stepped = melee.cover_choice(self.policy, exposed, source)
        self.assertIsNotNone(stepped)
        self.assertTrue(melee.covered(self.policy, exposed, source, stepped[0]))
        # The covered cell (two rows off the gap's line): the heal there.
        self.here = self.at(-3, 0)
        covered_board = self.board(walls=walls, hp=800)
        self.assertTrue(melee.covered(self.policy, covered_board, source, self.here))
        key, reason = decide(self.policy, covered_board)
        self.assertEqual(reason, melee.HEAL_REASON)

    # -- (e) the walk back never stands where the target's line reaches the cell or a neighbour ------

    def boards_for_the_walk(self):
        """(walls, Oberon's cell) of several grounds: a pillar, an L corner, a door gap, a
        corridor mouth."""
        return [
            ([self.at(dy, 3) for dy in range(-2, 3)], self.at(0, 6)),
            ([self.at(-2, dx) for dx in range(-1, 6)] + [self.at(dy, 5) for dy in range(-2, 4)],
             self.at(-4, 6)),
            ([cell for cell in self.wall_column(2) if cell != self.at(-4, 2)], self.at(2, 5)),
            ([self.at(-1, dx) for dx in range(1, 7)] + [self.at(1, dx) for dx in range(1, 7)],
             self.at(0, 6)),
            ([self.at(dy, -2) for dy in range(-6, 7) if dy != 4] + [self.at(dy, 2) for dy in range(-6, 3)],
             self.at(5, -5)),
        ]

    def assert_unseen(self, board, step, target):
        """No line of fire from ``target`` to ``step`` nor to a PROJECTION grid beside it (the
        game's adjacent_grid_check reads such grids only, mspell-lite.cpp:64)."""
        for near in [step] + [Position(step.y + dy, step.x + dx) for dy, dx in melee.DIRECTIONS]:
            if near != step and self.policy._may_block_projection(board, near):
                continue
            self.assertFalse(line_of_fire.cell_exposed(self.policy, board, target, near), (step, near))

    def test_e_walk_steps_only_on_covered_cells(self):
        """Every step the battle walks with the target shown -- back toward it or to a covered
        cell from a covered one -- lands on a covered cell, but the step that makes it adjacent;
        a cell two from the target always has an open neighbour beside it, so from farther the
        walk ends at a covered cell and waits there for the target's own move."""
        steps = 0
        for n, (walls, oberon) in enumerate(self.boards_for_the_walk()):
            with self.subTest(board=n):
                self.setUp()
                self.in_battle()
                board = self.board(oberon=oberon, walls=walls)
                target = board.visible_monsters[0]
                for _walk in range(6):
                    here = self.here
                    key, reason = decide(self.policy, board)
                    self.assertIn(reason, {melee.APPROACH_REASON, melee.COVER_STEP_REASON,
                                           melee.COVER_WAIT_REASON, melee.HASTE_REASON,
                                           melee.HERO_REASON}, reason)
                    if reason not in {melee.APPROACH_REASON, melee.COVER_STEP_REASON}:
                        break
                    dy, dx = STEP_OF[key]
                    step = Position(here.y + dy, here.x + dx)
                    was_covered = melee.covered(self.policy, board, target, here)
                    if max(abs(step.y - oberon.y), abs(step.x - oberon.x)) > 1 and (
                            was_covered or reason == melee.APPROACH_REASON):
                        self.assert_unseen(board, step, target)
                        steps += 1
                    self.here = step
                    board = self.board(oberon=oberon, walls=walls)
                self.here = self.floor.player.position
        self.assertGreater(steps, 0)

    def test_e_from_cover_the_wait_cell_is_reached_through_cover(self):
        """A covered player moves to a better covered cell only over covered cells (a layout
        where the shortest way crosses a cell the target's line reaches beside it)."""
        rubble = [(-5, -5), (-5, -1), (-5, 3), (-4, 2), (-4, 5), (-3, -3), (-3, -1), (-3, 2),
                  (-3, 3), (-2, -3), (-2, -2), (-1, -2), (-1, 2), (0, 4), (1, -5), (1, -1), (1, 3),
                  (2, -2), (2, -1), (2, 3), (3, -5), (3, -4), (3, -3), (3, -1), (4, -4), (4, -2),
                  (4, 4)]
        self.in_battle()
        board = self.board(oberon=self.at(-4, -5), walls=[self.at(*cell) for cell in rubble])
        target = board.visible_monsters[0]
        self.assertTrue(melee.covered(self.policy, board, target, self.here))
        cell, step = melee.cover_choice(self.policy, board, target)
        self.assertIsNotNone(step)
        self.assertTrue(melee.covered(self.policy, board, target, step))
        self.assert_unseen(board, step, target)

    # -- (f) the covered wait is bounded ---------------------------------------------------------

    def test_f_the_covered_wait_hands_over(self):
        # Oberon behind a closed wall box: no covered walk reaches a cell beside him.
        ring = [self.at(dy, dx) for dy in range(-2, 3) for dx in range(4, 9)
                if dy in (-2, 2) or dx in (4, 8)]
        self.in_battle()
        board = self.board(oberon=self.at(0, 6), walls=ring)
        key, reason = decide(self.policy, board)
        self.assertEqual((key, reason), (WAIT_KEY, melee.COVER_WAIT_REASON))
        later = self.board(oberon=self.at(0, 6), walls=ring, turn=melee.COVER_WAIT_GAME_TURNS)
        key, reason = decide(self.policy, later)
        self.assertNotEqual(reason, melee.COVER_WAIT_REASON)
        self.assertEqual(self.held(board).melee.bound, "teleport")
        bound = stationary_bounds.BY_REASON[melee.COVER_WAIT_REASON]
        self.assertGreater(bound.limit, melee.COVER_WAIT_GAME_TURNS)

    # -- (g) the abort lines recall ----------------------------------------------------------------

    def test_g_abort_lines_recall(self):
        self.in_battle()
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 4), star=0))
        self.assertEqual(reason, device.RECALL_REASON)
        self.assertIn("star-healing-out", self.held(self.floor).recall_why)
        self.setUp()
        self.in_battle()
        decide(self.policy, self.board(oberon=self.at(0, 4)))
        self.held(self.floor).melee.life_used = 1
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 4)))
        self.assertEqual(reason, device.RECALL_REASON)
        self.setUp()
        self.in_battle()
        decide(self.policy, self.board(oberon=self.at(0, 4), star=60))
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 4), star=29))
        self.assertEqual(self.held(self.floor).melee.star_used, 31)  # Oberon's plan 20: 31 > 30
        self.assertEqual(reason, device.RECALL_REASON)
        self.assertIn("star-healing-overspent", self.held(self.floor).recall_why)
        self.setUp()
        self.in_battle()
        decide(self.policy, self.board(oberon=self.at(0, 4), star=60))
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 4), star=30))
        self.assertNotEqual(reason, device.RECALL_REASON)

    # -- the coordinator's *Destruction* gate: a hurt target inside the radius + 2 -----------------

    def test_no_destruction_with_the_hurt_target_within_the_clearance(self):
        hurt = 1000
        # destruction_use already spares a damaged quest target within its worst radius 17
        # (``_spared_in_circle``); 18 and 19 are this gate's own margin.
        for distance, destroys in ((10, False), (destruction_use.WORST_RADIUS + 1, False),
                                   (melee.DESTRUCTION_CLEARANCE, False),
                                   (melee.DESTRUCTION_CLEARANCE + 1, True)):
            with self.subTest(distance=distance):
                self.setUp()
                self.in_battle()
                held = self.held(self.floor)
                held.phase = device.RECOVER
                # The player covered from Oberon (a wall across the room), so the recovery's
                # walk to cover does not answer first.
                wall = [self.at(dy, 3) for dy in range(-distance - 1, distance + 2)]
                board = self.board(oberon=self.at(0, distance), oberon_hp=hurt, others=[(544, self.at(0, -3))],
                                   box=max(6, distance + 1), walls=wall)
                self.assertTrue(melee.covered(self.policy, board, board.visible_monsters[0], self.here))
                key, reason = decide(self.policy, board)
                self.assertTrue(self.held(board).melee.engaged)
                self.assertEqual(reason.startswith(destruction_use.REASON), destroys, reason)
                if destroys:
                    self.assertTrue(reason.startswith(destruction_use.REASON + melee.CLEAR_SUFFIX), reason)
                    # destruction_use's one order: a reliable staff's charge before a scroll.
                    self.assertIn(key[0], "ur", key)

    def test_no_destruction_with_the_target_shown_nowhere(self):
        """The fight started and the target not shown: no *Destruction* (detect first)."""
        self.in_battle()
        held = self.held(self.floor)
        held.phase = device.RECOVER
        melee.memory(held).engaged = True
        held.last_seen = (self.here.y, self.here.x + 30)
        key, reason = decide(self.policy, self.board(others=[(544, self.at(0, -3))], box=8))
        self.assertFalse(reason.startswith(destruction_use.REASON), reason)

    def test_the_sweep_stops_once_the_fight_started(self):
        board = self.board(oberon=self.at(0, 8), oberon_hp=1000, others=[(544, self.at(0, -3))], box=9)
        self.assertEqual(self.held(board).phase, device.SWEEP)
        key, reason = decide(self.policy, board)
        self.assertFalse(reason.startswith(destruction_use.REASON), reason)
        self.assertEqual(self.held(board).phase, device.BATTLE)

    # -- the coordinator's STR/DEX restore ----------------------------------------------------------

    def test_restore_drained_strength(self):
        self.in_battle()
        board = self.board(oberon=self.at(0, 1), drained=("str", 20), pack=[("z", "mushroom")])
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, melee.RESTORE_REASON)
        self.assertEqual(key, "E" + self.slot_of(board, TVAL_FOOD, 19))
        # HP below 800: *Healing* first.
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), drained=("str", 20), hp=799,
                                                     pack=[("z", "mushroom")]))
        self.assertEqual(reason, melee.STAR_HEAL_REASON)
        # No mushroom: the Restore Strength potion.
        board = self.board(oberon=self.at(0, 1), drained=("str", 20), pack=[("z", "restore-str")])
        key, reason = decide(self.policy, board)
        self.assertEqual(reason, melee.RESTORE_REASON)
        self.assertEqual(key, "q" + self.slot_of(board, TVAL_POTION, SV_POTION_RESTORE_STR))

    def test_small_drain_waits_until_the_blows_fall(self):
        self.in_battle()
        decide(self.policy, self.board(oberon=self.at(0, 1), pack=[("z", "mushroom")]))
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), drained=("dex", 10),
                                                     pack=[("z", "mushroom")]))
        self.assertEqual(reason, melee.STRIKE_REASON)
        key, reason = decide(self.policy, self.board(oberon=self.at(0, 1), drained=("dex", 10), blows=(4, 5),
                                                     pack=[("z", "mushroom")]))
        self.assertEqual(reason, melee.RESTORE_REASON)

    # -- (h) the device style is untouched -----------------------------------------------------------

    def test_device_style_is_not_handed_over(self):
        board = self.board(oberon=self.at(0, 1))
        with mock.patch.object(finale_style, "finale_style", return_value=finale_style.DEVICE):
            self.in_battle()
            key, reason = decide(self.policy, board)
        self.assertFalse(reason.startswith(melee.FIGHT_REASON), reason)
        self.assertIsNone(self.held(board).melee)

    def test_spell_range_constant(self):
        self.assertEqual(melee.DISINTEGRATE_REACH, MONSTER_SPELL_MAX_RANGE // 2)


class BattleLoopRegistrationTest(unittest.TestCase):
    """scripts/finale_style_lint.py: the melee style played only with its loop registered and
    dispatched (stage S4)."""

    def test_the_lint(self):
        import finale_style_lint as lint
        from hengbot import melee_finale_table as table
        self.assertEqual(lint.loop_findings({"BATTLE_LOOP": table.BATTLE_LOOP}), [])
        self.assertEqual(lint.loop_findings({}), [])   # not played, nothing registered: no finding
        with mock.patch.object(lint, "_melee_active", return_value=True):
            self.assertTrue(lint.loop_findings({}))
            self.assertEqual(lint.loop_findings({"BATTLE_LOOP": table.BATTLE_LOOP}), [])
            self.assertTrue(lint.loop_findings({"BATTLE_LOOP": "melee_finale_battle.missing"}))
            self.assertTrue(lint.loop_findings({"BATTLE_LOOP": "melee_finale_battle.covered"}))
        self.assertTrue(lint.loop_findings({"BATTLE_LOOP_IMPLEMENTED": True}))
        self.assertEqual(lint.lint(), [])


if __name__ == "__main__":
    unittest.main()
