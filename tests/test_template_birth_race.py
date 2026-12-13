"""template_birth birth --race (2026-12-13): n1-b's next race is a Golem Magic-Eater (race 23,
src/player-info/race-types.h), made from the Mind Flayer Magic-Eater template.  The race menu answer, the check that
the new save has the wanted choices, and the new save's stats and max HP use the requested race; without --race the
birth repeats the source's choices as before."""

import tests  # noqa: F401
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))

import template_birth as tb  # noqa: E402
from tests.test_template_birth import (HP_20261210, MINDFLAYER_CAPS, game_source, player_record,  # noqa: E402
                                       save_bytes)

GOLEM = 23
MIND_FLAYER = 21
SOURCE_NAME = 'BOT_PLAY.bot_mindflayer-20261211-fixed'


def source_quick():
    return {'sex': 0, 'race': MIND_FLAYER, 'class': 16, 'personality': 10, 'realm1': 0, 'realm2': 0, 'gold': 236}


class MenuAndChoiceTest(unittest.TestCase):
    def test_race_23_is_x_on_the_race_menu(self):
        wanted = tb.wanted_choices(source_quick(), GOLEM)
        self.assertEqual(wanted['race'], GOLEM)
        self.assertEqual(tb.menu_keys(wanted), {'sex': 'a', 'race': 'x', 'class': 'q', 'personality': 'k'})

    def test_without_race_the_source_is_repeated(self):
        wanted = tb.wanted_choices(source_quick())
        self.assertEqual(tb.menu_keys(wanted), {'sex': 'a', 'race': 'v', 'class': 'q', 'personality': 'k'})
        self.assertTrue(tb.same_choices(source_quick(), wanted))

    def test_acceptance_with_a_differing_race(self):
        golem_save = dict(source_quick(), race=GOLEM)
        self.assertTrue(tb.same_choices(golem_save, tb.wanted_choices(source_quick(), GOLEM)))
        self.assertFalse(tb.same_choices(golem_save, tb.wanted_choices(source_quick())))
        self.assertFalse(tb.same_choices(source_quick(), tb.wanted_choices(source_quick(), GOLEM)))

    def test_race_off_the_menu_is_refused(self):
        with self.assertRaises(ValueError):
            tb.wanted_choices(source_quick(), tb.MAX_RACES)


class GolemArithmeticTest(unittest.TestCase):
    """Golem (race-info-table.cpp: r_adj 4 -5 -5 -2 4 -2, hit die 12), Magic-Eater (class-info.cpp: -1 2 1 2 -2 1,
    hit die 3), Patient (player-personality.cpp: -1 -1 1 -2 2 0, hit die 1)."""

    def setUp(self):
        self.src = game_source()
        if self.src is None:
            self.skipTest('no game source above the repository')

    def test_stat_adjustments(self):
        adj = tb.stat_adjustments(self.src, GOLEM, 16, 10)
        self.assertEqual(adj['class_name'], 'Magic-Eater')
        self.assertEqual(adj['adjustments'], [4 - 1 - 1, -5 + 2 - 1, -5 + 1 + 1, -2 + 2 - 2, 4 - 2 + 2, -2 + 1 + 0])

    def test_max_hp_of_a_golem_save(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / SOURCE_NAME
        path.write_bytes(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS, first_hp=HP_20261210,
                                                  race=GOLEM, hit_die=12 + 3 + 1)))
        record = tb.add_hit_points(tb.read_save(path), self.src)
        # CON 17 + 4 -> 18/30 (adj_con_mhp +7): +1 at CL1 (7 * 1 / 4), +12 at CL7 (7 * 7 / 4).  The Mind Flayer
        # from the same rolls has CON 15 and 31 / 74 (test_template_birth).
        self.assertEqual(record['stat_use'][tb.CON], 18 + 30)
        self.assertEqual((record['max_hp'][0], record['max_hp'][6]), (31 + 1, 73 + 12))


class FakeGame:
    """The birth menus as the control server shows them (input_context), advancing one input per key sent."""
    SCRIPT = [{'kind': 'confirm', 'prompt': 'クイック・スタートを使いますか？'}, {'kind': 'birth', 'step': 'sex'},
              {'kind': 'birth', 'step': 'race'}, {'kind': 'confirm', 'prompt': 'よろしいですか？'},
              {'kind': 'birth', 'step': 'class'}, {'kind': 'confirm', 'prompt': 'よろしいですか？ '},
              {'kind': 'birth', 'step': 'personality'}, {'kind': 'confirm', 'prompt': 'よろしいですか？'},
              {'kind': 'birth', 'step': 'start'}, {'kind': 'command'}]
    sent = []

    def __init__(self, args, workdir):
        self.workdir = workdir
        self.proc = mock.Mock(poll=mock.Mock(return_value=None))
        FakeGame.sent = []

    def start(self, seed):
        pass

    def input(self):
        return self.SCRIPT[min(len(self.sent), len(self.SCRIPT) - 1)]

    def request(self, op, **fields):
        return {'lines': [], 'input_context': self.input()}

    def keys(self, keys):
        self.sent.append(keys)
        if keys == '\x13':
            save = self.workdir / 'save' / '1000.TPL'
            stamp = save.stat().st_mtime_ns + 10 ** 9
            os.utime(save, ns=(stamp, stamp))

    def stop(self):
        pass


class OneBirthMenuTest(unittest.TestCase):
    """one_birth answers the race menu with the wanted race (the game replaced by FakeGame)."""

    def keys_sent(self, wanted):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        source = root / SOURCE_NAME
        source.write_bytes(b'save')
        args = mock.Mock(source=str(source), max_rerolls=0)
        with mock.patch.object(tb, 'Game', FakeGame), mock.patch.object(tb.time, 'sleep'), \
                mock.patch.object(tb.os, 'getuid', create=True, return_value=1000):
            tb.one_birth(args, {'quick_start': source_quick(), 'name': 'bot_mindflayer'}, root / 'roll', 1,
                         wanted=wanted)
        return FakeGame.sent

    def test_race_key_is_the_wanted_race(self):
        self.assertEqual(self.keys_sent(tb.wanted_choices(source_quick(), GOLEM))[:9],
                         ['n', 'a', 'x', 'y', 'q', 'y', 'k', 'y', '\r'])

    def test_race_key_without_race_is_the_source(self):
        self.assertEqual(self.keys_sent(None)[2], 'v')


class BirthEntryTest(unittest.TestCase):
    """birth() with the game replaced by a save file: the requested race reaches the menu and the acceptance."""

    def run_birth(self, new_race, extra):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        source = root / SOURCE_NAME
        source.write_bytes(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS, first_hp=HP_20261210)))
        made = root / 'made.save'
        made.write_bytes(save_bytes(player_record('bot_mindflayer', MINDFLAYER_CAPS, first_hp=HP_20261210,
                                                  race=new_race)))
        out = root / 'out.save'
        calls = []

        def fake_birth(args, src, workdir, seed, min_gold=0, min_hp_cl1=None, wanted=None):
            calls.append(wanted)
            return made

        argv = ['birth', '--source', str(source), '--out', str(out), '--port', '1', '--workdir', str(root / 'w'),
                '--game-src', str(root)] + extra
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.object(tb, 'one_birth', fake_birth), redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                status = tb.main(argv)
            except RuntimeError as error:
                status = error
        return status, calls, out, stdout.getvalue()

    def test_golem_save_is_accepted_with_race_23(self):
        status, calls, out, text = self.run_birth(GOLEM, ['--race', '23'])
        self.assertEqual(status, 0)
        self.assertEqual(tb.menu_keys(calls[0])['race'], 'x')
        self.assertTrue(out.exists())
        self.assertIn('new race: 23 (source race 21)', text)

    def test_golem_save_is_refused_without_race(self):
        status, calls, out, _ = self.run_birth(GOLEM, [])
        self.assertIsInstance(status, RuntimeError)
        self.assertEqual(tb.menu_keys(calls[0])['race'], 'v')
        self.assertFalse(out.exists())

    def test_mind_flayer_save_is_refused_with_race_23(self):
        status, _, out, _ = self.run_birth(MIND_FLAYER, ['--race', '23'])
        self.assertIsInstance(status, RuntimeError)
        self.assertFalse(out.exists())


if __name__ == '__main__':
    unittest.main()
